"""Known-answer tests. Run: .runtime/venv/Scripts/python.exe -m unittest discover -s tests -t ."""
import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from kairon import captions, edl, ingest, media, project, render, score
from kairon.measure import shots, speech


def words(text, t=0.0, each=0.3, gap=0.05):
    out = []
    for w in text.split():
        if w == "|":                              # a long pause
            t += 1.0
            continue
        out.append({"w": w, "s": round(t, 3), "e": round(t + each, 3), "p": 0.9})
        t += each + gap
    return out


class Speech(unittest.TestCase):
    def test_keeps_the_last_take(self):
        w = words("today I want to show | today I want to show you pricing.")
        (i, j, _), = speech.retakes(w)
        self.assertEqual((i, j), (0, 5))

    def test_normal_speech_is_untouched(self):
        self.assertEqual(speech.retakes(words("I cut hair. I also teach people to cut hair every day.")), [])

    def test_words_snap_to_real_sound(self):
        w = [{"w": "never", "s": 7.45, "e": 8.71}, {"w": "The", "s": 8.71, "e": 9.15}, {"w": "reason", "s": 9.15, "e": 9.45}]
        self.assertEqual([(x["s"], x["e"]) for x in speech.snap(w, [[7.836, 9.084]])], [(7.45, 7.836), (9.084, 9.15), (9.15, 9.45)])

    def test_caption_cards_never_cross_a_sentence(self):
        for c in captions.cards(words("One two. Three four five six seven"), 3, 99):
            self.assertFalse(any(x["w"].endswith(".") for x in c[:-1]))


class Engine(unittest.TestCase):
    """A 6s clip whose colour changes every 2s and which beeps at 1s, 3s and 5s with a white flash on each beep."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(dir=media.RUNTIME / "tmp")
        cls.job = Path(cls.tmp.name) / "my project" / "jobs" / "job one's"      # a space and an apostrophe, as real folders have
        (cls.job / "analysis").mkdir(parents=True)
        cls.src = cls.job / "raw clip.mp4"
        flash = "+".join(f"between(t,{t},{t}.1)" for t in (1, 3, 5))
        media.ff(["-v", "error", "-f", "lavfi", "-i", "color=red:s=640x360:r=30:d=2", "-f", "lavfi", "-i", "color=green:s=640x360:r=30:d=2",
                  "-f", "lavfi", "-i", "color=blue:s=640x360:r=30:d=2", "-f", "lavfi", "-i", "sine=f=1000:r=48000:d=6", "-filter_complex",
                  f"[0][1][2]concat=n=3,drawbox=c=white:t=fill:enable='{flash}'[v];[3]volume='if({flash},1,0)':eval=frame[a]",
                  "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-c:a", "aac", cls.src])
        cls.tone = cls.job / "tone.wav"
        media.ff(["-v", "error", "-f", "lavfi", "-i", "sine=f=200:d=1", cls.tone])
        ws = [{"w": w, "s": s, "e": s + 0.4, "p": 1} for w, s in (("One", 0.8), ("um", 2.2), ("two", 2.8), ("three.", 4.8))]
        c = {"id": "c01", "path": str(cls.src), "stamp": [1, 1], **media.probe(cls.src), "words": ws, "faces": []}
        (cls.job / "analysis" / "c01.json").write_text(json.dumps(c))
        cls.photo = cls.job.parents[1] / "broll" / "green.png"
        cls.photo.parent.mkdir()
        media.ff(["-v", "error", "-f", "lavfi", "-i", "color=green:s=800x600", "-frames:v", "1", cls.photo])
        ingest.ingest(cls.photo.parent, [cls.photo], prefix="b")
        (cls.job / "clips.json").write_text(json.dumps({"c01": {}}))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_cuts_found_to_the_frame(self):
        plain = self.job / "plain.mp4"
        media.ff(["-v", "error", "-i", self.src, "-an", "-vf", "drawbox=c=gray:t=fill:enable='0'", "-c:v", "libx264", plain])
        got = shots.measure(plain)["cuts"]
        for want in (2.0, 4.0):
            self.assertTrue(any(abs(g - want) <= 1 / 30 + 1e-6 for g in got), got)

    def test_draft_drops_fillers_and_clips_no_words(self):
        edl.draft(self.job, "d", "9:16")
        e = edl.load(self.job, "d")
        self.assertEqual(len(e["segments"]), 3)
        self.assertEqual(edl.validate(self.job, e), ([], []))
        self.assertEqual([w["w"] for w in edl.words_on_timeline(self.job, e)], ["One", "two", "three."])

    def test_validation_stops_bad_edits(self):
        edl.draft(self.job, "bad", "9:16")
        e = edl.load(self.job, "bad")
        e["segments"][0]["out"] = 99
        self.assertTrue(edl.validate(self.job, e)[0])
        e["segments"][0].update({"in": 1.0, "out": 1.9})
        self.assertIn("cuts through", edl.validate(self.job, e)[1][0])

    def test_render_keeps_sync_and_passes_checks(self):
        for size in ("9:16", "16:9"):
            with self.subTest(size):
                name = "r" + size[0]
                p = edl.draft(self.job, name, size)
                e = json.loads(p.read_text("utf-8"))
                e["segments"][1]["zoom_to"] = 1.4
                e["segments"][2] |= {"zoom": 1.5, "zoom_to": 1.0}
                e["segments"].append({"clip": "c01", "in": 4.5, "out": 5.5, "speed": 2, "fit": "blur", "reason": "speed and blur"})
                e["segments"][0]["freeze"] = 0.5
                e["broll"] = [{"clip": "b01", "in": 0, "out": 0.3, "at": 0.45, "zoom_to": 1.1, "reason": "a photo covers the freeze"}]
                e["finish"] = "film"
                e["music"] = [{"file": str(self.tone), "at": 0, "for": 0.2, "gain_db": -60}, {"file": str(self.tone), "at": 1, "for": 1, "gain_db": -60}]
                e["captions"]["on"] = False
                e["titles"] = [{"text": "It's 100%, right?", "at": 0, "for": 0.4}]
                p.write_text(json.dumps(e), "utf-8")
                out = render.render(self.job, name, preview=True)
                failed = [c for c in score.checks(self.job, name, out) if not c[0] and c[1] != "loudness"]
                self.assertEqual(failed, [])
                self.assertTrue(self.green_at(out, 0.6), "b-roll covers the picture")
                self.assertFalse(self.green_at(out, 0.2))
                self.sync(out, [t0 + (b - s["in"]) / s.get("speed", 1) for (s, t0, _), b in zip(edl.timeline(e), (1, 3, 5, 5))])

    def green_at(self, video, t):
        cap = cv2.VideoCapture(str(video))
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        b, g, r = cap.read()[1][40:80, 40:80].reshape(-1, 3).mean(0)
        cap.release()
        return g > 70 and r < 70

    def test_feel_changes_how_much_breath_is_kept(self):
        size = {}
        for feel in edl.FEEL:
            edl.draft(self.job, feel, feel=feel)
            size[feel] = sum(edl.length(s) for s in edl.load(self.job, feel)["segments"])
        self.assertGreater(size["natural"], size["fast"])

    def test_captions_hide_under_full_scenes_and_accent_words(self):
        e = {"width": 1080, "height": 1920, "captions": {"words": 1, "reveal": True, "accent": {"words": ["Two"], "font": "X", "color": "#FF0000"}},
             "graphics": [{"layout": "full", "at": 0, "for": 1}]}
        text = captions.build(e, [{"w": w, "s": i, "e": i + 0.5} for i, w in enumerate(["one", "two.", "three"])], 4)
        self.assertNotIn("one", text)
        self.assertIn("\\fnX", next(x for x in text.splitlines() if "two." in x))
        self.assertNotIn("\\fnX", next(x for x in text.splitlines() if "three" in x))

    def test_bad_graphics_are_stopped(self):
        edl.draft(self.job, "g")
        e = edl.load(self.job, "g")
        e["graphics"] = [{"component": "Nope", "layout": "over", "at": 0, "for": 1}, {"component": "Title", "layout": "half", "at": 0.5, "for": 1}]
        errors = " ".join(edl.validate(self.job, e)[0])
        self.assertIn("unknown", errors)
        self.assertIn("overlaps", errors)

    def test_projects_stay_apart(self):
        with self.assertRaises(SystemExit):
            project.split("../secrets/x")
        with self.assertRaises(SystemExit):
            project.split("no-such-project/x")
        self.assertEqual(project.of(self.job).name, "my project")

    def sync(self, video, expected):
        cap, light = cv2.VideoCapture(str(video)), []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            h, w = f.shape[:2]
            light.append(f[h // 2 - 20:h // 2 + 20, w // 2 - 20:w // 2 + 20].min())
        cap.release()
        light = np.array(light)
        wav = video.with_suffix(".wav")
        media.ff(["-v", "error", "-i", video, "-ac", "1", "-ar", "48000", wav])
        pcm = np.abs(np.frombuffer(wav.read_bytes()[100:], np.int16).astype(float))
        for t in expected:
            k = round(t * 30)
            seen = next(i for i in range(max(0, k - 4), k + 5) if light[i] > 150) / 30
            a = max(0, int((t - 0.15) * 48000))
            heard = (a + np.argmax(pcm[a:a + 14400] > 1500)) / 48000
            self.assertLess(abs(seen - t), 0.05, "picture")
            self.assertLess(abs(heard - t), 0.05, "sound")


if __name__ == "__main__":
    unittest.main()
