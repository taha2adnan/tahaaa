# Deliverable specifications

Read the section for each deliverable you are producing. Every deliverable is built from
`work/transcript.md` + `work/meta.json`. Cite the video with `[mm:ss]` stamps wherever a claim
comes from it, so the reader can check it.

## Contents
1. Summary — `summary.md`
2. Explainer page — `explainer.html`
3. Zero-to-expert course — `course.json` → `course.html`
4. Training kit — `kit.json` → `training_kit.html`
5. Quizzes (rules shared by 3 and 4)
6. 30-day content plan — `content_plan.md` + `content_plan.csv`
7. Scripts in the user's style — `scripts_in_my_style.md`
8. New ideas beyond the video — `ideas_beyond.md`
9. Slides, charts, references

---

## 1. Summary — `summary.md`

```
# <video title>
<channel> · <duration> · <url>

## In one paragraph
## Key ideas            (5–10 bullets, each ending with [mm:ss])
## Step-by-step / method (only if the video teaches a procedure)
## Tools, names, numbers mentioned   (table: item | what it is | [mm:ss])
## What the video does NOT cover / claims to verify
## Action plan          (5–7 concrete next steps for the viewer)
```

The "claims to verify" section matters: videos sell. Note promotional claims, missing caveats,
pricing that may change, and anything stated without evidence. Be fair, not cynical.

## 2. Explainer page — `explainer.html`

One self-contained HTML file (inline CSS, no build step; Google Fonts link allowed). If a brand
file exists, start the page's <head> with the output of
`python <skill>/scripts/build_kit.py --print-css --brand brand.json [--rtl]`. It gives the
fonts, colour variables and ornament, so the explainer matches the kit. Give the hero
`class="cover"` with its content in `class="wrap"`, and embed the logo as a data URI. Structure: hero (title, one-line promise, source link) →
"the big idea" → concept sections with simple diagrams drawn in inline SVG or CSS boxes where a
picture beats a paragraph → worked example → common mistakes → glossary → "watch the key moments"
list linking to `url?t=<seconds>s`. Right-to-left (`dir="rtl"`) for Arabic. Readable on a phone.

## 3. Zero-to-expert course — `course.json` → `course.html`

Same renderer as the training kit (`scripts/build_kit.py`), with `"type": "course"`.

- Three or four levels, used as module `level` labels: Foundations → Practitioner → Advanced →
  (optional) Expert/Mastery. Arabic: أساسيات → ممارس → متقدم → خبير.
- A single video rarely contains a whole course. Put material that comes from the video in
  `content` (with `video_refs`). Put everything you add to fill the path — prerequisites,
  background theory, advanced extensions — in `beyond_video`, so the learner can see what was
  added. Never present added material as if the video said it.
- Each lesson: 2–4 objectives written with measurable verbs (explain, apply, compare, design,
  evaluate — Bloom's levels rising across the course), content, key points, a quiz.
- End with a capstone project in the last module (as the lesson's activity) and a `final_exam`
  of 10–15 questions spanning all levels.

## 4. Training kit — `kit.json` → `training_kit.html`

`"type": "training-kit"`. This is for a trainer delivering a session to a team, so it adds what
a facilitator needs:

Follow standard instructional design, so the kit is fit to sell or give to clients:
ADDIE logic (analyse the audience → design objectives → develop → deliver → evaluate),
objectives written with Bloom's verbs that rise across the kit, and evaluation at Kirkpatrick
levels 1–2 (a short reaction survey in the last lesson's facilitator notes, plus the quizzes and final
exam for learning). Say in the kit's subtitle or first lesson which standards it follows.

- `audience`, total `duration`, `prerequisites` at kit level.
- Per lesson: `duration` (realistic minutes), objectives, content, key points,
  **an activity** (individual / pair / group; steps; time; a concrete deliverable),
  `facilitator_notes` (how to run it, likely questions, timing tips), and a quiz.
- A `final_exam` and a `glossary`.
- Group the lessons into 2–5 modules that follow the video's logic (its chapters, if it has them).

## 5. Quizzes (course and kit)

- 3–5 questions per lesson, multiple choice, 3–4 options, exactly one correct, `answer` is the
  zero-based index.
- Test understanding and application, not word recall: scenarios ("A colleague wants to …; what
  should they do first?") beat "According to the video, what …".
- Plausible distractors drawn from real misconceptions. No "all of the above".
- Vary the position of the correct answer; don't let it always be the longest option.
- `explain` says why the answer is right, with the `[mm:ss]` where the video covers it.

## 6. 30-day content plan — `content_plan.md` + `content_plan.csv`

Repurposes the video into a month of short-form content (Reels / TikTok / Shorts / LinkedIn).

- Group the 30 days into 4 weekly themes taken from the video's ideas; mix formats
  (talking head, screen recording, carousel, myth-vs-fact, before/after, Q&A, case example).
- Columns: Day | Week theme | Format | Platform | Idea | Hook (first 3 seconds, spoken) |
  Key message | CTA | Source moment [mm:ss].
- Hooks: specific and concrete, at most about 12 words, open a loop or name a pain. Vary
  the hook pattern (question, bold claim, number, mistake, story).
- CTAs vary in strength across the month: follow / save / comment keyword / DM / link / book a call.
  Don't make every post a hard sell.
- Write the CSV as UTF-8 **with BOM** (`encoding="utf-8-sig"`), so Excel shows Arabic correctly.
  If the user wants an .xlsx, use the xlsx skill if it is available.

## 7. Scripts in the user's style — `scripts_in_my_style.md`

Needs 2–3 scripts the user wrote. If they have not given any, ask for them. Don't invent a
"style" and claim it is theirs.

1. Analyse the samples first and write a short **style profile** at the top of the file:
   language/dialect, sentence length, hook pattern, structure (hook → problem → … → CTA),
   signature phrases, use of numbers/examples, tone, typical length in words/seconds, CTA style.
   Quote short examples from the samples as evidence.
2. Then write the requested scripts (default: 3 reels of ~45–60 s) about the video's topic,
   following the profile. Mark timing beats: `[0–3s HOOK]`, `[3–15s]` …, plus on-screen text
   and B-roll suggestions in a side column or brackets.
3. Close with a short "how this follows your style" note mapping 3–4 choices back to the profile.

Keep the user's dialect if their samples use one (e.g. Iraqi, Levantine, Gulf); otherwise use
Modern Standard Arabic.

## 8. New ideas beyond the video — `ideas_beyond.md`

Not a summary: what the video did **not** say. Sections: *Gaps* (questions a sharp viewer would
ask that the video leaves open), *Counter-points* (where the claims are weak, one-sided or out
of date), *Extensions* (5–10 ideas the user could add, applied to their own field and audience
if you know it), and *Angles for original content* (positions the user could take that differ
from the video). Everything here is your analysis: say so at the top, and keep it separate from
what the video says.

## 9. Slides, charts, references

Only when asked. Slides: use the `pptx` skill if available (one idea per slide, brand colours,
speaker notes carry the detail). Charts: only for real numbers that the video gives, with
timestamps in the caption; never chart invented data. References: `references.md` listing
every tool, link, person, standard and source the video mentions (with `[mm:ss]`), plus the
links from the video description in `meta.json`, marked "from description".
