#!/usr/bin/env python3
"""Join transcripts of pieces of one recording (transcribe.py --start/--dur) into one, on the recording's clock.

    python tools/recording/join_parts.py out.json part_0.json part_240.json ...

Why (2026-12-03): with ~1.5 GB of memory free, the medium model on a 20-minute sound stopped with no message; 4-minute
pieces, one process each, went through. A phrase cut at a piece's edge stays split in two phrases. Standard library.
"""
import json
import sys

out, parts = sys.argv[1], sys.argv[2:]
segs, head = [], None
for p in parts:
    t = json.load(open(p, encoding="utf-8"))
    head = head or {k: v for k, v in t.items() if k != "segments"}
    segs += t["segments"]  # transcribe.py already writes a piece's times on the recording's clock
segs.sort(key=lambda s: s["start"])
head.update(offset=0.0, parts=parts)  # 0: words.py would add it again
head["segments"] = segs
json.dump(head, open(out, "w", encoding="utf-8"), ensure_ascii=False)
print("%d segments, %d words, to %.1f s" % (len(segs), sum(len(s["words"]) for s in segs), segs[-1]["end"]))
