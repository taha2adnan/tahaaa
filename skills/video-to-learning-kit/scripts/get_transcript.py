#!/usr/bin/env python3
"""Get a clean, timestamped transcript from a YouTube link, a local caption file, or a local media file.

Order of attempts for a URL:
  1. Uploaded (human) subtitles in the requested languages  -> best quality
  2. YouTube auto-generated captions                         -> good, needs de-duplication
  3. Download audio and transcribe with faster-whisper       -> works when there are no captions

Outputs (in --out):
  meta.json        title, channel, url, duration, chapters, description, transcript source and language
  transcript.json  [{"start": sec, "end": sec, "text": str}, ...]
  transcript.md    readable transcript: one paragraph per ~30 s, each with a [mm:ss] stamp
  transcript.srt   standard subtitle file

Usage:
  python get_transcript.py <url | file.vtt | file.srt | file.mp4/.mp3/...> --out ./work
         [--langs ar,en] [--whisper-model small] [--force-whisper]
"""
import argparse
import html
import json
import os
import re
import sys
from pathlib import Path

CAPTION_EXT = {".vtt", ".srt"}
TEXT_EXT = {".txt", ".md"}
MEDIA_EXT = {".mp4", ".mkv", ".webm", ".mov", ".mp3", ".m4a", ".wav", ".ogg", ".opus", ".flac", ".aac"}


# ---------------------------------------------------------------- parsing
def _ts_to_sec(ts: str) -> float:
    ts = ts.strip().replace(",", ".")
    parts = ts.split(":")
    parts = [float(p) for p in parts]
    while len(parts) < 3:
        parts.insert(0, 0.0)
    h, m, s = parts
    return h * 3600 + m * 60 + s


_TAG = re.compile(r"<[^>]+>")
_TIMING = re.compile(r"(\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{3}\s*-->\s*(\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{3}")


def parse_captions(text: str):
    """Parse VTT or SRT into segments. Handles YouTube auto-captions, whose cues repeat
    the previous line ("rolling" captions): a line is kept only the first time it appears
    in sequence, so the transcript reads once, not twice."""
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n"))
    segs = []
    emitted_recent = []  # last few emitted lines, to drop rolling repeats
    for block in blocks:
        lines = [l for l in block.split("\n") if l.strip()]
        idx = next((i for i, l in enumerate(lines) if _TIMING.search(l)), None)
        if idx is None:
            continue
        start_s, end_s = [p.strip().split(" ")[0] for p in lines[idx].split("-->")]
        start, end = _ts_to_sec(start_s), _ts_to_sec(end_s)
        new_lines = []
        for raw in lines[idx + 1:]:
            line = html.unescape(_TAG.sub("", raw)).strip()
            line = re.sub(r"\s+", " ", line)
            if not line or line in emitted_recent:
                continue
            new_lines.append(line)
            emitted_recent.append(line)
            emitted_recent = emitted_recent[-4:]
        if new_lines:
            segs.append({"start": round(start, 2), "end": round(end, 2), "text": " ".join(new_lines)})
    return segs


_STAMP = re.compile(r"^\s*[\(\[]?((?:\d{1,2}:)?\d{1,2}:\d{2})[\)\]]?\s*[-–—:]?\s*(.*)$")


def parse_plain(text: str, total_sec=None):
    """Parse a pasted transcript with timestamps, as copied from YouTube's "Show transcript"
    panel or written by hand. Accepts "(0:00) text", "[00:00] text", "0:00 text", or a stamp
    on its own line with the text on the following lines. Lines before the first stamp are skipped."""
    segs, cur_t, buf = [], None, []

    def push():
        if cur_t is not None and buf:
            segs.append({"start": float(cur_t), "end": None, "text": re.sub(r"\s+", " ", " ".join(buf)).strip()})

    for line in text.replace("\r", "").split("\n"):
        m = _STAMP.match(line)
        if m:
            push()
            cur_t, buf = _ts_to_sec(m.group(1)), ([m.group(2)] if m.group(2).strip() else [])
        elif cur_t is not None and line.strip():
            buf.append(line.strip())
    push()
    for i, sg in enumerate(segs):
        nxt = segs[i + 1]["start"] if i + 1 < len(segs) else (total_sec or sg["start"] + max(5, len(sg["text"].split()) / 2.5))
        sg["end"] = round(nxt, 2)
    return segs


# ---------------------------------------------------------------- writers
def fmt_mmss(sec: float) -> str:
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fmt_srt(sec: float) -> str:
    ms = int(round((sec - int(sec)) * 1000))
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def paragraphs(segs, every=30.0):
    if every <= 0:  # keep the source's own segmentation (pasted transcripts)
        return [(s["start"], s["text"]) for s in segs]
    out, cur, cur_start = [], [], None
    for s in segs:
        if cur_start is None:
            cur_start = s["start"]
        cur.append(s["text"])
        if s["end"] - cur_start >= every:
            out.append((cur_start, " ".join(cur)))
            cur, cur_start = [], None
    if cur:
        out.append((cur_start, " ".join(cur)))
    return out


def write_outputs(segs, meta, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    (out / "transcript.json").write_text(json.dumps(segs, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out / "transcript.srt", "w", encoding="utf-8") as f:
        for i, s in enumerate(segs, 1):
            f.write(f"{i}\n{fmt_srt(s['start'])} --> {fmt_srt(s['end'])}\n{s['text']}\n\n")
    md = [f"# {meta.get('title') or 'Transcript'}", ""]
    if meta.get("url"):
        md.append(f"Source: {meta['url']}  ")
    md.append(f"Transcript source: {meta.get('transcript_source')} ({meta.get('transcript_language')})")
    if meta.get("chapters"):
        md += ["", "## Chapters"]
        md += [f"- [{fmt_mmss(c['start_time'])}] {c['title']}" for c in meta["chapters"]]
    md += ["", "## Transcript", ""]
    every = 0 if meta.get("transcript_source") == "pasted-text" else 30.0
    md += [f"**[{fmt_mmss(t)}]** {p}\n" for t, p in paragraphs(segs, every)]
    (out / "transcript.md").write_text("\n".join(md), encoding="utf-8")
    meta["segments"] = len(segs)
    meta["words"] = sum(len(s["text"].split()) for s in segs)
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- whisper
def whisper(media: Path, model_size: str, lang_hint=None):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("faster-whisper is not installed: pip install faster-whisper  (ffmpeg is also needed)")
    print(f"[whisper] transcribing {media.name} with model '{model_size}' (CPU, int8) ...", file=sys.stderr)
    model = WhisperModel(model_size, device="auto", compute_type="int8")
    it, info = model.transcribe(str(media), language=lang_hint, vad_filter=True)
    segs = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in it]
    return segs, info.language


# ---------------------------------------------------------------- youtube
def from_url(url, out: Path, langs, model_size, force_whisper):
    try:
        import yt_dlp
    except ImportError:
        sys.exit("yt-dlp is not installed: pip install -U yt-dlp")
    out.mkdir(parents=True, exist_ok=True)
    with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True}) as ydl:
        info = ydl.extract_info(url, download=False)
    meta = {
        "url": info.get("webpage_url") or url,
        "id": info.get("id"),
        "title": info.get("title"),
        "channel": info.get("channel") or info.get("uploader"),
        "upload_date": info.get("upload_date"),
        "duration_sec": info.get("duration"),
        "language": info.get("language"),
        "chapters": info.get("chapters") or [],
        "description": info.get("description") or "",
    }

    if not force_whisper:
        for kind, table in (("subtitles-uploaded", info.get("subtitles") or {}),
                            ("captions-auto", info.get("automatic_captions") or {})):
            for lang in langs:
                # exact match first, then a regional variant (en-US, ar-SA ...); skip translated tracks
                keys = [k for k in table if k == lang] or [k for k in table if k.startswith(lang + "-") and "-orig" not in k]
                if kind == "captions-auto":
                    orig = [k for k in table if k.endswith("-orig") and k.startswith(lang)]
                    keys = orig or keys
                if not keys:
                    continue
                key = keys[0]
                opts = {"quiet": True, "skip_download": True, "subtitlesformat": "vtt",
                        "subtitleslangs": [key], "outtmpl": str(out / "subs.%(ext)s"),
                        "writesubtitles": kind == "subtitles-uploaded",
                        "writeautomaticsub": kind == "captions-auto"}
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([url])
                files = sorted(out.glob("subs*.vtt"))
                if files:
                    segs = parse_captions(files[-1].read_text(encoding="utf-8", errors="replace"))
                    if segs:
                        meta.update(transcript_source=kind, transcript_language=key)
                        return segs, meta
        print("[info] no captions in the requested languages; falling back to whisper", file=sys.stderr)

    opts = {"quiet": True, "format": "bestaudio/best", "outtmpl": str(out / "audio.%(ext)s")}
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    audio = next(p for p in out.glob("audio.*"))
    hint = langs[0] if len(langs) == 1 else None
    segs, lang = whisper(audio, model_size, hint)
    meta.update(transcript_source=f"whisper-{model_size}", transcript_language=lang)
    return segs, meta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("--out", default="./work")
    ap.add_argument("--langs", default="ar,en", help="preferred caption languages, in order")
    ap.add_argument("--whisper-model", default="small", help="tiny|base|small|medium|large-v3")
    ap.add_argument("--force-whisper", action="store_true")
    ap.add_argument("--title", help="title to use when the source has none (pasted text, local files)")
    ap.add_argument("--duration", help="video length, e.g. 5:12, when the source does not give it")
    ap.add_argument("--translated-from", help="language code of the original audio, if the transcript is a translation")
    a = ap.parse_args()
    out = Path(a.out)
    langs = [l.strip() for l in a.langs.split(",") if l.strip()]
    src = a.source

    if re.match(r"https?://", src):
        segs, meta = from_url(src, out, langs, a.whisper_model, a.force_whisper)
    else:
        p = Path(src)
        if not p.exists():
            sys.exit(f"not found: {p}")
        meta = {"url": None, "title": p.stem, "chapters": []}
        if p.suffix.lower() in CAPTION_EXT:
            segs = parse_captions(p.read_text(encoding="utf-8", errors="replace"))
            meta.update(transcript_source=f"file{p.suffix}", transcript_language="as-file")
        elif p.suffix.lower() in TEXT_EXT:
            raw = p.read_text(encoding="utf-8", errors="replace")
            dur = _ts_to_sec(a.duration) if a.duration else None
            segs = parse_plain(raw, dur)
            m = re.search(r"https?://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)[\w-]+", raw)
            if m:
                meta["url"] = m.group(0)
            meta.update(transcript_source="pasted-text", transcript_language="as-file")
        elif p.suffix.lower() in MEDIA_EXT:
            segs, lang = whisper(p, a.whisper_model, langs[0] if len(langs) == 1 else None)
            meta.update(transcript_source=f"whisper-{a.whisper_model}", transcript_language=lang)
        else:
            sys.exit(f"unsupported file type: {p.suffix}")

    if not segs:
        sys.exit("no transcript text was found")
    if a.title:
        meta["title"] = a.title
    if a.duration:
        meta["duration_sec"] = int(_ts_to_sec(a.duration))
    elif not meta.get("duration_sec"):
        meta["duration_sec"] = None
        meta["duration_note"] = "unknown; last segment end is estimated from its word count"
    if a.translated_from:
        meta["translated_from"] = a.translated_from
    write_outputs(segs, meta, out)
    print(json.dumps({k: meta.get(k) for k in ("title", "channel", "duration_sec", "transcript_source",
                                                 "transcript_language", "segments", "words")},
                     ensure_ascii=False, indent=2))
    print(f"\nWrote {out}/transcript.md, transcript.json, transcript.srt, meta.json")


if __name__ == "__main__":
    main()
