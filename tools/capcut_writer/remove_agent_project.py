"""Remove one of the AGENT's own CapCut projects (a name ending in "agent" or "agent vN"), so CapCut keeps one project
per video (owner, 2026-10-06: "there seems to be like two folders with the Balenciaga video ... leave just one").

  python tools/capcut_writer/remove_agent_project.py "balenciaga ENG agent"

Only while CapCut is closed. Backs up root_meta_info.json to private/backups/ first, removes exactly that one entry
(checked: nothing else in the file changes), and sends the project's folder to the Windows Recycle Bin (recoverable),
never a hard delete. The owner's own projects are never touched: a name without "agent" is refused.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from to_capcut import ROOT, REPO, capcut_running, dumps  # noqa: E402


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    name = sys.argv[1]
    if not re.search(r"\bagent( v\d+)?$", name):
        sys.exit("refused: %r is not one of the agent's projects (its name must end in 'agent' or 'agent vN')" % name)
    if capcut_running():
        sys.exit("CapCut is open: close it first; nothing was changed")
    path = os.path.join(ROOT, "root_meta_info.json")
    text = open(path, "rb").read().decode("utf-8")
    old = json.loads(text)
    store = old.get("all_draft_store") or []
    keep = [e for e in store if e.get("draft_name") != name]
    if len(keep) != len(store) - 1:
        sys.exit("root_meta_info.json lists %d projects named %r (expected 1); nothing was changed"
                 % (len(store) - len(keep), name))
    folder = os.path.join(ROOT, name)
    backups = REPO / "private" / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    backup = backups / ("root_meta_info.%s.json" % datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, backup)
    new = dict(old, all_draft_store=keep)
    tmp = path + ".capcut_writer.tmp"
    with open(tmp, "wb") as f:
        f.write(dumps(new).encode("utf-8"))
    os.replace(tmp, path)
    after = json.loads(open(path, "rb").read().decode("utf-8"))
    assert after["all_draft_store"] == keep
    assert {k: v for k, v in after.items() if k != "all_draft_store"} == \
           {k: v for k, v in old.items() if k != "all_draft_store"}
    if os.path.isdir(folder):
        ps = ("Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory("
              "'%s', 'OnlyErrorDialogs', 'SendToRecycleBin')" % folder.replace("'", "''"))
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
        if r.returncode != 0 or os.path.isdir(folder):
            sys.exit("the list entry was removed (backup %s) but the folder could not go to the Recycle Bin: %s"
                     % (backup, r.stderr.strip()[:300]))
    print("removed %r from CapCut's list (backup %s); its folder is in the Recycle Bin" % (name, backup))


if __name__ == "__main__":
    main()
