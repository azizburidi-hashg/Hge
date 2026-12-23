#!/usr/bin/env python3
"""gads_api.py: read your own Google Ads account through the Google Ads API. It only reads.

    python gads_api.py install-key --from ~/Downloads/my-project-123abc.json   move the downloaded key into place
    python gads_api.py whoami                                                  the email address to add in Google Ads
    python gads_api.py check --customer 123-456-7890                           prove it can read the account
    python gads_api.py pull --customer 123-456-7890 --days 30 --out folder     write the four reports as CSV files

How it connects: a Google Cloud service account, added to the Google Ads account as a Read only user.
Read only is set inside Google Ads, so Google itself refuses any change made with this key. On top of
that, this script has no code that changes anything: the only request it can build is a search, and
it refuses any other address.

The key file lives at ~/.config/claude-skills/google-ads-key.json. Its private key is never printed.
Standard library only, including the signature Google asks for.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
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


VERSION = "v26"
API = test_base("GOOGLE_ADS_BASE_URL", "https://googleads.googleapis.com")
TOKEN_URL = test_base("GOOGLE_TOKEN_URL", "https://oauth2.googleapis.com/token")
SCOPE = "https://www.googleapis.com/auth/adwords"
CONFIG = Path.home() / ".config" / "claude-skills"
KEY_FILE = CONFIG / "google-ads-key.json"
SEARCH_ONLY = re.compile(r"^/v\d+/customers/\d{10}/googleAds:search$")
HELP = "https://developers.google.com/google-ads/api/docs/get-started/make-first-call"
OVERVIEW = "https://console.cloud.google.com/google/ads-apis/overview"


def say(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------- the signature, standard library only

def _der(data: bytes, i: int):
    """Read one DER item: returns (tag, body, next index)."""
    tag = data[i]
    size = data[i + 1]
    i += 2
    if size & 0x80:
        count = size & 0x7F
        size = int.from_bytes(data[i:i + count], "big")
        i += count
    return tag, data[i:i + size], i + size


def _ints(seq: bytes) -> list:
    out, i = [], 0
    while i < len(seq):
        tag, body, i = _der(seq, i)
        if tag == 0x02:
            out.append(int.from_bytes(body, "big"))
    return out


def rsa_numbers(pem: str) -> tuple:
    """The modulus and private exponent from a PKCS#8 or PKCS#1 PEM private key."""
    body = "".join(ln for ln in pem.strip().splitlines() if ln and not ln.startswith("-----"))
    der = base64.b64decode(body)
    tag, seq, _ = _der(der, 0)
    if tag != 0x30:
        raise ValueError("not a private key")
    i, parts = 0, []
    while i < len(seq):
        t, b, i = _der(seq, i)
        parts.append((t, b))
    if len(parts) >= 3 and parts[1][0] == 0x30 and parts[2][0] == 0x04:
        tag, seq, _ = _der(parts[2][1], 0)
    numbers = _ints(seq)
    if len(numbers) < 4:
        raise ValueError("not an RSA private key")
    return numbers[1], numbers[3]


# The DER header that says "SHA-256" inside the signature (RFC 8017, section 9.2).
SHA256_PREFIX = bytes([0x30, 0x31, 0x30, 0x0D, 0x06, 0x09, 0x60, 0x86, 0x48, 0x01, 0x65, 0x03, 0x04, 0x02, 0x01, 0x05, 0x00, 0x04, 0x20])


def rs256(message: bytes, pem: str) -> bytes:
    """RSASSA-PKCS1-v1_5 with SHA-256, the signature a Google service account uses."""
    n, d = rsa_numbers(pem)
    k = (n.bit_length() + 7) // 8
    t = SHA256_PREFIX + hashlib.sha256(message).digest()
    em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return pow(int.from_bytes(em, "big"), d, n).to_bytes(k, "big")


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


# ---------------------------------------------------------------- the key

def read_key() -> dict:
    try:
        key = json.loads(KEY_FILE.read_text(encoding="utf-8-sig"))
    except OSError:
        raise RuntimeError(f"There is no Google Ads key yet at {KEY_FILE}. Follow references/google-api.md to make one.") from None
    except ValueError:
        raise RuntimeError(f"{KEY_FILE} is not a key file I can read. Download the JSON key again.") from None
    if not isinstance(key, dict) or key.get("type") != "service_account" or not key.get("client_email") or not key.get("private_key"):
        raise RuntimeError(f"{KEY_FILE} is not a service account key. Download a JSON key for a service account.")
    return key


def access_token(key: dict) -> str:
    now = int(time.time())
    head = {"alg": "RS256", "typ": "JWT"}
    if key.get("private_key_id"):
        head["kid"] = key["private_key_id"]
    claims = {"iss": key["client_email"], "scope": SCOPE, "aud": "https://oauth2.googleapis.com/token", "iat": now, "exp": now + 3600}
    unsigned = b64url(json.dumps(head, separators=(",", ":")).encode()) + "." + b64url(json.dumps(claims, separators=(",", ":")).encode())
    try:
        sig = rs256(unsigned.encode("ascii"), key["private_key"])
    except (ValueError, IndexError):
        raise RuntimeError("The key file's private key could not be read. Download a new JSON key and install it again.") from None
    body = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": unsigned + "." + b64url(sig)}).encode()
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST", headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            token = json.loads(r.read().decode("utf-8", "replace")).get("access_token")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        if "invalid_grant" in detail or "invalid_client" in detail:
            raise RuntimeError("Google turned the key down. It may have been deleted in Google Cloud. Make a new JSON key and install it again.") from None
        raise RuntimeError(f"Google would not sign in with this key (status {exc.code}). Try again, then make a new key.") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Could not reach Google ({getattr(exc, 'reason', exc)}). Check your connection.") from None
    if not token:
        raise RuntimeError("Google sent no access token back. Try again in a minute.")
    return token


# ---------------------------------------------------------------- reading

def plain_error(status: int, detail: str) -> str:
    if "PROJECT_NOT_APPROVED_FOR_PRODUCTION" in detail:
        return (f"Your Google Cloud project only has Test access, so it cannot read a real account. Open {OVERVIEW}, "
                "expand Upgrade access level and apply for Explorer access. Google usually approves it on its own.")
    if "SERVICE_DISABLED" in detail or "has not been used in project" in detail:
        return "The Google Ads API is not turned on in your Google Cloud project. Turn it on: https://console.cloud.google.com/flows/enableapi?apiid=googleads.googleapis.com"
    if "USER_PERMISSION_DENIED" in detail or "CUSTOMER_NOT_FOUND" in detail or status == 403:
        return ("Google says this key cannot see that account. In Google Ads, open Admin, then Access and security, and check the "
                "service account's email is listed with Read only access. Run whoami to see the email. Check the account number too.")
    if status == 401:
        return "Google did not accept the sign in. Make a new JSON key and install it again."
    if status == 429:
        return "Google says too many requests today for this project. Try again tomorrow."
    if status >= 500:
        return "Google Ads is having a problem on its side. Try again in a few minutes."
    return f"Google Ads refused the request (status {status})."


def search(token: str, customer: str, query: str, login_customer: str = "") -> list:
    """The only call this script makes to Google Ads. It reads, and refuses to go anywhere else."""
    path = f"/{VERSION}/customers/{customer}/googleAds:search"
    if not SEARCH_ONLY.match(path):
        raise RuntimeError("Refused: this script only sends searches.")
    rows, page = [], None
    while True:
        body = {"query": query}
        if page:
            body["pageToken"] = page
        req = urllib.request.Request(API + path, data=json.dumps(body).encode("utf-8"), method="POST")
        req.add_header("Authorization", f"Bearer {token}")
        req.add_header("Content-Type", "application/json")
        if login_customer:
            req.add_header("login-customer-id", login_customer)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(plain_error(exc.code, exc.read().decode("utf-8", "replace"))) from None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise RuntimeError(f"Could not reach Google Ads ({getattr(exc, 'reason', exc)}). Check your connection.") from None
        rows += data.get("results") or []
        page = data.get("nextPageToken")
        if not page:
            return rows


def customer_id(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) != 10:
        raise RuntimeError("The account number has 10 digits, like 123-456-7890. It is at the top of the Google Ads screen, beside the account name.")
    return digits


def dig(row: dict, path: str, default=None):
    cur = row
    for part in path.split("."):
        if not isinstance(cur, dict):
            return default
        cur = cur.get(part)
    return default if cur is None else cur


def num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def micros(value) -> str:
    return f"{num(value) / 1_000_000:.2f}"


def share(value) -> str:
    return f"{num(value) * 100:.2f}%" if value is not None else ""


QUERIES = {
    "campaigns": ("SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign_budget.amount_micros, "
                  "metrics.cost_micros, metrics.conversions, metrics.clicks, metrics.impressions, metrics.search_impression_share, "
                  "metrics.search_budget_lost_impression_share FROM campaign WHERE segments.date BETWEEN '{start}' AND '{end}' "
                  "AND campaign.status != 'REMOVED'"),
    "search_terms": ("SELECT search_term_view.search_term, search_term_view.status, campaign.name, ad_group.name, metrics.clicks, "
                     "metrics.impressions, metrics.cost_micros, metrics.conversions FROM search_term_view "
                     "WHERE segments.date BETWEEN '{start}' AND '{end}'"),
    "keywords": ("SELECT ad_group_criterion.keyword.text, ad_group_criterion.keyword.match_type, ad_group_criterion.status, "
                 "ad_group_criterion.quality_info.quality_score, campaign.name, ad_group.name, metrics.clicks, metrics.impressions, "
                 "metrics.cost_micros, metrics.conversions FROM keyword_view WHERE segments.date BETWEEN '{start}' AND '{end}' "
                 "AND ad_group_criterion.status != 'REMOVED'"),
    "ads": ("SELECT ad_group_ad.ad.type, ad_group_ad.status, ad_group_ad.ad.responsive_search_ad.headlines, "
            "ad_group_ad.ad.responsive_search_ad.descriptions, ad_group_ad.ad.final_urls, campaign.name, ad_group.name, "
            "metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions FROM ad_group_ad "
            "WHERE segments.date BETWEEN '{start}' AND '{end}' AND ad_group_ad.status != 'REMOVED'"),
}


def rows_for(name: str, results: list, currency: str) -> tuple:
    if name == "campaigns":
        head = ["Campaign", "Campaign status", "Campaign type", "Budget", "Cost", "Conversions", "Clicks", "Impr.",
                "Search impr. share", "Search lost IS (budget)", "Currency code"]
        rows = [[dig(r, "campaign.name", ""), dig(r, "campaign.status", ""), dig(r, "campaign.advertisingChannelType", ""),
                 micros(dig(r, "campaignBudget.amountMicros")), micros(dig(r, "metrics.costMicros")), num(dig(r, "metrics.conversions")),
                 int(num(dig(r, "metrics.clicks"))), int(num(dig(r, "metrics.impressions"))),
                 share(dig(r, "metrics.searchImpressionShare")), share(dig(r, "metrics.searchBudgetLostImpressionShare")), currency] for r in results]
    elif name == "search_terms":
        head = ["Search term", "Added/Excluded", "Campaign", "Ad group", "Clicks", "Impr.", "Cost", "Conversions", "Currency code"]
        rows = [[dig(r, "searchTermView.searchTerm", ""), dig(r, "searchTermView.status", ""), dig(r, "campaign.name", ""),
                 dig(r, "adGroup.name", ""), int(num(dig(r, "metrics.clicks"))), int(num(dig(r, "metrics.impressions"))),
                 micros(dig(r, "metrics.costMicros")), num(dig(r, "metrics.conversions")), currency] for r in results]
    elif name == "keywords":
        head = ["Keyword", "Match type", "Keyword status", "Quality Score", "Campaign", "Ad group", "Clicks", "Impr.", "Cost",
                "Conversions", "Currency code"]
        rows = [[dig(r, "adGroupCriterion.keyword.text", ""), dig(r, "adGroupCriterion.keyword.matchType", ""),
                 dig(r, "adGroupCriterion.status", ""), dig(r, "adGroupCriterion.qualityInfo.qualityScore", ""),
                 dig(r, "campaign.name", ""), dig(r, "adGroup.name", ""), int(num(dig(r, "metrics.clicks"))),
                 int(num(dig(r, "metrics.impressions"))), micros(dig(r, "metrics.costMicros")), num(dig(r, "metrics.conversions")), currency]
                for r in results]
    else:
        head = (["Campaign", "Ad group", "Ad status", "Ad type"] + [f"Headline {i}" for i in range(1, 16)] +
                [f"Description {i}" for i in range(1, 5)] + ["Final URL", "Clicks", "Impr.", "Cost", "Conversions", "Currency code"])
        rows = []
        for r in results:
            heads = [h.get("text", "") for h in dig(r, "adGroupAd.ad.responsiveSearchAd.headlines", []) if isinstance(h, dict)][:15]
            descs = [d.get("text", "") for d in dig(r, "adGroupAd.ad.responsiveSearchAd.descriptions", []) if isinstance(d, dict)][:4]
            urls = dig(r, "adGroupAd.ad.finalUrls", [])
            rows.append([dig(r, "campaign.name", ""), dig(r, "adGroup.name", ""), dig(r, "adGroupAd.status", ""), dig(r, "adGroupAd.ad.type", "")]
                        + heads + [""] * (15 - len(heads)) + descs + [""] * (4 - len(descs))
                        + [urls[0] if urls else "", int(num(dig(r, "metrics.clicks"))), int(num(dig(r, "metrics.impressions"))),
                           micros(dig(r, "metrics.costMicros")), num(dig(r, "metrics.conversions")), currency])
    return head, rows


def csv_safe(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "@", "+", "-", "\t", "\r")) else text


# ---------------------------------------------------------------- commands

def cmd_install(a) -> int:
    src = Path(a.source).expanduser()
    try:
        key = json.loads(src.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        say(f"I could not read {src} as a key file. Check the path of the JSON file you downloaded.")
        return 2
    if not isinstance(key, dict) or key.get("type") != "service_account" or not key.get("client_email") or not key.get("private_key"):
        say("That file is not a service account key. In Google Cloud, open the service account, then Keys, Add key, Create new key, JSON.")
        return 2
    CONFIG.mkdir(parents=True, exist_ok=True)
    if KEY_FILE.exists():
        KEY_FILE.with_suffix(f".json.old-{int(time.time())}").write_bytes(KEY_FILE.read_bytes())
    shutil.copyfile(src, KEY_FILE)
    if os.name != "nt":
        try:
            CONFIG.chmod(0o700)
            KEY_FILE.chmod(0o600)
        except OSError:
            pass
    say(f"Installed the key at {KEY_FILE}. Its private key was not shown.")
    say(f"Add this email address in Google Ads as a Read only user: {key['client_email']}")
    say(f"Then delete the downloaded copy at {src}, so only one copy remains.")
    return 0


def cmd_whoami(a) -> int:
    key = read_key()
    say(f"The email address to add in Google Ads, with Read only access: {key['client_email']}")
    return 0


def cmd_check(a) -> int:
    cid = customer_id(a.customer)
    key = read_key()
    token = access_token(key)
    rows = search(token, cid, "SELECT customer.descriptive_name, customer.currency_code FROM customer LIMIT 1",
                  customer_id(a.login_customer) if a.login_customer else "")
    name = dig(rows[0], "customer.descriptiveName", "unnamed") if rows else "unnamed"
    cur = dig(rows[0], "customer.currencyCode", "") if rows else ""
    say(f"It can read the account {name} ({cid}), in {cur or 'an unknown currency'}. Nothing was changed.")
    return 0


def cmd_pull(a) -> int:
    cid = customer_id(a.customer)
    login = customer_id(a.login_customer) if a.login_customer else ""
    if not 1 <= a.days <= 365:
        say("--days has to be between 1 and 365.")
        return 2
    key = read_key()
    token = access_token(key)
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=a.days - 1)
    info = search(token, cid, "SELECT customer.currency_code FROM customer LIMIT 1", login)
    currency = dig(info[0], "customer.currencyCode", "") if info else ""
    folder = Path(a.out)
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for name, query in QUERIES.items():
        try:
            results = search(token, cid, query.format(start=start.isoformat(), end=end.isoformat()), login)
        except RuntimeError as exc:
            say(f"{name}: {exc} Carrying on with the rest.")
            continue
        head, rows = rows_for(name, results, currency)
        path = folder / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(head)
            for row in rows:
                w.writerow([csv_safe(c) for c in row])
        made.append(f"{path.name} ({len(rows)} rows)")
    say(f"Read {start.isoformat()} to {end.isoformat()} from account {cid}. Wrote {', '.join(made) or 'nothing'} in {folder}. Nothing was changed.")
    return 0 if made else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Read your own Google Ads account. It cannot change anything.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("install-key")
    p.add_argument("--from", dest="source", required=True, help="the JSON key file you downloaded")
    sub.add_parser("whoami")
    for name in ("check", "pull"):
        p = sub.add_parser(name)
        p.add_argument("--customer", required=True, help="the 10 digit account number, like 123-456-7890")
        p.add_argument("--login-customer", help="only if you reach the account through a manager account: its number")
        if name == "pull":
            p.add_argument("--days", type=int, default=30)
            p.add_argument("--out", required=True)
    a = ap.parse_args()
    try:
        return {"install-key": cmd_install, "whoami": cmd_whoami, "check": cmd_check, "pull": cmd_pull}[a.cmd](a)
    except RuntimeError as exc:
        say(str(exc))
        return 1
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong: {type(exc).__name__}. Nothing was changed. Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
