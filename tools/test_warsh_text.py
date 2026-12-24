"""Run: python -m unittest tools/test_warsh_text.py (no dependency)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from warsh_text import rewrite  # noqa: E402


def said(*words: str) -> list[str]:
    return [w.said for w in rewrite(list(words))]


class WarshText(unittest.TestCase):
    def test_naql_keeps_the_hamza_for_a_reader_who_stops(self) -> None:
        qul, audhu = rewrite(["قُلَ", "ࡰعُوذُ"])
        self.assertEqual((qul.said, audhu.said, audhu.naql), ("قُلْ", "أَعُوذُ", True))

    def test_hamzat_wasl_only_before_a_letter_without_a_vowel(self) -> None:
        self.assertEqual(said("وَاتَّقُواْ")[0], "وَٱت\u0651\u064eقُوا۟")
        self.assertEqual(said("كَانَ")[0], "كَانَ")  # a long a, not a prefix and a wasl
        self.assertEqual(said("بَابࣲ")[0], "بَابٍۭ")

    def test_article_after_naql_short_and_long(self) -> None:
        self.assertEqual(said("ࡴ۬لَارْضِ")[0], "ٱلَرْضِ")
        self.assertEqual(said("ࡰ۬لَارَآئِكِ".replace("آ", "ا\u0653"))[0], "ٱلَرَآئِكِ".replace("آ", "ا\u0653"))
        self.assertEqual(said("ࡴ۬لَاخِرَةِ")[0], "ٱلَاخِرَةِ")

    def test_long_vowel_is_not_said_before_the_article(self) -> None:
        self.assertEqual(said("فِے", "ࡰ۬لَارْضِ")[0], "فِ")

    def test_taqlil_is_counted_because_the_target_has_no_sign_for_it(self) -> None:
        (w,) = rewrite(["مُوسٜىٰ"])
        self.assertEqual((w.said, w.taqlil), ("مُوسَىٰ", 1))

    def test_second_of_two_hamzas(self) -> None:
        self.assertEqual(said("أَࢇذَا")[0], "أَءِذَا")
        self.assertEqual(said("جَآءَ".replace("آ", "ا\u0653"), "امْرُنَا")[1], "أَمْرُنَا")
        sky, sign = rewrite(["ࡰ۬لسَّمَآءِ".replace("آ", "ا\u0653"), "ࢇَايَةࣰ"])
        self.assertEqual(sign.softened, "ي")


if __name__ == "__main__":
    unittest.main()
