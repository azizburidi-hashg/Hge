#!/usr/bin/env python3
"""worklog.py: the shared what's working log. Every team reads it, so a win in one channel reaches all the others.

Run it as: python -I <scripts>/worklog.py ... from the folder Claude Code was opened in, never from the scripts folder.

    python worklog.py add --channel meta-ads --what "Ad about the free first visit" --metric "cost per booking" --value 18.5
                          --source "weekly check 2026-12-07" [--whose yours|competitor] [--who NAME] [--link URL] [--words "..."]
    python worklog.py import-steal [--top 10]     add the top ranked competitor wins from brain/market/steal-first.json
    python worklog.py list [--channel meta-ads] [--top 20]
    python worklog.py render                      rewrite brain/marketing/working.md from the log

The log is brain/marketing/working.jsonl, one line per win, each with an id like W001 that plans and drafts cite.
working.md is the same thing written for people and for every agent to read first. Standard library only. It never sends
anything and writes only inside the business folder's brain/marketing/.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
import market  # noqa: E402  the business folder, today() and the small helpers live there
from words import plural, clean_item  # noqa: E402

CHANNELS = ("meta-ads", "google-ads", "instagram", "facebook", "tiktok", "youtube", "linkedin", "email", "blog", "seo",
            "google-business", "website", "reviews")
FROM_STEAL = {"meta": "meta-ads", "google": "google-ads", "instagram": "instagram", "facebook": "facebook", "tiktok": "tiktok",
              "youtube": "youtube", "linkedin": "linkedin", "search": "seo", "ads": "website", "website": "website", "reviews": "reviews"}


def say(msg: str = "") -> None:
    print(msg, flush=True)


def folder(root: Path) -> Path:
    out = root / "brain" / "marketing"
    out.mkdir(parents=True, exist_ok=True)
    return out


def log_path(root: Path) -> Path:
    return folder(root) / "working.jsonl"


def read_log(root: Path) -> list:
    rows = []
    try:
        lines = log_path(root).read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and re.fullmatch(r"W\d{3,}", str(row.get("id") or "")):
            rows.append(row)
    return rows


def next_id(rows: list) -> str:
    n = max((int(r["id"][1:]) for r in rows), default=0) + 1
    return f"W{n:03d}"


def clean_value(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return market.one_line(value, 60)
    return int(number) if number.is_integer() else round(number, 2)


def add(root: Path, entry: dict) -> dict:
    """Add one win. The same channel, link and what is never added twice."""
    rows = read_log(root)
    for r in rows:
        if r.get("channel") == entry.get("channel") and r.get("link") == entry.get("link") and r.get("what") == entry.get("what"):
            return r
    entry = {"id": next_id(rows), "date": market.today(), **entry}
    with log_path(root).open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    render(root)
    return entry


def score(row: dict) -> tuple:
    # Your own results first, then the newest, then the strongest number.
    v = row.get("value")
    return (row.get("whose") != "yours", -int(str(row.get("date", "0")).replace("-", "") or 0), -(v if isinstance(v, (int, float)) else 0))


def render(root: Path) -> Path:
    rows = sorted(read_log(root), key=score)
    out = ["# What Is Working", "",
           "Your own results first, newest first, then your competitors' wins from public data. Each entry has an id, such as W001, "
           "that your plan and every ad, post, email and blog built on it name.", ""]
    if not rows:
        out.append("Nothing logged yet.")
    by_channel: dict = {}
    for r in rows:
        by_channel.setdefault(r.get("channel", "other"), []).append(r)
    for ch in sorted(by_channel, key=lambda c: min(score(x) for x in by_channel[c])):
        out += [f"## {ch.replace('-', ' ').title()}", ""]
        for r in by_channel[ch][:12]:
            who = "Yours" if r.get("whose") == "yours" else (r.get("who") or "A competitor")
            line = f"- **{r['id']}** ({r.get('date')}) {who}: {r.get('what')}. {r.get('metric')}: {r.get('value')}. Source: {r.get('source')}."
            if r.get("link"):
                line += f" {r['link']}"
            if r.get("words"):
                line += f" Their words, for structure only: \"{market.one_line(r['words'], 160)}\""
            if r.get("spread_to"):
                line += f" Already turned into: {', '.join(r['spread_to'])}."
            out.append(line)
        out.append("")
    path = folder(root) / "working.md"
    path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8", newline="\n")
    return path


def mark_spread(root: Path, wid: str, channels: list) -> None:
    rows = read_log(root)
    for r in rows:
        if r["id"] == wid:
            r["spread_to"] = sorted(set(r.get("spread_to") or []) | set(channels))
    log_path(root).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    render(root)


def cmd_add(a, root: Path) -> int:
    if a.channel not in CHANNELS:
        say(f"The channel has to be one of: {', '.join(CHANNELS)}.")
        return 2
    if a.link and not market.safe_url(a.link):
        say("The link has to start with http:// or https://.")
        return 2
    if not a.what.strip() or not a.metric.strip() or not a.source.strip():
        say("Say what worked (--what), the number that shows it (--metric and --value) and where the number came from (--source).")
        return 2
    entry = {"channel": a.channel, "whose": a.whose, "who": market.one_line(a.who or ("you" if a.whose == "yours" else ""), 80),
             "what": market.one_line(a.what, 200), "metric": market.one_line(a.metric, 80), "value": clean_value(a.value),
             "source": market.one_line(a.source, 120), "link": a.link or "", "words": market.one_line(a.words or "", 400)}
    got = add(root, entry)
    say(f"Logged {got['id']}: {got['what']} ({got['channel']}). Every team reads it from {folder(root) / 'working.md'}.")
    return 0


def cmd_import_steal(a, root: Path) -> int:
    data = market.load_json(root / "brain" / "market" / "steal-first.json", None)
    if not isinstance(data, dict) or not data.get("items"):
        say("There is no ranked competitor research yet (brain/market/steal-first.json). Run the research first: market.py steal.")
        return 2
    added = 0
    btype = (market.load_json(root / "brain" / "marketing" / "business-type.json", {}) or {}).get("type", "local")
    for x in data["items"][: a.top]:
        if not isinstance(x, dict):
            continue
        if x.get("platform") == "reviews" and btype != "local":
            continue  # Google review complaints only teach a local service business anything
        ev = x.get("evidence") or {}
        number = next(((k, v) for k, v in ev.items() if isinstance(v, (int, float)) and not isinstance(v, bool)), ("", ""))
        entry = {"channel": FROM_STEAL.get(x.get("platform"), "website"), "whose": "competitor", "who": market.one_line(x.get("competitor"), 80),
                 "what": market.one_line(x.get("why"), 200), "metric": number[0].replace("_", " "), "value": clean_value(number[1]),
                 "source": f"competitor research {data.get('date')}, item {x.get('id')}", "link": x.get("link") or "",
                 "words": clean_item(x.get("words") or "", 400) or ""}
        before = len(read_log(root))
        add(root, entry)
        added += len(read_log(root)) - before
    say(f"Added {plural(added, 'competitor win')} to the log, {plural(len(read_log(root)), 'entry', 'entries')} in all.")
    return 0


def cmd_list(a, root: Path) -> int:
    rows = [r for r in sorted(read_log(root), key=score) if not a.channel or r.get("channel") == a.channel]
    if not rows:
        say("Nothing logged yet." if not a.channel else f"Nothing logged for {a.channel} yet.")
        return 0
    for r in rows[: a.top]:
        say(f"{r['id']} {r.get('channel')} ({'yours' if r.get('whose') == 'yours' else r.get('who')}): {r.get('what')}. "
            f"{r.get('metric')}: {r.get('value')}")
    return 0


def main() -> int:
    if market.refuse_key_args(sys.argv[1:]):
        say(market.KEY_REFUSAL)
        return 2
    ap = market.QuietParser(description="The shared what's working log.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--channel", required=True)
    p.add_argument("--what", required=True)
    p.add_argument("--metric", required=True)
    p.add_argument("--value", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--whose", choices=["yours", "competitor"], default="yours")
    p.add_argument("--who")
    p.add_argument("--link")
    p.add_argument("--words")
    p = sub.add_parser("import-steal")
    p.add_argument("--top", type=int, default=10)
    p = sub.add_parser("list")
    p.add_argument("--channel")
    p.add_argument("--top", type=int, default=20)
    sub.add_parser("render")
    a = ap.parse_args()
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    try:
        if a.cmd == "render":
            say(f"Wrote {render(root)}")
            return 0
        return {"add": cmd_add, "import-steal": cmd_import_steal, "list": cmd_list}[a.cmd](a, root)
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong ({type(exc).__name__}). Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
