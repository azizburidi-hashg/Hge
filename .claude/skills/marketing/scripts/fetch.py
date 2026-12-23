#!/usr/bin/env python3
"""fetch.py (marketing kit): the only part of this skill that talks to Firecrawl, Apify or DataForSEO, always behind an estimate and a cap.

Run it as: python -I <scripts>/fetch.py ... from the folder Claude Code was opened in, never from the scripts folder.

    python fetch.py check firecrawl|apify|dataforseo      prove a key works, spending nothing (Apify, DataForSEO) or 1 credit (Firecrawl)
    python fetch.py search --query "dog grooming fernvale" [--query ...] [--limit 10] [--confirm]
    python fetch.py site --slug <slug>|--all [--url <site>] [--pages 5] [--confirm]
    python fetch.py apify --kind meta|google|reviews|social|instagram|facebook|tiktok|youtube|linkedin --slug <slug>|--all
                          [--per 20] [--country US] [--confirm]
    python fetch.py traffic --slug <slug>|--all [--pages 20] [--country US] [--confirm]     DataForSEO: their pages by search traffic
    python fetch.py rivals --url <your site> [--limit 20] [--country US] [--confirm]         DataForSEO: who else wins your searches

Standard library only. Keys come from ~/.config/claude-skills/keys.env, which the owner fills in themselves.
A key is never printed and never put on a command line.

Nothing is spent unless --confirm is on the command line. Without it, each command prints the estimate and stops
before any network call. Every run also has a ceiling only the owner can change, with one line in their key file:
FIRECRAWL_MAX_CREDITS (default 150 credits per run), APIFY_MAX_USD (default 5 dollars per run) and DATAFORSEO_MAX_USD
(the most for a calendar month; with no line, nothing is bought there).

It reads public pages only. It sends no cookies and no logins, skips pages that look like a login, account,
cart or checkout, and leaves robots.txt to Firecrawl, which says it follows robots.txt by default.
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
import market  # noqa: E402  the folder rule, the key file and the competitor list live there


def test_base(name: str, default: str) -> str:
    """Only the leg tests set this. It may only point at this computer, so a real key can never be sent elsewhere."""
    value = os.environ.get(name, "").rstrip("/")
    try:
        host = urllib.parse.urlsplit(value).hostname or ""
    except ValueError:
        host = ""
    return value if host in ("127.0.0.1", "localhost", "::1") else default


FIRECRAWL = test_base("FIRECRAWL_BASE_URL", "https://api.firecrawl.dev/v2")
APIFY = test_base("APIFY_BASE_URL", "https://api.apify.com/v2")
DATAFORSEO = test_base("DATAFORSEO_BASE_URL", "https://api.dataforseo.com/v3")

FC_DEFAULT_CEILING = 150      # credits for one run, unless the owner sets FIRECRAWL_MAX_CREDITS
APIFY_DEFAULT_CEILING = 5.0   # dollars for one run, unless the owner sets APIFY_MAX_USD
MOST_COMPETITORS = 10         # more than this in one run needs their yes and --allow-larger
TERMINAL = {"SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"}

# Firecrawl credits, read on https://www.firecrawl.dev/pricing on 2026-11-14: scrape 1 per page, map 1 per call,
# search 2 per 10 results. Free plan: 1,000 credits a month, no card, 10 requests a minute for scrape, map and search.
FC_SCRAPE, FC_MAP, FC_SEARCH_PER_10 = 1, 1, 2

# Apify free plan rates, the highest published, read on each actor's pricing page on 2026-11-14.
ACTORS = {
    "meta": {"id": "apify~facebook-ads-scraper", "label": "Facebook Ads Library Scraper", "unit": "ad",
             "per_item": 0.0058, "start": 0.0, "default": 20,
             "page": "https://apify.com/apify/facebook-ads-scraper/pricing", "file": "meta-ads.json"},
    "google": {"id": "silva95gustavo~google-ads-scraper", "label": "Google Ads Scraper (Google Ads Transparency Center)",
               "unit": "ad", "per_item": 0.0019, "start": 0.00005, "default": 20,
               "page": "https://apify.com/silva95gustavo/google-ads-scraper/pricing", "file": "google-ads.json"},
    "reviews": {"id": "compass~google-maps-reviews-scraper", "label": "Google Maps Reviews Scraper", "unit": "review",
                "per_item": 0.0006, "start": 0.00005, "default": 30,
                "page": "https://apify.com/compass/google-maps-reviews-scraper/pricing", "file": "reviews.json"},
    # Social posts from each competitor's own profile, read on each actor's pricing page on 2026-11-15.
    "instagram": {"id": "apify~instagram-scraper", "label": "Instagram Scraper", "unit": "post",
                  "per_item": 0.0027, "start": 0.0, "default": 20,
                  "page": "https://apify.com/apify/instagram-scraper/pricing", "file": "social-instagram.json"},
    "facebook": {"id": "apify~facebook-posts-scraper", "label": "Facebook Posts Scraper", "unit": "post",
                 "per_item": 0.005, "start": 0.001, "default": 20,
                 "page": "https://apify.com/apify/facebook-posts-scraper/pricing", "file": "social-facebook.json"},
    "tiktok": {"id": "clockworks~tiktok-scraper", "label": "TikTok Scraper", "unit": "video",
               "per_item": 0.0037, "start": 0.001, "default": 20,
               "page": "https://apify.com/clockworks/tiktok-scraper/pricing", "file": "social-tiktok.json"},
    "youtube": {"id": "streamers~youtube-scraper", "label": "YouTube Scraper", "unit": "video",
                "per_item": 0.004, "start": 0.0, "default": 20,
                "page": "https://apify.com/streamers/youtube-scraper/pricing", "file": "social-youtube.json"},
    "linkedin": {"id": "harvestapi~linkedin-company-posts", "label": "LinkedIn Company Posts Scraper (made by HarvestAPI, not Apify)",
                 "unit": "post", "per_item": 0.002, "start": 0.00005, "default": 20,
                 "page": "https://apify.com/harvestapi/linkedin-company-posts/pricing", "file": "social-linkedin.json"},
}
SOCIAL_KINDS = ("instagram", "facebook", "tiktok", "youtube", "linkedin")
APIFY_PLANS = "https://apify.com/pricing"

# DataForSEO Labs, read on https://dataforseo.com/pricing/dataforseo-labs/dataforseo-google-api on 2026-11-15:
# $0.012 per task plus $0.00012 per result row. Smallest top up $50, and a $1 trial credit for new accounts.
DFS_TASK, DFS_ROW = 0.012, 0.00012
COUNTRIES = {"US": 2840, "GB": 2826, "CA": 2124, "AU": 2036, "IE": 2372, "NZ": 2554, "IN": 2356, "ZA": 2710}

# Pages worth reading on a competitor's site, by words in the address or title. Higher is read first.
PAGE_WORDS = [
    (3, ("pricing", "price", "prices", "rates", "cost", "packages", "package", "plans", "membership", "fees", "menu")),
    (2, ("services", "service", "treatments", "offer", "offers", "specials", "deals", "book", "booking", "shop")),
    (1, ("guarantee", "warranty", "faq", "about", "why-us", "reviews", "testimonials", "areas")),
]
SKIP_PATH = re.compile(r"(^|/)(login|log-in|signin|sign-in|account|my-account|cart|checkout|basket|wp-admin|admin|members?|"
                       r"portal|register|signup|sign-up|password|careers|jobs|privacy|terms|cookie|blog|news|tag|category|"
                       r"author|feed)(/|$|\.|-)", re.I)
SKIP_EXT = re.compile(r"\.(pdf|jpe?g|png|gif|webp|svg|zip|mp4|mov|docx?|xlsx?)$", re.I)


def say(msg: str) -> None:
    print(msg, flush=True)


def ceiling_fc() -> int:
    try:
        value = int(float(market.read_keys().get("FIRECRAWL_MAX_CREDITS", "")))
    except ValueError:
        return FC_DEFAULT_CEILING
    return value if value > 0 else FC_DEFAULT_CEILING


def ceiling_apify() -> float:
    try:
        value = float(market.read_keys().get("APIFY_MAX_USD", ""))
    except ValueError:
        return APIFY_DEFAULT_CEILING
    return value if 0 < value < float("inf") else APIFY_DEFAULT_CEILING


NAMES = {"firecrawl": "Firecrawl", "apify": "Apify", "dataforseo": "DataForSEO"}


def dfs_ceiling() -> float:
    """The most this computer may spend at DataForSEO in a calendar month, from the owner's own line. 0 means not set."""
    try:
        value = float(market.read_keys().get("DATAFORSEO_MAX_USD", ""))
    except ValueError:
        return 0.0
    return value if 0 < value < float("inf") else 0.0


def dfs_ledger() -> Path:
    return market.CONFIG / "marketing" / "dataforseo-spend.json"


def dfs_spent_this_month() -> float:
    data = market.load_json(dfs_ledger(), {}) or {}
    return float(data.get(market.today()[:7], 0) or 0) if isinstance(data, dict) else 0.0


def dfs_record(cost: float) -> None:
    data = market.load_json(dfs_ledger(), {}) or {}
    data = data if isinstance(data, dict) else {}
    month = market.today()[:7]
    data[month] = round(float(data.get(month, 0) or 0) + cost, 4)
    market.save_json(dfs_ledger(), data)


def no_key(service: str) -> str:
    if service == "dataforseo":
        return ("I need your DataForSEO login and there is none yet. The steps are in references/dataforseo.md.\n"
                f"In short: open {market.KEYS_FILE} in a text editor and fill in DATAFORSEO_LOGIN= and DATAFORSEO_PASSWORD= with the "
                "API login and API password from https://app.dataforseo.com/api-access . Do not paste them into this chat. Then run this again.")
    name = "FIRECRAWL_API_KEY" if service == "firecrawl" else "APIFY_TOKEN"
    where = "https://www.firecrawl.dev/app/api-keys" if service == "firecrawl" else "https://console.apify.com/settings/integrations"
    return (f"I need your {NAMES[service]} key and there is none yet. The steps are in references/{service}.md.\n"
            f"In short: copy your key from {where}, then open {market.KEYS_FILE} in a text editor and paste it right after "
            f"{name}= on its own line. Do not paste it into this chat. Then run this again.")


# ---------------------------------------------------------------- one web client for both services

class ServiceError(RuntimeError):
    """A plain sentence for the person, plus the status the service answered with."""

    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


class Client:
    def __init__(self, service: str, token: str, pace: float = 0.0):
        self.service, self.token, self.pace, self.last = service, token, pace, 0.0
        self.base = {"firecrawl": FIRECRAWL, "dataforseo": DATAFORSEO}.get(service, APIFY)
        self.scheme = "Basic" if service == "dataforseo" else "Bearer"

    def call(self, method: str, path: str, query: dict | None = None, body=None, timeout: int = 120):
        url = self.base + path + ("?" + urllib.parse.urlencode(query) if query else "")
        data = json.dumps(body).encode("utf-8") if body is not None else None
        for attempt in range(3):
            wait = self.pace - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            req = urllib.request.Request(url, data=data, method=method)
            req.add_header("Authorization", f"{self.scheme} {self.token}")
            req.add_header("User-Agent", "claude-skill-marketing")
            if data is not None:
                req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return json.loads(r.read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as exc:
                text = exc.read().decode("utf-8", "replace")
                if exc.code == 429 and attempt < 2:
                    try:
                        pause = min(60, max(5, int(exc.headers.get("Retry-After") or 20)))
                    except ValueError:
                        pause = 20
                    say(f"{NAMES[self.service]} says to slow down. Waiting {pause} seconds, then trying again.")
                    time.sleep(pause)
                    continue
                raise ServiceError(plain_http_error(self.service, exc.code, text), exc.code) from None
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                reason = getattr(exc, "reason", exc)
                raise RuntimeError(f"Could not reach {NAMES[self.service]} ({reason}). Check your connection and try again.") from None
            except ValueError:
                raise RuntimeError(f"{NAMES[self.service]} sent back something I could not read. Try again in a few minutes.") from None
        raise RuntimeError(f"{NAMES[self.service]} kept saying to slow down. Wait a few minutes and run this again.")


def plain_http_error(service: str, status: int, body: str) -> str:
    low = body.lower()
    name = NAMES[service]
    if service == "dataforseo" and status == 401:
        return ("DataForSEO refused the login. The password it wants is the API password on https://app.dataforseo.com/api-access , "
                f"not your account password. Fix it in {market.KEYS_FILE} and run this again.")
    if status == 401:
        return f"{name} rejected the key. Copy it again into {market.KEYS_FILE} and run this again."
    if status == 402 or "insufficient" in low or ("limit" in low and status == 403):
        return f"{name} says this account is out of credit, or the plan does not allow this. Nothing else was started."
    if status == 404:
        return f"{name} cannot find that. If it is an Apify actor, it may have been renamed: look it up in the Apify Store and tell me."
    if status == 408:
        return f"{name} took too long on that page. Skipping it."
    if status >= 500:
        return f"{name} is having a problem on its side. Try again in a few minutes."
    return f"{name} refused the request (status {status})."


def token_for(service: str) -> str:
    keys = market.read_keys()
    if service == "dataforseo":
        login, password = keys.get("DATAFORSEO_LOGIN", ""), keys.get("DATAFORSEO_PASSWORD", "")
        if not login or not password or login.lower().startswith("your") or password.lower().startswith("your"):
            return ""
        return base64.b64encode(f"{login}:{password}".encode("utf-8")).decode("ascii")
    name = "FIRECRAWL_API_KEY" if service == "firecrawl" else "APIFY_TOKEN"
    value = keys.get(name, "")
    return "" if not value or value.lower().startswith("your") else value


# ---------------------------------------------------------------- check

def cmd_check(a) -> int:
    token = token_for(a.service)
    if not token:
        say(no_key(a.service))
        return 3
    try:
        if a.service == "dataforseo":
            login = market.read_keys().get("DATAFORSEO_LOGIN", "")
            try:
                res = Client("dataforseo", token).call("GET", "/appendix/user_data")
            except ServiceError as exc:
                market.record_check("dataforseo", "rejected" if exc.status == 401 else "", login)
                say(str(exc))
                return 1
            task = (res.get("tasks") or [{}])[0] if isinstance(res, dict) else {}
            if task.get("status_code") not in (20000, None) and res.get("status_code") != 20000:
                market.record_check("dataforseo", "", login)
                say(f"DataForSEO answered but said: {market.one_line(task.get('status_message'), 120)}")
                return 1
            money = (((task.get("result") or [{}])[0] or {}).get("money") or {})
            market.record_check("dataforseo", "works", login)
            bal = money.get("balance")
            say("DataForSEO login works. That check was free." + (f" Balance: ${bal:.2f}." if isinstance(bal, (int, float)) else ""))
            ceiling = dfs_ceiling()
            say(f"Your monthly ceiling here: ${ceiling:.2f}." if ceiling else
                "There is no DATAFORSEO_MAX_USD line in your key file yet, so nothing can be bought there. Add one yourself, such as DATAFORSEO_MAX_USD=3.")
            return 0
        if a.service == "apify":
            me = Client("apify", token).call("GET", "/users/me").get("data") or {}
            market.record_check("apify", "works", token)
            say(f"Apify token works. Plan: {(me.get('plan') or {}).get('id') or 'unknown'}. This spent nothing.")
            try:
                lim = Client("apify", token).call("GET", "/users/me/limits").get("data") or {}
                used = (lim.get("current") or {}).get("monthlyUsageUsd")
                most = (lim.get("limits") or {}).get("maxMonthlyUsageUsd")
                if isinstance(used, (int, float)) and isinstance(most, (int, float)):
                    say(f"Used this month: ${used:.2f} of a ${most:.2f} limit.")
            except RuntimeError:
                pass
            return 0
        res = Client("firecrawl", token).call("POST", "/scrape", body={"url": "https://example.com", "formats": ["markdown"]})
        ok = res.get("success") is not False and bool((res.get("data") or {}).get("markdown"))
        market.record_check("firecrawl", "works" if ok else "", token)
        say("Firecrawl key works: it read one test page, which used 1 credit." if ok else
            "Firecrawl answered but sent no page back. Try again in a minute.")
        return 0 if ok else 1
    except RuntimeError as exc:
        rejected = isinstance(exc, ServiceError) and exc.status == 401
        market.record_check(a.service, "rejected" if rejected else "", token)
        say(str(exc))
        return 1


# ---------------------------------------------------------------- Firecrawl: search

def cmd_search(a) -> int:
    queries = [q.strip()[:200] for q in a.query or [] if q.strip()]
    if not queries:
        say("Give me at least one --query.")
        return 2
    limit = max(1, min(a.limit, 20))
    est = len(queries) * FC_SEARCH_PER_10 * math.ceil(limit / 10)
    ceiling = ceiling_fc()
    say(f"Firecrawl search: {len(queries)} searches, up to {limit} results each = about {est} credits "
        f"(2 credits per 10 results). Your ceiling for one run is {ceiling} credits; only you change it (FIRECRAWL_MAX_CREDITS).")
    say("Firecrawl's free plan has 1,000 credits a month and no card. Prices: https://www.firecrawl.dev/pricing")
    if est > ceiling:
        say(ceiling_refusal_fc(ceiling))
        return 4
    if not a.confirm:
        say("Not started. Show this to the person. If they say yes, run the same command with --confirm.")
        return 4
    token = token_for("firecrawl")
    if not token:
        say(no_key("firecrawl"))
        return 3
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    client = Client("firecrawl", token, pace=a.pace)
    out, used = [], 0
    for q in queries:
        try:
            res = client.call("POST", "/search", body={"query": q, "limit": limit, "sources": [{"type": "web"}]})
        except RuntimeError as exc:
            say(f"Search \"{q}\": {exc}")
            continue
        used += int(res.get("creditsUsed") or FC_SEARCH_PER_10 * math.ceil(limit / 10))
        web = ((res.get("data") or {}).get("web") or []) if isinstance(res.get("data"), dict) else (res.get("data") or [])
        for r in web:
            if isinstance(r, dict) and market.safe_url(r.get("url")):
                out.append({"query": q, "title": market.one_line(r.get("title"), 200), "url": r["url"],
                            "description": market.one_line(r.get("description"), 400)})
    dest = root / "brain" / "market" / f"search-{market.today()}.json"
    market.save_json(dest, out)
    market.log_run(root, {"service": "firecrawl", "kind": "search", "queries": len(queries), "estimate": est, "used": used})
    say(f"Saved {len(out)} results to {dest}. Credits used: {used}.")
    return 0


def ceiling_refusal_fc(ceiling: int) -> str:
    return (f"This is over your ceiling of {ceiling} Firecrawl credits for one run, so I did not start it. "
            f"Only you can raise it: open {market.KEYS_FILE} in a text editor and add or change one line, such as FIRECRAWL_MAX_CREDITS=300. "
            "Or run fewer competitors or fewer pages at a time.")


# ---------------------------------------------------------------- Firecrawl: read a site

def score_page(url: str, title: str = "") -> int:
    path = urllib.parse.urlsplit(url).path.lower()
    words = re.split(r"[^a-z0-9]+", path + " " + (title or "").lower())
    best = 0
    for points, keys in PAGE_WORDS:
        if any(k in words or k in path for k in keys):
            best = max(best, points)
    return best


def pick_pages(home: str, links: list, most: int) -> list:
    """The home page, then the most useful pages on the same site. Never a login, cart, blog post or file."""
    host = (urllib.parse.urlsplit(home).hostname or "").lower().removeprefix("www.")
    chosen, seen = [home], {home.rstrip("/")}
    scored = []
    for item in links:
        url = item.get("url") if isinstance(item, dict) else item
        title = item.get("title", "") if isinstance(item, dict) else ""
        if not market.safe_url(url):
            continue
        parts = urllib.parse.urlsplit(url)
        if (parts.hostname or "").lower().removeprefix("www.") != host or SKIP_PATH.search(parts.path) or SKIP_EXT.search(parts.path):
            continue
        key = url.split("#")[0].rstrip("/")
        if key in seen:
            continue
        seen.add(key)
        s = score_page(url, title)
        if s:
            scored.append((-s, len(parts.path), url))
    for _, _, url in sorted(scored)[: max(0, most - 1)]:
        chosen.append(url)
    return chosen


def page_name(url: str) -> str:
    path = urllib.parse.urlsplit(url).path.strip("/")
    return (re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")[:60] or "home")


def cmd_site(a) -> int:
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    targets = []
    if a.slug == "you":
        if not market.safe_url(a.url):
            say("For your own site, add --url with the full address, starting with https://")
            return 2
        rival = market.competitor_at(root, a.url)
        if rival:
            say(f"Stopped: that address is the website of {rival}, a competitor, not yours. A competitor's site is read only "
                "after the owner said yes to the list and market.py confirm --yes has run; then use --slug <their short name>.")
            return 2
        targets = [{"slug": "you", "name": "Your business", "site": a.url}]
    else:
        comps = market.chosen(root, a.slug, a.all)
        if comps is None:
            return 2
        targets = [c for c in comps if market.safe_url(c.get("site"))]
        skipped = [c["name"] for c in comps if not market.safe_url(c.get("site"))]
        if skipped:
            say("No website on file, so nothing to read for: " + ", ".join(skipped))
    if not targets:
        say("There is no site to read.")
        return 2
    if len(targets) > MOST_COMPETITORS and not a.allow_larger:
        say(f"That is {len(targets)} sites. The most in one run is {MOST_COMPETITORS} unless the person says yes; then add --allow-larger.")
        return 4
    pages = max(1, min(a.pages, 10))
    est = len(targets) * (FC_MAP + pages * FC_SCRAPE)
    ceiling = ceiling_fc()
    say(f"Firecrawl: {len(targets)} sites, a site map of each (1 credit) and up to {pages} pages each (1 credit a page) "
        f"= at most {est} credits. Your ceiling for one run is {ceiling} credits; only you change it (FIRECRAWL_MAX_CREDITS).")
    say("Firecrawl's free plan has 1,000 credits a month and no card. Prices: https://www.firecrawl.dev/pricing")
    if est > ceiling:
        say(ceiling_refusal_fc(ceiling))
        return 4
    if not a.confirm:
        say("Not started. Show this to the person. If they say yes, run the same command with --confirm.")
        return 4
    token = token_for("firecrawl")
    if not token:
        say(no_key("firecrawl"))
        return 3
    client = Client("firecrawl", token, pace=a.pace)
    used, day = 0, market.today()
    for t in targets:
        folder = market.sources_dir(root, t["slug"], day) / "pages"
        folder.mkdir(parents=True, exist_ok=True)
        links = []
        try:
            res = client.call("POST", "/map", body={"url": t["site"], "limit": 200})
            used += FC_MAP
            links = res.get("links") or []
        except RuntimeError as exc:
            say(f"{t['name']}: could not map the site ({exc}). Reading the home page and its links instead.")
        wanted = pick_pages(t["site"], links, pages)
        read, social, profiles = 0, set(), {}
        i = 0
        while i < len(wanted) and read < pages:
            url = wanted[i]
            i += 1
            if used + FC_SCRAPE > ceiling:
                say(f"Stopped at the ceiling of {ceiling} credits. The rest were not read.")
                break
            body = {"url": url, "formats": ["markdown", "links"] if url == t["site"] else ["markdown"], "onlyMainContent": url != t["site"]}
            try:
                res = client.call("POST", "/scrape", body=body)
            except RuntimeError as exc:
                say(f"{t['name']}: skipped {url} ({exc})")
                continue
            used += FC_SCRAPE
            data = res.get("data") or {}
            meta = data.get("metadata") or {}
            status = meta.get("statusCode")
            text = data.get("markdown") or ""
            if isinstance(status, int) and status >= 400 or not text.strip():
                say(f"{t['name']}: {url} came back empty or with an error, so it was not saved.")
                continue
            if url == t["site"]:
                for link in data.get("links") or []:
                    if market.safe_url(link) and re.search(r"(^|\.)facebook\.com/", link, re.I) and "sharer" not in link:
                        social.add(link.split("?")[0])
                profiles = market.social_of(data.get("links") or [])
                if not links:
                    wanted += [u for u in pick_pages(t["site"], data.get("links") or [], pages) if u not in wanted]
            market.save_page(folder, url, meta.get("title") or "", text, "Firecrawl")
            read += 1
        if social and t["slug"] != "you":
            market.note_facebook(root, t["slug"], sorted(social)[0])
        if profiles and t["slug"] != "you":
            market.note_social(root, t["slug"], profiles)
        say(f"{t['name']}: read {read} pages into {folder}." + (f" Social profiles found: {', '.join(sorted(profiles))}." if profiles else ""))
    market.log_run(root, {"service": "firecrawl", "kind": "site", "sites": len(targets), "estimate": est, "used": used})
    say(f"Done. Credits used: about {used}.")
    return 0


# ---------------------------------------------------------------- Apify: ads and reviews

def apify_input(kind: str, comp: dict, per: int, country: str) -> dict | None:
    if kind == "meta":
        page = comp.get("facebook_page")
        if market.safe_url(page) and re.search(r"(^|\.)facebook\.com/", page, re.I):
            url = page
        else:
            url = "https://www.facebook.com/ads/library/?" + urllib.parse.urlencode({
                "active_status": "all", "ad_type": "all", "country": country, "q": comp["name"],
                "search_type": "keyword_unordered", "media_type": "all"})
        # Every paid extra stays off. resultsLimit is per start URL; empty would mean every ad there is.
        return {"startUrls": [{"url": url}], "resultsLimit": per, "isDetailsPerAd": False, "onlyTotal": False,
                "includeAboutPage": False, "enrichWithEcommerceData": False}
    if kind == "google":
        host = market.domain_of(comp.get("site"))
        if not host:
            return None
        # Video download is a paid extra and stays off. resultsLimit empty would mean unlimited.
        return {"domains": [host], "resultsLimit": per, "region": country, "shouldDownloadAssets": False,
                "shouldDownloadPreviews": False, "ocr": False}
    if kind == "reviews":
        where = " ".join(x for x in (comp["name"], comp.get("town") or "") if x)
        url = "https://www.google.com/maps/search/" + urllib.parse.quote(where)
        # maxReviews defaults to ten million on this actor, so it is always set. Reviewer names and links stay off.
        return {"startUrls": [{"url": url}], "maxReviews": per, "reviewsSort": "newest", "personalData": False, "language": "en"}
    profile = ((comp.get("social") or {}) if isinstance(comp.get("social"), dict) else {}).get(kind)
    if kind == "facebook" and not profile:
        profile = comp.get("facebook_page")
    if kind in SOCIAL_KINDS and not (market.safe_url(profile) and re.search(market.SOCIAL_HOSTS[kind], profile, re.I)):
        return None
    if kind == "instagram":
        # One profile, its newest posts. Comments, stories and the date filter are extras and stay off.
        return {"directUrls": [profile], "resultsType": "posts", "resultsLimit": per, "addParentData": False}
    if kind == "facebook":
        # The date filter is a paid add-on, so it is never set.
        return {"startUrls": [{"url": profile}], "resultsLimit": per}
    if kind == "tiktok":
        handle = profile.rstrip("/").split("/@")[-1].split("/")[0]
        # Every paid add-on (comments, downloads, transcripts, sorting, filters) stays off.
        return {"profiles": [handle], "resultsPerPage": per, "shouldDownloadVideos": False, "shouldDownloadCovers": False,
                "shouldDownloadSubtitles": False, "shouldDownloadSlideshowImages": False}
    if kind == "youtube":
        # Shorts, streams and subtitles are extras and stay off.
        return {"startUrls": [{"url": profile}], "maxResults": per, "maxResultsShorts": 0, "maxResultStreams": 0,
                "downloadSubtitles": False}
    if kind == "linkedin":
        # Reactions and comments are charged as extra results, so they stay off. maxPosts 0 would mean every post.
        return {"targetUrls": [profile], "maxPosts": per, "scrapeReactions": False, "scrapeComments": False}
    return None


def run_cap(est: float) -> float:
    """A little room above the estimate, rounded up to the cent, so a small overrun stops the run."""
    return max(0.02, math.ceil(est * 120) / 100)


def wait_for(client: Client, run: dict, minutes: float) -> dict:
    deadline = time.time() + minutes * 60
    while run.get("status") not in TERMINAL:
        left = deadline - time.time()
        if left <= 0:
            say(f"This run passed the {minutes:g} minute limit, so I am stopping it to stop the spend.")
            try:
                run = client.call("POST", f"/actor-runs/{run['id']}/abort", body={})["data"]
            except RuntimeError as exc:
                say(f"I could not stop it: {exc} Stop it by hand at https://console.apify.com/actors/runs")
            return run
        wait = int(min(30, max(1, left)))
        run = client.call("GET", f"/actor-runs/{run['id']}", {"waitForFinish": wait}, timeout=wait + 60)["data"]
    return run


MIN_RUN_CAP = 0.50  # Apify will not start some actors with a smaller charge limit; maxItems still bounds what is charged


def cmd_apify(a) -> int:
    kinds = list(SOCIAL_KINDS) if a.kind == "social" else [a.kind]
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    comps = market.chosen(root, a.slug, a.all)
    if comps is None:
        return 2
    if len(comps) > MOST_COMPETITORS and not a.allow_larger:
        say(f"That is {len(comps)} competitors. The most in one run is {MOST_COMPETITORS} unless the person says yes; then add --allow-larger.")
        return 4
    per = a.per if a.per else ACTORS[kinds[0]]["default"]
    if per < 1:
        say("The number per competitor has to be at least 1.")
        return 2
    if per > 100 and not a.allow_larger:
        say(f"{per} per competitor is more than the 100 allowed without the person's yes. If they say yes, add --allow-larger.")
        return 4
    country = (a.country or "US").upper()[:2]
    plan, missing = [], []
    for kind in kinds:
        actor = ACTORS[kind]
        for c in comps:
            run_input = apify_input(kind, c, per, country)
            if run_input is None:
                if kind == "google":
                    say(f"{c['name']}: no website on file, so no Google ads search for them.")
                elif kind in SOCIAL_KINDS:
                    missing.append(f"{c['name']} ({kind})")
                continue
            est = per * actor["per_item"] + actor["start"]
            plan.append((c, kind, run_input, est, run_cap(est)))
    if missing and a.kind != "social":
        say("No profile link on file, so nothing to pull for: " + ", ".join(missing) + ". Add the link to their entry in found.json, "
            "run market.py confirm, show the list and wait for a yes, or read their site first with fetch.py site.")
    elif missing:
        say(f"Not linked from their sites, so skipped: {len(missing)} profiles ({', '.join(missing[:12])}{' ...' if len(missing) > 12 else ''}).")
    if not plan:
        say("There is nothing to run.")
        return 2
    total_est = sum(p[3] for p in plan)
    total_cap = sum(p[4] for p in plan)
    ceiling = ceiling_apify()
    for kind in kinds:
        rows = [p for p in plan if p[1] == kind]
        if rows:
            actor = ACTORS[kind]
            say(f"Actor: {actor['label']} ({actor['id'].replace('~', '/')}): {len(rows)} competitors x up to {per} {actor['unit']}s = "
                f"about ${sum(p[3] for p in rows):.2f} (${actor['per_item'] * 1000:.2f} per 1,000 at Apify's free plan rates). Prices: {actor['page']}")
    say(f"Estimate in all: about ${total_est:.2f}. Every paid extra is switched off.")
    say(f"Cap: each run stops at {per} results; all of them together at most ${total_cap:.2f}. Apify needs a charge limit of at least "
        f"${MIN_RUN_CAP:.2f} on some runs, so that is what is sent, but the result limit stops each run first and only results are charged.")
    say(f"Your ceiling for one run is ${ceiling:.2f}. Only you change it, in your key file (APIFY_MAX_USD).")
    say("Apify's free plan includes $5 of use a month with no card. When it runs out, runs are blocked until the next month. "
        f"Plans: {APIFY_PLANS}")
    if total_cap > ceiling:
        say(f"This is over your spending ceiling of ${ceiling:.2f} for one run, so I did not start it. No setting I can pass goes past it. "
            f"Only you can raise it: open {market.KEYS_FILE} in a text editor and add or change one line, such as APIFY_MAX_USD=20. "
            "Or run fewer competitors, or fewer per competitor.")
        return 4
    if not a.confirm:
        say("Not started. Show this to the person. If they say yes, run the same command with --confirm.")
        return 4
    token = token_for("apify")
    if not token:
        say(no_key("apify"))
        return 3
    client = Client("apify", token)
    spent_total, day, failures = 0.0, market.today(), 0
    for c, kind, run_input, est, cap in plan:
        actor = ACTORS[kind]
        query = {"maxItems": per, "maxTotalChargeUsd": f"{max(cap, MIN_RUN_CAP):.2f}", "timeout": int(a.wait_minutes * 60)}
        try:
            run = client.call("POST", f"/actors/{actor['id']}/runs", query, run_input)["data"]
            run = wait_for(client, run, a.wait_minutes)
            items = []
            if run.get("defaultDatasetId"):
                items = client.call("GET", f"/datasets/{run['defaultDatasetId']}/items",
                                    {"format": "json", "clean": "true", "limit": per + 5}, timeout=180)
        except RuntimeError as exc:
            say(f"{c['name']} ({kind}): {exc}")
            failures += 1
            continue
        items = items if isinstance(items, list) else []
        if kind == "reviews":
            for it in items:  # names, photos and profile links are not needed to read what customers say
                for k in ("name", "reviewerId", "reviewerUrl", "reviewerPhotoUrl", "reviewUrl", "reviewerNumberOfReviews", "isLocalGuide"):
                    it.pop(k, None)
        dest = market.sources_dir(root, c["slug"], day) / actor["file"]
        market.save_json(dest, {"actor": actor["id"], "input": run_input, "date": day, "status": run.get("status"),
                                "charged_usd": run.get("usageTotalUsd"), "items": items[: per + 5]})
        spent = run.get("usageTotalUsd")
        if isinstance(spent, (int, float)):
            spent_total += spent
        say(f"{c['name']}: {len(items)} {actor['unit']}s saved ({kind}, {run.get('status')}).")
    market.log_run(root, {"service": "apify", "kind": a.kind, "runs": len(plan), "estimate": round(total_est, 4),
                          "charged_usd": round(spent_total, 4)})
    say(f"Done. Charged in total: about ${spent_total:.2f}." + (" Some competitors failed; see above." if failures else ""))
    return 0 if failures < len(plan) else 1


# ---------------------------------------------------------------- DataForSEO: search traffic per page, and more rivals

def dfs_gate(est: float, confirm: bool) -> str:
    """'' when this may run, else the reason it may not. Nothing is bought without the owner's own monthly line."""
    ceiling = dfs_ceiling()
    spent = dfs_spent_this_month()
    say(f"Estimate: about ${est:.3f} at DataForSEO's rates ($0.012 a request plus $0.00012 a row). "
        f"Spent from this computer so far this month: ${spent:.3f}. Prices: https://dataforseo.com/pricing/dataforseo-labs/dataforseo-google-api")
    if not ceiling:
        return (f"There is no DATAFORSEO_MAX_USD line in your key file, so nothing was bought. Only you add it: open {market.KEYS_FILE} "
                "in a text editor and add one line, such as DATAFORSEO_MAX_USD=3. It is the most this computer may spend there in a month.")
    say(f"Your monthly ceiling there is ${ceiling:.2f}. Only you change it (DATAFORSEO_MAX_USD).")
    if spent + est > ceiling:
        return f"This would go past your monthly ceiling of ${ceiling:.2f}, so I did not start it. Only you can raise it, in your key file."
    if not confirm:
        return "Not started. Show this to the person. If they say yes, run the same command with --confirm."
    return ""


def dfs_post(client: Client, route: str, task: dict) -> tuple:
    res = client.call("POST", route, body=[task])
    t = (res.get("tasks") or [{}])[0] if isinstance(res, dict) else {}
    cost = float(t.get("cost") or 0)
    if t.get("status_code") != 20000:
        raise RuntimeError(f"DataForSEO could not do this one: {market.one_line(t.get('status_message'), 160)}")
    return ((t.get("result") or [{}])[0] or {}), cost


def cmd_traffic(a) -> int:
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    comps = market.chosen(root, a.slug, a.all)
    if comps is None:
        return 2
    comps = [c for c in comps if market.domain_of(c.get("site"))]
    if not comps:
        say("No competitor on the list has a website on file, so there is nothing to look up.")
        return 2
    if len(comps) > MOST_COMPETITORS and not a.allow_larger:
        say(f"That is {len(comps)} competitors. The most in one run is {MOST_COMPETITORS} unless the person says yes; then add --allow-larger.")
        return 4
    rows = max(1, min(a.pages, 100))
    code = COUNTRIES.get((a.country or "US").upper())
    if not code:
        say(f"I only know these countries: {', '.join(sorted(COUNTRIES))}.")
        return 2
    est = len(comps) * (DFS_TASK + rows * DFS_ROW)
    say(f"DataForSEO: the top {rows} pages of {len(comps)} competitor sites by estimated monthly visits from Google, in {a.country.upper()}.")
    why = dfs_gate(est, a.confirm)
    if why:
        say(why)
        return 4
    token = token_for("dataforseo")
    if not token:
        say(no_key("dataforseo"))
        return 3
    client, day, spent, failures = Client("dataforseo", token), market.today(), 0.0, 0
    for c in comps:
        task = {"target": market.domain_of(c["site"]), "location_code": code, "language_code": "en", "limit": rows,
                "item_types": ["organic", "paid"], "order_by": ["metrics.organic.etv,desc"]}
        try:
            result, cost = dfs_post(client, "/dataforseo_labs/google/relevant_pages/live", task)
        except RuntimeError as exc:
            say(f"{c['name']}: {exc}")
            failures += 1
            continue
        spent += cost
        dfs_record(cost)
        items = [i for i in result.get("items") or [] if isinstance(i, dict)][:rows]
        market.save_json(market.sources_dir(root, c["slug"], day) / "traffic.json",
                         {"service": "dataforseo relevant_pages", "input": task, "date": day, "charged_usd": cost, "items": items})
        say(f"{c['name']}: {len(items)} pages with traffic estimates saved.")
    market.log_run(root, {"service": "dataforseo", "kind": "traffic", "competitors": len(comps), "estimate": round(est, 4), "charged_usd": round(spent, 4)})
    say(f"Done. Charged: about ${spent:.3f}." + (" Some failed; see above." if failures else ""))
    return 0 if failures < len(comps) else 1


def cmd_rivals(a) -> int:
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    target = market.domain_of(a.url)
    if not target:
        say("Give --url your own website, starting with https://")
        return 2
    rival = market.competitor_at(root, a.url)
    if rival:
        say(f"Stopped: that is the website of {rival}, a competitor. Give your own website here.")
        return 2
    code = COUNTRIES.get((a.country or "US").upper())
    if not code:
        say(f"I only know these countries: {', '.join(sorted(COUNTRIES))}.")
        return 2
    limit = max(1, min(a.limit, 50))
    est = DFS_TASK + limit * DFS_ROW
    say(f"DataForSEO: up to {limit} other websites that show up on Google for the same searches as {target}, in {a.country.upper()}.")
    why = dfs_gate(est, a.confirm)
    if why:
        say(why)
        return 4
    token = token_for("dataforseo")
    if not token:
        say(no_key("dataforseo"))
        return 3
    task = {"target": target, "location_code": code, "language_code": "en", "limit": limit, "exclude_top_domains": True,
            "item_types": ["organic", "paid"]}
    try:
        result, cost = dfs_post(Client("dataforseo", token), "/dataforseo_labs/google/competitors_domain/live", task)
    except RuntimeError as exc:
        say(str(exc))
        return 1
    dfs_record(cost)
    out = []
    for it in result.get("items") or []:
        if not isinstance(it, dict) or not it.get("domain") or it.get("domain") == target:
            continue
        host = str(it["domain"]).lower()
        if market.is_listing(host):
            continue
        org = ((it.get("metrics") or {}).get("organic") or {}) if isinstance(it.get("metrics"), dict) else {}
        out.append({"domain": host, "shared_searches": market.num(it.get("intersections")), "est_visits_a_month": round(float(org.get("etv") or 0))})
    dest = market.market_dir(root) / f"rivals-{market.today()}.json"
    market.save_json(dest, out)
    market.log_run(root, {"service": "dataforseo", "kind": "rivals", "estimate": round(est, 4), "charged_usd": round(cost, 4)})
    say(f"Saved {len(out)} websites to {dest}. Charged: about ${cost:.3f}. Listing sites were left out. Check each one is a real business "
        "that sells what you sell before adding it to found.json with where_found \"search: sites ranking for your searches\".")
    for r in out[:20]:
        say(f"  {r['domain']}: {r['shared_searches']} shared searches, about {r['est_visits_a_month']} visits a month")
    return 0


def main() -> int:
    if market.refuse_key_args(sys.argv[1:]):  # before any network call: a key on the command line is never used or sent
        say(market.KEY_REFUSAL)
        return 2
    ap = market.QuietParser(description="Firecrawl and Apify behind an estimate and a cap.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("service", choices=["firecrawl", "apify", "dataforseo"])
    p = sub.add_parser("search")
    p.add_argument("--query", action="append")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--pace", type=float, default=6.5, help="seconds between calls; the free plan allows 10 a minute")
    p = sub.add_parser("site")
    p.add_argument("--slug")
    p.add_argument("--all", action="store_true")
    p.add_argument("--url")
    p.add_argument("--pages", type=int, default=5)
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--allow-larger", action="store_true")
    p.add_argument("--pace", type=float, default=6.5)
    p = sub.add_parser("apify")
    p.add_argument("--kind", choices=sorted(ACTORS) + ["social"], required=True)
    p.add_argument("--slug")
    p.add_argument("--all", action="store_true")
    p.add_argument("--per", type=int)
    p.add_argument("--country", default="US")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--allow-larger", action="store_true")
    p.add_argument("--wait-minutes", type=float, default=15)
    p = sub.add_parser("traffic")
    p.add_argument("--slug")
    p.add_argument("--all", action="store_true")
    p.add_argument("--pages", type=int, default=20)
    p.add_argument("--country", default="US")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--allow-larger", action="store_true")
    p = sub.add_parser("rivals")
    p.add_argument("--url", required=True)
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--country", default="US")
    p.add_argument("--confirm", action="store_true")
    a = ap.parse_args()
    if a.cmd in ("site", "apify", "traffic") and not getattr(a, "slug", None) and not getattr(a, "all", False):
        say("Say which competitor with --slug, or --all.")
        return 2
    try:
        if a.cmd == "check":
            return cmd_check(a)
        if a.cmd == "search":
            return cmd_search(a)
        if a.cmd == "site":
            return cmd_site(a)
        if a.cmd == "traffic":
            return cmd_traffic(a)
        if a.cmd == "rivals":
            return cmd_rivals(a)
        return cmd_apify(a)
    except KeyboardInterrupt:
        say("Stopped. If an Apify run had started, check https://console.apify.com/actors/runs")
        return 1
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong ({type(exc).__name__}). Nothing else was started. Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
