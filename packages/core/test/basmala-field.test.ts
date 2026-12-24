import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { createChecker, createTracker, fatihaMeta, loadReferenceIndex } from "../src/index.js";
import type { CheckerEvent, PhonemeEvidence, PhraseAsset, ReferenceAssetV6, ReferenceIndex, WordRef } from "../src/index.js";

const asset: ReferenceAssetV6 = JSON.parse(readFileSync(new URL("../assets/ref-v6-45.json", import.meta.url), "utf8"));
const phrases: PhraseAsset = JSON.parse(readFileSync(new URL("../assets/phrases-v1.json", import.meta.url), "utf8"));
const basmala = asset.ayahs!.find((x) => x.s === 1 && x.a === 1)!.p;

/** The Hafs reference numbered as the Madani count does it: no ayah is the basmala, and 1:1 is al-hamdu li-llah. */
const madani: ReferenceAssetV6 = {
  ...asset,
  basmala,
  ayahs: asset.ayahs!.filter((x) => !(x.s === 1 && x.a === 1)).map((x) => (x.s === 1 ? { ...x, a: x.a - 1 } : x)),
};
/** Juz 'Amma alone. */
const partial: ReferenceAssetV6 = { ...asset, basmala, ayahs: asset.ayahs!.filter((x) => x.s >= 78) };

const w = (surah: number, ayah: number, word: number): WordRef => ({ surah, ayah, word });
const ayahP = (index: ReferenceIndex, s: number, a: number) =>
  index.words.filter((x) => x.surah === s && x.ayah === a).map((x) => index.phonemes.slice(x.start, x.end)).join("");

/** Say `said`, one phoneme every 60 ms, with a pause after the basmala; the last place and the confirmed errors. */
const recite = (index: ReferenceIndex, said: string, passage?: { from: WordRef; to: WordRef }) => {
  const tracker = createTracker(index, { phrases, ...(passage && { passage }) });
  const checker = createChecker(index, { phrases, ...(passage && { passage }) });
  const errors: string[] = [];
  let place: WordRef | undefined;
  const take = (events: CheckerEvent[]) => {
    for (const e of events) if (e.state === "confirmed") errors.push(`${e.errorClass} ${e.location.surah}:${e.location.ayah}:${e.location.word}`);
  };
  const heard = [...(basmala + said)].map((p, i) => {
    const start = i * 3 + (i < basmala.length ? 0 : 25);
    return { p, start, end: start + 1, conf: 0.99 };
  });
  for (let i = 0; i < heard.length; i += 8) {
    const chunk: PhonemeEvidence = { inventory: index.inventoryId, frameMs: 20, phonemes: heard.slice(i, i + 8) };
    const positions = tracker.push(chunk);
    for (const e of positions) if (e.type === "position" && e.state === "locked" && e.observed[0]) place = e.observed[0].word;
    take(checker.push(chunk, positions));
  }
  take(checker.end(tracker.end()));
  return { place, errors };
};

describe("a reference that gives its basmala apart from its ayahs", () => {
  it("leaves the Hafs reference as it was: the basmala is 1:1", () => {
    const index = loadReferenceIndex(asset);
    expect(index.basmala).toBeUndefined();
    expect(fatihaMeta(index)).toEqual({
      basmala, ayah1Start: 0, ayah2Start: basmala.length,
      rabbiWord: index.words.findIndex((x) => x.surah === 1 && x.ayah === 2 && x.word === 3),
    });
  });

  it("does not take al-hamdu li-llah for the basmala when it is 1:1", () => {
    const index = loadReferenceIndex(madani);
    expect(fatihaMeta(index)).toEqual({ basmala, ayah1Start: -1, ayah2Start: 0, rabbiWord: 2 });
  });

  it("follows al-Fatiha after a basmala, declared from 1:1 or free", () => {
    const index = loadReferenceIndex(madani);
    const said = [1, 2, 3, 4, 5, 6].map((a) => ayahP(index, 1, a)).join("");
    for (const passage of [undefined, { from: w(1, 1, 1), to: w(1, 6, 9) }]) {
      const { place, errors } = recite(index, said, passage);
      expect(place).toMatchObject({ surah: 1, ayah: 6 });
      expect(errors).toEqual([]);
    }
  });

  it("works on a reference without al-Fatiha, from its first word", () => {
    const index = loadReferenceIndex(partial);
    expect(fatihaMeta(index)).toEqual({ basmala, ayah1Start: -1, ayah2Start: -1, rabbiWord: -1 });
    const said = [1, 2, 3, 4, 5].map((a) => ayahP(index, 78, a)).join("");
    for (const passage of [undefined, { from: w(78, 1, 1), to: w(78, 5, 3) }]) {
      const { place, errors } = recite(index, said, passage);
      expect(place).toMatchObject({ surah: 78, ayah: 5 });
      expect(errors).toEqual([]);
    }
  });

  it("still catches a word left out", () => {
    const index = loadReferenceIndex(partial);
    const words = index.words.filter((x) => x.surah === 78 && x.ayah <= 6);
    const said = words.filter((x) => !(x.ayah === 3 && x.word === 2)).map((x) => index.phonemes.slice(x.start, x.end)).join("");
    expect(recite(index, said, { from: w(78, 1, 1), to: w(78, 6, 4) }).errors.join()).toContain("78:3:2");
  });
});
