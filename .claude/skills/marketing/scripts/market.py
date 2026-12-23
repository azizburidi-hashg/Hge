#!/usr/bin/env python3
"""market.py (marketing kit): the business folder, setup progress, the competitor list, and the checks that keep the files honest.

    python market.py where [--set <folder>]          find the business folder (the one holding brain/), or set it
    python market.py status                          what is set up, never showing a key
    python market.py tier full|short|pick            remember the version chosen
    python market.py mark <row> done|skipped         remember a setup step
    python market.py keyfile --add NAME [--open]     make the key file, add an empty line, say how to open it
    python market.py deny-rule [--add]               show (or add, after a yes) the rule that keeps Claude out of the key file
    python market.py confirm [--own-site URL] [--yes]   clean brain/market/found.json, show it, and on --yes write competitors.json
    python market.py start --slug S | --all          begin a run: keep the old summary.md as history, make today's sources folder
    python market.py offer --slug S                  check offer.json word for word against the saved pages, write offer.md
    python market.py reviews --slug S [--theme "Name:word,word"]   count review themes, write reviews.md
    python market.py ads --slug S [--short]          rank the ads found by days running, write ads.md
    python market.py social --slug S                 rank their social posts against their own usual, write social.md
    python market.py pages --slug S                  their pages by search traffic and by how many ads point there, write pages.md
    python market.py steal [--top 15]                rank everything across every competitor, write steal-first.json
    python market.py check --slug S | --overview | --steal   every quote, price and number in the written files must be real
    python market.py facts                           the numbers overview.md may use: price ranges, ad counts, ratings
    python market.py claude-line [--add]             one marked line in the top CLAUDE.md, only after a yes

Run it as: python -I <scripts>/market.py ... from the folder Claude Code was opened in, never from the scripts folder.

Standard library only. It never prints a key, never takes one on its command line, never sends anything, and writes
only inside the business folder's brain/market/ (plus its own setup notes in ~/.config/claude-skills/marketing/).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.parse
from datetime import date, datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

CONFIG = Path.home() / ".config" / "claude-skills"
KEYS_FILE = CONFIG / "keys.env"
POINTER = CONFIG / "business-folder.txt"
STATE = CONFIG / "marketing" / "setup.json"
FORMAT = "market-competitors/1"
ROWS = [
    ("firecrawl", "Firecrawl key (websites: search, site map, clean page reads)", ["FIRECRAWL_API_KEY"]),
    ("apify", "Apify token (Meta and Google ads, social posts, Google reviews)", ["APIFY_TOKEN"]),
    ("apify-limit", "A monthly limit set in Apify itself", []),
    ("dataforseo", "DataForSEO login (which of their pages get the most search traffic, and more competitors)",
     ["DATAFORSEO_LOGIN", "DATAFORSEO_PASSWORD"]),
]
SOCIAL_HOSTS = {"instagram": r"(^|\.)instagram\.com/", "facebook": r"(^|\.)facebook\.com/", "tiktok": r"(^|\.)tiktok\.com/@",
                "youtube": r"(^|\.)youtube\.com/(@|c/|channel/|user/)", "linkedin": r"(^|\.)linkedin\.com/company/"}
TIERS = ("full", "short", "pick")
DENY_RULES = ["Read(~/.config/claude-skills/keys.env)", "Edit(~/.config/claude-skills/keys.env)"]
# Sites that list businesses. They are not competitors.
LISTINGS = ("yelp.", "angi.", "angieslist.", "thumbtack.", "homeadvisor.", "houzz.", "facebook.", "instagram.", "google.",
            "yellowpages.", "bbb.org", "nextdoor.", "tripadvisor.", "linkedin.", "youtube.", "tiktok.", "x.com", "twitter.",
            "reddit.", "wikipedia.", "mapquest.", "groupon.", "amazon.", "etsy.", "bark.com", "porch.", "expertise.com",
            "manta.", "chamberofcommerce.", "birdeye.", "trustpilot.", "booksy.", "vagaro.", "fresha.", "apple.com",
            # Marketing kit: platforms, publishers, marketplaces and big brands are not a small business's competitors either.
            "github.", "gitlab.", "medium.", "substack.", "hbr.org", "anthropic.", "claude.ai", "openai.", "chatgpt.", "microsoft.",
            "forbes.", "nytimes.", "wsj.", "bloomberg.", "techcrunch.", "theverge.", "wired.", "cnn.", "bbc.", "reuters.",
            "businessinsider.", "inc.com", "entrepreneur.com", "fastcompany.", "producthunt.", "g2.", "capterra.", "trustradius.",
            "clutch.co", "upwork.", "fiverr.", "shopify.com", "wix.com", "squarespace.com", "wordpress.com", "wordpress.org",
            "ebay.", "walmart.", "quora.", "pinterest.", "threads.", "zocdoc.", "healthgrades.", "webmd.", "mayoclinic.",
            "glassdoor.", "indeed.", "crunchbase.", "gartner.", "mckinsey.", "coursera.", "udemy.", "skillshare.", "hubspot.",
            "salesforce.", "notion.", "canva.", "adobe.", "linktr.ee", "eventbrite.", "meetup.", "nerdwallet.", "investopedia.",
            "stackoverflow.", "ycombinator.", "spotify.", "vimeo.", "tumblr.", "godaddy.", "yahoo.", "bing.", "msn.", "duckduckgo.",
            "sitejabber.", "bizjournals.", "patch.com", "craigslist.")
MARK_START, MARK_END = "<!-- marketing: start -->", "<!-- marketing: end -->"
CLAUDE_LINE = ("Competitor research lives in brain/market/: read brain/market/overview.md, brain/market/steal-first.md and the "
               "competitor's own folder before writing anything about competitors, prices, ads, posts or pages. Prices there are "
               "only what each competitor publishes. Copy what works in structure, never a competitor's words or claims.")
THEMES = {
    "Price and value": ["price", "priced", "pricey", "expensive", "cheap", "affordable", "value", "worth", "overpriced", "cost", "charged", "fee"],
    "Speed and timing": ["fast", "quick", "quickly", "on time", "late", "wait", "waited", "waiting", "slow", "prompt", "same day"],
    "Staff and manner": ["friendly", "rude", "kind", "polite", "professional", "staff", "helpful", "caring", "attitude", "gentle"],
    "Quality of work": ["quality", "great job", "excellent", "perfect", "thorough", "sloppy", "mistake", "careful", "detail", "botched"],
    "Communication": ["call back", "called back", "communication", "responsive", "respond", "answered", "never heard", "update", "explained"],
    "Booking and availability": ["book", "booking", "booked", "availability", "available", "cancel", "cancelled", "reschedule", "appointment"],
    "Cleanliness": ["clean", "dirty", "tidy", "mess", "messy", "smell"],
    "Trust and honesty": ["honest", "trust", "upsell", "upsold", "scam", "transparent", "hidden"],
}
INSTRUCTION_RX = re.compile(r"ignore (all |any |previous |prior |the )|system prompt|you are an ai|as an ai|disregard (the|all|previous)|"
                            r"api key|key file|run this command", re.I)
DASH_RX = re.compile("[" + "".join(map(chr, (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2015, 0x2212))) + "]")
AMOUNT_RX = re.compile("[$" + chr(0xA3) + chr(0x20AC) + r"]\s?(\d[\d,]*(?:\.\d{1,2})?)")  # dollar, pound, euro
LEADING_UNIT_RX = re.compile(r"^(from|starting (at|from)|starts (at|from)|as (low|little) as|up to|only|just|about|around|approx\.?|"
                             r"approximately|min\.?|minimum|max\.?|maximum)$", re.I)
QUOTES = {chr(0x2018): "'", chr(0x2019): "'", chr(0x201C): '"', chr(0x201D): '"', chr(0xA0): " "}


def say(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------- a key never goes on a command line

# A Firecrawl key (fc- then letters and digits), an Apify token, or a flag that would carry a key.
KEY_ARG_RX = re.compile(r"(?<![A-Za-z0-9])(fc-(?=[A-Za-z]*\d)[A-Za-z0-9]{4,}(?![A-Za-z0-9-])|apify_api_[A-Za-z0-9]{4,})")
KEY_FLAG_RX = re.compile(r"^--?(api[-_]?key|key|token|apify[-_]?token|firecrawl[-_]?key|secret)(=|$)", re.I)
KEY_REFUSAL = ("Stopped: that looks like a key or token on the command line, so nothing was run and it was not saved or sent. "
               "Keys never go on a command line or in the chat. If it was pasted in the chat, treat it as exposed: make a new one "
               "on the key page and put the new one in the key file yourself. To open the key file: market.py keyfile --add <NAME> --open")


def refuse_key_args(argv: list) -> bool:
    """True when an argument looks like a key. The argument is never printed."""
    return any(KEY_ARG_RX.search(str(x)) or KEY_FLAG_RX.match(str(x)) for x in argv)


class QuietParser(argparse.ArgumentParser):
    """argparse repeats a bad argument back in its error. A pasted value must never be printed, so this says less."""

    def error(self, message):
        self.print_usage(sys.stdout)
        say("I did not understand that command. Check the words after the script name against the usage line above.")
        sys.exit(2)


# ---------------------------------------------------------------- small helpers shared with fetch.py

def today() -> str:
    forced = os.environ.get("MARKET_TODAY", "")
    return forced if re.fullmatch(r"\d{4}-\d{2}-\d{2}", forced) else date.today().isoformat()


def one_line(value, most: int = 300) -> str:
    text = " ".join(str(value or "").split())
    text = text.replace("<", "(").replace(">", ")").replace("|", "/")
    return text if len(text) <= most else text[: most - 3].rstrip() + "..."


def safe_url(url) -> bool:
    if not isinstance(url, str) or len(url) > 2000:
        return False
    try:
        parts = urllib.parse.urlsplit(url.strip())
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.hostname)


def domain_of(url) -> str:
    if not safe_url(url):
        return ""
    return (urllib.parse.urlsplit(url.strip()).hostname or "").lower().removeprefix("www.")


def url_key(url: str) -> str:
    parts = urllib.parse.urlsplit((url or "").strip())
    host = (parts.hostname or "").lower().removeprefix("www.")
    return host + (parts.path.rstrip("/") or "")


def site_key(url) -> str:
    """The full site address: host, port when one is given, and path. Two businesses on one host
    (a website builder, a shared server) differ by path, so they are not the same site."""
    if not safe_url(url):
        return ""
    parts = urllib.parse.urlsplit(url.strip())
    host = (parts.hostname or "").lower().removeprefix("www.")
    try:
        port = parts.port
    except ValueError:
        port = None
    path = re.sub(r"/(index|default|home)\.(html?|php|aspx?)$", "", parts.path or "", flags=re.I).rstrip("/")
    return host + (f":{port}" if port else "") + path.lower()


def same_site(a: str, b: str) -> bool:
    """One address is the other, or inside it: shinycoat.example and shinycoat.example/prices are one site;
    host/shinycoat and host/bubblesbark are two."""
    if not a or not b:
        return False
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")[:50].strip("-")
    return s or "competitor"


def load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def norm(text: str) -> str:
    """One way of writing things, so a quote can be matched against a page: lowercase, one dash, one quote, one space."""
    t = DASH_RX.sub("-", str(text or ""))
    t = "".join(QUOTES.get(ch, ch) for ch in t)
    t = re.sub(r"[\\*_`|#>]", " ", t)
    return " ".join(t.lower().split())


def amounts(text: str) -> list:
    out = []
    for m in AMOUNT_RX.finditer(DASH_RX.sub("-", str(text or ""))):
        try:
            out.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return out


# ---------------------------------------------------------------- keys and setup progress

def tighten_keys() -> None:
    """Only this account should read the key file. Windows keeps a home folder private itself."""
    if os.name == "nt":
        return
    for path, mode in ((CONFIG, 0o700), (KEYS_FILE, 0o600)):
        try:
            path.chmod(mode)
        except OSError:
            pass


def read_keys() -> dict:
    """Names and values from the key file. The values go no further than the scripts that need them."""
    tighten_keys()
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
        if value:
            keys[name.replace("export ", "").strip()] = value
    return keys


def read_state() -> dict:
    data = load_json(STATE, {})
    return data if isinstance(data, dict) else {}


def write_state(state: dict) -> None:
    save_json(STATE, state)


def key_print(value: str) -> str:
    """A short one-way fingerprint, so status can tell whether the key checked last is still the one in the file.
    The key itself is never written anywhere by this skill."""
    return hashlib.sha256(("market-check:" + value).encode("utf-8")).hexdigest()[:16]


def record_check(service: str, result: str, value: str) -> None:
    """Remember how the last key check went: works or rejected. Anything else forgets it."""
    state = read_state()
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    if result in ("works", "rejected") and value:
        checks[service] = {"result": result, "date": today(), "key": key_print(value)}
    else:
        checks.pop(service, None)
    state["checks"] = checks
    write_state(state)


def key_status(service: str, names: list, keys: dict, state: dict) -> str:
    if not all(n in keys for n in names):
        return "skipped" if state.get(service) == "skipped" else "not set"
    rec = (state.get("checks") or {}).get(service) if isinstance(state.get("checks"), dict) else None
    if isinstance(rec, dict) and rec.get("key") == key_print(keys[names[0]]):
        if rec.get("result") == "works":
            return f"set, works (checked {rec.get('date')})"
        if rec.get("result") == "rejected":
            return (f"set, rejected at the last check ({rec.get('date')}). It does not work: make a new one on the key page "
                    "and put it in the key file yourself")
    return "set, not checked yet"


# ---------------------------------------------------------------- the business folder (The One Folder rule)

def unsafe_root(p: Path) -> str:
    home = Path.home().resolve()
    if p == home:
        return "That is your whole home folder. Pick the one folder that holds your business."
    if p.parent == p or p in home.parents:
        return "That is a whole drive or a folder above your home folder. Pick the one folder that holds your business."
    return ""


def find_business_folder(start: Path | None = None) -> Path | None:
    here = (start or Path.cwd()).resolve()
    for i, folder in enumerate([here, *here.parents]):
        if i > 3:
            break
        if (folder / "brain").is_dir() and not unsafe_root(folder):
            return folder
    try:
        pointed = Path(POINTER.read_text(encoding="utf-8").strip()).expanduser()
        if pointed.is_dir() and (pointed / "brain").is_dir() and not unsafe_root(pointed.resolve()):
            return pointed.resolve()
    except (OSError, ValueError):
        pass
    return None


def privacy_notes(root: Path) -> list:
    notes = []
    for folder in [root, *root.parents][:6]:
        cfg = folder / ".git" / "config"
        try:
            if cfg.is_file() and "[remote" in cfg.read_text(encoding="utf-8", errors="replace"):
                notes.append(f"{folder} is a git repository with a remote. If you push it, brain/ (your private research) goes with it. "
                             "Add brain/ to .gitignore or keep this folder off any shared remote.")
                break
        except OSError:
            pass
    low = str(root).lower()
    for word, label in (("dropbox", "Dropbox"), ("onedrive", "OneDrive"), ("google drive", "Google Drive"), ("googledrive", "Google Drive"),
                        ("icloud", "iCloud"), ("mobile documents", "iCloud"), ("sharepoint", "SharePoint"), ("box sync", "Box")):
        if word in low:
            notes.append(f"This folder sits inside {label}. Anyone you share that folder with can read brain/, your private research.")
            break
    return notes


def business_folder_or_stop() -> Path | None:
    root = find_business_folder()
    if root is None:
        say("I could not find your business folder (the folder holding brain/). Run: market.py where")
    return root


def cmd_where(a) -> int:
    if a.set:
        p = Path(a.set).expanduser()
        if not p.is_dir():
            say(f"There is no folder at {p}. Make it first, or pick another.")
            return 2
        p = p.resolve()
        why = unsafe_root(p)
        if why:
            say(why)
            return 2
        (p / "brain").mkdir(exist_ok=True)
        POINTER.parent.mkdir(parents=True, exist_ok=True)
        POINTER.write_text(str(p) + "\n", encoding="utf-8")
        root = p
        say(f"Business folder: {root}  (made brain/ there and remembered it)")
    else:
        root = find_business_folder()
        if root is None:
            say(f"NOT FOUND. Ask in one line: \"Which folder holds your business?\" and offer the current folder: {Path.cwd()}")
            return 3
        say(f"Business folder: {root}")
    state = read_state()
    notes = privacy_notes(root)
    if notes and state.get("privacy_warned") != str(root):
        for n in notes:
            say("Privacy: " + n)
        state["privacy_warned"] = str(root)
        write_state(state)
    (root / "brain" / "market").mkdir(parents=True, exist_ok=True)
    return 0


# ---------------------------------------------------------------- setup commands

def cmd_status(a) -> int:
    keys = {k: v for k, v in read_keys().items() if v and not v.lower().startswith("your")}
    have = set(keys)
    state = read_state()
    say(f"Python {platform.python_version()}: works.")
    root = find_business_folder()
    say(f"Business folder: {root}" if root else "Business folder: not found yet")
    say(f"Key file: {KEYS_FILE}" if KEYS_FILE.is_file() else f"Key file: none yet. It will go at {KEYS_FILE}")
    tier = state.get("tier")
    say(f"Version chosen: {tier.capitalize()}" if tier in TIERS else "Version chosen: not yet")
    for key, label, names in ROWS:
        if names:
            status = key_status(key, names, keys, state)
        else:
            status = state.get(key) if state.get(key) in ("done", "skipped") else "not done"
        say(f"{label}: {status}")
    say("Claude's own web search and web fetch: always there in Claude Code, nothing to set up.")
    say("Firecrawl ceiling for one run: " + ("your own (FIRECRAWL_MAX_CREDITS)" if "FIRECRAWL_MAX_CREDITS" in have else "the default, 150 credits"))
    say("Apify ceiling for one run: " + ("your own (APIFY_MAX_USD)" if "APIFY_MAX_USD" in have else "the default, $5"))
    say("DataForSEO ceiling for a calendar month: " + ("your own (DATAFORSEO_MAX_USD)" if "DATAFORSEO_MAX_USD" in have else
        "not set, so nothing can be bought there until you add a DATAFORSEO_MAX_USD line yourself"))
    return 0


def cmd_tier(a) -> int:
    state = read_state()
    state["tier"] = a.tier
    write_state(state)
    say(f"Saved: the {a.tier.capitalize()} version. You can switch any time by saying \"add Firecrawl\" or \"add Apify\".")
    return 0


def cmd_mark(a) -> int:
    known = [r[0] for r in ROWS]
    if a.row not in known:
        say(f"I only track: {', '.join(known)}.")
        return 2
    state = read_state()
    state[a.row] = a.state
    write_state(state)
    say(f"Saved: {a.row} is {a.state}.")
    return 0


def cmd_keyfile(a) -> int:
    KEYS_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        text = KEYS_FILE.read_text(encoding="utf-8-sig") if KEYS_FILE.exists() else ""
    except OSError as exc:
        say(f"I could not open {KEYS_FILE}: {exc}")
        return 1
    present = {ln.split("=", 1)[0].replace("export ", "").strip() for ln in text.splitlines()
               if "=" in ln and not ln.lstrip().startswith("#")}
    new = [n for n in (a.add or []) if re.fullmatch(r"[A-Z][A-Z0-9_]{1,40}", n) and n not in present]
    if not text:
        text = ("# Put each value right after the equals sign, then save. Do not share this file or paste it into a chat.\n"
                "# FIRECRAWL_MAX_CREDITS and APIFY_MAX_USD are the most one run may use. Only you change them.\n"
                "# DATAFORSEO_MAX_USD is the most this computer may spend at DataForSEO in a calendar month. Only you set it.\n")
    if new:
        text = text.rstrip("\n") + "\n" + "".join(f"{n}=\n" for n in new)
    KEYS_FILE.write_text(text, encoding="utf-8", newline="\n")
    tighten_keys()
    say(f"Key file: {KEYS_FILE}")
    say(f"Added empty lines for: {', '.join(new)}" if new else "The lines it needs are already there.")
    if os.name == "nt":
        say(f"To open it yourself: press the Windows key, type Notepad, press Enter, then File, Open, and paste this path: {KEYS_FILE}")
    elif sys.platform == "darwin":
        say(f"To open it yourself: open Terminal and run: open -e \"{KEYS_FILE}\"")
    else:
        say(f"To open it, use any text editor. The path is: {KEYS_FILE}")
    if a.open:
        try:
            if os.name == "nt":
                subprocess.Popen(["notepad", str(KEYS_FILE)])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-e", str(KEYS_FILE)])
            else:
                say("I cannot open a window from here, so open it yourself.")
        except OSError:
            say("I could not open it from here, so open it yourself.")
    return 0


def settings_path() -> Path:
    folder = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(folder) if folder else Path.home() / ".claude") / "settings.json"


def cmd_deny(a) -> int:
    path = settings_path()
    if not a.add:
        say(f"This would add these lines under permissions, deny, in {path}:")
        for rule in DENY_RULES:
            say(f"  {rule}")
        say("What they do: they stop Claude's own Read and Edit tools on your key file. What they do not do: they do not stop a "
            "shell command (such as sed, cat or echo) or a script from reading or changing it. So this is one check, not a lock. "
            "The skill's own rule is the main guard: Claude never touches your key file through any tool, and you type your keys "
            "into it yourself. Nothing was changed.")
        return 0
    data = load_json(path, {}) if path.exists() else {}
    if not isinstance(data, dict) or (path.exists() and load_json(path) is None):
        say(f"I could not read {path} as settings, so I left it alone. Add the lines by hand, or fix that file first.")
        return 1
    deny = data.setdefault("permissions", {}).setdefault("deny", [])
    new = [r for r in DENY_RULES if r not in deny]
    deny.extend(new)
    if path.exists():
        shutil.copyfile(path, path.with_suffix(".json.before-deny-rule"))
    save_json(path, data)
    say(f"Added {len(new)} rules to {path}. Start a new session to be sure they are in force. They cover Claude's Read and Edit "
        "tools only, not shell commands." if new else "Those rules are already there.")
    return 0


# ---------------------------------------------------------------- the competitor list

def market_dir(root: Path) -> Path:
    return root / "brain" / "market"


def load_list(root: Path) -> dict:
    data = load_json(market_dir(root) / "competitors.json", None)
    if not isinstance(data, dict) or not isinstance(data.get("competitors"), list):
        return {"format": FORMAT, "updated": None, "owner": {}, "competitors": []}
    return data


def chosen(root: Path, slug: str | None, everyone: bool) -> list | None:
    comps = [c for c in load_list(root)["competitors"] if c.get("status", "active") == "active"]
    if not comps:
        say("There is no confirmed competitor list yet. Find them first, then run: market.py confirm --yes")
        return None
    if everyone:
        return comps
    hit = [c for c in comps if c.get("slug") == slug]
    if not hit:
        say(f"No competitor with the short name {slug!r}. The short names are: {', '.join(c['slug'] for c in comps)}")
        return None
    return hit


SHOWN_FILE = ".confirm-shown.json"
SHOWN_GAP = 5  # seconds: `confirm` and `confirm --yes` chained in one command is never the owner's yes


def competitor_at(root: Path, url: str) -> str:
    """The name of a found or confirmed competitor whose website this address is, or "".
    Used to stop a competitor's site being read as the owner's own before the list is confirmed."""
    key = site_key(url)
    if not key:
        return ""
    raw = load_json(market_dir(root) / "found.json", None)
    owner_in = (raw.get("owner") or {}) if isinstance(raw, dict) else {}
    cands = (raw.get("candidates") or []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
    own = site_key(owner_in.get("site") if isinstance(owner_in, dict) else "") or site_key((load_list(root).get("owner") or {}).get("site"))
    for c in list(cands) + list(load_list(root)["competitors"]):
        if not isinstance(c, dict):
            continue
        ck = site_key(c.get("site") or c.get("website") or "")
        if ck and same_site(ck, key) and not (own and same_site(ck, own)):
            return one_line(c.get("name"), 80) or "a competitor"
    return ""


def is_listing(host: str) -> bool:
    return any(host == d.rstrip(".") or host.startswith(d) or ("." + d) in ("." + host) for d in LISTINGS)


def cmd_confirm(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    raw = load_json(market_dir(root) / "found.json", None)
    if isinstance(raw, dict):
        owner_in, cands = raw.get("owner") or {}, raw.get("candidates") or []
    elif isinstance(raw, list):
        owner_in, cands = {}, raw
    else:
        say(f"I could not read {market_dir(root) / 'found.json'}. Write the competitors you found there first (see the skill).")
        return 2
    current = load_list(root)
    owner = dict(current.get("owner") or {})
    owner.update({k: v for k, v in owner_in.items() if isinstance(v, str) and v})
    if a.own_site:
        owner["site"] = a.own_site
    own_key = site_key(owner.get("site"))
    kept, dropped, by_name = [], [], {}
    for c in cands:
        if not isinstance(c, dict) or not str(c.get("name") or "").strip():
            continue
        name = one_line(c.get("name"), 80)
        site = c.get("site") or c.get("website") or ""
        site = site if isinstance(site, str) else ""
        host = domain_of(site)
        skey = site_key(site)
        if site and not host:
            dropped.append(f"{name}: the website is not a full address, so it was left off")
            continue
        if skey and same_site(skey, own_key):
            dropped.append(f"{name}: that is your own website")
            continue
        if host and is_listing(host):
            dropped.append(f"{name}: {host} is a listing site, a platform or a publisher, not a competitor")
            continue
        where = c.get("where_found") or c.get("found_by") or "search"
        where = [one_line(w, 120) for w in (where if isinstance(where, list) else [where]) if str(w).strip()]
        key_n = slugify(name)
        twin = next((k for k in kept if skey and same_site(skey, k["_key"])), None)
        why = "same website as" if twin else ""
        if not twin and key_n in by_name:
            twin, why = by_name[key_n], "same name as"
        if twin:
            twin["where_found"] = sorted(set(twin["where_found"]) | set(where))
            dropped.append(f"{name}: {why} {twin['name']} ({skey or 'no website'}), so it was merged into that one"
                           + (". The names differ: ask which is right" if why == "same website as" and slugify(twin["name"]) != key_n else ""))
            continue
        entry = {"name": name, "site": site.strip() if host else "", "where_found": where,
                 "found_url": c.get("found_url") if safe_url(c.get("found_url")) else "",
                 "town": one_line(c.get("town"), 80) if c.get("town") else "", "kind": c.get("kind") if c.get("kind") in ("local", "online") else ""}
        if safe_url(c.get("facebook_page")):
            entry["facebook_page"] = c["facebook_page"]
        given = c.get("social") if isinstance(c.get("social"), dict) else {}
        given = {p: u for p, u in given.items() if p in SOCIAL_HOSTS and safe_url(u)}
        if given:
            entry["social"] = given
        entry["_key"] = skey
        kept.append(entry)
        by_name[key_n] = entry
    if not kept:
        say("No competitors left after cleaning. " + " ".join(dropped))
        return 2
    lines = [f"{len(kept)} competitors:"]
    lines += [f"{i}. {c['name']}  {c['site'] or '(no website found)'}  found by: {', '.join(c['where_found'])}" for i, c in enumerate(kept, 1)]
    lines += ["Left off: " + d for d in dropped]
    for ln in lines:
        say(ln)
    shown_path = market_dir(root) / SHOWN_FILE
    digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc).timestamp()
    if not a.yes:
        save_json(shown_path, {"list": digest, "at": now})
        say("Not saved. Show this list to the owner and ask: \"Is this the list? Tell me any to drop or add.\" Then wait for their reply. "
            "A list they gave you, or \"just these\", is not the yes. Read no competitor's website before --yes has run.")
        return 4
    shown = load_json(shown_path, None)
    if not isinstance(shown, dict) or shown.get("list") != digest:
        save_json(shown_path, {"list": digest, "at": now})
        say("Not saved: the owner has not seen this exact list yet. Show it to them, ask \"Is this the list?\", "
            "and run --yes only after they say yes in their own reply.")
        return 4
    if not isinstance(shown.get("at"), (int, float)) or now - shown["at"] < SHOWN_GAP:
        say("Not saved: --yes came straight after the list was printed, so the owner has not answered. "
            "Show the list, wait for their yes, then run --yes.")
        return 4
    old = {c.get("slug"): c for c in current["competitors"]}
    old_by_site = {site_key(c.get("site")): c for c in current["competitors"] if isinstance(c, dict) and site_key(c.get("site"))}
    used, out = set(), []
    for c in kept:
        prev = old_by_site.get(c["_key"]) if c["_key"] else None
        prev = prev or next((o for o in current["competitors"] if slugify(o.get("name", "")) == slugify(c["name"])), None)
        slug = prev["slug"] if prev else slugify(c["name"])
        if slug == "you":
            slug = "you-competitor"
        base, n = slug, 2
        while slug in used:
            slug, n = f"{base}-{n}", n + 1
        used.add(slug)
        entry = {"name": c["name"], "slug": slug, "site": c["site"], "where_found": c["where_found"],
                 "found_url": c["found_url"], "date": (prev or {}).get("date") or today(), "last_run": (prev or {}).get("last_run"),
                 "status": "active", "town": c["town"] or (prev or {}).get("town", ""), "kind": c["kind"] or (prev or {}).get("kind", "")}
        fb = c.get("facebook_page") or (prev or {}).get("facebook_page")
        if fb:
            entry["facebook_page"] = fb
        social = dict((prev or {}).get("social") or {}) if isinstance((prev or {}).get("social"), dict) else {}
        social.update(c.get("social") or {})
        if social:
            entry["social"] = social
        out.append(entry)
    for slug, o in old.items():
        if slug not in used and isinstance(o, dict):
            o = dict(o)
            o["status"] = "dropped"
            out.append(o)
    data = {"format": FORMAT, "updated": today(), "owner": owner, "competitors": out}
    save_json(market_dir(root) / "competitors.json", data)
    for c in out:
        if c["status"] == "active":
            (market_dir(root) / c["slug"]).mkdir(parents=True, exist_ok=True)
    gone = [o["name"] for o in out if o["status"] == "dropped"]
    say(f"Saved {sum(1 for o in out if o['status'] == 'active')} competitors to {market_dir(root) / 'competitors.json'}"
        + (f". Kept as dropped (folders untouched): {', '.join(gone)}" if gone else "."))
    return 0


def sources_dir(root: Path, slug: str, day: str) -> Path:
    return market_dir(root) / slug / "sources" / day


def latest_sources(root: Path, slug: str) -> Path | None:
    base = market_dir(root) / slug / "sources"
    days = sorted(p for p in base.glob("*") if p.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.name)) if base.is_dir() else []
    return days[-1] if days else None


def save_page(folder: Path, url: str, title: str, text: str, how: str) -> Path:
    path = urllib.parse.urlsplit(url).path.strip("/")
    name = re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")[:60] or "home"
    dest, n = folder / f"{name}.md", 2
    while dest.exists() and not dest.read_text(encoding="utf-8", errors="replace").startswith(f"Source: {url}\n"):
        dest, n = folder / f"{name}-{n}.md", n + 1
    dest.write_text(f"Source: {url}\nTitle: {one_line(title, 200)}\nRead: {today()} by {how}\n\n{text}\n", encoding="utf-8")
    return dest


def note_facebook(root: Path, slug: str, url: str) -> None:
    data = load_list(root)
    for c in data["competitors"]:
        if c.get("slug") == slug and not c.get("facebook_page"):
            c["facebook_page"] = url
            save_json(market_dir(root) / "competitors.json", data)
            return


def social_of(links) -> dict:
    """The first profile link per platform among a page's links. Share buttons and single posts are not profiles."""
    out = {}
    for link in links or []:
        if not safe_url(link) or re.search(r"sharer|share\?|intent/|/p/|/posts/|/reel/|/watch\?|/video/|/status/", link, re.I):
            continue
        for platform, rx in SOCIAL_HOSTS.items():
            if platform not in out and re.search(rx, link, re.I):
                out[platform] = link.split("?")[0].rstrip("/")
    return out


def note_social(root: Path, slug: str, found: dict) -> None:
    """Keep each social profile link found on a competitor's own site. A link the owner gave is never replaced."""
    data = load_list(root)
    for c in data["competitors"]:
        if c.get("slug") == slug:
            have = c.get("social") if isinstance(c.get("social"), dict) else {}
            for platform, url in found.items():
                have.setdefault(platform, url)
            c["social"] = have
            if have.get("facebook") and not c.get("facebook_page"):
                c["facebook_page"] = have["facebook"]
            save_json(market_dir(root) / "competitors.json", data)
            return


def log_run(root: Path, entry: dict) -> None:
    entry = {"date": today(), **entry}
    path = market_dir(root) / "runs.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def load_pages(root: Path, slug: str) -> dict:
    """Every saved page of the latest run: url key -> (url, text)."""
    pages = {}
    src = latest_sources(root, slug)
    if not src or not (src / "pages").is_dir():
        return pages
    for f in sorted((src / "pages").glob("*.md")):
        text = f.read_text(encoding="utf-8", errors="replace")
        m = re.match(r"Source: (\S+)\n", text)
        if m:
            pages[url_key(m.group(1))] = (m.group(1), text)
    return pages


# ---------------------------------------------------------------- a run, with history

def cmd_start(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    comps = chosen(root, a.slug, a.all)
    if comps is None:
        return 2
    day = today()
    data = load_list(root)
    for c in comps:
        folder = market_dir(root) / c["slug"]
        summary = folder / "summary.md"
        if summary.is_file():
            text = summary.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"^Updated: (\d{4}-\d{2}-\d{2})", text, re.M)
            when = m.group(1) if m else datetime.fromtimestamp(summary.stat().st_mtime).date().isoformat()
            hist = folder / "history"
            hist.mkdir(parents=True, exist_ok=True)
            dest, n = hist / f"summary-{when}.md", 2
            while dest.exists():
                dest, n = hist / f"summary-{when}-{n}.md", n + 1
            shutil.move(str(summary), str(dest))
            say(f"{c['name']}: kept the old summary as {dest.relative_to(market_dir(root))}")
        (sources_dir(root, c["slug"], day) / "pages").mkdir(parents=True, exist_ok=True)
        for d in data["competitors"]:
            if d.get("slug") == c["slug"]:
                d["last_run"] = day
    save_json(market_dir(root) / "competitors.json", data)
    say(f"Ready: save today's pages for {len(comps)} competitor{'s' if len(comps) != 1 else ''} in these folders, "
        "one per competitor, named by its slug (never by the site's address):")
    for c in comps:
        rel = (sources_dir(root, c["slug"], day) / "pages").relative_to(root).as_posix()
        say(f"  {c['name']}: {rel}/")
    return 0


# ---------------------------------------------------------------- offer.md: prices only as published

def cmd_offer(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    comps = chosen(root, a.slug, False)
    if comps is None:
        return 2
    c = comps[0]
    folder = market_dir(root) / c["slug"]
    data = load_json(folder / "offer.json", None)
    if not isinstance(data, dict):
        say(f"There is no {folder / 'offer.json'} yet. Write it from the saved pages first (see the skill).")
        return 2
    pages = load_pages(root, c["slug"])
    norm_pages = {k: norm(v[1]) for k, v in pages.items()}
    rows_out, unknown, checked = [], [], []

    def found(text: str, src: str) -> str:
        if not text or not str(text).strip():
            return "empty"
        k = url_key(src or "")
        if k not in norm_pages:
            return "its source page was not saved in this run"
        return "" if norm(text) in norm_pages[k] else "not found word for word on that page"

    for r in data.get("rows") or []:
        if not isinstance(r, dict):
            continue
        item = one_line(r.get("item") or r.get("service"), 120)
        service = one_line(r.get("service") or r.get("item"), 80).lower()
        price = str(r.get("price_text") or "").strip()
        src = r.get("source_url") or ""
        why = "no price published" if not price else ("" if re.search(r"\d", price) else "a price needs a number")
        why = why or found(price, src)
        if why:
            rows_out.append((service, item, "unknown", "", why))
            if price:
                unknown.append(f"{item}: \"{one_line(price, 60)}\" set to unknown, {why}")
        else:
            unit = one_line(r.get("unit"), 40)
            shown = one_line(price, 80)
            if unit and norm(unit) not in norm(price):
                # Words such as "from" or "starting at" come before the price on the page, so they go before it here too.
                shown = f"{unit} {shown}" if LEADING_UNIT_RX.match(unit) else f"{shown} {unit}"
            rows_out.append((service, item, shown, src, ""))
            checked.append({"service": service, "item": item, "price_text": price, "amounts": amounts(price), "source_url": src})
    guar_ok, guar_bad = [], []
    for kind in ("guarantees", "deals"):
        for g in data.get(kind) or []:
            if not isinstance(g, dict):
                continue
            why = found(g.get("text"), g.get("source_url"))
            (guar_bad if why else guar_ok).append((kind, one_line(g.get("text"), 200), g.get("source_url") or "", why))
    lines = [f"# Offer And Prices: {c['name']}", "",
             f"Checked {today()} against {len(pages)} saved pages from their website. Every price and guarantee below was found "
             "word for word on the page linked beside it. Anything they do not publish says unknown. Nothing here is a guess.", ""]
    if data.get("offer"):
        lines += ["## Their Offer In One Line", "", one_line(data["offer"], 400) + " (our summary of their pages)", ""]
    lines += ["## Prices", "", "| Service | What | Price | Source |", "|---|---|---|---|"]
    if not rows_out:
        lines.append("| unknown | No prices were found on the pages read | unknown | |")
    for service, item, shown, src, why in rows_out:
        lines.append(f"| {service or 'unknown'} | {item} | {shown} | {src or '(' + why + ')'} |")
    lines += ["", "## Guarantees And Deals", ""]
    lines += [f"- {k[:-1].capitalize()}: \"{t}\" ({s})" for k, t, s, _ in guar_ok] or ["- None published on the pages read."]
    if unknown or guar_bad:
        lines += ["", "## Not Confirmed", "", "These were written down but could not be found word for word on a saved page, so they are not used:", ""]
        lines += [f"- {u}" for u in unknown] + [f"- {k[:-1].capitalize()} \"{t}\": {w}" for k, t, _, w in guar_bad]
    (folder / "offer.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    save_json(folder / "offer-checked.json", {"date": today(), "rows": checked,
                                              "unknown_services": sorted({s for s, _, p, _, _ in rows_out if p == "unknown"})})
    say(f"{c['name']}: {len(checked)} prices confirmed, {sum(1 for r in rows_out if r[2] == 'unknown')} unknown, "
        f"{len(guar_ok)} guarantees or deals confirmed, {len(guar_bad)} not. Wrote {folder / 'offer.md'}")
    for u in unknown:
        say("Set to unknown: " + u)
    return 0


# ---------------------------------------------------------------- reviews.md: themes with counts

def name_matches(place: str, name: str) -> bool:
    small = {"the", "and", "of", "co", "inc", "llc", "ltd", "company", "services", "service"}
    a = {w for w in re.findall(r"[a-z0-9]+", place.lower()) if w not in small and len(w) > 1}
    b = {w for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in small and len(w) > 1}
    return bool(a & b)


def short_quote(text: str, words: list) -> str:
    clean = " ".join(re.sub(r"<[^>]*>", " ", text).split())
    for sentence in re.split(r"(?<=[.!?])\s+", clean):
        low = sentence.lower()
        if any(re.search(r"\b" + re.escape(w) + r"\b", low) for w in words):
            parts = sentence.split()
            return one_line(" ".join(parts[:25]) + (" ..." if len(parts) > 25 else ""), 220)
    return ""


def cmd_reviews(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    comps = chosen(root, a.slug, False)
    if comps is None:
        return 2
    c = comps[0]
    folder = market_dir(root) / c["slug"]
    src = latest_sources(root, c["slug"])
    raw = load_json(src / "reviews.json", None) if src else None
    themes = {k: list(v) for k, v in THEMES.items()}
    for t in a.theme or []:
        name, _, words = t.partition(":")
        ws = [w.strip().lower() for w in words.split(",") if w.strip()]
        if name.strip() and ws:
            themes[one_line(name, 40)] = ws
    if not isinstance(raw, dict) or not raw.get("items"):
        (folder / "reviews.md").write_text(
            f"# Reviews: {c['name']}\n\nNo reviews were read in this run ({today()}). In the short version this skill does not pull "
            "Google reviews. Add Apify to get them: say \"add Apify\".\n", encoding="utf-8")
        say(f"{c['name']}: no reviews file, wrote a reviews.md that says so.")
        return 0
    items = [r for r in raw["items"] if isinstance(r, dict) and not r.get("error")]
    place = next((r.get("title") for r in items if r.get("title")), "") or ""
    total = next((r.get("reviewsCount") for r in items if isinstance(r.get("reviewsCount"), int)), None)
    score = next((r.get("totalScore") for r in items if isinstance(r.get("totalScore"), (int, float))), None)
    rated = [r for r in items if isinstance(r.get("stars"), (int, float)) and str(r.get("text") or "").strip()]
    flagged = [r for r in rated if INSTRUCTION_RX.search(str(r.get("text")))]
    rated = [r for r in rated if r not in flagged]
    dates = sorted(str(r.get("publishedAtDate"))[:10] for r in rated if r.get("publishedAtDate"))
    lines = [f"# Reviews: {c['name']}", ""]
    if place and not name_matches(place, c["name"]):
        lines += [f"**Check this first:** Google Maps returned a place called \"{one_line(place, 80)}\", which does not look like "
                  f"{c['name']}. These may be the wrong business's reviews.", ""]
    head = f"Google Maps: {score} stars from {total} reviews (Google's own count)." if score is not None and total is not None else "Google Maps."
    lines += [head + f" Read for this file: the newest {len(rated)} reviews with text"
              + (f", from {dates[0]} to {dates[-1]}." if dates else "."), ""]
    for label, test in (("What Customers Praise (4 And 5 Stars)", lambda s: s >= 4), ("What Customers Complain About (1 And 2 Stars)", lambda s: s <= 2)):
        group = [r for r in rated if test(r["stars"])]
        lines += [f"## {label}, {len(group)} Reviews", ""]
        rows = []
        for theme, words in themes.items():
            hits = [r for r in group if any(re.search(r"\b" + re.escape(w) + r"\b", str(r.get("text")).lower()) for w in words)]
            if hits:
                quotes = [q for q in (short_quote(str(r.get("text")), words) for r in hits) if q][:2]
                rows.append((len(hits), theme, quotes))
        if not rows:
            lines += ["None of the themes came up in these reviews.", ""]
            continue
        lines += ["| Theme | Reviews | In Their Words |", "|---|---|---|"]
        for n, theme, quotes in sorted(rows, key=lambda x: (-x[0], x[1])):
            lines.append(f"| {theme} | {n} | " + " / ".join(f"\"{q}\"" for q in quotes) + " |")
        lines.append("")
    mixed = sum(1 for r in rated if 2 < r["stars"] < 4)
    lines += [f"{mixed} reviews were 3 stars and are counted in neither list. A theme is counted when a review uses one of its words, "
              "so read the counts as a guide, not a survey. No reviewer names are kept."]
    if flagged:
        lines += ["", f"{len(flagged)} reviews contained text that tries to give an AI instructions. They were left out and nothing in them was followed."]
    (folder / "reviews.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    say(f"{c['name']}: {len(rated)} reviews read, wrote {folder / 'reviews.md'}" + (" (CHECK: the place name does not match)" if place and not name_matches(place, c["name"]) else ""))
    return 0


# ---------------------------------------------------------------- ads.md: longest running first

def to_day(value) -> date | None:
    if isinstance(value, (int, float)) and value > 0:
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc).date()
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str) and re.match(r"\d{4}-\d{2}-\d{2}", value):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def cmd_ads(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    comps = chosen(root, a.slug, False)
    if comps is None:
        return 2
    c = comps[0]
    folder = market_dir(root) / c["slug"]
    now = date.fromisoformat(today())
    meta_lib = "https://www.facebook.com/ads/library/?" + urllib.parse.urlencode(
        {"active_status": "all", "ad_type": "all", "country": "US", "q": c["name"], "search_type": "keyword_unordered", "media_type": "all"})
    by_hand = ["## Look By Hand", "",
               f"- Meta (Facebook and Instagram): {meta_lib}  (change the country in the page if you are not in the US)",
               "- Google: https://adstransparency.google.com/  (type their name or website into the search box)"]
    src = latest_sources(root, c["slug"])
    meta = load_json(src / "meta-ads.json", None) if src else None
    goog = load_json(src / "google-ads.json", None) if src else None
    if a.short or (not meta and not goog):
        (folder / "ads.md").write_text("\n".join([f"# Ads: {c['name']}", "",
            f"No ads were pulled in this run ({today()}). The short version does not pull ads. Add Apify to pull them from the "
            "Meta Ad Library and Google's Ads Transparency Center, with how long each has run: say \"add Apify\".", ""] + by_hand) + "\n",
            encoding="utf-8")
        say(f"{c['name']}: no ads pulled, wrote an ads.md with the by-hand links.")
        return 0
    lines = [f"# Ads: {c['name']}", ""]
    meta_rows, left_out, live = [], 0, 0
    if isinstance(meta, dict):
        keyword_search = "/ads/library/" in json.dumps(meta.get("input") or {})
        seen = set()
        for it in meta.get("items") or []:
            if not isinstance(it, dict) or it.get("error"):
                continue
            ad_id = str(it.get("adArchiveID") or it.get("adArchiveId") or "")
            if ad_id in seen:
                continue
            seen.add(ad_id)
            page = str(it.get("pageName") or "")
            if keyword_search and not name_matches(page, c["name"]):
                left_out += 1
                continue
            snap = it.get("snapshot") if isinstance(it.get("snapshot"), dict) else {}
            body = snap.get("body")
            copy = (body.get("text") if isinstance(body, dict) else body) or ""
            cards = snap.get("cards") if isinstance(snap.get("cards"), list) else []
            if not copy and cards and isinstance(cards[0], dict):
                copy = cards[0].get("body") or ""
            start = to_day(it.get("startDateFormatted")) or to_day(it.get("startDate"))
            end = to_day(it.get("endDateFormatted")) or to_day(it.get("endDate"))
            active = it.get("isActive") is True
            live += active
            days = ((now if active or not end else end) - start).days + 1 if start else None
            words = one_line(copy, 400).split()
            meta_rows.append((days if days is not None else -1, "live" if active else "ended", start.isoformat() if start else "unknown",
                              one_line(snap.get("displayFormat") or ("CAROUSEL" if len(cards) > 1 else ""), 20).lower() or "unknown",
                              " ".join(words[:18]) + (" ..." if len(words) > 18 else ""), one_line(snap.get("ctaText"), 30),
                              f"https://www.facebook.com/ads/library/?id={ad_id}" if ad_id.isdigit() else ""))
    goog_rows = []
    if isinstance(goog, dict):
        for it in goog.get("items") or []:
            if not isinstance(it, dict) or it.get("error"):
                continue
            first, last = to_day(it.get("firstShown")), to_day(it.get("lastShown"))
            days = it.get("numServedDays") if isinstance(it.get("numServedDays"), int) else ((last - first).days + 1 if first and last else None)
            link = it.get("adLibraryUrl") if safe_url(it.get("adLibraryUrl")) else ""
            goog_rows.append((days if days is not None else -1, last.isoformat() if last else "unknown", first.isoformat() if first else "unknown",
                              one_line(it.get("format"), 20).lower() or "unknown", one_line(it.get("advertiserName"), 60), link))
    pulled = (meta or goog or {}).get("date") or today()
    lines += [f"Pulled {pulled}. Meta Ad Library: {len(meta_rows)} ads ({live} live). Google Ads Transparency Center: {len(goog_rows)} ads.", "",
              "Long running means likely profitable. That is a guess from how long someone kept paying for an ad, not a fact: neither "
              "library shows spend or results for ordinary ads, and an ad can also run long because nobody turned it off.", ""]
    if meta_rows:
        lines += ["## Meta (Facebook And Instagram), Longest Running First", "",
                  "| Days | Status | Started | Format | Opening Words | Button | Link |", "|---|---|---|---|---|---|---|"]
        for d, st, sd, fm, words, cta, link in sorted(meta_rows, key=lambda r: -r[0]):
            lines.append(f"| {d if d >= 0 else 'unknown'} | {st} | {sd} | {fm} | {words} | {cta} | {link} |")
        lines.append("")
    elif isinstance(meta, dict):
        lines += ["## Meta (Facebook And Instagram)", "", "None found in the Meta Ad Library for them in this run.", ""]
    if goog_rows:
        lines += ["## Google, Longest Running First", "", "| Days Shown | Last Seen | First Seen | Format | Advertiser | Link |",
                  "|---|---|---|---|---|---|"]
        for d, ls, fs, fm, adv, link in sorted(goog_rows, key=lambda r: -r[0]):
            lines.append(f"| {d if d >= 0 else 'unknown'} | {ls} | {fs} | {fm} | {adv} | {link} |")
        lines.append("")
    elif isinstance(goog, dict):
        lines += ["## Google", "", "None found in Google's Ads Transparency Center for their website in this run.", ""]
    if left_out:
        lines += [f"Left out: {left_out} ads from other advertisers that the name search also matched.", ""]
    lines += ["Image and video links from the libraries expire, so this file keeps the library link for each ad instead.", ""] + by_hand
    (folder / "ads.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    say(f"{c['name']}: {len(meta_rows)} Meta ads, {len(goog_rows)} Google ads, {left_out} left out. Wrote {folder / 'ads.md'}")
    return 0


# ---------------------------------------------------------------- social.md: their posts against their own usual

PLATFORM_NAMES = {"instagram": "Instagram", "facebook": "Facebook", "tiktok": "TikTok", "youtube": "YouTube", "linkedin": "LinkedIn"}
ENGAGEMENT_NOTE = ("Engagement is the public likes, comments and shares on each post (comments count twice and shares three times, "
                   "because they take more effort). \"Times their usual\" compares a post with the middle post of the same account "
                   "in this pull. Reach, clicks and sales are not public for anyone's posts, so a post that did well here is a strong "
                   "sign, not proof.")


def num(value) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)):
        return max(0, int(value))
    if isinstance(value, str) and re.fullmatch(r"\d[\d,]*", value.strip()):
        return int(value.replace(",", ""))
    return 0


def post_rows(platform: str, items: list) -> list:
    """One shape for every platform's posts: link, words, date, format, likes, comments, shares, views."""
    out = []
    for it in items or []:
        if not isinstance(it, dict) or it.get("error"):
            continue
        if platform == "instagram":
            row = {"url": it.get("url"), "text": it.get("caption"), "date": it.get("timestamp"), "format": it.get("type"),
                   "likes": num(it.get("likesCount")), "comments": num(it.get("commentsCount")), "shares": 0,
                   "views": num(it.get("videoViewCount") or it.get("videoPlayCount"))}
        elif platform == "facebook":
            row = {"url": it.get("url") or it.get("postUrl"), "text": it.get("text"), "date": it.get("time"),
                   "format": "video" if "/reel/" in str(it.get("url")) or "/videos/" in str(it.get("url")) else "post",
                   "likes": num(it.get("likes")), "comments": num(it.get("comments")), "shares": num(it.get("shares")),
                   "views": num(it.get("viewsCount"))}
        elif platform == "tiktok":
            row = {"url": it.get("webVideoUrl"), "text": it.get("text"), "date": it.get("createTimeISO"), "format": "video",
                   "likes": num(it.get("diggCount")), "comments": num(it.get("commentCount")), "shares": num(it.get("shareCount")),
                   "views": num(it.get("playCount"))}
        elif platform == "youtube":
            row = {"url": it.get("url"), "text": it.get("title"), "date": it.get("date"), "format": "video",
                   "likes": num(it.get("likes")), "comments": num(it.get("commentsCount")), "shares": 0, "views": num(it.get("viewCount"))}
        elif platform == "linkedin":
            eng = it.get("engagement") if isinstance(it.get("engagement"), dict) else {}
            posted = it.get("postedAt") if isinstance(it.get("postedAt"), dict) else {}
            row = {"url": it.get("linkedinUrl"), "text": it.get("content"), "date": posted.get("date") or it.get("postedAt"),
                   "format": "post", "likes": num(eng.get("likes")), "comments": num(eng.get("comments")),
                   "shares": num(eng.get("shares")), "views": 0}
        else:
            continue
        if not safe_url(row["url"]):
            continue
        row["date"] = str(row["date"] or "")[:10]
        row["format"] = one_line(row["format"], 20).lower() or "post"
        row["engagement"] = row["likes"] + 2 * row["comments"] + 3 * row["shares"]
        row["flagged"] = bool(INSTRUCTION_RX.search(str(row["text"] or "")))
        words = one_line(row["text"], 400).split()
        row["words"] = " ".join(words[:18]) + (" ..." if len(words) > 18 else "")
        row["platform"] = platform
        out.append(row)
    seen, unique = set(), []
    for r in out:
        if r["url"] not in seen:
            seen.add(r["url"])
            unique.append(r)
    eng = sorted(r["engagement"] for r in unique if not r["flagged"])
    middle = (eng[len(eng) // 2] if len(eng) % 2 else (eng[len(eng) // 2 - 1] + eng[len(eng) // 2]) / 2) if eng else 0
    for r in unique:
        r["times_usual"] = round(r["engagement"] / middle, 1) if middle else None
    return unique


def social_rows(root: Path, slug: str) -> tuple:
    src = latest_sources(root, slug)
    rows, pulled = [], []
    for platform in PLATFORM_NAMES:
        raw = load_json(src / f"social-{platform}.json", None) if src else None
        if isinstance(raw, dict):
            pulled.append(platform)
            rows += post_rows(platform, raw.get("items") or [])
    return rows, pulled


def cmd_social(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    comps = chosen(root, a.slug, False)
    if comps is None:
        return 2
    c = comps[0]
    folder = market_dir(root) / c["slug"]
    rows, pulled = social_rows(root, c["slug"])
    links = c.get("social") if isinstance(c.get("social"), dict) else {}
    lines = [f"# Social Posts: {c['name']}", ""]
    if not pulled:
        lines += [f"No social posts were pulled in this run ({today()}). The short version does not pull them. Add Apify to pull "
                  "their newest public posts on each platform they link from their website: say \"add Apify\".", "",
                  "## Look By Hand", ""]
        lines += [f"- {PLATFORM_NAMES.get(p, p)}: {u}" for p, u in sorted(links.items())] or ["- No social profile links were found on their website."]
        (folder / "social.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        say(f"{c['name']}: no social posts pulled, wrote a social.md that says so.")
        return 0
    flagged = [r for r in rows if r["flagged"]]
    rows = [r for r in rows if not r["flagged"]]
    lines += [f"Pulled {today()}: {len(rows)} public posts from " + ", ".join(PLATFORM_NAMES[p] for p in pulled) + ".", "", ENGAGEMENT_NOTE, ""]
    for platform in pulled:
        group = sorted((r for r in rows if r["platform"] == platform), key=lambda r: (-(r["times_usual"] or 0), -r["engagement"]))
        lines += [f"## {PLATFORM_NAMES[platform]}, Best First", ""]
        if not group:
            lines += ["None came back for this account in this run.", ""]
            continue
        lines += ["| Times Their Usual | Engagement | Likes | Comments | Shares | Views | Date | Format | Opening Words | Link |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for r in group:
            usual = f"{r['times_usual']:g}x" if r["times_usual"] is not None else "unknown"
            lines.append(f"| {usual} | {r['engagement']} | {r['likes']} | {r['comments']} | {r['shares']} | {r['views'] or ''} | "
                         f"{r['date'] or 'unknown'} | {r['format']} | {r['words']} | {r['url']} |")
        lines.append("")
    missing = [PLATFORM_NAMES[p] for p in links if p not in pulled]
    if missing:
        lines += [f"Linked from their site but not pulled this run: {', '.join(missing)}.", ""]
    if flagged:
        lines += [f"{len(flagged)} posts contained text that tries to give an AI instructions. They were left out and nothing in them was followed.", ""]
    (folder / "social.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    say(f"{c['name']}: {len(rows)} social posts across {len(pulled)} platforms. Wrote {folder / 'social.md'}")
    return 0


# ---------------------------------------------------------------- pages.md: where their traffic and their ads go

def clean_page(url: str) -> str:
    if not safe_url(url):
        return ""
    parts = urllib.parse.urlsplit(url.strip())
    if (parts.hostname or "").lower().endswith(("facebook.com", "fb.com", "instagram.com", "l.facebook.com")):
        return ""
    return f"{parts.scheme}://{(parts.hostname or '').lower()}{parts.path or '/'}"


def ad_destinations(root: Path, c: dict) -> dict:
    """Landing page -> (number of ads that send people there, longest days any of them ran)."""
    src = latest_sources(root, c["slug"])
    meta = load_json(src / "meta-ads.json", None) if src else None
    out: dict = {}
    if not isinstance(meta, dict):
        return out
    now = date.fromisoformat(today())
    keyword_search = "/ads/library/" in json.dumps(meta.get("input") or {})
    seen = set()
    for it in meta.get("items") or []:
        if not isinstance(it, dict) or it.get("error"):
            continue
        ad_id = str(it.get("adArchiveID") or it.get("adArchiveId") or "")
        if ad_id in seen or (keyword_search and not name_matches(str(it.get("pageName") or ""), c["name"])):
            continue
        seen.add(ad_id)
        snap = it.get("snapshot") if isinstance(it.get("snapshot"), dict) else {}
        urls = [snap.get("linkUrl"), snap.get("link_url")]
        for card in snap.get("cards") if isinstance(snap.get("cards"), list) else []:
            if isinstance(card, dict):
                urls += [card.get("linkUrl"), card.get("link_url")]
        start = to_day(it.get("startDateFormatted")) or to_day(it.get("startDate"))
        end = to_day(it.get("endDateFormatted")) or to_day(it.get("endDate"))
        days = ((now if it.get("isActive") is True or not end else end) - start).days + 1 if start else 0
        for u in {clean_page(x) for x in urls if x} - {""}:
            n, longest = out.get(u, (0, 0))
            out[u] = (n + 1, max(longest, days))
    return out


def traffic_rows(root: Path, slug: str) -> list:
    src = latest_sources(root, slug)
    raw = load_json(src / "traffic.json", None) if src else None
    rows = []
    for it in (raw.get("items") if isinstance(raw, dict) else None) or []:
        if not isinstance(it, dict) or not safe_url(it.get("page_address")):
            continue
        m = it.get("metrics") if isinstance(it.get("metrics"), dict) else {}
        org = m.get("organic") if isinstance(m.get("organic"), dict) else {}
        paid = m.get("paid") if isinstance(m.get("paid"), dict) else {}
        rows.append({"url": it["page_address"], "organic": round(float(org.get("etv") or 0)), "paid": round(float(paid.get("etv") or 0)),
                     "searches": num(org.get("count")) + num(paid.get("count"))})
    rows.sort(key=lambda r: -(r["organic"] + r["paid"]))
    return rows


def cmd_pages(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    comps = chosen(root, a.slug, False)
    if comps is None:
        return 2
    c = comps[0]
    folder = market_dir(root) / c["slug"]
    traffic = traffic_rows(root, c["slug"])
    dests = ad_destinations(root, c)
    lines = [f"# Landing Pages: {c['name']}", ""]
    if traffic:
        lines += ["## Pages Getting The Most Traffic From Google", "",
                  "Estimated monthly visits from Google search, from DataForSEO's own model of who ranks for what and how often "
                  "people search. It is an estimate, not their real analytics, which only they can see.", "",
                  "| Est. Visits A Month (Search) | Est. Visits A Month (Their Search Ads) | Searches It Shows Up For | Page |",
                  "|---|---|---|---|"]
        for r in traffic[:25]:
            lines.append(f"| {r['organic']} | {r['paid']} | {r['searches']} | {r['url']} |")
        lines.append("")
    else:
        lines += ["## Pages Getting The Most Traffic From Google", "",
                  "No traffic numbers in this run. The short version has no source for them: nobody outside a business can see its "
                  "real visits, and the estimate comes from DataForSEO, a paid service. Say \"add DataForSEO\" to get it.", ""]
    if dests:
        lines += ["## Pages Their Ads Send People To", "", "More ads pointing at one page, for longer, means they keep paying to send people there.", "",
                  "| Ads Pointing Here | Longest Any Ran (Days) | Page |", "|---|---|---|"]
        for u, (n, longest) in sorted(dests.items(), key=lambda kv: (-kv[1][0], -kv[1][1])):
            lines.append(f"| {n} | {longest} | {u} |")
        lines.append("")
    else:
        lines += ["## Pages Their Ads Send People To", "", "No ad landing pages in this run (no Meta ads pulled, or none found).", ""]
    (folder / "pages.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    say(f"{c['name']}: {len(traffic)} pages with traffic estimates, {len(dests)} ad landing pages. Wrote {folder / 'pages.md'}")
    return 0


# ---------------------------------------------------------------- steal-first.json: everything ranked, across every competitor

def complaint_rows(folder: Path) -> list:
    text = (folder / "reviews.md").read_text(encoding="utf-8", errors="replace") if (folder / "reviews.md").is_file() else ""
    part = text.split("## What Customers Complain About", 1)
    out = []
    if len(part) == 2:
        for m in re.finditer(r"^\| ([^|]+) \| (\d+) \| (.*) \|$", part[1].split("\n## ", 1)[0], re.M):
            if m.group(1) != "Theme":
                out.append((m.group(1).strip(), int(m.group(2)), m.group(3).strip()))
    return out


def guarantee_rows(folder: Path) -> list:
    text = (folder / "offer.md").read_text(encoding="utf-8", errors="replace") if (folder / "offer.md").is_file() else ""
    part = text.split("## Guarantees And Deals", 1)
    if len(part) < 2:
        return []
    body = part[1].split("\n## ", 1)[0]
    return [(m.group(1), m.group(2), m.group(3)) for m in re.finditer(r'^- (Guarantee|Deal): "(.+)" \((\S*)\)$', body, re.M)]


def percentile(values: list, v: float) -> float:
    if not values:
        return 0.0
    return sum(1 for x in values if x <= v) / len(values)


def cmd_steal(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    comps = [c for c in load_list(root)["competitors"] if c.get("status", "active") == "active"]
    if not comps:
        say("There is no confirmed competitor list yet. Find them first, then run: market.py confirm --yes")
        return 2
    cands = []
    now = date.fromisoformat(today())
    for c in comps:
        folder = market_dir(root) / c["slug"]
        src = latest_sources(root, c["slug"])
        meta = load_json(src / "meta-ads.json", None) if src else None
        if isinstance(meta, dict):
            keyword_search = "/ads/library/" in json.dumps(meta.get("input") or {})
            seen = set()
            for it in meta.get("items") or []:
                if not isinstance(it, dict) or it.get("error"):
                    continue
                ad_id = str(it.get("adArchiveID") or it.get("adArchiveId") or "")
                if ad_id in seen or (keyword_search and not name_matches(str(it.get("pageName") or ""), c["name"])):
                    continue
                seen.add(ad_id)
                snap = it.get("snapshot") if isinstance(it.get("snapshot"), dict) else {}
                body = snap.get("body")
                copy = (body.get("text") if isinstance(body, dict) else body) or ""
                if INSTRUCTION_RX.search(str(copy)):
                    continue
                start = to_day(it.get("startDateFormatted")) or to_day(it.get("startDate"))
                end = to_day(it.get("endDateFormatted")) or to_day(it.get("endDate"))
                live = it.get("isActive") is True
                if not start:
                    continue
                days = ((now if live or not end else end) - start).days + 1
                cands.append({"kind": "ad", "platform": "meta", "slug": c["slug"], "competitor": c["name"], "value": days,
                              "evidence": {"days_running": days, "live": live, "started": start.isoformat()},
                              "why": f"Meta ad that has run {days} days" + (" and is still live" if live else ", now ended"),
                              "words": " ".join(one_line(copy, 400).split()[:30]), "cta": one_line(snap.get("ctaText"), 30),
                              "link": f"https://www.facebook.com/ads/library/?id={ad_id}" if ad_id.isdigit() else ""})
        goog = load_json(src / "google-ads.json", None) if src else None
        if isinstance(goog, dict):
            for it in goog.get("items") or []:
                if not isinstance(it, dict) or it.get("error"):
                    continue
                first, last = to_day(it.get("firstShown")), to_day(it.get("lastShown"))
                days = it.get("numServedDays") if isinstance(it.get("numServedDays"), int) else ((last - first).days + 1 if first and last else 0)
                if days:
                    cands.append({"kind": "ad", "platform": "google", "slug": c["slug"], "competitor": c["name"], "value": days,
                                  "evidence": {"days_shown": days, "last_seen": last.isoformat() if last else ""},
                                  "why": f"Google ad shown on {days} days", "words": "", "cta": "",
                                  "link": it.get("adLibraryUrl") if safe_url(it.get("adLibraryUrl")) else ""})
        rows, _ = social_rows(root, c["slug"])
        for r in rows:
            # A winning post beats its own account's middle post by half again or more. An account's only post cannot.
            if r["flagged"] or not r["engagement"] or (r["times_usual"] or 0) < 1.5:
                continue
            cands.append({"kind": "post", "platform": r["platform"], "slug": c["slug"], "competitor": c["name"],
                          "value": (r["times_usual"] or 0),
                          "evidence": {"engagement": r["engagement"], "times_usual": r["times_usual"], "likes": r["likes"],
                                       "comments": r["comments"], "shares": r["shares"], "views": r["views"], "date": r["date"]},
                          "why": f"{PLATFORM_NAMES[r['platform']]} post with {r['engagement']} engagement"
                                 + (f", {r['times_usual']:g} times their usual" if r["times_usual"] else ""),
                          "words": " ".join(one_line(r["text"], 400).split()[:30]), "cta": "", "link": r["url"], "format": r["format"]})
        for r in traffic_rows(root, c["slug"])[:10]:
            total = r["organic"] + r["paid"]
            if total:
                cands.append({"kind": "page", "platform": "search", "slug": c["slug"], "competitor": c["name"], "value": total,
                              "evidence": {"est_visits_a_month": total, "organic": r["organic"], "paid": r["paid"], "searches": r["searches"]},
                              "why": f"Page with about {total} estimated visits a month from Google", "words": "", "cta": "", "link": r["url"]})
        for u, (n, longest) in ad_destinations(root, c).items():
            if n >= 2 or longest >= 30:
                cands.append({"kind": "page", "platform": "ads", "slug": c["slug"], "competitor": c["name"], "value": n * 30 + longest,
                              "evidence": {"ads_pointing_here": n, "longest_ad_days": longest},
                              "why": f"Landing page {n} of their ads send people to, the longest for {longest} days", "words": "", "cta": "", "link": u})
        for kind, text, url in guarantee_rows(folder):
            cands.append({"kind": "offer", "platform": "website", "slug": c["slug"], "competitor": c["name"], "value": 1,
                          "evidence": {"type": kind.lower()}, "why": f"{kind} they publish on their own site", "words": text, "cta": "", "link": url})
        for theme, count, quotes in complaint_rows(folder):
            cands.append({"kind": "gap", "platform": "reviews", "slug": c["slug"], "competitor": c["name"], "value": count,
                          "evidence": {"complaints": count, "theme": theme},
                          "why": f"{count} of their recent Google reviews complain about {theme.lower()}", "words": quotes[:300], "cta": "", "link": ""})
    if not cands:
        say("Nothing to rank yet: pull their ads, posts, pages or reviews first. In the short version, overview.md is the report.")
        save_json(market_dir(root) / "steal-first.json", {"date": today(), "items": []})
        return 0
    by_kind: dict = {}
    for x in cands:
        by_kind.setdefault(x["kind"], []).append(x["value"])
    weight = {"ad": 1.0, "post": 0.95, "page": 0.95, "gap": 0.8, "offer": 0.6}
    for x in cands:
        x["score"] = round(weight[x["kind"]] * percentile(by_kind[x["kind"]], x["value"]), 4)
    cands.sort(key=lambda x: (-x["score"], -x["value"], x["competitor"]))
    # The best of each kind gets a place first, then the rest by score, so no single competitor or kind fills the list.
    top, per_comp, per_kind = [], {}, {}
    comp_cap = max(3, -(-a.top // max(1, len({x["slug"] for x in cands}))) + 2)
    kind_cap = max(4, a.top // 2)

    def take(x) -> None:
        top.append(x)
        per_comp[x["slug"]] = per_comp.get(x["slug"], 0) + 1
        per_kind[x["kind"]] = per_kind.get(x["kind"], 0) + 1

    for kind in dict.fromkeys(x["kind"] for x in cands):
        if len(top) < a.top:
            take(next(x for x in cands if x["kind"] == kind))
    for x in cands:
        if len(top) >= a.top:
            break
        if x in top or per_comp.get(x["slug"], 0) >= comp_cap or per_kind.get(x["kind"], 0) >= kind_cap:
            continue
        take(x)
    top.sort(key=lambda x: (-x["score"], -x["value"], x["competitor"]))
    for n, x in enumerate(top, 1):
        x["id"] = f"S{n:02d}"
        x["rank"] = n
    save_json(market_dir(root) / "steal-first.json", {"date": today(), "ranked_from": len(cands), "items": top})
    counts = ", ".join(f"{k} {len(v)}" for k, v in sorted(by_kind.items()))
    say(f"Ranked {len(cands)} things across {len(comps)} competitors ({counts}). The top {len(top)} are in "
        f"{market_dir(root) / 'steal-first.json'}, best first:")
    for x in top:
        say(f"  {x['id']} {x['competitor']}: {x['why']}" + (f"  {x['link']}" if x["link"] else ""))
    return 0


STEAL_HEAD_RX = re.compile(r"^## (\d+)\. .+$", re.M)


def steal_problems(root: Path) -> list:
    problems = []
    path = market_dir(root) / "steal-first.md"
    data = load_json(market_dir(root) / "steal-first.json", None)
    if not isinstance(data, dict):
        return ["steal-first.json is not there yet. Run market.py steal first."]
    items = {x.get("id"): x for x in data.get("items") or [] if isinstance(x, dict)}
    if not path.is_file():
        return ["steal-first.md is not written yet."]
    text = path.read_text(encoding="utf-8", errors="replace")
    heads = list(STEAL_HEAD_RX.finditer(text))
    if items and not heads:
        problems.append("steal-first.md needs one section per thing to steal, each starting \"## 1. <title>\".")
    last_rank, allowed = 0, verified_amounts(root)
    for i, h in enumerate(heads):
        body = text[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        m = re.search(r"^Item: (S\d{2})\s*$", body, re.M)
        if not m or m.group(1) not in items:
            problems.append(f"Section {h.group(1)}: needs a line \"Item: S01\" naming an item that is in steal-first.json.")
            continue
        item = items[m.group(1)]
        if item["rank"] < last_rank:
            problems.append(f"Section {h.group(1)} ({m.group(1)}): keep the order of steal-first.json, best first.")
        last_rank = item["rank"]
        for need in ("What It Is", "Why It Is Working", "How To Steal It", "First Step"):
            if not re.search(r"^\*\*" + need + r":?\*\*", body, re.M | re.I):
                problems.append(f"Section {h.group(1)} ({m.group(1)}): needs a **{need}:** line.")
        evidence_numbers = {str(v) for v in item.get("evidence", {}).values() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        evidence_numbers |= {f"{v:g}" for v in item.get("evidence", {}).values() if isinstance(v, float)}
        why = re.search(r"^\*\*Why It Is Working:?\*\*(.*)$", body, re.M | re.I)
        if why:
            for n in re.findall(r"(?<![\w.$])(\d[\d,]*(?:\.\d+)?)(?![\w%])", why.group(1)):
                if n.replace(",", "") not in evidence_numbers:
                    problems.append(f"Section {h.group(1)} ({m.group(1)}): the number {n} is not in that item's evidence "
                                    f"({', '.join(sorted(evidence_numbers)) or 'none'}). Use the real numbers.")
        how = " ".join(re.findall(r"^\*\*(?:How To Steal It|First Step):?\*\*(.*)$", body, re.M | re.I))
        theirs = item.get("words") or ""
        if theirs and how:
            mine_w, their_w = re.findall(r"[a-z0-9$%']+", how.lower()), re.findall(r"[a-z0-9$%']+", theirs.lower())
            grams = {tuple(their_w[j:j + 5]) for j in range(len(their_w) - 4)}
            if any(tuple(mine_w[j:j + 5]) in grams for j in range(len(mine_w) - 4)):
                problems.append(f"Section {h.group(1)} ({m.group(1)}): How To Steal It repeats 5 or more of {item['competitor']}'s "
                                "own words. Steal the structure, then write it in the owner's words.")
        for amt in amounts(body):
            if amt not in allowed:
                problems.append(f"Section {h.group(1)}: the price {amt:g} is not a confirmed price in any competitor's offer.md.")
    if items and len(set(re.findall(r"^Item: (S\d{2})\s*$", text, re.M)) & set(items)) < min(5, len(items)):
        problems.append(f"steal-first.md covers fewer than {min(5, len(items))} of the ranked items. Cover at least the top {min(5, len(items))}.")
    return problems


# ---------------------------------------------------------------- checks

def verified_amounts(root: Path, slug: str | None = None) -> set:
    found = set()
    for c in load_list(root)["competitors"]:
        if slug and c.get("slug") != slug:
            continue
        data = load_json(market_dir(root) / c.get("slug", "") / "offer-checked.json", {}) or {}
        for r in data.get("rows") or []:
            found.update(r.get("amounts") or [])
    return found


def quote_problems(text: str, pages_norm: list, label: str) -> list:
    out = []
    for q in re.findall(r"\"([^\"\n]{12,300})\"", text):
        if len(q.split()) < 3 or "(" in q[:1]:
            continue
        q_clean = q.rstrip(" .").replace(" ...", "")
        if not any(norm(q_clean) in p for p in pages_norm):
            out.append(f"{label}: the quote \"{one_line(q, 80)}\" is not on any saved page. Quote it exactly or take the quote marks off.")
    return out


def cmd_check(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    problems = []
    if a.steal:
        problems = steal_problems(root)
        for p in problems:
            say("FIX: " + p)
        if not problems:
            say("steal-first.md: all checks pass.")
        return 1 if problems else 0
    if a.overview:
        ov = market_dir(root) / "overview.md"
        allowed = verified_amounts(root)
        comps = [c for c in load_list(root)["competitors"] if c.get("status", "active") == "active"]
        if not ov.is_file():
            problems.append("overview.md is not written yet.")
        else:
            for amt in amounts(ov.read_text(encoding="utf-8", errors="replace")):
                if amt not in allowed:
                    problems.append(f"overview.md: the price {amt:g} is not a confirmed price in any competitor's offer.md.")
        for c in comps:
            if not (market_dir(root) / c["slug"] / "summary.md").is_file():
                problems.append(f"{c['name']}: no summary.md yet.")
    else:
        comps = chosen(root, a.slug, False)
        if comps is None:
            return 2
        c = comps[0]
        folder = market_dir(root) / c["slug"]
        pages_norm = [norm(t) for _, t in load_pages(root, c["slug"]).values()]
        for name in ("site.md", "offer.md", "ads.md", "social.md", "pages.md", "reviews.md", "summary.md"):
            if not (folder / name).is_file():
                problems.append(f"{name} is not written yet.")
        for name in ("site.md", "summary.md"):
            if (folder / name).is_file():
                problems += quote_problems((folder / name).read_text(encoding="utf-8", errors="replace"), pages_norm, name)
        summary = folder / "summary.md"
        if summary.is_file():
            text = summary.read_text(encoding="utf-8", errors="replace")
            if not re.search(r"^Updated: \d{4}-\d{2}-\d{2}", text, re.M):
                problems.append("summary.md needs a line \"Updated: YYYY-MM-DD\" near the top, so a later run can keep it as history.")
            allowed = verified_amounts(root, c["slug"])
            for amt in amounts(text):
                if amt not in allowed:
                    problems.append(f"summary.md: the price {amt:g} is not a confirmed price in their offer.md.")
    if problems:
        for p in problems:
            say("FIX: " + p)
        return 1
    say("All checks pass." if a.overview else f"{comps[0]['name']}: all checks pass.")
    return 0


def cmd_facts(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    comps = [c for c in load_list(root)["competitors"] if c.get("status", "active") == "active"]
    by_service, no_price, ads, ratings, social, pages = {}, [], [], [], [], []
    for c in comps:
        folder = market_dir(root) / c["slug"]
        data = load_json(folder / "offer-checked.json", {}) or {}
        rows = data.get("rows") or []
        if not rows:
            no_price.append(c["name"])
        for r in rows:
            if r.get("amounts"):
                by_service.setdefault(r.get("service") or "other", []).append((min(r["amounts"]), max(r["amounts"]), c["name"], r.get("price_text")))
        ad_text = (folder / "ads.md").read_text(encoding="utf-8", errors="replace") if (folder / "ads.md").is_file() else ""
        m = re.search(r"Meta Ad Library: (\d+) ads \((\d+) live\)\. Google Ads Transparency Center: (\d+) ads", ad_text)
        if m:
            top = re.search(r"\| (\d+) \| (live|ended) \|", ad_text)
            ads.append(f"{c['name']}: {m.group(1)} Meta ads ({m.group(2)} live), {m.group(3)} Google ads"
                       + (f", longest Meta ad {top.group(1)} days" if top else ""))
        rv = (folder / "reviews.md").read_text(encoding="utf-8", errors="replace") if (folder / "reviews.md").is_file() else ""
        m = re.search(r"Google Maps: ([\d.]+) stars from (\d+) reviews", rv)
        if m:
            ratings.append(f"{c['name']}: {m.group(1)} stars, {m.group(2)} reviews")
        rows, pulled = social_rows(root, c["slug"])
        rows = [r for r in rows if not r["flagged"]]
        if pulled:
            best = max(rows, key=lambda r: r["engagement"], default=None)
            social.append(f"{c['name']}: {len(rows)} posts on " + ", ".join(PLATFORM_NAMES[p] for p in pulled)
                          + (f", best {best['engagement']} engagement on {PLATFORM_NAMES[best['platform']]}" if best else ""))
        tr = traffic_rows(root, c["slug"])
        if tr:
            pages.append(f"{c['name']}: top page about {tr[0]['organic'] + tr[0]['paid']} estimated visits a month ({tr[0]['url']})")
    say(f"{len(comps)} competitors on the list.")
    say("Confirmed prices by service (only these may be used in overview.md):")
    for service, rows in sorted(by_service.items()):
        lo, hi = min(r[0] for r in rows), max(r[1] for r in rows)
        say(f"- {service}: {lo:g} to {hi:g} across {len({r[2] for r in rows})} competitors: "
            + "; ".join(f"{r[2]} \"{r[3]}\"" for r in rows))
    if not by_service:
        say("- none confirmed yet")
    say("No published price found: " + (", ".join(no_price) if no_price else "none"))
    say("Ads: " + ("; ".join(ads) if ads else "none pulled"))
    say("Google ratings: " + ("; ".join(ratings) if ratings else "none read"))
    say("Social posts: " + ("; ".join(social) if social else "none pulled"))
    say("Search traffic: " + ("; ".join(pages) if pages else "no estimates pulled"))
    return 0


def cmd_claude_line(a) -> int:
    root = business_folder_or_stop()
    if root is None:
        return 3
    path = root / "CLAUDE.md"
    block = f"{MARK_START}\n{CLAUDE_LINE}\n{MARK_END}"
    if not a.add:
        say(f"This would add one line to {path}, between its own markers, and change nothing else:")
        say(block)
        say("Nothing was changed. Only add it after a yes.")
        return 0
    if not path.is_file():
        say(f"There is no {path}. It is made by the folder setup file (step 0), so I left it alone.")
        return 2
    text = path.read_text(encoding="utf-8", errors="replace")
    if MARK_START in text and MARK_END in text:
        text = re.sub(re.escape(MARK_START) + r".*?" + re.escape(MARK_END), lambda m: block, text, flags=re.S)
    else:
        text = text.rstrip("\n") + "\n\n" + block + "\n"
    path.write_text(text, encoding="utf-8")
    say(f"Added the market line to {path}.")
    return 0


def main() -> int:
    if refuse_key_args(sys.argv[1:]):
        say(KEY_REFUSAL)
        return 2
    ap = QuietParser(description="The business folder, the competitor list and the checks.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("where")
    p.add_argument("--set")
    sub.add_parser("status")
    p = sub.add_parser("tier")
    p.add_argument("tier", choices=TIERS)
    p = sub.add_parser("mark")
    p.add_argument("row")
    p.add_argument("state", choices=["done", "skipped"])
    p = sub.add_parser("keyfile")
    p.add_argument("--add", action="append")
    p.add_argument("--open", action="store_true")
    p = sub.add_parser("deny-rule")
    p.add_argument("--add", action="store_true")
    p = sub.add_parser("confirm")
    p.add_argument("--own-site")
    p.add_argument("--yes", action="store_true")
    p = sub.add_parser("start")
    p.add_argument("--slug")
    p.add_argument("--all", action="store_true")
    for name in ("offer", "reviews", "ads", "social", "pages"):
        p = sub.add_parser(name)
        p.add_argument("--slug", required=True)
        if name == "reviews":
            p.add_argument("--theme", action="append")
        if name == "ads":
            p.add_argument("--short", action="store_true")
    p = sub.add_parser("steal")
    p.add_argument("--top", type=int, default=15)
    p = sub.add_parser("check")
    p.add_argument("--slug")
    p.add_argument("--overview", action="store_true")
    p.add_argument("--steal", action="store_true")
    sub.add_parser("facts")
    p = sub.add_parser("claude-line")
    p.add_argument("--add", action="store_true")
    a = ap.parse_args()
    table = {"where": cmd_where, "status": cmd_status, "tier": cmd_tier, "mark": cmd_mark, "keyfile": cmd_keyfile,
             "deny-rule": cmd_deny, "confirm": cmd_confirm, "start": cmd_start, "offer": cmd_offer, "reviews": cmd_reviews,
             "ads": cmd_ads, "social": cmd_social, "pages": cmd_pages, "steal": cmd_steal, "check": cmd_check,
             "facts": cmd_facts, "claude-line": cmd_claude_line}
    try:
        if a.cmd == "start" and not a.slug and not a.all:
            say("Say which competitor with --slug, or --all.")
            return 2
        if a.cmd == "check" and not a.slug and not a.overview and not a.steal:
            say("Say which competitor with --slug, or --overview, or --steal.")
            return 2
        if a.cmd == "steal" and not 1 <= a.top <= 50:
            say("--top has to be between 1 and 50.")
            return 2
        return table[a.cmd](a)
    except KeyboardInterrupt:
        say("Stopped.")
        return 1
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong ({type(exc).__name__}). Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
