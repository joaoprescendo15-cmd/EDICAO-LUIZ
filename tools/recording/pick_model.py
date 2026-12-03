#!/usr/bin/env python3
"""Which Whisper model to use on THIS computer, now: the best quality that fits (owner, 2026-10-24: "tem que ir para
sempre usar a opção que tem a maior qualidade antes. Se o computador aguenta"). Same rule on every computer, so the
choice is made per computer, on each run: a strong computer gets the best model, an 8 GB laptop with CapCut open gets
the best one its free memory can hold, and nothing crashes for lack of memory.

Quality, best first: large-v3, large-v3-turbo, small, base. Two numbers per model, measured 2026-10-24 on the owner's
i7 (processor, int8, Intel's math library off as transcribe.py sets it), peak while loading and transcribing:
memory used (large-v3 3.24 GB, turbo 1.88, small 0.72, base 0.37) and memory reserved (3.58, 2.22, 1.06, 0.73).
Windows stops a program that can't get its reserve, with no message (João's laptop, exit 255), so on Windows both are
checked: free memory for what is used, the free reserve (commit) for what is reserved. On the graphics card:
large-v3 uses about 2.3 GB of its memory and reserves 3.7 GB on the computer's side. Each need adds a margin.

  python tools/recording/pick_model.py [--minutes M]   this computer: graphics card, free memory, the pick, why
Standard library only (psutil used if installed); nvidia-smi for the graphics card.
"""
import ctypes
import os
import shutil
import subprocess
import sys

GB = 1024 ** 3
# (model, graphics card memory, computer memory used, computer memory reserved) in GB with margins, best first
MODELS = [("large-v3", 2.6, 3.7, 4.1), ("large-v3-turbo", 1.8, 2.3, 2.75), ("small", 1.0, 1.15, 1.6),
          ("base", 0.6, 0.8, 1.25)]
GPU_HOST_RESERVE = 4.2     # what the graphics-card path reserves on the computer's side (measured 3.72 GB)


def ram_gb():
    """(free, total) memory in GB, or (None, None) when this computer won't say."""
    try:
        import psutil
        v = psutil.virtual_memory()
        return v.available / GB, v.total / GB
    except Exception:  # noqa: BLE001  not installed, or it failed: the system's own numbers
        pass
    try:
        return _ram_os()
    except Exception:  # noqa: BLE001
        return None, None


def _ram_os():
    if os.name == "nt":
        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return m.ullAvailPhys / GB, m.ullTotalPhys / GB
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.split()[0]) * 1024
        return info["MemAvailable"] / GB, info["MemTotal"] / GB
    except (OSError, KeyError, ValueError):
        return None, None


def commit_gb():
    """Windows only: how much memory programs may still reserve now (RAM + page file, minus what is promised), in GB.
    A program that asks for more is stopped with no message: the crash on João's laptop. None elsewhere."""
    if os.name != "nt":
        return None
    try:
        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] +                        [(n, ctypes.c_ulonglong) for n in ("tp", "ap", "tpf", "apf", "tv", "av", "ae")]
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        return m.apf / GB if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None
    except Exception:  # noqa: BLE001
        return None


def gpu_gb():
    """(free, total, name) of the first NVIDIA graphics card, or None."""
    smi = shutil.which("nvidia-smi")
    if not smi:
        return None
    try:
        r = subprocess.run([smi, "--query-gpu=memory.free,memory.total,name", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=20)
        free, total, name = [x.strip() for x in r.stdout.splitlines()[0].split(",", 2)]
        return float(free) / 1024, float(total) / 1024, name
    except Exception:  # noqa: BLE001  no card, no driver, odd output, stuck nvidia-smi: as if there were no card
        return None


def candidates(device="auto", minutes=0.0, models=MODELS):
    """[(model, device)] to try, best first: every model that fits now (the first is the pick; the rest are the
    fallbacks if it still fails), and notes on what would fit with other apps closed. Never raises and never returns
    an empty list: if the computer can't be read, every model is tried, best first, ending with the smallest."""
    try:
        out, notes = _candidates(device, minutes, models)
    except Exception as e:  # noqa: BLE001
        return [(m[0], "cpu") for m in models], ["could not read this computer (%s): trying every model, best "
                                                 "first" % type(e).__name__]
    if (models[-1][0], "cpu") not in out:          # nothing fits: still try the smallest rather than stop
        out.append((models[-1][0], "cpu"))
    return out, notes


def _candidates(device, minutes, models):
    sound = minutes * 60 * 16000 * 4 * 3 / GB          # the sound as numbers, a few copies
    out, notes = [], []
    free, total = ram_gb()
    commit = commit_gb()
    g = gpu_gb() if device in ("auto", "cuda") else None
    if g and (commit is None or commit >= GPU_HOST_RESERVE + sound):
        gfree, gtotal, _ = g
        for name, need, _, _ in models:
            if need <= gfree:
                out.append((name, "cuda"))
            elif need <= gtotal and not out:
                notes.append("%s fits the graphics card when nothing else uses it (needs %.1f GB, %.1f free)"
                             % (name, need, gfree))
    elif g:
        notes.append("graphics card skipped: the computer can reserve only %.1f GB now (needs %.1f)"
                     % (commit, GPU_HOST_RESERVE + sound))
    if device in ("auto", "cpu"):
        best_cpu = None
        for name, _, use, reserve in models:
            fits_use = free is None or use + sound <= free
            fits_reserve = commit is None or reserve + sound <= commit
            if fits_use and fits_reserve:
                out.append((name, "cpu"))
                best_cpu = best_cpu or name
            elif best_cpu is None and total and use + sound <= total - 2.0:
                notes.append("%s would fit with other apps closed (CapCut, the browser): needs %.1f GB free and "
                             "%.1f GB of reserve; now %s and %s" % (
                                 name, use + sound, reserve + sound, "%.1f" % free if free is not None else "?",
                                 "%.1f" % commit if commit is not None else "?"))
    rank = [m[0] for m in models]
    out.sort(key=lambda t: (rank.index(t[0]), t[1] != "cuda"))   # quality first; the card before the processor
    return out, notes


def main():
    minutes = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 10.0
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__)
        return
    g = gpu_gb()
    free, total = ram_gb()
    commit = commit_gb()
    print("graphics card:", "%s, %.1f of %.1f GB free" % (g[2], g[0], g[1]) if g else "none (NVIDIA) found")
    print("memory: %s" % ("%.1f of %.1f GB free" % (free, total) if free is not None else "unknown")
          + ("; reserve (Windows): %.1f GB free" % commit if commit is not None else ""))
    tries, notes = candidates("auto", minutes)
    print("pick for %g minutes of sound: %s on the %s" % (minutes, tries[0][0], "graphics card" if tries[0][1] ==
                                                              "cuda" else "processor"))
    print("then, if it fails:", ", ".join("%s (%s)" % t for t in tries[1:]) or "nothing")
    for n in notes:
        print("note:", n)


if __name__ == "__main__":
    main()
