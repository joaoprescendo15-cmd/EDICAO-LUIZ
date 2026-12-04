# Cutting (decupagem)

Luiz's rules, from his words on 2026-12-03 [n:2026-12-03-luiz-regras-corte-zoom.md] and the review of Termostato
the same day [n:2026-12-03-revisao-termostato.md]. (person) = said by them.

C1. **Cut the raw video down to what he says once, well.** Remove the dead parts, mistakes, false starts and every
    repetition: each sentence appears once in the finished video. (person)
C2. **When he says the same thing more than once, keep the last take**: the last one spoken is the right one. If the
    last take has a slip of its own, keep the cleanest take instead. (person)
C3. **The least possible silence, between clips and inside them** ("reduza ao máximo"; "intervalo entre clipes
    muito grande, de silêncio, ou extensão inicial"): every pause of 0.3 s or more is cut, also inside a take, and
    a clip starts and ends on his voice: about 0.04 s before the first sound and 0.09 s after the last, so the gap
    heard at a cut is ~0.13 s. Never into a syllable. (person; the numbers are the agent's, from the review)
C4. **No fillers**: every "ahn", "é...", "hum" and anything that sounds like it, when it fills a gap and is not
    speech, is cut out, also in the middle of a sentence. (person)
C5. **A clip starts clean**: no repeated start ("no nosso... no nosso termostato"), no stumble, no false start
    before it, no long run-on at its end. Only the clean try of the sentence is heard. (person)
C6. **Read the finished text through for sense** ("importante fazer uma revisão de sentido do texto"): a line that
    the next clip corrects or says again ("mais uma vez reforçando" and then the sentence) is a mistake and goes;
    a cut must never break a sentence in the middle and lose its sense; a clip that does not connect to the ones
    around it goes. (person)

How (the agent's method, 2026-12-03): transcribe phrase by phrase (`tools/recording/phrases.py`; a whole-file
transcript drops repeats and fillers), pick phrases, then units and time spans to take out (`tools/cut/trim.py`), then read the
picked text in order once, as he would hear it, before rendering. A sound with no word in it, right after a word, is
often the soft end of that word ("diferen-te"): it goes only if a clip without it still ends the word whole
(2026-12-03, João).
