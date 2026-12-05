# Sentir

- Raw footage: `media/2026-12-sentir/raw.mov` (git-ignored): one recording, 1920x1080 HEVC 30 fps, AAC 48 kHz,
  35:03 (2,050,898,121 bytes; Drive id in `media/SOURCES.md`).
- Luiz's asks for this video: his rules (`rules/`), C1-C6 and Z1-Z4.

## Run log
- 2026-12-05: downloaded (plain download, size as listed). `phrases.py` (small model): 383 phrases, ~30 min.
  The roughest raw so far: many tries per line, long fillers ("Ahn, é..."), and one 60-s stretch (16:06-17:11)
  with no pause long enough to split it, which the model wrote as one phrase ending in made-up text.
- The lesson: what you feel (P1-P7), the savanna and why fear exists (P15-P46), the brain predicts (P52-P81),
  new experiences and violation of expectation (P85-P105), the man who has to call clients (P120-P146), fear comes
  back (P174-P179), emotions are not enemies, the third way (P184-P249), learning from emotion before it takes
  over (P285-P312), in the experiment (P320-P328), the triad act/think/feel (P348-P351), confidence comes from
  acting (P358-P362), there will be bad days, next lesson (P373-P382).
- Takes (`media/2026-12-sentir/keep.txt`, each with its reason): the last clean take of each line. Left out:
  P97/P99 "É mais ou menos o que a gente já viu ali" (said twice, broken off both times, does not connect); P159,
  P162, P210, P217 (asides); P253-P283 (earlier tries of what P285 says whole).
- The 60-s stretch (U410): spliced by time: kept "Tu precisa parar de tratar tuas emoções como tuas inimigas ...
  tanto o anestesiar quanto o resistir", the third "Quando tu foge" and the second "E quando tu briga"; cut the
  earlier tries and the closing "O que tu precisa entender aqui é que as emoções têm uma função" (P213 says it
  after the question, C1). The splice transcribed whole before building (`media/2026-12-sentir/splice_check.py`).
- Inside the takes (`remove.txt`): fillers "é"/"eh"/"É," at the dips, each checked with and without
  (`filler_cuts.py`); for "eh, tu já começa" (6:42) and "é, só vai mudar" (25:45) several end points were tried
  so "tu" and "só" stay. Repeated starts ("Na teoria, na teoria", "Tu não precisa, tu não precisa", "E agora, e
  agora", "Isso não significa, mas isso não vai significar"). No-word sounds: checked; the ones before a take's
  first word or after its last cut too; U222 kept (the end of "à prova").
- `trim.py build --keep --zoom`: 78 pieces, 9:53 (593.1 s) from 35:03.
- 2026-12-05: rendered, 9:53. Output transcribed again: "é"/"eh" still heard at 5 cut fillers (0:18, 0:19, 1:46,
  2:12, 8:09). Cause, a bug in `trim.py build`: the tail (0.09 s) and the reach to soft sounds of the unit before
  a cut filler ran past the cut's start, so the filler's first 0.05-0.15 s stayed. Fixed in `trim.py`: a piece's
  head and tail never reach into a removed span or a removed/unkept unit. Also cut: U228 ("quando aquilo" twice;
  U229 holds the whole line) and U468 (a short sound heard as "É..." before "Isso não significa"; U469 holds
  "Isso"), both spliced and transcribed before. Rebuilt and rendered again.
- 2026-12-05: the second render still had "é" at 3 spots: the first fix measured from the piece end after its
  reach, not from the kept voice (fixed: from the voice), and 3 cut ends were inside the filler's tail (moved after
  reading the loudness: 27.90, 402.44, 1702.84). Each splice transcribed from the timeline before rendering
  (`media/2026-12-sentir/tl_listen.py`). Third render 9:49 (589.63 s both); output transcribed again: no filler,
  no repeat left.
- **2026-12-05, delivered: `C:\Users\joaov\Downloads\Sentir - editado.mp4`**, 1920x1080 HEVC 30 fps, 9:49.
  Raw deleted for room (on the Drive). Waiting for Luiz's review.
