#!/usr/bin/env python3
"""accounts.py: which of the owner's own accounts are connected, without ever showing a key.

Run it as: python -I <scripts>/accounts.py ... from the folder Claude Code was opened in, never from the scripts folder.

    python accounts.py status                  every account row: set, not set, done or skipped
    python accounts.py mark <row> done|skipped remember a step
    python accounts.py remember --meta act_123 --google 123-456-7890 --customers <file>   what the weekly check reads (not secrets)

The research tools (Firecrawl, Apify, DataForSEO) are tracked by market.py status. This covers what is connected after the
plan: the ad accounts, the tools that publish, the customers file and the weekly check. Standard library only.
"""
from __future__ import annotations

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
import market  # noqa: E402

STATE = market.CONFIG / "marketing" / "accounts.json"
GOOGLE_KEY = market.CONFIG / "google-ads-key.json"
# (row, what it is, the key names that mean it is set; "|" means any one of them; "file:" means a file that must exist)
ROWS = [
    ("meta-read", "Meta ad account, read only (what each ad set spends and brings in)", ["META_ACCESS_TOKEN"]),
    ("google-read", "Google Ads, read only (what each campaign spends and brings in)", ["file:google-ads-key.json"]),
    ("customers", "Customers by channel (a file from Google Analytics, your booking tool or your CRM)", []),
    ("weekly-task", "The weekly check, a scheduled task in the Claude desktop app", []),
    ("buffer", "Buffer (posts your approved social posts on schedule)", ["BUFFER_API_KEY"]),
    ("wordpress", "WordPress (schedules your approved blog posts)", ["WORDPRESS_URL", "WORDPRESS_USER", "WORDPRESS_APP_PASSWORD"]),
    ("newsletter", "Newsletter tool: Kit, Mailchimp or beehiiv (schedules your approved emails to your own list)",
     ["KIT_API_KEY|MAILCHIMP_API_KEY|BEEHIIV_API_KEY"]),
    ("meta-write", "Meta changes after your yes (budget moves and new ads), a separate key", ["META_WRITE_TOKEN"]),
    ("google-write", "Google Ads changes after your yes (the robot login raised to Standard access)", []),
    ("workflows", "Claude Code workflows, for big teams of agents in /ultramarketing", []),
]


def say(msg: str = "") -> None:
    print(msg, flush=True)


def read_state() -> dict:
    data = market.load_json(STATE, {})
    return data if isinstance(data, dict) else {}


def write_state(state: dict) -> None:
    market.save_json(STATE, state)


def is_set(names: list, have: set) -> bool:
    for n in names:
        if n.startswith("file:"):
            if not (market.CONFIG / n[5:]).is_file():
                return False
        elif not set(n.split("|")) & have:
            return False
    return True


def cmd_status() -> int:
    have = {k for k, v in market.read_keys().items() if v and not v.lower().startswith("your")}
    state = read_state()
    for key, label, names in ROWS:
        mark = state.get(key)
        if names:
            status = "set" if is_set(names, have) else "not set"
            if status == "not set" and mark == "skipped":
                status = "skipped"
            elif status == "set" and mark == "done":
                status = "set, checked"
        else:
            status = mark if mark in ("done", "skipped") else "not done"
        say(f"{label}: {status}")
    remembered = state.get("remember") or {}
    if remembered:
        say("The weekly check reads: " + ", ".join(f"{k} {v}" for k, v in sorted(remembered.items())))
    return 0


def cmd_mark(row: str, value: str) -> int:
    known = [r[0] for r in ROWS]
    if row not in known:
        say(f"I only track: {', '.join(known)}.")
        return 2
    state = read_state()
    state[row] = value
    write_state(state)
    say(f"Saved: {row} is {value}.")
    return 0


def cmd_remember(a) -> int:
    state = read_state()
    keep = state.get("remember") or {}
    if a.meta:
        acct = a.meta.strip()
        acct = "act_" + acct if re.fullmatch(r"\d+", acct) else acct
        if not re.fullmatch(r"act_\d+", acct):
            say("A Meta ad account number looks like act_123456. Ads Manager shows it in the address bar after act=.")
            return 2
        keep["meta"] = acct
    if a.google:
        digits = re.sub(r"\D", "", a.google)
        if len(digits) != 10:
            say("A Google Ads account number has 10 digits, like 123-456-7890.")
            return 2
        keep["google"] = digits
    if a.customers:
        p = Path(a.customers).expanduser()
        if not p.is_file():
            say(f"There is no file at {p}.")
            return 2
        keep["customers"] = str(p.resolve())
    state["remember"] = keep
    write_state(state)
    say("Saved what the weekly check reads: " + ", ".join(f"{k} {v}" for k, v in sorted(keep.items())))
    return 0


def main() -> int:
    if market.refuse_key_args(sys.argv[1:]):
        say(market.KEY_REFUSAL)
        return 2
    ap = market.QuietParser(description="Which accounts are connected. Never shows a key.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("mark")
    p.add_argument("row")
    p.add_argument("state", choices=["done", "skipped"])
    p = sub.add_parser("remember")
    p.add_argument("--meta")
    p.add_argument("--google")
    p.add_argument("--customers")
    sub.add_parser("status")
    a = ap.parse_args()
    try:
        if a.cmd == "mark":
            return cmd_mark(a.row, a.state)
        if a.cmd == "remember":
            return cmd_remember(a)
        return cmd_status()
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong ({type(exc).__name__}). Tell me what you were doing and I will look.")
        return 1


def remembered() -> dict:
    return read_state().get("remember") or {}


if __name__ == "__main__":
    sys.exit(main())
