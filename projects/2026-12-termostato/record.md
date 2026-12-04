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
- 2026-12-03: Part 1 transcribed (2720 words). Its "técnicas de guru" tries (#1949 on, ~12 of them) and the
  "Tu não precisa responder isso agora" line are said for the last time at the start of part 2, so p1 stops at
  #1948. Takes (`keep1.json`): [[77,125],[126,184],[200,222],[223,312],[320,330],[337,368],[369,453],[454,533],
  [569,611],[891,972],[979,1152],[1211,1290],[1291,1361],[1502,1572],[1616,1690],[1707,1778],[1868,1948]].
  Notes: the opening's last try starts at "agora realmente" (its "Agora, finalmente," out); "o problema é que..."
  kept from its first, whole try (#454-533, with "Mas o bom..."): the retry (#534-568) has two long stops and no
  second half, and the renderer plays pieces in the raw's order, so it cannot be put before #491; the identity
  explanation and the child example: their last tries; the chain: the third try; p1 5:45.
- 2026-12-03: Parts 2 and 3 rendered (1080p HEVC, ~7 min for 4:20): 259.67 / 259.66 s and 78.83 / 78.82 s
  (picture / sound), equal to the timelines. Frames at start, middle, end look right (face whole).
- 2026-12-03: Part 1 rendered: 345.07 / 345.06 s. Joined to **`Downloads/Termostato - editado.mp4`**: 1920x1080
  HEVC 30 fps + AAC 192k, 11:23.57 (683.567 s, picture and sound equal), 410 MB. Join: pictures copied (concat
  list); sound NOT through the concat list (it left the first part's AAC start delay in: all sound 21.3 ms late),
  but each part's sound padded/trimmed to its picture length and joined with the concat filter (without the pad it
  drifted -6.7 ms at part 2, -15.3 ms at part 3). Checked: sound of the whole against each part at 200 s (p1),
  100 s (p2), 40 and 75 s (p3): 0.0 ms. Frames at the start, both joins and the end: face whole, gentle zoom.
  Not checked by ear. Then the raws (`Termostato brutos`) and part videos deleted (João's yes); 4.6 GB free.
- 2026-12-03: **Review** [n:2026-12-03-revisao-termostato.md]: repeats, stumbles, fillers ("ahn"), gaps too long.
  Cause: the whole-file transcript (small model) drops repeats and fillers. João: cut the finished video itself,
  only take things out (no raws). Done: the finished video's sound transcribed phrase by phrase
  (`tools/recording/phrases.py`, 112 phrases, 11 min), split into 478 units of voice (`tools/cut/trim.py units`),
  and 46 units + 14 fillers/stumbles inside units taken out (`media/2026-12-termostato/v2_remove.txt`: each line
  with its reason and the review's time). Every pause cut to ~0.12 s of silence at a cut (median 0.12, max 0.16),
  none longer than 0.25 s inside a piece. 8:49: "Só que... é, para tu construir" up to the old cut (it fell
  inside speech) out: "Elas são importantes em alguns momentos. Uma identidade nova é 95% ação...". Not taken out:
  "Essa, essa imagem" (5:20; the sound does not show two clear words), "E isso com outras experiências, somada
  outras experiências" (a self-correction inside one breath). 234 pieces, 10:12.
- 2026-12-03: v2 rendered from the delivered file (`render_cut.py`, no zoom added, HEVC quality 20, ~6 min).
  Two tool fixes on the way: a flat sum of 234 pieces made ffmpeg fail ("Cannot allocate memory"): balanced
  sums now; sound blocks of 1 ms lost ~0.5 ms a cut (0.1 s ahead by the end): blocks of 16 samples now (a frame
  is 100 of them), sync 0.0 ms at 9 points. The v2 sound transcribed phrase by phrase to check: the flagged
  repeats are gone; three fillers left ("eh" 6:30, "Ahn" 7:53, "é" 7:56 of v1), each found on short clips of
  the sound and taken out (`v2_remove.txt` end). Re-rendered.
- 2026-12-03: João on v2: "diferente" cut at 7:57. Seven of the removed no-word units were word ends: each
  removed no-word unit transcribed on a clip with and without it; U36, U65, U222, U325, U377, U399, U454 put back
  (U177, U263, U384 stay out: no change, or a stumble). v3: 233 pieces, 10:13.
