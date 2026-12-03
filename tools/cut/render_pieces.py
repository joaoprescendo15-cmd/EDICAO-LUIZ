#!/usr/bin/env python3
"""Render a cut timeline (decupa.py's) piece by piece, then join the pieces: the finished video (rules/delivery.md D0).

    python tools/cut/render_pieces.py <timeline.json> <out.mp4> --work <folder> [--src <file or URL>]
           [--anchor-y 0.5] [--quality 22] [--tries 3] [--keep]

Why pieces (2026-12-03, Espelho): reading the 2.7 GB raw from a Google Drive link in one 30-minute pass broke twice
(the connection dropped, ffmpeg saw "Invalid data" and stopped, the video ending at 0:58). Now each piece is its own
short read (ffmpeg seeks into the file, so only that piece's bytes come down), checked, and retried if it is short;
a piece already done is not done again, so a rerun continues where it stopped.

- Each piece: exact cut (-ss before -i, accurate), its slow zoom (1.0 -> its "keyframes" scale, linear over the
  piece) drawn by scaling up and cropping back, closing in on --anchor-y; 4K HEVC on the Intel chip (hevc_qsv), the
  sound kept as plain PCM so the joins are sample-exact.
- Join: the pictures copied as they are, the sound encoded once to AAC 192k. Then the length is checked against the
  timeline (within 0.2 s), and the pieces deleted (--keep to leave them).
"""
import argparse
import json
import os
import subprocess
import sys
import time


def probe_dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", path],
                       capture_output=True, text=True)
    if r.returncode:
        return None, None
    st = json.loads(r.stdout).get("streams", [])
    v = next((float(s["duration"]) for s in st if s["codec_type"] == "video" and "duration" in s), None)
    a = next((float(s["duration"]) for s in st if s["codec_type"] == "audio" and "duration" in s), None)
    return v, a


def render_piece(src, shot, out, W, H, ay, quality):
    dur = float(shot["dur"])
    pts = (shot.get("keyframes") or {}).get("scale")
    z1 = float(pts[-1][1]) if pts else 1.0
    z = "1+%.6f*t/%.4f" % (z1 - 1, dur) if z1 != 1.0 else "1"
    vf = ("scale=w='2*trunc({W}*({z})/2)':h='2*trunc({H}*({z})/2)':eval=frame:flags=bicubic,"
          "crop={W}:{H}:x='(iw-{W})/2':y='(ih-{H})*{ay}',format=nv12").format(W=W, H=H, z=z, ay=ay)
    cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-y"]
    if src.startswith("http"):
        cmd += ["-reconnect", "1", "-reconnect_on_network_error", "1", "-reconnect_delay_max", "20"]
    cmd += ["-ss", "%.4f" % float(shot["in"]), "-i", src, "-t", "%.4f" % dur, "-map", "0:v:0", "-map", "0:a:0",
            "-vf", vf, "-r", "30", "-c:v", "hevc_qsv", "-preset", "medium", "-global_quality", str(quality),
            "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", out]
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("timeline"); ap.add_argument("out")
    ap.add_argument("--work", required=True, help="folder for the pieces")
    ap.add_argument("--src")
    ap.add_argument("--anchor-y", type=float, default=0.5)
    ap.add_argument("--quality", type=int, default=22)
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()

    tl = json.load(open(a.timeline, encoding="utf-8"))
    W, H = int(tl["canvas"]["width"]), int(tl["canvas"]["height"])
    shots = tl["video"]
    src = a.src or shots[0]["src"]
    os.makedirs(a.work, exist_ok=True)
    total = sum(float(s["dur"]) for s in shots)
    t0, done_s, files = time.time(), 0.0, []
    for n, s in enumerate(shots):
        out = os.path.join(a.work, "p%03d.mov" % n)
        files.append(out)
        want = float(s["dur"])
        for attempt in range(1, a.tries + 1):
            v, au = probe_dur(out) if os.path.exists(out) else (None, None)
            if v and au and abs(v - want) < 0.05 and abs(au - want) < 0.05:
                break
            r = render_piece(src, s, out, W, H, a.anchor_y, a.quality)
            v, au = probe_dur(out) if os.path.exists(out) else (None, None)
            if v and au and abs(v - want) < 0.05 and abs(au - want) < 0.05:
                break
            print("piece %d try %d: short or failed (video %s, sound %s, want %.2f) %s" % (
                n, attempt, v, au, want, (r.stderr or "").strip()[-200:]), flush=True)
            time.sleep(5 * attempt)
        else:
            sys.exit("piece %d failed %d times; rerun to continue from it" % (n, a.tries))
        done_s += want
        el = time.time() - t0
        print("piece %d/%d done (%.1f s); %.0f%% of the video; %.1f min so far, ~%.1f min left" % (
            n + 1, len(shots), want, 100 * done_s / total, el / 60, el / done_s * (total - done_s) / 60), flush=True)

    lst = os.path.join(a.work, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for p in files:
            f.write("file '%s'\n" % os.path.abspath(p).replace("\\", "/"))
    r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                        "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-tag:v", "hvc1", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", a.out], capture_output=True, text=True)
    if r.returncode:
        sys.exit("join failed: " + r.stderr[-500:])
    v, au = probe_dur(a.out)
    print("joined: %s  video %.2f s, sound %.2f s, timeline %.2f s" % (a.out, v or 0, au or 0, total))
    if not (v and au and abs(v - total) < 0.2 and abs(au - total) < 0.2):
        sys.exit("LENGTH CHECK FAILED: the pieces are kept in %s" % a.work)
    if not a.keep:
        for p in files:
            os.remove(p)
    print("ok")


if __name__ == "__main__":
    main()
