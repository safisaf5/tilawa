# /// script
# requires-python = ">=3.12"
# dependencies = ["quran-transcript==0.6.4"]
# ///
"""Build a Warsh 'an Nafi' (tariq al-Azraq) reference in the `ref-v6` format: an experiment, not a shipped asset.

    python tools/build_ref_warsh.py --text warsh.json --surahs 78-114 --out ref-warsh-v6-45.json

`--text`: the King Fahd Complex Warsh text as published by https://github.com/quran-ws/quran-text (`data/mushaf/warsh.json`).
The text is not in this repository: its terms allow use in software but do not mention republishing the text files.

Same inventory as the Hafs reference (`tilawa-hafs-v6-45`), because the model writes those 45 tokens and no others:
  - numbering: the last Madani count (6,214 ayahs). 1:1 is al-hamdu li-llah, so the basmala is its own field (`basmala`);
  - naql: the hamza is dropped in connected speech, and kept in the forms a reader uses after a breath;
  - raa and lam: written light or heavy by al-Azraq's rules (`_warsh_weight`), which the inventory can express;
    checked against al-Azraq's usual rules only: no licensed reader has reviewed them yet;
  - taqlil: written as a plain fatha / long a, and the softened hamza as a full hamza: the inventory has neither sound.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_ref_v6 import (  # noqa: E402
    PROFILE,
    V6Unit,
    _check_word_invariants,
    _units_code,
    _waqf_madd_of,
    assemble_continuous,
    phonetize_to_v6_units,
)
from quran_transcript import Aya, MoshafAttributes  # noqa: E402
from v6_inventory import MADD_CLASSES, QALQALAH_TO_PLAIN, V6Inventory  # noqa: E402
from warsh_text import FATHA, SHADDA, WarshWord, rewrite  # noqa: E402

# Surahs that open with separate letters: said as in Hafs, and only read by the phonetizer in the Hafs spelling.
MUQATTAAT = {2, 3, 7, 10, 11, 12, 13, 14, 15, 19, 20, 26, 27, 28, 29, 30, 31, 32, 36, 38, 40, 41, 42, 43, 44, 45, 46, 50, 68}

# Surahs where the phonetizer has a rule for one word (their number then changes what a phrase gives).
SURAH_RULES = {27, 30, 49, 52, 76}

HEAVY_NEIGHBOURS = set("صضطظقغخTQ")
VOWELS = set("aiuāīū")
OPEN_VOWELS = set("aāuū")
# Raa that stays heavy after a kasra: foreign names, and six words where both are taught and heavy comes first.
_HEAVY_NAMES = re.compile("إِبْرَ|إِسْرَ[\u0627\u0670]\u0653?\u0621|عِمْرَ|^إِرَمَ")
_BOTH_RAA = re.compile("^(?:[وف]َ)?(?:ذِكْرً|سِتْرً|وِزْرً|إِمْرً|حِجْرً|صِهْرً)|حَيْرَان")


# a-antum, a-ra'ayta: alef or dagger alef with a madda after the first hamza (or the raa)
# ha-antum, a-alidu (11:71) and a-amintum (67:16) are read the same two ways
_TWO_HAMZAS = re.compile("(?:[\u0648\u0641]\u064e)?\u0621\u064e\u0627\u0653|\u0647\u064e\u0627\u0653\u0646|\u0621\u064e\u0627(?:\u0644\u0650\u062f\u064f|\u0645\u0650\u0646\u062a)|(?:\u0623\u064e)?(?:[\u0648\u0641]\u064e)?(?:\u0623\u064e)?\u0631\u064e\u0670\u0653\u064a\u0652")


# i'ti, u'tumina: a hamzat wasl, then a hamza the Warsh text writes as a yaa or a waw without a sign
_WASL_THEN_HAMZA = re.compile("\u0671[\u064a\u0648](?=[\u0621-\u064a])")
LONG_OF = {"a": "ā", "i": "ī", "u": "ū"}
SHORT_OF = {long: short for short, long in LONG_OF.items()}


def _stopped(said: str) -> str:
    """The spelling of a word a reader stops on, where the phonetizer would keep a sound that is only said when joined."""
    said = re.sub("ن[ۢ]?$", "نْ", said)
    said = re.sub("مُۥٓ?$", "مْ", said)  # the plural meem: 'alayhimu
    # yaa said only when joined: yasri, akramani, atani. Not the one of yuhyi and waliyyi, which is part of the word.
    return re.sub("(?<!ه)(?<!ي)(?<!يّ)ِ(?:ۦٓ?|ۦَ)$", "ْ", said)


def _raa_is_light(units: list[V6Unit], k: int, said: str) -> bool:
    """A raa with a fatha or a damma is light after a kasra or a still yaa of its own word (al-Azraq)."""
    before = [u.code for u in units[:k]]
    after = [u.code for u in units[k + 1:]]
    if not before or not after or after[0] not in OPEN_VOWELS:
        return False
    if _HEAVY_NAMES.search(said):
        return False
    last = before[-1]
    if last in ("i", "ī"):
        kasra = len(before) - 1
    elif last == "ي" and len(before) >= 2 and before[-2] == "a":
        kasra = -1  # khayr, tayr: the still yaa is enough
    elif last not in VOWELS and len(before) >= 2 and before[-2] == "i" and last not in set("صطقTQ"):
        kasra = len(before) - 2
    else:
        return False
    # The kasra has to belong to the word: not to an attached bi- / li- (with or without the article), nor to a hamzat wasl.
    prefix = re.match("^(?:[أوف]َ)?[بل]ّ?ِ(?:(?:ٱ?ل)?رّ?[َُ]|ٱ)", said)
    if prefix and last == "i" and kasra == (1 if said[0] in "بل" else 3):
        return False
    if prefix and last != "i" and kasra == (1 if said[0] in "بل" else 3) and "ٱ" in prefix[0]:
        return False
    if said.startswith("ٱ") and before[0] == "ء" and kasra == 1:
        return False
    # A heavy letter or another raa after a long a keeps it heavy: sirat, firaq, dirar.
    if after[0] == "ā" and len(after) > 1 and (after[1] in HEAVY_NEIGHBOURS or (after[1] in "رʀ" and len(after) > 2 and after[2] in OPEN_VOWELS)):
        return False
    if after[0] == "ā" and len(after) == 2 and re.search("ر[َُ]$", said):
        return False  # al-firaru, also when the reader stops on it
    return True


# 77:32 bi-shararin: the only raa made light by the kasra after it. "All" of Warsh's readers do it (ash-Shatibiyya).
_SHARAR = re.compile("شَرَر")
# A last raa after a letter read with taqlil: an-nar, al-abrar.
_TAQLIL_THEN_RAA = re.compile("\u065c\u0640?[\u0627\u0670]?\u0631[^\u0621-\u064a]*$")


# Before the article a word read with taqlil is plain when joined, and the mushaf shows no sign: ra'a, tara, al-kubra. So
# are the words that end with a tanween: quran, muftaran. A reader who stops goes back to taqlil (ash-Shatibiyya: "wa-qabla
# sukunin qif bima fi usulihim"), and the raa is light with it.
_TAQLIL_AT_A_STOP = re.compile("^(?:وَ)?رَءَا$|ر(?:َ|ًۭ?)ى$")
# wa-nudhuri, yasri, al-qitri: a last raa taught both ways at a stop.
_BOTH_AT_A_STOP = re.compile("(?:نُذُرِۦٓ?|يَسْرِۦ|ٱلْقِطْرِ)$")


def _raa_at_a_stop(units: list[V6Unit], also: list[tuple[int, str]], word: WarshWord) -> None:
    said = word.alone or word.said
    k = max((k for k, u in enumerate(units) if u.code == "ʀ"), default=-1)
    if k < 0:
        return
    if not word.taqlil and _TAQLIL_AT_A_STOP.search(said):
        u = units[k]
        units[k] = V6Unit("ر", u.word_idx, u.gem, u.nasal, u.madd, u.qalqalah, 0)
        also.append((k, "ʀ"))
    elif _BOTH_AT_A_STOP.search(said):
        also.append((k, "ر"))


def _still_raa_is_light(units: list[V6Unit], k: int, word: WarshWord) -> bool:
    """A raa without a vowel, inside the word or because the reader stops on it. Light after a kasra; at a stop also after
    a still yaa, after a kasra and a still letter, and after taqlil (Siraj al-Qari', chapter of the raas)."""
    before = [u.code for u in units[:k]]
    after = [u.code for u in units[k + 1:]]
    if not before or (after and (after[0] in VOWELS or after[0] in HEAVY_NEIGHBOURS)):
        return False
    if before[-1] in ("i", "ī"):
        return not (word.said.startswith("ٱ") and before == ["ء", "i"])
    if after:
        return False
    if before[-1] == "ي" or _SHARAR.search(word.said) or _TAQLIL_THEN_RAA.search(word.text):
        return True
    return before[-1] not in VOWELS and before[-1] not in set("صطقTQ") and before[-2:-1] in (["i"], ["ī"])


def _lam_weight(units: list[V6Unit], k: int, said: str) -> str:
    """'heavy', 'both' or '': a lam with a fatha after a still or fatha-vowelled sad, taa or zaa is heavy (al-Azraq)."""
    if k + 1 < len(units) and units[k + 1].code not in ("a", "ā"):
        return ""
    if k + 1 == len(units) and not re.search(f"ل{SHADDA}?{FATHA}{SHADDA}?$", said):
        return ""  # at a stop, a lam whose vowel is a kasra or a damma stays light: al-fasl
    stopped = k + 1 == len(units)
    codes = [u.code for u in units[:k]]
    if codes and codes[-1] in set("صطظT"):
        return "both" if stopped else "heavy"
    if len(codes) >= 2 and codes[-2] in set("صطظ") and codes[-1] in ("a", "ā"):
        return "both" if stopped or codes[-1] == "ā" else "heavy"
    return ""


def _warsh_weight(units: list[V6Unit], word: WarshWord, stats: Counter[str] | None = None) -> tuple[list[V6Unit], list[tuple[int, str]]]:
    """Units of one word with al-Azraq's raa and lam. Also returns what else is accepted: (position, code)."""
    out = list(units)
    also: list[tuple[int, str]] = []
    taqlil_raa = {word.text[: m.start()].count("ر") for m in re.finditer("رّ?[َ]?ـ?ٰ?ٜ", word.text)}
    taqlil_lam = bool(re.search("لّ?[َ]?ـ?ٰ?ٜ", word.text))
    raas = [k for k, u in enumerate(out) if u.code in "رʀ"]
    lams = [k for k, u in enumerate(out) if u.code == "ل"]
    for nth, k in enumerate(raas):
        u = out[k]
        light = _raa_is_light(out, k, word.said) or _still_raa_is_light(out, k, word) or nth in taqlil_raa
        if nth == 0 and _SHARAR.search(word.said):
            light = True
        if light and u.code == "ʀ":
            both = bool(_BOTH_RAA.search(word.said)) and k + 1 < len(out) and nth not in taqlil_raa
            if both:  # heavy first, light accepted
                also.append((k, "ر"))
            else:
                out[k] = V6Unit("ر", u.word_idx, u.gem, u.nasal, u.madd, u.qalqalah, 0)
            if stats is not None:
                stats["raa both" if both else "raa light"] += 1
        elif u.code == "ʀ" and word.said.startswith("فِرْقٍ"):
            also.append((k, "ر"))  # 26:63: both are taught
    for k in lams:
        weight = _lam_weight(out, k, word.said)
        if not weight:
            continue
        u = out[k]
        if taqlil_lam and k == lams[-1]:  # yaslaha, musalla: light with taqlil, heavy with a plain fatha
            also.append((k, "ɫ"))
        else:
            out[k] = V6Unit("ɫ", u.word_idx, u.gem, u.nasal, u.madd, u.qalqalah, 2)
            if weight == "both":
                also.append((k, "ل"))
        if stats is not None:
            stats["lam heavy" if out[k].code == "ɫ" else "lam both"] += 1
    if _TWO_HAMZAS.match(word.said):
        # Two hamzas in one word: the second as a long a, or softened. Both are recited from al-Azraq.
        k = next((k for k, u in enumerate(out) if u.code == "ā"), -1)
        if k > 0 and out[k - 1].code in "ءرʀه":
            also.append((k, "aءa"))
    return out, also


def _leen_before_hamza(units: list[V6Unit]) -> list[V6Unit]:
    """shay', saw': al-Azraq holds the still yaa or waw before a hamza of the same word (4 or 6 counts)."""
    out = list(units)
    for k in range(1, len(out) - 1):
        u = out[k]
        if u.code in "وي" and u.gem == 0 and out[k - 1].code == "a" and out[k + 1].code == "ء":
            out[k] = V6Unit(u.code, u.word_idx, u.gem, u.nasal, 6, u.qalqalah, u.tafkheem)
    return out


class Builder:
    def __init__(self) -> None:
        self.inv = V6Inventory("45")
        self.moshaf = MoshafAttributes(**PROFILE)
        self.stats: Counter[str] = Counter()
        self.short: dict[tuple[Any, ...], Any] = {}

    def units(self, words: list[WarshWord], sura: int, aya: int, pausal: bool, count: bool = False) -> tuple[list[list[V6Unit]], list[list[tuple[int, str]]]]:
        """`_units`, remembering short phrases: most words are said alone or in pairs many times."""
        if count or len(words) > 3:
            return self._units(words, sura, aya, pausal, count)
        key = (pausal, sura if sura in SURAH_RULES else 0, *words)
        if key not in self.short:
            self.short[key] = self._units(words, sura, aya, pausal, count)
        return self.short[key]

    def _units(self, words: list[WarshWord], sura: int, aya: int, pausal: bool, count: bool = False) -> tuple[list[list[V6Unit]], list[list[tuple[int, str]]]]:
        """Units per word of words said in one breath: the first keeps its hamza, the others lose it to naql."""
        texts = [w.said for w in words]
        if pausal and words[-1].alone:
            texts[-1] = words[-1].alone
        for i in range(1, len(texts)):
            if words[i].softened:
                texts[i] = words[i].softened + texts[i][1:]
        # What crosses into a word that is not in this breath: a nun left bare for the next word is a plain nun here.
        if pausal:
            texts[-1] = _stopped(texts[-1])
        flat = phonetize_to_v6_units(" ".join(texts), texts, self.moshaf, self.inv, sura_idx=sura, aya_idx=aya, is_pausal_end=pausal)
        by: list[list[V6Unit]] = [[] for _ in words]
        for u in flat:
            by[u.word_idx].append(u)
        if words[0].start and len(by[0]) > 1 and by[0][0].code == "ء":
            # A breath that begins with a hamzat wasl: the vowel is the one the mushaf shows.
            hamza, *rest = by[0]
            if _WASL_THEN_HAMZA.match(texts[0]) and len(rest) > 1 and rest[1].code in "يو":  # itina, utumina
                by[0] = [hamza, V6Unit(LONG_OF[words[0].start], 0, madd=1), *rest[2:]]
            elif rest[0].code != words[0].start:
                by[0] = [hamza, V6Unit(words[0].start, 0), *rest[1:]]
        for i in range(1, len(words)):
            if words[i].naql and by[i] and by[i][0].code == "ء":
                by[i] = by[i][1:]
                if by[i - 1]:
                    p = by[i - 1][-1]
                    if p.qalqalah:
                        by[i - 1][-1] = V6Unit(QALQALAH_TO_PLAIN.get(p.code, p.code), p.word_idx, p.gem, p.nasal, p.madd, 0, p.tafkheem)
            if by[i - 1] and by[i - 1][-1].code == "i" and re.search("[\u064b-\u064d]", words[i - 1].said[-3:]) and words[i].text[0] in "\u0872\u0873\u0878":
                # A tanween before a hamzat wasl whose verb has a damma: khabithatinu-jtuththat (Nafi'), not -tini-
                by[i - 1][-1] = V6Unit("u", i - 1)
            if by[i - 1] and by[i - 1][-1].code in SHORT_OF and re.match("ٱل[\u064e-\u0650]", words[i].said):
                # yuhyi l-arda: a long vowel is short before the article, also when naql gives its lam a vowel
                v = by[i - 1][-1]
                by[i - 1][-1] = V6Unit(SHORT_OF[v.code], v.word_idx)
            if by[i] and _WASL_THEN_HAMZA.match(words[i].said) and by[i][0].code in "يو" and by[i - 1] and by[i - 1][-1].code in LONG_OF:
                # ya salihu + i'tina: the still hamza is read as the long vowel of the word before
                v = by[i - 1].pop()
                by[i][0] = V6Unit(LONG_OF[v.code], i, madd=1, tafkheem=v.tafkheem)
        also = []
        for i, w in enumerate(words):
            weighed, extra = _warsh_weight(by[i], w, self.stats if count else None)
            by[i] = _leen_before_hamza(weighed)
            also.append(extra)
        for i in range(1, len(words)):
            # unzuri la: the raa takes the kasra of the hamza that naql drops, and any kasra makes it light
            if words[i].naql and by[i] and by[i][0].code == "i" and by[i - 1] and by[i - 1][-1].code == "ʀ":
                u = by[i - 1][-1]
                by[i - 1][-1] = V6Unit("ر", u.word_idx, u.gem, u.nasal, u.madd, u.qalqalah, 0)
        if pausal:
            _raa_at_a_stop(by[-1], also[-1], words[-1])
        return by, also

    @staticmethod
    def _forms(units: list[V6Unit], also: list[tuple[int, str]]) -> list[str]:
        code = _units_code(units)
        forms = [code]
        for k, c in also:
            forms.append(code[:k] + c + code[k + 1:])
        return forms

    def ayah(self, sura: int, aya: int, raw: list[str]) -> dict[str, Any]:
        """One ayah in the layout of `build_ref_v6.build_ayah_entry`."""
        words = rewrite(raw)
        if aya == 1 and sura in MUQATTAAT:
            words[0] = WarshWord(raw[0], Aya(sura, 1).get().uthmani_words[0])
            if sura == 42:  # ha-mim and 'ayn-sin-qaf are one ayah in the Madani count
                words[1] = WarshWord(raw[1], Aya(sura, 2).get().uthmani_words[0])
            if sura == 29:  # alif-lam-mima ahasiba: the meem takes the vowel of the hamza
                words[1] = replace(words[1], naql=True)
        n = len(words)
        by, also = self.units(words, sura, aya, True, count=True)
        if (sura, aya) == (36, 1):  # ya-sin wal-qur'an: al-Azraq merges the nun into the waw, with ghunna
            u = by[1][0]
            by[0], by[1] = by[0][:-1], [V6Unit(u.code, u.word_idx, 1, 1, u.madd, 0, u.tafkheem), *by[1][1:]]
        flat = [V6Unit(u.code, i, u.gem, u.nasal, u.madd, u.qalqalah, u.tafkheem) for i, us in enumerate(by) for u in us]
        p, offsets, holds = assemble_continuous(flat, n)
        waqf: list[list[str]] = []
        iso: list[list[str]] = []
        wm: list[int] = []
        for i in range(n):
            alone, alone_also = self.units(words[i:i + 1], sura, aya, True)
            iso_forms = self._forms(alone[0], alone_also[0])
            if i == n - 1:
                stop, stop_also = by[i], also[i]
            elif i == 0:
                stop, stop_also = alone[0], alone_also[0]
            else:
                pair, pair_also = self.units(words[i - 1:i + 1], sura, aya, True)
                stop, stop_also = pair[1], pair_also[1]
            waqf_forms = self._forms(stop, stop_also)
            # Accepted besides the connected form: the other weight, and the hamza a reader says again after a breath.
            extra = self._forms(by[i], also[i])[1:]
            if words[i].naql and i > 0:
                extra.append("ء" + _units_code(by[i]))
            for f in extra:
                if f not in waqf_forms and f not in iso_forms:
                    iso_forms.append(f)
            for f in waqf_forms + iso_forms + [_units_code(by[i])]:
                _check_word_invariants(f"{sura}:{aya}:{i + 1}", f, self.inv)
            waqf.append(waqf_forms)
            iso.append(iso_forms)
            wm.append(_waqf_madd_of(stop))
        # The last word joined to the next ayah, before a neutral letter as in the Hafs build.
        neutral = WarshWord("", "عَ" if re.search("حْ$", words[-1].said) else "حَ")
        if words[-1].said in ("",) or (n == 1 and sura in MUQATTAAT and aya == 1):
            joined = p[offsets[-1]:]
        else:
            last = re.sub("([ًٌٍ])[ۭۢ]", r"\1", re.sub("ٓ(?=ا۟$|$)", "", words[-1].said))
            tail = [*words[max(0, n - 2):n - 1], WarshWord(words[-1].text, last, words[-1].naql, words[-1].softened, words[-1].taqlil), neutral]
            joined = _units_code(self.units(tail, sura, aya, False)[0][len(tail) - 2])
        return {"s": sura, "a": aya, "w": list(raw), "p": p, "o": offsets, "holds": holds, "waqf": waqf, "wm": wm, "iso": iso, "we": joined}


_data: dict[str, Any] = {}


def _ayahs(block: tuple[int, int, int]) -> tuple[list[dict[str, Any]], list[str], Counter[str]]:
    b = _data["builder"]
    b.stats = Counter()
    rows, errors = [], []
    s, first, last = block
    info = _data["surahs"][s - 1]
    starts, words = _data["ayah_starts"], _data["words"]
    for a in range(first, last + 1):
        k = info["first_ayah"] + a - 1
        raw = words[starts[k]: starts[k + 1] if k + 1 < len(starts) else len(words)]
        try:
            rows.append(b.ayah(s, a, raw))
        except Exception as e:  # noqa: BLE001  reported, and the build fails unless --allow-errors
            errors.append(f"{s}:{a} {type(e).__name__}: {str(e)[:150]} | {' '.join(raw)}")
    return rows, errors, b.stats


def _init(path: str) -> None:
    _data.update(json.loads(Path(path).read_text(encoding="utf-8")), builder=Builder())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", type=Path, required=True)
    ap.add_argument("--surahs", default="1-114", help="for example 78-114, or 1,78-114")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--allow-errors", action="store_true")
    args = ap.parse_args()
    surahs = [s for part in args.surahs.split(",") for s in range(int(part.split("-")[0]), int(part.split("-")[-1]) + 1)]
    _init(str(args.text))
    blocks = [(s, a, min(a + 19, n)) for s in surahs for n in [_data["surahs"][s - 1]["ayah_count"]] for a in range(1, n + 1, 20)]
    with Pool(args.jobs, _init, (str(args.text),)) as pool:
        done = pool.map(_ayahs, blocks, chunksize=1)
    ayahs = [r for rows, _, _ in done for r in rows]
    errors = [e for _, es, _ in done for e in es]
    stats: Counter[str] = sum((c for _, _, c in done), Counter())
    for e in errors:
        print("ERROR", e, file=sys.stderr)
    if errors and not args.allow_errors:
        raise SystemExit(f"{len(errors)} ayahs failed")

    b = Builder()
    opening = Aya(1, 1).get()  # the same words in both readings
    basmala = _units_code(phonetize_to_v6_units(opening.uthmani, opening.uthmani_words, b.moshaf, b.inv, sura_idx=1, aya_idx=1))
    doc = {
        "version": "ref-warsh-v6-45-draft",
        "license": "Draft for local tests. Do not redistribute: the terms of the Warsh text files are not settled.",
        "source": "King Fahd Glorious Qur'an Printing Complex, UthmanicWarsh v3.0, via https://github.com/quran-ws/quran-text",
        "profile": {**PROFILE, "rewaya": "warsh", "tariq": "al-Azraq", "madd_monfasel_len": 6, "madd_mottasel_len": 6, "madd_mottasel_waqf": 6},
        "capabilities": {
            "legalVariants": True, "occurrences": True, "competingHypotheses": True,
            "declaredFlankAnchor": True, "prosodyHolds": True, "boundaryToken": False,
        },
        "inventory": b.inv.to_manifest_dict(),
        "holds_schema": {"madd": {str(k): v for k, v in MADD_CLASSES.items()}},
        "basmala": basmala,
        "ayahs": ayahs,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(ayahs)} ayahs, {sum(len(a['w']) for a in ayahs)} words, {sum(len(a['p']) for a in ayahs)} tokens, {len(errors)} errors; {dict(stats)} -> {args.out}")


if __name__ == "__main__":
    main()
