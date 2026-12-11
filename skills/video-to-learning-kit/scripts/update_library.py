#!/usr/bin/env python3
"""Add a processed video to the user's learning library and rebuild library/index.html.

Usage:
  python update_library.py <video output folder> --library ./library

The output folder is the one that holds the deliverables (summary.md, training_kit.html, ...)
and work/meta.json. The library keeps library.json (one entry per video, keyed by folder) and an
index.html that links every deliverable, newest first, with a search box. Run it after each video.
"""
import argparse, datetime, html, json, os, re
from pathlib import Path

LABELS = {"summary.md": "Summary", "explainer.html": "Explainer", "course.html": "Course",
          "training_kit.html": "Training kit", "content_plan.md": "Content plan",
          "content_plan.csv": "Plan (CSV)", "ideas_beyond.md": "New ideas",
          "scripts_in_my_style.md": "Scripts", "storyboard.md": "Storyboard",
          "transcript.md": "Transcript", "slides.pptx": "Slides", "references.md": "References"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("--library", default="./library")
    a = ap.parse_args()
    folder, lib = Path(a.folder).resolve(), Path(a.library).resolve()
    lib.mkdir(parents=True, exist_ok=True)
    meta_p = folder / "work" / "meta.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
    db_p = lib / "library.json"
    db = json.loads(db_p.read_text(encoding="utf-8")) if db_p.exists() else {}
    files = [f.name for f in sorted(folder.iterdir()) if f.is_file() and f.name in LABELS or f.suffix == ".mp4"]
    summary = ""
    if (folder / "summary.md").exists():
        txt = (folder / "summary.md").read_text(encoding="utf-8")
        m = re.search(r"##[^\n]*\n+(.+?)(\n\n|\n#)", txt, re.S)
        summary = re.sub(r"[*_`#>]|\[(\d+:)?\d+:\d+\]", "", (m.group(1) if m else "")).strip()
        summary = re.sub(r"\s+", " ", summary)
        if len(summary) > 300:
            summary = summary[:300].rsplit(" ", 1)[0] + "…"
    db[str(folder)] = {"title": meta.get("title") or folder.name, "url": meta.get("url"),
                       "channel": meta.get("channel"), "added": datetime.date.today().isoformat(),
                       "files": files, "summary": summary}
    db_p.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    cards = []
    for path, e in sorted(db.items(), key=lambda kv: kv[1]["added"], reverse=True):
        rel = os.path.relpath(path, lib)
        links = " ".join(f'<a href="{html.escape(rel)}/{html.escape(f)}">{LABELS.get(f, f)}</a>' for f in e["files"])
        src = f' · <a href="{html.escape(e["url"])}">▶ video</a>' if e.get("url") else ""
        cards.append(f'<div class="card"><h3>{html.escape(e["title"])}</h3><p class="m">{e["added"]}'
                     f'{" · " + html.escape(e["channel"]) if e.get("channel") else ""}{src}</p>'
                     f'<p>{html.escape(e["summary"])}</p><p class="l">{links}</p></div>')
    (lib / "index.html").write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Learning library</title>
<style>body{{font-family:system-ui,Tahoma,sans-serif;max-width:900px;margin:auto;padding:20px;background:#f7f7f5}}
.card{{background:#fff;border-radius:12px;padding:12px 18px;margin:12px 0;box-shadow:0 1px 3px #0001;unicode-bidi:plaintext}}
.m{{opacity:.6;font-size:.85rem}} .l a{{display:inline-block;margin:2px 4px;padding:2px 10px;background:#eef3f8;border-radius:99px;text-decoration:none}}
input{{width:100%;padding:10px;font:inherit;border-radius:8px;border:1px solid #ccc}}</style></head><body>
<h1>Learning library ({len(db)})</h1><input placeholder="Search / بحث" oninput="for(const c of document.querySelectorAll('.card'))c.style.display=c.textContent.toLowerCase().includes(this.value.toLowerCase())?'':'none'">
{''.join(cards)}</body></html>""", encoding="utf-8")
    print(f"Library: {len(db)} videos -> {lib/'index.html'}")


if __name__ == "__main__":
    main()
