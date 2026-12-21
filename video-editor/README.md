# Claude Edit: video editor for Samat property reels

A local editor that turns a raw talking-head clip into a finished vertical reel (1080x1920). It follows the 5 steps from the "Build your Claude video editor" reel:

| Step | What it does | Command / page |
|---|---|---|
| 1. Setup | Uses HyperFrames, faster-whisper, FFmpeg and Playwright. Folders: `raw/`, `references/`, `broll/` | `npm install`, then `python editor/ce.py doctor` |
| 2. Rough cut | Transcribes the clip, cuts pauses and repeated takes, and shows a timeline you can adjust | `transcribe`, `roughcut`, then the page `roughcut.html` |
| 3. Storyboard | Splits the cut into beats (hook, numbers, captions, end card) with a preview still for each | `storyboard`, then the page `storyboard.html` |
| 4. Editor | Renders each beat on its own and caches it, so a change re-renders only that beat | `render`, then the page `editor.html` |
| 5. Skill & template | Claude runs it all with `/claude-edit`. The look (fonts, colours, captions, motion) is saved as a template | `save-template` |

## Quick start

```
python editor/ce.py new villa raw/my-clip.mp4
python editor/ce.py transcribe villa
python editor/ce.py roughcut villa
python editor/ce.py storyboard villa
python editor/ce.py render villa
python editor/ce.py serve villa
```

Then open http://localhost:8765. The finished video is saved to `projects/villa/out/villa.mp4`.

The `samat` template uses the Tajawal font, navy and gold colours, the Samat logo, the phone number, WhatsApp and the FAL licence on the end card.

Video files (`raw/`, `broll/`, `references/`, `projects/`) are not committed to git.
