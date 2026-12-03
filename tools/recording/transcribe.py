"""Transcribe a long recording with faster-whisper, with word timestamps.
--model auto (the default, 2026-10-24): the best-quality model THIS computer can hold now (pick_model.py: large-v3
on an NVIDIA card or with enough free memory, else large-v3-turbo, small...), checked before loading; each model runs
in its own process, so one that still dies for lack of memory (João's 8 GB laptop with CapCut open: exit 255, no
message) is followed by the next best instead of a crash. The JSON says which model and device were used.
An explicit --model runs that one only (graphics card, else processor). On the processor: beam 1, 8 threads.

usage: python transcribe.py in.wav out.json [--model auto|large-v3|large-v3-turbo|small] [--lang auto|en|pt] [--start S --dur D]
"""
import os, sys, json, time, glob, argparse, site

# Intel's math library off (2026-10-24): it made large-v3 reserve 8.0 GB of memory to load (3.2 GB used), which stops
# the program with no message on a computer with little free; without it 3.6 GB, same words, same speed (README).
os.environ.setdefault("CT2_USE_MKL", "0")

# Make the pip-installed CUDA DLLs (cuBLAS, cuDNN) visible to ctranslate2 on Windows.
for sp in site.getsitepackages() + [site.getusersitepackages()]:
    for d in glob.glob(os.path.join(sp, "nvidia", "*", "bin")):
        os.add_dll_directory(d)
        os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]

import wave

def decode_audio(path, sampling_rate=16000):
    with wave.open(path) as w:
        assert w.getframerate() == sampling_rate and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

ap = argparse.ArgumentParser()
ap.add_argument("inp"); ap.add_argument("out")
ap.add_argument("--model", default="auto", help="auto: the best this computer can hold now (pick_model.py)")
ap.add_argument("--beam", type=int, default=0, help="0: 5 on the graphics card, 1 on the processor")
ap.add_argument("--lang", default="auto")
ap.add_argument("--device", default="auto", help="auto (graphics card, else processor) | cuda | cpu")
ap.add_argument("--compute", default="auto", help="auto: int8_float16 on the graphics card, int8 on the processor")
ap.add_argument("--start", type=float, default=0); ap.add_argument("--dur", type=float, default=0)
ap.add_argument("--prompt", default="")
ap.add_argument("--hotwords", default="")
ap.add_argument("--try-timeout", type=int, default=0, help="seconds before a stuck try is stopped (0: from the length)")
ap.add_argument("--no-downgrade", action="store_true", help="stop instead of using a lesser model than the best")
a = ap.parse_args()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from heavy import hold_until_exit  # noqa: E402
hold_until_exit()                                  # one heavy job at a time (owner, 2026-10-06)

if a.model == "auto":                              # pick, then run each try in its own process (a crash is survivable)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import subprocess
    from pick_model import MODELS, candidates
    try:
        with wave.open(a.inp) as w:
            assert w.getframerate() == 16000 and w.getnchannels() == 1
            seconds = a.dur or w.getnframes() / w.getframerate()
    except Exception:  # noqa: BLE001
        sys.exit("not a 16 kHz mono WAV: %s (ffmpeg -i in -vn -ac 1 -ar 16000 out.wav)" % a.inp)
    tries, notes = candidates(a.device, seconds / 60)     # never raises: unknown memory means "try the best"
    for n in notes:
        print("note:", n, flush=True)
    if a.no_downgrade and tries[0][0] != MODELS[0][0]:
        sys.exit("the best model (%s) doesn't fit now: free memory (close CapCut and the browser) and run again"
                 % MODELS[0][0])
    rest = [x for x in sys.argv[1:] if x != "--no-downgrade"]
    if os.path.isfile(a.out):
        os.remove(a.out)                           # only this run's transcript may count as success
    for name, device in tries:
        # a try that hangs (a computer swapping for lack of memory) is stopped: generous, several times the slowest
        # real run (large-v3 on João's processor, 1.8x the sound's length, 2026-10-22), plus loading
        limit = a.try_timeout or int(600 + seconds * (3 if device == "cuda" else 8))
        print("model: %s on the %s" % (name, "graphics card" if device == "cuda" else "processor"), flush=True)
        try:
            r = subprocess.run([sys.executable, os.path.abspath(__file__)] + rest + ["--model", name, "--device", device],
                               timeout=limit)
            code = r.returncode
        except subprocess.TimeoutExpired:
            code = "stopped after %d s" % limit
        if code == 0:
            try:
                if "segments" in json.load(open(a.out, encoding="utf-8")):
                    sys.exit(0)
            except (OSError, ValueError):
                code = "no transcript written"
        print("%s on the %s failed (%s): trying the next" % (name, device, code), flush=True)
    sys.exit("transcription failed with every model: free memory (close CapCut and the browser) and run again")

import numpy as np                                 # only the process that transcribes loads these
from faster_whisper import WhisperModel

t0 = time.time()
def load(device):
    compute = a.compute if a.compute != "auto" else ("int8_float16" if device == "cuda" else "int8")
    name = a.model
    threads = 0 if device == "cuda" else min(8, os.cpu_count() or 4)
    m = WhisperModel(name, device=device, compute_type=compute, cpu_threads=threads)
    m.name, m.device_used = name, device
    return m


if a.device == "auto":
    try:
        model = load("cuda")
    except Exception as e:  # noqa: BLE001  no NVIDIA card or no CUDA libraries: the processor
        print("no graphics card (%s): transcribing on the processor (slower)" % type(e).__name__, flush=True)
        model = load("cpu")
else:
    model = load(a.device)
audio = decode_audio(a.inp, sampling_rate=16000)
if a.start or a.dur:
    s = int(a.start * 16000); e = int((a.start + a.dur) * 16000) if a.dur else None
    audio = audio[s:e]
segs, info = model.transcribe(
    audio,
    language=None if a.lang == "auto" else a.lang,
    word_timestamps=True,
    vad_filter=True,
    vad_parameters=dict(min_silence_duration_ms=500),
    beam_size=a.beam or (5 if model.device_used == "cuda" else 1),
    condition_on_previous_text=False,
    initial_prompt=a.prompt or None,
    hotwords=a.hotwords or None,
)
out = {"model": model.name, "device": model.device_used, "language": info.language, "language_probability": info.language_probability,
       "offset": a.start, "segments": []}
n = 0
for s in segs:
    out["segments"].append({
        "start": round(s.start + a.start, 2), "end": round(s.end + a.start, 2), "text": s.text.strip(),
        "avg_logprob": round(s.avg_logprob, 3), "no_speech_prob": round(s.no_speech_prob, 3),
        "words": [[round(w.start + a.start, 2), round(w.end + a.start, 2), w.word, round(w.probability, 2)] for w in (s.words or [])],
    })
    n += 1
    if n % 10 == 0:                                # a sign of life for watchdog.py's idle limit on slow computers
        print(f"{n} segs, at {s.end + a.start:.0f}s, {time.time() - t0:.0f}s elapsed", flush=True)
    if n % 50 == 0:
        json.dump(out, open(a.out + ".part", "w", encoding="utf-8"), ensure_ascii=False)
with open(a.out + ".part", "w", encoding="utf-8") as f:     # the transcript appears only when complete
    json.dump(out, f, ensure_ascii=False, indent=0)
os.replace(a.out + ".part", a.out)
print(f"done: {n} segments, lang={info.language} ({info.language_probability:.2f}), {time.time() - t0:.0f}s", flush=True)
