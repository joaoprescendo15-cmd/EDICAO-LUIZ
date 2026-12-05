# O Último Começo

- Raw footage: `media/2026-12-ultimo-comeco/raw.mov` (git-ignored): one recording, 1920x1080 HEVC 30 fps, AAC 48 kHz,
  18:33 (1,085,009,399 bytes; Drive id in `media/SOURCES.md`).
- Luiz's asks for this video: his rules (`rules/`), C1-C6 and Z1-Z4.

## Run log
- 2026-12-05: João (relayed by the JOAO-PRESCENDO session, `inputs/notes/2026-12-05-joao-continuar-e-whatsapp.md`):
  go on with the lessons still to do. The Drive link answered normally again (the quota of 2026-12-04 was over):
  one plain download, 1,085,009,399 bytes, same as listed.
- 2026-12-05: sound 16 kHz -> `tools/recording/phrases.py` (small model).
- 2026-12-05: Pensar's raw downloaded meanwhile (1,813,203,356 B, 31:00), but the disk fell to 0.3 GB free (it had
  6.8 GB before both downloads; ~3.5 GB went elsewhere, not this repository). Pensar's raw deleted again (it is on
  the Drive): 2.0 GB free. One lesson on disk at a time.
- 2026-12-05: 137 phrases (small model, ~20 min). The lesson: intro (P1-P18), the two things to follow (the action
  P41, the checkpoint P53), the optional 10-minute exercise (P54-P60), sending the checkpoint to someone (P62), a
  missed day (P76-P78), the goal of 12-14 days (P86), watching the next lessons meanwhile (P92), marking the first
  action in the planner (P107-P115), the name of the lesson (P121, P130), goodbye (P136). Many tries of each line:
  23 for the first thing, 12 for the checkpoint, 14 for "E muito importante", 14 for the planner.
- Takes (`media/2026-12-ultimo-comeco/keep.txt`, each with its reason): the last clean take. Not the last: none
  with a slip worse than the cuts below fix. Left out on purpose: P84 (an aside), P87 (a loose start), P117 (broken
  off); P85 says "12 dias de propósito" (P86 has "dois dias").
- Inside the takes (`remove.txt`): fillers "eh"/"é" glued to words cut at the dips around them, each checked by
  transcribing ~4 s with and without the cut (`media/2026-12-ultimo-comeco/filler_cuts.py`; the model's word times
  were off for these, so a word cut by trim.py fell outside them); repeated starts ("A meta aqui do, a meta aqui do
  experimento é", "Eu te recomendo, eu te recomendo", "Então, a partir de agora, então a partir de agora"); in P76
  "porque senão tu nunca vai conseguir manter a constante, tu sempre vai recomeçar ... e daí tu nunca vai
  conseguir de fato manter a constante nos 14 dias" the first "nunca vai conseguir manter a constante" out (said
  twice in one sentence, C1). 3 no-word sounds: all "can go" (`trim.py nowords`).
- `trim.py build --keep --zoom`: 44 pieces, 4:13 (253.1 s) from 18:33. Kept text read through once for sense (C6).
- 2026-12-05: rendered (`render_cut.py --anchor-y 0.33`), 4:13, sound and picture 253.13 s both. Output transcribed
  again phrase by phrase: 2 suspects. "É, e se tu quiser" (2:06): in the raw it is "E se tu quiser", a real word
  (cutting it gave "Se quiser": kept). "É..." before "A meta" (2:30): the "a" left from the false start stood alone
  with 0.44 s of silence after it; that pause cut (T 727.87-728.23). Rendered again: 4:12.8, 252.83 s both;
  heard in context: "caso isso aconteça. A meta aqui do experimento é executar de 12 a 14 dias".
- **2026-12-05, delivered: `C:\Users\joaov\Downloads\O Último Começo - editado.mp4`**, 1920x1080 HEVC 30 fps
  like the raw, 4:12, 119 MB. Raw deleted for room (it is on the Drive). Waiting for Luiz's review.
- 2026-12-05 (found on Sentir): the `trim.py` tail bug kept ~0.03 s before the cut "eh" at src 405.8 and ~0.07 s
  at 732.6 (before the cut "eh, isso é um número"). The output check heard nothing there; not rendered again.
- 2026-12-05, redone: `tl.json` built again with the fixed `trim.py` (same keep/remove); it differs from the
  delivered cut only at the edges named above. Each changed splice transcribed from the timeline before rendering
  (`media/2026-12-sentir/tl_listen.py`): clean. Raw downloaded again, rendered, deleted; **the file in Downloads
  replaced** (same name). Waiting for Luiz's review.
