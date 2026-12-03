#!/usr/bin/env python3
"""A transcript (transcribe.py's JSON) read cheaply: what he says, phrase by phrase, with word numbers and times,
instead of the JSON itself (an 18-minute raw is ~170 KB of JSON, ~55k tokens; `show` prints about a tenth of it).
2026-10-29, the owner: "decrease token usage" (the 3D studio's finder in place of a big file).

    python tools/recording/words.py show <transcript.json> [--from S] [--to S] [--pause 0.6]
        one line per phrase: "#first-#last  start-end  text"; a "-- pause N s --" line where he stops >= --pause
    python tools/recording/words.py find <transcript.json> "<phrase>" ["<phrase>" ...]
        every place each phrase is said (accents, case and punctuation ignored): word numbers and seconds
    python tools/recording/words.py flat <transcript.json> <out.json>
        the words as one list [[start, end, word], ...]: a cut script's word ranges index it (#n above = item n)

Word numbers count every word of the transcript in order, from 0, the same in all three. Times are the transcript's
(source seconds plus its "offset", if any). Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^\w%]+", " ", s).strip()


def load(path: str) -> tuple[list[tuple[float, float, str]], list[tuple[int, int]]]:
    """(words as (start, end, text), phrases as (first word number, last word number))."""
    tr = json.loads(Path(path).read_text(encoding="utf-8"))
    off = float(tr.get("offset") or 0)
    words, phrases = [], []
    for seg in tr.get("segments", []):
        first = len(words)
        for w in seg.get("words") or []:
            s, e, t = (w[0], w[1], w[2]) if isinstance(w, list) else (w["start"], w["end"], w["word"])
            words.append((round(s + off, 3), round(e + off, 3), t.strip()))
        if len(words) > first:
            phrases.append((first, len(words) - 1))
    if not words and "words" in tr:                       # {"words": [{"word", "start", "end"}]}
        words = [(w["start"], w.get("end", w["start"]), w["word"].strip()) for w in tr["words"]]
        phrases = [(i, min(i + 11, len(words) - 1)) for i in range(0, len(words), 12)]
    return words, phrases


def clock(t: float) -> str:
    return "%d:%05.2f" % (t // 60, t % 60)


def show(words, phrases, start=0.0, end=1e9, pause=0.6) -> list[str]:
    out, prev_end = [], None
    for a, b in phrases:
        if words[b][1] < start or words[a][0] > end:
            continue
        if prev_end is not None and words[a][0] - prev_end >= pause:
            out.append("-- pause %.1f s --" % (words[a][0] - prev_end))
        out.append("#%d-#%d  %s-%s  %s" % (a, b, clock(words[a][0]), clock(words[b][1]),
                                          " ".join(w[2] for w in words[a:b + 1])))
        prev_end = words[b][1]
    return out


def find(words, phrase: str) -> list[str]:
    toks = [norm(w[2]) for w in words]
    want = norm(phrase).split()
    hits = []
    for i in range(len(toks)):
        got, j = [], i
        while j < len(toks) and len(got) < len(want):
            got += toks[j].split()
            j += 1
        if got[:len(want)] == want and want:
            hits.append("#%d-#%d  %s-%s  %s" % (i, j - 1, clock(words[i][0]), clock(words[j - 1][1]),
                                               " ".join(w[2] for w in words[i:j])))
    return hits


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("transcript")
    s.add_argument("--from", dest="start", type=float, default=0.0)
    s.add_argument("--to", dest="end", type=float, default=1e9)
    s.add_argument("--pause", type=float, default=0.6)
    f = sub.add_parser("find")
    f.add_argument("transcript")
    f.add_argument("phrases", nargs="+")
    fl = sub.add_parser("flat")
    fl.add_argument("transcript")
    fl.add_argument("out")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    words, phrases = load(a.transcript)
    if not words:
        print("no words in %s" % a.transcript)
        return 1
    if a.cmd == "show":
        print("\n".join(show(words, phrases, a.start, a.end, a.pause)))
        print("%d words, %s" % (len(words), clock(words[-1][1])))
    elif a.cmd == "find":
        for p in a.phrases:
            hits = find(words, p)
            print("%r: %s" % (p, "not found" if not hits else "%d place(s)" % len(hits)))
            for h in hits:
                print("  " + h)
    else:
        Path(a.out).write_text(json.dumps([list(w) for w in words], ensure_ascii=False), encoding="utf-8")
        print("%d words -> %s" % (len(words), a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
