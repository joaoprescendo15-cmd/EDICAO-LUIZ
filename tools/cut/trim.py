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
    T 527.9-529.5          a time span (s), e.g. up to an old cut that is known exactly
Read the kept text in order once before rendering (C6).

From a raw (Renascer, 2026-12-03), with --keep keep.txt: lines "P12" or "P12-P20", the phrases (phrases.py's
numbers) of the takes that stay, in the raw's order; everything else is out. Then:
    trim.py units ... --keep keep.txt       only the kept units, a "----" line between two kept stretches
    trim.py nowords ... --keep keep.txt     each kept unit with no word: transcribed with the unit before it, with
                                            and without it; "word end" if the words change (keep it: "diferen-te",
                                            João 2026-12-03), else it can go as a filler
    trim.py build ... --keep keep.txt --zoom --src raw.mov
--zoom: Luiz's slow zoom (rules/zooms.md): from 100%, +0.3% a second, at most +4%, running on across the cuts of
about 12 s of video, then 100% again at the next cut.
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


def kept_units(a, units, phrases):
    """Units that overlap a kept phrase (--keep), or all."""
    if not a.keep:
        return set(range(len(units)))
    spans = []
    for n, line in enumerate(open(a.keep, encoding="utf-8"), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"P(\d+)(?:\s*-\s*P?(\d+))?", line)
        if not m:
            sys.exit("keep.txt line %d: %r (P12 or P12-P20)" % (n, line))
        for k in range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1):
            spans.append((phrases[k]["s"], phrases[k]["e"]))
    return {k for k, (s, e) in enumerate(units) if any(s < pe and e > ps for ps, pe in spans)}


def clock(t):
    return "%d:%05.2f" % (t // 60, t % 60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["units", "build", "nowords"])
    ap.add_argument("phrases"); ap.add_argument("wav"); ap.add_argument("rest", nargs="+")
    ap.add_argument("--gap", type=float, default=0.08, help="a silence this long (s) ends a unit")
    ap.add_argument("--head", type=float, default=0.04)
    ap.add_argument("--tail", type=float, default=0.09)
    ap.add_argument("--soft", type=float, default=10.0, help="edges reach out to sounds this many dB under the bar")
    ap.add_argument("--src")
    ap.add_argument("--keep", help="phrases kept (from a raw): P12 / P12-P20 lines")
    ap.add_argument("--zoom", action="store_true", help="add Luiz's slow zoom (cutting a raw)")
    ap.add_argument("--zoom-every", type=float, default=12.0)
    ap.add_argument("--width", type=int, default=1920); ap.add_argument("--height", type=int, default=1080)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    db, thr, units, texts = load(a)
    total = len(db) * F
    kept = kept_units(a, units, json.load(open(a.phrases, encoding="utf-8"))["phrases"])

    if a.mode == "nowords":
        import wave
        import numpy as np
        from faster_whisper import WhisperModel
        with wave.open(a.wav) as w:
            audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        model = WhisperModel("small", device="cpu", compute_type="int8")
        def said(s, e):
            seg, _ = model.transcribe(audio[int(s * 16000):int(e * 16000)], language="pt", vad_filter=False,
                                      beam_size=5, condition_on_previous_text=False)
            return re.sub(r"[^\w ]", "", " ".join(x.text for x in seg).lower()).split()
        for k in sorted(kept):
            if texts[k] or k == 0 or k - 1 not in kept:
                continue
            ps = units[k - 1][0]
            with_it, without = said(ps, units[k][1] + 0.1), said(ps, units[k - 1][1] + 0.1)
            print("U%d %s %.2fs: %s  | with: %s | without: %s" % (
                k, clock(units[k][0]), units[k][1] - units[k][0],
                "word end (keep)" if with_it != without else "can go", " ".join(with_it), " ".join(without)),
                flush=True)
        return

    if a.mode == "units":
        with open(a.rest[0], "w", encoding="utf-8") as f:
            prev = None
            for k, (s, e) in enumerate(units):
                if k not in kept:
                    if prev is not None:
                        f.write("----\n")
                    prev = None
                    continue
                f.write("U%-4d %s %4.2fs %5s  %s\n" % (k, clock(s), e - s, "" if prev is None else "%.2f" % (s - prev),
                                                     " ".join(w[2] for w in texts[k])))
                prev = e
        print("%d units -> %s" % (len(units), a.rest[0]))
        return

    # what is heard: each unit as an interval; whole units, words of a unit, or a time span taken out
    keep = {k: ([list(u)] if k in kept else []) for k, u in enumerate(units)}   # unit -> its kept intervals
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
    removed = sum(1 for k in keep if not keep[k] and k in kept)
    gone = list(timespans) + [tuple(units[k]) for k in keep if not keep[k]]   # cut spans, removed and unkept units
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
    import bisect
    ustarts = [u[0] for u in units]
    out, at = [], 0.0
    prev_end = 0.0
    for s, e in spans:
        s_in, e_in = s, e                                   # the kept voice, before any reach, head or tail
        # never reach into the next or the last unit (it may be cut away: another take)
        j = bisect.bisect_right(ustarts, e - 1e-6)
        nxt = units[j][0] - 0.03 if j < len(units) else total
        j = bisect.bisect_left(ustarts, s - 1e-6) - 1
        prv = units[j][1] + 0.03 if j >= 0 else 0.0
        if round(s, 3) not in cut_edge:
            s = max(min(reach(s, -1), s), prev_end, min(prv, s))
        if round(e, 3) not in cut_edge:
            e = min(max(reach(e, +1), e), max(nxt, e))
        prev_end = e
        s0 = s if round(s, 3) in cut_edge else max(0.0, s - a.head)
        e0 = e if round(e, 3) in cut_edge else min(total, e + a.tail)
        # the head and tail never reach into a stretch that was taken out: a filler right after a pause was
        # partly kept by the tail of the unit before it ("É, tu já começa", Sentir 2026-12-05)
        e0 = min([e0] + [lo for lo, hi in gone if lo >= e_in - 1e-6])
        s0 = max([s0] + [hi for lo, hi in gone if hi <= s_in + 1e-6])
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
    if a.zoom:
        zstart = 0.0
        for v in out:
            if v["at"] - zstart >= a.zoom_every:
                zstart = v["at"]
            z0 = min(1.04, 1.0 + 0.003 * (v["at"] - zstart))
            z1 = min(1.04, 1.0 + 0.003 * (v["at"] + v["dur"] - zstart))
            v["keyframes"] = {"scale": [[0, round(z0, 5)], [v["dur"], round(z1, 5)]]}
    tl = {"canvas": {"width": a.width, "height": a.height, "fps": 30, "background": "black"},
          "duration": round(at, 6), "video": out, "audio": [], "captions": {"words": []}}
    json.dump(tl, open(a.rest[1], "w", encoding="utf-8"), indent=1)
    print("%d units, %d removed whole; %d pieces, %.1f s (%d:%02d) from %.1f s" % (
        len(units), removed, len(out), at, int(at // 60), int(at % 60), total))


if __name__ == "__main__":
    main()
