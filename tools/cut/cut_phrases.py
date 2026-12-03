#!/usr/bin/env python3
"""Build a cut timeline from the phrases chosen in a phrase transcript (phrases.py), with the least silence between
them and Luiz's slow zooms (rules/cutting.md C3-C6, rules/zooms.md). 2026-12-03, after Luiz's review of Termostato.

    python tools/cut/cut_phrases.py <phrases.json> <pick.txt> <sound_16k.wav> <out_timeline.json>
           --src "<raw video>" [--width 1920 --height 1080] [--anchor-y 0.33] [--report out.md]

pick.txt: one kept item per line, in playing order (the raw's order: render_cut plays the raw start to end):
    P12            the whole phrase
    P12 3-9        words 3 to 9 of the phrase (counted from 0, as `phrases.py show --words` numbers them)
    P12 3-         word 3 to the phrase's end;   P12 -9   its start to word 9
Anything after "#" is a note. The agent writes it by reading the phrases: the last clean take of each sentence, no
false start, no filler, and the text read through once for sense (C1, C2, C5, C6).

Edges come from the sound, not the words: the first and last frame of voice (decupa.py's bar) inside the item, plus
--head before and --tail after; a cut inside a phrase (a word range) also stops at the next word's start so nothing
of a cut word is heard. Between two items the silence is only head + tail (C3: as little as possible). Two items
that follow each other in the raw with less than --join of silence between them stay one piece.

Zooms: a zoom runs over a stretch of the finished video, from 100% to +0.3% a second, at most +4% (Z1-Z2), across
the cuts inside it; it starts again at 100% at the first cut after 12 s. Pieces shorter than that alone still zoom.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import decupa  # noqa: E402

F = decupa.FRAME


def parse(path, phrases):
    items = []
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"P(\d+)(?:\s+(\d*)-(\d*))?", line)
        if not m:
            sys.exit("pick.txt line %d: %r (P12, P12 3-9, P12 3-, P12 -9)" % (n, line))
        k = int(m.group(1))
        ws = phrases[k]["words"]
        a = int(m.group(2)) if m.group(2) else 0
        b = int(m.group(3)) if m.group(3) else len(ws) - 1
        whole = not m.group(2) and not m.group(3)
        items.append((k, a, b, whole))
    return items


def voice_edges(db, thr, s, e):
    """First and last voiced frame in [s, e]; None if none."""
    i0, i1 = max(0, int(s / F)), min(len(db), int(e / F) + 1)
    v = [i for i in range(i0, i1) if db[i] > thr]
    if not v:
        return None
    return v[0] * F, (v[-1] + 1) * F


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phrases"); ap.add_argument("pick"); ap.add_argument("wav"); ap.add_argument("out")
    ap.add_argument("--src", required=True)
    ap.add_argument("--width", type=int, default=1920); ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--head", type=float, default=0.04)
    ap.add_argument("--tail", type=float, default=0.09)
    ap.add_argument("--join", type=float, default=0.30)
    ap.add_argument("--anchor-y", type=float, default=0.33)
    ap.add_argument("--zoom-every", type=float, default=12.0)
    ap.add_argument("--no-zoom", action="store_true",
                    help="no zoom added: for cutting a finished video that already has its zooms (2026-12-03)")
    ap.add_argument("--report")
    a = ap.parse_args()

    tr = json.load(open(a.phrases, encoding="utf-8"))
    ph = tr["phrases"]
    db = decupa.loudness(a.wav)
    thr = tr.get("thr") or max(decupa.floor_db(db) + 12, sorted(db)[len(db) // 2] - 18)
    total = len(db) * F
    items = parse(a.pick, ph)

    spans = []  # [s, e, label, text]
    for k, wa, wb, whole in items:
        p, ws = ph[k], ph[k]["words"]
        if whole or not ws:
            lo, hi = p["s"], p["e"]
        else:
            # from the end of the word before the range (or the phrase start) to the start of the word after it
            lo = ws[wa - 1][1] if wa > 0 else p["s"]
            hi = ws[wb + 1][0] if wb + 1 < len(ws) else p["e"]
            lo = max(lo, p["s"]); hi = min(hi, p["e"])
            # the range's own words, when the model's times sit inside that window
            lo = max(lo, min(ws[wa][0], hi) - 0.12) if wa > 0 else lo
        ed = voice_edges(db, thr, lo, hi)
        if not ed:
            print("note: no voice in P%d %d-%d, skipped" % (k, wa, wb)); continue
        s0, e0 = ed
        cut_before = (not whole) and wa > 0
        cut_after = (not whole) and wb + 1 < len(ws)
        s = s0 - (0.0 if cut_before else a.head)
        e = e0 + (0.03 if cut_after else a.tail)
        if cut_before:
            s = max(s, lo)
        if cut_after:
            e = min(e, hi)
        s, e = max(0.0, s), min(total, e)
        label = "P%d" % k + ("" if whole else " %d-%d" % (wa, wb))
        text = " ".join(w[2] for w in ws[wa:wb + 1]) if ws else ""
        if spans and s < spans[-1][1]:
            if s < spans[-1][0]:
                sys.exit("%s starts before the item before it: render_cut plays the raw in order" % label)
            s = spans[-1][1]
        if spans and s - spans[-1][1] < a.join and voice_edges(db, thr, spans[-1][1], s) is None:
            spans[-1][1], spans[-1][2], spans[-1][3] = e, spans[-1][2] + "+" + label, spans[-1][3] + " " + text
            continue
        spans.append([s, e, label, text])

    # whole frames; no overlap after rounding
    fr = []
    for s, e, label, text in spans:
        s, e = round(s * 30) / 30, round(e * 30) / 30
        if fr and s < fr[-1][1]:
            s = fr[-1][1]
        if e - s >= 2 / 30:
            fr.append([s, e, label, text])

    shots, lines, at = [], [], 0.0
    zstart = 0.0  # where the running zoom began (finished-video seconds)
    for s, e, label, text in fr:
        dur = e - s
        if at - zstart >= a.zoom_every:
            zstart = at
        z0 = min(1.04, 1.0 + 0.003 * (at - zstart))
        z1 = min(1.04, 1.0 + 0.003 * (at + dur - zstart))
        shot = {"src": a.src, "in": round(s, 6), "dur": round(dur, 6), "at": round(at, 6), "scale": 1.0,
                "volume": 1.0, "has_audio": True}
        if not a.no_zoom:
            shot["keyframes"] = {"scale": [[0, round(z0, 5)], [round(dur, 6), round(z1, 5)]]}
        shots.append(shot)
        lines.append("%7.2f  src %7.2f-%7.2f  %5.2fs  %s  %s  %s" % (
            at, s, e, dur, "" if a.no_zoom else "zoom %.1f-%.1f%%" % (z0 * 100, z1 * 100), label, text[:90]))
        at += dur

    tl = {"canvas": {"width": a.width, "height": a.height, "fps": 30, "background": "black"},
          "duration": round(at, 6), "video": shots, "audio": [], "captions": {"words": []}}
    json.dump(tl, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    summary = "%d pieces, %.1f s (%d:%02d) from %.1f s of raw" % (len(shots), at, int(at // 60), int(at % 60), total)
    print(summary)
    if a.report:
        open(a.report, "w", encoding="utf-8").write(summary + "\n\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
