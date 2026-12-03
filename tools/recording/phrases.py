#!/usr/bin/env python3
"""Transcribe a recording phrase by phrase: every stretch of voice between two pauses on its own (2026-12-03).

    python tools/recording/phrases.py <sound_16k.wav> <out.json> [--regions "S-E,S-E"] [--timeline tl.json]
           [--model small] [--gap 0.30]
    python tools/recording/phrases.py show <out.json> [--words] [FIRST-LAST]

Why: a whole-file transcript (transcribe.py) drops repeats. faster-whisper small wrote "e quando você começa a
sair, no nosso termostato" for 10 s of sound in which he said "no nosso termostato" twice, and "então vamos supor"
once where he said it three times (Termostato, Luiz's review). It also leaves out the fillers ("ahn", "é..."). Each
phrase heard alone is written as said: repeats, false starts and fillers show, so the takes can be picked phrase by
phrase and the fillers cut.

- Phrases: runs of 10 ms frames louder than the voice bar (decupa.py's: over the room noise and not far under his
  usual level), split where he is silent --gap seconds or more.
- Only inside --regions (seconds), or around a timeline's pieces (--timeline: each piece's source span, 4 s before
  and 2 s after), or the whole file.
- Each phrase is transcribed alone (0.15 s of sound around it), with a prompt full of fillers so the model writes
  them, no voice filter, word timestamps. The small model on this computer: about 2-4 s a phrase.

`show` prints one line per phrase (--words: each word with its number in the phrase, for pick.txt ranges): "P12  2:16.11-2:18.40  (0.42 s pause before)  text", with a mark FILLER? where
the phrase is only filler sounds, and LONG? where it is much longer than its words need (a repeat still hidden).
"""
import argparse
import json
import os
import re
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "cut"))
import decupa  # noqa: E402

FRAME = decupa.FRAME
PROMPT = "Ahn, é... então, ahn, tipo assim, hum, é, então é... Ahn, né? Eh, tá."
FILLERS = {"ahn", "an", "ah", "aham", "hã", "ham", "hum", "hmm", "uhm", "um", "eh", "é", "e", "ã", "éé", "ééé", "tá",
           "né", "o", "a", "ehm", "mm", "hm"}


def norm(w):
    return re.sub(r"[^\wà-ú%]+", "", w.lower())


def clock(t):
    return "%d:%05.2f" % (t // 60, t % 60)


def find_phrases(db, thr, gap, regions):
    """[(start, end)] of voice runs split by silences of `gap` s or more, inside the regions."""
    out = []
    for r0, r1 in regions:
        i0, i1 = max(0, int(r0 / FRAME)), min(len(db), int(r1 / FRAME))
        run, last = None, None
        for i in range(i0, i1):
            if db[i] > thr:
                if run is None:
                    run = i
                elif (i - last - 1) * FRAME >= gap:
                    out.append((run * FRAME, (last + 1) * FRAME)); run = i
                last = i
        if run is not None:
            out.append((run * FRAME, (last + 1) * FRAME))
    # a click or a breath is not a phrase
    return [(s, e) for s, e in out if e - s >= 0.12]


def merge(regions):
    regions = sorted(regions)
    out = []
    for s, e in regions:
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def transcribe(a):
    import numpy as np
    import wave
    from faster_whisper import WhisperModel

    db = decupa.loudness(a.wav)
    med = sorted(db)[len(db) // 2]
    thr = max(decupa.floor_db(db) + 12.0, med - 18.0)
    total = len(db) * FRAME
    if a.regions:
        regions = [tuple(map(float, r.split("-"))) for r in a.regions.split(",")]
    elif a.timeline:
        tl = json.load(open(a.timeline, encoding="utf-8"))
        regions = [(v["in"] - 4.0, v["in"] + v["dur"] + 2.0) for v in tl["video"]]
    else:
        regions = [(0.0, total)]
    regions = merge([(max(0.0, s), min(total, e)) for s, e in regions])
    phrases = find_phrases(db, thr, a.gap, regions)
    print("%d phrases in %.0f s of sound; voice above %.1f dB" % (
        len(phrases), sum(e - s for s, e in regions), thr), flush=True)

    with wave.open(a.wav) as w:
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    model = WhisperModel(a.model, device="cpu", compute_type="int8", cpu_threads=min(8, os.cpu_count() or 4))
    out, t0 = [], time.time()
    for k, (s, e) in enumerate(phrases):
        c0, c1 = max(0.0, s - 0.15), min(total, e + 0.15)
        segs, _ = model.transcribe(audio[int(c0 * 16000):int(c1 * 16000)], language=a.lang, word_timestamps=True,
                                   vad_filter=False, beam_size=a.beam, condition_on_previous_text=False,
                                   initial_prompt=PROMPT, temperature=0.0)
        words = []
        for sg in segs:
            for w in sg.words or []:
                words.append([round(c0 + w.start, 3), round(c0 + w.end, 3), w.word.strip()])
        out.append({"s": round(s, 3), "e": round(e, 3), "text": " ".join(w[2] for w in words), "words": words})
        if k % 20 == 0:
            print("%d/%d  %.0f s" % (k, len(phrases), time.time() - t0), flush=True)
            json.dump({"wav": a.wav, "thr": thr, "phrases": out}, open(a.out, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=0)
    json.dump({"wav": a.wav, "thr": thr, "phrases": out}, open(a.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    print("done: %d phrases, %.0f s" % (len(out), time.time() - t0))


def is_filler(p):
    ws = [norm(w[2]) for w in p["words"]]
    ws = [w for w in ws if w]
    return not ws or all(w in FILLERS for w in ws)


def show(path, numbered=False, lo=0, hi=10**9):
    sys.stdout.reconfigure(encoding="utf-8")
    ph = json.load(open(path, encoding="utf-8"))["phrases"]
    rates = [len(p["words"]) / (p["e"] - p["s"]) for p in ph if p["e"] - p["s"] > 1.0 and p["words"]]
    med = statistics.median(rates) if rates else 3.0
    prev = None
    for k, p in enumerate(ph):
        if not lo <= k <= hi:
            prev = p["e"]; continue
        d = p["e"] - p["s"]
        marks = []
        if is_filler(p):
            marks.append("FILLER?")
        elif d > 1.5 and len(p["words"]) / d < med * 0.45:
            marks.append("LONG?")
        pause = "" if prev is None else ("%.2f" % (p["s"] - prev))
        text = " ".join("%d:%s" % (i, w[2]) for i, w in enumerate(p["words"])) if numbered else p["text"]
        print("P%-4d %s-%s %5s  %s%s" % (k, clock(p["s"]), clock(p["e"]), pause,
                                        text, ("   <" + " ".join(marks) + ">") if marks else ""))
        prev = p["e"]


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "show":
        rng = [x for x in sys.argv[3:] if x[:1].isdigit()]
        lo, hi = map(int, rng[0].split("-")) if rng else (0, 10**9)
        return show(sys.argv[2], "--words" in sys.argv, lo, hi)
    ap = argparse.ArgumentParser()
    ap.add_argument("wav"); ap.add_argument("out")
    ap.add_argument("--regions"); ap.add_argument("--timeline")
    ap.add_argument("--model", default="small"); ap.add_argument("--lang", default="pt")
    ap.add_argument("--beam", type=int, default=1)
    ap.add_argument("--gap", type=float, default=0.30, help="a silence this long (s) ends a phrase")
    transcribe(ap.parse_args())


if __name__ == "__main__":
    main()
