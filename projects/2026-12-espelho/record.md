# Espelho (a lesson of Luiz's course)

- Raw footage: one file, 19:38 (1178.13 s), 3840x2160 HEVC, 30 fps, AAC stereo 48 kHz, .mov, 2.7 GB. Source:
  `media/SOURCES.md`.
- Luiz's asks for this video: none beyond `rules/` (cutting, zooms, delivery).

## Run log
- 2026-12-03: This computer has 1.1 GB free, so the raw is not downloaded: only its sound is streamed from Drive
  (ffmpeg reads the URL, keeps 16 kHz mono WAV, `media/2026-12-espelho/espelho_16k.wav`), about 35 min at the
  connection's ~10 Mbit/s. The CapCut project will point at the raw on Luiz's computer (`rules/delivery.md`).
- 2026-12-03: Transcribed (faster-whisper medium, processor) in pieces: the whole 20-min sound in one process
  stopped with no message (1.5 GB of memory free, disk full); 4-min pieces, then 2-min for the end, went through
  (`tools/recording/join_parts.py`). Times on the raw's clock.
- 2026-12-03: João changed the delivery: no CapCut, the lesson in 4K in his Downloads (`rules/delivery.md` D0).
- 2026-12-03: Takes chosen (C1-C2: the last clean take of each sentence, every repeat out), `media/2026-12-espelho/keep.json`:
  [[18,207],[476,723],[724,794],[824,949],[963,1009],[1276,1384],[1407,1497],[1590,1672],[1751,1821],[1896,2073],
  [2233,2273],[2298,2358],[2528,2572],[2580,2660],[2773,2800],[2878,2940],[3018,3105],[3360,3395],[3487,3567],
  [3599,3617]] (word numbers of the joined transcript). Notes: the opening's first try (#0-17) out; the
  "aula de introdução / pergunta" part was said four times, the last kept (#476-723); "Eu posso te dar as
  ferramentas, | o conteúdo, o direcionamento, mas..." joined across a stumble; the "segunda coisa" story said four
  times, the 4th kept; "Essa aula se chama Espelho" said ~10 times, the last (#3360-3395); the close: "Na próxima
  aula ... mudar ela." + the last "Mais uma vez quero te parabenizar ... a gente se vê na próxima aula."
- 2026-12-03: `tools/cut/decupa.py` -> 33 pieces, **7:48** from 19:38; pieces' edges on the sound (voice = over
  -50 dB, 18 dB under his median; the iPhone leaves near-digital silence in pauses), head 0.06 s, tail 0.10 s, a
  gap under 0.25 s inside a take kept (no cut for a breath); 31 pieces with a slow zoom (Z2), closing in on his
  eyes (anchor 0.33 of the height: his face sits high, hair at the top edge).
- 2026-12-03: Render (`tools/cut/render_cut.py`, one pass over the raw from the URL, Intel chip hevc_qsv): ~11
  frames/s, so ~40 min for the whole. A 40-s test came out 27.7 s (the read stopped early), and then Google Drive
  answered "Quota exceeded" for the file: too many downloads by link in 24 h (the sound read twice, frames, tests).
  Waiting on João: a copy of the file in his own Drive (fresh limit), or the next day.
- Disk: 1.0 GB free at the start; old temp files and CapCut's cache cleared (0.75 GB) -> 3.2 GB.
- 2026-12-03: João's correction: zooms gentler, only for a sense of movement (feedback log; `rules/zooms.md` Z2 now
  +0.3%/s, at most 104%). Timeline rebuilt with it.
- 2026-12-03: João made a copy of the raw in his Drive (fresh link). The one-pass render from it stopped at 0:58
  ("Invalid data": the link started answering Drive's "Quota exceeded" page to open-ended reads; small fixed byte
  ranges still came through). `tools/cut/render_pieces.py` (piece by piece, retries) written; it could not open the
  link at all. Not worked around: Drive's limit is Drive's. Instead João downloads the copy himself, signed in, to
  Downloads; render from that local file (`render_cut.py --src`). Disk: the transcription model cache deleted
  (1.5 GB, it downloads again when needed) -> 4.7 GB free: raw 2.7 + result ~1.2.
- 2026-12-03: João downloaded his copy (signed in) to Downloads, 2,709,211,267 bytes (same as the raw). Rendered
  from it (`render_cut.py --src`, 26 min, 9 fps). First result: picture 0.49 s shorter than the sound: the iPhone raw
  skips frames now and then (35308 frames in 1178.13 s, avg 29.97 fps) and the render counted frames. Fixed: each
  kept frame placed by its own time (setpts by piece), the gaps filled by fps=30. Rendered again.
- **2026-12-03, delivered to João's Downloads: `Espelho - editado 4K.mp4`**, 3840x2160 HEVC 30 fps, AAC 192k,
  7:48.03 (picture 468.03 s, sound 468.02 s), 1.16 GB, ~20 Mbit/s. Checked: a frame at 7:29 matches the raw at
  exactly its place (0 offset best of +-0.2 s), so the lips follow the voice to the end; 4 frames looked at (start,
  end of a 35-s zoom, middle, end): face whole, zoom gentle. Not checked by ear: the sound at the 33 joins.
- Waiting: Luiz's review (through João).
