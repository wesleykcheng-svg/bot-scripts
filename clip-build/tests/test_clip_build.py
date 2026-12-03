import json, os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import clip_build as c

VTT = """WEBVTT

00:00:10.000 --> 00:00:12.000 align:start position:0%
get<00:00:10.400><c> in</c><00:00:10.800><c> the</c><00:00:11.100><c> car.</c>

00:00:12.000 --> 00:00:14.000 align:start position:0%
Fulton<00:00:12.500><c> [screaming]</c><00:00:12.900><c> what</c><00:00:13.200><c> are</c><00:00:13.500><c> you</c><00:00:13.700><c> doing?</c>
"""
FOLTYN = "/workspace/clip-batches/2026-12-01-foltyn"


class ClipTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "src"))
        open(os.path.join(self.d, "src", "v.en.vtt"), "w").write(VTT)
        self.cfg = {"credit": "footage: Test", "fixes": {"Fulton": "Foltyn"},
                    "clips": {"1": {"vtt": "src/v.en.vtt", "src": "src/c1.mp4", "base": 9, "a": 0.5, "b": 6.0, "hook": "HOOK"}}}
        json.dump(self.cfg, open(os.path.join(self.d, "batch.json"), "w"))

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_words_and_fixes(self):
        w = c.words(os.path.join(self.d, "src", "v.en.vtt"))
        self.assertEqual([x[1] for x in w][:4], ["get", "in", "the", "car."])
        ch = c.chunks(self.cfg["clips"]["1"], w, self.cfg["fixes"], {})
        text = " ".join(t for _, _, t in ch)
        self.assertIn("GET IN THE CAR.", text); self.assertIn("FOLTYN", text); self.assertNotIn("SCREAMING", text)
        for s, e, _ in ch:
            self.assertGreaterEqual(s, 0); self.assertGreater(e, s)

    def test_captions_cli(self):
        self.assertEqual(c.main(["captions", self.d]), 0)
        ass = open(os.path.join(self.d, "clips", "clip1.ass")).read()
        self.assertIn("Style: Hook", ass); self.assertIn("footage: Test", ass); self.assertIn(",Hook,,0,0,0,,HOOK", ass)

    def test_render_missing_source(self):
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(c.main(["render", self.d]), 2)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_render_synthetic_clip(self):
        src = os.path.join(self.d, "src", "c1.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=4",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-shortest", src], check=True)
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(c.main(["render", self.d]), 0)
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                              "-of", "csv=p=0", os.path.join(self.d, "clips", "clip1.mp4")], capture_output=True, text=True).stdout.strip()
        self.assertEqual(out, "1080,1920")

    @unittest.skipUnless(os.path.isdir(FOLTYN), "Foltyn batch not on this box")
    def test_regression_matches_hand_built_foltyn_batch(self):
        """The generic script must reproduce Clip Editor's Dec 1 Foltyn captions byte for byte."""
        os.makedirs(os.path.join(self.d, "f", "src"))
        for v in os.listdir(os.path.join(FOLTYN, "src")):
            if v.endswith(".vtt"):
                shutil.copy(os.path.join(FOLTYN, "src", v), os.path.join(self.d, "f", "src"))
        shutil.copy(os.path.join(HERE, "..", "example-batch.json"), os.path.join(self.d, "f", "batch.json"))
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(c.main(["captions", os.path.join(self.d, "f")]), 0)
        for i in range(1, 6):
            self.assertEqual(open(os.path.join(self.d, "f", "clips", f"clip{i}.ass")).read(),
                             open(os.path.join(FOLTYN, "clips", f"clip{i}.ass")).read(), f"clip{i}")


if __name__ == "__main__":
    unittest.main()
