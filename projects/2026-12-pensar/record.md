# Pensar

- Raw footage: `media/2026-12-pensar/raw.mov` (git-ignored): one recording, 1920x1080 HEVC 30 fps, AAC 48 kHz,
  31:00 (1,813,203,356 bytes; Drive id in `media/SOURCES.md`).
- Luiz's asks for this video: his rules (`rules/`), C1-C6 and Z1-Z4.

## Run log
- 2026-12-05: downloaded (plain download, size as listed; first copy deleted for room, downloaded again after
  O Último Começo was delivered). Sound 16 kHz -> `tools/recording/phrases.py` (small model): 237 phrases, 25 min.
- The lesson: the old filter (P3-P24), confirmation bias and its examples (P32-P49), the girl offering her
  services and the self-fulfilling prophecy (P50-P81), back to the 5-day experiment (P86-P111), the farewell
  exercise (P118-P119), fact vs interpretation (P127-P160), metacognition (P167-P188), the checkpoint and daily
  life (P197-P222), the next lesson (P229-P236). P189-P195 are noise the model filled with repeats.
- Takes (`media/2026-12-pensar/keep.txt`, each with its reason): the last clean take of each line. Choices worth
  noting: P43 (feio/lindo) over P41 (preguiçoso): the later example, and P44-P48 go on with "feio"; P54 ("Vamos
  supor que uma menina") over P51 ("Pense numa pessoa"): the later framing; P80 over P79 ("só pra reforçar mais uma
  vez", C6); P97 is the last of 11 tries of "faz sentido ... desconfiança inconsciente" (it drops "não julgar",
  which only earlier tries have).
- Inside the takes (`remove.txt`): false starts ("Vamos supor que uma menina...", "Então ela manda a primeira...",
  "O filtro. O filtro", "Tu tem um histórico de... tu", "A diferença, a diferença"), "sem obrigatoriamente, sem
  necessariamente" -> "sem necessariamente", fillers "eh"/"ahn"/"é". Each time cut checked by transcribing ~4 s with
  and without (`media/2026-12-ultimo-comeco/filler_cuts.py`). 2 no-word sounds: can go.
- `trim.py build --keep --zoom`: 67 pieces, 9:12 (552.0 s) from 31:00.
- 2026-12-05: rendered, 9:12, sound and picture 552.0 s both. Output transcribed again phrase by phrase: 4
  suspects, each heard in context (~8 s of the output): "tá? Ahn, porque" (4:53): the only sound between "faz
  sentido" and "Porque" is the 0.12 s "tá?", no filler (the model's); "É, tu não precisa" (6:21) and "Trump se
  isa... Você não precisa" (7:27): clean in context; "check point, é não deixa" (8:00): "É, não" is said in 0.37 s
  with no dip between them; the cut is at the only dip (1586.03-1586.04), and cutting later (to 1586.08-1586.16)
  changes nothing the model hears; kept as is (a short "é" may still be heard before "não").
- **2026-12-05, delivered: `C:\Users\joaov\Downloads\Pensar - editado.mp4`**, 1920x1080 HEVC 30 fps, 9:12.
  Raw deleted for room (on the Drive). Waiting for Luiz's review.
- 2026-12-05 (found on Sentir): the `trim.py` tail bug left the first ~0.07-0.10 s of three cut fillers in this
  render: before "deixou a tarefa" (src 1255.5), "não deixa" (1585.8, the "é não deixa" heard at 8:00) and
  "quanto mais" (1700.3). The fixed build changes only those 3 piece ends. Not rendered again yet (the raw was
  deleted for room): to redo, download the raw again and render `tl.json` built with the fixed `trim.py`.
- 2026-12-05, redone: `tl.json` built again with the fixed `trim.py` (same keep/remove); it differs from the
  delivered cut only at the edges named above. Each changed splice transcribed from the timeline before rendering
  (`media/2026-12-sentir/tl_listen.py`): clean. Raw downloaded again, rendered, deleted; **the file in Downloads
  replaced** (same name). Waiting for Luiz's review.
