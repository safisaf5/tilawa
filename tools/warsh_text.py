"""Warsh 'an Nafi' (tariq al-Azraq): King Fahd Complex text -> the spelling `quran-transcript` reads.

`quran-transcript` only knows the Hafs text as Tanzil spells it. The King Fahd Complex Warsh text (UthmanicWarsh v3.0)
writes the same sounds in another way: its own letters for a word-initial alif (U+0870-0879), a hamza that is not said
because its vowel moved to the letter before (naql), Maghribi yaa, and so on. This module rewrites the spelling only, one
output word per input word. It never changes a reading.

Several rules (prefixes before a hamzat wasl, naql into the article, a nun merged into the next word) follow `warsh.py` of
HisnLabs tajweed-v2 (Apache-2.0, https://huggingface.co/Hisnlabs/tajweed-v2), rewritten and corrected here. Credit it if
this file is ever merged.

What the target spelling cannot carry is returned beside the words instead of being lost silently (`WarshWord.taqlil`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

FATHA, DAMMA, KASRA, SHADDA, SUKUN = "\u064e", "\u064f", "\u0650", "\u0651", "\u0652"
FATHATAN, DAMMATAN, KASRATAN = "\u064b", "\u064c", "\u064d"
MADDA, HAMZA_ABOVE, HAMZA_BELOW, DAGGER, TATWEEL = "\u0653", "\u0654", "\u0655", "\u0670", "\u0640"
SILENT, SMALL_MEEM, LOW_MEEM = "\u06df", "\u06e2", "\u06ed"
WASL, ALEF_MAQSURA, YEH_BARREE = "\u0671", "\u0649", "\u06d2"
V = FATHA + DAMMA + KASRA
TANWEEN = FATHATAN + DAMMATAN + KASRATAN
LETTER = "\u0621-\u063a\u0641-\u064a"

# The Complex writes a word-initial alif with letters of its own. With one of the wasl signs it is a hamzat wasl.
_ALEFS = "\u0870-\u0879"
_WASL_ALEF = re.compile(f"[{_ALEFS}][\u065c\u06ec\u0888]+|\u0878{FATHA}")
# The sign says which vowel a reader begins with: a dot below is a kasra, above a fatha, in the middle a damma.
_START = re.compile(f"^[{_ALEFS}](?:(?P<i>\u065c)|(?P<a>\u06ec)|(?P<u>\u0888))|^(?P<u2>\u0878{FATHA})")
# U+065C below any other letter is taqlil: the fatha leans towards a kasra.
_TAQLIL = re.compile(f"(?<![{_ALEFS}{FATHA}])({DAGGER}?)\u065c")

# Spellings that occur once or a few times: (in the text, to read).
_RARE = (
    ("\u0623\u064e\u064a\u065c", "\u0623\u064e\u0626\u0650"),  # 9:12 a'imma, softened second hamza
    # 7:122, 20:70, 26:48 a-amantum and 43:58 a-alihatuna: three hamzas, the second softened and never turned into a long a
    # (an-Nashr, chapter of two hamzas in one word)
    ("\u0621\u064e\u0876\u0670", "\u0621\u064e\u0621\u064e\u0627"),
    ("\u0644\u0650\u0627\u064e\u0647\u064e\u0628", "\u0644\u0650\u064a\u064e\u0647\u064e\u0628"),  # 19:18 li-yahaba
    ("\u0870\u06ec\u0644\u0651\u064f\u0627", "\u0644\u0651\u064f"),  # 53:49 'adal-lula
    (  # 43:58 jadalan bal: the small meem of the iqlab is missing in the text
        "\u062c\u064e\u062f\u064e\u0644\u0627\u064e \u0628",
        "\u062c\u064e\u062f\u064e\u0644\u0627\u064e\u06e2 \u0628",
    ),
    ("\u0878\u064e\u0634\u0652\u0647", "\u0870\u0623\u064f\u0634\u0652\u0647"),  # 43:18 a-ushhidu: two hamzas
    ("\u0631\u0654\u0652\u062a", "\u0631\u064e\u0623\u0652\u062a"),  # 2:71 fa-ddara'tum
    ("\u0628\u0650\u0623\u064e\u064a\u064e\u064a\u0652\u062f", "\u0628\u0650\u0623\u064e\u064a\u0652\u062f"),  # 51:47 bi-aydin: one of the two yaas is not said
    # 33:4, 58:2, 65:4 twice: al-la'i, with a softened hamza and no yaa
    ("\u0644\u065c\u06d2\u0652", "\u0644" + SHADDA + FATHA + DAGGER + MADDA + TATWEEL + HAMZA_ABOVE + KASRA),
    # 17:7 li-yasu'u: the long u before the hamza has no sign of its own in the text
    ("\u0644\u0650\u064a\u064e\u0633\u064f\u0640\u0654", "\u0644\u0650\u064a\u064e\u0633\u064f\u06e5\u0653\u0640\u0654"),
    # 18:37 lakinna huwa: "but I", whose last a is only said at a stop
    ("\u0644\u0651\u064e\u0670\u0643\u0650\u0646\u0651\u064e\u0627 \u0647\u064f\u0648\u064e", "\u0644\u0651\u064e\u0670\u0643\u0650\u0646\u0651\u064e\u0627\u06e0 \u0647\u064f\u0648\u064e"),
)

# al-lati, "those who" for women, ten times (4:15, 4:23 three times, 4:34, 4:126, 12:50, 24:58, 33:50 twice). The text
# writes it like al-lati, "the one who", with no sign for its long a: only the word after it tells them apart.
_ALLATI = re.compile(
    f"(?<=\u0644)(?=\u062a{KASRA}\u06d2{MADDA}? (?:"
    "\u064a\u064e\u0627\u062a\u0650\u064a\u0646\u064e"  # yatina
    "|\u0623\u064e\u0631\u0652\u0636\u064e\u0639\u0652\u0646\u064e\u0643\u064f\u0645"  # arda'nakum
    "|\u0641\u0650\u06d2 \u062d\u064f\u062c\u064f\u0648\u0631\u0650\u0643\u064f\u0645"  # fi hujurikum
    "|\u062f\u064e\u062e\u064e\u0644\u0652\u062a\u064f\u0645"  # dakhaltum
    "|\u062a\u064e\u062e\u064e\u0627\u0641\u064f\u0648\u0646\u064e"  # takhafuna
    "|\u0644\u064e\u0627 \u062a\u064f\u0648\u062a\u064f\u0648\u0646\u064e\u0647\u064f\u0646"  # la tutunahunna
    "|\u0642\u064e\u0637\u0651\u064e\u0639\u0652\u0646\u064e"  # qatta'na
    "|\u0644\u064e\u0627 \u064a\u064e\u0631\u0652\u062c\u064f\u0648\u0646\u064e"  # la yarjuna
    "|\u0621\u064e\u0627\u062a\u064e\u064a\u0652\u062a\u064e"  # atayta
    "|\u0647\u064e\u0627\u062c\u064e\u0631\u0652\u0646\u064e"  # hajarna
    "))"
)

# Naql between two words: the first ends with the moved vowel (or a tanween), the second opens with a bare Complex alef,
# or with alef + dagger alef for hamza + long a. A hamza that is said is always written as a hamza.
_NAQL = re.compile(
    f"(?:(?P<letter>.)[{V}](?P<mute>\u0627{SUKUN})?"
    f"|(?P<tanween>[{TANWEEN}\u08f0-\u08f2][\u0627\u0649\u064a\u06d2]?[{LOW_MEEM}{SMALL_MEEM}]?))"
    "(?P<space>\u200f? +)(?P<alef>[\u0870\u0872\u0873\u0874]|\u0627\u0670|\u0622)"
)
_NAQL_HAMZA = {
    "\u0870": "\u0623" + FATHA,
    "\u0872": "\u0623" + DAMMA,
    "\u0873": "\u0623" + DAMMA,
    "\u0874": "\u0625" + KASRA,
    "\u0627\u0670": "\u0621" + FATHA + "\u0627",
    "\u0622": "\u0621" + FATHA + "\u0627",
}
_NAQL_IN_WORD = re.compile(f"(?<=[{V}])[\u0870\u0872\u0873\u0874]")  # 7:97 awa-amina
# After the question's hamza and its fa/ba, the alef is a hamzat wasl: "a-fattakhadhtum", "a-billahi".
_QUESTION_WASL = re.compile(f"(?<= {FATHA}[\u0628\u0641][{FATHA}{KASRA}])\u0627(?=\u0644|.[{V}]?{SHADDA})")
# Two hamzas that meet between two words, the second with a fatha: it is read yaa after a kasra, waw after a damma.
_IBDAL = re.compile(f"(?<=[\u0621\u0623\u0624\u0626{HAMZA_ABOVE}{HAMZA_BELOW}])([{DAMMA}{KASRA}])((?:\u0627{SUKUN})?\u200f? +)[\u0876\u0887](?={FATHA})")
_TWIN_HAMZA = re.compile(f"(?<=[\u0621\u0623\u0624\u0626{HAMZA_ABOVE}{HAMZA_BELOW}])([{V}])( +)\u0627(?!{DAGGER})")
_DOT_HAMZA = re.compile(f"(?<!\\S)\u0887(?={FATHA}\u0627)")

_HAMZA_LETTERS = str.maketrans({
    "\u0870": "\u0623" + FATHA, "\u0872": "\u0623" + DAMMA, "\u0873": "\u0623" + DAMMA, "\u0874": "\u0625" + KASRA,
    "\u0876": "\u0623", "\u0878": "\u0623" + DAMMA, "\u0879": "\u0625",
    "\u0887": None, "\u0888": None, "\u06ec": None, "\u065c": None, "\u200f": None,
    "\u08f0": FATHATAN + LOW_MEEM, "\u08f1": DAMMATAN + LOW_MEEM, "\u08f2": KASRATAN + LOW_MEEM,
})
_IQLAB = {FATHA: FATHATAN, DAMMA: DAMMATAN, KASRA: KASRATAN}

# Marks private to this module, removed before the words are returned.
_MARK_NAQL, _MARK_IBDAL = "\ue000", "\ue001"

_PREFIX = f"^((?:\u0623{FATHA})?(?:[\u0648\u0641\u0628\u0643\u0644]{SHADDA}?[{V}]?){{0,2}})"


@dataclass(frozen=True)
class WarshWord:
    text: str  # verbatim word of the Complex's text
    said: str  # the word in the phonetizer's spelling, with its hamza even when naql drops it in connected reading
    naql: bool = False  # joined to the word before, its opening hamza is not said (only its vowel)
    softened: str = ""  # joined to the word before, its opening hamza is read as this letter (yaa or waw)
    taqlil: int = 0  # how many of its vowels are read with taqlil: the target spelling has no sign for it
    start: str = ""  # for a hamzat wasl, the vowel (a, i, u) a reader begins with, from the sign on it
    alone: str = ""  # when a reader stops on it: `said` with the long vowel that is dropped before the article ("fi")


def _naql(m: re.Match[str]) -> str:
    if m["tanween"]:
        before = m["tanween"]
    else:
        before = m["letter"] + SUKUN + (m["mute"] or "")
    return before + m["space"] + _MARK_NAQL + _NAQL_HAMZA[m["alef"]]


def _hamza_letters(text: str) -> str:
    for written, read in _RARE:
        text = text.replace(written, read)
    text = _ALLATI.sub(SHADDA + FATHA + DAGGER, text)
    text = _TAQLIL.sub(FATHA + r"\1", text)
    text = _WASL_ALEF.sub(WASL, text)
    text = _IBDAL.sub(lambda m: m[1] + m[2] + _MARK_IBDAL + ("\u064a" if m[1] == KASRA else "\u0648") + "\u0623", text)
    # The question's prefix is recognised on the bare vowel, before the hamza is written back.
    bare = _NAQL.sub(lambda m: _naql(m)[: -len(_NAQL_HAMZA[m["alef"]])] + _NAQL_HAMZA[m["alef"]][1:], text)
    marked = _QUESTION_WASL.sub(WASL, bare.replace(_MARK_NAQL, ""))
    text = _NAQL.sub(_naql, text)
    if marked != bare.replace(_MARK_NAQL, ""):
        text = re.sub(f"({_MARK_NAQL}\u0623{FATHA}[\u0628\u0641][{FATHA}{KASRA}])\u0627(?=\u0644|.[{V}]?{SHADDA})", r"\1" + WASL, text)
    text = _NAQL_IN_WORD.sub("", text)
    # The same dot on a letter that is not an alef: the kasra of si'a, said with ishmam (11:76, 29:33, 67:28).
    text = re.sub(f"([{LETTER}])\u06ec(?=[\u06d2\u064a])", r"\1" + KASRA, text).replace(KASRA + "\u06d2" + MADDA + "\u0621", KASRA + "\u064a" + MADDA + "\u0621")
    # Two hamzas with the same vowel that meet between two words: the second is only softened, and is written as a bare alef.
    text = _TWIN_HAMZA.sub(lambda m: m[1] + m[2] + ("\u0625" if m[1] == KASRA else "\u0623") + m[1], text)
    text = _DOT_HAMZA.sub("\u0621", text)
    text = re.sub("(?<!\\S)\u0887\u0627", "\u0621" + FATHA + "\u0627", text)  # 15:61, 54:41: ja'a ala
    # A dot inside a word is a softened hamza whose vowel is not written: u in these three words, i in all the others.
    text = re.sub(f"(?:\u0648{SUKUN})?\u0887(?=\u0646{FATHA}\u0628|\u0646\u0632|\u0644{SUKUN}\u0642)", "\u0621" + DAMMA, text)
    text = re.sub(f"(?<={FATHA})\u0887|(?<=\u0870)\u0887", "\u0621" + KASRA, text)
    # Maghribi yaa: with a hamza it is its seat, alone it is a final yaa without dots.
    text = re.sub(f"{YEH_BARREE}([{V}{TANWEEN}{SUKUN}\u08f0-\u08f2]*)[{HAMZA_ABOVE}{HAMZA_BELOW}]", "\u0626\\1", text)
    text = text.replace("\u06d3", "\u0626").replace(YEH_BARREE, ALEF_MAQSURA).replace(HAMZA_BELOW, HAMZA_ABOVE)
    text = text.replace("\u06d1", "\u064a").replace("\u0622", "\u0621" + FATHA + "\u0627").replace("\u08c9", "\u06e6")
    text = re.sub(f"\u0879(?![{V}])", "\u0625" + KASRA, text)  # a softened second hamza whose kasra is not written
    text = text.translate(_HAMZA_LETTERS)
    text = re.sub(f"([{V}]){SMALL_MEEM}", lambda m: _IQLAB[m[1]] + SMALL_MEEM, text)
    return re.sub(f"([\u0623\u0625])([{V}])\\2", r"\1\2", text)


def _letters(w: str) -> str:
    """One word: Tanzil's order of signs and its conventions for silent letters, seats and the article."""
    w = re.sub(f"([{V}{TANWEEN}])([{LOW_MEEM}{SMALL_MEEM}]?){SHADDA}", SHADDA + r"\1\2", w)
    w = re.sub(f"{TATWEEL}([{V}]){DAGGER}{HAMZA_ABOVE}", TATWEEL + HAMZA_ABOVE + r"\1" + TATWEEL + DAGGER, w)
    w = re.sub(f"{TATWEEL}([{V}]){HAMZA_ABOVE}", TATWEEL + HAMZA_ABOVE + r"\1", w)
    w = re.sub(f"[\u064a\u0649]([{V}]?){HAMZA_ABOVE}", "\u0626\\1", w)
    w = re.sub(f"\u0648([{V}]?){HAMZA_ABOVE}", "\u0624\\1", w)
    w = w.replace("\u0623" + MADDA, "\u0621" + FATHA + "\u0627")
    # tanween written on its seat goes on the letter before it
    w = re.sub(f"{FATHA}?([\u0627]){FATHATAN}([{LOW_MEEM}{SMALL_MEEM}]?)", FATHATAN + r"\2\1", w)
    w = re.sub(f"{FATHA}?[\u0649\u064a]{FATHATAN}([{LOW_MEEM}{SMALL_MEEM}]?)$", FATHATAN + r"\1" + ALEF_MAQSURA, w)
    w = re.sub(f"\u064a(?={DAGGER})", ALEF_MAQSURA, w)
    w = re.sub(f"\u064a(?={MADDA}?$)", ALEF_MAQSURA, w)
    w = re.sub(f"\u064a(?={KASRA}$)", ALEF_MAQSURA, w)
    # silent letters: a waw with a sukun after a damma, a yaa with a sukun after a kasra (tilqa'i, mala'ihi)
    w = re.sub(f"{KASRA}[\u064a\u0649]{SUKUN}(?=[{LETTER}]|$)", lambda m: KASRA + ("\u064a" + SILENT if m.end() < len(m.string) else ""), w)
    w = w.replace(DAMMA + "\u0648" + SUKUN, DAMMA + "\u0648" + SILENT).replace("\u0627" + SUKUN, "\u0627" + SILENT)
    # hamzat wasl after a prefix: an alef whose next letter has no vowel. An alef before a vowelled letter is a long a
    # (kana, walidun), except in the article after naql ("wal-ardi" is written wa-alef-lam-fatha-alef).
    w = re.sub(_PREFIX + f"\u0627(?=[{LETTER}](?:[{SHADDA}{SUKUN}{SMALL_MEEM}]|[{LETTER}{ALEF_MAQSURA}]|$))", r"\1" + WASL, w)
    w = re.sub(f"^((?:\u0648{FATHA})?\u062a{FATHA})\u0627(?=\u0644\u0644)", r"\1" + WASL, w)  # ta-llahi, wa-ta-llahi
    w = re.sub(_PREFIX + f"\u0627(?=\u0644[{V}](?:\u0627(?!{SILENT})|{DAGGER}))", r"\1" + WASL, w)
    w = re.sub(f"^((?:[\u0648\u0641]{FATHA})?)\u0627{DAGGER}", r"\1" + "\u0621" + FATHA + "\u0627", w)
    # al-layl is written with one lam, like the relative pronouns below
    w = re.sub(f"{WASL}\u0644{SHADDA}?{FATHA}?\u064a{SUKUN}\u0644", WASL + "\u0644" + SHADDA + FATHA + "\u064a" + SUKUN + "\u0644", w)
    # ana is short when joined; the text writes a madda where Nafi' lengthens it (before a hamza)
    w = re.sub(f"^((?:[\u0648\u0641]{FATHA})?\u0623{FATHA}\u0646{FATHA}\u0627)$", r"\1" + "\u06e0", w)
    # Allah after li-, and the relative pronouns, are written with one lam less
    w = re.sub(f"^((?:[\u0648\u0641]{FATHA})?\u0644{SHADDA}?{KASRA})\u0644\u0647", r"\1" + "\u0644" + SHADDA + FATHA + "\u0647", w)
    w = re.sub(f"({WASL}|^(?:[\u0648\u0641]{FATHA})?\u0644{SHADDA}?[{KASRA}{FATHA}])\u0644(?=[\u0630\u062a]{KASRA}|\u0630{FATHA}(?:{DAGGER}|\u064a{SUKUN})\u0646)", r"\1" + "\u0644" + SHADDA + FATHA, w)
    return w


_ARTICLE = f"(?:(?:{WASL}|^(?:[\u0648\u0641]{FATHA})?\u0644{SHADDA}?[{KASRA}{FATHA}])\u0644"
# Every article + hamza + long a of the Qur'an, by the letters after the alef (checked word by word against the Hafs text).
_LONG_ARTICLE = re.compile(
    "\u062e\u0631|\u064a[\u062a\u0629]|\u062b\u0645\u064a\u0646|\u0645\u0631\u0648\u0646|\u0641\u0644\u064a\u0646|\u0635\u0627\u0644|\u0643\u0644\u064a\u0646"
    "|\u0645\u0646\u064a\u0646|\u0644\u0647\u0629|\u0641\u0627\u0642|\u0632\u0641\u0629|\u0646$"
)


def _article_naql(w: str) -> str:
    """Naql into the article: `al-ard` is written lam-fatha-alef-raa. The alef is only the old seat of the hamza, unless
    the hamza had a long a (al-akhira). The Warsh spelling writes both the same way (al-akhira, al-ajal)."""
    w = re.sub(_ARTICLE + f"[{DAMMA}{KASRA}])\u0627", lambda m: m[0][:-1], w)
    m = re.search(_ARTICLE + f"{FATHA})\u0627(?=[{LETTER}])", w)
    if m and not _LONG_ARTICLE.match(re.sub(f"[^{LETTER}]", "", w[m.end():])):
        w = w[: m.end() - 1] + w[m.end():]
    return w


def _start(text: str) -> str:
    m = _START.match(text)
    return "" if not m or text.startswith("\u0878\u064e\u0634\u0652\u0647") else m.lastgroup[0]  # 43:18: two hamzas, no hamzat wasl


def rewrite(words: list[str]) -> list[WarshWord]:
    """Consecutive words of the Complex's text -> one `WarshWord` each."""
    ws = [_letters(w) for w in _hamza_letters(" ".join(words)).split()]
    if len(ws) != len(words):
        raise ValueError(f"{len(words)} words became {len(ws)}: {' '.join(words)}")
    out: list[WarshWord] = []
    for i, w in enumerate(ws):
        naql, softened = _MARK_NAQL in w, ""
        if _MARK_IBDAL in w:
            at = w.index(_MARK_IBDAL)
            softened = w[at + 1]
            w = w[:at] + w[at + 2:]
        w = _letters(w.replace(_MARK_NAQL, ""))
        ws[i] = _article_naql(w)
        out.append(WarshWord(words[i], ws[i], naql, softened, len(_TAQLIL.findall(words[i]))))
    # What crosses a word boundary
    said = [x.said for x in out]
    alone = [""] * len(said)
    for i in range(1, len(said)):
        a, b = said[i - 1], said[i]
        # A long vowel is not said before the article, even when naql gives its lam a vowel ("fi l-ardi").
        if re.match(f"{WASL}\u0644[{V}]", b):
            short = re.sub(f"([{V}])[\u0627\u0649\u064a\u0648]{DAGGER}?(?:\u0627{SILENT})?$", r"\1", a)
            if short != a:
                alone[i - 1], a = a, short
        if len(b) > 1 and b[1] == SHADDA:
            a = re.sub(f"\u0646{SUKUN}$", "\u0646", a)
            if b[0] in "\u064a\u0648" and re.search(f"(?:\u0646|[{TANWEEN}]{LOW_MEEM}?[\u0627\u0649]?)$", a):
                b = b[0] + b[2:]
        said[i - 1], said[i] = a, b
    return [WarshWord(x.text, s, x.naql, x.softened, x.taqlil, _start(x.text), f) for x, s, f in zip(out, said, alone)]
