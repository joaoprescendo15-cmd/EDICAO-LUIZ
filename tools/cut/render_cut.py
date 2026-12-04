#!/usr/bin/env python3
"""Render a cut timeline (decupa.py's) as the finished video, in one pass over the raw (rules/delivery.md D0).

    python tools/cut/render_cut.py <timeline.json> <out.mp4> [--src <file or URL>] [--from S --to S] [--dry-run]
           [--quality 22] [--anchor-y 0.5]

- The raw is read once, start to end (it may be a URL: this computer had no room for the 2.7 GB raw, 2026-12-03):
  frames inside a piece are kept (select), the rest dropped; the sound the same, in 1-ms blocks so it stays in sync
  at every cut.
- Each piece's slow zoom (its "keyframes" scale, z0 at its start to z1 at its end, linear) is drawn by scaling the
  frame up and cropping back to the canvas, closing in on --anchor-y (the height of his eyes; 0.5 = centre).
- Encoded on the Intel chip (hevc_qsv), 3840x2160 30 fps, the sound AAC 48 kHz stereo 192k. --from/--to: only the
  pieces that start in that part of the cut; the raw is still read from its start, so a test should be early (--to 30).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile


def bsum(terms):
    """a+b+c+... as a balanced tree: ffmpeg's expression parser recurses once per "+", and a flat sum of a few
    hundred pieces fails with "Cannot allocate memory" (234 pieces, Termostato v2, 2026-12-03)."""
    if len(terms) == 1:
        return terms[0]
    m = len(terms) // 2
    return "(%s+%s)" % (bsum(terms[:m]), bsum(terms[m:]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("timeline"); ap.add_argument("out")
    ap.add_argument("--src", help="the raw (file or URL); default: the timeline's src")
    ap.add_argument("--from", dest="t0", type=float, default=0.0)
    ap.add_argument("--to", dest="t1", type=float, default=1e9)
    ap.add_argument("--quality", type=int, default=22, help="hevc_qsv global_quality (lower = better, bigger)")
    ap.add_argument("--anchor-y", type=float, default=0.5)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    tl = json.load(open(a.timeline, encoding="utf-8"))
    W, H = int(tl["canvas"]["width"]), int(tl["canvas"]["height"])
    shots = [s for s in tl["video"] if a.t0 <= s["at"] < a.t1]
    if not shots:
        sys.exit("no pieces in that part")
    src = a.src or shots[0]["src"]

    sel, zoom, shift = [], [], []
    for s in shots:
        i, e = s["in"], s["in"] + s["dur"]
        # [in, end) on whole frames: in - 0.1 ms and end - 0.1 ms, so the frame (or sound block) that starts exactly
        # at the edge goes on the right side whatever the rounding
        sel.append("between(t,%.6f,%.6f)" % (i - 0.0001, e - 0.0001))
        # a kept frame goes where its own time says (raw time - piece start + piece place), not "the next frame":
        # the iPhone raw skips a frame now and then (35308 frames in 1178.13 s, Espelho), and counting frames made
        # the picture run 0.49 s ahead of the sound by the end (2026-12-03). The gaps are filled by fps=30.
        shift.append("between(T,%.6f,%.6f)*%.6f" % (i - 0.0001, e - 0.0001, s["at"] - i))
        pts = (s.get("keyframes") or {}).get("scale")
        if pts:
            z0, z1 = float(pts[0][1]), float(pts[-1][1])
            # z0 + (z1-z0) * (t - in) / dur, only inside this piece (z0 is 1.0 unless a zoom runs on across cuts,
            # cut_phrases.py)
            # (the same window as select: two pieces that touch must not both count at the shared instant)
            zoom.append("between(t,%.6f,%.6f)*(%.6f+%.6f*max(0,t-%.6f))" % (
                i - 0.0001, e - 0.0001, z0 - 1, (z1 - z0) / s["dur"], i))
    sel_expr = bsum(sel)
    shift_expr = bsum(shift)
    z_expr = "1+" + bsum(zoom) if zoom else "1"

    # The frame scaled by z (even sizes), then cropped back to W x H, keeping the anchor point still.
    # max(1, ...): a frame a hair before a piece's start (the window opens 0.1 ms early) must not come out
    # 2 px smaller than the canvas: the crop then fails and ffmpeg stops with no message (exit 127, Renascer)
    zoom_part = ("scale=w='2*trunc({W}*max(1,{z})/2)':h='2*trunc({H}*max(1,{z})/2)':eval=frame:flags=bicubic,"
                 "crop={W}:{H}:x='(iw-{W})/2':y='(ih-{H})*{ay}',").format(W=W, H=H, z=z_expr, ay=a.anchor_y)
    if not zoom:
        zoom_part = ""    # nothing to zoom (cutting a finished video, trim.py): no per-frame scaling, much faster
    vf = ("select='{sel}',{zoom}"
          "setpts='(T+{shift})/TB',fps=30:start_time=0,format=nv12").format(
              sel=sel_expr, zoom=zoom_part, shift=shift_expr)
    # The sound in blocks that tile a frame exactly (48 kHz: 1600 samples a frame, blocks of 16), so each piece
    # keeps exactly its length in sound. Blocks of 48 (1 ms) lost ~0.5 ms a cut: with 234 cuts the sound ran
    # 0.1 s ahead by the end (Termostato v2, 2026-12-03).
    nblock = 48
    try:
        sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                                 "stream=sample_rate", "-of", "csv=p=0", src], capture_output=True, text=True,
                                timeout=120).stdout.strip())
        if sr % 30 == 0:
            nblock = max(d for d in range(1, 51) if (sr // 30) % d == 0)
    except (ValueError, subprocess.SubprocessError):
        print("note: sound rate unknown; blocks of 48 samples (may drift ~0.5 ms a cut)")
    af = "asetnsamples=n={n}:p=0,aselect='{sel}',asetpts=N/SR/TB".format(n=nblock, sel=sel_expr)

    total = sum(s["dur"] for s in shots)
    fd, script = tempfile.mkstemp(suffix=".txt", prefix="render_cut_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("[0:v:0]%s[v];[0:a:0]%s[a]" % (vf, af))
    cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-stats", "-y"]
    if src.startswith("http"):
        cmd += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "30"]
    # The raw is always read from its start (the expressions use its clock); a short test (--to 30) stops early
    # because of -t, so it reads only the first minutes.
    cmd +=["-i", src, "-/filter_complex", script, "-map", "[v]", "-map", "[a]",
            "-c:v", "hevc_qsv", "-preset", "medium", "-global_quality", str(a.quality), "-tag:v", "hvc1",
            "-r", "30", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-t", "%.3f" % total, "-movflags", "+faststart", a.out]
    print("%d pieces, %.1f s (%d:%02d), %d with zoom; filter script %s (%d chars)" % (
        len(shots), total, int(total // 60), int(total % 60), len(zoom), script, len(vf) + len(af)))
    if src.startswith("http"):
        print("note: a Drive link can break mid-way (2026-12-03); a downloaded file is safer")
    if a.dry_run:
        print(" ".join(cmd)); return
    r = subprocess.run(cmd)
    os.remove(script)
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
