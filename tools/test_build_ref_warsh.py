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

    def test_relative_pronoun_after_la(self) -> None:
        self.assertEqual(self.ayah("بِإِبْرَٰهِيمَ", "لَلذِينَ", "قَالُواْ")[0][1], "لaلaذīنa")  # 3:67

    def test_allati_for_women_has_a_long_a(self) -> None:
        self.assertEqual(self.ayah("ࡲ۬لتِے", "دَخَلْتُم")[0][0][-4:], "لāتī")  # 4:23, "those who"
        self.assertEqual(self.ayah("وَالتِے", "تَخَافُونَ")[0][0], "وaلāتī")  # 4:34
        self.assertEqual(self.ayah("ࡲ۬لتِے", "فِے", "ࡴ۬لصُّدُورِ")[0][0][-4:], "لaتī")  # 22:44, "the one that"

    def test_raa_takes_the_kasra_of_a_dropped_hamza(self) -> None:
        said, stop = self.ayah("وَانظُرِ", "ࡴلَىٰ")  # 2:258
        self.assertEqual((said, stop[0]), (["وaŋظuر", "iلā"], ["وaŋظuʀ"]))  # heavy again when the reader stops

    def test_long_u_of_li_yasuu(self) -> None:
        self.assertEqual(self.ayah("لِيَسُـُٔواْ", "وُجُوهَكُمْ")[0][0], "لiيaسūءū")  # 17:7

    def test_opening_letters_take_the_vowel_of_the_hamza(self) -> None:
        x = self.b.ayah(29, 1, ["أَلَٓمِّٓ", "ࡰحَسِبَ"])
        self.assertTrue(x["p"].endswith("مīمaحaسiB"), x["p"])
        self.assertEqual(x["waqf"][0], ["ءaلiفلāمīم"])

    def test_long_vowel_comes_back_at_a_stop(self) -> None:
        said, stop = self.ayah("فِے", "ࡴ۬لَارْضِ")
        self.assertEqual((said[0], stop[0]), ("فi", ["فī"]))
        said, stop = self.ayah("تَحْتِهَا", "ࡰ۬لَانْهَٰرُ")
        self.assertEqual((said[0], stop[0]), ("تaحتiهa", ["تaحتiهā"]))
        self.assertEqual(self.ayah("يُحْيِۦ", "وَيُمِيتُ")[1][0], ["يuحيī"])  # its yaa belongs to the word
        self.assertEqual(self.ayah("وَلِيِّۦ", "فِے")[1][0], ["وaلiيī"])

    def test_raa_before_the_article_at_a_stop(self) -> None:
        said, stop = self.ayah("رَءَا", "ࡰ۬لْقَمَرَ")
        self.assertEqual((said[0], stop[0]), ("ʀaءa", ["رaءā", "ʀaءā"]))
        self.assertEqual(self.ayah("وَتَرَى", "ࡰ۬لْجِبَالَ")[1][0], ["وaتaرā", "وaتaʀā"])
        self.assertEqual(self.ayah("قُرىࣰ", "ظَٰهِرَةࣰ")[1][0], ["قuرā", "قuʀā"])
        self.assertEqual(self.ayah("ࡲ۬لْفِرَارُ", "إِن")[1][0], ["ءaلفiʀāʀ"])  # 33:16, heavy as when joined

    def test_a_breath_begins_with_the_vowel_of_the_mushaf(self) -> None:
        begins = {"ࡰٜتَّخَذتُّمُ": "ءiتaخ", "ࡰٜسْتَقَٰمُواْ": "ءiستaق", "ࡸَبْتُلِيَ": "ءuBتuل", "ࡰٜيتُونِے": "ءīتūن", "ࡴ࢈وتُمِنَ": "ءūتuم", "ࡴ۬لْحَمْدُ": "ءaلحaم"}
        for word, start in begins.items():
            iso = self.b.ayah(99, 9, ["قَالَ", word])["iso"][1]
            self.assertTrue(iso[0].startswith(start), (word, iso))


if __name__ == "__main__":
    unittest.main()
