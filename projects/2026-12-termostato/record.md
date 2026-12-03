# Termostato (a lesson of Luiz's course)

- Raw footage: three files (parts recorded one after another, 27 Nov), 1.44 + 1.28 + 0.63 GB, about 24 min in
  all. Source: `media/SOURCES.md`.
- Luiz's asks for this video: none beyond `rules/` (cutting, zooms, delivery).

## Run log
- 2026-12-03: João put it before Renascer. Disk nearly full (0.3 GB): João deleted the Espelho raw and downloads the
  parts to Downloads. Plan: each part transcribed with faster-whisper small (in the cache; medium needs 1.5 GB more),
  its takes picked and its cut rendered; its raw deleted once rendered (João's yes); the three cuts joined.
- 2026-12-03: João's zip (Drive "download folder") held parts 2 (12.30.10, 15:02) and 3 (12.39.07, 7:21) only;
  unzipped to `Downloads/Termostato brutos/`, zip deleted. Part 1 (11.42.58) still to come. These parts are
  **1920x1080** (Espelho was 4K): the cut is rendered at the raw's own size, 1080p (upscaling adds no detail; D0's
  "keep 4K" meant keep the raw's quality). Transcribing with small in 5-min pieces (0.9 GB of memory free).
- 2026-12-03: Part 1 (11.42.58, 16:49, 1080p) arrived, moved to `Termostato brutos/`. Whole lesson 39:12 of raw.
  Small on the processor runs ~1.3x slower than the sound (300 s in 385 s): ~50 min for the three.
- 2026-12-03: Parts 2 and 3 transcribed (small): 1913 and 974 words; ~135 s per 5 min when nothing else runs.
  Takes chosen (`keep2.json`, `keep3.json`, word numbers of each part's transcript):
  - p2 [[0,53],[92,253],[364,393],[454,499],[532,621],[634,664],[934,1021],[1103,1182],[1355,1387],[1391,1397],
    [1400,1407],[1454,1509],[1549,1693],[1705,1727],[1777,1793]]: the "boa notícia", "engraçado", "vamos lá",
    "serve para todos", "analogia do pote" (five tries), "mudar é simples", "não me entenda mal" (~12 tries),
    "talvez esteja pensando", "próxima aula" parts: the last whole take each; "uma imagem nova" (a slip) cut out
    of "uma identidade nova"; "é no" cut from "95% ação | e 95% viver"; "Cara, aqui é um pedaço de pão" out;
    "quando eu digo agir..." joined to the last "porque não adianta..." The three pillars and "agir" at its end
    are said again in part 3, so p2's tries are out.
  - p3 [[21,37],[44,112],[258,270],[281,292],[323,337],[369,388],[421,469],[659,676],[721,740],[791,818],
    [934,956],[968,973]]: pillars, the modules (last tries), "por enquanto..." + "A única coisa que eu quero..." +
    the question's last clean words, "o primeiro passo", the last "então na próxima aula", "Te vejo... bora".
  - p2 4:19, p3 1:18.
- 2026-12-03: `decupa.py` fix: the small model put "por enquanto" 0.5 s early in a silence, so the piece began with
  dead air. The voice start is now looked for up to the first word's end (0.6 to 1.5 s, was 0.2 s); several heads
  moved 0.3-0.9 s later, nothing clipped (only silent frames are skipped).
