#!/usr/bin/env python3
"""What the person changed BY HAND in a CapCut project during a Process Recorder session, from its
`analysis/capcut_changes.md`: the pieces to leave alone when the agent works on in the same project
(rules/7-capcut-project.md item 8). From João's "Video Desenrolado" review (2026-10-24).

A trim on the main track moves everything after it by the same amount (a ripple): such a move is not a choice. The
ripple at each time is read from the main-track clips' own moves (the commonest shift of the clips around it), so a
piece counts as moved by hand only when its shift differs from the ripple at its place, or its length changed.

    python tools/capcut_reader/hand_changes.py <capcut_changes.md> [--out hand_changes.json]

Output JSON: {"added": [...], "changed": [...], "moved_by_hand": [...], "removed": [...], "ripple": [[from_s, shift_s]]},
each piece {"kind", "name", "at", "dur"} at its new time. Prints counts and the ripple steps. Standard library only.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

MOVE = re.compile(r'^- \[(\w+)\] "(.*)": moved ([\d.]+) -> ([\d.]+) s \(([-+][\d.]+)\)(.*)$')
ITEM = re.compile(r'^- \[(\w+)\] "(.*?)" ([\d.]+)s \+([\d.]+)s')
SECTIONS = {"added segments": "added", "removed segments": "removed", "changed segments": "changed"}


def ripple_steps(moves, window=20.0):
    """[(from_s, shift_s)]: the commonest shift of moved pieces per `window` seconds, merged into steps."""
    per = collections.defaultdict(collections.Counter)
    for _, _, old, _, shift, _ in moves:
        per[int(old // window)][round(shift, 2)] += 1
    steps = []
    for k in sorted(per):
        shift, n = per[k].most_common(1)[0]
        if n < 5:                      # too few pieces there to say what the ripple is: keep the one before
            continue
        if not steps or abs(steps[-1][1] - shift) > 0.015:
            steps.append((k * window, shift))
    return steps


def ripple_at(steps, t):
    shift = 0.0
    for start, s in steps:
        if t >= start:
            shift = s
    return shift


def parse(text):
    out = {"added": [], "changed": [], "moved_by_hand": [], "removed": []}
    sec, moves = None, []
    for ln in text.splitlines():
        if ln.startswith("### "):
            sec = ln[4:].split(" (")[0].lower()
            if sec.startswith("step by step"):
                break
            continue
        if sec == "moved segments":
            m = MOVE.match(ln)
            if m:
                kind, name, a, b, shift, rest = m.groups()
                moves.append((kind, name, float(a), float(b), float(shift), rest))
        elif sec in SECTIONS:
            m = ITEM.match(ln)
            if m:
                out[SECTIONS[sec]].append({"kind": m.group(1), "name": m.group(2), "at": float(m.group(3)),
                                           "dur": float(m.group(4))})
    steps = ripple_steps(moves)
    for kind, name, a, b, shift, rest in moves:
        dur = re.search(r"dur ([\d.]+)->([\d.]+)", rest)
        if abs(shift - ripple_at(steps, a)) > 0.025 or dur:
            out["moved_by_hand"].append({"kind": kind, "name": name, "at": b,
                                         "dur": float(dur.group(2)) if dur else None})
    out["ripple"] = [[a, s] for a, s in steps]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("changes", help="a Process Recorder session's analysis/capcut_changes.md")
    ap.add_argument("--out", help="write the JSON here (default: print counts only)")
    a = ap.parse_args(argv)
    out = parse(Path(a.changes).read_text(encoding="utf-8"))
    if a.out:
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print({k: len(v) for k, v in out.items()})
    print("ripple:", " ".join("from %.0f s %+.2f" % (s, v) for s, v in out["ripple"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
