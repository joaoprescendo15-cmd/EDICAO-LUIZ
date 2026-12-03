# Speech to text with word times

Two transcribers with the same command line and the same output JSON (segments with `words`: start, end, word,
probability). Both take only a 16 kHz mono WAV: `ffmpeg -i in.mp4 -vn -ac 1 -ar 16000 x.wav`. Both take the
graphics-card slot by themselves (`tools/heavy.py`).

| Script | Use for | Run with |
|---|---|---|
| `transcribe.py` | Whisper large-v3: the reference's transcript, any language (Japanese too) | system `python` with `faster-whisper` |
| `transcribe_parakeet.py` | Parakeet TDT 0.6B: the words of every voice take (card 4); 25 European languages, not Japanese | `tools/parakeet/.venv` (setup: `tools/parakeet/README.md`) |

```
python tools/recording/transcribe.py ref.wav ref.json --lang en [--start S --dur D] [--hotwords "a, b"]
tools/parakeet/.venv/Scripts/python tools/recording/transcribe_parakeet.py take.wav take.json --lang en
```
Prints only a `done:` line (Whisper also one line every 50 segments); the words are in the JSON.

## Whisper setup (once)
- Python 3.12 with `faster-whisper` (it brings `numpy`). The first run downloads large-v3 (about 3 GB).
- For the graphics card (RTX 3050, 4 GB): `pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"`;
  `transcribe.py` finds their DLLs by itself. large-v3 in int8_float16 uses about 2.3 GB, 5 to 7 times real time.
- **Which model (2026-10-24, owner: "sempre usar a opção que tem a maior qualidade antes, se o computador
  aguenta"; "fail-proof"):** `--model auto` (the default) takes the best model THIS computer can hold now, checked
  before loading (`pick_model.py` shows the pick and why): large-v3 on an NVIDIA card, else large-v3 on the processor,
  else large-v3-turbo, small, base. Measured 2026-10-24 (owner's i7, processor, int8), memory used / reserved at the
  peak: large-v3 3.24 / 3.58 GB, turbo 1.88 / 2.22, small 0.72 / 1.06, base 0.37 / 0.73; the graphics-card path
  reserves 3.7 GB on the computer's side. On Windows both are checked (a program that can't get its reserve is stopped
  with no message: João's exit 255). Each try runs in its own process with a time limit; one that dies or hangs is
  followed by the next; if none can run, a clear message and exit 1. "large-v3 would fit with other apps closed" is
  printed when true; `--no-downgrade` stops instead of taking a lesser model. The checker (`tools/qc/core.py`) picks
  the same way.
- **Intel's math library is off** (`CT2_USE_MKL=0`, set by transcribe.py and the checker): with it, large-v3 reserved
  8.0 GB to load (turbo 4.1, small 2.9). Without it: same words (511 of 513 on 3 minutes of João), word starts as
  close to the real voice start (median 0.075 s vs 0.072), same or better speed (large-v3 159 s vs 163, small 41 vs
  94). A model re-saved in int8 did not lower the reserve (tried, dropped).
- **Proved 2026-10-24** on 30 s of João's audio: graphics card free -> large-v3 on it; graphics card broken -> large-v3
  on the processor; memory capped at 3.0 GB (Windows job limit) -> large-v3 fails, turbo runs; capped at 0.95 GB ->
  base; capped at 0.3 GB -> clear "free memory" message, exit 1; every try stuck -> each stopped, message, exit 1;
  not a WAV -> message. Picks for an 8 GB laptop with CapCut open or closed, and for a computer that can't be read:
  `tests/test_tools.py::test_pick_model_per_computer`.
- Measured once: Whisper's own word starts are within 2 frames of the real voice start only ~21% of the time (words
  after a pause, large-v3): why `tools/qc/sync_check.py` checks against the sound.
- Before 2026-10-24, without an NVIDIA card the default was large-v3-turbo Measured 2026-10-22 on the owner's
  i7-1355U, the 7.6-min "Edição teste" in Portuguese: turbo 3 min, large-v3 ~11 min (0.67x real time); 98% the
  same words as large-v3 on the graphics card (the rest spelling and punctuation). `--model large-v3 --beam 5` gives
  the old behaviour. The checker (`tools/qc/core.py`) does the same on the processor.
- Force the language (`--lang`): with auto-detect Whisper may switch languages and translate played audio.

The scripts that turned the owner's narrated screen recordings into a timeline (`locate_audio.py`, `sheets.py`,
`build_timeline.py`, used on 2026-10-02) and this README's guide to them were removed on 2026-10-12 (git history);
his reviews now come through Process Recorder.
