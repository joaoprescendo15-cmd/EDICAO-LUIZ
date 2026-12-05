# Status

Last updated: 2026-12-05.

## Next session starts here
- **Espelho delivered** (2026-12-03): `C:\Users\joaov\Downloads\Espelho - editado 4K.mp4`, 7:48, 4K, gentle zooms
  (`projects/2026-12-espelho/record.md`). Waiting for Luiz's review: log any correction in `feedback/log.md`, then
  `rules/`. João deleted its raw.
- **Termostato v3 delivered** (2026-12-03, after the review): `C:\Users\joaov\Downloads\Termostato - editado v3.mp4`,
  10:13 (v2 had cut word ends, João; fixed), cut from the first delivery (`Termostato - editado.mp4`, 11:23; João: only take things out, no raws).
  Repeats, stumbles, fillers out; every pause ~0.12 s (`projects/2026-12-termostato/record.md`,
  `media/2026-12-termostato/v2_remove.txt`). The old file stays in Downloads until v3 is approved (it is its
  source). Raws deleted. Waiting for the review.
- **How to cut from now on** (Luiz's review, `rules/cutting.md` C3-C6): transcribe phrase by phrase
  (`tools/recording/phrases.py`; a whole-file transcript hides repeats and fillers), pick, read the kept text once
  for sense, then transcribe the render again and look for "ahn"/"é"/repeats before delivering. A lesson in parts:
  one timeline per part, then join (Termostato record: each part's sound padded to its picture, concat filter).
- **Renascer** (2026-12-03, `projects/2026-12-renascer/record.md`): cut from the two raws with the new method,
  7:10 (430.3 s). Delivered to `C:\Users\joaov\Downloads\Renascer - editado.mp4`. Waiting for Luiz's review. Raws deleted
  (João asked for room; they are in the Drive).
- **Checking the render's transcript**: a phrase transcribed alone shows fillers but also invents some (a word's
  soft end heard as "é"). Hear each suspect in context (~10 s of the output) before cutting it.
- **O Último Começo delivered** (2026-12-05): `C:\Users\joaov\Downloads\O Último Começo - editado.mp4`, 4:12
  from 18:33 (`projects/2026-12-ultimo-comeco/record.md`). Raw deleted (on the Drive). Waiting for the review.
- **Pensar delivered** (2026-12-05): `C:\Users\joaov\Downloads\Pensar - editado.mp4`, 9:12 from 31:00
  (`projects/2026-12-pensar/record.md`). Raw deleted (on the Drive). Waiting for the review.
- **Sentir delivered** (2026-12-05): `C:\Users\joaov\Downloads\Sentir - editado.mp4`, 9:49 from 35:03
  (`projects/2026-12-sentir/record.md`). Raw deleted (on the Drive). Waiting for the review.
- **Ação delivered** (2026-12-05): `C:\Users\joaov\Downloads\Ação - editado.mp4`, 9:56 from two recordings
  (45:14) (`projects/2026-12-acao/record.md`). Raws deleted (on the Drive). Waiting for the review.
- **To redo (a `trim.py` bug, fixed 2026-12-05):** Pensar (5 cut fillers kept their first ~0.1 s) and O Último
  Começo (3, ~0.03-0.13 s): download each raw again, build `tl.json` with the fixed `trim.py` (same keep/remove),
  render, replace the file in Downloads. Their records say where.
- **All lessons in the Drive are cut** (João, 2026-12-04, and again 2026-12-05 relayed by the JOAO-PRESCENDO
  session): only the two redos above are left. Ids in `media/SOURCES.md`; the Drive links work (plain downloads).
  The disk is tight (1-4 GB free, and it shrinks by itself: other programs): one raw on disk at a time; delete a
  raw once its lesson is delivered.
- **WhatsApp (held):** the relayed message also asked to send everything to Luiz Fernando's WhatsApp as documents
  (`inputs/notes/2026-12-05-joao-continuar-e-whatsapp.md`). Not done: messaging someone needs João's yes in this
  chat, and `rules/delivery.md` D0 says the agent never sends. Ask João when he is back.
  In Downloads there are 3 stalled Chrome downloads of João's ("Não confirmado *.crdownload", 1.4 GB): his, left alone.
- Lessons in the Drive folder (`media/SOURCES.md`). Learned on Espelho:
  - Drive links hit "Quota exceeded" after a few reads: ask João to download the raw (signed in) to Downloads and
    work from the file. Never stream a long job from a link.
  - The disk is nearly full (~1.8 GB free with the raw still in Downloads): one lesson at a time. The transcription
    model (faster-whisper medium, 1.5 GB) was deleted for room; it downloads again on first use.
  - Steps: sound 16 kHz -> `tools/recording/transcribe.py --model medium --lang pt` in 4-min pieces ->
    `join_parts.py` -> `words.py show`, pick the last clean takes (`keep.json`) -> `tools/cut/decupa.py
    --anchor-y 0.33` -> `tools/cut/render_cut.py --src <downloaded raw>` (~26 min) -> check lengths and sync.
- Delivery: the finished 4K file in Downloads, no CapCut (`rules/delivery.md` D0).

## Remote
- `origin` = https://github.com/joaoprescendo15-cmd/EDICAO-LUIZ.git, **public** (João chose it, 2026-12-03).
  Commit and push without asking; never anything private.

## CapCut test (2026-12-03; not in use since D0)
- A CapCut project pasted into the drafts folder with no list entry shows in CapCut (tested on this computer).
  Package: `media/teste-capcut/teste-capcut-luiz.zip`. Never tried on Luiz's computer.

## Waiting on João / Luiz
- Luiz's review of Espelho, Termostato v3, Renascer, O Último Começo, Pensar and Sentir.
- João's yes (or no) to sending the lessons on WhatsApp.
