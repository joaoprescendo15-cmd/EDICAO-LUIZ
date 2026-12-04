# Renascer

- Raw footage: `media/2026-12-renascer/raw/` (git-ignored): two recordings, both 1920x1080 HEVC 30 fps, AAC 48 kHz:
  `p1.mov` = 11.27.54 (6:00, 0.40 GB), `p2.mov` = 11.53.35 (23:48, 1.60 GB). Total 29:48.
- Luiz's asks for this video: his rules (`rules/`), including the Termostato review (C3-C6: least silence, no
  fillers, clean starts, read for sense).

## Run log
- 2026-12-03: João put a zip in Downloads (Drive's "download folder": both recordings, deflate). Extracted with
  Python zipfile into `raw/`, zip deleted (2.0 GB; the disk had 2.2 GB free).
- 2026-12-03: First lesson with the new method. Both recordings transcribed phrase by phrase
  (`tools/recording/phrases.py`, small model: 49 + 229 phrases, 5 + 21 min). The lesson: recording 1 = intro and
  the first thing (the life to build, 3 years); recording 2 = the second (who to become), third (one project, 90
  days, concrete), fourth (practical actions), the ending.
- Takes (`media/2026-12-renascer/keep_p1.txt`, `keep_p2.txt`, each line with its reason): the last clean take of
  each line. Choices that are not "the last": "Em vez de ser uma pessoa saudável" P93 (clean) over P95 (its last
  try has a false start inside); 90 days: the last try (P105) up to "na primeira semana" (its end breaks off with
  "Ahn"); the next-lesson line: P153-P154 kept, the ~25 later tries (P157-P188) left out because P153-P154 already
  say it (C6).
- Inside the takes (`remove_p1.txt`, `remove_p2.txt`): false starts and repeats, the fillers "é", "Ahn",
  "Percebe, percebe", "escrever esse documento, criar esse documento" -> "criar esse documento". Fillers glued to
  a word were cut at a dip in the sound tried on clips (`media/2026-12-renascer/try_cuts.py`): the model's word
  times were off for them. No-word sounds checked with and without (`trim.py nowords`): 8 clicks out, 1 word end
  ("autoestima") kept.
- `tools/cut/trim.py build --keep --zoom`: p1 22 pieces 2:28.6, p2 43 pieces 4:42.8 (7:11 in all), slow zoom
  running across cuts (rules/zooms.md).
- 2026-12-03: `tools/cut/render_cut.py` per part (zoom fixed: never under 100% at a piece's first frame), parts
  joined (each part's sound padded to its picture, concat filter): 7:11, sync 0.0 ms. The output transcribed again
  phrase by phrase: 7 suspects. Each heard in the raw alone and in the output with ~10 s of context: 4 were the
  model's mistakes (a word's soft end heard as "é": "praia, a tua Porsche", "concisa e direta", "falar que tu
  quer"; "Graças a Deus" for "dar os próximos passos"). 3 real, all in recording 2: "Quando eu" said twice (U149:
  the next unit starts "Quando eu digo concreto"), "é" before "ligar para as empresas" and before "pedir
  indicações" (a separate burst of sound before the word; cut at the dip after it). Lesson: a phrase transcribed
  alone shows fillers well but also invents some; check each one in context before cutting.
