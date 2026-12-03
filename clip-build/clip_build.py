#!/usr/bin/env python3
"""Clip Editor: render a batch of 9:16 captioned clips from one batch.json, instead of
copying and hand-editing build.py for every batch.

  captions  Write clips/clipN.ass (burned-in word captions + hook + credit). No ffmpeg.
  render    captions + ffmpeg: blurred 9:16 background, 16:9 foreground, ASS burned in.
  words     Print word timings in a window of a YouTube .vtt (to pick in/out points).

batch.json (paths relative to the batch dir):
  {"credit": "footage: ArthurTV", "fonts_dir": "fonts", "hook_size": 128, "hook_margin_v": 210,
   "fixes": {"Fulton": "Foltyn", "[screaming]": null}, "phrase_fixes": {"YOU WHY ARE YOU": "WHY ARE YOU"},
   "clips": {"1": {"vtt": "src/Jzsi737ys0M.en.vtt", "src": "src/c1.mp4", "base": 802, "a": 4.0, "b": 61.5,
                   "hook": "THEY'RE SHOOTING\\NMISSILES AT ME"}}}
base = YouTube time (s) where src starts; a/b = in/out seconds inside src.
"""
import argparse, json, os, re, subprocess, sys


def ts(s):
    h, m, r = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(r)


def words(path):
    """(start, word) list from a YouTube auto-sub .vtt with <c> word timing, de-duplicated."""
    out, seen = [], set()
    with open(path, encoding="utf8") as f:
        text = f.read()
    for b in text.split("\n\n"):
        lines = b.strip().split("\n")
        m = re.match(r"(\d+:\d\d:\d\d\.\d+) --> (\d+:\d\d:\d\d\.\d+)", lines[0]) if lines else None
        if not m:
            continue
        for ln in lines[1:]:
            if "<c>" not in ln:
                continue
            cur = ts(m.group(1))
            for part in re.split(r"(<\d+:\d\d:\d\d\.\d+>)", ln):
                t = re.match(r"<(\d+:\d\d:\d\d\.\d+)>", part)
                if t:
                    cur = ts(t.group(1)); continue
                for w in re.sub(r"</?c>", "", part).strip().split():
                    if (round(cur, 2), w) not in seen:
                        seen.add((round(cur, 2), w)); out.append((cur, w))
    out.sort(key=lambda x: x[0])
    return out


def ass_time(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def clean(w, fixes):
    if w in fixes:
        return fixes[w]
    w = w.replace("&nbsp;", "").replace("&gt;", "").replace("&amp;", "&")
    if re.fullmatch(r"\[.*\]", w):
        return None
    return w or None


def chunks(clip, word_list, fixes, phrase_fixes):
    a, b, base = clip["a"], clip["b"], clip["base"]
    ws = []
    for t, w in word_list:
        if not (base - 0.1 <= t <= base + 80):
            continue
        t, w = t - base, clean(w, fixes)
        if not w or not (a - 0.05 <= t < b):
            continue
        if w == "'s" and ws:  # glue a stray 's onto the previous word
            pt, pw = ws[-1]
            ws[-1] = (pt, pw.rstrip(".,!?") + "'s" + (pw[-1] if pw[-1] in ".,!?" else "")); continue
        ws.append((t, w))
    out, cur = [], []
    for t, w in ws:
        cur.append((t, w))
        if len(cur) >= 4 or sum(len(x[1]) for x in cur) + len(cur) >= 16 or (w[-1] in ".?!," and len(cur) >= 2):
            out.append(cur); cur = []
    if cur:
        if out and len(cur) == 1:
            out[-1] += cur
        else:
            out.append(cur)
    res = []
    for k, ch in enumerate(out):
        s = ch[0][0]
        nxt = out[k + 1][0][0] if k + 1 < len(out) else b
        e = min(nxt, ch[-1][0] + 1.4 + 0.25 * len(ch), b)
        txt = " ".join(x[1] for x in ch).upper().replace(" 'S", "'S")
        for old, new in phrase_fixes.items():
            txt = txt.replace(old, new)
        res.append((s - a, max(e - a, s - a + 0.35), txt))
    return res


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Cap,{font},116,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,8,2,2,90,170,500,1
Style: Hook,{font},{hook_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,9,3,8,50,50,{hook_margin_v},1
Style: Credit,{font},{credit_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,3,0,7,30,30,596,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""


def build_ass(cfg, clip, word_list):
    dur = clip["b"] - clip["a"]
    hdr = HEADER.format(font=cfg.get("font", "Anton"), hook_size=cfg.get("hook_size", 128),
                        hook_margin_v=cfg.get("hook_margin_v", 210), credit_size=cfg.get("credit_size", 36))
    ev = [f"Dialogue: 2,{ass_time(0)},{ass_time(cfg.get('hook_secs', 3.2))},Hook,,0,0,0,,{clip['hook']}"]
    if cfg.get("credit"):
        ev.append(f"Dialogue: 1,{ass_time(0)},{ass_time(dur)},Credit,,0,0,0,,{cfg['credit']}")
    for s, e, t in chunks(clip, word_list, cfg.get("fixes", {}), cfg.get("phrase_fixes", {})):
        ev.append(f"Dialogue: 3,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{t}")
    return hdr + "\n".join(ev) + "\n"


def ffmpeg_cmd(clip, ass_path, out_path, fonts_dir, src):
    dur = clip["b"] - clip["a"]
    fc = ("[0:v]split=2[bg][fg];"
          "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,scale=270:480,boxblur=8:2,"
          "scale=1080:1920:flags=bicubic,eq=brightness=-0.05:saturation=1.3[b];"
          f"[fg]scale=1080:608[f];[b][f]overlay=0:656,ass={ass_path}:fontsdir={fonts_dir}[v]")
    return ["ffmpeg", "-v", "error", "-y", "-ss", str(clip["a"]), "-i", src, "-t", f"{dur:.2f}",
            "-filter_complex", fc, "-map", "[v]", "-map", "0:a?", "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "23", "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", out_path]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("captions", "render"):
        s = sub.add_parser(name); s.add_argument("batch_dir"); s.add_argument("--config", default="batch.json")
        s.add_argument("--only", help="comma list of clip numbers"); s.add_argument("--out", default="clips")
    w = sub.add_parser("words"); w.add_argument("vtt"); w.add_argument("start", type=float); w.add_argument("end", type=float)
    a = ap.parse_args(argv)
    if a.cmd == "words":
        print(" ".join(f"{t - a.start:.1f}:{x}" for t, x in words(a.vtt) if a.start <= t <= a.end))
        return 0
    bd = os.path.abspath(a.batch_dir)
    with open(os.path.join(bd, a.config)) as f:
        cfg = json.load(f)
    ids = a.only.split(",") if a.only else sorted(cfg["clips"], key=int)
    out_dir = os.path.join(bd, a.out); os.makedirs(out_dir, exist_ok=True)
    cache = {}
    for i in ids:
        clip = cfg["clips"][i]
        vtt = os.path.join(bd, clip["vtt"])
        cache.setdefault(vtt, words(vtt))
        ass_path = os.path.join(out_dir, f"clip{i}.ass")
        with open(ass_path, "w") as f:
            f.write(build_ass(cfg, clip, cache[vtt]))
        print(f"wrote {ass_path}")
        if a.cmd == "render":
            src = os.path.join(bd, clip.get("src", f"src/c{i}.mp4"))
            if not os.path.exists(src):
                print(f"error: missing source {src}", file=sys.stderr); return 2
            r = subprocess.run(ffmpeg_cmd(clip, ass_path, os.path.join(out_dir, f"clip{i}.mp4"),
                                          os.path.join(bd, cfg.get("fonts_dir", "fonts")), src))
            if r.returncode:
                print(f"error: ffmpeg failed on clip {i}", file=sys.stderr); return 3
            print(f"rendered {os.path.join(out_dir, f'clip{i}.mp4')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
