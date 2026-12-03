#!/usr/bin/env python3
"""Takes turns on this computer's heavy parts: one processor job and one graphics-card job at a time, across every
repository; plus one-at-a-time locks for other shared things (the owner's browser).

    python tools/run_locked.py cpu -- <command> [args...]       a processor job: wait for the processor's turn, run
    python tools/run_locked.py gpu -- <command> [args...]       a graphics-card job (transcription, AI models)
    python tools/run_locked.py cpu+gpu -- <command> [args...]   a job that loads both (NVENC encoding, Remotion)
    python tools/run_locked.py heavy -- <command> [args...]     the part from tools/heavy_steps.json (default cpu)
    python tools/run_locked.py cpu --acquire [--holder "CapCut export"]   hold a turn around an app's export...
    python tools/run_locked.py cpu --release                    ...then give it back
    python tools/run_locked.py browser --acquire / --release    any other name: a plain lock
    python tools/run_locked.py status                           who holds what
    python tools/run_locked.py report [--days 7]                how busy each part was, both at once, usual times

A step of tools/heavy_steps.json always takes its listed part, whatever the command line says. Light work (chat,
browser, writing, small reads) never takes a turn. Parts are taken in the order cpu, then gpu: a job holding the
processor may wait for the card, never the other way round, so two jobs can't wait for each other. A tool started
under a turn (ENV says which) doesn't wait for a part it already holds. In Python: `with turn("gpu"): ...`
(tools/heavy.py). Locks are files in ~/.agent-locks/, shared by every repository; one whose holder process is gone,
or with no process (--acquire) and older than --ttl, is stale and is taken over. Each turn given back is one line in
~/.agent-locks/turns.log (part, step, repository, start, end, wait), so `report` can say whether the processor and
the card worked side by side, and how long a step usually takes; a holder past 3x its step's usual time (30 min
with none) is named as maybe stuck in `status` and the waiting lines. A turn covers only the heavy work: a test or
step that polls or waits (for a file, a server, another job) never holds one while it waits. Exit code: the command's own; 1 if the turn didn't
come within --wait. Standard library only.
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LOCKS = Path(os.environ.get("AGENT_LOCKS") or Path.home() / ".agent-locks")
PARTS = ("cpu", "gpu")          # the order a job takes them in
ENV = "AGENT_TURNS_HELD"        # "<pid>:cpu,gpu", for the children of a job holding a turn
WAIT = 6 * 3600                 # seconds a job waits for its turn
TTL = 3 * 3600                  # a lock with no process (--acquire) is stale after this
STEPS = Path(__file__).with_name("heavy_steps.json")
LOG_MAX = 512 * 1024            # bytes of turns.log; past this, the older half is dropped
LONG = 3                        # a turn held past this many times its step's usual time (30 min if none) may be stuck
REPO = Path(__file__).resolve().parents[1].name
# Copies of run_locked.py from before 1.57 in some repositories kept their turns as folders here; until every
# repository has updated, a turn is also taken there, so both kinds wait for each other.
OLD_ROOT = Path(tempfile.gettempdir()) / "shorts-studio-locks"
OLD_ENV = "SHORTS_HEAVY_LOCK_HELD"


def _alive(pid: int | None) -> bool:
    if not pid:
        return False
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(handle, ctypes.byref(code))
        k32.CloseHandle(handle)
        return bool(ok) and code.value == 259                 # STILL_ACTIVE
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _path(name: str, root: Path) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", name):
        raise SystemExit(f"[turns] bad name '{name}': letters, digits, - and _ only")
    return root / f"{name}.lock"


def _unlink(path: Path) -> bool:
    """Remove a lock file; True if this call removed it. Windows: another waiter may be reading it this instant
    (WinError 32), so retry for up to 5 s, never crash."""
    for _ in range(50):
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False
        except OSError:
            time.sleep(0.1)
    return False


def status(name: str, root: Path | None = None) -> dict | None:
    try:
        return json.loads(_path(name, root or LOCKS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _stale(info: dict | None, ttl: float) -> bool:
    if not info:
        return True
    pid = info.get("pid")
    if pid:                       # a running job keeps its turn however long it takes
        return not _alive(pid)
    return time.time() - float(info.get("since", 0)) > ttl


# -- the older folder locks (until every repository has 1.57) ----------------
def _old_dirs(part: str) -> list[Path]:
    return [OLD_ROOT / f"heavy-{part}-1"] + ([OLD_ROOT / "heavy"] if part == "cpu" else [])


def _old_busy(d: Path) -> bool:
    try:
        pid = int((d / "owner.txt").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return d.is_dir() and time.time() - d.stat().st_mtime < 10    # being written right now
    return pid != os.getpid() and _alive(pid)


def _old_take(part: str, pid: int | None) -> bool:
    if any(_old_busy(d) for d in _old_dirs(part)):
        return False
    d = _old_dirs(part)[0]
    _old_drop(part)
    try:
        d.mkdir(parents=True)
        (d / "owner.txt").write_text(f"{pid or os.getpid()} {time.time():f} {part}\n")
        return True
    except OSError:
        return False


def _old_drop(part: str) -> None:
    d = _old_dirs(part)[0]
    shutil.rmtree(d, ignore_errors=True)


# -- taking and giving back --------------------------------------------------
def _try(name: str, holder: str, pid: int | None, ttl: float, root: Path, asked: float | None = None) -> bool:
    path = _path(name, root)
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if not _stale(status(name, root), ttl):
                return False
            _unlink(path)
            continue
        now = time.time()
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"holder": holder, "pid": pid, "repo": REPO, "since": now, "asked": asked or now}, f)
        if name in PARTS and root == LOCKS and not _old_take(name, pid):
            _unlink(path)
            return False
        return True
    return False


def _who(name: str, root: Path | None) -> str:
    info = status(name, root)
    if not info:
        return "an older copy of this tool"
    held = (time.time() - float(info.get("since", 0))) / 60
    where = ", ".join(x for x in (info.get("repo"), f"pid {info['pid']}" if info.get("pid") else "") if x)
    text = f"'{info.get('holder', '?')}'" + (f" ({where})" if where else "") + f" for {held:.0f} min"
    if name in PARTS:
        usual = usage(30, root=root)["usual"].get((_step(str(info.get("holder", "?"))), name), (0, 0))[0]
        if held > (max(LONG * usual, 10) if usual else 30):
            text += (f", past {LONG}x its usual {usual:.0f} min" if usual else ", 30+ min with no usual time") +                     ": may be stuck - tell the lead or the owner now, don't wait it out"
    return text


def acquire(name: str, holder: str = "", pid: int | None = None, wait: float | None = None, ttl: float = TTL,
            root: Path | None = None) -> bool:
    """Wait up to `wait` seconds (default WAIT) for the lock or turn `name`; True when taken."""
    root = root or LOCKS
    wait = WAIT if wait is None else wait
    root.mkdir(parents=True, exist_ok=True)
    start = time.time()
    told = -1
    while not _try(name, holder or "?", pid, ttl, root, start):
        waited = time.time() - start
        if waited >= wait:
            return False
        if int(waited // 60) > told:
            told = int(waited // 60)
            print(f"[turns] waiting for '{name}' ({told} min): held by {_who(name, root)}", file=sys.stderr, flush=True)
        time.sleep(min(2.0, max(0.05, wait - waited)))
    return True


def release(name: str, root: Path | None = None) -> None:
    root = root or LOCKS
    info = status(name, root)
    if _unlink(_path(name, root)) and name in PARTS:
        _log(name, info, root)
    if name in PARTS and root == LOCKS:
        _old_drop(name)


# -- the turns log and its report -------------------------------------------
def _step(holder: str) -> str:
    """A turn's step, for its usual time: the script's name ("render.py"), else the program's ("ffmpeg"), else the
    holder as given ("CapCut export")."""
    words = holder.split()
    for w in words:
        if re.search(r"\.(py|js|mjs|ts|sh|ps1|bat|cmd)$", w, re.I):
            return os.path.basename(w)
    if len(words) > 1 and (words[1].startswith("-") or re.search(r"[\\/]|\.exe$", words[0], re.I)):
        return os.path.basename(words[0])
    return holder[:40] or "?"


def _log(part: str, info: dict | None, root: Path) -> None:
    """One line per turn given back. Best effort: a turn is never held up by its log."""
    if not info or not info.get("since"):
        return
    end = time.time()
    line = {"part": part, "step": _step(str(info.get("holder", "?"))), "repo": REPO,
            "start": round(float(info["since"]), 1), "end": round(end, 1),
            "wait": round(float(info["since"]) - float(info.get("asked") or info["since"]), 1)}
    log = root / "turns.log"
    try:
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
        if log.stat().st_size > LOG_MAX:
            lines = log.read_text(encoding="utf-8").splitlines(True)
            log.write_text("".join(lines[len(lines) // 2:]), encoding="utf-8")
    except OSError:
        pass


def _busy(spans: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def usage(days: float = 7, repo: str = "", root: Path | None = None) -> dict:
    """From turns.log: minutes each part was busy, minutes both were busy at once, minutes jobs waited for a turn,
    and each step's usual (median) minutes with its part. `repo` keeps one repository's turns only."""
    since = time.time() - days * 86400
    rows = []
    try:
        for ln in ((root or LOCKS) / "turns.log").read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r.get("end", 0) >= since and r.get("part") in PARTS and (not repo or r.get("repo") == repo):
                rows.append(r)
    except OSError:
        pass
    spans = {p: _busy([(max(r["start"], since), r["end"]) for r in rows if r["part"] == p]) for p in PARTS}
    both = sum(max(0.0, min(b1, b2) - max(a1, a2)) for a1, b1 in spans["cpu"] for a2, b2 in spans["gpu"])
    steps: dict[tuple[str, str], list[float]] = {}
    for r in rows:
        steps.setdefault((r["step"], r["part"]), []).append((r["end"] - r["start"]) / 60)
    usual = {k: (sorted(v)[len(v) // 2], len(v)) for k, v in steps.items()}
    return {"cpu": sum(b - a for a, b in spans["cpu"]) / 60, "gpu": sum(b - a for a, b in spans["gpu"]) / 60,
            "both": both / 60, "wait": sum(r.get("wait", 0) for r in rows) / 60, "turns": len(rows), "usual": usual}


def report(days: float = 7, repo: str = "", root: Path | None = None) -> str:
    u = usage(days, repo, root)
    if not u["turns"]:
        return f"[turns] no heavy turns logged in the last {days:g} days"
    lines = [f"Last {days:g} days, {u['turns']} turns: processor busy {u['cpu']:.0f} min, card busy {u['gpu']:.0f} min, "
             f"both at once {u['both']:.0f} min; jobs waited {u['wait']:.0f} min for a turn."]
    top = sorted(u["usual"].items(), key=lambda kv: -kv[1][0] * kv[1][1])[:10]
    lines += [f"  {step} ({part}): usually {m:.1f} min ({n} runs)" for (step, part), (m, n) in top]
    return "\n".join(lines)


# -- which part a step uses ------------------------------------------------
def held() -> set[str]:
    """The parts this process already holds, from its environment."""
    v = os.environ.get(ENV) or os.environ.get(OLD_ENV)
    if not v:
        return set()
    if ":" not in v:
        return set(PARTS)
    return {p for p in v.split(":", 1)[1].split(",") if p in PARTS}


def must_wait(part: str) -> bool:
    """Whether a job needing `part` waits for it: not when it already holds it, and a job holding the graphics
    card never waits for the processor (it could wait for a job that waits for it)."""
    h = held()
    if not h:
        return True
    if part in h:
        return False
    return PARTS.index(part) > max(PARTS.index(p) for p in h)


def mark(part: str) -> str:
    """ENV after taking `part`, for the children."""
    return f"{os.getpid()}:{','.join(p for p in PARTS if p in held() | {part})}"


def _steps(path: Path) -> dict[str, str]:
    """tools/heavy_steps.json as {"render.py --x264": "cpu", ...}."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {step: part for part, steps in data.items() if _parts(part) for step in steps}


def _parts(kind: str) -> list[str]:
    ks = kind.split("+")
    return [p for p in PARTS if p in ks] if ks and all(k in PARTS for k in ks) else []


def class_of(cmd: list[str] | str, default: str = "cpu", steps: Path | None = None) -> str:
    """The parts a command uses ("cpu", "gpu" or "cpu+gpu"), from the first step of tools/heavy_steps.json it
    matches (a step with flags, "render.py --x264", wins over the bare name); `default` when none matches."""
    args = [str(a) for a in (cmd if isinstance(cmd, (list, tuple)) else [cmd])]
    names = {os.path.basename(a).lower() for a in args}
    best, best_flags = default, -1
    for step, part in _steps(steps or STEPS).items():
        name, *flags = step.split()
        if name.lower() in names and all(f in args for f in flags) and len(flags) > best_flags:
            best, best_flags = part, len(flags)
    return best


def _take(kind: str, holder: str) -> list[str]:
    taken = []
    for part in _parts(kind):
        if must_wait(part):
            if not acquire(part, holder, os.getpid()):
                for t in taken:
                    release(t)
                raise TimeoutError(f"[turns] '{part}' stayed busy for {WAIT / 3600:g} h: {_who(part, None)}")
            taken.append(part)
            os.environ[ENV] = mark(part)
    return taken


@contextlib.contextmanager
def turn(kind: str | None = None, holder: str = ""):
    """Hold the turn(s) of `kind` ("cpu", "gpu", "cpu+gpu"; default: from tools/heavy_steps.json) for the block."""
    before = os.environ.get(ENV)
    taken = []
    try:
        taken = _take(kind or class_of(sys.argv), holder or " ".join(sys.argv)[:80])
        yield
    finally:
        if before is None:
            os.environ.pop(ENV, None)
        else:
            os.environ[ENV] = before
        for part in taken:
            release(part)


def hold_until_exit(kind: str | None = None, holder: str = "") -> None:
    """For a script with no main(): take the turn(s) now and give them back when the process ends."""
    for part in _take(kind or class_of(sys.argv), holder or " ".join(sys.argv)[:80]):
        atexit.register(release, part)


def show(root: Path | None = None) -> str:
    root = root or LOCKS
    rows = []
    for p in sorted(root.glob("*.lock")) if root.is_dir() else []:
        rows.append(f"{p.stem}: {_who(p.stem, root)}" + (" (stale)" if _stale(status(p.stem, root), TTL) else ""))
    return "\n".join(rows) or "[turns] nothing held"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("name", help="cpu, gpu, cpu+gpu, heavy, status, report, or another lock's name")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--acquire", action="store_true")
    g.add_argument("--release", action="store_true")
    g.add_argument("--status", action="store_true")
    ap.add_argument("--wait", type=float, default=WAIT, help="seconds to wait for the turn")
    ap.add_argument("--ttl", type=float, default=TTL, help="seconds after which a lock with no process is stale")
    ap.add_argument("--holder", default="", help="who holds it (shown by status)")
    ap.add_argument("--days", type=float, default=7, help="report: how many days back")
    argv = list(sys.argv[1:] if argv is None else argv)
    cut = argv.index("--") if "--" in argv else len(argv)
    a, cmd = ap.parse_args(argv[:cut]), argv[cut + 1:]
    if a.status or a.name == "status":
        print(show())
        return 0
    if a.name == "report":
        print(report(a.days))
        return 0
    names = _parts(a.name) or ([] if a.name == "heavy" else [a.name])
    if a.release:
        for n in names or list(PARTS):
            release(n)
        return 0
    if a.acquire:   # held across separate commands, so it relies on --ttl, not a process id
        if a.name == "heavy":
            ap.error("--acquire needs cpu, gpu or cpu+gpu")
        for n in names:
            if not acquire(n, a.holder or "manual", None, a.wait, a.ttl):
                print(f"[turns] '{n}' busy: not acquired ({_who(n, None)})", file=sys.stderr)
                return 1
        print(f"[turns] '{a.name}' acquired", file=sys.stderr)
        return 0
    if not cmd:
        ap.error("give --acquire, --release, status, or -- and a command")
    exe = shutil.which(cmd[0]) or shutil.which(os.path.abspath(cmd[0]))
    if exe:         # Windows runs "tools/.venv/Scripts/python" only by its full path
        cmd = [exe] + cmd[1:]
    if _parts(a.name) or a.name == "heavy":
        names = [p for p in _parts(class_of(cmd, default=a.name if a.name != "heavy" else "cpu")) if must_wait(p)]
    holder = a.holder or " ".join(argv[cut + 1:])[:80]
    taken = []
    try:
        for n in names:
            if not acquire(n, holder, os.getpid(), a.wait, a.ttl):
                print(f"[turns] '{n}' stayed busy for {a.wait:g}s: {_who(n, None)}", file=sys.stderr)
                return 1
            taken.append(n)
            if n in PARTS:
                os.environ[ENV] = mark(n)
        return subprocess.run(cmd).returncode
    finally:
        for n in taken:
            release(n)


if __name__ == "__main__":
    sys.exit(main())
