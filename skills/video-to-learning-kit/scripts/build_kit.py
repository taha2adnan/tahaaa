#!/usr/bin/env python3
"""Render a course or training kit (kit.json) into one self-contained, branded, interactive HTML file.

Usage:
  python build_kit.py kit.json --brand brand.json --out training_kit.html

kit.json  - the content (schema below). Write it in the video's language or the one the user asked for.
brand.json - optional identity: name, logo (URL or path, embedded as data URI), colours, font, footer.
             See ../assets/brand.example.json. Without it a neutral identity is used.

kit.json schema (fields marked ? are optional):
{
  "type": "training-kit" | "course",
  "lang": "ar" | "en" | ...,               # "ar", "fa", "he", "ur" render right-to-left
  "title": str, "subtitle"?: str,
  "source"?: {"title": str, "url": str, "duration_sec"?: int},  # the video; timestamps link into it
  "audience"?: str, "duration"?: str, "prerequisites"?: [str],
  "objectives": [str],                        # overall learning objectives
  "modules": [{
     "title": str, "level"?: str,             # e.g. "Beginner" / "مبتدئ"
     "lessons": [{
        "title": str, "duration"?: str,
        "objectives": [str],
        "video_refs"?: [{"t": seconds, "label": str}],
        "content": str,                       # light markdown: paragraphs, "- " bullets, **bold**, ### heading
        "beyond_video"?: str,                 # material NOT from the video (marked as such in the page)
        "key_points"?: [str],
        "activity"?: {"title": str, "type"?: str, "duration"?: str, "steps": [str], "deliverable"?: str},
        "facilitator_notes"?: str,
        "tool_html"?: str,                    # optional trusted HTML+JS widget (e.g. a calculator), inserted as-is
        "quiz": [{"q": str, "options": [str], "answer": int, "explain"?: str}]
     }]
  }],
  "final_exam"?: [same quiz items],
  "glossary"?: [{"term": str, "def": str}],
  "resources"?: [{"title": str, "url"?: str, "note"?: str}]
}
"""
import argparse
import base64
import html
import json
import mimetypes
import re
import sys
from pathlib import Path

RTL = {"ar", "fa", "he", "ur", "ckb"}

L10N = {
    "ar": dict(objectives="أهداف التعلم", contents="المحتويات", lesson="الدرس", module="الوحدة",
               key_points="النقاط الرئيسية", activity="النشاط", steps="الخطوات", deliverable="المُخرَج",
               quiz="اختبار الدرس", check="تحقّق من الإجابة", correct="إجابة صحيحة", wrong="إجابة غير صحيحة — الصحيح:",
               score="النتيجة", final="الاختبار النهائي", glossary="المصطلحات", resources="المراجع",
               watch="شاهد في الفيديو", beyond="إضافة من خارج الفيديو", notes="ملاحظات للمدرّب",
               audience="الفئة المستهدفة", duration="المدة", prereq="المتطلبات المسبقة", source="المصدر",
               progress="التقدّم", reset="إعادة الاختبارات", print="طباعة", answered="أُجيب عن",
               of="من", course="دورة تدريبية", kit="حقيبة تدريبية"),
    "en": dict(objectives="Learning objectives", contents="Contents", lesson="Lesson", module="Module",
               key_points="Key points", activity="Activity", steps="Steps", deliverable="Deliverable",
               quiz="Lesson quiz", check="Check answer", correct="Correct", wrong="Not quite — correct answer:",
               score="Score", final="Final exam", glossary="Glossary", resources="Resources",
               watch="Watch in video", beyond="Beyond the video", notes="Facilitator notes",
               audience="Audience", duration="Duration", prereq="Prerequisites", source="Source",
               progress="Progress", reset="Reset quizzes", print="Print", answered="Answered",
               of="of", course="Course", kit="Training kit"),
}

DEFAULT_BRAND = {
    "name": "", "logo": "", "primary": "#1f4e79", "secondary": "#c9a227", "accent": "#2e7d32",
    "background": "#f7f7f5", "text": "#1d1d1f",
    "font_ar": "Tajawal", "font_en": "Inter", "footer": "",
    "font_heading_ar": "", "font_heading_en": "",   # optional display fonts for titles
    "cover_style": "bold",                          # "bold" (solid colour) | "light" (white, minimal)
    "ornament": "",                                 # "" | "khatam" (eight-point star pattern)
    "line": "#e3e5e6"
}


def star_svg(color, size=48, opacity=0.18, stroke=1.0):
    """Eight-point star (khatam): two overlapping squares, one turned 45 degrees."""
    c, h = size / 2, size * 0.19
    d = h * 1.4142
    sq = f"M{c-h},{c-h}H{c+h}V{c+h}H{c-h}Z"
    di = f"M{c},{c-d}L{c+d},{c}L{c},{c+d}L{c-d},{c}Z"
    dot = f"M0,0h1.6v1.6H0zM{size-1.6},0h1.6v1.6h-1.6zM0,{size-1.6}h1.6v1.6H0zM{size-1.6},{size-1.6}h1.6v1.6h-1.6z"
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='{size}' height='{size}' viewBox='0 0 {size} {size}'>"
           f"<g fill='none' stroke='{color}' stroke-width='{stroke}' opacity='{opacity}'><path d='{sq}'/><path d='{di}'/>"
           f"<circle cx='{c}' cy='{c}' r='{h*0.45}'/></g><path d='{dot}' fill='{color}' opacity='{opacity}'/></svg>")
    return "url(\"data:image/svg+xml," + svg.replace("#", "%23").replace("<", "%3C").replace(">", "%3E") + "\")"


def brand_css(b):
    """Extra CSS for the optional light cover and ornament."""
    css = []
    hf = b.get("_heading_font")
    if hf:
        css.append(f'h1,h2,h3,.lesson h3{{font-family:"{hf}",serif;font-weight:700;letter-spacing:.01em}}')
    if b.get("cover_style") == "light":
        css.append(".cover{background:#fff;color:var(--tx);border-bottom:1px solid var(--line)}"
                   ".cover h1{color:var(--p)} .cover p.sub{color:#6b7075}"
                   ".kind{background:transparent;color:var(--p);border:1px solid var(--p);font-weight:600}"
                   ".facts div{background:var(--bg);border:1px solid var(--line)} .facts a{color:var(--p)}"
                   ".logo{background:transparent;padding:0}"
                   ".bar{border-bottom:1px solid var(--line)} h2{border-bottom:1px solid var(--line)}"
                   ".lvl{background:color-mix(in srgb,var(--p) 12%,#fff);color:var(--p)}"
                   ".lesson,.toc{box-shadow:none;border:1px solid var(--line)}")
    if b.get("cover_style") == "apple":
        # Apple-style theme, from the apple-design (HIG tokens) and apple-motion skills:
        # system font first, grouped gray background, white rounded cards, glass toolbar,
        # size-specific tracking (never on Arabic: letter-spacing breaks letter joining),
        # pill buttons with press feedback, ease-out motion, reduced-motion and dark mode.
        rtl = b.get("_rtl")
        track_l = "0" if rtl else "-0.025em"
        track_m = "0" if rtl else "-0.015em"
        css.append(
            ":root{--grp:#f5f5f7;--cell:#fff;--lab2:rgba(60,60,67,.72);--sep:rgba(60,60,67,.18);"
            "--inset:#f5f5f7;--ok:#248a3d;--bad:#d70015;--fill2:rgba(120,120,128,.12);--ease:cubic-bezier(.23,1,.32,1);--r-lg:22px;--r-md:14px}"
            f'body{{font-family:-apple-system,BlinkMacSystemFont,system-ui,"{b["_body_font"]}","Segoe UI",sans-serif;'
            "background:var(--grp);font-size:1.0625rem;line-height:1.6;-webkit-font-smoothing:antialiased}"
            "h1,h2,h3,.lesson h3{font-family:inherit;font-optical-sizing:auto}"
            ".cover{background:var(--cell);color:var(--tx);padding:72px 24px 56px;border:0}"
            f".cover h1{{color:var(--tx);font-size:clamp(2.2rem,5vw,3.5rem);line-height:1.08;letter-spacing:{track_l};font-weight:700;margin:.35em 0 .3em}}"
            ".cover p.sub{color:var(--lab2);font-size:1.25rem;line-height:1.45;max-width:46em}"
            ".kind{background:transparent;color:var(--p);border:0;padding:0;font-weight:600;font-size:.95rem;border-radius:0}"
            ".logo{background:transparent;padding:0;max-height:44px}"
            ".facts{gap:0;margin-top:36px;background:var(--grp);border-radius:var(--r-md);overflow:hidden}"
            ".facts div{background:transparent;border:0;border-radius:0;padding:14px 18px;border-inline-start:1px solid var(--sep)}"
            ".facts div:first-child{border-inline-start:0} .facts b{color:var(--lab2);opacity:1;font-weight:500;font-size:.8rem}"
            ".facts a{color:var(--p)}"
            ".bar{background:rgba(255,255,255,.72);-webkit-backdrop-filter:blur(20px) saturate(180%);backdrop-filter:blur(20px) saturate(180%);"
            "border-bottom:.5px solid var(--sep);padding:10px 24px}"
            ".bar .prog{height:6px;background:var(--fill2)} .bar .prog i{background:var(--p);transition:width .5s var(--ease)}"
            ".layout{max-width:980px;padding:32px 20px}"
            f"h2{{color:var(--tx);border:0;font-size:clamp(1.6rem,3vw,2.1rem);line-height:1.15;letter-spacing:{track_m};font-weight:700;margin:2.2em 0 .6em}}"
            ".toc,.lesson{background:var(--cell);border:0;border-radius:var(--r-lg);box-shadow:none;padding:28px 32px}"
            ".toc a{text-decoration:none} .toc .tm{font-weight:600}"
            ".lesson header .num{color:var(--lab2);font-weight:500;text-transform:none}"
            f".lesson h3{{color:var(--tx);font-size:1.6rem;line-height:1.2;letter-spacing:{track_m};font-weight:700;margin:.15em 0 .2em}}"
            ".dur{color:var(--lab2);opacity:1}"
            ".box{border:0;background:var(--inset);border-radius:var(--r-md);padding:14px 20px}"
            ".box h4{font-size:.8rem;font-weight:600;color:var(--lab2);text-transform:uppercase;letter-spacing:.04em}"
            ".activity{background:color-mix(in srgb,var(--a) 10%,var(--cell))} .beyond{background:color-mix(in srgb,var(--p) 6%,var(--cell))}"
            ".quiz{background:transparent;padding:0}"
            ".q{border:0;background:var(--inset);border-radius:var(--r-md);padding:16px 18px}"
            ".opt{background:var(--cell);border-radius:0;margin:0;padding:12px 14px;border-bottom:.5px solid var(--sep);"
            "transition:background-color .2s var(--ease)}"
            ".opt:first-of-type{border-radius:12px 12px 0 0} .opt:last-of-type{border-radius:0 0 12px 12px;border-bottom:0}"
            ".opt:hover{background:#fafafa} .opt input{accent-color:var(--p)}"
            ".opt.ok{outline:0;background:color-mix(in srgb,var(--ok) 12%,var(--cell));border-inline-start:3px solid var(--ok)}"
            ".opt.bad{outline:0;background:color-mix(in srgb,var(--bad) 12%,var(--cell));border-inline-start:3px solid var(--bad)}"
            ".btn{border-radius:999px;padding:9px 20px;font-weight:600;font-size:.95rem;"
            "transition:transform .16s var(--ease),background-color .2s var(--ease)}"
            ".btn:active{transform:scale(.97)} .btn.ghost{border:0;background:var(--fill2);color:var(--p)}"
            ".q .check{margin-top:12px}"
            ".fb{animation:fbIn .35s var(--ease)} .fb.ok{color:var(--ok)} .fb.bad{color:var(--bad)}"
            "@keyframes fbIn{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}"
            ".chip{background:var(--fill2);color:var(--p);font-weight:500}"
            ".lvl{background:var(--fill2);color:var(--lab2);font-weight:500}"
            "footer{color:var(--lab2);opacity:1}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}"
            "@media (prefers-color-scheme:dark){:root{--grp:#000;--cell:#1c1c1e;--lab2:rgba(235,235,245,.6);--sep:rgba(84,84,88,.6);"
            "--fill2:rgba(120,120,128,.24);--tx:#f5f5f7;--bg:#000;--inset:#2c2c2e;--ok:#30d158;--bad:#ff6961}"
            ".bar{background:rgba(28,28,30,.72)} .opt:hover{background:#2c2c2e}"
            ".opt{background:#1c1c1e}"
            ".activity{background:color-mix(in srgb,var(--a) 16%,#2c2c2e)} .beyond{background:color-mix(in srgb,var(--p) 16%,#2c2c2e)}"
            "a,.facts a,.kind,.chip{color:color-mix(in srgb,var(--p) 55%,#fff)} .btn{background:var(--p)}}"
            "@media print{.cover{padding:32px 0}.toc,.lesson{border:1px solid #ddd}}")
    if b.get("ornament") == "khatam":
        side = "left" if b.get("_rtl") else "right"
        css.append(f".cover{{position:relative;overflow:hidden}}"
                   f".cover::after{{content:'';position:absolute;top:0;bottom:0;{side}:0;width:42%;pointer-events:none;"
                   f"background:{star_svg(b['primary'], 64, .13 if b.get('cover_style') == 'apple' else .22)};background-size:64px;"
                   f"-webkit-mask-image:linear-gradient(to {side},transparent,#000 75%);mask-image:linear-gradient(to {side},transparent,#000 75%)}}"
                   f".cover .wrap{{position:relative;z-index:1}}"
                   + ("" if b.get("cover_style") == "apple" else
                   f"section.module>h2::before{{content:'';display:inline-block;width:20px;height:20px;margin-inline-end:10px;vertical-align:-3px;"
                   f"background:{star_svg(b['primary'], 20, 1, 1.5)} no-repeat center/contain}}")+
                   f".toc h2 .ico,section.module>h2 .ico{{display:none}}"
                   f"footer{{position:relative;padding-top:40px}}"
                   f"footer::before{{content:'';position:absolute;top:12px;left:50%;width:120px;height:16px;transform:translateX(-50%);"
                   f"background:{star_svg(b['primary'], 16, .6)} repeat-x center/16px}}")
    return "".join(css)


def esc(s):
    return html.escape(str(s or ""), quote=True)


def inline(s):
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<em>\1</em>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def md(text):
    """Very small markdown: ### headings, - / * / 1. lists, blank-line paragraphs, **bold**, `code`."""
    out, in_ul, in_ol = [], False, False

    def close():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
        if in_ol:
            out.append("</ol>")
        in_ul = in_ol = False

    para = []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    for line in str(text or "").split("\n"):
        st = line.strip()
        if not st:
            flush(); close(); continue
        if st.startswith("#"):
            flush(); close()
            out.append(f"<h4>{inline(st.lstrip('#').strip())}</h4>")
        elif re.match(r"^[-*•]\s+", st):
            flush()
            if not in_ul:
                close(); out.append("<ul>"); in_ul = True
            out.append("<li>" + inline(re.sub(r"^[-*•]\s+", "", st)) + "</li>")
        elif re.match(r"^\d+[.)]\s+", st):
            flush()
            if not in_ol:
                close(); out.append("<ol>"); in_ol = True
            out.append("<li>" + inline(re.sub(r"^\d+[.)]\s+", "", st)) + "</li>")
        else:
            close(); para.append(st)
    flush(); close()
    return "\n".join(out)


def mmss(t):
    t = int(t); h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def video_link(url, t):
    if not url:
        return None
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}t={int(t)}s"


def logo_src(logo, base: Path):
    if not logo:
        return ""
    if re.match(r"^(https?:|data:)", logo):
        return logo
    p = (base / logo) if not Path(logo).is_absolute() else Path(logo)
    if not p.exists():
        print(f"[warn] logo not found: {p}", file=sys.stderr)
        return ""
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def quiz_html(items, qid_prefix, T):
    parts = []
    for i, q in enumerate(items):
        qid = f"{qid_prefix}-{i}"
        opts = "".join(
            f'<label class="opt"><input type="radio" name="{qid}" value="{j}"> <span>{inline(o)}</span></label>'
            for j, o in enumerate(q["options"]))
        parts.append(
            f'<div class="q" data-qid="{qid}" data-answer="{int(q["answer"])}">'
            f'<p class="qtext"><b>{i + 1}.</b> {inline(q["q"])}</p>{opts}'
            f'<template class="explain">{inline(q.get("explain", ""))}</template>'
            f'<template class="correct">{inline(q["options"][int(q["answer"])])}</template>'
            f'<button class="btn check" type="button">{T["check"]}</button><div class="fb" aria-live="polite"></div></div>')
    return "".join(parts)


def build(kit, brand, base: Path):
    lang = kit.get("lang", "en")
    T = L10N.get(lang, L10N["en"])
    rtl = lang in RTL
    b = {**DEFAULT_BRAND, **(brand or {})}
    font = b["font_ar"] if rtl else b["font_en"]
    b["_rtl"] = rtl
    b["_body_font"] = b["font_ar"] if rtl else b["font_en"]
    b["_heading_font"] = (b.get("font_heading_ar") if rtl else b.get("font_heading_en")) or ""
    src = kit.get("source") or {}
    url = src.get("url")
    kind = T["kit"] if kit.get("type") == "training-kit" else T["course"]

    # ---- table of contents and body
    toc, body, n = [], [], 0
    for mi, mod in enumerate(kit.get("modules", []), 1):
        lvl = f'<span class="lvl">{esc(mod["level"])}</span>' if mod.get("level") else ""
        toc.append(f'<li class="tm"><a href="#m{mi}">{T["module"]} {mi}: {esc(mod["title"])}</a> {lvl}<ol>')
        body.append(f'<section class="module" id="m{mi}"><h2>{T["module"]} {mi}: {esc(mod["title"])} {lvl}</h2>')
        for li, les in enumerate(mod.get("lessons", []), 1):
            n += 1
            lid = f"l{mi}-{li}"
            toc.append(f'<li><a href="#{lid}">{esc(les["title"])}</a></li>')
            meta = f'<span class="dur">⏱ {esc(les["duration"])}</span>' if les.get("duration") else ""
            refs = ""
            if les.get("video_refs"):
                chips = []
                for r in les["video_refs"]:
                    link = video_link(url, r["t"])
                    lab = f'▶ {mmss(r["t"])} — {esc(r.get("label", ""))}'
                    chips.append(f'<a class="chip" target="_blank" rel="noopener" href="{esc(link)}">{lab}</a>' if link
                                 else f'<span class="chip">{lab}</span>')
                refs = f'<div class="refs"><b>{T["watch"]}:</b> {"".join(chips)}</div>'
            objs = "".join(f"<li>{inline(o)}</li>" for o in les.get("objectives", []))
            kp = "".join(f"<li>{inline(k)}</li>" for k in les.get("key_points", []))
            objs_box = f'<div class="box"><h4>🎯 {T["objectives"]}</h4><ul>{objs}</ul></div>' if objs else ""
            kp_box = f'<div class="box"><h4>📌 {T["key_points"]}</h4><ul>{kp}</ul></div>' if kp else ""
            act = ""
            if les.get("activity"):
                a = les["activity"]
                steps = "".join(f"<li>{inline(s)}</li>" for s in a.get("steps", []))
                extra = " · ".join(x for x in [esc(a.get("type", "")), esc(a.get("duration", ""))] if x)
                deliv = f'<p><b>{T["deliverable"]}:</b> {inline(a["deliverable"])}</p>' if a.get("deliverable") else ""
                act = (f'<div class="box activity"><h4>🛠 {T["activity"]}: {esc(a.get("title", ""))}'
                       f'{" <small>(" + extra + ")</small>" if extra else ""}</h4><ol>{steps}</ol>{deliv}</div>')
            beyond = (f'<div class="box beyond"><h4>➕ {T["beyond"]}</h4>{md(les["beyond_video"])}</div>'
                      if les.get("beyond_video") else "")
            tool = f'<div class="box tool">{les["tool_html"]}</div>' if les.get("tool_html") else ""
            notes = (f'<details class="box notes"><summary>{T["notes"]}</summary>{md(les["facilitator_notes"])}</details>'
                     if les.get("facilitator_notes") else "")
            quiz = (f'<div class="box quiz" data-quiz="{lid}"><h4>✅ {T["quiz"]}</h4>'
                    f'{quiz_html(les.get("quiz", []), lid, T)}<p class="qscore"></p></div>' if les.get("quiz") else "")
            body.append(
                f'<article class="lesson" id="{lid}"><header><span class="num">{T["lesson"]} {n}</span>'
                f'<h3>{esc(les["title"])}</h3>{meta}</header>'
                f'{objs_box}'
                f'{refs}<div class="content">{md(les.get("content", ""))}</div>{beyond}'
                f'{kp_box}'
                f'{act}{tool}{notes}{quiz}</article>')
        toc.append("</ol></li>")
        body.append("</section>")

    if kit.get("final_exam"):
        toc.append(f'<li class="tm"><a href="#final">{T["final"]}</a></li>')
        body.append(f'<section class="module" id="final"><h2><span class="ico">🏁 </span>{T["final"]}</h2><div class="box quiz" data-quiz="final">'
                    f'{quiz_html(kit["final_exam"], "final", T)}<p class="qscore"></p></div></section>')
    if kit.get("glossary"):
        toc.append(f'<li class="tm"><a href="#glossary">{T["glossary"]}</a></li>')
        rows = "".join(f"<dt>{esc(g['term'])}</dt><dd>{inline(g['def'])}</dd>" for g in kit["glossary"])
        body.append(f'<section class="module" id="glossary"><h2>{T["glossary"]}</h2><dl>{rows}</dl></section>')
    if kit.get("resources"):
        toc.append(f'<li class="tm"><a href="#resources">{T["resources"]}</a></li>')
        rows = "".join(
            (f'<li><a href="{esc(r["url"])}" target="_blank" rel="noopener">{esc(r["title"])}</a>' if r.get("url")
             else f"<li>{esc(r['title'])}") + (f" — {inline(r['note'])}" if r.get("note") else "") + "</li>"
            for r in kit["resources"])
        body.append(f'<section class="module" id="resources"><h2>{T["resources"]}</h2><ul>{rows}</ul></section>')

    facts = []
    if kit.get("audience"):
        facts.append(f'<div><b>{T["audience"]}</b><span>{esc(kit["audience"])}</span></div>')
    if kit.get("duration"):
        facts.append(f'<div><b>{T["duration"]}</b><span>{esc(kit["duration"])}</span></div>')
    if kit.get("prerequisites"):
        facts.append(f'<div><b>{T["prereq"]}</b><span>{"، ".join(map(esc, kit["prerequisites"])) if rtl else ", ".join(map(esc, kit["prerequisites"]))}</span></div>')
    if src.get("title"):
        s = f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(src["title"])}</a>' if url else esc(src["title"])
        facts.append(f'<div><b>{T["source"]}</b><span>{s}</span></div>')

    logo = logo_src(b.get("logo"), base)
    logo_html = f'<img class="logo" src="{esc(logo)}" alt="{esc(b["name"])}">' if logo else ""
    objectives = "".join(f"<li>{inline(o)}</li>" for o in kit.get("objectives", []))
    fonts_q = "&".join(f"family={f.replace(' ', '+')}:wght@400;700" for f in {b['font_ar'], b['font_en'], b.get('font_heading_ar'), b.get('font_heading_en')} if f)

    return f"""<!DOCTYPE html>
<html lang="{esc(lang)}" dir="{'rtl' if rtl else 'ltr'}">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(kit['title'])}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?{fonts_q}&display=swap" rel="stylesheet">
<style>
:root{{--line:{b.get('line', '#e3e5e6')};--p:{b['primary']};--s:{b['secondary']};--a:{b['accent']};--bg:{b['background']};--tx:{b['text']};}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:"{font}",system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;background:var(--bg);color:var(--tx);line-height:1.75}}
a{{color:var(--p)}}
.cover{{background:linear-gradient(135deg,var(--p),color-mix(in srgb,var(--p) 70%,#000));color:#fff;padding:48px 24px 40px}}
.cover .wrap{{max-width:1000px;margin:auto}}
.logo{{max-height:64px;margin-bottom:16px;background:#fff;padding:6px;border-radius:8px}}
.kind{{display:inline-block;background:var(--s);color:#111;padding:2px 12px;border-radius:99px;font-weight:700;font-size:.85rem}}
.cover h1{{font-size:2.2rem;margin:.4em 0 .2em;line-height:1.3}}
.cover p.sub{{opacity:.9;font-size:1.1rem;margin:0}}
.facts{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-top:24px}}
.facts div{{background:rgba(255,255,255,.12);border-radius:10px;padding:10px 14px}}
.facts b{{display:block;font-size:.8rem;opacity:.8}} .facts a{{color:#fff}}
.bar{{position:sticky;top:0;z-index:5;background:#fff;border-bottom:3px solid var(--s);padding:8px 24px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}}
.bar .prog{{flex:1;min-width:160px;height:10px;background:#eee;border-radius:99px;overflow:hidden}}
.bar .prog i{{display:block;height:100%;width:0;background:var(--a);transition:width .3s}}
.layout{{max-width:1000px;margin:auto;padding:24px}}
.toc{{background:#fff;border-radius:14px;padding:16px 24px;box-shadow:0 1px 4px rgba(0,0,0,.06)}}
.toc ol{{margin:.2em 0}} .toc .tm{{margin:.4em 0;font-weight:700}} .toc .tm ol{{font-weight:400}}
.lvl{{font-size:.75rem;background:var(--s);color:#111;padding:1px 8px;border-radius:99px;vertical-align:middle}}
h2{{color:var(--p);border-bottom:2px solid var(--s);padding-bottom:6px;margin-top:2em}}
.lesson{{background:#fff;border-radius:14px;padding:20px 24px;margin:18px 0;box-shadow:0 1px 4px rgba(0,0,0,.06)}}
.lesson header .num{{color:var(--a);font-weight:700;font-size:.85rem}}
.lesson h3{{margin:.1em 0;color:var(--p)}} .dur{{font-size:.85rem;opacity:.7}}
.box{{border-inline-start:4px solid var(--p);background:color-mix(in srgb,var(--p) 5%,#fff);padding:8px 16px;border-radius:8px;margin:14px 0}}
.box h4{{margin:.4em 0}}
.activity{{border-color:var(--a);background:color-mix(in srgb,var(--a) 6%,#fff)}}
.beyond{{border-color:var(--s);background:color-mix(in srgb,var(--s) 10%,#fff)}}
.notes summary{{cursor:pointer;font-weight:700}}
.refs{{margin:10px 0}} .chip{{display:inline-block;margin:3px;padding:3px 10px;border-radius:99px;background:#eef3f8;text-decoration:none;font-size:.88rem}}
.quiz{{border-color:var(--s)}}
.q{{margin:12px 0;padding:10px 12px;background:#fff;border:1px solid #e6e6e6;border-radius:10px}}
.opt{{display:block;padding:6px 10px;margin:4px 0;border-radius:8px;cursor:pointer}} .opt:hover{{background:#f3f3f3}}
.opt.ok{{background:#e6f4ea;outline:2px solid #2e7d32}} .opt.bad{{background:#fdecea;outline:2px solid #c62828}}
.btn{{background:var(--p);color:#fff;border:0;border-radius:8px;padding:6px 14px;cursor:pointer;font:inherit}}
.btn.ghost{{background:transparent;color:var(--p);border:1px solid var(--p)}}
.fb{{margin-top:6px;font-weight:700}} .fb.ok{{color:#2e7d32}} .fb.bad{{color:#c62828}} .fb small{{display:block;font-weight:400;color:var(--tx)}}
.qscore{{font-weight:700;color:var(--p)}}
dl dt{{font-weight:700;color:var(--p);margin-top:8px}} dl dd{{margin-inline-start:0}}
footer{{text-align:center;padding:24px;opacity:.7;font-size:.85rem}}
{brand_css(b)}
@media print{{.bar,.btn{{display:none}} .lesson{{break-inside:avoid-page;box-shadow:none}} details{{display:block}} .cover{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
</style>
</head>
<body>
<div class="cover"><div class="wrap">{logo_html}<br><span class="kind">{kind}{(' · ' + esc(b['name'])) if b['name'] else ''}</span>
<h1>{esc(kit['title'])}</h1>{f'<p class="sub">{esc(kit["subtitle"])}</p>' if kit.get('subtitle') else ''}
<div class="facts">{''.join(facts)}</div></div></div>
<div class="bar"><b>{T['progress']}</b><div class="prog"><i id="progbar"></i></div><span id="progtxt"></span>
<button class="btn ghost" type="button" onclick="resetAll()">{T['reset']}</button>
<button class="btn ghost" type="button" onclick="window.print()">{T['print']}</button></div>
<main class="layout">
<div class="toc"><h2 style="margin-top:.3em"><span class="ico">🎯 </span>{T['objectives']}</h2><ul>{objectives}</ul>
<h2>{T['contents']}</h2><ol>{''.join(toc)}</ol></div>
{''.join(body)}
</main>
<footer>{esc(b.get('footer') or b.get('name') or '')}</footer>
<script>
const T={json.dumps({k: T[k] for k in ('correct', 'wrong', 'score', 'answered', 'of')}, ensure_ascii=False)};
const KEY='kit:'+location.pathname+':'+{json.dumps(kit['title'], ensure_ascii=False)};
let state=JSON.parse(localStorage.getItem(KEY)||'{{}}');
function save(){{localStorage.setItem(KEY,JSON.stringify(state))}}
function render(q){{
  const id=q.dataset.qid, st=state[id]; const fb=q.querySelector('.fb');
  q.querySelectorAll('.opt').forEach(o=>o.classList.remove('ok','bad'));
  if(st===undefined){{fb.textContent='';fb.className='fb';return}}
  const ans=+q.dataset.answer, opts=q.querySelectorAll('.opt');
  opts[ans].classList.add('ok'); if(st!==ans) opts[st].classList.add('bad');
  opts[st].querySelector('input').checked=true;
  fb.className='fb '+(st===ans?'ok':'bad');
  const ex=q.querySelector('template.explain').innerHTML, ct=q.querySelector('template.correct').innerHTML;
  fb.innerHTML=(st===ans?'✔ '+T.correct:'✘ '+T.wrong+' '+ct)+(ex.trim()?'<small>'+ex+'</small>':'');
}}
function scores(){{
  let done=0,total=0;
  document.querySelectorAll('[data-quiz]').forEach(box=>{{
    const qs=box.querySelectorAll('.q'); let c=0,a=0;
    qs.forEach(q=>{{const s=state[q.dataset.qid]; if(s!==undefined){{a++; if(s===+q.dataset.answer)c++;}}}});
    total+=qs.length; done+=a;
    box.querySelector('.qscore').textContent=a?`${{T.score}}: ${{c}} ${{T.of}} ${{qs.length}}`:'';
  }});
  document.getElementById('progbar').style.width=(total?100*done/total:0)+'%';
  document.getElementById('progtxt').textContent=`${{T.answered}} ${{done}} ${{T.of}} ${{total}}`;
}}
document.querySelectorAll('.q').forEach(q=>{{
  q.querySelector('.check').addEventListener('click',()=>{{
    const sel=q.querySelector('input:checked'); if(!sel)return;
    state[q.dataset.qid]=+sel.value; save(); render(q); scores();
  }});
  render(q);
}});
function resetAll(){{state={{}};save();document.querySelectorAll('.q').forEach(q=>{{q.querySelectorAll('input').forEach(i=>i.checked=false);render(q)}});scores()}}
scores();
</script>
</body></html>"""


def css_snippet(brand, rtl):
    """Brand CSS for hand-written pages (explainer etc.): fonts link, :root variables, ornament."""
    b = {**DEFAULT_BRAND, **(brand or {})}
    b["_rtl"] = rtl
    b["_body_font"] = b["font_ar"] if rtl else b["font_en"]
    b["_heading_font"] = (b.get("font_heading_ar") if rtl else b.get("font_heading_en")) or ""
    fams = [f for f in {b["font_ar"], b["font_en"], b.get("font_heading_ar"), b.get("font_heading_en")} if f]
    q = "&".join(f"family={f.replace(' ', '+')}:wght@400;600;700" for f in fams)
    body = b["font_ar"] if rtl else b["font_en"]
    return (f'<link href="https://fonts.googleapis.com/css2?{q}&display=swap" rel="stylesheet">\n<style>\n'
            f":root{{--p:{b['primary']};--s:{b['secondary']};--a:{b['accent']};--bg:{b['background']};"
            f"--tx:{b['text']};--line:{b.get('line', '#e3e5e6')}}}\n"
            f'body{{font-family:"{body}",system-ui,sans-serif;background:var(--bg);color:var(--tx)}}\n'
            f"/* use class=\"cover\" on the hero and wrap its content in class=\"wrap\"; module headings as section.module>h2 */\n"
            f".cover{{background:#fff}}\n{brand_css(b)}\n</style>")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    if len(sys.argv) > 1 and sys.argv[1] == "--print-css":
        ap.add_argument("--print-css", action="store_true")
        ap.add_argument("--brand", required=True)
        ap.add_argument("--rtl", action="store_true")
        a = ap.parse_args()
        print(css_snippet(json.loads(Path(a.brand).read_text(encoding="utf-8")), a.rtl))
        return
    ap.add_argument("kit")
    ap.add_argument("--brand")
    ap.add_argument("--out", default="training_kit.html")
    a = ap.parse_args()
    kit_path = Path(a.kit)
    kit = json.loads(kit_path.read_text(encoding="utf-8"))
    brand, base = None, kit_path.parent
    if a.brand:
        bp = Path(a.brand)
        brand, base = json.loads(bp.read_text(encoding="utf-8")), bp.parent
    # validate quizzes so a bad answer index fails loudly instead of producing a broken page
    problems = []
    items = [(f"final #{i+1}", q) for i, q in enumerate(kit.get("final_exam", []))]
    for m in kit.get("modules", []):
        for l in m.get("lessons", []):
            items += [(f"{l['title']} #{i+1}", q) for i, q in enumerate(l.get("quiz", []))]
            if not l.get("quiz"):
                problems.append(f"lesson without quiz: {l['title']}")
    for where, q in items:
        if not (0 <= int(q.get("answer", -1)) < len(q.get("options", []))):
            problems.append(f"bad answer index: {where}")
    dur = (kit.get("source") or {}).get("duration_sec")
    for m in kit.get("modules", []):
        for l in m.get("lessons", []):
            if 0 < len(l.get("quiz", [])) < 3:
                problems.append(f"fewer than 3 quiz questions: {l['title']}")
            if kit.get("type") == "training-kit":
                if not l.get("activity"):
                    problems.append(f"training-kit lesson without activity: {l['title']}")
                if not l.get("facilitator_notes"):
                    problems.append(f"training-kit lesson without facilitator notes: {l['title']}")
            for r in l.get("video_refs", []):
                if dur and r.get("t", 0) > dur:
                    problems.append(f"video_ref {r['t']}s beyond video length ({dur}s): {l['title']}")
    if len(items) >= 6:
        from collections import Counter
        c = Counter(int(q.get("answer", -1)) for _, q in items)
        top, n = c.most_common(1)[0]
        if n / len(items) > 0.5:
            problems.append(f"answer position {top} is correct in {n}/{len(items)} questions; vary it")
    for p in problems:
        print("[warn]", p, file=sys.stderr)
    Path(a.out).write_text(build(kit, brand, base), encoding="utf-8")
    n_lessons = sum(len(m.get("lessons", [])) for m in kit.get("modules", []))
    print(f"Wrote {a.out}: {len(kit.get('modules', []))} modules, {n_lessons} lessons, {len(items)} quiz questions")


if __name__ == "__main__":
    main()
