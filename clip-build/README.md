# clip-build

**Used by:** Clip Editor (it now covers Clip Scout's old job too)

One generic renderer driven by `batch.json`, so Clip Editor stops copying and hand-editing `build.py` + `parse_vtt.py` for every batch. It's ported from the Dec 1 Foltyn batch script and reproduces its captions **byte for byte**.

## Commands
```
python3 clip_build.py words  src/<id>.en.vtt START_S END_S          # word timings to pick in/out points
python3 clip_build.py captions BATCH_DIR [--only 1,3] [--config batch.json] [--out clips]
python3 clip_build.py render   BATCH_DIR [--only 1,3]
```
See `example-batch.json` (the Foltyn batch) for the format: `credit`, `fixes` (word -> replacement or null), `phrase_fixes`, `hook_size`, `hook_margin_v`, and `clips{n: vtt, src, base, a, b, hook}`.

Output: `BATCH_DIR/clips/clipN.ass` and `clipN.mp4` (1080x1920, 30 fps, H.264 CRF 23, AAC 128k, blurred background with a centred 16:9 foreground). Needs `ffmpeg` with libass, and the font in `fonts_dir` (Anton).

## Exit codes
0 ok · 2 missing source video · 3 ffmpeg failed

## Tested
5 unit tests: VTT parsing and fixes, the captions CLI, missing source, a synthetic 4 s ffmpeg render checked at 1080x1920, and a regression test against Clip Editor's 5 real Foltyn `.ass` files (identical). A real render of Foltyn clip 2 (35 s) in a temp dir took 12 s, and one frame was checked by eye.
