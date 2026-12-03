# Status

Last updated: 2026-12-03.

## Next session starts here
- **Espelho delivered** (2026-12-03): `C:\Users\joaov\Downloads\Espelho - editado 4K.mp4`, 7:48, 4K, gentle zooms
  (`projects/2026-12-espelho/record.md`). Waiting for Luiz's review: log any correction in `feedback/log.md`, then
  `rules/`. João deleted its raw.
- **Termostato delivered** (2026-12-03): `C:\Users\joaov\Downloads\Termostato - editado.mp4`, 11:23, 1080p (its
  raws are 1080p), from 3 parts (39 min). `projects/2026-12-termostato/record.md`. Raws deleted (João's yes);
  4.6 GB free. Transcribed with faster-whisper small (medium is not on disk); a lesson in parts: one timeline per
  part, then join (the record's last entry: each part's sound padded to its picture, concat filter). Waiting for
  Luiz's review.
- **Renascer next** (one file, 0.4 GB): ask João to download it to Downloads.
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
- Luiz's review of Espelho and Termostato.
