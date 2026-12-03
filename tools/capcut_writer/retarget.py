#!/usr/bin/env python3
"""Point a CapCut project folder (written with to_capcut.py --out) at a video on ANOTHER computer (rules/delivery.md).

    python tools/capcut_writer/retarget.py "<project folder>" "<path here>" "<path there>" [--width W --height H]
           [--duration S]

Every text file of the folder: the path used here becomes the path on Luiz's computer (C:/EDICAO-LUIZ/<file>).
--width/--height/--duration: the real file's measures, when the project was built on a small stand-in of it (this
computer could not hold the 2.7 GB raw): written on every video material with that path, so CapCut fits it as the
real file. Prints how many places changed. Standard library only.
"""
import argparse
import json
import os


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("here"); ap.add_argument("there")
    ap.add_argument("--width", type=int); ap.add_argument("--height", type=int); ap.add_argument("--duration", type=float)
    a = ap.parse_args()
    here, there = a.here.replace("\\", "/"), a.there.replace("\\", "/")
    n_paths = n_mats = 0
    for root, _, files in os.walk(a.folder):
        for f in files:
            p = os.path.join(root, f)
            try:
                text = open(p, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            if here not in text:
                continue
            n_paths += text.count(here)
            text = text.replace(here, there)
            if a.width or a.duration:
                try:
                    d = json.loads(text)
                except ValueError:
                    d = None
                if isinstance(d, dict) and isinstance(d.get("materials"), dict):
                    for m in d["materials"].get("videos", []):
                        if m.get("path") == there:
                            if a.width:
                                m["width"], m["height"] = a.width, a.height
                            if a.duration:
                                m["duration"] = int(round(a.duration * 1e6))
                            m["material_name"] = os.path.basename(there)
                            n_mats += 1
                    text = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
            open(p, "w", encoding="utf-8", newline="").write(text)
    print("paths changed: %d; video materials set to the real file: %d" % (n_paths, n_mats))


if __name__ == "__main__":
    main()
