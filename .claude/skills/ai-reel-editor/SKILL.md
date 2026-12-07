---
name: ai-reel-editor
description: Turn one raw talking-head video into a finished captioned reel, locally and for free. Transcribes with whisper.cpp (word timestamps, English/Arabic/mixed), cuts pauses and false starts with FFmpeg, burns in .ass captions in one of 10 styles (S1-S10), crops to 9:16 or 16:9 and levels audio to -14 LUFS. Use when the user says "edit raw/<file> in S<number>", asks to cut pauses, caption a talking video, make a reel/TikTok/Short from a raw clip, or asks to set up the reel editor. Arabic triggers include مونتاج، كابشن، قص السكتات.
---

# AI reel editor

From the "AI Reel Starter Pack". You turn one raw talking video into a clean, captioned reel. The user is not technical: explain things in one or two plain sentences, keep a task list, and never ask them to edit code. Answer in the language they write in (Arabic or Egyptian Arabic gets Arabic back; keep tool names in English).

The kit rules in `CLAUDE.md` still apply where they fit: ask before installing, plain commands one per call, never spend money or upload, never delete files you did not create, and be honest about what you looked at by eye versus only checked by machine.

**Files** (`.claude/skills/ai-reel-editor/`):
- `references/STYLES.md`: the 10 caption styles (font size, colours, words per line, position, pause value). Read it before every edit.

**Folders** (in the project folder, created on first setup):
- `raw/`: the user's clips.
- `exports/`: finished reels, named `<video name>-<style code>.mp4`.
- `.reels/whisper/`: whisper.cpp binary (if downloaded) and `models/`. Working files for a job (transcripts, cut lists, `.ass` files) go in `.reels/work/<video name>/`.

## Step 1: check and install (first time, or when a tool is missing)

Ask the user once before installing anything, listing exactly what will be installed.

- Detect the OS. Check for `ffmpeg` and `whisper-cli` (whisper.cpp).
- **Windows:** install FFmpeg with winget (`Gyan.FFmpeg`), then refresh PATH in the same shell from the registry instead of asking for a restart. Download the official prebuilt whisper.cpp Windows x64 release from github.com/ggml-org/whisper.cpp/releases into `.reels/whisper/`.
- **macOS:** install Homebrew if missing, then `brew install ffmpeg whisper-cpp`.
- **Linux:** use the system package manager for FFmpeg; build or install whisper.cpp from github.com/ggml-org/whisper.cpp.
- Download the model `ggml-large-v3-turbo-q5_0.bin` from huggingface.co/ggerganov/whisper.cpp into `.reels/whisper/models/` (about 550 MB; works for English, Arabic and mixed speech). With less than 8 GB RAM use `ggml-small.bin` instead and tell the user captions will need more checking.
- Create `raw/` and `exports/`.
- Tell the user it is ready and ask them to put their video in `raw/`.

Install only from official sources (winget, Homebrew, the GitHub and Hugging Face pages above). If something fails, fix it yourself first; only ask the user when they must click or decide something.

## Step 2: pick the style

- If the user already gave a code (for example `S3`), use it. Otherwise read `references/STYLES.md` and show the 10 styles, one line each, with their codes.
- Ask one question: is the video 9:16 (Reels/TikTok) or 16:9 (YouTube)? Default 9:16.

## Step 3: edit

1. **Transcribe** with `whisper-cli` using word timestamps (`-ml 1` or the full JSON output). Language auto, or the one the user names. If Arabic and English are mixed, keep every word in the language it was said in: never translate or transliterate.
2. **Check words with the user.** Show any words that look wrong or unclear in ONE list and ask for corrections before captions are made. Never guess names or brand words.
3. **Cut** pauses longer than the style's pause value and any repeated false starts, with FFmpeg (trim + concat of the kept parts, audio and video together). Keep 0.08 s of padding around each word so nothing sounds clipped.
4. **Captions:** re-time the words to the cut video and build an `.ass` subtitle file in the chosen style (font, size, colours, position, words per line, highlight). Keep captions inside the safe area: not in the top 12% or bottom 20% of a 9:16 frame, and never over the face. Make sure no Arabic letters are clipped (give the line enough height and margin).
5. **Export:** burn the captions in with FFmpeg, scale/crop to 1080x1920 (or 1920x1080), H.264 + AAC, loudness normalised to -14 LUFS, into `exports/<video name>-<style code>.mp4`.
6. **Look at it:** pull 3 still frames from the export and look at them yourself: captions readable, not covering the face, nothing cut off. Fix and re-export if needed.
7. **Hand over:** show the user the finished video, tell them what you checked by eye and what only by machine. Ask what to change and apply only that.

## Step 4: next time

After the first successful setup, write `HOW-TO-USE.md` in the project folder: drop a clip in `raw/`, open this folder in the Code tab, type `edit raw/<file> in S<number>`.
