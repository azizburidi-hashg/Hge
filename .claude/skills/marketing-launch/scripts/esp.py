#!/usr/bin/env python3
"""esp.py: schedule the 13 weekly newsletter issues in the person's own newsletter tool, after the owner approves them once.

    python esp.py check    --esp kit|mailchimp|beehiiv                  proves the key; lists audiences or publications
    python esp.py review   --work emails-out/<name> --esp kit [--list ID | --publication pub_ID] --time 09:00 --utc-offset=-05:00
                                                                        shows every issue; the code goes to a file for the owner only
    python esp.py approve  --work ... --esp ... [same options] --code THE-CODE         the owner runs this line themselves
    python esp.py schedule --work ... --esp ... [same options]           puts every approved issue on its date in the tool
    python esp.py export   --work emails-out/<name>                      one HTML and one text file per issue, for any other tool

Standard library only. Keys come from ~/.config/claude-skills/keys.env (KIT_API_KEY, MAILCHIMP_API_KEY or BEEHIIV_API_KEY),
filled in by the person; no key is ever printed.

The newsletter goes to people who signed up for it in that tool. It is never sent to a scraped or bought list: these tools
forbid that in their terms, and the cold track (sequence.py) is the way to reach people who have not signed up.

The approval works like send_queue.py: review writes a code to ~/.config/claude-skills/approval-code.txt and opens it for
the owner, never printing it. schedule refuses anything unapproved or changed since, and never schedules an issue twice.
Each tool adds its own unsubscribe link and address footer (for Mailchimp this script adds Mailchimp's own tags).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import send_queue as sq  # noqa: E402

KEYS = {"kit": "KIT_API_KEY", "mailchimp": "MAILCHIMP_API_KEY", "beehiiv": "BEEHIIV_API_KEY"}
KEY_PAGES = {"kit": "https://app.kit.com/account_settings/developer_settings", "mailchimp": "https://mailchimp.com/help/about-api-keys/",
             "beehiiv": "https://developers.beehiiv.com/welcome/create-an-api-key"}


def say(msg: str = "") -> None:
    print(msg, flush=True)


def test_base(name: str):
    value = os.environ.get(name, "").rstrip("/")
    host = urllib.parse.urlsplit(value).hostname or "" if value else ""
    return value if host in ("127.0.0.1", "localhost", "::1") else None


def base_url(esp: str, key: str) -> str:
    if esp == "kit":
        return test_base("KIT_TEST_BASE") or "https://api.kit.com/v4"
    if esp == "beehiiv":
        return test_base("BEEHIIV_TEST_BASE") or "https://api.beehiiv.com/v2"
    dc = key.rsplit("-", 1)[-1] if "-" in key else ""
    if not re.fullmatch(r"[a-z]{2}\d{1,3}", dc):
        raise RuntimeError("That Mailchimp key does not end in a data center like -us21. Copy the whole key again.")
    return test_base("MAILCHIMP_TEST_BASE") or f"https://{dc}.api.mailchimp.com/3.0"


def need_key(esp: str):
    key = sq.read_keys().get(KEYS[esp], "")
    if not key:
        say(f"There is no {KEYS[esp]} yet. The steps are in references/newsletter-tools.md. Make the key at {KEY_PAGES[esp]}, then put it "
            f"in {sq.KEYS_FILE} as {KEYS[esp]}=... yourself. Never paste it into this chat.")
    return key or None


def call(esp: str, key: str, method: str, path: str, body=None):
    req = urllib.request.Request(base_url(esp, key) + path, data=json.dumps(body).encode("utf-8") if body is not None else None, method=method)
    if esp == "kit":
        req.add_header("X-Kit-Api-Key", key)
    else:
        req.add_header("Authorization", f"Bearer {key}")
    req.add_header("User-Agent", "claude-skill-emails")
    req.add_header("Accept", "application/json")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    name = esp.title() if esp != "beehiiv" else "beehiiv"
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            text = r.read().decode("utf-8", "replace")
            return json.loads(text) if text.strip() else {}
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise RuntimeError(f"{name} rejected the key. Make a new one and put it in {sq.KEYS_FILE}.") from None
        if exc.code == 403:
            raise RuntimeError(f"{name} says this account or plan cannot do that through its API. For beehiiv, posts by API need the Pro plan; "
                               "for Mailchimp, scheduling needs a paid plan.") from None
        if exc.code == 429:
            raise RuntimeError(f"{name} says too many requests. Wait a minute and run this again; nothing is scheduled twice.") from None
        raise RuntimeError(f"{name} refused the request (status {exc.code}).") from None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise RuntimeError(f"Could not reach {name} ({getattr(exc, 'reason', exc)}). Check your connection.") from None


def load(path: Path, what: str):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError:
        raise SystemExit(f"I could not find the {what} at {path}.")
    except ValueError as exc:
        raise SystemExit(f"The {what} at {path} is not valid JSON: {exc}")


def issues(work: Path) -> list:
    cal = load(work / "calendar.json", "calendar")
    by = {e.get("slot"): e for e in load(work / "emails.json", "emails")}
    out = []
    for s in sorted((s for s in cal["slots"] if s["track"] == "newsletter"), key=lambda s: s["day"]):
        e = by.get(s["slot"])
        if not e:
            raise SystemExit(f"There is no newsletter written for {s['slot']} ({s['date']}). Run the email writer's check first.")
        if sq.subject_problem(e.get("subject")):
            raise SystemExit(f"{s['slot']}: the subject is not acceptable because {sq.subject_problem(e.get('subject'))}")
        if re.search(r"\{\{|\}\}", str(e.get("body") or "")):
            raise SystemExit(f"{s['slot']}: a placeholder is left in the body")
        out.append({"slot": s["slot"], "date": s["date"], "subject": e["subject"], "body": e["body"]})
    if not out:
        raise SystemExit("The calendar has no newsletter issues.")
    return out


def when(date_text: str, hhmm: str, offset: str) -> str:
    m = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", hhmm or "")
    o = re.fullmatch(r"([+-])(\d\d):(\d\d)", offset or "")
    if not m or not o:
        raise SystemExit("--time is like 09:00 and --utc-offset is like -05:00 (New York in winter) or +01:00 (Paris in winter).")
    local = datetime.fromisoformat(f"{date_text}T{hhmm}:00")
    shift = timedelta(hours=int(o.group(2)), minutes=int(o.group(3))) * (1 if o.group(1) == "+" else -1)
    return (local - shift).replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def target(a) -> str:
    if a.esp == "mailchimp" and not a.list:
        raise SystemExit("Mailchimp needs --list, the audience ID. Run esp.py check --esp mailchimp to see it.")
    if a.esp == "beehiiv" and not re.fullmatch(r"pub_[0-9a-fA-F-]+", a.publication or ""):
        raise SystemExit("beehiiv needs --publication, the ID that starts with pub_. Run esp.py check --esp beehiiv to see it.")
    if a.esp == "mailchimp" and a.time[-2:] not in ("00", "15", "30", "45"):
        raise SystemExit("Mailchimp only sends on the quarter hour: use a --time ending in :00, :15, :30 or :45.")
    return a.list or a.publication or "all subscribers"


def plan(a) -> tuple:
    work = Path(a.work)
    items = issues(work)
    dest = target(a)
    for it in items:
        it["send_at"] = when(it["date"], a.time, a.utc_offset)
    fp = hashlib.sha256(json.dumps({"esp": a.esp, "dest": dest, "items": items}, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return work, items, dest, fp


def owner_line(a) -> str:
    script = Path(__file__).resolve().as_posix()
    extra = f" --list {sq.safe_arg(a.list)}" if a.list else (f" --publication {sq.safe_arg(a.publication)}" if a.publication else "")
    return (f"{sq.python_call()} {sq.safe_arg(script)} approve --work {sq.safe_arg(Path(a.work).resolve().as_posix())} --esp {a.esp}{extra} "
            f"--time {a.time} --utc-offset={a.utc_offset} --code THE-CODE")


def cmd_check(a) -> int:
    key = need_key(a.esp)
    if not key:
        return 3
    try:
        if a.esp == "kit":
            data = call("kit", key, "GET", "/account")
            say(f"Kit key works. Account: {(data.get('account') or {}).get('name') or 'found'}.")
        elif a.esp == "mailchimp":
            data = call("mailchimp", key, "GET", "/lists?count=50")
            say(f"Mailchimp key works. Audiences: {len(data.get('lists') or [])}.")
            for li in data.get("lists") or []:
                say(f"  {li.get('id')}  {li.get('name')}  ({(li.get('stats') or {}).get('member_count', '?')} subscribers)")
        else:
            data = call("beehiiv", key, "GET", "/publications?limit=100")
            say(f"beehiiv key works. Publications: {len(data.get('data') or [])}.")
            for p in data.get("data") or []:
                say(f"  {p.get('id')}  {p.get('name')}")
    except RuntimeError as exc:
        say(str(exc))
        return 1
    return 0


def cmd_review(a) -> int:
    work, items, dest, fp = plan(a)
    say(f"{len(items)} newsletter issues for {a.esp} ({dest}), each to the people who signed up there:")
    for it in items:
        say("-" * 50)
        say(f"{it['date']} at {a.time} (UTC offset {a.utc_offset})\nSubject: {it['subject']}\n\n{it['body']}")
    say("-" * 50)
    try:
        line = owner_line(a)
    except ValueError as err:
        say(str(err))
        return 5
    code_file = sq.code_path()
    code_file.parent.mkdir(parents=True, exist_ok=True)
    blocks = "\n\n".join(f"{it['date']} {a.time}\nSubject: {it['subject']}\n\n{it['body']}" for it in items)
    code_file.write_text(f"Approval code: {fp[:8]}\n\nThis approves scheduling these {len(items)} newsletter issues in {a.esp} ({dest}).\n"
                         "If they differ from what Claude showed you, do not approve them. Any change makes this code stop working.\n\n" + blocks + "\n",
                         encoding="utf-8")
    opened = False if a.no_open else sq.open_for_owner(code_file)
    say("The approval code is NOT shown here. It is in a file for the owner only: " + str(code_file))
    say("I opened that file for them." if opened else "Ask the owner to open that file themselves. Do not open it for them.")
    say("Claude: never read, open, print or search that file. Paste every issue above into your message. Then give the owner this line to run themselves:")
    say(line)
    return 0


def approval_file(work: Path) -> Path:
    return work / "newsletter.approved.json"


def cmd_approve(a) -> int:
    work, items, dest, fp = plan(a)
    if a.code.strip().lower() != fp[:8]:
        say("That approval code does not match these issues. Run review again, show the owner, and use the new code.")
        return 5
    approval_file(work).write_text(json.dumps({"fingerprint": fp, "esp": a.esp, "dest": dest, "count": len(items),
                                               "approved_at": datetime.now().isoformat(timespec="seconds")}, indent=1), encoding="utf-8")
    say(f"Approved {len(items)} newsletter issues for {a.esp}.")
    return 0


def html_of(body: str, esp: str) -> str:
    paras = "".join(f"<p>{html.escape(p).replace(chr(10), '<br/>')}</p>" for p in re.split(r"\n\s*\n", body.strip()) if p.strip())
    if esp == "mailchimp":
        paras += '<p style="font-size:12px;color:#666">*|LIST:ADDRESSLINE|*<br/><a href="*|UNSUB|*">Unsubscribe</a></p>'
    return paras


def cmd_schedule(a) -> int:
    work, items, dest, fp = plan(a)
    try:
        approval = json.loads(approval_file(work).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        say("These issues have not been approved, so nothing was scheduled. Run review, show the owner, and let them approve it.")
        return 5
    if approval.get("fingerprint") != fp:
        say("The issues, the tool, the audience or the time changed after approval, so nothing was scheduled. Run review again.")
        return 5
    key = need_key(a.esp)
    if not key:
        return 3
    sender = sq.load_sender(a.sender) if a.sender else {}
    done_path = work / "newsletter-scheduled.json"
    done = json.loads(done_path.read_text(encoding="utf-8")) if done_path.exists() else {}
    made = 0
    for it in items:
        tag = f"{a.esp}:{dest}:{it['slot']}:{it['send_at']}"
        if tag in done:
            continue
        try:
            if a.esp == "kit":
                res = call("kit", key, "POST", "/broadcasts", {"subject": it["subject"], "content": html_of(it["body"], "kit"), "description": f"Newsletter {it['slot']}",
                                                             "public": False, "send_at": it["send_at"]})
                ref = (res.get("broadcast") or {}).get("id")
            elif a.esp == "beehiiv":
                res = call("beehiiv", key, "POST", f"/publications/{dest}/posts", {"title": it["subject"], "body_content": html_of(it["body"], "beehiiv"),
                                                                                  "status": "confirmed", "scheduled_at": it["send_at"]})
                ref = (res.get("data") or {}).get("id")
            else:
                settings = {"subject_line": it["subject"], "title": f"Newsletter {it['slot']} {it['date']}"}
                if sender.get("from_name"):
                    settings["from_name"] = sender["from_name"]
                if sender.get("reply_to") or sender.get("from_email"):
                    settings["reply_to"] = sender.get("reply_to") or sender.get("from_email")
                camp = call("mailchimp", key, "POST", "/campaigns", {"type": "regular", "recipients": {"list_id": dest}, "settings": settings})
                ref = camp.get("id")
                call("mailchimp", key, "PUT", f"/campaigns/{ref}/content", {"html": html_of(it["body"], "mailchimp"), "plain_text": it["body"]})
                call("mailchimp", key, "POST", f"/campaigns/{ref}/actions/schedule", {"schedule_time": it["send_at"]})
        except RuntimeError as exc:
            say(f"{it['slot']}: {exc} Issues already scheduled stay scheduled; run this again to carry on.")
            done_path.write_text(json.dumps(done, indent=1), encoding="utf-8")
            return 1
        done[tag] = {"id": ref, "at": datetime.now().isoformat(timespec="seconds")}
        made += 1
    done_path.write_text(json.dumps(done, indent=1), encoding="utf-8")
    say(f"Scheduled {made} issues in {a.esp} ({len(items) - made} were already scheduled). Each goes out on its date by itself, to your subscribers there. "
        f"To change or cancel one, open it in {a.esp}.")
    return 0


def cmd_export(a) -> int:
    work = Path(a.work)
    folder = work / "newsletter"
    folder.mkdir(parents=True, exist_ok=True)
    items = issues(work)
    for it in items:
        stem = f"{it['date']}-{it['slot']}"
        (folder / f"{stem}.txt").write_text(f"Subject: {it['subject']}\n\n{it['body']}\n", encoding="utf-8")
        (folder / f"{stem}.html").write_text(f"<!-- Subject: {html.escape(it['subject'])} -->\n{html_of(it['body'], 'other')}\n", encoding="utf-8")
    say(f"Wrote {len(items)} issues to {folder}, each as text and HTML, named by its send date. Schedule each one in your tool on that date.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Schedule the weekly newsletter in the person's own tool.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("--esp", choices=sorted(KEYS), required=True)
    for name in ("review", "approve", "schedule"):
        p = sub.add_parser(name)
        p.add_argument("--work", required=True)
        p.add_argument("--esp", choices=sorted(KEYS), required=True)
        p.add_argument("--list", help="Mailchimp audience ID")
        p.add_argument("--publication", help="beehiiv publication ID, starting pub_")
        p.add_argument("--time", default="09:00")
        p.add_argument("--utc-offset", default="+00:00")
        if name == "review":
            p.add_argument("--no-open", action="store_true")
        if name == "approve":
            p.add_argument("--code", required=True)
        if name == "schedule":
            p.add_argument("--sender", help="sender.json, for Mailchimp's from name and reply address")
    p = sub.add_parser("export")
    p.add_argument("--work", required=True)
    a = ap.parse_args()
    try:
        return {"check": cmd_check, "review": cmd_review, "approve": cmd_approve, "schedule": cmd_schedule, "export": cmd_export}[a.cmd](a)
    except SystemExit as exc:
        if isinstance(exc.code, str):
            say(exc.code)
            return 2
        raise
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong: {exc}. Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
