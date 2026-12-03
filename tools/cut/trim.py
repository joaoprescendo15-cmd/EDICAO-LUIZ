#!/usr/bin/env python3
"""Take things out of a finished video: repeats, stumbles, fillers, and every silence longer than needed
(2026-12-03, Luiz's review of Termostato; João: "é só cortar no próprio projeto finalizado ... nada precisa ser
adicionado").

    python tools/cut/trim.py units <phrases.json> <sound_16k.wav> <units.txt>
        the sound split into units of voice (runs between silences of --gap s or more), numbered U0, U1, ..., each
        with the words the phrase transcript (phrases.py) put in it
    python tools/cut/trim.py build <phrases.json> <sound_16k.wav> <remove.txt> <out_timeline.json> --src <video>
        a timeline for render_cut.py: every unit not removed, the silence between two kept units cut down to
        --tail after the first and --head before the second (C3) when it is longer than that

remove.txt: one line per thing taken out, then "# why":
    U12  /  U12-U15        whole units (a unit is a stretch he says without a pause)
    U12 w0  /  U12 w1-3    words of a unit, as the units list numbers them from 0 (a filler glued to a word): the
                           cut goes in the quietest 10 ms between the words, with no pad
    T 527.9-529.5          a time span (s), e.g. up to an old cut that is known exactly Read the kept text in order once before rendering (C6).
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import decupa  # noqa: E402

F = decupa.FRAME


def units_of(db, thr, gap, min_len=0.05):
    out, run, last = [], None, None
    g = int(round(gap / F))
    for i, v in enumerate(db):
        if v > thr:
            if run is None:
                run = i
            elif i - last - 1 >= g:
                out.append([run * F, (last + 1) * F]); run = i
            last = i
    if run is not None:
        out.append([run * F, (last + 1) * F])
    return [u for u in out if u[1] - u[0] >= min_len]


def load(a):
    tr = json.load(open(a.phrases, encoding="utf-8"))
    db = decupa.loudness(a.wav)
    thr = tr.get("thr") or max(decupa.floor_db(db) + 12, sorted(db)[len(db) // 2] - 18)
    units = units_of(db, thr, a.gap)
    words = [w for p in tr["phrases"] for w in p["words"]]
    texts = [[] for _ in units]
    for ws, we, t in words:
        mid = (ws + we) / 2
        # the unit that holds the word's middle, else the nearest
        best = min(range(len(units)), key=lambda k: 0 if units[k][0] <= mid <= units[k][1]
                   else min(abs(units[k][0] - mid), abs(units[k][1] - mid)))
        texts[best].append((ws, we, t))
    return db, thr, units, texts


def valley(db, a, b):
    """The quietest 10 ms frame between a and b (s): where to cut between two words said without a pause."""
    i0, i1 = int(a / F), max(int(a / F) + 1, int(b / F))
    i = min(range(i0, min(i1, len(db))), key=lambda j: db[j])
    return (i + 0.5) * F


def clock(t):
    return "%d:%05.2f" % (t // 60, t % 60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["units", "build"])
    ap.add_argument("phrases"); ap.add_argument("wav"); ap.add_argument("rest", nargs="+")
    ap.add_argument("--gap", type=float, default=0.08, help="a silence this long (s) ends a unit")
    ap.add_argument("--head", type=float, default=0.04)
    ap.add_argument("--tail", type=float, default=0.09)
    ap.add_argument("--soft", type=float, default=10.0, help="edges reach out to sounds this many dB under the bar")
    ap.add_argument("--src")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    db, thr, units, texts = load(a)
    total = len(db) * F

    if a.mode == "units":
        with open(a.rest[0], "w", encoding="utf-8") as f:
            prev = None
            for k, (s, e) in enumerate(units):
                f.write("U%-4d %s %4.2fs %5s  %s\n" % (k, clock(s), e - s, "" if prev is None else "%.2f" % (s - prev),
                                                     " ".join(w[2] for w in texts[k])))
                prev = e
        print("%d units -> %s" % (len(units), a.rest[0]))
        return

    # what is heard: each unit as an interval; whole units, words of a unit, or a time span taken out
    keep = {k: [list(u)] for k, u in enumerate(units)}   # unit -> its kept intervals
    cut_edge = set()                                       # interval edges made by a cut inside speech
    timespans = []
    for n, line in enumerate(open(a.rest[0], encoding="utf-8"), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"U(\d+)(?:\s*-\s*U?(\d+))?", line)
        mw = re.fullmatch(r"U(\d+)\s+w(\d+)(?:-(\d+))?", line)
        mt = re.fullmatch(r"T\s+([\d.]+)\s*-\s*([\d.]+)", line)
        if m:
            for k in range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1):
                keep[k] = []
        elif mw:
            k, wa = int(mw.group(1)), int(mw.group(2)); wb = int(mw.group(3) or wa)
            ws, (us, ue) = texts[k], units[k]
            if not (0 <= wa <= wb < len(ws)):
                sys.exit("remove.txt line %d: unit %d has %d words" % (n, k, len(ws)))
            lo = us if wa == 0 else valley(db, ws[wa - 1][1] - 0.15, ws[wa][0] + 0.10)
            hi = ue if wb == len(ws) - 1 else valley(db, ws[wb][1] - 0.15, ws[wb + 1][0] + 0.10)
            timespans.append((lo, hi))
            print("U%d words %d-%d (%s): out %.2f-%.2f" % (k, wa, wb, " ".join(w[2] for w in ws[wa:wb + 1]), lo, hi))
        elif mt:
            timespans.append((float(mt.group(1)), float(mt.group(2))))
        else:
            sys.exit("remove.txt line %d: %r (U12, U12-U15, U12 w0, U12 w1-3, T 527.9-529.5)" % (n, line))
    for lo, hi in timespans:
        for k in keep:
            new = []
            for s0, e0 in keep[k]:
                if e0 <= lo or s0 >= hi:
                    new.append([s0, e0]); continue
                if s0 < lo:
                    new.append([s0, lo]); cut_edge.add(round(lo, 3))
                if e0 > hi:
                    new.append([hi, e0]); cut_edge.add(round(hi, 3))
            keep[k] = [x for x in new if x[1] - x[0] >= 0.04]
    removed = sum(1 for k in keep if not keep[k])
    iv = sorted(x for k in keep for x in keep[k])

    spans = []
    for s, e in iv:
        if spans and s - spans[-1][1] <= a.head + a.tail and round(s, 3) not in cut_edge:
            spans[-1][1] = e                         # a short breath inside a sentence: as it is
            continue
        spans.append([s, e])
    # a natural edge reaches out to the soft sounds under the unit bar (a first "e", a last "s"): while louder than
    # --soft dB under the bar, at most 0.2 s (the units are split with a high bar: the finished video's pauses
    # are short, so its median, and the bar, sit high)
    soft = thr - a.soft
    def reach(t, step, limit=0.20):
        i, n = int(round(t / F)), 0
        while n < limit / F and 0 <= i + (step if step > 0 else -1) < len(db) and db[i + (0 if step > 0 else -1)] > soft:
            i += step; n += 1
        return i * F
    out, at = [], 0.0
    prev_end = 0.0
    for s, e in spans:
        if round(s, 3) not in cut_edge:
            s = max(reach(s, -1), prev_end)
        if round(e, 3) not in cut_edge:
            e = reach(e, +1)
        prev_end = e
        s0 = s if round(s, 3) in cut_edge else max(0.0, s - a.head)
        e0 = e if round(e, 3) in cut_edge else min(total, e + a.tail)
        if out and s0 < out[-1]["in"] + out[-1]["dur"]:
            s0 = out[-1]["in"] + out[-1]["dur"]
        s0, e0 = round(s0 * 30) / 30, round(e0 * 30) / 30
        if out and s0 < out[-1]["in"] + out[-1]["dur"] - 1e-6:
            s0 = out[-1]["in"] + out[-1]["dur"]
        if e0 - s0 < 1.5 / 30:
            continue
        if out and abs(out[-1]["in"] + out[-1]["dur"] - s0) < 1e-6:   # touching in the source: one piece
            out[-1]["dur"] = round(e0 - out[-1]["in"], 6); at = out[-1]["at"] + out[-1]["dur"]
            continue
        out.append({"src": a.src, "in": round(s0, 6), "dur": round(e0 - s0, 6), "at": round(at, 6), "scale": 1.0,
                    "volume": 1.0, "has_audio": True})
        at += e0 - s0
    tl = {"canvas": {"width": 1920, "height": 1080, "fps": 30, "background": "black"},
          "duration": round(at, 6), "video": out, "audio": [], "captions": {"words": []}}
    json.dump(tl, open(a.rest[1], "w", encoding="utf-8"), indent=1)
    print("%d units, %d removed whole; %d pieces, %.1f s (%d:%02d) from %.1f s" % (
        len(units), removed, len(out), at, int(at // 60), int(at % 60), total))


if __name__ == "__main__":
    main()
