#!/usr/bin/env python3
"""Turn the agent's timeline (JSON) into a new CapCut desktop project João (or the owner) can open and edit.
Copied from COMENTARIO-SHORTS (2026-10-22) and adapted to any computer: it finds CapCut's drafts folder there
(capcut_reader/summarize_draft.py) and picks a template from that computer's own projects. It never signs in to
CapCut: it writes files into the drafts folder on this computer, which CapCut lists when it next opens.

The reverse of tools/capcut_reader/to_timeline.py. Every shot, voice piece, music piece and caption word lands on
its own segment, on the tracks CapCut would use: one main video track, one caption track, the voice pieces on two
audio tracks (alternating, as the owner lays them out), the music on its own track.

Usage (from any folder; standard library only, plus ffprobe/ffmpeg on the PATH):
  python to_capcut.py <timeline.json> --name "<project name>" --dry-run
      builds the project in memory, checks it, prints what it would write; writes nothing
  python to_capcut.py <timeline.json> --name "<project name>" --out <folder>
      writes the project folder into <folder> (for inspection); CapCut's folders are not touched
  python to_capcut.py <timeline.json> --name "<project name>"
      writes the project into CapCut's project folder and adds its one entry to root_meta_info.json
  --template <project>: the CapCut project to copy the look from; by default the newest project on this computer
      that has a plain video clip, a sound and a text (the template is only read, never changed)

Rules it follows (AGENTS.md, "Boundaries", and rules/7-capcut-project.md): it refuses to run while CapCut is
open; it backs up root_meta_info.json to private/backups/ before adding exactly one entry; it never changes, renames
or deletes an existing project (the template is copied, never edited; an existing project name is refused).
Format notes and limits: tools/capcut_writer/README.md. Timeline format: tools/render/README.md.
"""

import argparse
import copy
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "capcut_reader"))
from summarize_draft import CACHE, ROOT, load, materials_by_id  # noqa: E402
import to_timeline  # noqa: E402  (the round-trip check)

S = 1e6  # CapCut counts time in microseconds

# Helper materials each kind of segment points at (copied from the template's own segments with fresh ids).
# Anything else a template segment points at (fades, filters, compound clips) is left out on purpose.
VIDEO_REFS = ("speeds", "placeholder_infos", "canvases", "material_animations", "sound_channel_mappings",
              "material_colors", "vocal_separations")
AUDIO_REFS = ("speeds", "placeholder_infos", "beats", "sound_channel_mappings", "vocal_separations")
TEXT_REFS = ("material_animations", "effects")
TEXT_RENDER_INDEX = 14000  # CapCut numbers caption segments 14000, 14001, ...
PICTURE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif")  # .gif: João's GIFs, as pictures [ASSUMED: CapCut animates them]
PHOTO_DURATION_US = 10800000000  # CapCut gives a picture material 3 hours
# The owner's red arrow on the coffee ring video (review 4): its segment, material and refs, the model for overlays.
OVERLAY_MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "overlay_owner_arrow.json")
# The owner's masked "Blur" video effect (CapCut lesson 2, 2026-10-13): track, segment, effect material, and his circle
# and rectangle masks, the model for a timeline's "blurs".
BLUR_MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "blur_effect_owner.json")
CANVAS_BLUR = 0.0625      # Canvas > Blur, the first option (his infinite floor, CapCut lesson 2026-10-13)
EFFECT_RENDER_INDEX = 11000   # CapCut numbers effect segments 11000, 11001, ...


def us(t):
    return int(round(float(t) * S))


def cc_id():
    """A fresh id written the way CapCut writes its own: uppercase except the third group (9CC38E71-A0C3-438f-...)."""
    p = str(uuid.uuid4()).upper().split("-")
    p[2] = p[2].lower()
    return "-".join(p)


def lib_id():
    """Media-library ids are plain lowercase uuids in CapCut's files."""
    return str(uuid.uuid4())


def dumps(obj):
    """CapCut writes compact JSON (no spaces, no newline at the end, UTF-8 without BOM)."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def find_tool(name, required=True):
    p = shutil.which(name)
    if p:
        return p
    ff = shutil.which("ffmpeg")
    if ff and Path(ff).with_name(name + ".exe").exists():
        return str(Path(ff).with_name(name + ".exe"))
    if required:
        sys.exit("%s not found. Install ffmpeg (it includes ffprobe) and put it on the PATH." % name)
    return None


def fwd(path):
    return os.path.abspath(path).replace("\\", "/")


def probe(path):
    r = subprocess.run([find_tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_streams",
                        "-show_format", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit("ffprobe could not read %s: %s" % (path, r.stderr.strip()))
    info = json.loads(r.stdout)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")), None)  # an mp3's cover art is not video
    dur = float(info["format"].get("duration") or 0)
    out = {"has_audio": any(s.get("codec_type") == "audio" for s in streams), "size": os.path.getsize(path),
           "kind": "video" if v else "audio", "width": 0, "height": 0}
    if v and os.path.splitext(path)[1].lower() in PICTURE_EXT:  # the owner's arrow or circle (review 4)
        out.update(kind="photo", width=int(v["width"]), height=int(v["height"]), duration_us=PHOTO_DURATION_US)
        return out
    if v:
        w, h = int(v["width"]), int(v["height"])
        rot = 0
        for sd in v.get("side_data_list") or []:
            if "rotation" in sd:
                rot = int(sd["rotation"])
        rot = rot or int((v.get("tags") or {}).get("rotate", 0) or 0)
        if abs(rot) % 180 == 90:
            w, h = h, w
        out.update(width=w, height=h)
        dur = float(v.get("duration") or dur)
    out["duration_us"] = us(dur)
    return out


def capcut_running():
    if os.name != "nt":
        return False
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe", "/NH"], capture_output=True, text=True)
    return "capcut.exe" in r.stdout.lower()


# ---------------------------------------------------------------------------------------------------------------
# Prototypes: one segment of each kind from the template, with the materials it points at.

def load_model(path):
    """A model file (fixtures/, adjust_prototypes.json) with %CAPCUT_CACHE% set to this computer's CapCut cache."""
    with open(path, encoding="utf-8") as f:
        return json.loads(f.read().replace("%CAPCUT_CACHE%", CACHE.replace("\\", "/")))


def pick_template():
    """The newest project in CapCut's list with a plain video, audio and text segment to copy from, or exits."""
    store = json.load(open(os.path.join(ROOT, "root_meta_info.json"), encoding="utf-8")).get("all_draft_store") or []
    for e in sorted(store, key=lambda e: e.get("tm_draft_modified") or 0, reverse=True):
        folder = os.path.join(ROOT, os.path.basename((e.get("draft_fold_path") or "").replace("\\", "/")))
        try:
            find_prototypes(load(os.path.join(folder, "draft_content.json")))
            return folder
        except (SystemExit, Exception):
            continue
    sys.exit("no CapCut project on this computer has a video clip, a sound and a text to copy from. In CapCut: a new "
             "project with any one clip, one sound and one text, saved; close CapCut, then run this again.")


def find_prototypes(d):
    by = materials_by_id(d)
    proto = {}
    for t in d["tracks"]:
        for s in t["segments"]:
            kind, m = by.get(s["material_id"], (None, None))
            refs = [by.get(r, (None, None))[0] for r in s.get("extra_material_refs") or []]
            if t["type"] == "video" and kind == "videos" and m.get("type") == "video" and "video" not in proto:
                proto["video"] = (t, s, m)
            elif t["type"] == "audio" and kind == "audios" and "drafts" not in refs and "audio" not in proto:
                proto["audio"] = (t, s, m)  # a plain audio file, not a compound clip
            elif t["type"] == "text" and kind in ("text_templates", "texts") and "text" not in proto:
                proto["text"] = (t, s, m)
    missing = [k for k in ("video", "audio", "text") if k not in proto]
    if missing:
        sys.exit("the template has no plain %s segment to copy from; pick another template" % " or ".join(missing))
    return proto, by


def clone_refs(seg, by, keep, mats, idmap):
    out = []
    for r in seg.get("extra_material_refs") or []:
        kind, m = by.get(r, (None, None))
        if kind not in keep:
            continue
        m2 = copy.deepcopy(m)
        m2["id"] = cc_id()
        idmap[r] = m2["id"]
        mats[kind].append(m2)
        out.append((kind, m2))
    return out


def new_track(proto_track, segments):
    t = {k: copy.deepcopy(v) for k, v in proto_track.items() if k != "segments"}
    t.update(id=cc_id(), segments=segments, attribute=0, name="", is_default_name=True)
    return t


# ---------------------------------------------------------------------------------------------------------------
# Building the draft

ADJUST = None


def add_look(look, mats):
    """A shot's "look" ({"saturation": 14, "brightness": 1, "sharpen": 5}, CapCut slider units) becomes CapCut's
    Adjust group on the segment: every adjust effect plus one hsl material, cloned from the owner's own edited project
    (adjust_prototypes.json, review 2), with value = slider / 100. Returns the new material ids to reference."""
    global ADJUST
    if not look:
        return []
    if ADJUST is None:
        ADJUST = load_model(os.path.join(os.path.dirname(os.path.abspath(__file__)), "adjust_prototypes.json"))["group"]
    ids = []
    for g in ADJUST:
        m = copy.deepcopy(g["material"])
        m["id"] = cc_id()
        if g["kind"] == "effects":
            m["value"] = float(look.get(m.get("type"), 0)) / 100.0
        mats.setdefault(g["kind"], []).append(m)
        ids.append(m["id"])
    return ids


def common_keyframes(kf, src_in_us=0, speed=1.0):
    """The timeline's "keyframes" ({"scale": [[t, v], ...], "x": ..., "y": ...}, seconds from the shot's start) as
    CapCut's common_keyframes, in the shape the owner's own zoom took in review 3 (uniform scale: ScaleX only; linear
    "Line" curves). time_offset is in microseconds of the SOURCE clip's clock: the shot's in point is its origin
    (review 6, 2026-10-06: the owner's keyframes on a shot cut from 13.0 s of its clip sat at 13.0 and 14.0 s; ours,
    written from 0, fell before the shot and CapCut held their last value, 100%, showing black strips). A shot at
    speed s covers s seconds of source per second of timeline [INFERRED for s != 1]."""
    out = []
    for key, ptype in (("scale", "KFTypeScaleX"), ("x", "KFTypePositionX"), ("y", "KFTypePositionY")):
        pts = (kf or {}).get(key) or []
        if not pts:
            continue
        out.append({"id": cc_id(), "material_id": "", "property_type": ptype, "keyframe_list": [
            {"id": cc_id(), "curveType": "Line", "time_offset": int(src_in_us) + us(float(t) * float(speed)),
             "left_control": {"x": 0.0, "y": 0.0},
             "right_control": {"x": 0.0, "y": 0.0}, "values": [float(val)], "string_value": "", "graphID": ""}
            for t, val in sorted(pts)]})
    return out


def box_at(b, t):
    """A blur box's x, y, w, h (top-left corner and size, output pixels) at t seconds from its start: its keyframes,
    linear, held before the first and after the last; a key without keyframes keeps the entry's own value."""
    out = []
    for key in ("x", "y", "w", "h"):
        pts = sorted((float(a), float(v)) for a, v in ((b.get("keyframes") or {}).get(key) or []))
        if not pts:
            out.append(float(b[key]))
        elif t <= pts[0][0]:
            out.append(pts[0][1])
        elif t >= pts[-1][0]:
            out.append(pts[-1][1])
        else:
            for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
                if t0 <= t <= t1:
                    out.append(v0 + (v1 - v0) * (t - t0) / max(t1 - t0, 1e-9))
                    break
    return out


def blur_tracks(blurs, W, H, mats, first_index):
    """The timeline's "blurs" ({"at", "dur", "shape": "rect" | "circle", "x", "y", "w", "h" in output pixels, x/y the
    top-left corner, optional "feather" 0-1 and "keyframes" {"x"|"y"|"w"|"h": [[t, value], ...]}, t from "at"}) as
    CapCut effect tracks: the "Blur" video effect at his default strength (0.5) with a circle or rectangle mask, the
    mask's centre in half-frame units (y up) and its size in fractions of the frame, as his own mask; keyframes on the
    mask's Position and Size (KFTypeCommonMask*), times from the segment's start, at every time any key moves."""
    if not blurs:
        return []
    model = load_model(BLUR_MODEL)
    lanes = []
    for b in sorted(blurs, key=lambda b: float(b["at"])):
        for lane in lanes:
            if all(float(b["at"]) >= float(o["at"]) + float(o["dur"]) - 1e-6 for o in lane):
                lane.append(b)
                break
        else:
            lanes.append([b])
    tracks, n = [], 0
    for li, lane in enumerate(lanes):
        segs = []
        for b in lane:
            m = copy.deepcopy(model["material"])
            m["id"] = cc_id()
            mask = copy.deepcopy(model["masks"]["circle" if b.get("shape") == "circle" else "rect"])
            mask.update(id=cc_id(), constant_material_id=cc_id())
            x, y, w, h = box_at(b, 0.0)
            mask["config"].update(width=w / W, height=h / H, centerX=(x + w / 2.0) / W * 2 - 1,
                                  centerY=1 - (y + h / 2.0) / H * 2, feather=float(b.get("feather") or 0.0),
                                  rotation=0.0, expansion=0.0, roundCorner=0.0, invert=False)
            m["effect_mask"] = [mask]
            mats.setdefault("video_effects", []).append(m)
            kf = b.get("keyframes") or {}
            ckf = []
            moving = [k for k in ("x", "y", "w", "h") if kf.get(k)]
            if moving:
                times = sorted({round(float(t), 6) for k in moving for t, _ in kf[k]})
                boxes = [(t, box_at(b, t)) for t in times]
                groups = [("KFTypeCommonMaskPositionX", lambda q: (q[0] + q[2] / 2.0) / W * 2 - 1),
                          ("KFTypeCommonMaskPositionY", lambda q: 1 - (q[1] + q[3] / 2.0) / H * 2)]
                if kf.get("w") or kf.get("h"):
                    groups += [("KFTypeCommonMaskSizeWidth", lambda q: q[2] / W),
                               ("KFTypeCommonMaskSizeHeight", lambda q: q[3] / H)]
                for ptype, f in groups:
                    ckf.append({"id": cc_id(), "material_id": mask["constant_material_id"], "property_type": ptype,
                                "keyframe_list": [{"id": cc_id(), "curveType": "Line", "time_offset": us(t),
                                                   "left_control": {"x": 0.0, "y": 0.0},
                                                   "right_control": {"x": 0.0, "y": 0.0}, "values": [f(q)],
                                                   "string_value": "", "graphID": ""} for t, q in boxes]})
            at_us = us(b["at"])
            sg = copy.deepcopy(model["segment"])
            sg.update(id=cc_id(), material_id=m["id"], extra_material_refs=[], source_timerange=None,
                      target_timerange={"start": at_us, "duration": us(float(b["at"]) + float(b["dur"])) - at_us},
                      render_index=EFFECT_RENDER_INDEX + n, track_render_index=first_index + li, keyframe_refs=[],
                      common_keyframes=ckf, visible=True, group_id="")
            n += 1
            segs.append(sg)
        t = {k: copy.deepcopy(v) for k, v in model["track"].items()}
        t.update(id=cc_id(), segments=segs)
        tracks.append(t)
    return tracks


PHRASE_MAX_WORDS = 7      # a caption block holds at most this many words (CapCut's own: 3 to 10) [ASSUMED]
PHRASE_GAP_S = 0.15       # a pause this long between two words starts a new block [ASSUMED]


def build(tl, template_dir, name, fps, language, phrases=False):
    d0 = load(os.path.join(template_dir, "draft_content.json"))
    proto, by = find_prototypes(d0)
    W, H = int(tl["canvas"]["width"]), int(tl["canvas"]["height"])

    # Media: one library entry per file, one material per segment (as CapCut does).
    files = {}
    for item in tl["video"] + tl["audio"] + (tl.get("overlays") or []):
        p = fwd(item["src"])
        if p not in files:
            if not os.path.isfile(p):
                sys.exit("missing media file: %s" % p)
            files[p] = probe(p)
            files[p]["lib_id"] = lib_id()

    d = copy.deepcopy(d0)
    mats = {k: ([] if isinstance(v, list) else v) for k, v in d0["materials"].items()}
    problems = []

    # --- video: the main track
    pt, ps, pm = proto["video"]
    vsegs = []
    for v in sorted(tl["video"], key=lambda x: x["at"]):
        p = fwd(v["src"])
        info = files[p]
        speed = float(v.get("speed", 1.0))
        at_us = us(v["at"])
        dur_us = us(v["at"] + v["dur"]) - at_us  # ends land exactly where the next shot starts
        src_in, src_dur = us(v["in"]), int(round(dur_us * speed))
        if src_in + src_dur > info["duration_us"] + 1000:
            problems.append("shot at %.3fs needs source up to %.3fs but %s is %.3fs long" % (
                v["at"], (src_in + src_dur) / S, os.path.basename(p), info["duration_us"] / S))
        vol = float(v.get("volume", 1.0)) if v.get("has_audio", info["has_audio"]) else 0.0
        m = copy.deepcopy(pm)
        m.update(id=cc_id(), type="video", path=p, duration=info["duration_us"], width=info["width"],
                 height=info["height"], has_audio=info["has_audio"], material_name=os.path.basename(p),
                 local_material_id=info["lib_id"], unique_id="", media_path="", reverse_path="",
                 intensifies_path="", reverse_intensifies_path="", intensifies_audio_path="", cartoon_path="",
                 category_name="local", material_id="", material_url="", origin_material_id="", request_id="",
                 has_sound_separated=False, freeze=None, crop_ratio="free", crop_scale=1.0,
                 crop={"upper_left_x": 0.0, "upper_left_y": 0.0, "upper_right_x": 1.0, "upper_right_y": 0.0,
                       "lower_left_x": 0.0, "lower_left_y": 1.0, "lower_right_x": 1.0, "lower_right_y": 1.0})
        mats["videos"].append(m)
        refs = clone_refs(ps, by, VIDEO_REFS, mats, {})
        for kind, rm in refs:
            if kind == "speeds":
                rm.update(mode=0, speed=speed, curve_speed=None)
            elif kind == "material_animations":
                rm["animations"] = []  # no in/out animations on shots
            elif kind == "canvases":
                if v.get("background") == "blur":   # the same clip blurred behind the picture (Framing 3d)
                    rm.update(type="canvas_blur", color="", blur=CANVAS_BLUR, image="")
                else:
                    rm.update(type="canvas_color", color="", blur=0.0, image="")
        if v.get("background") == "blur" and not any(kind == "canvases" for kind, _ in refs):
            problems.append("shot at %.3fs: the template's clips have no canvas to blur; pick another template" % v["at"])
        look_refs = add_look(v.get("look"), mats)
        sc = float(v.get("scale", 1.0))
        ckf = common_keyframes(v.get("keyframes"), src_in, speed)
        s = copy.deepcopy(ps)
        s.update(id=cc_id(), material_id=m["id"], extra_material_refs=[rm["id"] for _, rm in refs] + look_refs,
                 source_timerange={"start": src_in, "duration": src_dur},
                 target_timerange={"start": at_us, "duration": dur_us},
                 speed=speed, volume=vol, last_nonzero_volume=vol, is_tone_modify=False, reverse=False,
                 keyframe_refs=[], common_keyframes=ckf, render_index=0, track_render_index=0, visible=True,
                 group_id="", raw_segment_id="", is_placeholder=False, template_id="", caption_info=None,
                 clip={"scale": {"x": sc, "y": sc}, "rotation": 0.0,
                       "transform": {"x": float(v.get("x", 0.0)), "y": float(v.get("y", 0.0))},
                       "flip": {"vertical": False, "horizontal": bool(v.get("flip"))}, "alpha": 1.0},
                 # A shot with zoom keyframes keeps uniform_scale at 1.0, as in every keyframed clip of the owner's
                 # own (reviews 3 and 5): with our static scale there (1.10), CapCut drew the keyframed picture at
                 # 1/1.10 of its height, black strips above and below (review 6, 2026-10-06) [INFERRED].
                 uniform_scale={"on": True, "value": 1.0 if any(g["property_type"] == "KFTypeScaleX" for g in ckf)
                                else sc})
        vsegs.append(s)
    for a, b in zip(vsegs, vsegs[1:]):
        if a["target_timerange"]["start"] + a["target_timerange"]["duration"] > b["target_timerange"]["start"]:
            problems.append("shots overlap at %.3fs" % (b["target_timerange"]["start"] / S))
    tracks = [new_track(pt, vsegs)]

    # --- blur boxes (rules/5-edit.md Framing 6-7): his masked "Blur" effect, one segment per box on effect tracks
    # right above the main video track (a box overlapping another goes on the next effect track).
    tracks += blur_tracks(tl.get("blurs") or [], W, H, mats, len(tracks))

    # --- captions: one segment per word, in the template's caption look
    tt_proto_track, ts, tm = proto["text"]
    tkind = by[ts["material_id"]][0]
    if tkind == "text_templates":
        texts_proto = by[tm["text_info_resources"][0]["text_material_id"]][1]
    else:
        texts_proto = tm
    style = (tl.get("captions") or {}).get("style") or {}
    cap_x, cap_y = float(style.get("x", 0.0)), float(style.get("y", -0.009))
    lower = style.get("lowercase", True)
    group = "Auto_%d" % int(time.time() * 1000)
    proto_content = json.loads(texts_proto["content"])
    chars = max(1, len(proto_content.get("text", "")))
    proto_width = None
    if tkind == "text_templates":
        proto_width = tm["text_info_resources"][0]["attach_info"].get("original_size_width")
    tsegs = []
    # Caption blocks: one per word, or (phrases=True) one per phrase as CapCut's own auto-captions make them: a block
    # of words split at pauses, with each word's time inside it ("words", spaces included), which the "pop-up"
    # template uses to show the words one by one. [ASSUMED: the fix for captions not showing in CapCut, T1]
    blocks = []
    for w in (tl.get("captions") or {}).get("words") or []:
        word = w["text"].strip()
        word = word.lower() if lower else word
        if not word:
            continue
        if phrases and blocks and len(blocks[-1]) < PHRASE_MAX_WORDS and w["start"] - blocks[-1][-1][2] < PHRASE_GAP_S:
            blocks[-1].append((word, w["start"], w["end"]))
        else:
            blocks.append([(word, w["start"], w["end"])])
    for i, block in enumerate(blocks):
        word = " ".join(b[0] for b in block)
        st_us = us(block[0][1])
        dur_us = us(block[-1][2]) - st_us
        wt = {"start_time": [], "end_time": [], "text": []}
        for k, (wd, ws, we) in enumerate(block):
            if k:
                prev_end = wt["end_time"][-1]
                wt["start_time"].append(prev_end); wt["end_time"].append(prev_end); wt["text"].append(" ")
            a = max(0, int(round((us(ws) - st_us) / 1000)))
            wt["start_time"].append(a); wt["end_time"].append(max(a, int(round((us(we) - st_us) / 1000))))
            wt["text"].append(wd)
        if dur_us <= 0:
            problems.append("caption word %r has no duration" % word)
            continue
        idmap = {}
        refs = clone_refs(ts, by, TEXT_REFS, mats, idmap)
        for kind, rm in refs:
            if kind == "material_animations":
                for an in rm.get("animations") or []:
                    if an.get("type") == "caption":
                        an.update(start=0, duration=dur_us)
        tx = copy.deepcopy(texts_proto)
        content = copy.deepcopy(proto_content)
        content["text"] = word
        content["styles"] = content["styles"][:1]
        for stl in content["styles"]:
            stl["range"] = [0, len(word.encode("utf-16-le")) // 2]
        tx.update(id=cc_id(), name=str(uuid.uuid4()).upper(), recognize_task_id="", recognize_text=word,
                  content=dumps(content), language=language, group_id=group, base_content="",
                  words=wt,
                  current_words={"start_time": [], "end_time": [], "text": []})
        for f in tx.get("fonts") or []:
            f["id"] = cc_id()
        mats["texts"].append(tx)
        material_id = tx["id"]
        if tkind == "text_templates":
            t2 = copy.deepcopy(tm)
            t2["id"] = cc_id()
            r = t2["text_info_resources"][0]
            r.update(id=cc_id(), text_material_id=tx["id"],
                     extra_material_refs=[idmap[x] for x in r.get("extra_material_refs") or [] if x in idmap])
            r["attach_info"].update(start_time=0, duration=dur_us)
            if proto_width:  # [ASSUMED] width scales with the number of letters; CapCut lays the text out itself
                r["attach_info"]["original_size_width"] = round(proto_width / chars * len(word), 4)
            t2["text_info_resources"] = [r]
            fi = (t2.get("aigc_config") or {}).get("font_item")
            if isinstance(fi, dict):
                fi["id"] = cc_id()
            mats["text_templates"].append(t2)
            material_id = t2["id"]
        s = copy.deepcopy(ts)
        s.update(id=cc_id(), material_id=material_id, extra_material_refs=[rm["id"] for _, rm in refs],
                 source_timerange=None, target_timerange={"start": st_us, "duration": dur_us},
                 render_index=TEXT_RENDER_INDEX + len(tsegs), track_render_index=len(tracks), visible=True,
                 keyframe_refs=[], common_keyframes=[], group_id="", raw_segment_id="")
        clip = s.get("clip") or {}
        clip.setdefault("scale", {"x": 1.0, "y": 1.0})
        clip["transform"] = {"x": cap_x, "y": cap_y}
        s["clip"] = clip
        tsegs.append(s)
    for a, b in zip(tsegs, tsegs[1:]):
        if a["target_timerange"]["start"] + a["target_timerange"]["duration"] > b["target_timerange"]["start"]:
            problems.append("caption words overlap at %.3fs" % (b["target_timerange"]["start"] / S))
    if tsegs:
        tracks.append(new_track(tt_proto_track, tsegs))

    # --- overlays (review 4, 2026-10-05): the red arrow and circle, pictures on their own video track above the
    # captions, as the owner put his arrow: scale, turn (clockwise degrees), centre, CapCut's "Fade Out" at the end.
    ovl = sorted(tl.get("overlays") or [], key=lambda o: o["at"])
    if ovl:
        model = load_model(OVERLAY_MODEL)
        fade_model = next(a for r in model["refs"] if r["kind"] == "material_animations"
                          for a in r["material"]["animations"] if a.get("type") == "out")
        osegs = []
        for i, o in enumerate(ovl):
            p = fwd(o["src"])
            info = files[p]
            at_us = us(o["at"])
            dur_us = us(o["at"] + o["dur"]) - at_us
            m = copy.deepcopy(model["material"])
            m.update(id=cc_id(), path=p, material_name=os.path.basename(p), width=info["width"], height=info["height"],
                     duration=PHOTO_DURATION_US, local_material_id=info["lib_id"], unique_id="", local_id="",
                     media_path="", material_id="", material_url="", origin_material_id="", request_id="")
            m["matting"] = dict(m.get("matting") or {}, flag=0, path="", custom_matting_id="", interactiveTime=[],
                                strokes=[])  # the picture is already transparent: no "Remove background"
            mats["videos"].append(m)
            refs = []
            for r in model["refs"]:
                rm = copy.deepcopy(r["material"])
                rm["id"] = cc_id()
                if r["kind"] == "material_animations":
                    fade_us = us(o.get("fade_out") or 0)
                    rm["animations"] = []
                    if fade_us:
                        an = copy.deepcopy(fade_model)
                        an.update(start=dur_us - fade_us, duration=fade_us)
                        rm["animations"].append(an)
                mats.setdefault(r["kind"], []).append(rm)
                refs.append(rm["id"])
            sg = copy.deepcopy(model["segment"])
            sc = float(o.get("scale", 1.0))
            sg.update(id=cc_id(), material_id=m["id"], extra_material_refs=refs,
                      source_timerange={"start": 0, "duration": dur_us},
                      target_timerange={"start": at_us, "duration": dur_us}, render_index=1 + i,
                      track_render_index=len(tracks), keyframe_refs=[], common_keyframes=[], visible=True,
                      group_id="", raw_segment_id="", volume=1.0, last_nonzero_volume=1.0,
                      clip={"scale": {"x": sc, "y": sc}, "rotation": float(o.get("rotation", 0.0)),
                            "transform": {"x": float(o.get("x", 0.0)), "y": float(o.get("y", 0.0))},
                            "flip": {"vertical": False, "horizontal": False}, "alpha": 1.0},
                      uniform_scale={"on": True, "value": 1.0})
            osegs.append(sg)
        # Overlapping overlays (João's two side images, a text over them) go on more tracks, the first free one each.
        lanes = []
        for sg in osegs:
            t0 = sg["target_timerange"]["start"]
            lane = next((ln for ln in lanes if ln[-1]["target_timerange"]["start"] +
                         ln[-1]["target_timerange"]["duration"] <= t0), None)
            if lane is None:
                lanes.append([sg])
            else:
                lane.append(sg)
        for ln in lanes:
            ot = {k: copy.deepcopy(v) for k, v in model["track"].items()}
            for sg in ln:
                sg["track_render_index"] = len(tracks)
            ot.update(id=cc_id(), segments=ln)
            tracks.append(ot)

    # --- audio: voice pieces on alternating tracks (or the "track" each piece names), then the music
    pa_track, pa_seg, pa_mat = proto["audio"]
    voice = sorted([a for a in tl["audio"] if a.get("kind") == "voice"], key=lambda a: a["at"])
    music = sorted([a for a in tl["audio"] if a.get("kind") != "voice"], key=lambda a: a["at"])
    lanes = {}
    for i, a in enumerate(voice):
        lanes.setdefault(("voice", int(a.get("track", 1 + i % 2))), []).append(a)
    for a in music:  # one lane per music piece unless they follow one another
        n = 1
        while any(b["at"] < a["at"] + a["dur"] and a["at"] < b["at"] + b["dur"] for b in lanes.get(("music", n), [])):
            n += 1
        lanes.setdefault(("music", n), []).append(a)
    for key in sorted(lanes, key=lambda k: (k[0] != "voice", k[1])):
        segs = []
        for a in lanes[key]:
            p = fwd(a["src"])
            info = files[p]
            at_us = us(a["at"])
            dur_us = us(a["at"] + a["dur"]) - at_us
            src_in = us(a["in"])
            if src_in + dur_us > info["duration_us"] + 1000:
                problems.append("audio at %.3fs runs past the end of %s" % (a["at"], os.path.basename(p)))
            m = copy.deepcopy(pa_mat)
            m.update(id=cc_id(), type="extract_music", name=os.path.basename(p), path=p,
                     duration=info["duration_us"], category_name="local", music_id=lib_id(),
                     local_material_id=info["lib_id"], unique_id="", wave_points=[], intensifies_path="")
            mats["audios"].append(m)
            refs = clone_refs(pa_seg, by, AUDIO_REFS, mats, {})
            for kind, rm in refs:
                if kind == "speeds":
                    rm.update(mode=0, speed=1.0, curve_speed=None)
            vol = float(a.get("volume", 1.0))
            s = copy.deepcopy(pa_seg)
            s.update(id=cc_id(), material_id=m["id"], extra_material_refs=[rm["id"] for _, rm in refs],
                     source_timerange={"start": src_in, "duration": dur_us},
                     target_timerange={"start": at_us, "duration": dur_us},
                     speed=1.0, volume=vol, last_nonzero_volume=vol if vol > 0 else 1.0, is_tone_modify=False,
                     reverse=False, keyframe_refs=[], common_keyframes=[], render_index=0,
                     track_render_index=len(tracks), visible=True, group_id="", raw_segment_id="",
                     clip=None, uniform_scale=None)
            segs.append(s)
        segs.sort(key=lambda s: s["target_timerange"]["start"])
        for x, y in zip(segs, segs[1:]):
            if x["target_timerange"]["start"] + x["target_timerange"]["duration"] > y["target_timerange"]["start"]:
                problems.append("%s track %d: pieces overlap at %.3fs" % (key[0], key[1],
                                                                          y["target_timerange"]["start"] / S))
        tracks.append(new_track(pa_track, segs))

    # Every track is the agent's: shown and unlocked, whatever the template's track had (a hidden one hides all on it)
    for t in tracks:
        t["attribute"] = 0
        for s in t["segments"]:
            s["track_attribute"] = 0

    total = max(s["target_timerange"]["start"] + s["target_timerange"]["duration"]
                for t in tracks for s in t["segments"])
    timeline_id = cc_id()
    d.update(id=timeline_id, name="", fps=float(fps), duration=total, tracks=tracks, materials=mats,
             canvas_config={"ratio": "9:16" if W * 16 == H * 9 else "original", "width": W, "height": H,
                            "background": None},
             keyframes={k: [] for k in (d0.get("keyframes") or {})}, keyframe_graph_list=[], relationships=[],
             group_container=None, time_marks=None, cover=None, retouch_cover=None, static_cover_image_path="",
             path="", lyrics_effects=[])
    cfg = d.get("config") or {}
    cfg.update(subtitle_taskinfo=[], subtitle_recognition_id="", combination_max_index=1, attachment_info=[])
    if isinstance(d.get("extra_info"), dict):
        d["extra_info"]["subtitle_fragment_info_list"] = []
    return d, files, problems


# ---------------------------------------------------------------------------------------------------------------
# The round-trip check: read the written project back with the reader and compare it with the timeline.

def round_trip(tl, d):
    back = to_timeline.convert(d)
    diffs = []

    def close(a, b, tol=1.5e-6):
        return abs(float(a) - float(b)) <= tol

    want_v = sorted(tl["video"], key=lambda v: v["at"])
    if len(back["video"]) != len(want_v):
        diffs.append("shots: %d in the project, %d in the timeline" % (len(back["video"]), len(want_v)))
    for i, (w, g) in enumerate(zip(want_v, back["video"])):
        for k in ("at", "dur", "in", "speed", "scale", "x", "y"):
            if not close(w.get(k, 1.0 if k in ("speed", "scale") else 0.0), g[k]):
                diffs.append("shot %d %s: timeline %s, project %s" % (i + 1, k, w.get(k), g[k]))
        for key in ("scale", "x", "y"):
            wk, gk = (w.get("keyframes") or {}).get(key) or [], (g.get("keyframes") or {}).get(key) or []
            if len(wk) != len(gk) or any(not close(a[0], b[0]) or not close(a[1], b[1])
                                         for a, b in zip(sorted(wk), sorted(gk))):
                diffs.append("shot %d %s keyframes: timeline %s, project %s" % (i + 1, key, wk, gk))
        if (w.get("background") == "blur") != (g.get("background") == "blur"):
            diffs.append("shot %d background: timeline %s, project %s" % (i + 1, w.get("background"),
                                                                          g.get("background")))
        if bool(w.get("flip")) != bool(g.get("flip")):
            diffs.append("shot %d flip: timeline %s, project %s" % (i + 1, w.get("flip"), g.get("flip")))
        wv = float(w.get("volume", 1.0)) if w.get("has_audio", True) else 0.0
        if not close(wv, g["volume"]):
            diffs.append("shot %d volume: timeline %s, project %s" % (i + 1, wv, g["volume"]))
        if fwd(w["src"]).lower() != g["src"].lower():
            diffs.append("shot %d file differs" % (i + 1))
    want_a = sorted(tl["audio"], key=lambda a: (a["at"], fwd(a["src"])))
    got_a = sorted(back["audio"], key=lambda a: (a["at"], a["src"]))
    if len(got_a) != len(want_a):
        diffs.append("audio pieces: %d in the project, %d in the timeline" % (len(got_a), len(want_a)))
    for i, (w, g) in enumerate(zip(want_a, got_a)):
        for k in ("at", "dur", "in", "volume"):
            if not close(w[k], g[k]):
                diffs.append("audio %d %s: timeline %s, project %s" % (i + 1, k, w[k], g[k]))
        if fwd(w["src"]).lower() != g["src"].lower():
            diffs.append("audio %d file differs" % (i + 1))
    okey = lambda o: (round(float(o["at"]), 4), round(float(o.get("x", 0.0)), 4), round(float(o.get("y", 0.0)), 4))
    want_o = sorted(tl.get("overlays") or [], key=okey)
    got_o = sorted(back.get("overlays") or [], key=okey)
    if len(got_o) != len(want_o):
        diffs.append("overlays: %d in the project, %d in the timeline" % (len(got_o), len(want_o)))
    for i, (w, g) in enumerate(zip(want_o, got_o)):
        for k in ("at", "dur", "scale", "rotation", "x", "y"):
            if not close(w.get(k, 1.0 if k == "scale" else 0.0), g[k]):
                diffs.append("overlay %d %s: timeline %s, project %s" % (i + 1, k, w.get(k), g[k]))
        if not close(w.get("fade_out", 0.0), g["fade_out"]):
            diffs.append("overlay %d fade_out: timeline %s, project %s" % (i + 1, w.get("fade_out"), g["fade_out"]))
        if fwd(w["src"]).lower() != g["src"].lower():
            diffs.append("overlay %d file differs" % (i + 1))
    want_b = sorted(tl.get("blurs") or [], key=lambda b: float(b["at"]))
    got_b = sorted(back.get("blurs") or [], key=lambda b: float(b["at"]))
    if len(got_b) != len(want_b):
        diffs.append("blur boxes: %d in the project, %d in the timeline" % (len(got_b), len(want_b)))
    for i, (w, g) in enumerate(zip(want_b, got_b)):
        for k in ("at", "dur"):
            if not close(w[k], g[k]):
                diffs.append("blur %d %s: timeline %s, project %s" % (i + 1, k, w[k], g[k]))
        if (w.get("shape") == "circle") != (g.get("shape") == "circle"):
            diffs.append("blur %d shape: timeline %s, project %s" % (i + 1, w.get("shape"), g.get("shape")))
        if not close(w.get("feather") or 0.0, g.get("feather") or 0.0):
            diffs.append("blur %d feather: timeline %s, project %s" % (i + 1, w.get("feather"), g.get("feather")))
        # The box compared at its start, its end and every keyframe of either side (CapCut keeps the centre, the
        # timeline the corner).
        ts = {0.0, float(w["dur"])} | {float(t) for src in (w, g) for pts in (src.get("keyframes") or {}).values()
                                         for t, _ in pts}
        for t in sorted(ts):
            a, c = box_at(w, t), box_at(g, t)
            if any(abs(p - q) > 1e-3 for p, q in zip(a, c)):
                diffs.append("blur %d box at %.3fs: timeline %s, project %s" % (
                    i + 1, t, [round(p, 3) for p in a], [round(q, 3) for q in c]))
                break
    want_w = (tl.get("captions") or {}).get("words") or []
    got_w = back["captions"]["words"]
    if len(got_w) != len(want_w):
        diffs.append("caption words: %d in the project, %d in the timeline" % (len(got_w), len(want_w)))
    for i, (w, g) in enumerate(zip(want_w, got_w)):
        if w["text"].strip().lower() != g["text"].lower():
            diffs.append("word %d text: %r vs %r" % (i + 1, w["text"], g["text"]))
        for k in ("start", "end"):
            if not close(w[k], g[k], 1e-3):  # CapCut keeps word times inside a caption in milliseconds
                diffs.append("word %d (%s) %s: timeline %s, project %s" % (i + 1, w["text"], k, w[k], g[k]))
    if not close(tl.get("duration", back["duration"]), back["duration"]):
        diffs.append("duration: timeline %s, project %s" % (tl.get("duration"), back["duration"]))
    return back, diffs


# ---------------------------------------------------------------------------------------------------------------
# Writing the project folder

def main_timeline_id(template_dir):
    pj = os.path.join(template_dir, "Timelines", "project.json")
    if os.path.isfile(pj):
        return load(pj).get("main_timeline_id")
    return None


def stray(template_dir):
    """What not to copy from the template: its media and the state that belongs to its own edit."""
    main_tid = main_timeline_id(template_dir)

    def ignore(dirpath, names):
        rel = Path(dirpath).resolve().relative_to(Path(template_dir).resolve()).as_posix()
        skip = set()
        if rel == ".":
            skip |= {n for n in names if n.startswith("crypto_key_store")}  # keys of the template's compound clips
            skip |= {"draft_cover.jpg"}
            # the template's own media copied into its folder (its photos, music, sounds): never carried over
            # (EDICAO-LUIZ, 2026-12-03: a test project for Luiz came out with another project's pictures and music)
            skip |= {n for n in names if n.lower() in ("audio", "video", "image", "images", "photo", "photos")
                     and os.path.isdir(os.path.join(dirpath, n))}
        if rel in ("subdraft", "Resources/combination"):  # the template's compound clips and their audio
            skip |= set(names)
        if rel == "Timelines":  # only the main timeline is rebuilt; any other timeline belongs to the template
            skip |= {n for n in names if os.path.isdir(os.path.join(dirpath, n)) and n != main_tid}
        if rel.startswith("Timelines/") and rel.count("/") == 1:
            skip |= {"attachment", "draft_cover.jpg"}  # "attachment/patch" holds a snapshot of the template's edit
        return skip
    return ignore


def make_cover(tl, out_path):
    ff = find_tool("ffmpeg", required=False)
    if not ff or not tl["video"]:
        return False
    v = sorted(tl["video"], key=lambda x: x["at"])[0]
    W, H = int(tl["canvas"]["width"]), int(tl["canvas"]["height"])
    t = float(v["in"]) + min(0.1, float(v["dur"]) / 2)
    r = subprocess.run([ff, "-v", "error", "-y", "-ss", "%.3f" % t, "-i", fwd(v["src"]), "-frames:v", "1", "-vf",
                        "scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2:black"
                        % (W, H, W, H), "-q:v", "3", str(out_path)], capture_output=True, text=True)
    return r.returncode == 0 and os.path.isfile(out_path)


def write_project(tl, d, files, template_dir, name, dest_parent, fold_fwd):
    """Builds the folder in a temporary place, then moves it to dest_parent/name. Returns the folder path."""
    now_s, now_us = int(time.time()), int(time.time() * 1e6)
    staging = tempfile.mkdtemp(prefix="capcut_writer_")
    proj = Path(staging) / name
    shutil.copytree(template_dir, proj, ignore=stray(template_dir))

    # Timelines/: give the copy its own ids (the template's own folder is never touched)
    tdir = proj / "Timelines"
    tl_folder = None
    if (tdir / "project.json").is_file():
        pj = json.loads((tdir / "project.json").read_text(encoding="utf-8"))
        old_tid = pj.get("main_timeline_id") or load(os.path.join(template_dir, "draft_content.json"))["id"]
        if (tdir / old_tid).is_dir():
            (tdir / old_tid).rename(tdir / d["id"])
        tl_folder = tdir / d["id"]
        tl_folder.mkdir(exist_ok=True)
        pj.update(id=cc_id(), main_timeline_id=d["id"], create_time=now_us, update_time=now_us)
        pj["timelines"] = [{"create_time": now_us, "id": d["id"], "is_marked_delete": False,
                            "name": "Timeline 01", "update_time": now_us}]
        for f in ("project.json", "project.json.bak"):
            write_text(tdir / f, dumps(pj))
    lay = proj / "timeline_layout.json"
    if lay.is_file():
        write_text(lay, dumps({"dockItems": [{"dockIndex": 0, "ratio": 1, "timelineIds": [d["id"]],
                                              "timelineNames": ["Timeline 01"]}], "layoutOrientation": 1}))

    # the edit itself, everywhere CapCut keeps a copy of it
    content = dumps(d)
    for folder in [proj] + ([tl_folder] if tl_folder else []):
        write_text(folder / "draft_content.json", content)
        for extra in ("draft_content.json.bak", "template-2.tmp"):
            if (folder / extra).exists():
                write_text(folder / extra, content)

    # per-edit bookkeeping, emptied
    for idmap in proj.rglob("attachment_id_mapping.json"):
        j = json.loads(idmap.read_text(encoding="utf-8"))
        j.setdefault("id_mapping", {})["mapping"] = []
        write_text(idmap, dumps(j))
    for scene in proj.rglob("attachment_action_scene.json"):
        write_text(scene, dumps({"action_scene": {"removed_segments": [], "segment_infos": []}}))
    if (proj / "key_value.json").exists():
        write_text(proj / "key_value.json", "{}")

    # the media library panel
    lib = []
    for p, info in files.items():
        ms = int(round(info["duration_us"] / 1000)) * 1000
        lib.append({"ai_group_type": "", "create_time": int(os.path.getctime(p)), "duration": ms, "enter_from": 0,
                    "extra_info": os.path.basename(p), "file_Path": p, "height": info["height"], "id": info["lib_id"],
                    "import_time": now_s, "import_time_ms": now_us, "item_source": 1, "material_color_tag": "",
                    "md5": "", "metetype": {"video": "video", "photo": "photo"}.get(info["kind"], "music"),
                    "roughcut_time_range": {"duration": ms, "start": 0},
                    "sub_time_range": {"duration": -1, "start": -1}, "type": 0, "width": info["width"]})
    vs_path = proj / "draft_virtual_store.json"
    if vs_path.is_file():
        vs = json.loads(vs_path.read_text(encoding="utf-8"))
        for g in vs.get("draft_virtual_store", []):
            if g.get("type") == 1:
                g["value"] = [{"child_id": e["id"], "parent_id": ""} for e in lib]
            elif g.get("type") == 2:
                g["value"] = []
        vs["draft_materials"] = []
        write_text(vs_path, dumps(vs))

    has_cover = make_cover(tl, proj / "draft_cover.jpg")
    if has_cover and tl_folder:
        shutil.copyfile(proj / "draft_cover.jpg", tl_folder / "draft_cover.jpg")

    meta = load(os.path.join(template_dir, "draft_meta_info.json"))
    draft_id = cc_id()
    size = sum(info["size"] for info in files.values())
    meta.update(draft_fold_path=fold_fwd, draft_id=draft_id, draft_name=name, draft_cover="draft_cover.jpg"
                if has_cover else "", draft_timeline_materials_size_=size, tm_draft_create=now_us,
                tm_draft_modified=now_us, tm_duration=d["duration"], draft_segment_extra_info=[],
                draft_materials_copied_info=[])
    for g in meta.get("draft_materials", []):
        g["value"] = lib if g.get("type") == 0 else []
    write_text(proj / "draft_meta_info.json", dumps(meta))

    st = proj / "draft_settings"
    if st.is_file():
        write_text(st, "[General]\r\ndraft_create_time=%d\r\ndraft_last_edit_time=%d\r\nreal_edit_seconds=0\r\n"
                       "real_edit_keys=0\r\ntimeline_use_close_gap=true\r\n" % (now_s, now_s))

    dest = Path(dest_parent) / name
    if dest.exists():
        shutil.rmtree(staging)
        sys.exit("%s already exists; nothing was written. Pick another --name." % dest)
    shutil.move(str(proj), str(dest))
    shutil.rmtree(staging, ignore_errors=True)
    return dest, {"draft_id": draft_id, "size": size, "now_us": now_us, "has_cover": has_cover}


LOCAL_ENTRY = {"draft_is_invisible": False, "draft_is_cloud_temp_draft": False, "cloud_draft_cover": False,
               "draft_cloud_last_action_download": False, "tm_draft_cloud_completed": "",
               "tm_draft_cloud_entry_id": 0, "tm_draft_cloud_parent_entry_id": 0, "tm_draft_cloud_space_id": -1,
               "tm_draft_cloud_user_id": 0}


def add_root_entry(template_name, name, fold_fwd, info, duration_us, any_entry=False):
    """Backs up root_meta_info.json, then adds exactly one entry (first in the list, newest first) and checks it.
    any_entry: when the template isn't listed there (a project from CapCut Space), copy the first entry's form."""
    path = os.path.join(ROOT, "root_meta_info.json")
    raw = open(path, "rb").read()
    text = raw.decode("utf-8")
    old = json.loads(text)
    store = old.get("all_draft_store") or []
    if any(e.get("draft_name") == name for e in store):
        sys.exit("root_meta_info.json already lists a project named %r; nothing was changed" % name)
    proto = next((e for e in store if os.path.basename(e.get("draft_fold_path", "").replace("\\", "/"))
                  == template_name), None)
    if proto is None and any_entry and store:
        # a visible local project's entry: copying a hidden cloud copy's form (draft_is_invisible, a cloud temp
        # draft) made CapCut 9.8 hide the new project (16 Nov: "nenhum está nem no capcut")
        local = [e for e in store if not e.get("draft_is_invisible") and not e.get("draft_is_cloud_temp_draft")
                 and str(e.get("tm_draft_cloud_entry_id") or 0) in ("0", "-1")]
        proto = (local or store)[0]
    if proto is None:
        sys.exit("the template %r is not listed in root_meta_info.json; nothing was changed" % template_name)
    backups = REPO / "private" / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    backup = backups / ("root_meta_info.%s.json" % datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, backup)

    e = copy.deepcopy(proto)
    e.update(draft_cover=fold_fwd + "\\draft_cover.jpg", draft_fold_path=fold_fwd, draft_id=info["draft_id"],
             draft_json_file=fold_fwd + "\\draft_content.json", draft_name=name,
             draft_timeline_materials_size=info["size"], tm_draft_create=info["now_us"],
             tm_draft_modified=info["now_us"], tm_duration=duration_us)
    e.update(LOCAL_ENTRY)                      # never a hidden cloud copy (16 Nov: CapCut 9.8 hid such entries)
    prefix ='{"all_draft_store":['
    if text.startswith(prefix):  # insert the entry as text, so not one other byte of the file changes
        rest = text[len(prefix):]
        new_text = prefix + dumps(e) + ("" if rest.startswith("]") else ",") + rest
    else:
        obj = json.loads(text)
        obj["all_draft_store"].insert(0, e)
        new_text = dumps(obj)
    new = json.loads(new_text)
    assert new["all_draft_store"][0] == e and new["all_draft_store"][1:] == store
    assert {k: v for k, v in new.items() if k != "all_draft_store"} == \
           {k: v for k, v in old.items() if k != "all_draft_store"}
    tmp = path + ".capcut_writer.tmp"
    with open(tmp, "wb") as f:
        f.write(new_text.encode("utf-8"))
    os.replace(tmp, path)
    # check the file on disk against the backup
    after = json.loads(open(path, "rb").read().decode("utf-8"))
    before = json.loads(open(backup, "rb").read().decode("utf-8"))
    ok = (after["all_draft_store"][1:] == before["all_draft_store"] and after["all_draft_store"][0]["draft_name"] == name
          and {k: v for k, v in after.items() if k != "all_draft_store"}
          == {k: v for k, v in before.items() if k != "all_draft_store"})
    return backup, ok


# ---------------------------------------------------------------------------------------------------------------

def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("timeline")
    ap.add_argument("--name", required=True, help="the new project's name (also its folder name)")
    ap.add_argument("--template", help="an existing CapCut project to copy the look from (default: the newest one "
                                       "with a video clip, a sound and a text)")
    ap.add_argument("--dry-run", action="store_true", help="build and check, write nothing")
    ap.add_argument("--verbose", action="store_true", help="list every round-trip difference (default: the first 8)")
    ap.add_argument("--out", help="write the project folder here instead of into CapCut's folder")
    ap.add_argument("--fps", type=float, help="project frame rate (default: the timeline's canvas fps)")
    ap.add_argument("--language", default="en-US", help="caption language tag (default en-US)")
    ap.add_argument("--caption-phrases", action="store_true",
                    help="caption blocks per phrase with word times inside, like CapCut's auto-captions")
    ap.add_argument("--captions", action="store_true",
                    help="also write the captions (off by default: CapCut shows the agent's captions glitched, T1, "
                         "and the owner generates his own; owner, review 4, 2026-10-05)")
    a = ap.parse_args()

    if any(c in a.name for c in '<>:"/\\|?*') or not a.name.strip():
        sys.exit("--name cannot contain any of <>:\"/\\|?*")
    tl = json.load(open(a.timeline, encoding="utf-8"))
    if not a.captions:  # the render keeps its captions; the CapCut project goes without (T1)
        tl = dict(tl, captions=dict(tl.get("captions") or {}, words=[]))
    if not a.template:
        template_dir = pick_template()
    else:
        template_dir = a.template if os.path.isdir(a.template) else os.path.join(ROOT, a.template)
    if not os.path.isfile(os.path.join(template_dir, "draft_content.json")):
        sys.exit("template not found: %s" % template_dir)
    fps = a.fps or float(tl["canvas"].get("fps", 30))

    d, files, problems = build(tl, template_dir, a.name, fps, a.language, a.caption_phrases)
    back, diffs = round_trip(tl, d)
    tracks = ", ".join("%s(%d)" % (t["type"], len(t["segments"])) for t in d["tracks"])
    print("project %r from template %s: %.3fs at %g fps, %dx%d" % (
        a.name, os.path.basename(template_dir.rstrip("\\/")), d["duration"] / S, fps,
        d["canvas_config"]["width"], d["canvas_config"]["height"]))
    print("tracks: " + tracks)
    print("media files: %d (%.1f MB)" % (len(files), sum(i["size"] for i in files.values()) / 1e6))
    for p in problems:
        print("PROBLEM: " + p)
    print("round trip (read back with capcut_reader/to_timeline.py): " +
          ("identical to the timeline" if not diffs else "%d differences" % len(diffs)))
    for x in diffs if a.verbose else diffs[:8]:
        print("  " + x)
    if len(diffs) > 8 and not a.verbose:
        print("  ... %d more (--verbose lists them all)" % (len(diffs) - 8))
    if problems:
        sys.exit("not written: fix the problems above first")
    if a.dry_run:
        print("dry run: nothing written")
        return

    if a.out:
        os.makedirs(a.out, exist_ok=True)
        fold = fwd(os.path.join(a.out, a.name))
        dest, info = write_project(tl, d, files, template_dir, a.name, a.out, fold)
        print("wrote %s (CapCut's folders untouched)" % dest)
        return

    if capcut_running():
        sys.exit("CapCut is open. Close it (all windows) and run this again; nothing was written.")
    root_meta = json.load(open(os.path.join(ROOT, "root_meta_info.json"), encoding="utf-8"))
    if os.path.exists(os.path.join(ROOT, a.name)) or any(
            e.get("draft_name") == a.name for e in root_meta.get("all_draft_store", [])):
        sys.exit("CapCut already has a project named %r; nothing was written. Pick another --name." % a.name)
    fold = (root_meta.get("root_path") or ROOT.replace("\\", "/")).rstrip("/") + "/" + a.name
    dest, info = write_project(tl, d, files, template_dir, a.name, ROOT, fold)
    print("wrote %s" % dest)
    if capcut_running():
        sys.exit("CapCut was opened while writing; root_meta_info.json was NOT changed. Close CapCut and add the "
                 "entry by running this again with another --name, or ask the agent.")
    backup, ok = add_root_entry(os.path.basename(template_dir.rstrip("\\/")), a.name, fold, info, d["duration"])
    print("root_meta_info.json: backup at %s; one entry added; %s" % (
        backup, "checked: the only difference is the new entry" if ok else "CHECK FAILED, restore the backup"))
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
