#!/usr/bin/env python3
"""schedule.py: the content calendar, the owner's approval, and scheduling the approved posts.

    python schedule.py calendar --plan content-out/<name>/plan.json        check the plan, write calendar.md and calendar.ics
    python schedule.py review   --plan content-out/<name>/plan.json        show everything; the approval code goes to a file for the owner only
    python schedule.py approve  --plan content-out/<name>/plan.json --code THE-CODE     the owner runs this line themselves
    python schedule.py push     --plan content-out/<name>/plan.json [--confirm]          schedule what was approved: blogs on WordPress, posts on Buffer
    python schedule.py check buffer|wordpress                               prove a login works; reads only
    python schedule.py channels                                             list the Buffer channels and their ids; reads only

Standard library only. Logins come from ~/.config/claude-skills/keys.env, which the owner fills in themselves:
BUFFER_API_KEY, and WORDPRESS_URL, WORDPRESS_USER, WORDPRESS_APP_PASSWORD. Nothing is printed and nothing goes on a command line.

Nothing is scheduled without the owner's approval of this exact plan: any edit to a post, a time or a place changes the code and
cancels it. push without --confirm only lists what it would do. Everything is scheduled for a future time, never published now:
WordPress posts go in as "future" and Buffer posts as custom scheduled, and a time less than 15 minutes away is refused.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def test_base(name: str, default: str) -> str:
    """Only the leg tests set this. It may only point at this computer, so a real key can never be sent elsewhere."""
    value = os.environ.get(name, "").rstrip("/")
    try:
        host = urllib.parse.urlsplit(value).hostname or ""
    except ValueError:
        host = ""
    return value if host in ("127.0.0.1", "localhost", "::1") else default


BUFFER = test_base("BUFFER_BASE_URL", "https://api.buffer.com")
KEYS_FILE = Path.home() / ".config" / "claude-skills" / "keys.env"
KINDS = ("blog", "social")
PLATFORMS = ("instagram", "facebook", "linkedin", "x", "threads", "tiktok", "pinterest", "youtube", "bluesky", "google")
LIMITS = {"x": 280, "threads": 500, "bluesky": 300, "linkedin": 3000, "instagram": 2200, "tiktok": 2200, "pinterest": 500}
NEEDS_MEDIA = {"instagram": "a picture", "tiktok": "a video", "pinterest": "a picture", "youtube": "a video"}
NOT_BY_API = {"tiktok", "youtube"}  # a video post: on the calendar for them to post, never pushed from here
LEAD = timedelta(minutes=15)


def say(msg: str) -> None:
    print(msg, flush=True)


def now_utc() -> datetime:
    forced = os.environ.get("CONTENT_NOW", "")
    if forced:
        try:
            return datetime.fromisoformat(forced).astimezone(timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def read_keys() -> dict:
    keys = {}
    try:
        text = KEYS_FILE.read_text(encoding="utf-8-sig")
    except OSError:
        return keys
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        if value and not value.lower().startswith("your"):
            keys[name.replace("export ", "").strip()] = value
    return keys


def load_plan(path: Path) -> dict:
    try:
        plan = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError:
        raise SystemExit(f"I could not find the plan: {path}")
    except ValueError as exc:
        raise SystemExit(f"The plan {path} is not valid JSON: {exc}")
    if not isinstance(plan, dict) or not isinstance(plan.get("items"), list) or not plan["items"]:
        raise SystemExit("The plan needs a list of items (see the skill).")
    return plan


def when_of(item: dict):
    """The time with its own offset, such as 2026-11-20T09:00-06:00, so no time zone database is needed."""
    raw = str(item.get("when") or "").strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return dt.astimezone(timezone.utc) if dt.tzinfo else None


def body_of(item: dict, base: Path) -> str:
    if item.get("kind") == "blog":
        f = (base / str(item.get("file") or "")).resolve()
        try:
            return f.read_text(encoding="utf-8") if f.is_file() and base.resolve() in f.parents else ""
        except OSError:
            return ""
    return str(item.get("text") or "")


def problems(plan: dict, base: Path, pushing: bool = False) -> list:
    out, seen = [], set()
    for i, it in enumerate(plan["items"], 1):
        label = f"Item {i} ({it.get('id') or 'no id'})" if isinstance(it, dict) else f"Item {i}"
        if not isinstance(it, dict):
            out.append(f"{label}: has to be an object.")
            continue
        iid = str(it.get("id") or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", iid) or iid in seen:
            out.append(f"{label}: needs its own short id of letters, numbers and dashes.")
        seen.add(iid)
        kind, where = it.get("kind"), it.get("where")
        if kind not in KINDS:
            out.append(f"{label}: kind has to be blog or social.")
            continue
        dt = when_of(it)
        if dt is None:
            out.append(f"{label}: when has to be a date and time with its offset, such as 2026-11-20T09:00-06:00.")
        elif pushing and where in ("wordpress", "buffer") and dt < now_utc() + LEAD:
            out.append(f"{label}: {it['when']} is in the past or less than 15 minutes away. Pick a later time and approve again; "
                       "nothing is ever published right now from here.")
        body = body_of(it, base)
        if not body.strip():
            out.append(f"{label}: has no words" + (" (its file is missing, or outside the work folder)." if kind == "blog" else "."))
        if kind == "blog":
            if where not in ("wordpress", "by-hand"):
                out.append(f"{label}: a blog goes to wordpress or by-hand.")
            if not str(it.get("title") or "").strip():
                out.append(f"{label}: a blog needs a title.")
        else:
            platform = it.get("platform")
            if platform not in PLATFORMS:
                out.append(f"{label}: platform has to be one of {', '.join(PLATFORMS)}.")
            if where not in ("buffer", "by-hand"):
                out.append(f"{label}: a social post goes to buffer or by-hand.")
            if platform in LIMITS and len(body) > LIMITS[platform]:
                out.append(f"{label}: {len(body)} characters is over {platform}'s {LIMITS[platform]}.")
            if where == "buffer":
                if platform in NOT_BY_API:
                    out.append(f"{label}: a {platform} post is {NEEDS_MEDIA[platform]}, which this does not make or upload. Put it by-hand on the calendar.")
                elif platform in NEEDS_MEDIA and not str(it.get("image_url") or "").startswith("https://"):
                    out.append(f"{label}: {platform} needs {NEEDS_MEDIA[platform]}: add image_url, a public https link to it, or put it by-hand.")
                if not re.fullmatch(r"[A-Za-z0-9_-]{6,64}", str(it.get("channel") or "")):
                    out.append(f"{label}: needs the Buffer channel id from schedule.py channels.")
        if not str(it.get("based_on") or "").strip():
            out.append(f"{label}: based_on names the competitor piece it learned from (its link), so the owner can see why.")
    return out


def fingerprint(plan: dict, base: Path) -> str:
    keep = [{k: it.get(k) for k in ("id", "kind", "platform", "title", "when", "where", "channel", "image_url")} | {"body": body_of(it, base)}
            for it in plan["items"] if isinstance(it, dict)]
    return hashlib.sha256(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def approval_path(plan_path: Path) -> Path:
    return plan_path.with_name(plan_path.stem + ".approved.json")


def pushed_path(plan_path: Path) -> Path:
    return plan_path.with_name(plan_path.stem + ".pushed.json")


def code_path() -> Path:
    return KEYS_FILE.parent / "approval-code.txt"


def listing(plan: dict, base: Path) -> str:
    out = []
    for it in sorted(plan["items"], key=lambda x: str(x.get("when"))):
        where = it.get("where") if it.get("where") != "buffer" else f"Buffer ({it.get('platform')})"
        what = it.get("title") if it.get("kind") == "blog" else it.get("platform")
        out.append(f"[{it.get('id')}] {it.get('when')}  {where}  {what}\nLearned from: {it.get('based_on')}\n\n{body_of(it, base).strip()}")
    return ("\n\n" + "-" * 50 + "\n\n").join(out)


# ---------------------------------------------------------------- calendar (both versions)

def md_cell(text) -> str:
    return " ".join(str(text or "").split()).replace("|", "/")


def ics_text(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def cmd_calendar(a) -> int:
    path = Path(a.plan)
    plan, base = load_plan(path), Path(a.plan).parent
    bad = problems(plan, base)
    if bad:
        say("The plan is not ready:")
        for b in bad:
            say("  - " + b)
        return 5
    items = sorted(plan["items"], key=lambda x: when_of(x))
    lines = ["# Content Calendar", "", "Every time below carries its own offset from UTC. Nothing is scheduled until you approve the plan.", "",
             "| When | Where | What | Learned From |", "|---|---|---|---|"]
    ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//claude-skills//content//EN"]
    stamp = now_utc().strftime("%Y%m%dT%H%M%SZ")
    for it in items:
        where = {"wordpress": "Your blog (WordPress)", "buffer": f"{str(it.get('platform')).title()} (Buffer)",
                 "by-hand": f"{'Your blog' if it['kind'] == 'blog' else str(it.get('platform')).title()} (you post it)"}[it["where"]]
        what = it.get("title") if it["kind"] == "blog" else body_of(it, base)[:80]
        lines.append(f"| {md_cell(it['when'])} | {md_cell(where)} | {md_cell(what)} | {md_cell(it.get('based_on'))} |")
        start = when_of(it)
        ics += ["BEGIN:VEVENT", f"UID:{it['id']}-{fingerprint(plan, base)[:8]}@content", f"DTSTAMP:{stamp}",
                f"DTSTART:{start.strftime('%Y%m%dT%H%M%SZ')}", f"DTEND:{(start + timedelta(minutes=30)).strftime('%Y%m%dT%H%M%SZ')}",
                f"SUMMARY:{ics_text(('Post: ' if it['where'] == 'by-hand' else 'Scheduled: ') + where)}",
                f"DESCRIPTION:{ics_text((it.get('title') or '') + chr(10) + body_of(it, base)[:1500])}", "END:VEVENT"]
    ics.append("END:VCALENDAR")
    (base / "calendar.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (base / "calendar.ics").write_text("\r\n".join(ics) + "\r\n", encoding="utf-8")
    counts = {w: sum(1 for i in items if i["where"] == w) for w in ("wordpress", "buffer", "by-hand")}
    say(f"Wrote {base / 'calendar.md'} and {base / 'calendar.ics'}: {len(items)} items, {counts['wordpress']} for WordPress, "
        f"{counts['buffer']} for Buffer, {counts['by-hand']} for you to post. The .ics file opens in Google Calendar, Outlook or Apple Calendar.")
    return 0


# ---------------------------------------------------------------- the owner's approval

def open_for_owner(path: Path) -> bool:
    try:
        if os.name == "nt":
            subprocess.Popen(["notepad", str(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-e", str(path)])
        else:
            return False
    except OSError:
        return False
    return True


def safe_arg(text):
    if not re.fullmatch(r"[\w :/.\-()'+,@~]+", text):
        raise ValueError(f"This path has characters that are not safe in a line you paste into a shell: {text}. Move it to a plainly named folder.")
    return f'"{text}"'


def python_call() -> str:
    exe = Path(sys.executable).as_posix()
    if os.name != "nt":
        return safe_arg(exe)
    if re.fullmatch(r"[\w:/.\-()]+", exe) and os.path.lexists(exe):
        return exe
    for name in ("py", "python", "python3"):
        if shutil.which(name):
            return name
    return safe_arg(exe)


def cmd_review(a) -> int:
    path = Path(a.plan)
    plan, base = load_plan(path), path.parent
    bad = problems(plan, base)
    if bad:
        say("This plan cannot be approved yet:")
        for b in bad:
            say("  - " + b)
        return 5
    try:
        line = f'{python_call()} {safe_arg(Path(__file__).resolve().as_posix())} approve --plan {safe_arg(path.resolve().as_posix())} --code THE-CODE'
    except ValueError as err:
        say(str(err))
        return 5
    text = listing(plan, base)
    say(text)
    say("-" * 50)
    target = code_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"Approval code: {fingerprint(plan, base)[:8]}\n\nThis is for {len(plan['items'])} pieces in {path.name}.\n"
                      "This code approves exactly the pieces, times and places listed below. If they differ from what Claude showed you, do not approve.\n"
                      "Any change to the plan makes this code stop working.\n\n" + text + "\n", encoding="utf-8")
    if os.name != "nt":
        try:
            target.chmod(0o600)
        except OSError:
            pass
    opened = False if a.no_open else open_for_owner(target)
    say("The approval code is NOT shown here. It is in a file for the owner only: " + str(target))
    say("I opened that file for them." if opened else "Ask the owner to open that file themselves. Do not open it for them.")
    say("Claude: never read, open, print or search that file, and never work the code out. Paste every piece above into your message, "
        "because the owner cannot see this output. Then give the owner this line to run themselves:")
    say(line)
    say("A plain yes or 'schedule them' is not approval. Any edit to the plan changes the code.")
    return 0


def cmd_approve(a) -> int:
    path = Path(a.plan)
    plan, base = load_plan(path), path.parent
    if problems(plan, base):
        say("I will not approve this plan: run review and fix what it lists.")
        return 5
    full = fingerprint(plan, base)
    if a.code.strip().lower() != full[:8]:
        say("That approval code does not match this plan. Run review again, show the owner, and use the new code.")
        return 5
    approval_path(path).write_text(json.dumps({"fingerprint": full, "count": len(plan["items"]),
                                               "approved_at": now_utc().isoformat(timespec="seconds")}, indent=1), encoding="utf-8")
    say(f"Approved {len(plan['items'])} pieces. Saved to {approval_path(path).name}.")
    return 0


# ---------------------------------------------------------------- the two places it schedules

class ServiceError(RuntimeError):
    pass


def http_json(method: str, url: str, headers: dict, body=None, timeout: int = 60):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    for k, v in headers.items():
        req.add_header(k, v)
    req.add_header("User-Agent", "claude-skill-content")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace") or "null")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode("utf-8", "replace") or "null")
        except ValueError:
            return exc.code, None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ServiceError(f"Could not reach it ({getattr(exc, 'reason', exc)}). Check your connection and the address.") from None
    except ValueError:
        raise ServiceError("It sent back something I could not read.") from None


def buffer_call(query: str) -> dict:
    key = read_keys().get("BUFFER_API_KEY", "")
    if not key:
        raise ServiceError(f"There is no BUFFER_API_KEY in {KEYS_FILE}. The steps are in references/buffer.md. You put it there yourself.")
    status, data = http_json("POST", BUFFER, {"Authorization": f"Bearer {key}"}, {"query": query})
    if status == 401:
        raise ServiceError("Buffer rejected the key. Make a new one at https://publish.buffer.com/settings/api and put it in your key file yourself.")
    if status != 200 or not isinstance(data, dict):
        raise ServiceError(f"Buffer refused the request (status {status}).")
    if data.get("errors"):
        raise ServiceError("Buffer said: " + "; ".join(str(e.get("message"))[:200] for e in data["errors"] if isinstance(e, dict)))
    return data.get("data") or {}


def wp_conf():
    keys = read_keys()
    url, user, pw = keys.get("WORDPRESS_URL", "").rstrip("/"), keys.get("WORDPRESS_USER", ""), keys.get("WORDPRESS_APP_PASSWORD", "")
    if not (url and user and pw):
        raise ServiceError(f"WordPress is not set up: WORDPRESS_URL, WORDPRESS_USER and WORDPRESS_APP_PASSWORD go in {KEYS_FILE}. "
                           "The steps are in references/wordpress.md. You put them there yourself.")
    if not re.match(r"https?://", url):
        raise ServiceError("WORDPRESS_URL has to be your site's address, starting with https://")
    if url.startswith("http://") and urllib.parse.urlsplit(url).hostname not in ("127.0.0.1", "localhost"):
        raise ServiceError("WORDPRESS_URL starts with http://, so the password would travel unprotected. Use your https:// address.")
    auth = base64.b64encode(f"{user}:{pw.replace(' ', '')}".encode("utf-8")).decode("ascii")
    return url, {"Authorization": f"Basic {auth}"}


def gql(text: str) -> str:
    """A GraphQL string literal. JSON's escapes are valid GraphQL escapes."""
    return json.dumps(str(text), ensure_ascii=False)


def md_to_html(md: str) -> str:
    def inline(t: str) -> str:
        t = html.escape(t, quote=False)
        t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
        return re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", t)
    out, para, lst = [], [], None
    def flush():
        nonlocal para, lst
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para = []
        if lst:
            tag = lst[0]
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in lst[1]) + f"</{tag}>")
            lst = None
    for line in md.splitlines():
        s = line.strip()
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if not s:
            flush()
        elif m:
            flush()
            level = min(max(len(m.group(1)), 2), 4)
            out.append(f"<h{level}>{inline(m.group(2))}</h{level}>")
        elif re.match(r"^[-*]\s+", s) or re.match(r"^\d+[.)]\s+", s):
            tag = "ul" if re.match(r"^[-*]\s+", s) else "ol"
            if para:
                flush()
            if lst and lst[0] != tag:
                flush()
            lst = lst or (tag, [])
            lst[1].append(re.sub(r"^([-*]|\d+[.)])\s+", "", s))
        else:
            if lst:
                flush()
            para.append(s)
    flush()
    return "\n".join(out)


def strip_title(md: str, title: str) -> str:
    lines = md.splitlines()
    if lines and re.match(r"^#\s+", lines[0].strip()):
        return "\n".join(lines[1:]).lstrip("\n")
    return md


def push_wordpress(it: dict, base: Path) -> str:
    url, headers = wp_conf()
    body = {"title": str(it["title"]), "content": md_to_html(strip_title(body_of(it, base), it["title"])), "status": "future",
            "date_gmt": when_of(it).strftime("%Y-%m-%dT%H:%M:%S")}
    if it.get("excerpt"):
        body["excerpt"] = str(it["excerpt"])
    status, data = http_json("POST", f"{url}/wp-json/wp/v2/posts", headers, body)
    if status == 401:
        raise ServiceError("WordPress refused the login. Use an application password from your profile page, not your normal password.")
    if status not in (200, 201) or not isinstance(data, dict) or not data.get("id"):
        raise ServiceError(f"WordPress refused the post (status {status}): {str((data or {}).get('message') if isinstance(data, dict) else '')[:200]}")
    if data.get("status") != "future":
        raise ServiceError(f"WordPress saved post {data.get('id')} as {data.get('status')}, not scheduled. Check it in your dashboard now.")
    return f"wordpress post {data['id']}, scheduled for {data.get('date_gmt') or body['date_gmt']} UTC"


def push_buffer(it: dict, base: Path) -> str:
    due = when_of(it).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    assets = f", assets: [{{ image: {{ url: {gql(it['image_url'])} }} }}]" if it.get("image_url") else ""
    query = ("mutation CreatePost { createPost(input: { text: " + gql(body_of(it, base)) + ", channelId: " + gql(it["channel"])
             + ", schedulingType: automatic, mode: customScheduled, dueAt: " + gql(due) + assets
             + " }) { ... on PostActionSuccess { post { id dueAt } } ... on MutationError { message } } }")
    res = (buffer_call(query).get("createPost") or {})
    if res.get("message") or not (res.get("post") or {}).get("id"):
        raise ServiceError("Buffer did not schedule it: " + str(res.get("message") or "no post came back")[:200])
    return f"buffer post {res['post']['id']}, due {res['post'].get('dueAt') or due}"


def cmd_push(a) -> int:
    path = Path(a.plan)
    plan, base = load_plan(path), path.parent
    try:
        approved = json.loads(approval_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        approved = None
    if not isinstance(approved, dict):
        say("This plan has not been approved. Run review, show the owner every piece, and have them run the approve line themselves.")
        return 5
    if approved.get("fingerprint") != fingerprint(plan, base):
        say("This plan changed after it was approved, so the approval no longer counts. Run review again and get a new approval.")
        return 5
    bad = problems(plan, base, pushing=True)
    if bad:
        say("Nothing was scheduled:")
        for b in bad:
            say("  - " + b)
        return 5
    done = {}
    try:
        done = json.loads(pushed_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    todo = [it for it in plan["items"] if it["where"] in ("wordpress", "buffer") and it["id"] not in done]
    hand = [it for it in plan["items"] if it["where"] == "by-hand"]
    if not a.confirm:
        say(f"This would schedule {len(todo)} pieces and leave {len(hand)} on the calendar for you to post. Nothing was sent:")
        for it in todo:
            say(f"  {it['id']}: {it['when']} on {'WordPress' if it['where'] == 'wordpress' else 'Buffer, ' + str(it.get('platform'))}")
        say("If the owner approved this plan, run the same command with --confirm.")
        return 4
    failures = 0
    for it in todo:
        try:
            note = push_wordpress(it, base) if it["where"] == "wordpress" else push_buffer(it, base)
        except ServiceError as exc:
            say(f"{it['id']}: {exc}")
            failures += 1
            continue
        done[it["id"]] = {"at": now_utc().isoformat(timespec="seconds"), "result": note}
        pushed_path(path).write_text(json.dumps(done, indent=1), encoding="utf-8")
        say(f"{it['id']}: {note}.")
    say(f"Scheduled {len(todo) - failures} of {len(todo)}." + (" Run push again to retry the rest; nothing scheduled twice." if failures else "")
        + (f" {len(hand)} are on the calendar for you to post yourself." if hand else ""))
    return 0 if not failures else 1


# ---------------------------------------------------------------- read-only checks

def cmd_check(a) -> int:
    try:
        if a.service == "buffer":
            orgs = (buffer_call("query GetOrganizations { account { organizations { id name } } }").get("account") or {}).get("organizations") or []
            say(f"Buffer key works. Organizations: {', '.join(o.get('name') or '?' for o in orgs) or 'none'}. Nothing was posted.")
            return 0
        url, headers = wp_conf()
        status, data = http_json("GET", f"{url}/wp-json/wp/v2/users/me?context=edit", headers)
        if status == 401:
            raise ServiceError("WordPress refused the login. Use an application password from your profile page, not your normal password.")
        if status != 200 or not isinstance(data, dict):
            raise ServiceError(f"WordPress answered with status {status}. Check WORDPRESS_URL is your site's address.")
        caps = data.get("capabilities") if isinstance(data.get("capabilities"), dict) else {}
        say(f"WordPress login works for {data.get('name') or data.get('slug') or 'your user'}. "
            + ("This user can schedule posts." if caps.get("publish_posts") else "This user cannot publish posts, so scheduling would fail. Use an Author, Editor or Administrator.")
            + " Nothing was posted.")
        return 0 if caps.get("publish_posts") else 1
    except ServiceError as exc:
        say(str(exc))
        return 1


def cmd_channels(a) -> int:
    try:
        orgs = (buffer_call("query GetOrganizations { account { organizations { id name } } }").get("account") or {}).get("organizations") or []
        for o in orgs:
            chans = buffer_call("query GetChannels { channels(input: { organizationId: " + gql(o.get("id")) + " }) { id name service } }").get("channels") or []
            say(f"{o.get('name')}:")
            for c in chans:
                say(f"  {c.get('service')}: {c.get('name')}  id {c.get('id')}")
        if not orgs:
            say("No organizations on this Buffer account. Connect a channel in Buffer first.")
        return 0
    except ServiceError as exc:
        say(str(exc))
        return 1


class QuietParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stdout)
        say("I did not understand that command. Check the words after the script name against the usage line above.")
        sys.exit(2)


def main() -> int:
    if any(re.match(r"^--?(api[-_]?key|key|token|password|secret)(=|$)", str(x), re.I) for x in sys.argv[1:]):
        say("Stopped: a key or password never goes on a command line. You put it in your key file yourself.")
        return 2
    ap = QuietParser(description="The content calendar, approval and scheduling.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("calendar", "review", "approve", "push"):
        p = sub.add_parser(name)
        p.add_argument("--plan", required=True)
        if name == "review":
            p.add_argument("--no-open", action="store_true")
        if name == "approve":
            p.add_argument("--code", required=True)
        if name == "push":
            p.add_argument("--confirm", action="store_true")
    p = sub.add_parser("check")
    p.add_argument("service", choices=["buffer", "wordpress"])
    sub.add_parser("channels")
    a = ap.parse_args()
    table = {"calendar": cmd_calendar, "review": cmd_review, "approve": cmd_approve, "push": cmd_push, "check": cmd_check, "channels": cmd_channels}
    try:
        return table[a.cmd](a)
    except SystemExit:
        raise
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong ({type(exc).__name__}). Nothing else was sent. Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
