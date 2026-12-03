---
name: clip-batch
description: Clip Editor. Use when turning approved GTA 6 moments into a weekly batch of 9:16 captioned clips. Covers the judgement steps (picking in/out points, hooks, caption fixes) and hands rendering to clip_build.py.
---

# Building a batch

1. Make `/workspace/clip-batches/<date>-<campaign>/` with `src/` (the source .mp4 + the YouTube `.en.vtt`) and `fonts/` (copy Anton-Regular.ttf from an earlier batch).
2. Find exact in/out points without reading the whole VTT: `python3 /workspace/bot-scripts/clip-build/clip_build.py words src/<id>.en.vtt <start_s> <end_s>`. Start on the line, end on the punchline, and keep it 30-60 s.
3. Write `batch.json` (copy `clip-build/example-batch.json`). You choose: `hook` (5-7 words, caps, `\\N` for the line break), the `credit` text the campaign requires, and `fixes` for auto-caption mistakes (character names, slurs to `****`, `[noise]` tags to `null`).
4. `clip_build.py captions <batch_dir>` and read the .ass text for wrong words. Then `clip_build.py render <batch_dir>` (about 12 s per 35 s clip on this box). For a single clip, use `--only 3`.
5. Check one frame per clip, e.g. `ffmpeg -ss 5 -i clips/clip1.mp4 -frames:v 1 f.png`, against the campaign rules (watermark/credit, banned edits). Then write batch.md with titles, hooks and hashtags for Wesley's single approval.
