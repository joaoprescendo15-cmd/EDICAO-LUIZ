# capcut_writer

**In plain words:** it turns the agent's timeline into a CapCut project João can open and edit on his computer.
Every clip, sound and text sits on its own track segment, at the agent's exact times, so he can move a cut, trim a
clip or change a word in CapCut like in his own projects.

**No CapCut account, no sign-in.** CapCut keeps every project as plain files in a drafts folder on the computer; the
writer adds a new project folder there and one entry in CapCut's project list, and CapCut shows it the next time it
opens. Copied from COMENTARIO-SHORTS on 2026-10-22 (owner: João's Claude couldn't make CapCut projects because it
couldn't sign in to his account) and adapted to any computer: the drafts folder is found there
(`python tools\capcut_reader\summarize_draft.py --where`), the template is that computer's newest project with a
clip, a sound and a text, and the model files point at that computer's CapCut cache (`%CAPCUT_CACHE%`). When to use
it: `rules/7-capcut-project.md`. Below the "Verified" line, the history is COMENTARIO-SHORTS's ("the owner" there is
that repository's owner, whose projects were the models).

It is the reverse of `tools/capcut_reader/to_timeline.py`, and it uses only Python's standard library plus
ffprobe (and ffmpeg for the thumbnail).

```
python tools\capcut_writer\to_capcut.py projects\<video>\<timeline>.json --name "<video> agent" --dry-run
python tools\capcut_writer\to_capcut.py projects\<video>\<timeline>.json --name "<video> agent" --out <folder>
python tools\capcut_writer\to_capcut.py projects\<video>\<timeline>.json --name "<video> agent"
python tools\capcut_writer\remove_agent_project.py "<video> agent"     an older agent project, to the Recycle Bin
```

**Continuing his own project instead** (`continue_project.py`, 2026-10-24): when he starts the edit himself, or
corrected the agent's project, the agent's version is a copy of HIS project with the plan's texts, pictures, sounds
and zooms added, each cloned from one of his pieces (his text style, his picture box, his sound files, his zoom
keyframes), so his texts stay CapCut texts he can retype and resize. It worked better for João than `to_capcut.py`.
His project (also one downloaded from CapCut Space) is only read; the copy is written as a new local project.
```
python tools\capcut_writer\continue_project.py "<his project>" plan.json --dry-run
python tools\capcut_writer\continue_project.py "<his project>" plan.json --name "<video> agent" --keep-until 42
```
The plan's format and the look options (`--text-like`, `--top-y`, `--text-size`, `--image-like`, `--image-x`,
`--image-y`, `--image-size`, `--sounds`): its `--help`. João's values: `projects/2026-10-video-desenrolado/build_capcut.py`.

- `--template <project>`: the project to copy the look from (default: the newest one with a clip, a sound and a
  text; if none exists, João makes one in CapCut once, with any clip, sound and text).
- `--dry-run` builds the project in memory, checks it and prints a summary. Nothing is written.
- `--out <folder>` writes the project folder somewhere else, to inspect it. CapCut's folders are not touched.
- No flag: writes the project into CapCut's project folder and adds it to CapCut's project list.
- `--fps` sets the project frame rate (default: the timeline's, 30). The owner's own projects are at 60 fps and
  export at 30 (`pipeline/README.md`, section 5); `--fps 60` matches that.
- `--language` is the captions' language tag (default `en-US`).
- Overlays (`"overlays"` in the timeline: the red arrow and circle, review 4) go on their own video track above the
  captions, modelled on the owner's own arrow (`fixtures/overlay_owner_arrow.json`): the transparent PNG as a photo,
  its scale, turn and centre, CapCut's "Fade Out" animation over its last `fade_out` seconds. Sound effects are
  audio pieces like the music. The round trip compares the overlays too.
- A shot's `"background": "blur"` becomes his Canvas > Blur (`canvas_blur`, 0.0625); the timeline's `"blurs"` become
  his masked "Blur" video effect (strength 0.5, circle or rectangle mask, centre and size keyframed;
  `fixtures/blur_effect_owner.json`, from his lesson-2 project), on effect tracks right above the main video track.
  The round trip compares both (CapCut lesson 2026-10-13).
- `--captions` also writes the captions. Off by default since review 4 (2026-10-05): CapCut shows the agent's
  captions glitched (T1, below) and the owner generates his own ("just stop putting them here"). The render
  keeps its captions either way.

Every run reads the finished project back with `capcut_reader/to_timeline.py` and compares it with the timeline:
every shot's start, length, in point, speed, volume, scale and position, every audio piece, every caption word.
It prints "identical to the timeline" or lists each difference.

## The rules it keeps (AGENTS.md, "Boundaries"; `rules/7-capcut-project.md`)
- It refuses to run while CapCut is open (checked before the folder is written, and again before the project
  list is changed).
- Before changing `root_meta_info.json` (CapCut's project list) it copies it to
  `private\backups\root_meta_info.<YYYYmmdd-HHMMSS>.json` (git-ignored). It then adds exactly one entry, modelled
  on the template's own entry, inserted as text so no other byte of the file changes, and checks the result
  against the backup: the old entries and keys must be identical.
- It never changes, renames or deletes an existing project. The template is copied, never edited. A name that
  already exists (folder or list entry) is refused.
- To undo: close CapCut, delete the new project inside CapCut (or delete its folder and copy the backup back over
  `root_meta_info.json`).

## How it works
1. **Template.** An existing project on the computer gives the look (in COMENTARIO-SHORTS, `1002`): its caption template
   ("Bold text - pop-up", NT Somic Bold), its text effect and caption animation, and every bit of CapCut's
   non-media boilerplate (settings, version numbers, empty folders). One segment of each kind is copied as the
   model for new ones, with fresh ids everywhere (written the way CapCut writes them: uppercase, third group
   lowercase).
2. **Media.** Each file is measured with ffprobe (duration, size, sound or not). Paths are absolute. Each file
   gets one entry in the media panel (`draft_meta_info.json`), and each segment its own material, as CapCut does.
3. **Tracks**, in this order:
   - main video track: the shots, in order, with their in points, lengths and speeds (a 0.82x shot uses
     0.82 x its length of source); scale 1.0 is CapCut's default fit; no mirroring; the clip's own sound at the
     timeline's volume (0 = muted).
   - caption track: one caption segment per word, from `captions.words`, in the template's caption look, at
     `captions.style.y` (CapCut's units: 0 = centre, -1 = bottom edge; the owner's projects of June 2026 used
     -0.56, the same as the receipts timeline).
   - voice: the pieces alternate between two audio tracks, the way the owner lays them out (a piece's own
     `"track": 1` or `2` wins when the timeline gives one).
   - music: its own audio track.
4. **Folder.** The template folder is copied without its media and without the state that belongs to its own edit
   (compound clips in `subdraft\` and `Resources\combination\`, their keys in `crypto_key_store.dat`, the edit
   snapshot in `Timelines\<id>\attachment\patch\`, its thumbnail). The edit is written to every place CapCut
   keeps a copy (`draft_content.json`, `.bak`, `template-2.tmp`, the same in `Timelines\<id>\`), the per-edit
   bookkeeping files are emptied, and the thumbnail is the first shot's first frame.

## Limits
- **The real test is opening it in CapCut.** The writer checks the files it writes, but it cannot open CapCut's
  window. The first time, the owner opens it and says whether anything looks off.
- **Captions are one segment per word.** CapCut's own auto-captions (in `1002`) are blocks of 3 to 10 words, with
  the template showing one word at a time. One word per segment shows the same thing on screen and lets each word
  be moved on its own, but the caption track looks busier than the owner's. Grouping words into blocks is a small
  change if the owner prefers it.
- The captions are not tied to a CapCut speech-recognition task (CapCut's own have one). They behave as captions,
  but CapCut's "auto captions" panel may not treat them as its own batch.
- The width CapCut stores for each caption box is estimated from the number of letters [ASSUMED]; CapCut lays the
  text out itself.
- `draft.extra` (an encrypted file CapCut keeps) is copied from the template unchanged, because its content cannot
  be read.
- If CapCut's cache has lost the caption template or its font (it had by 2026-10-03), CapCut downloads them again
  when the project opens.
- Not written: transitions, effects, fades, flips, compound clips. The render's `master` limiter has no CapCut
  equivalent here and is left out.
- Zoom keyframes (review 6, 2026-10-06): CapCut counts a keyframe's `time_offset` on the source clip's clock, the
  shot's in point being the origin (the owner's keyframes on a shot cut from 13.0 s sat at 13.0 and 14.0 s), so the
  writer writes `in + t x speed` and the reader takes it off. A keyframed shot gets `uniform_scale.value` 1.0, as in
  the owner's own keyframed clips; with the shot's scale there (1.10), CapCut drew it at 1/1.10 of its height, black
  strips above and below [INFERRED from his screenshots]. Test `capcut_keyframe_clock`.
- The receipts clips are VP9 with Opus sound (YouTube) and HEVC (TikTok), not H.264. If CapCut shows one as
  unsupported, re-encode that file to H.264 and run again.
- `to_timeline.py` labels a voice piece "voice" only when its file name starts with "ElevenLabs", so the agent's
  `take-02.mp3` reads back as "music". The times and volumes are identical; only that label differs.

## Verified
2026-10-03, `projects/2026-10-receipts-bpa/timelines/eng.json` written as CapCut project "receipts ENG agent"
(template `1002`). Read back with `summarize_draft.py` and `to_timeline.py`: the same 14 shots on the same frames
(0-68, 69-136, ... 747-824 at 30 fps), the same in points and speeds (the 0.82x shot included), all 19 audio pieces
identical (the 18 voice pieces on the same tracks 1/2 as `voice/edit-EN-audio.json`, at 1.995; the music at 0.5
from 0.0 for 27.48 s), all 112 caption words with identical text and times, at y -0.56. `root_meta_info.json`
differs from its backup only by the new entry. Not yet opened in CapCut.

## Color and sharpness (review 2, 2026-10-04)
A shot's `"look"` (`{"saturation": 14, "brightness": 1, "sharpen": 5}`, CapCut slider units, the same field
`tools/render` uses) becomes CapCut's Adjust group on that segment: all adjust effects plus one hsl material, cloned
from the owner's own edited project (`adjust_prototypes.json`), value = slider / 100. Written and read back on
2026-10-04; whether CapCut shows the sliders at those values is [ASSUMED] until the owner opens one.

## Known problem (T1, 2026-10-05)
In CapCut 9.5 the agent's caption blocks show the template's placeholder text ("the quick brown fox") instead of
the words, one block per word or per phrase alike (`zz caption test A` and `B`, checked by the owner). The only
difference found from CapCut's own auto-captions is their `recognize_task_id`. Low priority: the renders' captions are
right and the owner regenerates captions in CapCut. Since review 4 the projects go without captions unless
`--captions` is given (owner: "if you can't really find a fix for the subtitles, just stop putting them here").
