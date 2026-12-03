# Cutting and rendering Luiz's lessons

| Script | Does |
|---|---|
| `decupa.py` | Transcript + the chosen word ranges + the 16 kHz sound -> a cut timeline: pieces on the sound, least gap, slow zooms (rules/cutting.md, rules/zooms.md) |
| `render_cut.py` | That timeline -> the finished video, one pass over the raw (a file or a Drive link), 4K HEVC on the Intel chip |

Steps for a lesson: sound (ffmpeg, 16 kHz mono WAV) -> `../recording/transcribe.py` (pieces of 4 min on this
computer; `join_parts.py`) -> `words.py show` and pick the takes (`keep.json`) -> `decupa.py` -> `render_cut.py`.
Written 2026-12-03 for "Espelho".
