#!/usr/bin/env python3
"""drafts.py: check what the create team wrote, then hand each piece to the tool that will publish it after the owner's yes.

Run it as: python -I <scripts>/drafts.py ... from the folder Claude Code was opened in, never from the scripts folder.

    python drafts.py check [--drafts brain/marketing/drafts.json]
    python drafts.py route [--drafts ...] --utc-offset=-05:00 [--buffer instagram=CHANNELID --buffer facebook=CHANNELID]
                           [--wordpress] [--meta-account act_123 --meta-adset 1234 --meta-page 5678] [--google-adgroup customers/1/adGroups/2]
                           [--live]

Every draft is one of: meta-ad, google-rsa, post, email, blog. Each must say what it was built from (based_on: a proof point
id such as W001 from the what's working log, S01 from competitor research, F01 from the funnel check or A01 from the audit),
must not repeat five or more of a competitor's own words, must not borrow a competitor's number or strong claim that is not
in the owner's business file, and must fit the channel's limits.

route writes, in brain/marketing/launch/:
  content-plan.json         posts and blogs, for marketing-launch's schedule.py (Buffer and WordPress, or by hand)
  newsletter/calendar.json  and emails.json, for marketing-launch's esp.py (the owner's own newsletter list)
  ad-changes.json           new Meta and Google ads, for marketing-launch's ad_launch.py; they start paused unless --live
Nothing is published here. Each of those tools shows everything to the owner and needs their own approval code first.
Standard library only.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SKILLS / "marketing" / "scripts"))
sys.path.insert(0, str(SKILLS / "marketing-launch" / "scripts"))
import market  # noqa: E402
import plan as pl  # noqa: E402  the proof points and the copied words check
import check_overlap as co  # noqa: E402  the claims check, shared with the ads and content kits
import send_queue as sq  # noqa: E402  the honest subject check, shared with the email kits
from words import plural, for_claude  # noqa: E402

KINDS = ("meta-ad", "google-rsa", "post", "email", "blog")
PLATFORMS = ("instagram", "facebook", "linkedin", "x", "threads", "tiktok", "pinterest", "youtube", "bluesky", "google")
LIMITS = {"x": 280, "threads": 500, "bluesky": 300, "linkedin": 3000, "instagram": 2200, "tiktok": 2200, "pinterest": 500,
          "facebook": 5000, "google": 1500, "youtube": 5000}
CTAS = ("LEARN_MORE", "BOOK_NOW", "SIGN_UP", "CONTACT_US", "GET_QUOTE", "SHOP_NOW", "SUBSCRIBE", "APPLY_NOW", "GET_OFFER", "CALL_NOW",
        "ORDER_NOW", "DOWNLOAD", "REQUEST_TIME")


def say(msg: str = "") -> None:
    print(msg, flush=True)


def width(text: str) -> int:
    import unicodedata
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in str(text or ""))


def load_drafts(path: Path) -> list:
    data = market.load_json(path, None)
    if isinstance(data, dict):
        data = data.get("drafts")
    if not isinstance(data, list):
        raise SystemExit(f"There are no drafts at {path} (a list of drafts, as the skill shows).")
    return data


def facts(root: Path) -> str:
    try:
        return (root / "brain" / "marketing" / "business.md").read_text(encoding="utf-8")
    except OSError:
        return ""


def grounded(root: Path) -> str:
    """Everything a draft may take a name or a number from: the business file, the owner's own saved pages and funnel, and the log."""
    parts = [facts(root)]
    mk = root / "brain" / "marketing"
    for f in [mk / "working.md", mk / "you" / "funnel.json"] + sorted((mk / "you" / "pages").glob("*.md")) + sorted((root / "brain" / "market" / "you").rglob("*.md")):
        try:
            parts.append(f.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            pass
    return "\n".join(parts)


# Capitalised words a sentence may use without the owner's files backing them: platforms, days, months and common short forms.
COMMON_CAPS = set("""I AI OK PDF SEO FAQ US UK USA CEO Meta Google Instagram Facebook LinkedIn YouTube TikTok Pinterest Threads Bluesky X Claude
Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August September October November
December Hi Dear PS P.S. Email Gmail Outlook Shorts Reels Stories Search Ads Maps""".split())
NUM_IN_TEXT = re.compile(r"(?<![\w./:-])(\d[\d,]*(?:\.\d+)?)")
MONEYISH = re.compile(r"(?<![\w./:-])(\$?)(\d(?:[\d,]*\d)?(?:\.\d+)?)(%?)")
URL_RX = re.compile(r"https?://\S+")


def ungrounded(d: dict, body: str, corpus: str) -> list:
    """Names and numbers in a draft that are in none of the owner's own files. Only what could mislead a reader is flagged:
    a name of two or more capitalised words in a row, and money, a percent or a number of 10 or more (years excepted).
    Single capitalised words, sentence starts, contractions and small counts are ordinary writing and pass."""
    vocab = set(re.findall(r"[a-z][a-z0-9']*", corpus.lower()))
    nums = {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", corpus)}
    out = []
    text = URL_RX.sub(" ", body)
    for m in MONEYISH.finditer(text):
        dollar, n, pct = m.group(1), m.group(2), m.group(3)
        plain = n.replace(",", "")
        try:
            value = float(plain)
        except ValueError:
            continue
        if not (dollar or pct or value >= 10) or (len(plain) == 4 and plain[:2] in ("19", "20")):
            continue
        if plain not in nums:
            out.append(f"the number {dollar}{n}{pct}")
    prose = " ".join(str(d.get(k) or "") for k in ("primary_text", "text", "body")) if d.get("kind") != "blog" else body
    prose = URL_RX.sub(" ", prose)
    for line in prose.splitlines():
        if line.lstrip().startswith("#"):
            continue
        for sent in re.split(r"(?<=[.!?:])\s+", line):
            toks = re.findall(r"[A-Za-z][\w']*", sent)
            run = []
            for i, w in enumerate(toks + [""]):
                odd = i > 0 and w and w[0].isupper() and "'" not in w and w not in COMMON_CAPS and w.lower() not in vocab
                if odd:
                    run.append(w)
                    continue
                # Two or more such words in a row, or one right after "the", "our" or "my" mid-sentence, reads as a name.
                if len(run) >= 2 or (len(run) == 1 and toks[i - 2].lower() in ("the", "our", "my") if i >= 2 else False):
                    out.append("the name " + " ".join(run))
                run = []
    return list(dict.fromkeys(out))


def text_of(d: dict, base: Path) -> str:
    if d.get("kind") == "blog":
        f = (base / str(d.get("file") or "")).resolve()
        try:
            return f.read_text(encoding="utf-8") if f.is_file() and base.resolve() in f.parents else ""
        except OSError:
            return ""
    keys = ("primary_text", "headline", "description", "text", "subject", "body", "title")
    return " ".join(str(d.get(k) or "") for k in keys) + " " + " ".join(d.get("headlines") or []) + " " + " ".join(d.get("descriptions") or [])


def when_ok(value: str) -> bool:
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return False
    return dt.tzinfo is not None


def problems(drafts: list, ev: dict, known_facts: str, base: Path, rivals: list | None = None, corpus: str | None = None) -> list:
    out, seen, blog_titles = [], set(), []
    allowed = co.claims(known_facts)
    for i, d in enumerate(drafts, 1):
        label = f"Draft {i} ({d.get('id') if isinstance(d, dict) else '?'})"
        if not isinstance(d, dict) or d.get("kind") not in KINDS:
            out.append(f"{label}: kind has to be one of {', '.join(KINDS)}.")
            continue
        did = str(d.get("id") or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", did) or did in seen:
            out.append(f"{label}: needs its own short id of letters, numbers and dashes.")
        seen.add(did)
        cited = d.get("based_on") or []
        cited = [cited] if isinstance(cited, str) else cited
        if not cited or any(c not in ev for c in cited):
            out.append(f"{label}: based_on names what it was built from, such as W001 or S01, and each must be in the files (plan.py evidence).")
        body = text_of(d, base)
        if not body.strip():
            out.append(f"{label}: has no words" + (" (the blog file is missing, or outside the work folder)." if d["kind"] == "blog" else "."))
        if corpus is not None:
            loose = ungrounded(d, body, corpus)
            if loose:
                out.append(f"{label}: uses {', '.join(loose[:6])}, found in none of the owner's files (business.md, their own pages, the log). "
                           "Never name the owner's products, sections, prices, results or numbers unless those words are in their files.")
        if d.get("kind") == "blog":
            mine = set(re.findall(r"[a-z]{4,}", str(d.get("title") or "").lower()))
            for other_id, other in blog_titles:
                if mine and len(mine & other) / max(1, min(len(mine), len(other))) >= 0.6:
                    out.append(f"{label}: is about the same topic as {other_id}. Every blog takes its own topic.")
                    break
            blog_titles.append((did, mine))
        for name in rivals or []:
            if re.search(r"(?i)(?<![\w])" + re.escape(name) + r"(?![\w])", body):
                out.append(f"{label}: names {name}. Never put a rival's brand in the owner's own ads, posts, emails or blogs; name the topic.")
        if market.DASH_RX.search(body):
            out.append(f"{label}: has a long dash. Use a comma, a colon or a full stop.")
        for c in cited:
            theirs = (ev.get(c) or {}).get("words") or ""
            if theirs and pl.copies(body, theirs):
                out.append(f"{label}: repeats five or more of {ev[c]['who'] or 'a competitor'}'s own words from {c}. Keep the structure, change the words.")
            for claim in co.claims(body) & co.claims(theirs):
                if claim not in allowed:
                    out.append(f"{label}: \"{claim}\" is the competitor's claim from {c}. Keep it only if it is true here and in business.md.")
        k = d["kind"]
        if k == "meta-ad":
            if not 1 <= len(str(d.get("primary_text") or "")) <= 2200 or not 1 <= len(str(d.get("headline") or "")) <= 255:
                out.append(f"{label}: needs primary_text and a headline (about 40 characters shows in full).")
            if not str(d.get("link") or "").startswith("https://"):
                out.append(f"{label}: link has to start with https://")
            if d.get("cta", "LEARN_MORE") not in CTAS:
                out.append(f"{label}: cta has to be one of {', '.join(CTAS)}.")
        elif k == "google-rsa":
            heads, descs = d.get("headlines") or [], d.get("descriptions") or []
            if not 3 <= len(heads) <= 15 or any(not 1 <= width(h) <= 30 for h in heads) or len({h.lower() for h in heads}) != len(heads):
                out.append(f"{label}: 3 to 15 different headlines of up to 30 characters.")
            if not 2 <= len(descs) <= 4 or any(not 1 <= width(x) <= 90 for x in descs):
                out.append(f"{label}: 2 to 4 descriptions of up to 90 characters.")
            if not str(d.get("final_url") or "").startswith("https://"):
                out.append(f"{label}: final_url has to start with https://")
        elif k == "post":
            if d.get("platform") not in PLATFORMS:
                out.append(f"{label}: platform has to be one of {', '.join(PLATFORMS)}.")
            elif len(str(d.get("text") or "")) > LIMITS.get(d["platform"], 2200):
                out.append(f"{label}: over {d['platform']}'s {LIMITS.get(d['platform'], 2200)} characters.")
            if not when_ok(d.get("when")):
                out.append(f"{label}: when is a date and time with its offset, such as 2026-12-14T09:00-05:00.")
        elif k == "email":
            problem = sq.subject_problem(d.get("subject"))
            if problem:
                out.append(f"{label}: the subject is not acceptable because {problem}")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d.get("date") or "")):
                out.append(f"{label}: date is the send day, like 2026-12-15.")
            if re.search(r"\{\{|\}\}", str(d.get("body") or "")):
                out.append(f"{label}: a placeholder is left in the body.")
        elif k == "blog":
            if not str(d.get("title") or "").strip():
                out.append(f"{label}: a blog needs a title.")
            if not when_ok(d.get("when")):
                out.append(f"{label}: when is a date and time with its offset.")
    return out


def cmd_check(a, root: Path) -> int:
    path = Path(a.drafts) if a.drafts else root / "brain" / "marketing" / "drafts.json"
    drafts = load_drafts(path)
    found = problems(drafts, pl.evidence(root), facts(root), path.parent, pl.rival_names(root), grounded(root))
    counts = {k: sum(1 for d in drafts if isinstance(d, dict) and d.get("kind") == k) for k in KINDS}
    for_claude("drafts: " + ", ".join(f"{v} {k}" for k, v in counts.items() if v))
    if found:
        for f in found:
            for_claude("FIX " + f)
        for_claude(f"{plural(len(found), 'thing')} to fix before these go to the owner. Fix them and check again; these lines are not for the owner.")
        return 1
    say(f"Every draft passes ({plural(len(drafts), 'draft')}): built from proof in the files, in your own words, inside each channel's limits.")
    return 0


def cmd_route(a, root: Path) -> int:
    path = Path(a.drafts) if a.drafts else root / "brain" / "marketing" / "drafts.json"
    drafts = load_drafts(path)
    if problems(drafts, pl.evidence(root), facts(root), path.parent, pl.rival_names(root), grounded(root)):
        say("Some drafts do not pass yet. Run drafts.py check and fix every FIX line first.")
        return 1
    if not re.fullmatch(r"[+-]\d\d:\d\d", a.utc_offset or ""):
        say("--utc-offset is like -05:00 (New York in winter) or +01:00 (Paris in winter).")
        return 2
    channels = {}
    for pair in a.buffer or []:
        name, _, cid = pair.partition("=")
        if name not in PLATFORMS or not re.fullmatch(r"[A-Za-z0-9_-]{6,64}", cid):
            say(f"--buffer is platform=channel id, from schedule.py channels: {pair}")
            return 2
        channels[name] = cid
    out = root / "brain" / "marketing" / "launch"
    (out / "newsletter").mkdir(parents=True, exist_ok=True)
    (out / "blogs").mkdir(parents=True, exist_ok=True)
    items, slots, emails, changes, by_hand = [], [], [], [], []
    for d in drafts:
        based = ", ".join([d["based_on"]] if isinstance(d["based_on"], str) else d["based_on"])
        if d["kind"] == "post":
            where = "buffer" if d["platform"] in channels else "by-hand"
            item = {"id": d["id"], "kind": "social", "platform": d["platform"], "when": d["when"], "where": where, "text": d["text"], "based_on": based}
            if where == "buffer":
                item["channel"] = channels[d["platform"]]
            if d.get("image_url"):
                item["image_url"] = d["image_url"]
            items.append(item)
        elif d["kind"] == "blog":
            src = (path.parent / d["file"]).resolve()
            dest = out / "blogs" / src.name
            dest.write_text(src.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
            items.append({"id": d["id"], "kind": "blog", "title": d["title"], "file": f"blogs/{src.name}", "when": d["when"],
                          "where": "wordpress" if a.wordpress else "by-hand", "based_on": based, **({"excerpt": d["excerpt"]} if d.get("excerpt") else {})})
        elif d["kind"] == "email":
            n = len(slots) + 1
            slots.append({"slot": f"N{n}", "track": "newsletter", "day": n, "date": d["date"]})
            emails.append({"slot": f"N{n}", "subject": d["subject"], "body": d["body"], "based_on": based})
        elif d["kind"] == "meta-ad":
            if not (a.meta_account and a.meta_adset and a.meta_page):
                by_hand.append(d["id"])
                continue
            changes.append({"id": d["id"], "kind": "meta-ad", "account": a.meta_account, "adset_id": a.meta_adset, "page_id": a.meta_page,
                            "primary_text": d["primary_text"], "headline": d["headline"], "description": d.get("description", ""),
                            "cta": d.get("cta", "LEARN_MORE"), "link": d["link"], "image": d.get("image") or d.get("image_url") or "",
                            "status": "ACTIVE" if a.live else "PAUSED", "based_on": based})
        else:
            if not a.google_adgroup:
                by_hand.append(d["id"])
                continue
            changes.append({"id": d["id"], "kind": "google-rsa", "ad_group": a.google_adgroup, "final_url": d["final_url"],
                            "headlines": d["headlines"], "descriptions": d["descriptions"], "path1": d.get("path1", ""), "path2": d.get("path2", ""),
                            "status": "ENABLED" if a.live else "PAUSED", "based_on": based})
    if items:
        market.save_json(out / "content-plan.json", {"items": items})
    if slots:
        slots.sort(key=lambda s: s["date"])
        for n, s in enumerate(slots, 1):
            s["day"] = n
        market.save_json(out / "newsletter" / "calendar.json", {"slots": slots})
        market.save_json(out / "newsletter" / "emails.json", emails)
    if changes:
        market.save_json(out / "ad-changes.json", {"kind": "changes", "source": "create team", "changes": changes})
    if by_hand:
        lines = ["# Ads To Place By Hand", "", "No ad account was named for these, so here they are to paste into Ads Manager or Google Ads yourself.", ""]
        for d in drafts:
            if d["id"] in by_hand:
                lines += [f"## {d['id']} ({d['kind']})", "", "```", json.dumps({k: v for k, v in d.items() if k not in ('id', 'kind')}, indent=1, ensure_ascii=False), "```", ""]
        (out / "ads-by-hand.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    say(f"Routed {len(drafts)} drafts into {out}: {len([i for i in items if i['kind'] == 'social'])} posts and "
        f"{len([i for i in items if i['kind'] == 'blog'])} blogs for schedule.py, {len(emails)} newsletter emails for esp.py, "
        f"{len(changes)} ads for ad_launch.py" + (f", {len(by_hand)} ads to place by hand (ads-by-hand.md)" if by_hand else "") + ".")
    say("Nothing is published. Each tool shows everything to the owner and needs their own approval code first.")
    return 0


def main() -> int:
    if market.refuse_key_args(sys.argv[1:]):
        say(market.KEY_REFUSAL)
        return 2
    ap = market.QuietParser(description="Check and route the create team's drafts.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("--drafts")
    p = sub.add_parser("route")
    p.add_argument("--drafts")
    p.add_argument("--utc-offset")
    p.add_argument("--buffer", action="append")
    p.add_argument("--wordpress", action="store_true")
    p.add_argument("--meta-account")
    p.add_argument("--meta-adset")
    p.add_argument("--meta-page")
    p.add_argument("--google-adgroup")
    p.add_argument("--live", action="store_true", help="the owner chose to have approved ads go live at once")
    a = ap.parse_args()
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    try:
        return cmd_check(a, root) if a.cmd == "check" else cmd_route(a, root)
    except SystemExit as exc:
        if isinstance(exc.code, str):
            say(exc.code)
            return 2
        raise
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong ({type(exc).__name__}). Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
