#!/usr/bin/env python3
"""Turn the takes chosen from a transcript into a cut timeline with Luiz's slow zooms (rules/cutting.md, rules/zooms.md).

    python tools/cut/decupa.py <transcript.json> <keep.json> <sound_16k.wav> <out_timeline.json>
           --src "<raw video path>" [--width 3840 --height 2160] [--report out.md]

keep.json: {"keep": [[first_word, last_word], ...]} in the order they play; word numbers as `words.py show` prints
them (every word of the transcript, from 0). The agent picks them by reading the transcript: the last clean take of
each sentence, no repeats (C1, C2).

What it does with each kept range:
- Splits it where he stops for more than --pause seconds inside it (dead air inside a take is cut too).
- Puts each piece's edges on the sound, not on the transcript: the first and last 10 ms frame louder than the noise
  floor near the word's edge, plus a small pad (--head, --tail), so no syllable is clipped and the gap between two
  pieces is the least possible (C3): about head + tail seconds of silence.
- Zooms (Z1-Z3): every piece of 2.5 s or more gets a slow zoom from 100% at its first frame to its end, +0.3% a
  second, at most +4%. Shorter pieces: no zoom. --anchor-y: the
  height it closes in on (his eyes), so his face stays still and his head is not cut (Z4).
Writes the timeline in tools/capcut_writer's format (video pieces only, the clip's own sound on).
Standard library only.
"""
import argparse
import array
import json
import math
import os
import sys
import wave

FRAME = 0.010  # seconds per loudness frame


def load_words(path):
    """The transcript's words as (start, end, text), numbered as words.py numbers them."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "recording"))
    from words import load
    return load(path)[0]


def loudness(wav_path):
    with wave.open(wav_path) as w:
        sr, n = w.getframerate(), w.getnframes()
        assert w.getnchannels() == 1 and w.getsampwidth() == 2
        a = array.array("h", w.readframes(n))
    hop = int(sr * FRAME)
    db = []
    for i in range(0, len(a) - hop, hop):
        chunk = a[i:i + hop]
        rms = math.sqrt(sum(x * x for x in chunk) / hop) + 1e-9
        db.append(20 * math.log10(rms / 32768.0))
    return db


def floor_db(db):
    s = sorted(db)
    return s[int(len(s) * 0.10)]  # the quietest tenth: room noise


def is_voice(db, i, thr):
    return 0 <= i < len(db) and db[i] > thr


def onset(db, t, thr, back=0.35, fwd=0.60):
    """The first voiced frame of the run of voice that contains/follows the word start t. fwd 0.60 (was 0.20): the
    small model can put a word start ~0.5 s early in a silence (Termostato p3 "por enquanto"), which left dead air."""
    i0, i1 = int((t - back) / FRAME), int((t + fwd) / FRAME)
    # walk back from the word start while it is voiced, to catch a soft first consonant
    i = int(t / FRAME)
    if is_voice(db, i, thr):
        while i > i0 and is_voice(db, i - 1, thr):
            i -= 1
        return i * FRAME
    for j in range(max(i0, int(t / FRAME)), i1):
        if is_voice(db, j, thr):
            return j * FRAME
    return t


def offset(db, t, thr, back=0.20, fwd=0.45):
    """The last voiced frame of the run of voice that contains/precedes the word end t."""
    i = int(t / FRAME)
    i1 = int((t + fwd) / FRAME)
    if is_voice(db, i, thr):
        while i < i1 and is_voice(db, i + 1, thr):
            i += 1
        return (i + 1) * FRAME
    for j in range(i, int((t - back) / FRAME), -1):
        if is_voice(db, j, thr):
            return (j + 1) * FRAME
    return t


def zoom_for(dur, rate=0.003, top=1.04):
    """Z1-Z2: pieces of 2.5 s or more, +0.3% a second, at most +4% (João 2026-12-03: "não precisa dar um zoom tão
    brutal ... apenas progressivo pra dar uma sensação de movimento")."""
    if dur < 2.5:
        return None
    return min(top, 1.0 + rate * dur)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript"); ap.add_argument("keep"); ap.add_argument("wav"); ap.add_argument("out")
    ap.add_argument("--src", required=True)
    ap.add_argument("--width", type=int, default=3840); ap.add_argument("--height", type=int, default=2160)
    ap.add_argument("--pause", type=float, default=0.45, help="split a kept range where he stops this long")
    ap.add_argument("--head", type=float, default=0.06, help="seconds kept before the first sound of a piece")
    ap.add_argument("--tail", type=float, default=0.10, help="seconds kept after the last sound of a piece")
    ap.add_argument("--above", type=float, default=12.0, help="voice: this many dB over the room noise")
    ap.add_argument("--anchor-y", type=float, default=0.5,
                    help="the zoom closes in on this height (0 top, 1 bottom): his eyes stay where they are (Z4)")
    ap.add_argument("--below", type=float, default=18.0, help="voice: at most this many dB under the median")
    ap.add_argument("--join", type=float, default=0.25,
                    help="a gap this short in the same take is kept: no cut for a breath")
    ap.add_argument("--report")
    a = ap.parse_args()

    words = load_words(a.transcript)
    keep = json.load(open(a.keep, encoding="utf-8"))["keep"]
    db = loudness(a.wav)
    med = sorted(db)[len(db) // 2]
    # voice: over the room noise, and not far under his usual level (the iPhone leaves near-digital silence in
    # pauses, so the noise floor alone set the bar so low that breaths counted as voice: 2026-12-03, Espelho)
    thr = max(floor_db(db) + a.above, med - a.below)
    total = len(db) * FRAME

    pieces = []  # (src_in, src_out, first_word, last_word)
    for first, last in keep:
        assert 0 <= first <= last < len(words), (first, last)
        run = [first]
        for k in range(first + 1, last + 1):
            if words[k][0] - words[k - 1][1] >= a.pause:
                pieces.append((run[0], k - 1)); run = [k]
            else:
                run.append(k)
        pieces.append((run[0], run[-1]))

    spans = []  # [src_in, src_out, first_word, last_word]
    for f, l in pieces:
        # never into the word before or after that is cut away (he speaks on without a pause between them)
        lo = words[f - 1][1] if f > 0 else 0.0
        hi = words[l + 1][0] if l + 1 < len(words) else total
        # look for the voice up to the word's own end (a long first word is often silence, then the word)
        fwd = min(max(0.6, words[f][1] - words[f][0]), 1.5)
        s = max(lo, onset(db, words[f][0], thr, fwd=fwd) - a.head, 0.0)
        e = min(hi, offset(db, words[l][1], thr) + a.tail, total)
        if spans and s < spans[-1][1] + a.join:
            # the same take going on after a short breath (or overlapping the piece before): one piece, no cut
            if f == spans[-1][3] + 1:
                spans[-1][1], spans[-1][3] = max(e, spans[-1][1]), l
                continue
            s = max(s, spans[-1][1])  # a different take that starts right there: nothing heard twice
        if e - s < 0.15:
            continue
        spans.append([s, e, f, l])

    shots, at, lines = [], 0.0, []
    for s, e, f, l in spans:
        s, e = round(s * 30) / 30, round(e * 30) / 30  # whole frames
        dur = e - s
        shot = {"src": a.src, "in": round(s, 6), "dur": round(dur, 6), "at": round(at, 6), "scale": 1.0,
                "volume": 1.0, "has_audio": True}
        z = zoom_for(dur)
        if z:
            shot["keyframes"] = {"scale": [[0, 1.0], [round(dur, 6), round(z, 4)]]}
            if abs(a.anchor_y - 0.5) > 1e-6:
                # keep the point at anchor_y fixed: move the picture by (0.5 - anchor) x (zoom - 1) of the height,
                # in CapCut's units (half the canvas, up is +)
                shot["keyframes"]["y"] = [[0, 0.0], [round(dur, 6), round(-2 * (0.5 - a.anchor_y) * (z - 1), 4)]]
        shots.append(shot)
        lines.append("%7.2f  src %7.2f-%7.2f  %5.2fs  %s  #%d-%d  %s" % (
            at, s, e, dur, ("zoom %d%%" % round(z * 100)) if z else "no zoom ", f, l,
            " ".join(w[2] for w in words[f:l + 1])[:90]))
        at += dur

    tl = {"canvas": {"width": a.width, "height": a.height, "fps": 30, "background": "black"},
          "duration": round(at, 6), "video": shots, "audio": [], "captions": {"words": []}}
    json.dump(tl, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    zoomed = sum(1 for s in shots if "keyframes" in s)
    summary = "%d pieces, %.1f s (%d:%02d) from %.1f s of raw; %d with zoom; noise floor %.1f dB, voice above %.1f dB" % (
        len(shots), at, int(at // 60), int(at % 60), total, zoomed, floor_db(db), thr)
    print(summary)
    if a.report:
        open(a.report, "w", encoding="utf-8").write(summary + "\n\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
