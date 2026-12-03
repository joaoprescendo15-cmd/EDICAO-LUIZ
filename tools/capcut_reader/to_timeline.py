#!/usr/bin/env python3
"""Convert a CapCut project into the renderer's timeline format (JSON). Copied from COMENTARIO-SHORTS (2026-10-20).

Usage:
  python to_timeline.py 0901 out\\timeline.json         a project by name
  python to_timeline.py path\\to\\draft_content.json out.json

The timeline format is documented in tools/render/README.md. Read-only: CapCut's files are never changed.
"""

import json
import os
import sys

from summarize_draft import ROOT, find_project, load, materials_by_id

S = 1e6  # CapCut times are in microseconds


def text_material_for(segment, by_id):
    """Text segments point at a caption template; the words live in a 'texts' material."""
    kind, m = by_id.get(segment["material_id"], ("?", {}))
    if kind == "texts":
        return m
    candidates = []
    if kind == "text_templates":
        for r in m.get("text_info_resources") or []:
            candidates.append(r.get("text_material_id"))
    candidates += segment.get("extra_material_refs") or []
    for cid in candidates:
        k, mm = by_id.get(cid, ("?", {}))
        if k == "texts":
            return mm
    return None


def blur_box(s, m, W, H):
    """One of the owner's masked "Blur" effect segments (CapCut lesson 2, 2026-10-13) as a timeline "blurs" entry:
    at, dur, shape (circle or rect), x, y (top-left corner), w, h in output pixels, feather, and keyframes on x/y/w/h
    (seconds from the segment's start) from the mask's Position and Size keyframes. The mask's own config is used for
    a key without keyframes. None for an effect that isn't a blur or has no mask."""
    if m.get("name") != "Blur" or not m.get("effect_mask"):
        return None
    mask = m["effect_mask"][0]
    c = mask.get("config") or {}
    kfs = {}
    for g in s.get("common_keyframes") or []:
        key = {"KFTypeCommonMaskPositionX": "cx", "KFTypeCommonMaskPositionY": "cy", "KFTypeCommonMaskSizeWidth": "w",
               "KFTypeCommonMaskSizeHeight": "h"}.get(g.get("property_type"))
        if key:
            kfs[key] = sorted((k["time_offset"] / S, float(k["values"][0])) for k in g.get("keyframe_list") or [])
    static = {"cx": float(c.get("centerX", 0.0)), "cy": float(c.get("centerY", 0.0)), "w": float(c.get("width", 0.0)),
              "h": float(c.get("height", 0.0))}

    def val(key, t):
        pts = kfs.get(key)
        if not pts:
            return static[key]
        if t <= pts[0][0]:
            return pts[0][1]
        if t >= pts[-1][0]:
            return pts[-1][1]
        for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
            if t0 <= t <= t1:
                return v0 + (v1 - v0) * (t - t0) / max(t1 - t0, 1e-9)

    def box(t):
        w, h = val("w", t) * W, val("h", t) * H
        return {"x": (val("cx", t) + 1) / 2 * W - w / 2, "y": (1 - val("cy", t)) / 2 * H - h / 2, "w": w, "h": h}

    tr = s["target_timerange"]
    b0 = box(0.0)
    out = {"at": round(tr["start"] / S, 6), "dur": round(tr["duration"] / S, 6),
           "shape": "circle" if mask.get("resource_type") == "circle" else "rect",
           "x": round(b0["x"], 4), "y": round(b0["y"], 4), "w": round(b0["w"], 4), "h": round(b0["h"], 4)}
    if float(c.get("feather") or 0):
        out["feather"] = float(c["feather"])
    if kfs:
        times = sorted({t for pts in kfs.values() for t, _ in pts})
        keys = ["x", "y"] + (["w", "h"] if ("w" in kfs or "h" in kfs) else [])
        out["keyframes"] = {k: [[round(t, 6), round(box(t)[k], 4)] for t in times] for k in keys}
    return out


def convert(d):
    by_id = materials_by_id(d)
    canvas = d.get("canvas_config") or {}
    tl = {
        "canvas": {"width": canvas.get("width", 1080), "height": canvas.get("height", 1920), "fps": 30,
                   "background": "black"},
        "duration": round(d["duration"] / S, 6),
        "video": [], "audio": [], "overlays": [],
        "captions": {"words": [], "style": {}},
    }
    blocks = []
    first_video = next((i for i, t in enumerate(d["tracks"]) if t["type"] == "video"), None)
    for ti, t in enumerate(d["tracks"]):
        for s in t["segments"]:
            kind, m = by_id.get(s["material_id"], ("?", {}))
            tr, sr = s["target_timerange"], (s.get("source_timerange") or {})
            at, dur, src_in = tr["start"] / S, tr["duration"] / S, (sr.get("start") or 0) / S
            vol = s.get("volume", 1.0)
            if t["type"] == "video" and kind == "videos" and ti != first_video:
                # An upper video track: an overlay (the owner's red arrow, review 4), with its turn and fade-out.
                clip = s.get("clip") or {}
                fade = 0.0
                for r in s.get("extra_material_refs") or []:
                    rk, rm = by_id.get(r, ("?", {}))
                    if rk == "material_animations":
                        fade = sum(a.get("duration", 0) for a in rm.get("animations") or [] if a.get("type") == "out") / S
                tl["overlays"].append({
                    "src": m["path"], "at": round(at, 6), "dur": round(dur, 6), "in": round(src_in, 6),
                    "scale": clip.get("scale", {}).get("x", 1.0), "rotation": clip.get("rotation", 0.0),
                    "x": clip.get("transform", {}).get("x", 0.0), "y": clip.get("transform", {}).get("y", 0.0),
                    "fade_out": round(fade, 6), "kind": m.get("type", "video"),
                })
            elif t["type"] == "video" and kind == "videos":
                clip = s.get("clip") or {}
                has_audio = bool(m.get("has_audio", True))
                tl["video"].append({
                    "src": m["path"], "in": round(src_in, 6), "dur": round(dur, 6), "at": round(at, 6),
                    "scale": clip.get("scale", {}).get("x", 1.0),
                    "x": clip.get("transform", {}).get("x", 0.0), "y": clip.get("transform", {}).get("y", 0.0),
                    "volume": round(vol, 6) if has_audio else 0.0, "has_audio": has_audio,
                    "speed": s.get("speed", 1.0),
                })
                if (clip.get("flip") or {}).get("horizontal"):
                    tl["video"][-1]["flip"] = True
                for r in s.get("extra_material_refs") or []:
                    rk, rm = by_id.get(r, ("?", {}))
                    if rk == "canvases" and rm.get("type") == "canvas_blur":
                        # Canvas > Blur: the same clip blurred behind the picture (CapCut lesson 2026-10-13)
                        tl["video"][-1]["background"] = "blur"
                kf = {}
                for g in s.get("common_keyframes") or []:
                    key = {"KFTypeScaleX": "scale", "KFTypePositionX": "x", "KFTypePositionY": "y"}.get(
                        g.get("property_type"))
                    if key:
                        # CapCut counts keyframe times on the source clip's clock (the in point is the origin;
                        # review 6, 2026-10-06): seconds from the shot's start = (time_offset - in) / speed. A
                        # keyframe outside 0..dur never plays; CapCut holds the nearest one's value there.
                        sp = float(s.get("speed", 1.0) or 1.0)
                        kf[key] = [[round((k["time_offset"] / S - src_in) / sp, 6), k["values"][0]]
                                   for k in g.get("keyframe_list", [])]
                if kf:
                    tl["video"][-1]["keyframes"] = kf  # zoom keyframes, times from the shot start
            elif t["type"] == "audio" and kind == "audios":
                name = m.get("name", "")
                tl["audio"].append({
                    "src": m["path"], "in": round(src_in, 6), "dur": round(dur, 6), "at": round(at, 6),
                    "volume": round(vol, 6), "kind": "voice" if name.startswith("ElevenLabs") else "music",
                })
            elif t["type"] == "effect" and kind == "video_effects" and m.get("effect_mask"):
                b = blur_box(s, m, tl["canvas"]["width"], tl["canvas"]["height"])
                if b:
                    tl.setdefault("blurs", []).append(b)  # only when the project has one
            elif t["type"] == "text":
                tm = text_material_for(s, by_id)
                if tm:
                    blocks.append((at, at + dur, tm))
    words = []
    for start, end, tm in sorted(blocks, key=lambda b: b[0]):
        w = tm.get("words") or {}
        for txt, st, et in zip(w.get("text", []), w.get("start_time", []), w.get("end_time", [])):
            if txt.strip():
                words.append({"text": txt.strip(), "start": round(start + st / 1000, 6),
                              "end": round(min(end, start + et / 1000), 6), "block_end": round(end, 6)})
        if not tl["captions"]["style"]:
            try:
                st = json.loads(tm["content"])["styles"][0]
                tl["captions"]["style"] = {"font_path": st["font"]["path"], "capcut_size": st.get("size"),
                                           "capcut_effect_style": (st.get("effectStyle") or {}).get("path")}
            except Exception:
                pass
    # A word stays on screen until the next word starts, within its caption block.
    for i, w in enumerate(words):
        nxt = words[i + 1]["start"] if i + 1 < len(words) else None
        w["end"] = round(min(nxt, w["block_end"]) if nxt is not None and nxt <= w["block_end"] else w["block_end"], 6)
        del w["block_end"]
    tl["captions"]["words"] = words
    tl["video"].sort(key=lambda v: v["at"])
    tl["audio"].sort(key=lambda a: a["at"])
    tl["overlays"].sort(key=lambda o: o["at"])
    return tl


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    src, out = sys.argv[1], sys.argv[2]
    if not os.path.isfile(src):
        src = find_project(src) or os.path.join(ROOT, src, "draft_content.json")
    tl = convert(load(src))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(tl, f, indent=2, ensure_ascii=False)
    print("wrote %s: %d shots, %d audio pieces, %d caption words, %.2fs" % (
        out, len(tl["video"]), len(tl["audio"]), len(tl["captions"]["words"]), tl["duration"]))


if __name__ == "__main__":
    main()

