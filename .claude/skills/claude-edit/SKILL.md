---
name: claude-edit
description: Edit a raw talking-head clip (Aziz's Arabic property reels) into a finished vertical reel with the Claude Edit tool in video-editor/ - transcribe, cut pauses and retakes, storyboard beats with hook, captions, numbers and end card, render beat by beat with HyperFrames, and save the look as a template. Use when the user says /claude-edit, مونتاج بالأداة, "edit this clip", or drops a clip in video-editor/raw/.
---

# Claude Edit

The tool lives in `video-editor/`. One script, `editor/ce.py`, runs every step; three browser pages
(rough cut, storyboard, editor) let the user adjust what you did. Run commands from `video-editor/`,
one command per call, exactly as written here (no `cd ... &&`, no chains).

The five steps, in order. Do not skip one: each step's output is the next one's input.

## 1. Setup

```
python editor/ce.py doctor
```

Needs ffmpeg, Node 22+, faster-whisper and `npm install` done in `video-editor/` (HyperFrames, GSAP,
the Tajawal font). If something is missing, say what and stop. Folders: `raw/` (the user's clips),
`references/` (reels they want to look like), `broll/` (cutaway clips), `projects/` (one per video).

Start a project from the user's clip (short name, Latin letters):

```
python editor/ce.py new <name> raw/<clip.mp4>
```

## 2. Rough cut

```
python editor/ce.py transcribe <name>
```

Then **proofread `projects/<name>/transcript.json` yourself**. Whisper gets Saudi dialect, names of
districts and numbers wrong. Fix each word's `w` text; keep its `s`/`e` times. Never add words that
were not said. Add `"proofread": true` at the top level when done.

```
python editor/ce.py roughcut <name>
```

It cuts every pause longer than `--pause` (default 0.45 s) and every retake (a phrase that the next
phrase says again: the later take is kept). Read the `retake cut` lines it prints and check each one
against the transcript: a repeated phrase said on purpose for emphasis must stay (set its `keep` to
true in `cut.json`). If the cut feels rushed, run it again with `--pause 0.6 --pad 0.18 --force`.

## 3. Storyboard

```
python editor/ce.py storyboard <name>
```

It splits the kept speech into beats of 3 to 7.5 s, makes `storyboard.json`, and renders a preview
still of each beat to `projects/<name>/stills/`. Then you write the storyboard. For each beat:

- `type`: `hook` (first beat: gold-bordered headline pill at the top), `caption` (captions only),
  `stat` (a big number that counts up, with `label` and `suffix` such as م²), `lowerthird`
  (`headline` = name, `label` = title), `endcard` (logo, WhatsApp button, phone, FAL licence).
- `headline`: hook text, 7 words or fewer, from what the person says or what the user gave you.
- `keywords`: words to colour gold in the captions (district names, prices, sizes).
- `number`, `suffix`, `label`: only numbers the person actually said or the user gave you.
- `broll`: a file name in `broll/` to show over the speaker (the voice keeps playing).
- `notes`: the user may write requests here from the browser. Read every `notes` field and do what it
  asks, then clear it.

**Facts:** every number, price, size, district and licence on screen must come from the transcript
or from the user. Never invent a price or a "fact". If the hook needs a fact you do not have, ask.

Run `python editor/ce.py storyboard <name>` again to remake the stills after your changes, then
**look at every still** (Read the PNGs) before going on: text fits, nothing covers the face,
Arabic reads right to left, gold keywords are right.

## 4. Editor and render

```
python editor/ce.py render <name>
```

Each beat is its own HyperFrames composition (`projects/<name>/build/<beat>/index.html`) rendered to
`cache/beats/<hash>.mp4`; the beats are then joined into `projects/<name>/out/<name>.mp4`. A beat
re-renders only when something in it changed; the rest print `kept`. To try one beat without joining:
`python editor/ce.py render <name> --only b03`.

After the render, pull 4 to 6 frames from the final video with ffmpeg and look at them, and check its
length with ffprobe. Tell the user which frames you looked at and what you only checked by machine.

For the user to adjust by hand, start the pages (runs until stopped; stop it when they are done):

```
python editor/ce.py serve <name>
```

- `http://127.0.0.1:8765/roughcut.html`: waveform timeline, click a block, K keeps or cuts it, drag
  an edge to move a cut, "Play the cut" previews with the cuts, Save.
- `/storyboard.html`: a card per beat with its still; edit, save, remake previews.
- `/editor.html`: each beat's rendered clip with its fields; "Save & render this beat" re-renders only
  that beat; "Render the whole video" joins everything.

## 5. Make it reusable

At the end of every video, ask the user whether this look should become a template. If yes:

```
python editor/ce.py save-template <name> <template-name>
```

It copies the current template (fonts, colours, captions, motion, brand) to
`editor/templates/<template-name>/`. Edit its `style.json` for the new look. Use it for the next
video with `python editor/ce.py new <name> raw/<clip.mp4> --template <template-name>`.

The default template `samat` holds Samat Alsakan's brand: navy and gold, Tajawal, phone 0555282922,
FAL 1100304235. Check these against the user's current details before each video that shows them.

## Rules

- Never upload, post or share the video without the user's yes in chat.
- Keep the user's raw clips: the tool copies them into the project and never changes `raw/`.
- `projects/*/cache`, `build`, `out` and the copied source are large: they are git-ignored. Do not
  commit media.
- If a render fails, read the last lines it prints; `npx hyperframes check projects/<name>/build/<beat>`
  explains composition errors.
