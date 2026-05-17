#!/usr/bin/env python3
"""Download Daily Paper Radar candidate PDFs and extract text.

This is intentionally separate from the lightweight collector. The collector only
fetches metadata/abstracts; the LLM rerank/report stage may call this helper to
read the full candidate PDFs before judging method and experiments.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

UA = "OpenClawDailyPaperRadar/1.0 (candidate-pdf-rerank; personal research assistant)"
DEFAULT_OUTPUT_DIR = Path("/home/ubuntu/.openclaw/workspace/outputs/paper-radar")


def safe_id(raw: str) -> str:
    raw = (raw or "").strip()
    raw = raw.rsplit("/", 1)[-1]
    raw = re.sub(r"v\d+$", "", raw)
    if not re.fullmatch(r"\d{4}\.\d{4,5}", raw):
        raise ValueError(f"invalid arXiv id: {raw!r}")
    return raw


def load_candidates(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"candidate file must contain a list: {path}")
    out: list[dict[str, Any]] = []
    for item in data:
        if isinstance(item, dict) and item.get("arxiv_id"):
            out.append(item)
    return out


def download(url: str, path: Path, timeout: int = 60) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/pdf,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if len(data) < 1024 or not data.startswith(b"%PDF"):
        raise RuntimeError(f"downloaded content does not look like a PDF: {url}")
    path.write_bytes(data)


def extract_pdf_text(pdf_path: Path, txt_path: Path) -> None:
    try:
        from pypdf import PdfReader  # type: ignore
    except Exception as e:  # pragma: no cover
        raise RuntimeError("pypdf is required; run via `uv run --with pypdf ...`") from e

    reader = PdfReader(str(pdf_path))
    parts: list[str] = []
    for i, page in enumerate(reader.pages, 1):
        try:
            text = page.extract_text() or ""
        except Exception as e:
            text = f"[extract error: {e}]"
        parts.append(f"\n\n--- PAGE {i} ---\n{text}")
    txt_path.write_text("\n".join(parts), encoding="utf-8", errors="ignore")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    ap.add_argument("--date", default="latest", help="YYYY-MM-DD or 'latest'")
    ap.add_argument("--force", action="store_true", help="re-download/re-extract existing files")
    args = ap.parse_args()

    output_dir = Path(args.output_dir)
    if args.date == "latest":
        candidates_path = output_dir / "latest_candidates.json"
        date_dir = "latest"
    else:
        candidates_path = output_dir / "candidates" / f"{args.date}.json"
        date_dir = args.date

    candidates = load_candidates(candidates_path)
    pdf_dir = output_dir / "pdfs" / date_dir
    txt_dir = output_dir / "txt" / date_dir
    pdf_dir.mkdir(parents=True, exist_ok=True)
    txt_dir.mkdir(parents=True, exist_ok=True)

    manifest: list[dict[str, Any]] = []
    failures = 0
    for p in candidates:
        try:
            aid = safe_id(str(p.get("arxiv_id", "")))
            pdf_url = p.get("pdf_url") or f"https://arxiv.org/pdf/{aid}"
            pdf_path = pdf_dir / f"{aid}.pdf"
            txt_path = txt_dir / f"{aid}.txt"
            if args.force or not pdf_path.exists() or pdf_path.stat().st_size < 1024:
                print(f"[info] downloading {aid}: {pdf_url}")
                download(str(pdf_url), pdf_path)
            if args.force or not txt_path.exists() or txt_path.stat().st_size < 1024:
                print(f"[info] extracting {aid}")
                extract_pdf_text(pdf_path, txt_path)
            manifest.append(
                {
                    "arxiv_id": aid,
                    "title": p.get("title"),
                    "pdf_path": str(pdf_path),
                    "txt_path": str(txt_path),
                    "pdf_bytes": pdf_path.stat().st_size,
                    "txt_bytes": txt_path.stat().st_size,
                }
            )
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, Exception) as e:
            failures += 1
            print(f"[warn] failed candidate {p.get('arxiv_id')}: {e}", file=sys.stderr)
            manifest.append({"arxiv_id": p.get("arxiv_id"), "title": p.get("title"), "error": str(e)})

    manifest_path = output_dir / "pdfs" / date_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[info] candidates: {len(candidates)} | failures: {failures}")
    print(f"[info] manifest: {manifest_path}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
