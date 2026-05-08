#!/usr/bin/env python3
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Any, Dict, List, Tuple

BASE = "https://open.feishu.cn"
PROJECT_DIR = Path("/home/ubuntu/projects/paper-radar")
OUT_DIR = Path("/home/ubuntu/.openclaw/workspace/outputs/paper-radar")
ENV_PATH = PROJECT_DIR / ".feishu_doc.env"


def load_env(path: Path) -> Dict[str, str]:
    env = {}
    if not path.exists():
        raise SystemExit(f"missing env file: {path}")
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip("'").strip('"')
        env[k.strip()] = v
    return env


def request_json(method: str, url: str, token: str | None = None, body: Dict[str, Any] | None = None) -> Dict[str, Any]:
    data = None
    headers = {
        "Content-Type": "application/json; charset=utf-8",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} {e.reason}: {raw}") from e


def get_tenant_token(app_id: str, app_secret: str) -> str:
    url = f"{BASE}/open-apis/auth/v3/tenant_access_token/internal"
    resp = request_json("POST", url, body={"app_id": app_id, "app_secret": app_secret})
    if resp.get("code") != 0:
        raise RuntimeError(f"failed to get tenant_access_token: {resp}")
    return resp["tenant_access_token"]


def get_root_block_id(doc_token: str, token: str) -> str:
    # For Docx APIs, the document id is usually also the root page block id.
    # We first verify document access, then try doc_token as parent block id.
    url = f"{BASE}/open-apis/docx/v1/documents/{doc_token}"
    resp = request_json("GET", url, token=token)
    if resp.get("code") != 0:
        raise RuntimeError(f"failed to access document. Check token and edit permission: {resp}")
    return doc_token


def raw_text_elements(content: str) -> List[Dict[str, Any]]:
    return [{"text_run": {"content": content, "text_element_style": {}}}]


def text_elements(content: str) -> List[Dict[str, Any]]:
    """Convert simple inline markdown bold into Feishu rich-text elements.

    Example:
    "**VLA** benchmark" -> bold VLA + normal benchmark.
    """
    elements: List[Dict[str, Any]] = []
    parts = re.split(r"(\*\*[^*]+\*\*)", content)

    for part in parts:
        if not part:
            continue

        style: Dict[str, Any] = {}
        text = part

        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            text = part[2:-2]
            style["bold"] = True

        if text:
            elements.append({
                "text_run": {
                    "content": text,
                    "text_element_style": style
                }
            })

    return elements or raw_text_elements(content)


def block_text(content: str) -> Dict[str, Any]:
    return {
        "block_type": 2,
        "text": {
            "elements": text_elements(content),
            "style": {}
        }
    }


def block_heading(content: str, level: int) -> Dict[str, Any]:
    level = max(1, min(level, 9))
    return {
        "block_type": 2 + level,
        f"heading{level}": {
            "elements": text_elements(content),
            "style": {}
        }
    }


def block_bullet(content: str) -> Dict[str, Any]:
    return {
        "block_type": 12,
        "bullet": {
            "elements": text_elements(content),
            "style": {}
        }
    }


def block_ordered(content: str) -> Dict[str, Any]:
    return {
        "block_type": 13,
        "ordered": {
            "elements": text_elements(content),
            "style": {}
        }
    }


def block_code(content: str) -> Dict[str, Any]:
    # If code block fails in a tenant, switch this to block_text.
    return {
        "block_type": 14,
        "code": {
            "elements": raw_text_elements(content[:9000]),
            "style": {}
        }
    }


def block_quote(content: str) -> Dict[str, Any]:
    return {
        "block_type": 15,
        "quote": {
            "elements": text_elements(content),
            "style": {}
        }
    }


def markdown_to_blocks(md: str, max_blocks: int = 80) -> List[Dict[str, Any]]:
    blocks: List[Dict[str, Any]] = []
    in_code = False
    code_buf: List[str] = []

    for raw in md.splitlines():
        line = raw.rstrip()

        if line.strip().startswith("```"):
            if not in_code:
                in_code = True
                code_buf = []
            else:
                in_code = False
                code = "\n".join(code_buf).strip()
                if code:
                    blocks.append(block_code(code))
            continue

        if in_code:
            code_buf.append(line)
            continue

        if not line.strip():
            continue

        # Treat common paper-analysis labels as subheadings even if the
        # markdown report wrote them as plain text, e.g. "Problem:".
        analysis_label = re.fullmatch(
            r"(Basic info|Problem|Core idea / Method|Method|Novelty|Experiments / Results|Main results|Why it matters for Chonghan|Why it matters|Relation to Chonghan's projects|Concrete next action|Limitations / Caution)\s*:",
            line.strip()
        )
        if analysis_label:
            blocks.append(block_heading(analysis_label.group(1).strip(), 4))
            continue

        exact_bold = re.fullmatch(r"\*\*(.+?)\*\*", line.strip())
        if exact_bold:
            blocks.append(block_heading(exact_bold.group(1).strip(), 4))
            continue

        m = re.match(r"^(#{1,6})\s+(.+)$", line)
        if m:
            blocks.append(block_heading(m.group(2).strip(), len(m.group(1))))
            continue

        if re.match(r"^[-*]\s+", line):
            blocks.append(block_bullet(re.sub(r"^[-*]\s+", "", line).strip()))
            continue

        if re.match(r"^\d+\.\s+", line):
            blocks.append(block_ordered(re.sub(r"^\d+\.\s+", "", line).strip()))
            continue

        if line.startswith(">"):
            blocks.append(block_quote(line.lstrip(">").strip()))
            continue

        blocks.append(block_text(line))

    if in_code and code_buf:
        blocks.append(block_code("\n".join(code_buf).strip()))

    return blocks[:max_blocks]


def summarize_rerank_json(path: Path) -> str:
    if not path.exists():
        return "Rerank JSON not found."

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return f"Failed to read rerank JSON: {e}"

    def looks_like_paper(x: Any) -> bool:
        if not isinstance(x, dict):
            return False
        title_keys = ["title", "paper_title", "name"]
        return any(k in x and isinstance(x.get(k), str) for k in title_keys)

    def collect(obj: Any) -> List[Dict[str, Any]]:
        found: List[Dict[str, Any]] = []
        if isinstance(obj, dict):
            if looks_like_paper(obj):
                found.append(obj)
            for v in obj.values():
                found.extend(collect(v))
        elif isinstance(obj, list):
            for v in obj:
                found.extend(collect(v))
        return found

    items = collect(data)

    # Deduplicate by title/arxiv id.
    deduped: List[Dict[str, Any]] = []
    seen = set()
    for x in items:
        title = x.get("title") or x.get("paper_title") or x.get("name") or "Untitled"
        arxiv_id = x.get("arxiv_id") or x.get("id") or x.get("paper_id") or ""
        key = (title, arxiv_id)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(x)

    lines = []
    for i, x in enumerate(deduped[:10], 1):
        title = x.get("title") or x.get("paper_title") or x.get("name") or "Untitled"
        arxiv_id = x.get("arxiv_id") or x.get("id") or x.get("paper_id") or ""
        rec = x.get("recommendation") or x.get("category") or x.get("decision") or x.get("label") or ""
        score = x.get("relevance_score") or x.get("score") or ""
        reason = (
            x.get("why_it_matters")
            or x.get("reason")
            or x.get("rationale")
            or x.get("why")
            or ""
        )

        prefix = f"{i}. {title}"
        if arxiv_id:
            prefix += f" ({arxiv_id})"
        if rec:
            prefix += f" — {rec}"
        if score:
            prefix += f", relevance={score}"

        if reason:
            lines.append(prefix + f". {str(reason)[:260]}")
        else:
            lines.append(prefix)

    return "\n".join(lines) if lines else "No compact rerank items parsed. Full JSON is saved locally."


def append_blocks(doc_token: str, parent_block_id: str, token: str, blocks: List[Dict[str, Any]]) -> Dict[str, Any]:
    url = f"{BASE}/open-apis/docx/v1/documents/{doc_token}/blocks/{parent_block_id}/children"
    body = {
        "children": blocks
    }
    resp = request_json("POST", url, token=token, body=body)
    if resp.get("code") != 0:
        raise RuntimeError(f"failed to append blocks: {resp}")
    return resp


def append_blocks_chunked(
    doc_token: str,
    parent_block_id: str,
    token: str,
    blocks: List[Dict[str, Any]],
    chunk_size: int = 45,
) -> List[Dict[str, Any]]:
    """Append blocks in chunks.

    Feishu docx Create Blocks API rejects children arrays longer than 50.
    We use 45 to leave a safety margin.
    """
    responses: List[Dict[str, Any]] = []
    if chunk_size <= 0 or chunk_size > 50:
        chunk_size = 45

    total = len(blocks)
    for start in range(0, total, chunk_size):
        chunk = blocks[start:start + chunk_size]
        chunk_no = start // chunk_size + 1
        print(f"[info] appending Feishu block chunk {chunk_no}: {len(chunk)} blocks")
        resp = append_blocks(doc_token, parent_block_id, token, chunk)
        responses.append(resp)
        time.sleep(0.5)

    return responses


def normalize_report_markdown(md: str, date_str: str) -> str:
    """Normalize report before appending to Feishu Doc.

    - Remove duplicate top-level title because the append script already adds one.
    - Replace accidental wrong user names.
    """
    lines = md.splitlines()

    # Remove first H1 if it is the same Daily Paper Radar title.
    if lines and re.match(r"^#\s*Daily Paper Radar\s*[—-]\s*" + re.escape(date_str) + r"\s*$", lines[0].strip()):
        lines = lines[1:]

    text = "\n".join(lines).strip()

    # Defensive cleanup for occasional name hallucination.
    text = text.replace("Jonathan 的方向", "Chonghan 的方向")
    text = text.replace("Jonathan's projects", "Chonghan's projects")
    text = text.replace("Jonathan", "Chonghan")

    return text.strip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=dt.datetime.now().astimezone().strftime("%Y-%m-%d"))
    ap.add_argument("--report", default="")
    ap.add_argument("--rerank", default="")
    ap.add_argument("--max-report-blocks", type=int, default=2000)
    args = ap.parse_args()

    env = load_env(ENV_PATH)
    app_id = env.get("FEISHU_APP_ID")
    app_secret = env.get("FEISHU_APP_SECRET")
    doc_token = env.get("FEISHU_DOC_TOKEN")
    doc_url = env.get("FEISHU_DOC_URL", "")

    if not app_id or not app_secret or not doc_token:
        raise SystemExit("FEISHU_APP_ID, FEISHU_APP_SECRET, and FEISHU_DOC_TOKEN are required in .feishu_doc.env")

    report_path = Path(args.report) if args.report else OUT_DIR / "reports" / f"{args.date}.md"
    rerank_path = Path(args.rerank) if args.rerank else OUT_DIR / "rerank" / f"{args.date}.json"

    if not report_path.exists():
        raise SystemExit(f"missing report: {report_path}")

    report_md = report_path.read_text(encoding="utf-8")
    report_md = normalize_report_markdown(report_md, args.date)
    rerank_summary = summarize_rerank_json(rerank_path)

    token = get_tenant_token(app_id, app_secret)
    root_block_id = get_root_block_id(doc_token, token)

    blocks: List[Dict[str, Any]] = []
    blocks.append(block_heading(f"Daily Paper Radar — {args.date}", 1))
    if doc_url:
        blocks.append(block_text(f"Archive doc: {doc_url}"))
    blocks.append(block_text(f"Local report: {report_path}"))
    blocks.append(block_text(f"Local rerank JSON: {rerank_path}"))
    blocks.append(block_heading("Compact rerank summary", 2))
    blocks.extend(markdown_to_blocks(rerank_summary, max_blocks=20))
    blocks.append(block_heading("Full report", 2))
    blocks.extend(markdown_to_blocks(report_md, max_blocks=args.max_report_blocks))
    blocks.append(block_text("────────────────────────"))

    responses = append_blocks_chunked(doc_token, root_block_id, token, blocks, chunk_size=45)
    print(json.dumps({
        "ok": True,
        "date": args.date,
        "doc_token": doc_token,
        "doc_url": doc_url,
        "report": str(report_path),
        "rerank": str(rerank_path),
        "blocks_appended": len(blocks),
        "chunks": len(responses),
        "feishu_response_codes": [r.get("code") for r in responses]
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
