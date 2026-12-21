#!/usr/bin/env python3
"""Claude Edit: a beat-by-beat video editor for talking-head property reels.

Five steps, one command each (run from the video-editor folder):

  1. setup       python editor/ce.py doctor
                 python editor/ce.py new <name> raw/<clip.mp4>
  2. rough cut   python editor/ce.py transcribe <name>
                 python editor/ce.py roughcut <name>
  3. storyboard  python editor/ce.py storyboard <name>
  4. editor      python editor/ce.py render <name>          (only changed beats re-render)
                 python editor/ce.py serve <name>           (rough-cut player, storyboard, editor in the browser)
  5. template    python editor/ce.py save-template <name> <template-name>

Everything a project makes lives in projects/<name>/.
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EDITOR = ROOT / "editor"
PROJECTS = ROOT / "projects"
TEMPLATES = EDITOR / "templates"
WEB = EDITOR / "web"
BROLL = ROOT / "broll"
RENDERER_VERSION = "2"  # bump when the HTML builder changes in a way that should invalidate every cached beat

HF_ENV = dict(
    os.environ,
    HYPERFRAMES_NO_TELEMETRY="1",
    DO_NOT_TRACK="1",
    HYPERFRAMES_NO_UPDATE_CHECK="1",
    HYPERFRAMES_SKIP_SKILLS="1",
)


# ---------------------------------------------------------------- helpers

def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def load(p, default=None):
    p = Path(p)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def save(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def sha(obj):
    return hashlib.sha1(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-25:]
        die(f"command failed: {' '.join(map(str, cmd[:4]))} ...\n" + "\n".join(tail))
    return r


def npx():
    exe = shutil.which("npx") or shutil.which("npx.cmd")
    if not exe:
        die("npx not found: install Node.js 22 or newer")
    return exe


def probe(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
             "-of", "json", str(path)])
    info = json.loads(r.stdout)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    return {
        "duration": float(info.get("format", {}).get("duration", 0) or 0),
        "audio": any(s.get("codec_type") == "audio" for s in streams),
        "width": v.get("width"),
        "height": v.get("height"),
    }


def proj_dir(name):
    d = PROJECTS / name
    if not (d / "project.json").exists():
        die(f"no project '{name}' (make one with: python editor/ce.py new {name} raw/<clip.mp4>)")
    return d


def style_for(project):
    name = project.get("template", "samat")
    s = load(TEMPLATES / name / "style.json")
    if s is None:
        die(f"template '{name}' not found in editor/templates")
    return s


def fmt_t(t):
    return f"{t:.3f}".rstrip("0").rstrip(".") or "0"


# ---------------------------------------------------------------- arabic text

AR_MARKS = re.compile(r"[\u0617-\u061A\u064B-\u0652\u0670\u0640]")


def norm(word):
    w = AR_MARKS.sub("", word)
    w = re.sub("[إأآٱ]", "ا", w)
    w = w.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    w = re.sub(r"[^\w]", "", w)
    return w.lower()


FILLERS = {"ام", "امم", "اممم", "ممم", "اه", "ااه", "ااا", "اا", "eh", "uh", "um", "umm", "hmm", "erm"}


# ---------------------------------------------------------------- step 1: setup

def cmd_doctor(_a):
    ok = True
    for tool in ("ffmpeg", "ffprobe", "node"):
        path = shutil.which(tool)
        print(f"  {'ok ' if path else 'MISSING'} {tool:15} {path or ''}")
        ok &= bool(path)
    try:
        import faster_whisper  # noqa: F401
        print("  ok  faster-whisper")
    except ImportError:
        print("  MISSING faster-whisper   pip install faster-whisper")
        ok = False
    hf = ROOT / "node_modules" / "hyperframes"
    print(f"  {'ok ' if hf.exists() else 'MISSING'} hyperframes     {'' if hf.exists() else 'run: npm install'}")
    ok &= hf.exists()
    try:
        r = subprocess.run([npx(), "playwright", "--version"], capture_output=True, text=True, cwd=ROOT, timeout=60)
        print(f"  {'ok ' if r.returncode == 0 else 'MISSING'} playwright      {r.stdout.strip()}")
    except Exception:
        print("  ?   playwright      (only used for checking frames; hyperframes brings its own browser)")
    for f in ("raw", "references", "broll", "projects"):
        (ROOT / f).mkdir(exist_ok=True)
    print("  ok  folders         raw/ references/ broll/ projects/")
    print("ready" if ok else "something is missing: see above")
    return 0 if ok else 1


def cmd_new(a):
    src = Path(a.video).expanduser().resolve()
    if not src.exists():
        die(f"video not found: {src}")
    d = PROJECTS / a.name
    if (d / "project.json").exists() and not a.force:
        die(f"project '{a.name}' already exists (use --force to replace its source)")
    d.mkdir(parents=True, exist_ok=True)
    dest = d / ("source" + src.suffix.lower())
    if src != dest:
        shutil.copy2(src, dest)
    info = probe(dest)
    save(d / "project.json", {
        "name": a.name,
        "source": dest.name,
        "template": a.template,
        "language": a.language,
        "created": time.strftime("%Y-%m-%d %H:%M"),
        "sourceInfo": info,
    })
    print(f"project {a.name}: {dest.name}, {info['duration']:.1f}s, {info['width']}x{info['height']}, "
          f"audio={'yes' if info['audio'] else 'no'}")


# ---------------------------------------------------------------- step 2: rough cut

def cmd_transcribe(a):
    d = proj_dir(a.name)
    project = load(d / "project.json")
    src = d / project["source"]
    from faster_whisper import WhisperModel
    print(f"transcribing with faster-whisper '{a.model}' ({project.get('language') or 'auto'}) ...")
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    # decode with ffmpeg ourselves: works whatever PyAV version faster-whisper finds
    import numpy as np
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    segments, info = model.transcribe(audio, language=project.get("language") or None,
                                      word_timestamps=True, vad_filter=False, beam_size=5,
                                      condition_on_previous_text=False)
    words = []
    for seg in segments:
        for w in seg.words or []:
            text = w.word.strip()
            if text:
                words.append({"w": text, "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 3)})
    save(d / "transcript.json", {"model": a.model, "language": info.language, "words": words})
    write_peaks(d, src)
    print(f"{len(words)} words -> transcript.json, waveform -> peaks.json")


def write_peaks(d, src, rate=50):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                       capture_output=True)
    pcm = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    hop = 8000 // rate
    n = len(pcm) // hop
    peaks = np.abs(pcm[: n * hop]).reshape(n, hop).max(axis=1) if n else np.zeros(0)
    top = float(np.percentile(peaks, 99)) if n else 1.0
    peaks = np.clip(peaks / (top or 1.0), 0, 1)
    save(d / "peaks.json", {"rate": rate, "peaks": [round(float(x), 3) for x in peaks]})


def phrases_from_words(words, pause):
    out, cur = [], []
    for w in words:
        if norm(w["w"]) in FILLERS:
            continue
        if cur and w["s"] - cur[-1]["e"] > pause:
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def is_retake(a_words, b_words):
    """True when phrase A looks like a false start that phrase B says again."""
    wa = [norm(w["w"]) for w in a_words]
    wb = [norm(w["w"]) for w in b_words]
    if len(wa) < 2 or len(wb) < 2:
        return False
    head = wb[: len(wa)]
    if difflib.SequenceMatcher(None, wa, head).ratio() >= 0.75:
        return True
    return difflib.SequenceMatcher(None, wa, wb).ratio() >= 0.8


def cmd_roughcut(a):
    d = proj_dir(a.name)
    project = load(d / "project.json")
    tr = load(d / "transcript.json") or die("run transcribe first")
    old = load(d / "cut.json")
    if old and old.get("edited") and not a.force:
        die("cut.json has your manual edits; use --force to throw them away and cut again")
    duration = project["sourceInfo"]["duration"]
    phrases = phrases_from_words(tr["words"], a.pause)

    drop = set()
    for i in range(len(phrases)):
        for j in (i + 1, i + 2):
            if j < len(phrases) and is_retake(phrases[i], phrases[j]):
                drop.add(i)
                break

    # padded phrase spans that never overlap
    spans = []
    for i, ph in enumerate(phrases):
        s, e = max(0.0, ph[0]["s"] - a.pad), min(duration, ph[-1]["e"] + a.pad)
        if spans and s < spans[-1][1]:
            mid = (spans[-1][1] + s) / 2
            spans[-1][1] = mid
            s = mid
        spans.append([s, e])

    segs, t = [], 0.0
    def add(s, e, keep, reason, text=""):
        if e - s >= 0.02:
            segs.append({"id": f"s{len(segs) + 1:03d}", "start": round(s, 3), "end": round(e, 3),
                         "keep": keep, "reason": reason, "text": text})
    for i, (s, e) in enumerate(spans):
        add(t, s, False, "silence")
        text = " ".join(w["w"] for w in phrases[i])
        add(s, e, i not in drop, "repeat" if i in drop else "speech", text)
        t = e
    add(t, duration, False, "silence")

    cut = {"source": project["source"], "duration": duration, "edited": False,
           "params": {"pause": a.pause, "pad": a.pad}, "segments": segs}
    save(d / "cut.json", cut)
    kept = sum(s["end"] - s["start"] for s in segs if s["keep"])
    print(f"rough cut: {duration:.1f}s -> {kept:.1f}s  "
          f"({sum(1 for s in segs if s['reason'] == 'silence')} pauses cut, {len(drop)} retakes cut)")
    for s in segs:
        if s["reason"] == "repeat":
            print(f"  retake cut {s['start']:.2f}-{s['end']:.2f}: {s['text']}")


# ---------------------------------------------------------------- step 3: storyboard

NUM_RE = re.compile(r"[\d٠-٩][\d٠-٩,.،]*")


def to_western(s):
    return s.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))


def make_beats(cut, words, min_len=3.0, max_len=7.5):
    kept = [s for s in cut["segments"] if s["keep"]]
    beats, cur = [], []
    def flush():
        if cur:
            beats.append({"ranges": [[s["start"], s["end"]] for s in cur], "segs": [s["id"] for s in cur],
                          "text": " ".join(s["text"] for s in cur).strip()})
    for s in kept:
        cur_len = sum(x["end"] - x["start"] for x in cur)
        if cur and (cur_len >= min_len or cur_len + (s["end"] - s["start"]) > max_len):
            flush()
            cur = []
        cur.append(s)
    flush()
    out = []
    for i, b in enumerate(beats):
        beat = {"id": f"b{i + 1:02d}", "type": "caption", "ranges": b["ranges"], "segs": b["segs"], "text": b["text"],
                "headline": "", "label": "", "number": None, "suffix": "", "keywords": [], "broll": None, "notes": ""}
        m = NUM_RE.search(b["text"])
        if i == 0:
            beat["type"] = "hook"
            beat["headline"] = " ".join(b["text"].split()[:7])
        elif m:
            beat["type"] = "stat"
            beat["number"] = float(to_western(m.group()).replace(",", "").replace("،", "")) if re.search(r"\d", to_western(m.group())) else None
            after = b["text"][m.end():]
            beat["suffix"] = "م²" if "مربع" in after else ("م" if "متر" in after else "")
            beat["label"] = " ".join(w for w in b["text"].split() if not NUM_RE.fullmatch(w))[:40]
        out.append(beat)
    out.append({"id": "end", "type": "endcard", "ranges": [], "segs": [], "duration": 3.0, "text": "",
                "headline": "", "label": "", "number": None, "suffix": "", "keywords": [], "broll": None, "notes": ""})
    return out


def cmd_storyboard(a):
    d = proj_dir(a.name)
    cut = load(d / "cut.json") or die("run roughcut first")
    tr = load(d / "transcript.json")
    sb = load(d / "storyboard.json")
    if sb is None or a.force:
        sb = {"beats": make_beats(cut, tr["words"])}
        save(d / "storyboard.json", sb)
        print(f"storyboard.json: {len(sb['beats'])} beats (edit headlines, keywords, numbers, b-roll, then render)")
    else:
        print("storyboard.json exists: making previews of it as it is (use --force to start it again)")
    previews(d, sb["beats"])


def previews(d, beats):
    project = load(d / "project.json")
    style = style_for(project)
    stills = d / "stills"
    stills.mkdir(exist_ok=True)
    for beat in beats:
        bdir, dur, _h = build_beat(d, project, style, beat)
        tmp = bdir / ".snap"
        shutil.rmtree(tmp, ignore_errors=True)
        at = min(max(dur * 0.55, 0.4), dur - 0.05)
        r = subprocess.run([npx(), "hyperframes", "snapshot", str(bdir), "--at", fmt_t(at), "--no-end", "-o", str(tmp)],
                           capture_output=True, text=True, cwd=ROOT, env=HF_ENV)
        pngs = sorted(tmp.glob("*.png")) if tmp.exists() else []
        if r.returncode != 0 or not pngs:
            print(f"  {beat['id']}: preview failed\n" + "\n".join((r.stderr or r.stdout).splitlines()[-8:]))
            continue
        shutil.move(str(pngs[0]), stills / f"{beat['id']}.png")
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"  {beat['id']} {beat['type']:9} {dur:5.2f}s  stills/{beat['id']}.png")


# ---------------------------------------------------------------- step 4: build and render beats

def source_key(d, project):
    src = d / project["source"]
    st = src.stat()
    return {"name": src.name, "size": st.st_size, "mtime": int(st.st_mtime)}


def cut_clip(d, project, style, ranges):
    key = {"src": source_key(d, project), "ranges": ranges, "w": style["width"], "h": style["height"], "fps": style["fps"]}
    out = d / "cache" / "clips" / f"{sha(key)}.mp4"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    src = d / project["source"]
    has_audio = project["sourceInfo"]["audio"]
    W, H, fps = style["width"], style["height"], style["fps"]
    parts, labels = [], []
    for i, (s, e) in enumerate(ranges):
        fade = min(0.02, (e - s) / 4)
        parts.append(f"[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS[v{i}]")
        if has_audio:
            parts.append(f"[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS,"
                         f"afade=t=in:d={fade},afade=t=out:st={max(0, e - s - fade):.3f}:d={fade}[a{i}]")
        else:
            parts.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={e - s}[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    parts.append(f"{''.join(labels)}concat=n={len(ranges)}:v=1:a=1[v][a]")
    parts.append(f"[v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},setsar=1,format=yuv420p[vo]")
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter_complex", ";".join(parts),
         "-map", "[vo]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(out) + ".tmp.mp4"])
    os.replace(str(out) + ".tmp.mp4", out)
    return out


def local_words(words, ranges):
    out, offset = [], 0.0
    for s, e in ranges:
        for w in words:
            mid = (w["s"] + w["e"]) / 2
            if s <= mid < e and norm(w["w"]) not in FILLERS:
                out.append({"w": w["w"], "s": round(offset + max(0, w["s"] - s), 3),
                            "e": round(offset + min(e, w["e"]) - s, 3)})
        offset += e - s
    return out


def chunk_words(words, n, max_gap, dur):
    chunks, cur = [], []
    for w in words:
        if cur and (len(cur) >= n or w["s"] - cur[-1]["e"] > max_gap):
            chunks.append(cur)
            cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    out = []
    for i, c in enumerate(chunks):
        start = c[0]["s"]
        end = chunks[i + 1][0]["s"] if i + 1 < len(chunks) else min(dur, c[-1]["e"] + 0.6)
        if i + 1 < len(chunks) and end - c[-1]["e"] > 0.8:
            end = c[-1]["e"] + 0.4
        out.append({"start": max(0.0, start - 0.04), "end": max(start + 0.2, end), "words": c})
    return out


def build_beat(d, project, style, beat):
    """Write projects/<name>/build/<beat>/index.html. Returns (dir, duration, beat_hash)."""
    tr = load(d / "transcript.json") or {"words": []}
    ranges = [[float(s), float(e)] for s, e in beat.get("ranges", [])]
    bdir = d / "build" / beat["id"]
    bdir.mkdir(parents=True, exist_ok=True)
    assets = bdir / "assets"
    tpl_assets = TEMPLATES / project.get("template", "samat") / "assets"
    assets.mkdir(exist_ok=True)
    for f in tpl_assets.iterdir():  # keep the beat's copy in step with the template
        t = assets / f.name
        if not t.exists() or t.stat().st_size != f.stat().st_size or t.stat().st_mtime < f.stat().st_mtime:
            shutil.copy2(f, t)

    clip_key = None
    if ranges:
        clip = cut_clip(d, project, style, ranges)
        clip_key = clip.stem
        target = bdir / "clip.mp4"
        if not target.exists() or target.stat().st_size != clip.stat().st_size or not os.path.samefile(clip, target):
            target.unlink(missing_ok=True)
            try:
                os.link(clip, target)
            except OSError:
                shutil.copy2(clip, target)
        dur = round(sum(e - s for s, e in ranges), 3)
    else:
        dur = float(beat.get("duration", 3.0))

    broll_key = None
    if beat.get("broll"):
        bsrc = BROLL / beat["broll"]
        if not bsrc.exists():
            die(f"{beat['id']}: b-roll file not found: broll/{beat['broll']}")
        shutil.copy2(bsrc, bdir / "broll.mp4")
        broll_key = source_key(BROLL, {"source": beat["broll"]})

    words = local_words(tr["words"], ranges) if ranges else []
    html = beat_html(beat, words, dur, style, has_clip=bool(ranges), has_broll=bool(broll_key))
    (bdir / "index.html").write_text(html, encoding="utf-8")
    h = sha({"v": RENDERER_VERSION, "clip": clip_key, "broll": broll_key, "html": html,
             "assets": sorted((f.name, f.stat().st_size) for f in tpl_assets.iterdir())})
    return bdir, dur, h


def beat_html(beat, words, dur, style, has_clip, has_broll):
    c, cap, mo, brand = style["colors"], style["captions"], style["motion"], style["brand"]
    W, H = style["width"], style["height"]
    kw = {norm(t) for k in beat.get("keywords", []) for t in k.split()}
    els, tl = [], []

    if has_clip:
        els.append(f'<video id="main-video" class="clip media" src="clip.mp4" data-start="0" data-duration="{fmt_t(dur)}" '
                   f'data-track-index="0" data-has-audio="true" playsinline></video>')
        els.append(f'<div id="vignette" class="clip" data-start="0" data-duration="{fmt_t(dur)}" data-track-index="1"></div>')
    else:
        els.append(f'<div id="card-bg" class="clip" data-start="0" data-duration="{fmt_t(dur)}" data-track-index="0"></div>')
    if has_broll:
        els.append(f'<video id="broll" class="clip media" src="broll.mp4" data-start="0" data-duration="{fmt_t(dur)}" '
                   f'data-track-index="2" muted playsinline></video>')
        tl.append('tl.fromTo("#broll",{opacity:0,scale:1.08},{opacity:1,scale:1,duration:0.4,ease:"power2.out"},0);')

    t = beat["type"]
    if t == "hook" and beat.get("headline"):
        els.append(f'<div id="hook" class="clip" data-start="0" data-duration="{fmt_t(dur)}" data-track-index="3">'
                   f'<div class="pill" dir="rtl">{escape(beat["headline"])}</div></div>')
        tl.append(f'tl.fromTo("#hook .pill",{{y:-140,opacity:0,scale:0.85}},{{y:0,opacity:1,scale:1,duration:0.45,ease:"{mo["ease"]}"}},0.05);')
        tl.append('tl.to("#hook .pill",{y:-10,duration:1.6,ease:"sine.inOut",yoyo:true,repeat:' + str(max(0, int(dur / 1.6) - 1)) + '},0.6);')
    if t == "stat":
        num = beat.get("number")
        label = beat.get("label") or ""
        start_num = 0
        els.append(f'<div id="stat" class="clip" data-start="0" data-duration="{fmt_t(dur)}" data-track-index="3">'
                   f'<div class="stat-box" dir="rtl"><div class="stat-num"><span id="num">{escape(str(num if num is not None else ""))}</span>'
                   f'<span class="suffix">{escape(beat.get("suffix") or "")}</span></div>'
                   f'<div class="stat-label">{escape(label)}</div></div></div>')
        tl.append(f'tl.fromTo("#stat .stat-box",{{scale:0.6,opacity:0}},{{scale:1,opacity:1,duration:0.4,ease:"{mo["ease"]}"}},0.1);')
        if isinstance(num, (int, float)):
            decimals = 0 if float(num).is_integer() else 2
            tl.append('const counter={v:' + str(start_num) + '};'
                      'tl.to(counter,{v:' + str(num) + ',duration:1.2,ease:"power2.out",onUpdate:()=>{'
                      'document.getElementById("num").textContent=counter.v.toLocaleString("en-US",{minimumFractionDigits:'
                      + str(decimals) + ',maximumFractionDigits:' + str(decimals) + '});}},0.15);')
    if t == "lowerthird":
        els.append(f'<div id="lt" class="clip" data-start="0" data-duration="{fmt_t(dur)}" data-track-index="3" dir="rtl">'
                   f'<div class="lt-name">{escape(beat.get("headline") or brand["name"])}</div>'
                   f'<div class="lt-title">{escape(beat.get("label") or brand["subtitle"])}</div></div>')
        tl.append('tl.fromTo("#lt .lt-name",{x:400,opacity:0},{x:0,opacity:1,duration:0.45,ease:"power3.out"},0.1);')
        tl.append('tl.fromTo("#lt .lt-title",{x:400,opacity:0},{x:0,opacity:1,duration:0.45,ease:"power3.out"},0.22);')
    if t == "endcard":
        els.append(f'<div id="end" class="clip" data-start="0" data-duration="{fmt_t(dur)}" data-track-index="3" dir="rtl">'
                   f'<img id="logo" src="assets/logo.png" alt="">'
                   f'<div class="end-name">{escape(brand["name"])}</div>'
                   f'<div class="end-sub">{escape(brand["subtitle"])}</div>'
                   f'<div class="end-cta">{escape(beat.get("headline") or brand["cta"])}</div>'
                   f'<div class="end-phone" dir="ltr">{escape(brand["phone"])}</div>'
                   f'<div class="end-fal">{escape(brand["fal"])}</div></div>')
        tl.append('tl.fromTo("#logo",{scale:0.7,opacity:0},{scale:1,opacity:1,duration:0.5,ease:"back.out(1.6)"},0.05);')
        tl.append('tl.fromTo(".end-name",{y:30,opacity:0},{y:0,opacity:1,duration:0.35},0.3);')
        tl.append('tl.fromTo(".end-sub",{y:30,opacity:0},{y:0,opacity:1,duration:0.35},0.42);')
        tl.append('tl.fromTo(".end-cta",{scale:0.8,opacity:0},{scale:1,opacity:1,duration:0.4,ease:"back.out(2)"},0.6);')
        tl.append('tl.fromTo(".end-phone",{y:30,opacity:0},{y:0,opacity:1,duration:0.35},0.85);')
        tl.append('tl.fromTo(".end-fal",{opacity:0},{opacity:0.75,duration:0.3},1.1);')

    if words and t != "endcard":
        for i, ch in enumerate(chunk_words(words, cap["wordsPerChunk"], cap["maxGap"], dur)):
            spans = []
            for w in ch["words"]:
                cls = "w kw" if norm(w["w"]) in kw else "w"
                spans.append(f'<span class="{cls}">{escape(w["w"])}</span>')
            cid = f"cap{i}"
            els.append(f'<div id="{cid}" class="clip cap" data-start="{fmt_t(ch["start"])}" '
                       f'data-duration="{fmt_t(ch["end"] - ch["start"])}" data-track-index="4" dir="rtl">'
                       f'<div class="cap-line">{" ".join(spans)}</div></div>')
            tl.append(f'tl.fromTo("#{cid} .cap-line",{{y:36,opacity:0,scale:0.92}},'
                      f'{{y:0,opacity:1,scale:1,duration:{mo["dur"]},ease:"{mo["ease"]}"}},{fmt_t(ch["start"])});')
            for j, w in enumerate(ch["words"]):
                tl.append(f'tl.fromTo("#{cid} .w:nth-child({j + 1})",{{scale:1}},{{scale:1.07,duration:0.12,yoyo:true,repeat:1,'
                          f'ease:"power1.out"}},{fmt_t(w["s"])});')

    css = f"""
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:{W}px; height:{H}px; overflow:hidden; background:{c['navyDeep']}; }}
      #root {{ position:relative; width:{W}px; height:{H}px; font-family:'{style['font']}', sans-serif; }}
      .clip {{ position:absolute; inset:0; }}
      .media {{ width:100%; height:100%; object-fit:cover; }}
      #main-video {{ filter:{style['video']['filter']}; }}
      #vignette {{ background:radial-gradient(ellipse at 50% 42%, rgba(0,0,0,0) 45%, rgba(0,0,0,{style['video']['vignette']}) 100%),
                   linear-gradient(to bottom, rgba(0,0,0,0) 62%, rgba(0,0,0,0.55) 100%); }}
      #card-bg {{ background:radial-gradient(circle at 50% 35%, {c['navy']} 0%, {c['navyDeep']} 70%); }}
      #hook {{ display:flex; justify-content:center; align-items:flex-start; padding-top:250px; }}
      .pill {{ max-width:900px; background:{c['navy']}; color:{c['ink']}; border:5px solid {c['gold']}; border-radius:44px;
              padding:26px 46px 30px; font-size:70px; font-weight:900; line-height:1.25; text-align:center;
              box-shadow:0 18px 50px rgba(0,0,0,0.45); }}
      #stat {{ display:flex; justify-content:center; align-items:flex-start; padding-top:520px; }}
      .stat-box {{ background:rgba(8,26,49,0.88); border:4px solid {c['gold']}; border-radius:36px; padding:30px 64px 38px;
                  text-align:center; box-shadow:0 18px 50px rgba(0,0,0,0.45); }}
      .stat-num {{ color:{c['gold']}; font-size:170px; font-weight:900; line-height:1; direction:ltr; }}
      .stat-num .suffix {{ font-size:90px; margin-inline-start:14px; }}
      .stat-label {{ color:{c['ink']}; font-size:56px; font-weight:800; margin-top:14px; }}
      #lt {{ top:auto; bottom:640px; left:auto; right:0; display:flex; flex-direction:column; align-items:flex-end; gap:10px; }}
      .lt-name {{ background:{c['gold']}; color:{c['navyDeep']}; font-size:60px; font-weight:900; padding:10px 40px 14px 60px; border-radius:24px 0 0 24px; }}
      .lt-title {{ background:{c['navy']}; color:{c['ink']}; font-size:44px; font-weight:800; padding:8px 40px 12px 60px; border-radius:20px 0 0 20px; }}
      #end {{ display:flex; flex-direction:column; align-items:center; justify-content:center; gap:28px; text-align:center; }}
      #logo {{ width:300px; height:auto; }}
      .end-name {{ color:{c['ink']}; font-size:118px; font-weight:900; line-height:1; margin-top:10px; }}
      .end-sub {{ color:{c['gold']}; font-size:54px; font-weight:800; margin-top:-8px; }}
      .end-cta {{ background:{c['whatsapp']}; color:#fff; font-size:72px; font-weight:900; padding:20px 60px 26px; border-radius:60px; margin-top:30px; }}
      .end-phone {{ color:{c['ink']}; font-size:96px; font-weight:900; letter-spacing:2px; }}
      .end-fal {{ color:{c['ink']}; font-size:38px; font-weight:500; }}
      .cap {{ display:flex; justify-content:center; align-items:flex-end; padding:0 70px {cap['bottom']}px; }}
      .cap-line {{ color:{c['ink']}; font-size:{cap['size']}px; font-weight:{cap['weight']}; line-height:1.35; text-align:center;
                  text-shadow:0 4px 0 rgba(0,0,0,0.55), 0 0 26px rgba(0,0,0,0.6); -webkit-text-stroke:2px rgba(0,0,0,0.35); }}
      .w {{ display:inline-block; margin:0 0.14em; }}
      .kw {{ color:{c['highlight']}; }}
    """
    return f"""<!doctype html>
<html lang="ar">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <link rel="stylesheet" href="assets/fonts.css" />
    <script src="assets/gsap.min.js"></script>
    <style>{css}</style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{fmt_t(dur)}" data-width="{W}" data-height="{H}">
      {chr(10).join('      ' + e for e in els).strip()}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join('      ' + x for x in tl).strip()}
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


def render_beat(d, project, style, beat, force=False):
    bdir, dur, h = build_beat(d, project, style, beat)
    out = d / "cache" / "beats" / f"{h}.mp4"
    if out.exists() and not force:
        return out, False
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = bdir / "render.mp4"
    tmp.unlink(missing_ok=True)
    print(f"  rendering {beat['id']} ({dur:.1f}s) ...", flush=True)
    run([npx(), "hyperframes", "render", str(bdir), "-o", str(tmp), "--fps", str(style["fps"]), "--quiet"],
        cwd=ROOT, env=HF_ENV)
    info = probe(tmp)
    if not info["audio"]:  # end cards and other video-less beats get a silent track so the concat lines up
        run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
             "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest", str(out)])
        tmp.unlink()
    else:
        os.replace(tmp, out)
    return out, True


def cmd_render(a):
    d = proj_dir(a.name)
    project = load(d / "project.json")
    style = style_for(project)
    sb = load(d / "storyboard.json") or die("run storyboard first")
    beats = sb["beats"]
    if a.only:
        beats = [b for b in beats if b["id"] in a.only]
        if not beats:
            die(f"no beat called {', '.join(a.only)}")
    state, report, files = load(d / "render-state.json", {}), [], []
    for b in beats:
        out, rendered = render_beat(d, project, style, b, force=a.force)
        files.append(out)
        report.append((b["id"], "updated" if rendered else "kept"))
        state[b["id"]] = out.stem
    save(d / "render-state.json", state)
    for bid, what in report:
        print(f"  {bid:5} {what}")
    if a.only:
        print("rendered only " + ", ".join(a.only) + "; run render without --only to put the whole video together")
        return
    final = d / "out" / f"{project['name']}.mp4"
    final.parent.mkdir(exist_ok=True)
    concat(files, final)
    info = probe(final)
    print(f"done: {final.relative_to(ROOT)}  ({info['duration']:.1f}s)")


def concat(files, out):
    args = ["ffmpeg", "-v", "error", "-y"]
    for f in files:
        args += ["-i", str(f)]
    n = len(files)
    graph = "".join(f"[{i}:v][{i}:a]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
    args += ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    run(args)


# ---------------------------------------------------------------- step 5: templates

def cmd_save_template(a):
    d = proj_dir(a.name)
    project = load(d / "project.json")
    src = TEMPLATES / project.get("template", "samat")
    dst = TEMPLATES / a.template
    if dst.exists() and not a.force:
        die(f"template '{a.template}' exists (use --force to overwrite)")
    shutil.copytree(src, dst, dirs_exist_ok=True)
    style = load(dst / "style.json")
    style["name"] = a.template
    style["description"] = f"Saved from project {project['name']} on {time.strftime('%Y-%m-%d')}"
    save(dst / "style.json", style)
    print(f"saved template editor/templates/{a.template} (fonts, colours, captions, motion). "
          f"Use it with: python editor/ce.py new <name> <clip> --template {a.template}")


# ---------------------------------------------------------------- browser: player, storyboard, editor

def cmd_serve(a):
    from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
    d = proj_dir(a.name)
    jobs = {"running": False, "log": "", "last": None}

    class H(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def translate_path(self, path):
            path = path.split("?", 1)[0]
            if path.startswith("/p/"):
                return str(d / path[3:])
            if path.startswith("/broll/"):
                return str(BROLL / path[7:])
            return str(WEB / (path.lstrip("/") or "index.html"))

        def _json(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def do_GET(self):
            if self.path.startswith("/api/project"):
                project = load(d / "project.json")
                return self._json({
                    "project": project, "cut": load(d / "cut.json"), "peaks": load(d / "peaks.json"),
                    "storyboard": load(d / "storyboard.json"), "renderState": load(d / "render-state.json", {}),
                    "transcript": load(d / "transcript.json"),
                    "stills": sorted(p.name for p in (d / "stills").glob("*.png")) if (d / "stills").exists() else [],
                    "final": f"out/{project['name']}.mp4" if (d / "out" / f"{project['name']}.mp4").exists() else None,
                    "job": jobs,
                })
            return super().do_GET()

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            if self.path == "/api/cut":
                body["edited"] = True
                save(d / "cut.json", body)
                return self._json({"ok": True})
            if self.path == "/api/storyboard":
                save(d / "storyboard.json", body)
                return self._json({"ok": True})
            if self.path == "/api/run":
                if jobs["running"]:
                    return self._json({"ok": False, "error": "a job is already running"}, 409)
                allowed = {"render", "storyboard", "roughcut"}
                cmd = body.get("cmd")
                if cmd not in allowed:
                    return self._json({"ok": False, "error": "unknown command"}, 400)
                args = [sys.executable, str(EDITOR / "ce.py"), cmd, a.name]
                if cmd == "render" and body.get("only"):
                    args += ["--only", *[str(x) for x in body["only"]]]
                if cmd == "storyboard" and body.get("force"):
                    args += ["--force"]
                if cmd == "roughcut":
                    args += ["--force"]

                def work():
                    jobs.update(running=True, log="", last=cmd)
                    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT)
                    for line in p.stdout:
                        jobs["log"] += line
                    p.wait()
                    jobs["log"] += f"\n[{cmd} finished, exit {p.returncode}]\n"
                    jobs["running"] = False
                threading.Thread(target=work, daemon=True).start()
                return self._json({"ok": True})
            return self._json({"ok": False, "error": "not found"}, 404)

    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"Claude Edit for '{a.name}':")
    print(f"  rough cut   http://127.0.0.1:{a.port}/roughcut.html")
    print(f"  storyboard  http://127.0.0.1:{a.port}/storyboard.html")
    print(f"  editor      http://127.0.0.1:{a.port}/editor.html")
    print("Ctrl+C to stop")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


# ---------------------------------------------------------------- cli

def main():
    ap = argparse.ArgumentParser(prog="ce", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="check tools and folders").set_defaults(fn=cmd_doctor)

    p = sub.add_parser("new", help="start a project from a raw clip")
    p.add_argument("name")
    p.add_argument("video")
    p.add_argument("--template", default="samat")
    p.add_argument("--language", default="ar", help="speech language code, '' for auto")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_new)

    p = sub.add_parser("transcribe", help="word-level transcript with faster-whisper")
    p.add_argument("name")
    p.add_argument("--model", default="small", help="tiny, base, small, medium, large-v3 (bigger = better Arabic, slower)")
    p.set_defaults(fn=cmd_transcribe)

    p = sub.add_parser("roughcut", help="cut pauses and retakes")
    p.add_argument("name")
    p.add_argument("--pause", type=float, default=0.45, help="a gap longer than this (s) between words is cut")
    p.add_argument("--pad", type=float, default=0.12, help="breathing room kept around each phrase (s)")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_roughcut)

    p = sub.add_parser("storyboard", help="split the cut into beats and make a preview still of each")
    p.add_argument("name")
    p.add_argument("--force", action="store_true", help="start the storyboard again from the cut")
    p.set_defaults(fn=cmd_storyboard)

    p = sub.add_parser("render", help="render beats (cached) and join them")
    p.add_argument("name")
    p.add_argument("--only", nargs="+", help="render just these beat ids, no final join")
    p.add_argument("--force", action="store_true", help="ignore the cache")
    p.set_defaults(fn=cmd_render)

    p = sub.add_parser("serve", help="open the rough-cut player, storyboard and editor in a browser")
    p.add_argument("name")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(fn=cmd_serve)

    p = sub.add_parser("save-template", help="save this project's look as a reusable template")
    p.add_argument("name")
    p.add_argument("template")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_save_template)

    a = ap.parse_args()
    sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
