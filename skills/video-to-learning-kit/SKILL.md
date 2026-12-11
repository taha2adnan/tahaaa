---
name: video-to-learning-kit
description: Turn a YouTube link (or a local video, audio or caption file) into a full learning and content package. It produces a timestamped transcript (yt-dlp captions, falling back to faster-whisper), a summary, an HTML explainer page, a zero-to-expert course, a branded interactive training kit (objectives, lessons, activities, a quiz after each lesson), a 30-day reels content plan with hooks and CTAs, scripts written in the user's own style, and a motion-graphics video storyboard/render via HyperFrames. Use this skill whenever the user shares a YouTube/video link and wants to learn from it, transcribe it, summarise it, teach it, train a team with it, turn it into a course, quiz, lesson plan or حقيبة تدريبية, or repurpose it into social content. Also use it when they write in Arabic, e.g. "فرّغ هالفيديو", "اعملي ملخص", "حوّل الفيديو لحقيبة تدريبية", "خطة محتوى من هالفيديو", even if they don't name every output.
---

# Video → learning kit

One video in; a set of files the user can use straight away out. The transcript is the foundation:
every output is built from it and points back to it with `[mm:ss]` timestamps, so nothing is
invented and anyone can check a claim against the video.

## 0. Decide what to produce

Read the request and pick deliverables. If the user only pastes a link with something like "make
everything" / "اعمل كل شي", produce the **standard pack**: transcript, summary, explainer page,
training kit with quizzes, 30-day content plan, new ideas beyond the video. Two outputs need something only the user has, so
offer them rather than guess:

- **Scripts in my style:** needs 2–3 of the user's own scripts.
- **Motion-graphics video:** needs HyperFrames installed (see `references/motion.md`).

Also settle two things, asking only if the request doesn't say:
- **Output language.** Default: the language the user wrote in. Arabic outputs use Modern
  Standard Arabic unless the user asks for a dialect.
- **Brand identity.** Look for a `brand.json` in the working folder. If there is none and they asked
  for "my identity / بهويتي", ask for name, logo file, 2–3 colours and a font, then save their
  answers as `brand.json` (format: `assets/brand.example.json`) so later runs reuse them. Otherwise
  use the neutral default.
  brand.json also takes `cover_style` ("bold", "light", or "apple": Apple-like system type,
  grouped cards, glass toolbar, dark mode and reduced motion), `ornament` ("khatam": a subtle
  eight-point-star band, or ""), and heading fonts `font_heading_ar` / `font_heading_en`.

Put everything in one output folder named after the video (e.g. `out/<short-title>/`), with the
working files in `out/<short-title>/work/`.

## 1. Transcript

```bash
pip install -U yt-dlp faster-whisper      # once; ffmpeg must also be installed
python <skill>/scripts/get_transcript.py "<url or file>" --out out/<name>/work --langs ar,en
```

It also accepts a pasted transcript saved as `.txt` (YouTube's "Show transcript" text, or lines
like `(0:00) text` / `[00:00] text`). Save what the user pasted to a file and pass that file.
Pasted text has no metadata, so pass `--title "<title>"` and `--duration m:ss` if you know them
(otherwise the last segment's end is estimated). If the text is a translation of the spoken language
(e.g. an English rendering of an Arabic video), add `--translated-from ar`. Then treat quotes as
paraphrase, and fix literal mistranslations with an editor's note.
For a URL, the script tries uploaded subtitles, then YouTube's auto-captions (cleaning their rolling
duplicate lines), then downloads the audio and runs faster-whisper. It writes `transcript.md`
(readable, `[mm:ss]` per paragraph), `transcript.json` (segments), `transcript.srt` and `meta.json`
(title, channel, duration, chapters, description, and **which source was used**).

- Copy `transcript.md` to the output folder: it is a deliverable ("full transcript with timestamps").
- For a video in both languages, or when the user asks for both, run once per language
  (`--langs ar` then `--langs en`, into separate folders).
- **Auto-captions and whisper make mistakes.** This is worst with Arabic names, technical terms
  and code-switching. Read the transcript, fix obvious misrecognitions where the context makes
  the correct word certain, and list the uncertain ones in the summary's "claims to verify"
  section. Don't silently "fix" content you are unsure about.
- If YouTube blocks the download (403, sign-in or age check, network policy), say so. Ask the user
  for the caption file (YouTube → ⋯ → Show transcript, copy it) or the video file, and run the
  script on that.
- Long videos: whisper `small` is a sensible CPU default. Offer `medium`/`large-v3` for accuracy if
  they have a GPU or time, and `base` for speed.

Read the whole transcript plus `meta.json` (the description and chapters often list the tools
and links the video mentions) before writing anything.

## 2. Build the deliverables

Read `references/deliverables.md` for the exact structure of each one. In short:

| Deliverable | File | How |
|---|---|---|
| Summary | `summary.md` | Key ideas with timestamps, tools mentioned, claims to verify, action plan |
| Explainer page | `explainer.html` | Self-contained HTML, brand colours, inline SVG diagrams, RTL for Arabic |
| Zero-to-expert course | `course.html` | Write `course.json`, render with `build_kit.py` (`"type":"course"`) |
| Training kit | `training_kit.html` | Write `kit.json`, render with `build_kit.py` (`"type":"training-kit"`) |
| 30-day content plan | `content_plan.md` + `.csv` | Day, theme, format, hook, message, CTA, source moment |
| Scripts in my style | `scripts_in_my_style.md` | Style profile from the user's samples, then scripts |
| New ideas beyond the video | `ideas_beyond.md` | Gaps, counter-points, extensions, original angles |
| Motion video | `storyboard.md` (+ MP4) | See `references/motion.md` |
| Slides / charts / references | `slides.pptx`, `references.md` | On request; `pptx` skill for slides |

Render a course or kit like this:

```bash
python <skill>/scripts/build_kit.py out/<name>/work/kit.json --brand brand.json --out out/<name>/training_kit.html
```

The renderer gives one offline-capable HTML file: cover with logo and brand colours, table of
contents, lessons with "watch in video" chips that jump to `?t=` in the source, activities,
facilitator notes, an instant-feedback quiz after every lesson, a final exam, a progress bar
saved in the browser, and a print layout. Use it rather than hand-writing quiz HTML, so every kit
behaves the same and the answer keys are validated. Its warnings (missing quiz/activity/notes,
bad answer index, answers bunched on one position, timestamps past the video's end) must be
fixed, not ignored. Set `source.duration_sec` so that last check can run. Text fields support
light markdown (**bold**, *italic*, `code`, lists). When a lesson teaches a calculation, add a
small `tool_html` widget (e.g. a U-value or payback calculator): learners remember what they
can try out.

**Design quality.** When the `apple-design`, `apple-motion` or `emil-design-eng` skills are
installed, read them before hand-writing a page (explainer, landing page). Use them to check
hierarchy, spacing, contrast (WCAG AA 4.5:1 for text), touch targets and motion. Never apply
negative letter-spacing to Arabic text: it breaks the joins between letters.

## 3. Honesty rules (why they matter)

These outputs get handed to trainees, clients and followers, so a mistake spreads to many people.

- **Grounded in the video.** Facts, steps, numbers and tool names come from the transcript, with
  `[mm:ss]`. When a course or kit needs more than the video gives (common: a 10-minute video
  cannot fill a zero-to-expert course), put the addition in `beyond_video` or label it "beyond
  the video" / "إضافة من خارج الفيديو".
- **Be sceptical of the video, fairly.** Creators promote. In the summary, note promotional claims,
  free-vs-paid caveats, version-sensitive instructions and anything that needs checking.
- **Don't copy another creator's identity.** Restyle content in the user's brand. Style analysis
  extracts principles (pacing, structure, colour logic); it doesn't clone a channel's look.

## 4. Add to the library

Every processed video goes into the user's library, so all their kits stay findable in one place:

```bash
python <skill>/scripts/update_library.py out/<name> --library out/library
```

## 5. Check, then report

Before you finish: open each HTML file (or screenshot it with Playwright if available) to confirm
it renders and the RTL layout is right. Confirm every lesson has a quiz, and that every timestamp
you cite exists within the video's duration.

Reply with a short list of the files produced, which transcript source was used (and its
reliability), anything you could not do and why, and 2–3 suggested next steps, such as
"send me 3 of your scripts and I'll write reels in your style".
