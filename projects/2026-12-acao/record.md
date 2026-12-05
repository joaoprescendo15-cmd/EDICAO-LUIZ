# Ação

- Raw footage: `media/2026-12-acao/` (git-ignored): two recordings one after another, 1920x1080 HEVC 30 fps:
  part 1 (07.04.53) 25:27, 1,485,561,930 bytes; part 2 (08.38.38) 19:47, 1,327,360,914 bytes (Drive ids in
  `media/SOURCES.md`).
- Luiz's asks for this video: his rules (`rules/`), C1-C6 and Z1-Z4.

## Run log
- 2026-12-05: part 1 downloaded (plain download, size as listed); part 2 downloaded only for its sound (16 kHz wav),
  raw deleted at once for room (one raw on disk at a time; downloaded again for its render).
- `phrases.py` (small model): part 1 236 phrases, part 2 186.
- The lesson: tomorrow's tired self, a plan good enough for the worst weeks; intensity vs change (two ways);
  the start-and-stop pattern; choose one action from the list (next lesson: the 14-day experiment); shrink it to a
  minimum that is not "easy"; mastery experience and self-confidence; inertia (the minimum protects the start);
  when, where, how; research; (part 2) Ulysses and the sirens; decide the day before; an unforeseen day:
  reschedule without guilt; the mental rehearsal (the 2021 review, how it works, not a dream-house
  visualisation, it does not replace doing); the minimum is not forever; a failed day is data; the task for now.
- Takes (`keep1.txt`, `keep2.txt`, each with its reason): the last clean take of each line. Across the parts: the
  Odyssey example is told in part 1 (P216-P234) and again whole at the start of part 2, so part 1 stops at the
  research line (P213) and part 2 carries the example. Left out: part 2 P87 ("E quando passa por essa resistência
  na tua cabeça, inclusive", dangling) and P165-P171 ("a gente vai trabalhar...", every try broken off).
- Inside the takes (`remove1.txt`, `remove2.txt`): fillers ("é", "eh", "ahn", "É,") at the dips, each checked with
  and without (`filler_cuts.py`); for "eh, remarca" (part 2, 3:30) an end at 211.21 lost "re", moved to 211.06.
  Repeated starts ("Então lembra, então lembra", "Por exemplo, por exemplo", "Então, por enquanto" twice, "Tu
  pode passar... tu pode passar"), "fazer tudo num domingo, é, fazer tudo de uma vez" (the second kept). No-word
  sounds: checked (`trim.py nowords`).
- `trim.py build --keep --zoom`: part 1 43 pieces, 5:04 from 25:27; part 2 44 pieces, 4:52 from 19:47.
- 2026-12-05: before rendering, each part's cut sound assembled from the timeline (`media/2026-12-acao/tl_sound.py`)
  and transcribed phrase by phrase. Found and fixed: part 2 U20 "Se tu deixa pra..." (a false start the model had
  merged with the next try; heard alone), U318 (a click 2 s after "tarefa" that `nowords` had called its end), "É,
  só não transforma" (218.08-218.40; an earlier end at 218.33 still left "É"), "vai proteger é tu fazer" (part 1,
  1205.80-1206.10); a cut at 1165.09-1165.28 took "tua" out of "a tua única tarefa": dropped (no "é" there).
  "É, se tua tarefa" (part 1) and "É, parece" (part 2) heard by the model only in the long pass: the source and the
  exact splice say "Se tua" and "parece" (`media/2026-12-acao/cuts_listen.py`). Second pass clean.
- Rendered: part 1 304.53 s (picture and sound), part 2 291.37 s. Raw 1 deleted, raw 2 downloaded again for its
  render and deleted after. Joined like Termostato (pictures by concat list, each part's sound padded to its picture,
  concat filter): 595.9 s both; sound of the whole against each part at 200 s (p1), 100 and 250 s (p2): 0.0 ms.
  Frames at the start, the join and the end: face whole, gentle zoom. The rendered file itself was not transcribed
  again (the same timelines as the checked sound).
- **2026-12-05, delivered: `C:\Users\joaov\Downloads\Ação - editado.mp4`**, 1920x1080 HEVC 30 fps + AAC 192k,
  9:56 from 45:14 (both recordings), 249 MB. Waiting for Luiz's review.
