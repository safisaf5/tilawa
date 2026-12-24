"""Run with quran-transcript 0.6.4 installed: python -m unittest tools/test_build_ref_warsh.py"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from build_ref_warsh import Builder
except ImportError as e:  # the phonetizer is not a dependency of the repository
    raise unittest.SkipTest(str(e)) from e


class WarshSounds(unittest.TestCase):
    b = Builder()

    def ayah(self, *words: str) -> tuple[list[str], list[list[str]]]:
        """(sounds of each word in one breath, the ways to stop on each)"""
        x = self.b.ayah(99, 9, list(words))
        o = [*x["o"], len(x["p"])]
        return [x["p"][o[i]:o[i + 1]] for i in range(len(words))], x["waqf"]

    def test_first_raa_of_bi_shararin_is_light(self) -> None:
        said, stop = self.ayah("بِشَرَرࣲ", "كَالْقَصْرِ")
        self.assertEqual(said[0], "بiشaرaرiŋ")
        self.assertEqual(stop[0], ["بiشaرaر"])  # and the second one with it at a stop

    def test_second_of_three_hamzas_is_softened_not_dropped(self) -> None:
        self.assertEqual(self.ayah("ءَࡶٰمَنتُمْ", "لَهُۥ")[0][0], "ءaءāمaŋتuم")
        self.assertEqual(self.ayah("ءَࡶٰلِهَتُنَا", "خَيْرٌ")[0][0], "ءaءāلiهaتuنā")

    def test_raa_at_a_stop(self) -> None:
        light = {"مُّسْتَقِرࣱّ": "مuستaقiر", "حَرِيرࣱ": "حaرīر", "خَيْرࣱ": "خaير", "ࡰ۬لسِّحْرَ": "سiحر"}
        for word, end in light.items():
            self.assertTrue(self.ayah("قَالَ", word)[1][1][0].endswith(end), word)
        self.assertTrue(self.ayah("قَالَ", "ࡰ۬لنّٜارِ")[1][1][0].endswith("نāر"))  # after taqlil
        self.assertTrue(self.ayah("قَالَ", "ࡴ۬لصُّدُورِ")[1][1][0].endswith("صuدūʀ"))
        self.assertTrue(self.ayah("قَالَ", "مِصْرَ")[1][1][0].endswith("مiصʀ"))  # a heavy letter in between

    def test_still_raa_inside_a_word(self) -> None:
        self.assertIn("طuرiرتu", self.ayah("مَا", "ࡸَضْطُرِرْتُمُۥٓ", "إِلَيْهِ")[0][1])
        self.assertIn("ʀص", self.ayah("كَانَتْ", "مِرْصَاداࣰ")[0][1])  # before a heavy letter

    def test_kasra_of_an_attached_letter_does_not_count(self) -> None:
        self.assertEqual(self.ayah("بِرَبِّهِمْ", "قَالَ")[0][0], "بiʀaبiهiم")

    def test_lam_at_a_stop_is_heavy_only_with_a_fatha(self) -> None:
        self.assertEqual(self.ayah("قَالَ", "فَصْلࣱ")[1][1], ["فaصل"])
        self.assertEqual(self.ayah("قَالَ", "يُّوصَلَ")[1][1], ["يūصaɫ", "يūصaل"])


if __name__ == "__main__":
    unittest.main()
