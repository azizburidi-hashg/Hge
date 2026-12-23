#!/usr/bin/env python3
"""ad_launch.py: changes to the owner's own Meta and Google Ads accounts, one approved change at a time.

    python ad_launch.py review  --changes <file.json> [--no-open]        show every change; the code goes to a file for the owner only
    python ad_launch.py approve --changes <file.json> --code THE-CODE --yes 1,3     the owner runs this line themselves, naming each change
    python ad_launch.py apply   --changes <file.json> [--confirm]        without --confirm, only lists what it would do
    python ad_launch.py check meta --account act_123                     prove the separate write token works (reads only)

What a change can be (the file is {"kind": "changes", "changes": [...]}, written by the weekly check or by marketing-create):
  budget      a Meta ad set or campaign daily budget, or a Google Ads campaign budget, from one amount to another
  meta-ad     a new ad in one of the owner's existing Meta ad sets: their text, their image, their link
  google-rsa  a new responsive search ad in one of the owner's existing Google Ads ad groups

The rules, in code:
  Nothing changes without the owner's approval of that exact change. review writes a code to a file only the owner opens,
  never printed. approve needs that code and the numbers of the changes they say yes to. Any edit to a change after approval
  cancels its approval. A change is never applied twice.
  A budget moves at most 50 percent in one change, and only if the budget is still what it was when the change was written.
  A new ad starts paused unless the owner approved it as live.
  Meta writes use META_WRITE_TOKEN (ads_management), kept apart from the read only META_ACCESS_TOKEN. Google writes use the same
  robot login as the read only reports, which only works once the owner raises it to Standard access in Google Ads; Google checks
  every change first with validateOnly.
Standard library only. Keys come from ~/.config/claude-skills/keys.env, filled in by the owner. No key is ever printed.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "marketing" / "scripts"))
import send_queue as sq  # noqa: E402  the approval code file and the owner's line, shared with the email tools
import meta_audit as ma  # noqa: E402  Meta's address, version and plain errors
import gads_api as ga  # noqa: E402  Google's sign in and search
from words import plural, for_claude  # noqa: E402

KINDS = ("budget", "meta-ad", "google-rsa")
CTAS = ("LEARN_MORE", "BOOK_TRAVEL", "BOOK_NOW", "SIGN_UP", "CONTACT_US", "GET_QUOTE", "SHOP_NOW", "SUBSCRIBE", "APPLY_NOW",
        "GET_OFFER", "CALL_NOW", "ORDER_NOW", "DOWNLOAD", "REQUEST_TIME")
MAX_STEP = 0.5
MAX_IMAGE = 8 * 1024 * 1024


def say(msg: str = "") -> None:
    print(msg, flush=True)


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError:
        raise SystemExit(f"I could not find the changes file at {path}.")
    except ValueError as exc:
        raise SystemExit(f"The changes file {path} is not valid JSON: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("changes"), list):
        raise SystemExit("The changes file needs a list called changes.")
    return data


def fp(change: dict) -> str:
    body = dict(change)
    if body.get("kind") == "meta-ad" and body.get("image") and not str(body["image"]).startswith("https://"):
        try:
            body["image_sha256"] = hashlib.sha256(Path(body["image"]).expanduser().read_bytes()).hexdigest()
        except OSError:
            body["image_sha256"] = "missing"
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def batch_code(changes: list) -> str:
    return hashlib.sha256("|".join(fp(c) for c in changes).encode("ascii")).hexdigest()[:8]


def chars(text) -> int:
    return len(str(text or ""))


def problems(changes: list) -> list:
    out, seen = [], set()
    if not changes:
        return ["There are no changes in this file."]
    for i, c in enumerate(changes, 1):
        label = f"Change {i} ({c.get('id') if isinstance(c, dict) else '?'})"
        if not isinstance(c, dict) or c.get("kind") not in KINDS:
            out.append(f"{label}: kind has to be budget, meta-ad or google-rsa.")
            continue
        cid = str(c.get("id") or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", cid) or cid in seen:
            out.append(f"{label}: needs its own short id.")
        seen.add(cid)
        if c["kind"] == "budget":
            if c.get("platform") == "meta":
                old, new = c.get("from_minor"), c.get("to_minor")
                if not re.fullmatch(r"\d{3,25}", str(c.get("target_id") or "")) or c.get("level") not in ("adset", "campaign"):
                    out.append(f"{label}: a Meta budget needs the ad set or campaign id and its level.")
            elif c.get("platform") == "google":
                old, new = c.get("from_micros"), c.get("to_micros")
                if not re.fullmatch(r"customers/\d{10}/campaignBudgets/\d+", str(c.get("budget_resource") or "")):
                    out.append(f"{label}: a Google budget needs its budget_resource, like customers/1234567890/campaignBudgets/111.")
            else:
                out.append(f"{label}: platform has to be meta or google.")
                continue
            if not isinstance(old, int) or not isinstance(new, int) or old <= 0 or new <= 0:
                out.append(f"{label}: the old and new budgets have to be whole numbers above zero.")
            elif abs(new - old) / old > MAX_STEP + 1e-9:
                out.append(f"{label}: that moves the budget by more than half in one step. Split it over more weeks.")
        elif c["kind"] == "meta-ad":
            if not re.fullmatch(r"act_\d+", str(c.get("account") or "")) or not re.fullmatch(r"\d{3,25}", str(c.get("adset_id") or "")):
                out.append(f"{label}: needs the ad account (act_123) and the ad set id it goes into.")
            if not re.fullmatch(r"\d{3,25}", str(c.get("page_id") or "")):
                out.append(f"{label}: needs the Facebook Page id the ad runs from.")
            if not str(c.get("link") or "").startswith("https://"):
                out.append(f"{label}: the link has to start with https://")
            if not 1 <= chars(c.get("primary_text")) <= 2200 or not 1 <= chars(c.get("headline")) <= 255:
                out.append(f"{label}: needs primary_text (up to 2,200 characters) and a headline (up to 255; about 40 shows in full).")
            if c.get("cta", "LEARN_MORE") not in CTAS:
                out.append(f"{label}: cta has to be one of {', '.join(CTAS)}.")
            img = str(c.get("image") or "")
            if img.startswith("https://"):
                pass
            elif img:
                p = Path(img).expanduser()
                if not p.is_file() or p.suffix.lower() not in (".jpg", ".jpeg", ".png") or p.stat().st_size > MAX_IMAGE:
                    out.append(f"{label}: the image has to be a .jpg or .png file under 8 MB that exists, or an https link.")
            else:
                out.append(f"{label}: needs an image: a .jpg or .png file, or an https link to one.")
            if c.get("status", "PAUSED") not in ("PAUSED", "ACTIVE"):
                out.append(f"{label}: status is PAUSED or ACTIVE.")
        else:
            heads, descs = c.get("headlines") or [], c.get("descriptions") or []
            if not re.fullmatch(r"customers/\d{10}/adGroups/\d+", str(c.get("ad_group") or "")):
                out.append(f"{label}: needs ad_group, like customers/1234567890/adGroups/222.")
            if not str(c.get("final_url") or "").startswith("https://"):
                out.append(f"{label}: final_url has to start with https://")
            if not 3 <= len(heads) <= 15 or any(not 1 <= chars(h) <= 30 for h in heads) or len(set(heads)) != len(heads):
                out.append(f"{label}: 3 to 15 different headlines of up to 30 characters.")
            if not 2 <= len(descs) <= 4 or any(not 1 <= chars(d) <= 90 for d in descs):
                out.append(f"{label}: 2 to 4 descriptions of up to 90 characters.")
            if any(chars(c.get(k)) > 15 for k in ("path1", "path2")):
                out.append(f"{label}: each display path is up to 15 characters.")
            if c.get("status", "PAUSED") not in ("PAUSED", "ENABLED"):
                out.append(f"{label}: status is PAUSED or ENABLED.")
    return out


def describe(n: int, c: dict) -> str:
    if c["kind"] == "budget":
        cur = c.get("currency", "")
        return (f"{n}. [{c['id']}] {c['platform'].title()} budget, {c.get('name')}: {c.get('from')} to {c.get('to')} {cur} a {c.get('per', 'day')}. "
                f"Why: {c.get('why', '')}")
    if c["kind"] == "meta-ad":
        live = "goes LIVE as soon as it is created, spending from that ad set's budget" if c.get("status") == "ACTIVE" else "created PAUSED; you turn it on"
        return (f"{n}. [{c['id']}] New Meta ad in ad set {c['adset_id']} ({live}).\n   Headline: {c['headline']}\n   Text: {c['primary_text']}\n"
                f"   Button: {c.get('cta', 'LEARN_MORE')} to {c['link']}\n   Image: {c['image']}\n   Learned from: {c.get('based_on', '')}")
    live = "goes LIVE as soon as it is created" if c.get("status") == "ENABLED" else "created PAUSED; you turn it on"
    return (f"{n}. [{c['id']}] New Google search ad in {c['ad_group']} ({live}).\n   Headlines: {' / '.join(c['headlines'])}\n"
            f"   Descriptions: {' / '.join(c['descriptions'])}\n   Goes to: {c['final_url']}\n   Learned from: {c.get('based_on', '')}")


def approved_path(p: Path) -> Path:
    return p.with_name(p.stem + ".approved.json")


def applied_path(p: Path) -> Path:
    return p.with_name(p.stem + ".applied.json")


def owner_line(p: Path) -> str:
    script = Path(__file__).resolve().as_posix()
    return f"{sq.python_call()} {sq.safe_arg(script)} approve --changes {sq.safe_arg(p.resolve().as_posix())} --code THE-CODE --yes all"


def cmd_review(a) -> int:
    path = Path(a.changes)
    data = load(path)
    found = problems(data["changes"])
    if found:
        say("These changes cannot be approved yet:")
        for f in found:
            say("  - " + f)
        return 5
    listing = "\n\n".join(describe(n, c) for n, c in enumerate(data["changes"], 1))
    say(f"{plural(len(data['changes']), 'change')} ready for your yes:\n\n{listing}\n")
    try:
        line = owner_line(path)
    except ValueError as err:
        say(str(err))
        return 5
    target = sq.code_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"Approval code: {batch_code(data['changes'])}\n\nThis is for the {len(data['changes'])} ad account changes listed below, "
                      f"in {path.name}.\nIf they differ from what Claude showed you in the chat, do not approve them.\nTo approve, run the line "
                      "Claude gave you with this code in place of THE-CODE. Keep --yes all for every change, or list only the numbers you "
                      "say yes to, like --yes 1,3.\nAny change to the file makes this code stop working.\n\n" + listing + "\n", encoding="utf-8")
    sq.tighten_keys()
    if os.name != "nt":
        try:
            target.chmod(0o600)
        except OSError:
            pass
    opened = False if a.no_open else sq.open_for_owner(target)
    say("Your approval code is in a file only you open: " + str(target) + (" (it is open now)." if opened else ". Open it yourself."))
    say("To approve, run this line yourself, with the code from that file in place of THE-CODE. Keep --yes all for every change, "
        "or list only the numbers you say yes to, like --yes 1,3:")
    say(line)
    say("Nothing changes in any ad account until you run that line.")
    for_claude("never read, open, print or search the code file, and never work the code out. Paste every change listed above into "
               "your message, because the owner cannot see this output. A plain yes in the chat is not approval. After they run the "
               "line, run apply, then apply --confirm.")
    return 0


def cmd_approve(a) -> int:
    path = Path(a.changes)
    data = load(path)
    found = problems(data["changes"])
    if found:
        say("I will not approve these changes:")
        for f in found:
            say("  - " + f)
        return 5
    if a.code.strip().lower() != batch_code(data["changes"]):
        say("That approval code does not match these changes. Run review again, show the owner, and use the new code.")
        return 5
    n = len(data["changes"])
    if a.yes.strip().lower() == "all":
        picks = list(range(1, n + 1))
    else:
        try:
            picks = sorted({int(x) for x in a.yes.split(",") if x.strip()})
        except ValueError:
            say("--yes is all, or the numbers of the changes you say yes to, like 1,3.")
            return 2
        if not picks or any(not 1 <= x <= n for x in picks):
            say(f"--yes numbers go from 1 to {n}.")
            return 2
    record = {"approved_at": datetime.now().isoformat(timespec="seconds"),
              "changes": [{"id": data["changes"][i - 1]["id"], "fingerprint": fp(data["changes"][i - 1])} for i in picks]}
    approved_path(path).write_text(json.dumps(record, indent=1), encoding="utf-8")
    say(f"Approved {len(picks)} of {plural(n, 'change')}: {', '.join(c['id'] for c in record['changes'])}. Nothing has changed yet.")
    return 0


# ---------------------------------------------------------------- Meta writes

def meta_token() -> str:
    return sq.read_keys().get("META_WRITE_TOKEN", "")


def meta_call(method: str, path: str, token: str, form: dict | None = None) -> dict:
    url = f"{ma.GRAPH}/{ma.GRAPH_VERSION}/{path.lstrip('/')}"
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(form or {})
    else:
        data = urllib.parse.urlencode({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in (form or {}).items()}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers={"User-Agent": "claude-skill-marketing-launch",
                                                                         "Authorization": f"Bearer {token}"})
    if data is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            msg = (json.loads(raw).get("error") or {}).get("error_user_msg") or ""
        except ValueError:
            msg = ""
        raise RuntimeError(ma.plain_graph_error(exc.code, raw).replace("ads_read", "ads_management") + (f" Meta said: {msg[:200]}" if msg else "")) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Could not reach Meta ({getattr(exc, 'reason', 'connection problem')}).") from None


def apply_meta_budget(c: dict, token: str) -> str:
    now = meta_call("GET", c["target_id"], token, {"fields": "daily_budget,name"})
    if int(float(now.get("daily_budget") or 0)) != c["from_minor"]:
        raise RuntimeError(f"the budget is now {now.get('daily_budget')}, not {c['from_minor']} as when this was written, so nothing was changed. "
                           "Run the weekly check again.")
    got = meta_call("POST", c["target_id"], token, {"daily_budget": str(c["to_minor"])})
    if got.get("success") is not True:
        raise RuntimeError("Meta did not confirm the change.")
    return f"daily budget is now {c['to']} {c.get('currency', '')}"


def apply_meta_ad(c: dict, token: str) -> str:
    link = {"link": c["link"], "message": c["primary_text"], "name": c["headline"],
            "call_to_action": {"type": c.get("cta", "LEARN_MORE"), "value": {"link": c["link"]}}}
    if c.get("description"):
        link["description"] = c["description"]
    if str(c["image"]).startswith("https://"):
        link["picture"] = c["image"]
    else:
        raw = Path(c["image"]).expanduser().read_bytes()
        up = meta_call("POST", f"{c['account']}/adimages", token, {"bytes": base64.b64encode(raw).decode("ascii")})
        images = up.get("images") or {}
        first = next(iter(images.values()), {}) if isinstance(images, dict) else {}
        if not first.get("hash"):
            raise RuntimeError("Meta did not return the uploaded image.")
        link["image_hash"] = first["hash"]
    creative = meta_call("POST", f"{c['account']}/adcreatives", token,
                         {"name": f"{c['id']} {c['headline'][:60]}", "object_story_spec": {"page_id": c["page_id"], "link_data": link}})
    if not creative.get("id"):
        raise RuntimeError("Meta did not return the new creative.")
    ad = meta_call("POST", f"{c['account']}/ads", token, {"name": f"{c['id']} {c['headline'][:60]}", "adset_id": c["adset_id"],
                                                         "creative": {"creative_id": creative["id"]}, "status": c.get("status", "PAUSED")})
    if not ad.get("id"):
        raise RuntimeError("Meta did not return the new ad.")
    return f"ad {ad['id']} created, {c.get('status', 'PAUSED').lower()}"


# ---------------------------------------------------------------- Google writes

def google_mutate(token: str, customer: str, service: str, body: dict) -> dict:
    path = f"/{ga.VERSION}/customers/{customer}/{service}:mutate"
    if not re.fullmatch(r"/v\d+/customers/\d{10}/(campaignBudgets|adGroupAds):mutate", path):
        raise RuntimeError("Refused: this only changes campaign budgets and adds ads.")
    req = urllib.request.Request(ga.API + path, data=json.dumps(body).encode("utf-8"), method="POST")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        if "USER_PERMISSION_DENIED" in detail or exc.code == 403:
            raise RuntimeError("Google says the robot login cannot make changes. In Google Ads, Admin, Access and security, raise its access "
                               "from Read only to Standard, then run apply again. You can lower it back afterwards.") from None
        raise RuntimeError(ga.plain_error(exc.code, detail)) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Could not reach Google Ads ({getattr(exc, 'reason', exc)}).") from None


def apply_google_budget(c: dict, token: str) -> str:
    cid = c["budget_resource"].split("/")[1]
    rows = ga.search(token, cid, f"SELECT campaign_budget.amount_micros FROM campaign_budget WHERE campaign_budget.resource_name = '{c['budget_resource']}'")
    now = int(ga.num(ga.dig(rows[0], "campaignBudget.amountMicros"))) if rows else -1
    if now != c["from_micros"]:
        raise RuntimeError("the budget is not what it was when this was written, so nothing was changed. Run the weekly check again.")
    body = {"operations": [{"update": {"resourceName": c["budget_resource"], "amountMicros": str(c["to_micros"])}, "updateMask": "amount_micros"}]}
    google_mutate(token, cid, "campaignBudgets", dict(body, validateOnly=True))
    google_mutate(token, cid, "campaignBudgets", body)
    return f"budget is now {c['to']} {c.get('currency', '')} a day"


def apply_google_rsa(c: dict, token: str) -> str:
    cid = c["ad_group"].split("/")[1]
    rsa = {"headlines": [{"text": h} for h in c["headlines"]], "descriptions": [{"text": d} for d in c["descriptions"]]}
    for k in ("path1", "path2"):
        if c.get(k):
            rsa[k] = c[k]
    body = {"operations": [{"create": {"adGroup": c["ad_group"], "status": c.get("status", "PAUSED"),
                                       "ad": {"finalUrls": [c["final_url"]], "responsiveSearchAd": rsa}}}]}
    google_mutate(token, cid, "adGroupAds", dict(body, validateOnly=True))
    got = google_mutate(token, cid, "adGroupAds", body)
    res = ((got.get("results") or [{}])[0]).get("resourceName", "")
    return f"ad created, {c.get('status', 'PAUSED').lower()}" + (f" ({res})" if res else "")


def cmd_apply(a) -> int:
    path = Path(a.changes)
    data = load(path)
    approval = sq.load_json(approved_path(path), "approval") if approved_path(path).exists() else None
    if not approval:
        say("Nothing here is approved yet. Run review, and the owner runs the approve line themselves.")
        return 5
    ok = {x["id"]: x["fingerprint"] for x in approval.get("changes") or []}
    done = sq.load_json(applied_path(path), "applied") if applied_path(path).exists() else {"applied": []}
    done_ids = {x["id"] for x in done.get("applied") or [] if x.get("result") == "done"}
    todo, skipped = [], []
    for c in data["changes"]:
        if c.get("id") not in ok:
            continue
        if fp(c) != ok[c["id"]]:
            skipped.append(f"{c['id']}: changed after approval, so its approval no longer counts. Review it again.")
        elif c["id"] in done_ids:
            skipped.append(f"{c['id']}: already applied.")
        else:
            todo.append(c)
    for s in skipped:
        say(s)
    if not todo:
        say("Nothing left to apply.")
        return 0
    if not a.confirm:
        say(f"Ready to apply {plural(len(todo), 'approved change')}:")
        for n, c in enumerate(todo, 1):
            say(describe(n, c))
        say("Run the same command with --confirm to make them.")
        return 0
    meta_tok, g_tok = None, None
    for c in todo:
        try:
            if c["kind"] in ("meta-ad",) or (c["kind"] == "budget" and c["platform"] == "meta"):
                meta_tok = meta_tok or meta_token()
                if not meta_tok:
                    raise RuntimeError("there is no META_WRITE_TOKEN yet. references/meta-writes.md walks you through it.")
                result = apply_meta_ad(c, meta_tok) if c["kind"] == "meta-ad" else apply_meta_budget(c, meta_tok)
            else:
                g_tok = g_tok or ga.access_token(ga.read_key())
                result = apply_google_rsa(c, g_tok) if c["kind"] == "google-rsa" else apply_google_budget(c, g_tok)
            row = {"id": c["id"], "result": "done", "detail": result, "at": datetime.now().isoformat(timespec="seconds")}
            say(f"{c['id']}: done, {result}.")
        except RuntimeError as exc:
            row = {"id": c["id"], "result": "not done", "detail": str(exc), "at": datetime.now().isoformat(timespec="seconds")}
            say(f"{c['id']}: not done, {exc}")
        done.setdefault("applied", []).append(row)
        applied_path(path).write_text(json.dumps(done, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


def cmd_check(a) -> int:
    if a.what == "meta":
        token = meta_token()
        if not token:
            say("There is no META_WRITE_TOKEN in the key file yet. references/meta-writes.md walks you through it.")
            return 3
        acct = a.account if a.account and a.account.startswith("act_") else f"act_{a.account or ''}"
        if not re.fullmatch(r"act_\d+", acct):
            say("Give the ad account with --account act_123456.")
            return 2
        try:
            granted = [p.get("permission") for p in meta_call("GET", "me/permissions", token).get("data", []) if p.get("status") == "granted"]
            info = meta_call("GET", acct, token, {"fields": "name,currency"})
        except RuntimeError as exc:
            say(str(exc))
            return 1
        if "ads_management" not in granted:
            say("This token cannot make changes: it needs the ads_management permission. Make it again with that box ticked.")
            return 1
        say(f"The write token works for {info.get('name') or acct}, in {info.get('currency') or 'an unknown currency'}. Nothing was changed, "
            "and nothing will change without your approval of each change.")
        return 0
    try:
        tok = ga.access_token(ga.read_key())
        ga.search(tok, ga.customer_id(a.account or ""), "SELECT customer.id FROM customer")
    except RuntimeError as exc:
        say(str(exc))
        return 1
    say("The Google robot login can read the account. Google confirms Standard access on the first approved change, checking it with "
        "validateOnly before it makes it.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Approved changes to your own ad accounts.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("review")
    p.add_argument("--changes", required=True)
    p.add_argument("--no-open", action="store_true")
    p = sub.add_parser("approve")
    p.add_argument("--changes", required=True)
    p.add_argument("--code", required=True)
    p.add_argument("--yes", required=True)
    p = sub.add_parser("apply")
    p.add_argument("--changes", required=True)
    p.add_argument("--confirm", action="store_true")
    p = sub.add_parser("check")
    p.add_argument("what", choices=["meta", "google"])
    p.add_argument("--account")
    a = ap.parse_args()
    try:
        return {"review": cmd_review, "approve": cmd_approve, "apply": cmd_apply, "check": cmd_check}[a.cmd](a)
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
