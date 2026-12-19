"""Captions must be readable: long enough on screen, whole quickly, never reworded. No video is rendered here."""
import unittest

import numpy as np
import yaml

from kairon import phrases
from kairon.media import ROOT

HOUSE = yaml.safe_load((ROOT / "house.yaml").read_text("utf-8"))
READ = HOUSE["reading"]


def words(text, t=0.0, each=0.25):
    out = []
    for w in text.split():
        out.append({"w": w, "s": round(t, 3), "e": round(t + each, 3)})
        t += each
    return out


def draw(groups, total, picture=0):
    e = {"width": 1080, "height": 1920, "fps": 30, "captions": {}}
    screen = phrases.Screen(np.full((int(total * 5) + 5, 480, 270, 3), picture, np.uint8), 5)
    return phrases.draw(groups, e, HOUSE, screen, total, [])


class Captions(unittest.TestCase):
    def test_a_flash_is_joined_to_its_neighbour(self):
        a, b = words("per month", 0), words("they earn less than that", 0.5)
        got = phrases.settle([a, b], 4, [], READ)
        self.assertEqual(len(got), 1)
        self.assertGreaterEqual(got[0][2] - got[0][1], READ["least"])

    def test_sentences_and_scenes_are_never_joined(self):
        self.assertEqual(len(phrases.settle([words("so few."), words("that is it now then", 0.5)], 4, [], READ)), 2)
        self.assertEqual(len(phrases.settle([words("so few"), words("that is it now then", 0.5)], 4, [0.5], READ)), 2)

    def test_a_phrase_is_whole_early_and_stays(self):
        _, seen = draw([words("how many times do you go there", each=0.4)], 4)
        self.assertGreater(seen[0]["whole_for"], 2)
        self.assertLess(seen[0]["for"] - seen[0]["whole_for"], READ["arrive"] + HOUSE["motion"]["leave"] + 0.1)

    def test_a_phrase_waits_for_the_scene_to_end(self):
        got = phrases.settle([words("so they look at those")], 4, [], READ, [0.2])
        self.assertEqual(got[0][1], 0.2)

    def test_only_his_words_in_his_order(self):
        said = words("you see, how many times do you go")
        kept, _ = phrases.trim(said, [[0, 9, "how many times"]])
        self.assertEqual([w["w"] for w in kept], ["how", "many", "times"])
        for fake in ("how often", "times many"):
            with self.assertRaises(SystemExit):
                phrases.trim(said, [[0, 9, fake]])

    def test_white_words_get_a_darker_backing_on_a_bright_picture(self):
        for shade in (20, 255):
            _, seen = draw([words("this must be readable")], 3, shade)
            self.assertGreaterEqual(seen[0]["contrast"], 4.5)
        self.assertGreater(draw([words("this must be readable")], 3, 255)[1][0]["backing"], 0.5)


if __name__ == "__main__":
    unittest.main()
