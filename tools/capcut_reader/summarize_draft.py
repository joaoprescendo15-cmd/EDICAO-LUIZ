#!/usr/bin/env python3
"""Read a CapCut project (João's, once it is in this computer's CapCut), so the agent can learn exactly how he edits.
Copied from COMENTARIO-SHORTS (2026-10-20), where it reads the owner's projects.

CapCut keeps each project as plain JSON in its drafts folder, <drafts>\\<project>\\draft_content.json, on the
computer itself: no CapCut account or sign-in is involved. The folder is found on each computer (2026-10-22, for
João's): the CAPCUT_DRAFTS environment variable if set, else the folder CapCut's own settings name
("currentCustomDraftPath" in User Data\\Config\\globalSetting), else CapCut's default,
%LOCALAPPDATA%\\CapCut\\User Data\\Projects\\com.lveditor.draft.

Usage:
  python summarize_draft.py --where             this computer's drafts folder, and whether its projects are readable
  python summarize_draft.py --list [N]          one line per project, newest first (default 16); projects downloaded
                                                from CapCut Space (in .cloud_cache_<id> folders) are marked "(Space)"
  python summarize_draft.py 0901                full breakdown of a project by name
  python summarize_draft.py path\\to\\draft_content.json

Read-only: it never writes to CapCut's folders.
"""

import glob
import json
import os
import sys

USER_DATA = os.path.join(os.environ.get("LOCALAPPDATA", ""), "CapCut", "User Data")


def capcut_setting(key):
    """A value from CapCut's own settings file (User Data/Config/globalSetting), or None."""
    try:
        with open(os.path.join(USER_DATA, "Config", "globalSetting"), encoding="utf-8", errors="replace") as f:
            for line in f:
                k, _, v = line.strip().partition("=")
                if k == key and v.strip():
                    return v.strip().replace("\\\\", "\\")
    except OSError:
        pass
    return None


def drafts_folder():
    for p in (os.environ.get("CAPCUT_DRAFTS"), capcut_setting("currentCustomDraftPath")):
        if p and os.path.isdir(p):
            return os.path.normpath(p)
    return os.path.join(USER_DATA, "Projects", "com.lveditor.draft")


ROOT = drafts_folder()
CACHE = capcut_setting("currentCachePath") or os.path.join(USER_DATA, "Cache")
S = 1e6  # CapCut times are in microseconds


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def materials_by_id(d):
    by_id = {}
    for kind, items in d["materials"].items():
        if isinstance(items, list):
            for m in items:
                if isinstance(m, dict) and "id" in m:
                    by_id[m["id"]] = (kind, m)
    return by_id


def project_files(root=None):
    """Every project's draft_content.json: the drafts folder's own, then those downloaded from CapCut Space, which
    CapCut keeps in hidden .cloud_cache_<user id> folders, each with its own root_meta_info.json (2026-10-23)."""
    root = root or ROOT
    return (glob.glob(os.path.join(root, "*", "draft_content.json"))
            + glob.glob(os.path.join(root, ".cloud_cache_*", "*", "draft_content.json")))


def find_project(name, root=None):
    """A project's draft_content.json by its folder name, in the drafts folder or a CapCut Space download."""
    for p in project_files(root):
        if os.path.basename(os.path.dirname(p)) == name:
            return p
    return None


def is_space(path):
    return os.path.basename(os.path.dirname(os.path.dirname(path))).startswith(".cloud_cache_")


def list_projects(n):
    paths = sorted(project_files(), key=os.path.getmtime, reverse=True)[:n]
    for p in paths:
        name = os.path.basename(os.path.dirname(p)) + (" (Space)" if is_space(p) else "")
        try:
            d = load(p)
        except Exception:
            print(name, "| unreadable")
            continue
        by_id = materials_by_id(d)
        video_tracks = [t for t in d["tracks"] if t["type"] == "video"]
        cuts = [round(s["target_timerange"]["start"] / S, 2) for t in video_tracks for s in t["segments"]]
        voice = sorted({m.get("name", "") for t in d["tracks"] if t["type"] == "audio"
                        for s in t["segments"] for k, m in [by_id.get(s["material_id"], ("", {}))]
                        if m.get("name", "").startswith("ElevenLabs")})
        text_segs = sum(len(t["segments"]) for t in d["tracks"] if t["type"] == "text")
        print(" | ".join([name, "%.2fs" % (d["duration"] / S), "shots=%d" % len(cuts), "captions=%d" % text_segs,
                          (voice[0][:75] if voice else "no ElevenLabs file"), str(cuts)]))


def where():
    """Prints the drafts folder and checks that CapCut keeps its projects there as plain JSON (newer versions of
    CapCut's Chinese edition encrypt them; then neither the reader nor the writer can work)."""
    print("drafts folder:", ROOT)
    if not os.path.isdir(ROOT):
        sys.exit("not found: is CapCut installed on this computer, and has it been opened once?")
    print("project list (root_meta_info.json):", "yes" if os.path.isfile(os.path.join(ROOT, "root_meta_info.json"))
          else "MISSING (open CapCut once, then close it)")
    paths = project_files()
    ok = 0
    for p in paths:
        try:
            load(p)
            ok += 1
        except Exception:
            pass
    print("projects: %d (%d from CapCut Space), readable as plain JSON: %d" % (len(paths), sum(map(is_space, paths)), ok))
    if paths and not ok:
        sys.exit("CapCut's projects here are not plain JSON (encrypted?): the CapCut tools cannot work with them")


def describe(d):
    print("duration: %.2fs | fps: %s | canvas: %s" % (d["duration"] / S, d.get("fps"), d.get("canvas_config")))
    mats = d["materials"]
    print("materials:", {k: len(v) for k, v in mats.items() if isinstance(v, list) and v})
    by_id = materials_by_id(d)
    for i, t in enumerate(d["tracks"]):
        segs = t["segments"]
        print("\nTRACK %d  type=%s  segments=%d" % (i, t["type"], len(segs)))
        for s in segs:
            tr = s["target_timerange"]
            sr = s.get("source_timerange") or {}
            kind, m = by_id.get(s["material_id"], ("?", {}))
            if kind == "videos":
                label = "%s %sx%s" % (os.path.basename(m.get("path", "")) or m.get("material_name"), m.get("width"), m.get("height"))
            elif kind == "audios":
                label = "%s (%s)" % (m.get("name"), m.get("type"))
            elif kind == "texts":
                try:
                    label = repr(json.loads(m["content"])["text"])
                except Exception:
                    label = "text"
            else:
                label = "%s %s" % (kind, m.get("name", ""))
            extra = []
            if s.get("speed") not in (None, 1.0):
                extra.append("speed=%s" % s["speed"])
            if s.get("volume") not in (None, 1.0):
                extra.append("vol=%.2f" % s["volume"])
            clip = s.get("clip") or {}
            sc, tf = clip.get("scale", {}), clip.get("transform", {})
            if (sc.get("x"), sc.get("y")) != (1.0, 1.0) or (tf.get("x"), tf.get("y")) != (0.0, 0.0):
                extra.append("scale=%.2f pos=(%.2f,%.2f)" % (sc.get("x", 1), tf.get("x", 0), tf.get("y", 0)))
            print("  %6.2f-%6.2f (%.2fs) src %.2f+%.2f  %s %s" % (
                tr["start"] / S, (tr["start"] + tr["duration"]) / S, tr["duration"] / S,
                (sr.get("start") or 0) / S, (sr.get("duration") or 0) / S, label[:110], " ".join(extra)))
    names = [m.get("name") for m in mats.get("text_templates", []) if isinstance(m, dict)]
    if names:
        print("\nsubtitle templates:", sorted(set(names)))


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return
    if args[0] == "--where":
        where()
        return
    if args[0] == "--list":
        list_projects(int(args[1]) if len(args) > 1 else 16)
        return
    path = args[0]
    if not os.path.isfile(path):
        path = find_project(path) or os.path.join(ROOT, path, "draft_content.json")
    describe(load(path))


if __name__ == "__main__":
    main()
