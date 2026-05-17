# Daily Paper Radar

Source/config path:

```bash
/home/ubuntu/projects/paper-radar
```

Runtime outputs:

```bash
/home/ubuntu/.openclaw/workspace/outputs/paper-radar
```

`~/projects/paper-radar/outputs` is only a symlink to the workspace output directory above, not a second copy.

Candidate PDF/text cache for LLM rerank:

```bash
/home/ubuntu/.openclaw/workspace/outputs/paper-radar/pdfs/YYYY-MM-DD/
/home/ubuntu/.openclaw/workspace/outputs/paper-radar/txt/YYYY-MM-DD/
```

Run manually:

```bash
paper-radar-daily
```

View latest candidates:

```bash
less ~/projects/paper-radar/outputs/latest_candidates.md
```

Edit config / taste profile:

```bash
nano ~/projects/paper-radar/config.json
nano ~/projects/paper-radar/CHONGHAN_RESEARCH_PROFILE.md
nano ~/projects/paper-radar/USER_PREFERENCES.md
```

Important rule: this workflow does not access `/home/ubuntu/gdrive` and does not download PDFs by default.
