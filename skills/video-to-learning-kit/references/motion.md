# Motion-graphics video (HyperFrames)

HyperFrames (HeyGen, Apache-2.0, github.com/heygen-com/hyperframes) turns HTML/CSS/JS animations
into deterministic MP4 files. It publishes its own agent skills, and those skills hold the current
API. Use them rather than writing HyperFrames code from memory, because its API changes.

## 1. Check that it is available

- If a `hyperframes` skill is in your skill list, use it for the build step.
- Otherwise, offer the user these install commands (they need Node.js ≥ 22.19 and FFmpeg):
  ```bash
  npx skills add heygen-com/hyperframes        # pick "Core Skills"
  # or, as a Claude Code plugin:
  claude plugin marketplace add heygen-com/hyperframes
  claude plugin install hyperframes@hyperframes
  ```
  Without it, stop at the storyboard (step 3) and deliver that. A storyboard is still useful:
  they can paste it into HyperFrames Studio or give it to a motion designer.

## 2. Analyse the reference style (when the user asks to match a video's motion style)

You cannot see the video's motion from a transcript. To analyse a style you need frames:

```bash
yt-dlp -f "bv*[height<=720]" -o work/video.%(ext)s "<url>"
ffmpeg -i work/video.* -vf "fps=1/2,scale=640:-1" work/frames/f_%03d.jpg   # one frame every 2 s
```

Look at a spread of frames (the Read tool shows images) and record, in `motion_style.md`:
palette (hex), typefaces (closest free Google Font), text treatment (kinetic words, highlights,
underline sweeps), layout grid, transition types, pacing (average shot length), icon/illustration
style, and the use of captions. Say clearly which observations come from frames and which are guesses.

HyperFrames also ships a `/reverse-any-video` skill for remaking a video's structure. Mention it if
the user wants a close remake of their own video, but don't copy another creator's branded look
wholesale. Take the general style principles and use the user's own brand and content.

## 3. Storyboard — `storyboard.md`

| Scene | Time | Voice-over / on-screen text | Visual & motion | Transition |
|---|---|---|---|---|

30–60 s for a reel (9:16, 1080×1920), 60–120 s for an explainer (16:9). 5–10 scenes. One idea
per scene. Use brand colours and fonts from brand.json.

## 4. Build and render

Hand the storyboard to the HyperFrames skill (or `npx hyperframes init <name>` →
edit → `npx hyperframes preview` → `npx hyperframes render`). Deliver the MP4 and the
project folder, so the user can edit it.
