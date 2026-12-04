# Feedback log

Every correction, newest first.

## 2026-12-03 - Termostato v2: "diferente" cut at 7:57 (João)
[n:2026-12-03-revisao-termostato.md] "no momento 7:57 que cortou 'diferente'". Cause: the agent took out short
sounds with no word in them as fillers; seven were the soft end of the word before ("diferen-te", "desconfor-to",
"difícil"). Rule unchanged (C3: never into a syllable); method in `rules/cutting.md`: a no-word sound right after a
word is checked on a clip with and without it before it goes.

## 2026-12-03 - review of Termostato (in the chat on João's computer)
[n:2026-12-03-revisao-termostato.md] "Está com os cortes certos e a linha de raciocínio conectada, mas tem algumas
repetições e vícios de linguagem". Lasting points, applied in `rules/cutting.md`:
- Fillers out: "todas as vezes que falar o vício 'ahn' e coisas que soarem parecido" -> C4.
- Gaps: "o intervalo entre cortes tá meio grande, reduza ao máximo"; "todos os clipes estão com o intervalo entre
  clipes muito grande, de silêncio, ou extensão inicial"; a long silence inside a clip (5:46) -> C3 (silence inside
  a clip is cut too; head + tail ~0.13 s, was ~0.16 s plus pauses up to 0.45 s kept inside pieces).
- Repeated starts and stumbles at a clip's start (0:15, 1:08, 3:30, 4:17, 5:24, 8:40, 11:05), "então vamos supor"
  three times, "depois a gente vai mapear" three times -> C5.
- "importante fazer uma revisão de sentido do texto": a line the next clip corrects ("mais uma vez reforçando") is
  a mistake -> C6.
- Why they got through: the whole-file transcript (faster-whisper small) drops repeats and fillers, so they were
  not in the text the takes were picked from. Now each phrase is transcribed alone (`tools/recording/phrases.py`).
For this video only: cut every clip starting with "e o engraçado"; 1:05 "então basicamente tu tem uma faixa" (loose
clip) out; 8:49 a cut in the middle of a clip cut speech and sense.

## 2026-12-03 - zooms too strong (João, before the first render of Espelho)
"o vídeo não precisa dar um zoom tão brutal, sem ficar muito perto do rosto ... é pra ser algo apenas progressivo
pra dar uma sensação de movimento ao vídeo" [n:2026-12-03-joao-zoom-suave.md]. Applied: `rules/zooms.md` Z2 (was
+4.5% to +10%, João's long-video scheme) -> at most +4%, about +0.3% a second.
