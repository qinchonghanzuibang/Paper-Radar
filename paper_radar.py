#!/usr/bin/env python3
"""Daily Paper Radar collector.

Design:
- Source/config lives in ~/projects/paper-radar.
- Runtime outputs live in ~/.openclaw/workspace/outputs/paper-radar.
- Only fetches metadata/abstracts by default. It does not download PDFs.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import socket
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

PROJECT_DIR = Path(os.environ.get("PAPER_RADAR_PROJECT_DIR", "/home/ubuntu/projects/paper-radar"))
OUTPUT_DIR = Path(os.environ.get("PAPER_RADAR_OUTPUT_DIR", "/home/ubuntu/.openclaw/workspace/outputs/paper-radar"))
CONFIG_PATH = PROJECT_DIR / "config.json"
DB_PATH = OUTPUT_DIR / "paper_radar.sqlite3"

ARXIV_API = "https://export.arxiv.org/api/query"
HF_PAPERS_URL = "https://huggingface.co/papers"
UA = "OpenClawDailyPaperRadar/1.0 (metadata-only; personal research assistant)"
NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def parse_dt(s: str) -> dt.datetime:
    if not s:
        return dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    s = s.strip().replace("Z", "+00:00")
    try:
        out = dt.datetime.fromisoformat(s)
    except ValueError:
        return dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    if out.tzinfo is None:
        out = out.replace(tzinfo=dt.timezone.utc)
    return out.astimezone(dt.timezone.utc)


def clean_text(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(s or "")).strip()


def normalize_arxiv_id(raw: str) -> str:
    raw = raw.strip()
    raw = raw.rsplit("/", 1)[-1]
    raw = re.sub(r"v\d+$", "", raw)
    return raw


def http_get(url: str, timeout: int = 30, max_retries: int = 2) -> str:
    """HTTP GET with conservative retry/backoff.

    arXiv can return HTTP 429 when requests are too frequent. When that happens,
    respect Retry-After if present; otherwise use increasing waits.
    """
    headers = {
        "User-Agent": UA,
        "Accept": "application/atom+xml,text/xml,text/html,*/*",
    }

    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            last_exc = e
            if e.code == 429 and attempt < max_retries:
                retry_after = e.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    wait = int(retry_after)
                else:
                    wait = [90, 180][min(attempt, 1)]
                print(f"[warn] HTTP 429 rate limited; sleeping {wait}s before retry {attempt + 1}/{max_retries}", file=sys.stderr)
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, socket.timeout) as e:
            last_exc = e
            if attempt < max_retries:
                wait = [10, 20, 40, 80][min(attempt, 3)]
                print(f"[warn] URL error {e}; sleeping {wait}s before retry {attempt + 1}/{max_retries}", file=sys.stderr)
                time.sleep(wait)
                continue
            raise

    raise RuntimeError(f"HTTP GET failed after retries: {last_exc}")


def ensure_dirs() -> None:
    for sub in ["raw", "candidates", "rerank", "reports", "logs"]:
        (OUTPUT_DIR / sub).mkdir(parents=True, exist_ok=True)


def load_config() -> Dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def init_db() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS papers (
                arxiv_id TEXT PRIMARY KEY,
                title TEXT,
                first_seen TEXT,
                last_seen TEXT,
                times_seen INTEGER DEFAULT 0,
                last_score REAL DEFAULT 0,
                hf_daily INTEGER DEFAULT 0
            )
            """
        )
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS presented_papers (
                arxiv_id TEXT PRIMARY KEY,
                title TEXT,
                first_presented TEXT,
                last_presented TEXT,
                times_presented INTEGER DEFAULT 0
            )
            """
        )
        con.commit()


def get_seen(arxiv_id: str) -> Optional[Dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT * FROM papers WHERE arxiv_id=?", (arxiv_id,)).fetchone()
        return dict(row) if row else None


def get_presented(arxiv_id: str) -> Optional[Dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT * FROM presented_papers WHERE arxiv_id=?", (arxiv_id,)).fetchone()
        return dict(row) if row else None


def mark_presented(papers: List[Dict[str, Any]], run_ts: str) -> None:
    """Remember papers that were actually sent into the LLM/report candidate set.

    This is stricter than the broader `papers` table: arXiv/HF may fetch a paper
    repeatedly, but once the Daily Radar has recommended it as a candidate, later
    runs should not re-recommend it.
    """
    with sqlite3.connect(DB_PATH) as con:
        for p in papers:
            arxiv_id = p.get("arxiv_id")
            if not arxiv_id:
                continue
            row = con.execute("SELECT times_presented FROM presented_papers WHERE arxiv_id=?", (arxiv_id,)).fetchone()
            if row:
                (times_presented,) = row
                con.execute(
                    """
                    UPDATE presented_papers
                    SET title=?, last_presented=?, times_presented=?
                    WHERE arxiv_id=?
                    """,
                    (p.get("title", ""), run_ts, int(times_presented or 0) + 1, arxiv_id),
                )
            else:
                con.execute(
                    """
                    INSERT INTO presented_papers(arxiv_id, title, first_presented, last_presented, times_presented)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (arxiv_id, p.get("title", ""), run_ts, run_ts, 1),
                )
        con.commit()


def seed_presented_from_history() -> int:
    """One-time backfill from existing candidate files.

    Older runs only tracked `seen` for every fetched paper, which is too broad for
    hard exclusion. Candidate JSON files are the durable record of papers that
    were actually offered to the reranker/report.
    """
    with sqlite3.connect(DB_PATH) as con:
        count = con.execute("SELECT COUNT(*) FROM presented_papers").fetchone()[0]
    if int(count or 0) > 0:
        return 0

    candidates_dir = OUTPUT_DIR / "candidates"
    if not candidates_dir.exists():
        return 0

    seeded: List[Dict[str, Any]] = []
    for path in sorted(candidates_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, list):
            for p in data:
                if isinstance(p, dict) and p.get("arxiv_id"):
                    seeded.append(p)

    if seeded:
        mark_presented(seeded, now_utc().isoformat())
    return len({p.get("arxiv_id") for p in seeded if p.get("arxiv_id")})


def upsert_seen(papers: List[Dict[str, Any]], run_ts: str) -> None:
    with sqlite3.connect(DB_PATH) as con:
        for p in papers:
            arxiv_id = p.get("arxiv_id")
            if not arxiv_id:
                continue
            row = con.execute("SELECT times_seen, first_seen FROM papers WHERE arxiv_id=?", (arxiv_id,)).fetchone()
            if row:
                times_seen, first_seen = row
                con.execute(
                    """
                    UPDATE papers
                    SET title=?, last_seen=?, times_seen=?, last_score=?, hf_daily=?
                    WHERE arxiv_id=?
                    """,
                    (
                        p.get("title", ""),
                        run_ts,
                        int(times_seen or 0) + 1,
                        float(p.get("rank_score", 0.0)),
                        1 if p.get("hf_daily") else 0,
                        arxiv_id,
                    ),
                )
            else:
                con.execute(
                    """
                    INSERT INTO papers(arxiv_id, title, first_seen, last_seen, times_seen, last_score, hf_daily)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        arxiv_id,
                        p.get("title", ""),
                        run_ts,
                        run_ts,
                        1,
                        float(p.get("rank_score", 0.0)),
                        1 if p.get("hf_daily") else 0,
                    ),
                )
        con.commit()


def parse_arxiv_feed(xml_text: str, source: str, hf_ids: Optional[set[str]] = None) -> List[Dict[str, Any]]:
    root = ET.fromstring(xml_text)
    papers: List[Dict[str, Any]] = []
    hf_ids = hf_ids or set()
    for entry in root.findall("atom:entry", NS):
        eid = clean_text(entry.findtext("atom:id", default="", namespaces=NS))
        arxiv_id = normalize_arxiv_id(eid)
        title = clean_text(entry.findtext("atom:title", default="", namespaces=NS))
        abstract = clean_text(entry.findtext("atom:summary", default="", namespaces=NS))
        published = clean_text(entry.findtext("atom:published", default="", namespaces=NS))
        updated = clean_text(entry.findtext("atom:updated", default="", namespaces=NS))
        authors = [clean_text(a.findtext("atom:name", default="", namespaces=NS)) for a in entry.findall("atom:author", NS)]
        authors = [a for a in authors if a]
        cats = [c.attrib.get("term", "") for c in entry.findall("atom:category", NS) if c.attrib.get("term")]
        primary_cat_el = entry.find("arxiv:primary_category", NS)
        primary_category = primary_cat_el.attrib.get("term", cats[0] if cats else "") if primary_cat_el is not None else (cats[0] if cats else "")
        abs_url = f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else eid
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}" if arxiv_id else ""
        if arxiv_id and title:
            papers.append(
                {
                    "arxiv_id": arxiv_id,
                    "title": title,
                    "authors": authors,
                    "published": published,
                    "updated": updated,
                    "primary_category": primary_category,
                    "categories": sorted(set(cats)),
                    "abstract": abstract,
                    "abs_url": abs_url,
                    "pdf_url": pdf_url,
                    "source": source,
                    "hf_daily": arxiv_id in hf_ids or source == "huggingface:daily",
                }
            )
    return papers



def fetch_arxiv_combined_categories(categories: List[str], max_results: int) -> List[Dict[str, Any]]:
    """Fetch multiple arXiv categories in one API request.

    This is much gentler than one request per category and helps avoid HTTP 429.
    Example query: cat:cs.CL OR cat:cs.CV OR cat:cs.AI OR cat:cs.RO
    """
    cats = [c.strip() for c in categories if c and c.strip()]
    if not cats:
        return []

    search_query = " OR ".join(f"cat:{c}" for c in cats)
    params = {
        "search_query": search_query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    url = ARXIV_API + "?" + urllib.parse.urlencode(params)
    print(f"[info] fetching combined arXiv categories: {', '.join(cats)}")
    print(f"[info] combined arXiv max_results: {max_results}")
    xml = http_get(url, timeout=60, max_retries=3)
    return parse_arxiv_feed(xml, source="arxiv:combined:" + ",".join(cats))


def fetch_arxiv_category(category: str, max_results: int) -> List[Dict[str, Any]]:
    params = {
        "search_query": f"cat:{category}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    url = ARXIV_API + "?" + urllib.parse.urlencode(params)
    xml = http_get(url, max_retries=3)
    return parse_arxiv_feed(xml, source=f"arxiv:{category}")


def fetch_arxiv_ids(ids: List[str]) -> List[Dict[str, Any]]:
    if not ids:
        return []
    params = {"id_list": ",".join(ids)}
    url = ARXIV_API + "?" + urllib.parse.urlencode(params)
    xml = http_get(url, timeout=60, max_retries=3)
    return parse_arxiv_feed(xml, source="huggingface:daily", hf_ids=set(ids))


def fetch_hf_daily_ids(expected_date: Optional[str] = None) -> List[str]:
    try:
        text = http_get(HF_PAPERS_URL, timeout=30, max_retries=2)
    except Exception as e:
        print(f"[warn] HF Daily fetch failed: {e}", file=sys.stderr)
        return []

    # Hugging Face /papers redirects to the latest available Daily Papers page.
    # On weekends or quiet days that can be yesterday's page. Do not treat stale
    # HF Daily metadata as today's radar input; the daily collector should use
    # today's arXiv category fetch instead of padding with yesterday's list.
    if expected_date:
        unescaped = html.unescape(text)
        m = re.search(r'"dateString":"(\d{4}-\d{2}-\d{2})"', unescaped)
        hf_date = m.group(1) if m else None
        if hf_date and hf_date != expected_date:
            print(
                f"[warn] HF Daily latest date is {hf_date}, not {expected_date}; skipping stale HF Daily IDs.",
                file=sys.stderr,
            )
            return []

    ids = set()
    for pat in [r"arxiv\.org/abs/(\d{4}\.\d{4,5})(?:v\d+)?", r"/papers/(\d{4}\.\d{4,5})(?:v\d+)?"]:
        ids.update(re.findall(pat, text))
    return sorted(ids)


def dedupe(papers: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_id: Dict[str, Dict[str, Any]] = {}
    for p in papers:
        aid = p.get("arxiv_id")
        if not aid:
            continue
        if aid not in by_id:
            cp = dict(p)
            cp["sources"] = [p.get("source", "unknown")]
            by_id[aid] = cp
        else:
            old = by_id[aid]
            old["hf_daily"] = bool(old.get("hf_daily") or p.get("hf_daily"))
            old["sources"] = sorted(set(old.get("sources", []) + [p.get("source", "unknown")]))
            old["categories"] = sorted(set(old.get("categories", []) + p.get("categories", [])))
            if not old.get("primary_category") and p.get("primary_category"):
                old["primary_category"] = p["primary_category"]
    return list(by_id.values())


def score_paper(p: Dict[str, Any], cfg: Dict[str, Any], now: dt.datetime) -> Tuple[float, List[str]]:
    text = " ".join(
        [
            p.get("title", ""),
            p.get("abstract", ""),
            p.get("primary_category", ""),
            " ".join(p.get("categories", [])),
        ]
    ).lower()
    score = 0.0
    reasons: List[str] = []

    for group_name in ["high_priority_terms", "personal_terms", "negative_terms"]:
        for term, weight in cfg.get(group_name, {}).items():
            t = term.lower()
            if not t:
                continue
            # Avoid accidental single-letter-ish acronym matching inside words for VLA/VLM/RL-like terms.
            if len(t) <= 4 and re.fullmatch(r"[a-z0-9-]+", t):
                found = re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", text) is not None
            else:
                found = t in text
            if found:
                score += float(weight)
                reasons.append(f"{group_name}:{term}:{weight:+.1f}")

    if p.get("hf_daily"):
        b = float(cfg.get("source_bonus", {}).get("hf_daily", 0.0))
        score += b
        reasons.append(f"source:hf_daily:{b:+.1f}")

    primary = p.get("primary_category", "")
    cat_bonus = cfg.get("category_bonus", {})
    if primary in cat_bonus:
        b = float(cat_bonus[primary])
        score += b
        reasons.append(f"category:{primary}:{b:+.1f}")

    pub = parse_dt(p.get("published", ""))
    age_days = max(0.0, (now - pub).total_seconds() / 86400.0)
    p["age_days"] = round(age_days, 3)
    rb = cfg.get("recency_bonus", {})
    if age_days <= 1.5:
        b = float(rb.get("within_36h", 0.0))
        score += b
        reasons.append(f"fresh<=36h:{b:+.1f}")
    elif age_days <= 3.0:
        b = float(rb.get("within_72h", 0.0))
        score += b
        reasons.append(f"fresh<=72h:{b:+.1f}")

    p["base_score"] = round(score, 3)

    seen = get_seen(p.get("arxiv_id", ""))
    if seen:
        p["seen_before"] = True
        p["times_seen_before"] = int(seen.get("times_seen") or 0)
        reasons.append(f"seen_before:{p['times_seen_before']}")
    else:
        p["seen_before"] = False
        p["times_seen_before"] = 0

    presented = get_presented(p.get("arxiv_id", ""))
    if presented:
        p["presented_before"] = True
        p["times_presented_before"] = int(presented.get("times_presented") or 0)
        reasons.append(f"presented_before:{p['times_presented_before']}")
    else:
        p["presented_before"] = False
        p["times_presented_before"] = 0

    return round(score, 3), reasons


def is_candidate_eligible(p: Dict[str, Any], cfg: Dict[str, Any]) -> bool:
    if cfg.get("presentation_filter", {}).get("exclude_previously_presented", True):
        return not bool(p.get("presented_before"))
    return True


def select_candidates(scored: List[Dict[str, Any]], cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Select candidates, with a small fallback so quiet days still surface papers.

    Papers already presented in earlier Daily Radar candidate sets remain excluded.
    If no eligible paper clears min_score, return the top-N eligible papers anyway.
    """
    min_score = float(cfg.get("min_score", 4.5))
    max_candidates = int(cfg.get("max_candidates", 40))
    fallback_n = int(cfg.get("fallback_candidates_when_empty", 3))

    eligible = [p for p in scored if is_candidate_eligible(p, cfg)]
    above_threshold = [p for p in eligible if float(p.get("rank_score", 0.0)) >= min_score]
    if above_threshold:
        selected = above_threshold[:max_candidates]
        mode = "threshold"
    else:
        selected = eligible[:fallback_n]
        mode = "fallback_top_n" if selected else "empty"

    stats = {
        "eligible": len(eligible),
        "above_threshold": len(above_threshold),
        "excluded_presented": sum(1 for p in scored if not is_candidate_eligible(p, cfg)),
        "selection_mode": mode,
    }
    for p in selected:
        p["selection_mode"] = mode
    return selected, stats


def keep_recent(papers: List[Dict[str, Any]], days_back: int, now: dt.datetime) -> List[Dict[str, Any]]:
    cutoff = now - dt.timedelta(days=days_back)
    kept = []
    for p in papers:
        pub = parse_dt(p.get("published", ""))
        upd = parse_dt(p.get("updated", ""))
        if max(pub, upd) >= cutoff or p.get("hf_daily"):
            kept.append(p)
    return kept


def compact_for_llm(p: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "rank_score": p.get("rank_score"),
        "base_score": p.get("base_score"),
        "reasons": p.get("reasons", [])[:12],
        "title": p.get("title"),
        "authors": p.get("authors", [])[:8],
        "published": p.get("published"),
        "updated": p.get("updated"),
        "primary_category": p.get("primary_category"),
        "categories": p.get("categories", []),
        "arxiv_id": p.get("arxiv_id"),
        "abs_url": p.get("abs_url"),
        "pdf_url": p.get("pdf_url"),
        "hf_daily": p.get("hf_daily", False),
        "seen_before": p.get("seen_before", False),
        "times_seen_before": p.get("times_seen_before", 0),
        "presented_before": p.get("presented_before", False),
        "times_presented_before": p.get("times_presented_before", 0),
        "selection_mode": p.get("selection_mode"),
        "abstract": p.get("abstract", "")[:1800],
    }


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def write_candidates_md(path: Path, date_str: str, candidates: List[Dict[str, Any]]) -> None:
    lines = [f"# Daily Paper Radar Candidates — {date_str}", ""]
    if not candidates:
        lines += ["No candidates selected.", ""]
    for i, p in enumerate(candidates, 1):
        tag = " [HF Daily]" if p.get("hf_daily") else ""
        lines += [
            f"## {i}. {p.get('title', '').strip()}{tag}",
            f"- Score: {p.get('rank_score')} | Base score: {p.get('base_score')} | arXiv: {p.get('arxiv_id')} | Category: {p.get('primary_category')}",
            f"- Link: {p.get('abs_url')}",
            f"- Published: {p.get('published')} | Seen before: {p.get('seen_before')} | Presented before: {p.get('presented_before')} | Selection: {p.get('selection_mode')}",
            f"- Reasons: {', '.join(p.get('reasons', [])[:10])}",
            f"- Authors: {', '.join(p.get('authors', [])[:8])}",
            "",
            p.get("abstract", ""),
            "",
        ]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_prompt(path: Path, date_str: str, candidates: List[Dict[str, Any]], cfg: Dict[str, Any]) -> None:
    compact = [compact_for_llm(p) for p in candidates]
    prompt = f"""# Daily Paper Radar LLM Task — {date_str}

You are Chonghan Qin's research paper radar running inside OpenClaw on a VPS.

## User research profile
- Incoming PhD direction: multimodal understanding and generation, multimodal model post-training, RL/RL-style algorithms, OPD/on-policy distillation, preference/reward optimization, VLA, embodied AI, humanoid robots, and GUI/computer-use agents.
- Highest-priority signals: multimodal post-training, OPD, GRPO/GSPO, RLVR/verifiable rewards, reward models, preference optimization, VLA/embodied policies, humanoid/robot learning, world models, long-horizon planning, and multimodal generation when tied to model capability or training.
- MMFineReason and SciGenBench/ImgCoder are useful background projects, but do not over-rank papers just because they mention data selection, difficulty-aware filtering, answer verification, inverse validation, scientific images, image-to-code, or visual logic. These are weak support signals unless tied to post-training, RL/OPD, model capability, VLA/embodied agents, or broader multimodal generation.
- Granularity Axis and ImplicitMemBench are recent Chonghan papers but probably weakly related to the future PhD direction. Treat them as background only unless they connect to multimodal reasoning, agents, embodied behavior, or post-training.

## Chonghan taste rubric
- Must Read if a paper directly helps multimodal post-training/RL/OPD, VLA/embodied/humanoid work, GUI/computer-use agents, multimodal generation, or strong MLLM/VLM capability improvement.
- Maybe/Watchlist if it is only a generic benchmark, pure data-selection recipe, SciGenBench-style evaluation detail, or broad multimodal reasoning paper without clear post-training/model/embodied relevance.
- Downrank papers that are only low-level vision restoration/generation, medical-only applications, pure diffusion aesthetics, pure social role simulation, pure representation geometry, or generic memory benchmarks with little project-conversion value.

## Hard constraints
- Do NOT access /home/ubuntu/gdrive.
- Do NOT run recursive scans such as find /, du -sh /home/ubuntu/gdrive, rg --files /home/ubuntu/gdrive, or ls -R.
- The collector is metadata-only, but for this LLM rerank/report stage you SHOULD download and read every candidate PDF when possible.
- Use `/home/ubuntu/projects/paper-radar/download_candidate_pdfs.py` to store PDFs/TXT under `/home/ubuntu/.openclaw/workspace/outputs/paper-radar/pdfs/{date_str}/` and `/home/ubuntu/.openclaw/workspace/outputs/paper-radar/txt/{date_str}/`.
- Focus on the main paper: introduction, method, experiments/results, ablations, limitations/conclusion. Appendix is optional; use it only for needed experimental verification.
- Be conservative about claims. If a PDF cannot be downloaded or parsed, mark that paper as metadata-only. If code/project availability is not in metadata/PDF, say unknown.
- Do not select papers that were already presented in an earlier Daily Paper Radar run. The collector should filter them out; if any metadata still says `presented_before: true`, place it in Skip Summary rather than Must Read/Maybe.
- If `selection_mode` is `fallback_top_n`, today's batch did not have papers above the normal collector threshold; still rank and summarize the fallback papers, but use a stricter tone and do not force Must Read unless the paper is genuinely strong.

## Your task
1. Read the candidate metadata JSON below.
2. Run this PDF helper before final reranking:
   `cd /home/ubuntu/projects/paper-radar && uv run --with pypdf python download_candidate_pdfs.py --output-dir /home/ubuntu/.openclaw/workspace/outputs/paper-radar --date {date_str}`
3. Read the extracted TXT files for all candidates where possible and base recommendations on PDF正文, not just abstract.
4. Produce a structured rerank JSON file at:
   /home/ubuntu/.openclaw/workspace/outputs/paper-radar/rerank/{date_str}.json
5. Produce a full Chinese markdown report at:
   /home/ubuntu/.openclaw/workspace/outputs/paper-radar/reports/{date_str}.md
6. Send only a concise Feishu summary in chat.

## Rerank JSON schema
Write valid JSON only, with this structure:

{{
  "date": "{date_str}",
  "must_read": [
    {{
      "arxiv_id": "...",
      "title": "...",
      "relevance_score": 1-10,
      "novelty_score": 1-10,
      "actionability_score": 1-10,
      "project_alignment": ["MMFineReason", "VLA", "Granularity", "SciGenBench", "Canto-MLLM", "General PhD"],
      "why_it_matters": "...",
      "suggested_action": "..."
    }}
  ],
  "maybe": [...],
  "watchlist": [...],
  "skip_summary": [
    {{"arxiv_id": "...", "title": "...", "reason": "..."}}
  ]
}}

## Full report format
Use Chinese. Keep it useful and research-oriented.

# Daily Paper Radar — {date_str}

## TL;DR
- 3-6 bullets.

## Must Read
At most 5 papers. For each:
- Paper + link
- Why it matters
- Relation to Chonghan's projects
- Concrete next action

## Maybe
At most 8 papers.

## Watchlist
Potentially useful but not urgent.

## Skip Summary
Briefly summarize why the rest can be skipped.

## Suggested Actions
Concrete actions for today or this week.

## Candidate metadata JSON
```json
{json.dumps(compact, ensure_ascii=False, indent=2)}
```
"""
    path.write_text(prompt, encoding="utf-8")


def write_outputs_for_test(date_str: str, papers: List[Dict[str, Any]], cfg: Dict[str, Any], run_ts: str) -> None:
    """Write normal output files from a prepared paper list. Used by offline tests."""
    ensure_dirs()
    init_db()

    run_now = now_utc()
    scored: List[Dict[str, Any]] = []
    for p in papers:
        score, reasons = score_paper(p, cfg, run_now)
        p["rank_score"] = score
        p["reasons"] = reasons
        scored.append(p)

    scored.sort(
        key=lambda x: (
            float(x.get("rank_score", 0)),
            bool(x.get("hf_daily")),
            x.get("published", ""),
        ),
        reverse=True,
    )

    candidates, selection_stats = select_candidates(scored, cfg)

    raw_path = OUTPUT_DIR / "raw" / f"{date_str}.json"
    candidates_path = OUTPUT_DIR / "candidates" / f"{date_str}.json"
    latest_candidates_path = OUTPUT_DIR / "latest_candidates.json"
    latest_md_path = OUTPUT_DIR / "latest_candidates.md"
    latest_prompt_path = OUTPUT_DIR / "latest_prompt.md"

    write_json(raw_path, [compact_for_llm(p) for p in scored])
    write_json(candidates_path, [compact_for_llm(p) for p in candidates])
    write_json(latest_candidates_path, [compact_for_llm(p) for p in candidates])
    write_candidates_md(latest_md_path, date_str, candidates)
    write_prompt(latest_prompt_path, date_str, candidates, cfg)
    upsert_seen(scored, run_ts)
    mark_presented(candidates, run_ts)

    print(f"[test] raw papers: {len(scored)}")
    print(f"[test] selection stats: {selection_stats}")
    print(f"[test] selected candidates: {len(candidates)}")
    print(f"[test] latest candidates: {latest_candidates_path}")
    print(f"[test] latest markdown:   {latest_md_path}")
    print(f"[test] latest prompt:     {latest_prompt_path}")


def run_offline_self_test(cfg: Dict[str, Any]) -> int:
    """No network. Verifies scoring, output writing, sqlite, markdown, and prompt generation."""
    run_now = now_utc()
    date_str = dt.datetime.now().astimezone().strftime("%Y-%m-%d")
    run_ts = run_now.isoformat()
    test_suffix = run_now.strftime("%Y%m%d%H%M%S")

    sample_papers = [
        {
            "arxiv_id": f"9999.{test_suffix[-5:]}",
            "title": "A Test Benchmark for Multimodal Reasoning in Vision-Language-Action Agents",
            "authors": ["OpenClaw Test"],
            "published": run_now.isoformat().replace("+00:00", "Z"),
            "updated": run_now.isoformat().replace("+00:00", "Z"),
            "primary_category": "cs.AI",
            "categories": ["cs.AI", "cs.CV", "cs.RO"],
            "abstract": (
                "We introduce a benchmark for multimodal reasoning, visual reasoning, "
                "spatial reasoning, and long-horizon planning in embodied AI and "
                "vision-language-action agents. The dataset includes synthetic data "
                "and evaluation protocols for MLLMs and VLMs."
            ),
            "abs_url": f"https://arxiv.org/abs/9999.{test_suffix[-5:]}",
            "pdf_url": f"https://arxiv.org/pdf/9999.{test_suffix[-5:]}",
            "source": "offline:self-test",
            "hf_daily": True,
        },
        {
            "arxiv_id": f"9998.{test_suffix[-5:]}",
            "title": "A Test Paper on Stock Trading with Quantum Wireless Networks",
            "authors": ["OpenClaw Negative Test"],
            "published": run_now.isoformat().replace("+00:00", "Z"),
            "updated": run_now.isoformat().replace("+00:00", "Z"),
            "primary_category": "cs.LG",
            "categories": ["cs.LG"],
            "abstract": "This paper focuses on stock trading, quantum methods, and wireless network optimization.",
            "abs_url": f"https://arxiv.org/abs/9998.{test_suffix[-5:]}",
            "pdf_url": f"https://arxiv.org/pdf/9998.{test_suffix[-5:]}",
            "source": "offline:self-test",
            "hf_daily": False,
        },
    ]

    print("[test] running offline self-test; no network will be used.")
    write_outputs_for_test(date_str, sample_papers, cfg, run_ts)
    return 0


def run_arxiv_network_test() -> int:
    """One minimal arXiv API request. No category scan."""
    params = {
        "search_query": "cat:cs.CL",
        "start": 0,
        "max_results": 1,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    url = ARXIV_API + "?" + urllib.parse.urlencode(params)
    print("[test] arXiv network test: one request, max_results=1")
    print(f"[test] url: {url}")

    try:
        xml = http_get(url, timeout=20, max_retries=1)
        papers = parse_arxiv_feed(xml, source="arxiv:network-test")
    except Exception as e:
        print(f"[fail] arXiv network test failed: {e}", file=sys.stderr)
        print("[hint] This is likely network/rate-limit side. Do not run full daily yet.", file=sys.stderr)
        return 2

    print(f"[ok] arXiv returned {len(papers)} paper(s).")
    if papers:
        p = papers[0]
        print(f"[ok] {p.get('arxiv_id')} | {p.get('title')[:120]}")
    return 0


def run_arxiv_category_probe(category: str) -> int:
    """Probe one category with max_results=1."""
    params = {
        "search_query": f"cat:{category}",
        "start": 0,
        "max_results": 1,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    url = ARXIV_API + "?" + urllib.parse.urlencode(params)
    print(f"[test] arXiv category probe: {category}, max_results=1")

    try:
        xml = http_get(url, timeout=20, max_retries=1)
        papers = parse_arxiv_feed(xml, source=f"arxiv:probe:{category}")
    except Exception as e:
        print(f"[fail] category probe failed for {category}: {e}", file=sys.stderr)
        return 2

    print(f"[ok] category {category} returned {len(papers)} paper(s).")
    if papers:
        p = papers[0]
        print(f"[ok] {p.get('arxiv_id')} | {p.get('title')[:120]}")
    return 0


def main() -> int:
    global CONFIG_PATH, OUTPUT_DIR, DB_PATH

    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(CONFIG_PATH))
    parser.add_argument("--output-dir", default=str(OUTPUT_DIR))

    # Safe test modes.
    parser.add_argument("--offline-self-test", action="store_true", help="No network. Test scoring/output/sqlite/prompt pipeline.")
    parser.add_argument("--arxiv-network-test", action="store_true", help="One minimal arXiv request only.")
    parser.add_argument("--arxiv-category-probe", default="", help="Probe one arXiv category with max_results=1, e.g. cs.CL.")

    # Normal-run safety switches.
    parser.add_argument("--skip-hf", action="store_true", help="Skip Hugging Face Daily Papers fetch for this run.")
    parser.add_argument("--hf-only", action="store_true", help="Skip arXiv category search and only use Hugging Face Daily Papers.")
    parser.add_argument("--max-categories", type=int, default=0, help="Limit number of arXiv categories for this run. 0 means no limit.")

    args = parser.parse_args()

    CONFIG_PATH = Path(args.config)
    OUTPUT_DIR = Path(args.output_dir)
    DB_PATH = OUTPUT_DIR / "paper_radar.sqlite3"

    ensure_dirs()
    cfg = load_config()
    init_db()
    seeded_presented = seed_presented_from_history()
    if seeded_presented:
        print(f"[info] backfilled presented-paper filter with {seeded_presented} historical candidate(s)")

    if args.offline_self_test:
        return run_offline_self_test(cfg)

    if args.arxiv_network_test:
        return run_arxiv_network_test()

    if args.arxiv_category_probe:
        return run_arxiv_category_probe(args.arxiv_category_probe)

    run_now = now_utc()
    date_str = dt.datetime.now().astimezone().strftime("%Y-%m-%d")
    run_ts = run_now.isoformat()

    print(f"[info] Daily Paper Radar collection started: {run_ts}")
    print(f"[info] project: {PROJECT_DIR}")
    print(f"[info] output:  {OUTPUT_DIR}")

    all_papers: List[Dict[str, Any]] = []
    delay = float(cfg.get("request_delay_seconds", 12.0))

    categories = list(cfg.get("arxiv_categories", []))
    if args.max_categories and args.max_categories > 0:
        categories = categories[: args.max_categories]

    if args.hf_only:
        print("[info] hf-only mode enabled; skipping arXiv category search")
    elif categories:
        try:
            per_cat = int(cfg.get("max_per_category", 15))
            combined_max = per_cat * len(categories)
            all_papers.extend(fetch_arxiv_combined_categories(categories, combined_max))
        except Exception as e:
            print(f"[warn] failed combined arXiv category fetch: {e}", file=sys.stderr)
            print("[warn] continuing with HF Daily if enabled.", file=sys.stderr)

    hf_ids: List[str] = []
    if args.skip_hf:
        print("[info] skipping HF Daily because --skip-hf was provided")
    else:
        hf_ids = fetch_hf_daily_ids(expected_date=date_str)

    print(f"[info] HF Daily arXiv ids found: {len(hf_ids)}")
    if hf_ids:
        try:
            time.sleep(delay)
            all_papers.extend(fetch_arxiv_ids(hf_ids[:40]))
        except Exception as e:
            print(f"[warn] failed to hydrate HF Daily IDs via arXiv: {e}", file=sys.stderr)

    deduped = dedupe(all_papers)
    fresh = keep_recent(deduped, int(cfg.get("days_back", 3)), run_now)

    scored: List[Dict[str, Any]] = []
    for p in fresh:
        score, reasons = score_paper(p, cfg, run_now)
        p["rank_score"] = score
        p["reasons"] = reasons
        scored.append(p)

    scored.sort(key=lambda x: (float(x.get("rank_score", 0)), bool(x.get("hf_daily")), x.get("published", "")), reverse=True)
    candidates, selection_stats = select_candidates(scored, cfg)

    raw_path = OUTPUT_DIR / "raw" / f"{date_str}.json"
    candidates_path = OUTPUT_DIR / "candidates" / f"{date_str}.json"
    latest_candidates_path = OUTPUT_DIR / "latest_candidates.json"
    latest_md_path = OUTPUT_DIR / "latest_candidates.md"
    latest_prompt_path = OUTPUT_DIR / "latest_prompt.md"

    write_json(raw_path, [compact_for_llm(p) for p in scored])
    write_json(candidates_path, [compact_for_llm(p) for p in candidates])
    write_json(latest_candidates_path, [compact_for_llm(p) for p in candidates])
    write_candidates_md(latest_md_path, date_str, candidates)
    write_prompt(latest_prompt_path, date_str, candidates, cfg)

    # Update DBs after scoring, so first run is not marked as previously seen/presented.
    upsert_seen(scored, run_ts)
    mark_presented(candidates, run_ts)

    print(f"[info] raw fresh/kept papers: {len(scored)}")
    print(f"[info] selection stats: {selection_stats}")
    print(f"[info] selected candidates: {len(candidates)}")
    print(f"[info] latest candidates: {latest_candidates_path}")
    print(f"[info] latest markdown:   {latest_md_path}")
    print(f"[info] latest prompt:     {latest_prompt_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
