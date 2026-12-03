#!/usr/bin/env python3
"""Continue the person's own CapCut project: a copy of it with the agent's texts, pictures, sounds and zooms added,
every new piece cloned from one of HIS pieces, so it looks and edits like his (his texts stay CapCut texts he can
retype and resize). Made a tool on 2026-10-24 from João's job script (projects/2026-10-video-desenrolado/
build_capcut.py), which worked better for him than to_capcut.py (owner: "vamos transformar uma ferramenta para todos").
Also the way to "edit the agent's project he already corrected" (rules/7-capcut-project.md item 8): give that project.

His project is never changed: it is copied to a temporary folder, the copy is edited, and the result is written next
to it in CapCut's drafts folder as a new local project, with CapCut closed, through to_capcut.py's writer (project
list backed up first, one entry added). It works on projects downloaded from CapCut Space too (.cloud_cache_<id>).

  python continue_project.py "<his project>" plan.json --dry-run
  python continue_project.py "<his project>" plan.json [--name "<new name>"] [--keep-until 42]

<his project>: a project name (summarize_draft.py --list) or its folder. plan.json, times in seconds on his timeline:
  "texts":  [{"t": "WORDS", "a": 42.58, "b": 42.86, "pos": "top"|"center", "y": opt, "scale": opt}]
  "images": [{"a": 47.3, "b": 48.2, "left": "file.jpg", "right": "file.jpg", "center": "file.jpg", "y": opt,
              "full": opt (fill the frame), "src_in": opt (a .mov/.mp4 of his: where in it to start; muted)}]
  "sfx":    [{"kind": "click", "at": 47.34, "vol": 0.11}]
  "zooms":  [{"shot": 16, "to": 1.05}]           shot = the clip's number on his main track, from 0;
            optional "from" (start scale, default 1.0), "x"/"y" (the clip's position, kept through the zoom)
  "sounds": {"click": {"like": "<one of his sound files>"}, "clap": {"file": "<a sound file>"}}   (or --sounds)
How each new piece looks comes from his project unless an option sets it: the text he styled (--text-like, default
his last text), its height on screen (--top-y) and size (--text-size); the picture he placed (--image-like, default
his first picture over the video), its place (--image-x, --image-y) and the box it fits in (--image-size).
Standard library only, plus ffprobe on the PATH; Pillow if installed (picture sizes; else ffprobe).
"""
import argparse
import copy
import json
import os
import shutil
import sys
import tempfile
import uuid
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import to_capcut as W  # noqa: E402
from summarize_draft import ROOT, find_project  # noqa: E402

S = 1_000_000
PLACEHOLDER = "##_draftpath_placeholder"


def nid():
    return str(uuid.uuid4()).upper()


def us(t):
    return int(round(t * S))


def pair(text, n):
    v = [float(x) for x in text.split(",")]
    if len(v) != n:
        raise argparse.ArgumentTypeError("expected %d numbers separated by commas" % n)
    return v


def picture_size(path):
    try:
        from PIL import Image
        return Image.open(path).size
    except ImportError:
        info = W.probe(str(path))
        return info["width"], info["height"]


class Draft:
    """The copy of his project being edited: its materials by id, and where new files go."""

    def __init__(self, folder, final_folder):
        self.folder, self.final_folder = Path(folder), Path(final_folder)
        self.d = json.loads((self.folder / "draft_content.json").read_text(encoding="utf-8"))
        self.mats = {}
        for kind, items in self.d["materials"].items():
            if isinstance(items, list):
                for m in items:
                    if isinstance(m, dict) and "id" in m:
                        self.mats[m["id"]] = (kind, m)
        self.placeholder = next((m["path"].split("_##/", 1)[0] + "_##" for m in self.d["materials"]["videos"]
                                 if m.get("path", "").startswith(PLACEHOLDER)), None)

    def tracks(self, kind):
        return [t for t in self.d["tracks"] if t["type"] == kind]

    def mat(self, seg):
        return self.mats.get(seg["material_id"], ("", {}))[1]

    def clone(self, seg):
        """A copy of a segment with its own material and refs (new ids), not yet on a track."""
        s = copy.deepcopy(seg)
        s["id"] = nid()
        kind, m = self.mats[seg["material_id"]]
        m2 = copy.deepcopy(m)
        m2["id"] = nid()
        self.d["materials"][kind].append(m2)
        self.mats[m2["id"]] = (kind, m2)
        s["material_id"] = m2["id"]
        refs = []
        for r in seg.get("extra_material_refs") or []:
            k, rm = self.mats[r]
            rm2 = copy.deepcopy(rm)
            rm2["id"] = nid()
            self.d["materials"][k].append(rm2)
            self.mats[rm2["id"]] = (k, rm2)
            refs.append(rm2["id"])
        s["extra_material_refs"] = refs
        return s, m2

    def add_file(self, src, sub):
        """Copy a file into the project's video/ or audio/ folder; its path as his materials write it."""
        dst_dir = self.folder / sub
        dst_dir.mkdir(exist_ok=True)
        dst = dst_dir / ("agent_" + Path(src).name)
        if not dst.exists():
            shutil.copyfile(src, dst)
        if self.placeholder:
            return "%s/%s/%s" % (self.placeholder, sub, dst.name), dst
        return (self.final_folder / sub / dst.name).as_posix(), dst

    def local_path(self, path):
        """Where a material's file is now (in the copy, or wherever his project points)."""
        if path.startswith(PLACEHOLDER):
            return str(self.folder / path.split("_##/", 1)[1])
        p = Path(path)
        try:
            return str(self.folder / p.relative_to(self.final_folder))
        except ValueError:
            return path


def lanes_for(new, existing_tracks, kind, flag=None, model_track=None):
    """Put each new segment on the first track of `kind` where it doesn't overlap (making tracks as needed).
    Only his shown, unlocked tracks (attribute 0) take new pieces; a new track never copies his hidden flag."""
    of_kind = [t for t in existing_tracks if t["type"] == kind]
    model = next((t for t in of_kind if flag is None or t.get("flag") == flag), of_kind[-1] if of_kind else model_track)
    tracks = [t for t in of_kind if not t.get("attribute") and (flag is None or t.get("flag") == flag)]
    if not tracks:
        tracks = [t for t in of_kind if not t.get("attribute")][-1:]
    for s in sorted(new, key=lambda x: x["target_timerange"]["start"]):
        s["track_attribute"] = 0
        a = s["target_timerange"]["start"]
        b = a + s["target_timerange"]["duration"]
        for t in tracks:
            if all(b <= x["target_timerange"]["start"] or a >= x["target_timerange"]["start"] +
                   x["target_timerange"]["duration"] for x in t["segments"]):
                t["segments"].append(s)
                break
        else:
            t = {k: copy.deepcopy(v) for k, v in (tracks[0] if tracks else model).items() if k != "segments"}
            t.update(id=nid(), segments=[s], attribute=0)
            existing_tracks.append(t)
            tracks.append(t)
    for t in tracks:
        t["segments"].sort(key=lambda x: x["target_timerange"]["start"])


def borrow(D, donor, seg):
    """One of the donor project's pieces made clonable in D (--style-from: his project has no text, picture or sound
    yet): its material and refs are known to D (not added to D's lists: D.clone adds the copies), and a file inside the
    donor's folder is copied into D's."""
    for mid in [seg["material_id"]] + list(seg.get("extra_material_refs") or []):
        if mid in D.mats:
            continue
        k, m = donor.mats[mid]
        m = copy.deepcopy(m)
        path = m.get("path") or ""
        if path.startswith(PLACEHOLDER) and os.path.isfile(donor.local_path(path)):
            m["path"], _ = D.add_file(donor.local_path(path), "audio" if k == "audios" else "video")
        D.mats[mid] = (k, m)
    return seg


def edit_main(D, main, plan, models, problems):
    """Changes to his cut, before anything is added (plan times are already on the edited timeline):
    "cuts": [{"a": s, "b": s}] removes that stretch of the main track (a silence) and pulls the rest in;
    "bridges": [{"at": s, "d": s}] at the cut `at`, the next clip's first `d` seconds go on an overlay below the frame
    over the end of the clip before (only its sound is heard: rules/3-cut.md #4) and the rest is pulled in by `d`
    (a J-cut: the next clip's voice starts under the last frames of the one before);
    "inserts": [{"at": s, "file": path, "dur": s, "src_in": s}] at the cut `at`, a clip of that file (his b-roll) goes
    INTO his main track with its own sound ("volume", default 1), `dur` long, and the rest is pushed out by `dur` (João 2026-11-03: the b-roll is part of
    the edit, not over his voice).
    All in his-cut times, applied from the end so the earlier ones stay put."""
    def shift_after(t, d):
        for tr in D.d["tracks"]:
            for x in tr["segments"]:
                if x["target_timerange"]["start"] >= t - 1000:
                    x["target_timerange"]["start"] -= d
        D.d["duration"] -= d
    ops = [("cut", c["a"], c["b"]) for c in plan.get("cuts", [])] +           [("bridge", b["at"], b["d"]) for b in plan.get("bridges", [])] + \
        [("insert", i["at"], i) for i in plan.get("inserts", [])]
    for kind, x, y in sorted(ops, key=lambda o: -o[1]):
        segs = main["segments"]
        if kind == "cut":
            a, b = us(x), us(y)
            k = next((i for i, s in enumerate(segs) if s["target_timerange"]["start"] <= a <
                      s["target_timerange"]["start"] + s["target_timerange"]["duration"]), None)
            if k is None:
                problems.append("cut at %.2f: no clip there" % x)
                continue
            s = segs[k]
            s0 = s["target_timerange"]["start"]
            s1 = s0 + s["target_timerange"]["duration"]
            if b > s1 + 1000:
                problems.append("cut %.2f-%.2f crosses a clip's end" % (x, y))
                continue
            b = min(b, s1)
            tail = None
            if b < s1 - 1000:                       # the part after the cut: a copy of the clip
                tail, _ = D.clone(s)
                off = b - s0
                tail["source_timerange"] = {"start": s["source_timerange"]["start"] + off, "duration": s1 - b}
                tail["target_timerange"] = {"start": b, "duration": s1 - b}
            s["target_timerange"]["duration"] = a - s0
            s["source_timerange"]["duration"] = a - s0
            if a - s0 < 1000:
                segs.remove(s)
            shift_after(b, b - a)
            if tail:
                tail["target_timerange"]["start"] = a
                segs.insert(segs.index(s) + 1 if s in segs else k, tail)
        elif kind == "insert":
            c, dur = us(x), us(y["dur"])
            k = next((i for i, s in enumerate(segs) if abs(s["target_timerange"]["start"] - c) < 20000), None)
            src = Path(y["file"])
            if not k or not src.is_file():
                problems.append("insert at %.2f: %s" % (x, "no cut there" if not k else "file not found: %s" % src))
                continue
            c = segs[k]["target_timerange"]["start"]     # the cut exactly as his clip starts (no 3-ms gap)
            new, m = D.clone(segs[k])
            path, local = D.add_file(src, "video")
            info = W.probe(str(local))
            m.update(type="video", path=path, material_name=local.name, width=info["width"], height=info["height"],
                     duration=info["duration_us"], local_material_id="", media_path="", material_id="",
                     origin_material_id="", unique_id="", local_id="")
            new["source_timerange"] = {"start": us(y.get("src_in", 0.0)), "duration": dur}
            new["target_timerange"] = {"start": c, "duration": dur}
            new["volume"] = new["last_nonzero_volume"] = float(y.get("volume", 1.0))   # its own sound (M1)
            new["common_keyframes"] = []
            new.setdefault("clip", {})["scale"] = {"x": 1.0, "y": 1.0}
            new["clip"]["transform"] = {"x": 0.0, "y": 0.0}
            shift_after(c, -dur)
            segs.insert(k, new)
        else:
            c, d = us(x), us(y)
            k = next((i for i, s in enumerate(segs) if abs(s["target_timerange"]["start"] - c) < 20000), None)
            if not k:
                problems.append("bridge at %.2f: no cut there" % x)
                continue
            nxt = segs[k]
            c = nxt["target_timerange"]["start"]          # the cut exactly as his clip starts (no 3-ms gap)
            ov, _ = D.clone(nxt)
            ov["source_timerange"] = {"start": nxt["source_timerange"]["start"], "duration": d}
            ov["target_timerange"] = {"start": c - d, "duration": d}
            ov.setdefault("clip", {})["transform"] = {"x": 0.0, "y": -3.0}    # below the frame: only its sound
            ov["common_keyframes"] = []
            nxt["source_timerange"]["start"] += d
            nxt["source_timerange"]["duration"] -= d
            nxt["target_timerange"]["duration"] -= d
            shift_after(c + 1, d)
            nxt["target_timerange"]["start"] = c
            # on a track at once, so the earlier cuts and bridges move it too (it sat 0.2-0.5 s off before: the
            # voice "travadinhas" of COMO APRENDER v2/definitivo, 2026-10-27)
            lanes_for([ov], D.d["tracks"], "video", flag=2, model_track=models.get("video"))


def box_of(seg, mat, W_, H_):
    """The share of the frame's height and width a placed picture covers (CapCut scales after fitting it in)."""
    w0, h0 = mat.get("width") or W_, mat.get("height") or H_
    fit = min(W_ / w0, H_ / h0)
    sc = (seg.get("clip") or {}).get("scale", {}).get("x", 1.0)
    return h0 * fit * sc / H_, w0 * fit * sc / W_


def build(D, plan, o):
    """Adds the plan's pieces to the copy D. Returns (problems, counts)."""
    d = D.d
    W_, H_ = d["canvas_config"]["width"], d["canvas_config"]["height"]
    fps = float(d.get("fps") or 30.0)
    frame = int(round(S / fps))
    problems = []
    keep = o.keep_until

    # what to clone: his text, his picture over the video, his sounds, his zoom
    def words(s):          # a plain CapCut text's words; None for a caption template (it can't be cloned this way)
        if D.mats.get(s["material_id"], ("",))[0] != "texts":
            return None
        try:
            return json.loads(D.mat(s).get("content") or "{}").get("text", "")
        except ValueError:
            return None
    texts_his = [s for t in D.tracks("text") for s in t["segments"] if words(s) is not None]
    text_proto = None
    if o.text_like:
        text_proto = next((s for s in texts_his if words(s).strip().lower() == o.text_like.lower()), None)
    elif texts_his:
        first_track = next(t for t in D.tracks("text") if any(words(s) is not None for s in t["segments"]))
        text_proto = [s for s in first_track["segments"] if words(s) is not None][-1]
    over = [(t, s) for t in D.tracks("video")[1:] for s in t["segments"] if D.mat(s).get("type") == "photo"]
    img_track, img_proto = next(((t, s) for t, s in over if not o.image_like or o.image_like in (
        os.path.basename(D.mat(s).get("path", "")), D.mat(s).get("material_name"))), (None, None))
    by_file = {}
    for t in D.tracks("audio"):
        for s in t["segments"]:
            by_file.setdefault(os.path.basename(D.mat(s).get("path", "")), s)
    main = D.tracks("video")[0]
    kf_proto = next((s for s in main["segments"] if s.get("common_keyframes")), None)
    donor = getattr(o, "donor", None)
    models = {}
    if donor:
        dtexts = [s for t in donor.tracks("text") for s in t["segments"]
                  if donor.mats.get(s["material_id"], ("",))[0] == "texts"]
        if text_proto is None and dtexts:
            text_proto = borrow(D, donor, next((s for s in dtexts if o.text_like and o.text_like.lower() in
                                                (donor.mat(s).get("content") or "").lower()), dtexts[-1]))
            models["text"] = next(t for t in donor.tracks("text") if t["segments"])
        if img_proto is None:
            dover = [(t, s) for t in donor.tracks("video")[1:] for s in t["segments"]
                     if donor.mat(s).get("type") == "photo"]
            if dover:
                img_track, img_proto = dover[0]
                borrow(D, donor, img_proto)
                models["video"] = img_track
        for t in donor.tracks("audio"):
            models.setdefault("audio", t)
            for s in t["segments"]:
                f = os.path.basename(donor.mat(s).get("path", ""))
                if f not in by_file:
                    by_file[f] = borrow(D, donor, s)
        if kf_proto is None:
            kf_proto = next((s for s in donor.tracks("video")[0]["segments"] if s.get("common_keyframes")), None)
    sounds_map = dict(plan.get("sounds") or {})
    sounds_map.update(o.sounds_map)

    edit_main(D, main, plan, models, problems)
    texts, images, sounds = [], [], []
    if plan.get("texts") and text_proto is None:
        problems.append("no plain text of his to copy (caption templates can't be; --text-like %r)" % o.text_like)
    for t in plan.get("texts", []) if text_proto else []:
        if t["a"] < keep - 0.01:
            problems.append("text %r starts in his part (%.2f)" % (t["t"], t["a"]))
        s, m = D.clone(text_proto)
        c = json.loads(m["content"])
        c["text"] = t["t"]
        for st in c.get("styles", []):
            st["range"] = [0, len(t["t"])]
        m["content"] = json.dumps(c, ensure_ascii=False, separators=(",", ":"))
        sc = t.get("scale")
        if sc is None and o.text_size:
            lo, hi, k = o.text_size
            sc = round(max(lo, min(hi, k / max(len(t["t"]), 1))), 4)
        if t.get("size"):                  # his CapCut font size (rules T8: by the text's letters)
            for st in c.get("styles", []):
                st["size"] = t["size"]
            m["font_size"] = float(t["size"])
            m["content"] = json.dumps(c, ensure_ascii=False, separators=(",", ":"))
        clip = s.setdefault("clip", {})
        if sc is not None:
            clip["scale"] = {"x": sc, "y": sc}
        top = o.top_y if o.top_y is not None else (text_proto.get("clip") or {}).get("transform", {}).get("y", 0.0)
        y = t.get("y", 0.0 if t.get("pos") == "center" else top)
        s["target_timerange"] = {"start": us(t["a"]), "duration": us(t["b"]) - us(t["a"])}
        clip["transform"] = {"x": 0.0, "y": y}
        texts.append(s)

    if plan.get("images") and img_proto is None:
        problems.append("no picture of his over the video to copy (--image-like %r)" % o.image_like)
    if img_proto:
        box_h, box_w = o.image_size or box_of(img_proto, D.mat(img_proto), W_, H_)
        place = (img_proto.get("clip") or {}).get("transform", {})
        side_x = o.image_x if o.image_x is not None else abs(place.get("x", 0.0))
        img_y = o.image_y if o.image_y is not None else place.get("y", 0.0)
    for im in plan.get("images", []) if img_proto else []:
        if im["a"] < keep - 0.01:
            problems.append("picture at %.2f starts in his part" % im["a"])
        for side, x in (("left", -side_x), ("right", side_x), ("center", 0.0)):
            if not im.get(side):
                continue
            src = Path(o.images) / im[side]
            if not src.is_file():
                problems.append("picture not found: %s" % src)
                continue
            path, local = D.add_file(src, "video")
            s, m = D.clone(img_proto)
            moving = local.suffix.lower() in (".mov", ".mp4", ".m4v")
            if moving:                      # a clip of his (B-roll): its own frames, muted
                info = W.probe(str(local))
                w0, h0 = info["width"], info["height"]
                m.update(type="video", duration=info["duration_us"])
                s["volume"] = s["last_nonzero_volume"] = 0.0
            else:
                w0, h0 = picture_size(local)
            fit = min(W_ / w0, H_ / h0)
            if im.get("full"):              # the whole frame (his "tela inteira", David Epstein's photo):
                # a clip fills it; a photo shows whole, never cropped ("rosto centralizado, não cortado")
                sc = round(max(W_ / (w0 * fit), H_ / (h0 * fit)), 4) if moving or im.get("fill") else 1.0
            else:
                sc = round(min(box_h * H_ / (h0 * fit), box_w * W_ / (w0 * fit)), 4)
            m.update(path=path, material_name=local.name, width=w0, height=h0, local_material_id="",
                     media_path="", material_id="", origin_material_id="", unique_id="", local_id="")
            s["target_timerange"] = {"start": us(im["a"]), "duration": us(im["b"]) - us(im["a"])}
            s["source_timerange"] = {"start": us(im.get("src_in", 0.0)) if moving else 0,
                                     "duration": us(im["b"]) - us(im["a"])}
            s.setdefault("clip", {})["scale"] = {"x": sc, "y": sc}
            s["clip"]["transform"] = {"x": x, "y": 0.0 if im.get("full") else im.get("y", img_y)}
            images.append(s)

    for fx in plan.get("sfx", []):
        if fx["at"] < keep - 0.01:
            problems.append("sound %s at %.2f starts in his part" % (fx.get("kind"), fx["at"]))
        how = {k: fx[k] for k in ("like", "file") if k in fx} or sounds_map.get(fx.get("kind"), {})
        if how.get("like"):
            proto = by_file.get(how["like"])
            if proto is None:
                problems.append("sound %r: his project has no %s" % (fx.get("kind"), how["like"]))
                continue
            s, m = D.clone(proto)
            dur = s["target_timerange"]["duration"]
        elif how.get("file"):
            base = by_file.get((sounds_map.get("_base") or {}).get("like", "")) or next(iter(by_file.values()), None)
            src = Path(how["file"])
            if base is None or not src.is_file():
                problems.append("sound %r: %s" % (fx.get("kind"), "no sound of his to copy" if base is None
                                                  else "file not found: %s" % src))
                continue
            s, m = D.clone(base)
            path, local = D.add_file(src, "audio")
            if local.suffix.lower() == ".wav":
                with wave.open(str(local)) as w:
                    dur = us(w.getnframes() / w.getframerate())
            else:
                dur = W.probe(str(local))["duration_us"]
            m.update(path=path, name=local.stem, duration=dur, local_material_id="", music_id="",
                     source_platform=0, type="extract_music")
        else:
            problems.append("sound %r: say which of his sounds it copies ('like') or which file ('file')"
                            % fx.get("kind"))
            continue
        s["target_timerange"] = {"start": us(fx["at"]), "duration": dur}
        s["source_timerange"] = {"start": 0, "duration": dur}
        if "vol" in fx:
            s["volume"] = s["last_nonzero_volume"] = fx["vol"]
        sounds.append(s)

    # zooms: his keyframes, from 1.0 one frame after the clip's start to `to` one frame before its end
    if plan.get("zooms") and kf_proto is None:
        problems.append("no zoom of his to copy (no clip on his main track has keyframes)")
    for z in plan.get("zooms", []) if kf_proto else []:
        if "at" in z:                       # by time: the clip under that moment
            z["shot"] = next((k for k, x in enumerate(main["segments"]) if x["target_timerange"]["start"] <= us(z["at"])
                              < x["target_timerange"]["start"] + x["target_timerange"]["duration"]), len(main["segments"]))
        if z["shot"] >= len(main["segments"]):
            problems.append("zoom on shot %d: his main track has %d" % (z["shot"], len(main["segments"])))
            continue
        seg = main["segments"][z["shot"]]
        if seg["target_timerange"]["start"] < us(keep) - 1000:
            problems.append("zoom on shot %d, in his part" % z["shot"])
            continue
        a = seg["source_timerange"]["start"] + frame
        b = seg["source_timerange"]["start"] + seg["source_timerange"]["duration"] - frame
        kfs = copy.deepcopy(kf_proto["common_keyframes"])
        for k in kfs:
            k["id"] = nid()
            pts = k["keyframe_list"]
            for i, p in enumerate(pts):
                p["id"] = nid()
                p["time_offset"] = a if i == 0 else b
                if k["property_type"] in ("KFTypeScaleX", "KFTypeScaleY"):
                    p["values"] = [z.get("from", 1.0) if i == 0 else z["to"]]   # "from": a clip already scaled
                elif k["property_type"] == "KFTypePositionY" and "y" in z:
                    p["values"] = [z["y"]]                                       # keep the clip's own height
                elif k["property_type"] == "KFTypePositionX" and "x" in z:
                    p["values"] = [z["x"]]
        seg["common_keyframes"] = kfs
        seg.setdefault("clip", {})["scale"] = {"x": z["to"], "y": z["to"]}

    for s in texts + images + sounds:
        if s["target_timerange"]["start"] + s["target_timerange"]["duration"] > d["duration"]:
            problems.append("ends after the video: %.2f" % (s["target_timerange"]["start"] / S))
    lanes_for(texts, d["tracks"], "text", model_track=models.get("text"))
    lanes_for(images, d["tracks"], "video", flag=(img_track or {}).get("flag"), model_track=models.get("video"))
    lanes_for(sounds, d["tracks"], "audio", model_track=models.get("audio"))
    # texts always in front of the pictures ("nunca as imagens vão sobrepor o texto"): text tracks after the video ones
    d["tracks"] = [t for t in d["tracks"] if t["type"] != "text"] + [t for t in d["tracks"] if t["type"] == "text"]
    d["id"] = nid()
    return problems, {"texts": len(texts), "pictures": len(images), "sounds": len(sounds),
                      "zooms": len(plan.get("zooms", [])) if kf_proto else 0}


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Continue the person's own CapCut project with the agent's plan.")
    ap.add_argument("project", help="his project: its name (summarize_draft.py --list) or its folder")
    ap.add_argument("plan", help="plan.json (texts, images, sfx, zooms, sounds)")
    ap.add_argument("--name", help='the new project\'s name (default "<his name> agent")')
    ap.add_argument("--keep-until", type=float, default=0.0, help="seconds of his edit nothing new may start in")
    ap.add_argument("--text-like", help="copy the look of his text with these words (default: his last text)")
    ap.add_argument("--top-y", type=float, help='height of "top" texts (default: the copied text\'s)')
    ap.add_argument("--text-size", type=lambda v: pair(v, 3), metavar="MIN,MAX,K",
                    help="size by length: K / letters, kept between MIN and MAX (default: the copied text's size)")
    ap.add_argument("--image-like", help="copy his picture with this file name (default: his first one)")
    ap.add_argument("--image-x", type=float, help="side pictures' distance from the centre (default: his)")
    ap.add_argument("--image-y", type=float, help="pictures' height on screen (default: his)")
    ap.add_argument("--image-size", type=lambda v: pair(v, 2), metavar="H,W",
                    help="the box a picture fits in, as shares of the frame (default: the copied picture's box)")
    ap.add_argument("--images", default=".", help="folder the plan's picture names are in")
    ap.add_argument("--sounds", help='JSON file: {"kind": {"like": "<his file>"} or {"file": "<path>"}}')
    ap.add_argument("--style-from", help="another project of his whose text, picture, sound and zoom are copied when "
                    "this one has none yet (a fresh cut)")
    ap.add_argument("--footage", help="a folder of his footage converted (<name>.mp4 for each <name>.mov, e.g. the light "
                    "of rules L1): his clips point there and the original files are not copied")
    ap.add_argument("--dry-run", action="store_true", help="build and check it; write nothing")
    o = ap.parse_args(argv)
    o.sounds_map = json.loads(Path(o.sounds).read_text(encoding="utf-8")) if o.sounds else {}

    src = o.project if os.path.isdir(o.project) else os.path.dirname(find_project(o.project) or "")
    if not src or not os.path.isfile(os.path.join(src, "draft_content.json")):
        sys.exit("project not found: %s (see summarize_draft.py --list)" % o.project)
    his_name = os.path.basename(os.path.normpath(src))
    name = o.name or his_name + " agent"
    plan = json.loads(Path(o.plan).read_text(encoding="utf-8"))
    dest_parent = W.ROOT
    final = Path(dest_parent) / name
    staging_root = Path(tempfile.mkdtemp(prefix="cc_cont_"))  # short: Windows' 260-letter path limit
    staging = staging_root / "p"
    try:
        conv = {}
        if o.footage:
            conv = {f.stem: f for f in Path(o.footage).glob("*.mp4")}
        skip = (lambda d_, names: [n for n in names if n.lower().endswith(".mov") and Path(n).stem in conv])
        shutil.copytree(src, staging, ignore=skip if conv else None)   # work on a copy: his folder is only read
        D = Draft(staging, final)
        n_conv = 0
        for m in D.d["materials"]["videos"]:
            stem = Path(m.get("path", "")).stem
            if m.get("type") == "video" and stem in conv:
                m["path"] = conv[stem].as_posix()
                m["material_name"] = conv[stem].name
                info = W.probe(str(conv[stem]))
                m["width"], m["height"] = info["width"], info["height"]
                n_conv += 1
        if conv:
            print("footage: %d clips point to %s" % (n_conv, o.footage))
        o.donor = None
        if o.style_from:
            dsrc = o.style_from if os.path.isdir(o.style_from) else os.path.dirname(find_project(o.style_from) or "")
            if not dsrc:
                sys.exit("--style-from project not found: %s" % o.style_from)
            o.donor = Draft(dsrc, dsrc)
        problems, n = build(D, plan, o)
        print("from %r: texts %d, pictures %d, sounds %d, zooms %d" % (his_name, n["texts"], n["pictures"],
                                                                      n["sounds"], n["zooms"]))
        for p in problems:
            print("PROBLEM:", p)
        if o.dry_run or problems:
            print("dry run: nothing written" if o.dry_run else "not written: fix the problems")
            return 1 if problems else 0
        if W.capcut_running():
            sys.exit("CapCut is open: close it completely, then run again. Nothing was written.")
        if final.exists():
            sys.exit("%s already exists; nothing was written. Pick another --name." % final)
        files = {}
        for kind in ("videos", "audios"):
            for m in D.d["materials"][kind]:
                p = W.fwd(D.local_path(m.get("path", "")))
                if p not in files and os.path.isfile(p):
                    info = W.probe(p)
                    info["lib_id"] = W.lib_id()
                    files[p] = info
        first = D.d["tracks"][0]["segments"][0]
        tl = {"canvas": {"width": D.d["canvas_config"]["width"], "height": D.d["canvas_config"]["height"]},
              "video": [{"src": D.local_path(D.mat(first)["path"]), "in": first["source_timerange"]["start"] / S,
                         "dur": 1.0, "at": 0.0}]}
        fold_fwd = final.as_posix()
        dest, info = W.write_project(tl, D.d, files, str(staging), name, dest_parent, fold_fwd)
        # the copy is a local project, not his cloud draft: no cloud ids, visible, its own root path
        meta_p = Path(dest) / "draft_meta_info.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        meta.update(cloud_draft_sync=False, cloud_draft_cover=False, draft_is_cloud_temp_draft=False,
                    draft_is_invisible=False, draft_root_path=Path(dest_parent).as_posix(), tm_draft_cloud_completed=0,
                    tm_draft_cloud_entry_id=-1, tm_draft_cloud_modified=0, tm_draft_cloud_parent_entry_id=-1,
                    tm_draft_cloud_space_id=-1, tm_draft_cloud_user_id=-1, cloud_package_completed_time="")
        W.write_text(meta_p, W.dumps(meta))
        backup, ok = W.add_root_entry(his_name, name, fold_fwd, info, D.d["duration"], any_entry=True)
        # every sound a plain imported file (rules/7-capcut-project.md 9): no "Extrair áudio" Pro at export
        p_ = Path(dest) / "draft_content.json"
        dd = json.loads(p_.read_text(encoding="utf-8"))
        for m in dd["materials"]["audios"]:
            path = m.get("path", "")
            local = Path(dest) / path.split("_##/", 1)[1] if "_##/" in path else Path(path)
            if local.exists():
                m.update(type="extract_music", category_name="local", path=local.as_posix(), effect_id="",
                         category_id="", resource_id="", third_resource_id="", source_platform=0,
                         music_id=str(uuid.uuid4()), local_material_id=str(uuid.uuid4()), unique_id=uuid.uuid4().hex)
        txt = json.dumps(dd, ensure_ascii=False, separators=(",", ":"))
        for t_ in [p_] + list(Path(dest).glob("Timelines/*/draft_content.json")):
            t_.write_text(txt, encoding="utf-8")
        back = json.loads((Path(dest) / "draft_content.json").read_text(encoding="utf-8"))
        ok = ok and len(back["tracks"]) == len(D.d["tracks"])
        print("wrote", dest, "| project list backup", backup, "| check", "ok" if ok else "FAILED")
        return 0 if ok else 1
    finally:
        shutil.rmtree(staging_root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
