#!/usr/bin/env python3
"""funnel.py: read the funnel behind a website, free, and line yours up against your competitors'.

Run it as: python -I <scripts>/funnel.py ... from the folder Claude Code was opened in, never from the scripts folder.

    python funnel.py read --you --url https://yoursite.example [--pages 6]     your own site, and what type of business it is
    python funnel.py read --slug <slug> | --all [--pages 6]                    competitors on the confirmed list
    python funnel.py read --slug <slug> --from-pages                           a site that turned the reader away, from the pages
                                                                               Claude saved with its own web fetch
    python funnel.py read --you --from-pages                                   the same for your own site (brain/marketing/you/pages/)
    python funnel.py type [--set local|online|ecommerce|software|b2b]          show or correct the type of business
    python funnel.py board                                                     compare, rank the gaps, write the files

A funnel here is the path from a stranger to a customer, as far as anyone outside can see it:
  land       the page people arrive on: the offer, the main button, the prices, the proof
  capture    how a visitor is kept: the main action for this type of business (book, call or quote for a local service; an email
             sign up for an online or content business; checkout for a shop; a free trial or demo for software)
  follow up  how they are brought back: an ad pixel (for showing them ads again), an email tool, a chat box

The type of business decides what counts. It is worked out in code from the owner's own pages and saved in
brain/marketing/business-type.json; the owner can correct it with type --set. No finding tells an online business it lacks
booking, and nothing tells a business that sells nothing to collect Google reviews.

It reads the home page, the pages a competitor's Meta ads send people to (when their ads were pulled), and up to a few more
pages the home page links to that look like offers, prices, booking or contact. The same page at two addresses (/x and
/x.html, / and /index.html, or a page's own canonical address) is read and counted once. It follows redirects within the
same site, including 308, and reports the real number of pages read. Public pages only: it says who it is, sends no cookies
or logins, skips logins, carts and checkouts, honours robots.txt, and waits between pages. A site that turns it away is
reported plainly as Could Not Read and never counted; Claude can then read it with its own web fetch and run --from-pages,
where anything only the page code shows is marked Not Checked. Nothing is rated without a check.

Writes brain/market/<slug>/funnel.json and funnel.md for each competitor, brain/marketing/you/funnel.json for the owner, and
brain/marketing/funnels.json and funnels.md for the comparison, where each finding has an id like F01 that the plan cites.
Standard library only. It never sends, posts or buys anything.
"""
from __future__ import annotations

import html
import ipaddress
import json
import math
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
import market  # noqa: E402
from words import plural, has_have, clean_item, clean_list, decode, fix_text, for_claude  # noqa: E402

AGENT = "Mozilla/5.0 (compatible; claude-skill-marketing; reads public pages)"
MOST_BYTES = 2_000_000
PACE = float(os.environ.get("FUNNEL_PACE", "1.0"))
SKIP_PATH = re.compile(r"/(login|log-in|signin|sign-in|account|my-account|cart|checkout|basket|wp-admin|admin)(/|$|\?)", re.I)
WANT_LINK = re.compile(r"pric|offer|special|deal|book|appointment|schedule|reserve|contact|quote|estimate|consult|free|trial|demo|"
                       r"membership|join|start|subscribe|newsletter|signup|sign-up|new-patient|first-visit|intro|package|plans|shop|"
                       r"get-started|landing|/lp", re.I)

# Things in a page's own code. Each is (label, pattern).
BOOKING = [("Calendly", r"calendly\.com"), ("Acuity", r"acuityscheduling\.com|squarespacescheduling"), ("Mindbody", r"mindbodyonline|healcode"),
           ("Vagaro", r"vagaro\.com"), ("Zocdoc", r"zocdoc\.com"), ("Square Appointments", r"squareup\.com/appointments|square\.site/book"),
           ("Jane", r"janeapp\.com"), ("Booksy", r"booksy\.com"), ("Fresha", r"fresha\.com"), ("GlossGenius", r"glossgenius"),
           ("SimplePractice", r"simplepractice\.com"), ("Setmore", r"setmore\.com"), ("HubSpot meetings", r"meetings\.hubspot\.com"),
           ("TidyCal", r"tidycal\.com"), ("Cal.com", r"cal\.com/"), ("Housecall Pro", r"housecallpro"), ("Jobber", r"getjobber|clienthub"),
           ("OpenTable", r"opentable\.com"), ("Resy", r"resy\.com"), ("Booking form", r"\bbook (now|online|an appointment|a call|a consult)")]
# A button whose own words ask for an appointment counts as booking even when no booking tool shows in the code.
BOOK_BUTTON = re.compile(r"(?i)\b(request|schedule|make|book) (an |your |a )?(appointment|visit|consultation|consult|exam|session|class|tour)\b")
PIXELS = [("Meta pixel", r"connect\.facebook\.net|fbq\("), ("Google tag", r"googletagmanager\.com|gtag\(|google-analytics\.com"),
          ("TikTok pixel", r"analytics\.tiktok\.com|ttq\.load"), ("LinkedIn tag", r"snap\.licdn\.com|_linkedin_partner_id"),
          ("Pinterest tag", r"pintrk\(|s\.pinimg\.com/ct"), ("Microsoft Ads tag", r"bat\.bing\.com"), ("Snap pixel", r"sc-static\.net/scevent")]
EMAIL_TOOLS = [("Klaviyo", r"klaviyo"), ("Mailchimp", r"chimpstatic|list-manage\.com|mailchimp"), ("Kit", r"convertkit|kit\.com/|ck\.page"),
               ("HubSpot", r"hsforms|js\.hs-scripts|hubspot"), ("ActiveCampaign", r"activehosted|activecampaign"),
               ("Constant Contact", r"constantcontact|ctctcdn"), ("beehiiv", r"beehiiv"), ("Flodesk", r"flodesk"),
               ("Omnisend", r"omnisend"), ("MailerLite", r"mailerlite"), ("Brevo", r"sibforms|brevo|sendinblue"), ("Substack", r"substack")]
CHAT = [("Intercom", r"intercom"), ("Drift", r"drift\.com|js\.driftt"), ("Tidio", r"tidio"), ("Podium", r"podium"),
        ("LiveChat", r"livechatinc"), ("Crisp", r"crisp\.chat"), ("Tawk", r"tawk\.to"), ("Zendesk chat", r"zdassets|zopim"),
        ("Birdeye", r"birdeye"), ("Facebook Messenger chat", r"customerchat")]
SHOPS = [("Shopify", r"cdn\.shopify\.com|myshopify"), ("WooCommerce", r"woocommerce"), ("Square Online", r"square\.site"),
         ("Squarespace Commerce", r"squarespace-commerce"), ("BigCommerce", r"bigcommerce"), ("Add to cart button", r"add to (cart|bag|basket)")]
PROOF = [("Reviews widget", r"trustpilot|elfsight|reviews\.io|yotpo|judge\.me|birdeye|podium|nicejob|grade\.us|embedsocial"),
         ("Testimonials", r"testimonial|what (our|my) (clients|customers|patients|members|readers|students|users) say|\breviews\b"),
         ("Star rating", r"(4\.\d|5\.0)\s?(stars?|out of 5)|" + chr(0x2605))]
LEAD_MAGNET = re.compile(r"free (guide|checklist|ebook|e-book|download|report|quiz|assessment|class|workshop|webinar|template|"
                         r"consultation|consult|call|session|trial|estimate|quote|evaluation|audit|first (visit|class|session))|"
                         r"\b(download|get) (the|your|our) (free )?(guide|checklist|ebook|report|template)|take (the|our) quiz", re.I)
OFFER = re.compile(r"(\d{1,2}\s?% off|\$\d+ off|first (visit|class|session|month|appointment|treatment)\b[^.]{0,40}|"
                   r"new (patient|client|member|customer) (special|offer|deal)|intro(ductory)? (offer|special|price|rate)|"
                   r"free (trial|consultation|consult|first|shipping|estimate|quote|class|session|exam)|"
                   r"money.back guarantee|satisfaction guarantee|no contract|cancel any ?time|limited time|book (today|now) and)", re.I)
TRIAL = re.compile(r"(?i)\b(free trial|start (your )?free|try (it )?(for )?free|sign up (for )?free|get started (for )?free|"
                   r"(book|request|get|schedule) a (live )?demo|start (a|your) trial)\b")
SUBSCRIBE = re.compile(r"(?i)\b(subscribe|newsletter|join (our|the|my) (list|newsletter|community)|sign up for (our|my|the) "
                       r"(emails?|newsletter|list)|get (the|our|my) (emails?|newsletter))\b")
PHONE_TEXT = re.compile(r"(\+?1[\s.]?)?\(?\b\d{3}\)?[\s.]\d{3}[\s.]\d{4}\b")
SIGNALS = ["email_capture", "lead_magnet", "offer", "booking", "trial_demo", "form", "phone_link", "meta_pixel", "google_tag",
           "other_pixel", "email_tool", "chat", "proof", "prices", "checkout"]
NAMES = {"email_capture": "an email sign up", "lead_magnet": "a free download or free first step", "offer": "a clear offer",
         "booking": "online booking", "trial_demo": "a free trial or demo", "form": "a quote or contact form",
         "phone_link": "a tap to call link", "meta_pixel": "a Meta pixel (so they can show their ads again to people who visited)",
         "google_tag": "a Google tag (so they can measure visits and show Google ads to past visitors)",
         "other_pixel": "another ad pixel (TikTok, LinkedIn, Pinterest or Microsoft)", "email_tool": "an email marketing tool",
         "chat": "a chat box", "proof": "reviews or testimonials on the page", "prices": "published prices", "checkout": "an online shop checkout"}
SHORT = {"email_capture": "Email sign up", "lead_magnet": "Free download", "offer": "Clear offer", "booking": "Online booking",
         "trial_demo": "Free trial or demo", "form": "Quote or contact form", "phone_link": "Tap to call", "meta_pixel": "Meta pixel",
         "google_tag": "Google tag", "other_pixel": "Other ad pixel", "email_tool": "Email tool", "chat": "Chat box",
         "proof": "Reviews or testimonials", "prices": "Published prices", "checkout": "Shop checkout"}
STAGE_OF = {"offer": "land", "proof": "land", "prices": "land", "email_capture": "capture", "lead_magnet": "capture", "booking": "capture",
            "trial_demo": "capture", "form": "capture", "phone_link": "capture", "checkout": "capture", "meta_pixel": "follow up",
            "google_tag": "follow up", "other_pixel": "follow up", "email_tool": "follow up", "chat": "follow up"}
# How much a missing piece usually costs a small business, judged by what it does, not by a measured number.
WEIGHT = {"booking": 5, "offer": 5, "trial_demo": 5, "checkout": 5, "meta_pixel": 4, "email_capture": 4, "lead_magnet": 4, "google_tag": 3,
          "proof": 3, "phone_link": 3, "form": 3, "email_tool": 3, "prices": 2, "chat": 1, "other_pixel": 1}
# Signals that only a page's own code shows. A page read through Claude's web fetch (text only) cannot show them.
CODE_ONLY = {"meta_pixel", "google_tag", "other_pixel", "email_tool", "chat", "form"}
# Signals that need the page's words. A page built with scripts shows too few words to judge them.
TEXT_ONLY = {"lead_magnet", "offer", "prices", "trial_demo"}

TYPES = {"local": "local service business", "online": "online or content business", "ecommerce": "online shop",
         "software": "software business", "b2b": "business to business service"}
MAIN_ACTION = {"local": ["booking", "phone_link", "form"], "online": ["email_capture"], "ecommerce": ["checkout"],
               "software": ["trial_demo"], "b2b": ["form", "booking"]}
MAIN_WORDS = {"local": "a way to book, call or ask for a quote", "online": "an email sign up", "ecommerce": "a way to buy online",
              "software": "a free trial or demo", "b2b": "a way to book a call or ask for a proposal"}
RELEVANT = {
    "local": [s for s in SIGNALS if s not in ("trial_demo", "checkout")],
    "online": ["email_capture", "lead_magnet", "email_tool", "meta_pixel", "google_tag", "other_pixel", "proof", "offer"],
    "ecommerce": ["checkout", "offer", "proof", "email_capture", "lead_magnet", "email_tool", "meta_pixel", "google_tag", "other_pixel", "prices", "chat"],
    "software": ["trial_demo", "prices", "proof", "email_capture", "lead_magnet", "email_tool", "meta_pixel", "google_tag", "other_pixel", "chat", "offer"],
    "b2b": ["form", "booking", "lead_magnet", "proof", "email_capture", "email_tool", "google_tag", "meta_pixel", "other_pixel", "chat", "offer"],
}
NAME_FOR = {("b2b", "booking"): "a way to book a call", ("b2b", "form"): "a contact or proposal form"}
TYPE_CLUES = {
    "ecommerce": [r"(?i)add to (cart|bag|basket)", r"(?i)cdn\.shopify|myshopify|woocommerce|bigcommerce", r"(?i)/(products|collections)/",
                  r"(?i)free shipping|shop now|shop all|in stock|sold out"],
    "software": [TRIAL.pattern, r"(?i)per (user|seat)|/ ?mo(nth)?\b.{0,40}(plan|billed)|billed (annually|monthly|yearly)",
                 r"(?i)\b(integrations|api|dashboard|platform|sign in|log in)\b", r"(?i)\b(saas|software|app)\b"],
    "local": [r"(?i)href\s*=\s*[\"']tel:", r"\d{2,5}\s+[A-Z][a-z]+\s+(St|Street|Ave|Avenue|Rd|Road|Blvd|Boulevard|Dr|Drive|Ln|Lane|Way|Suite|Pkwy)\b",
              r"(?i)\b(mon|monday|tue|tues|tuesday)\b[^\n]{0,25}\b(\d{1,2}(:\d\d)?\s?(am|pm)|closed)",
              r"(?i)\b(appointments?|walk-?ins?|visit us|our (office|clinic|studio|shop|location)s?|near me|serving|service area|directions)\b",
              BOOK_BUTTON.pattern],
    "b2b": [r"(?i)case stud(y|ies)|our clients|clients include|trusted by|our work|portfolio",
            r"(?i)\b(consult(ing|ancy)|agency|b2b|enterprise|firm)\b", r"(?i)\b(book|schedule) a (discovery |strategy |intro )?call\b|request a proposal"],
    "online": [SUBSCRIBE.pattern, r"(?i)\b(blog|articles?|podcast|episodes?|newsletter|course|lessons?|videos?|youtube|essays?|guides?)\b",
               r"(?i)\b(read more|latest posts|listen now|watch now)\b"],
}


def a_an(label: str) -> str:
    return ("an " if label[:1] in "aeiou" else "a ") + label


def say(msg: str = "") -> None:
    print(msg, flush=True)


def allow_local() -> bool:
    return os.environ.get("FUNNEL_ALLOW_LOCAL") == "1"  # only the leg tests set this


def public_host(host: str) -> bool:
    """Refuse this computer and private networks, so a planted link cannot make it read something local."""
    if not host:
        return False
    if allow_local() and host in ("127.0.0.1", "localhost"):
        return True
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            return False
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


class Redirects(urllib.request.HTTPRedirectHandler):
    """Follows 301, 302, 303, 307 and 308, never to a private address. Python 3.10 does not follow 308 by itself."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urllib.parse.urlsplit(newurl).hostname or ""
        if not public_host(host):
            raise urllib.error.URLError("redirected somewhere private")
        return super().redirect_request(req, fp, 307 if code == 308 else code, msg, headers, newurl)

    http_error_308 = urllib.request.HTTPRedirectHandler.http_error_302


OPENER = urllib.request.build_opener(Redirects)
ROBOTS: dict = {}


def site_key(host: str) -> str:
    return (host or "").lower().removeprefix("www.")


def same_site(a: str, b: str) -> bool:
    ha, hb = site_key(urllib.parse.urlsplit(a).hostname or ""), site_key(urllib.parse.urlsplit(b).hostname or "")
    return bool(ha) and ha == hb


def canon(url: str) -> str:
    """One key per page: no www, no index file, no .html, no trailing slash, no query."""
    p = urllib.parse.urlsplit(url)
    path = re.sub(r"/(index|default)\.(html?|php|aspx?)$", "/", p.path or "/", flags=re.I)
    path = re.sub(r"\.(html?|php|aspx?)$", "", path, flags=re.I).rstrip("/") or "/"
    port = f":{p.port}" if p.port and p.port not in (80, 443) else ""
    return site_key(p.hostname or "") + port + path.lower()


def robots_ok(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}"
    if base not in ROBOTS:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": AGENT})
            with OPENER.open(req, timeout=15) as r:
                rp.parse(r.read(200_000).decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as exc:
            rp.parse([] if exc.code in (404, 410) else ["User-agent: *", "Disallow:"])
        except (urllib.error.URLError, OSError, ValueError):
            rp.parse([])
        ROBOTS[base] = rp
    return ROBOTS[base].can_fetch(AGENT, url)


def get(url: str) -> tuple:
    """(status, final url, html, reason) for one public page. Never raises. Status: 200 and so on, or 0 for no answer,
    -1 robots.txt, -2 private address."""
    if not market.safe_url(url) or SKIP_PATH.search(urllib.parse.urlsplit(url).path or ""):
        return 0, url, "", "not a public page"
    if not public_host(urllib.parse.urlsplit(url).hostname or ""):
        return -2, url, "", "an address on a private network or this computer"
    if not robots_ok(url):
        return -1, url, "", "its robots.txt asks automated readers to stay out"
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,application/xhtml+xml"})
    try:
        with OPENER.open(req, timeout=25) as r:
            kind = r.headers.get("Content-Type", "")
            if "html" not in kind and kind:
                return r.status, r.geturl(), "", "not a web page"
            raw = r.read(MOST_BYTES)
            return r.status, r.geturl(), decode(raw, r.headers.get_content_charset()), ""
    except urllib.error.HTTPError as exc:
        why = {401: "it asks for a login", 403: "it turned the reader away (403)", 404: "the page was not found (404)",
               429: "it asked the reader to slow down (429)", 503: "it turned the reader away (503)"}.get(exc.code, f"it answered {exc.code}")
        return exc.code, url, "", why
    except (urllib.error.URLError, OSError, ValueError) as exc:
        reason = str(getattr(exc, "reason", exc)).lower()
        if "reset" in reason or "closed" in reason or "remote end" in reason or "aborted" in reason:
            return 0, url, "", "it closed the connection on the reader"
        if "timed out" in reason:
            return 0, url, "", "it did not answer in time"
        return 0, url, "", "it could not be reached"


def visible_text(page: str) -> str:
    page = re.sub(r"(?is)<(script|style|noscript|svg|template)\b.*?</\1>", " ", page)
    page = re.sub(r"(?s)<!--.*?-->", " ", page)
    page = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h[1-6]|section|tr|button|a)>", "\n", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    return "\n".join(" ".join(ln.split()) for ln in fix_text(text).splitlines() if ln.strip())


def title_of(page: str) -> str:
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", page)
    if not m:
        return ""
    return clean_item(re.sub(r"<[^>]+>", " ", m.group(1)), 120) or ""


def links_of(page: str, base: str) -> list:
    out = []
    for m in re.finditer(r"(?is)<a\b([^>]*)>(.*?)</a>", page):
        href = re.search(r"""href\s*=\s*["']([^"']+)["']""", m.group(1))
        if not href:
            continue
        url = urllib.parse.urljoin(base, html.unescape(href.group(1).strip()))
        label = market.one_line(html.unescape(re.sub(r"<[^>]+>", " ", m.group(2))), 80)
        out.append((url.split("#")[0], label, m.group(1)))
    return out


def canonical_link(page: str, base: str) -> str:
    m = re.search(r"""(?is)<link\b[^>]*rel\s*=\s*["']canonical["'][^>]*>""", page)
    href = re.search(r"""href\s*=\s*["']([^"']+)["']""", m.group(0)) if m else None
    url = urllib.parse.urljoin(base, html.unescape(href.group(1).strip())) if href else ""
    return url if url and same_site(url, base) else ""


# Cookie banners, menus and other page controls are buttons too, but they are not the site's offer.
CHROME_RX = re.compile(r"(?i)\b(cookies?|consent|accept( all)?|reject|decline|preferences|toggle|dismiss|close|"
                       r"save and close|got it|menu|search|skip to|open|previous|next|prev|play|pause|mute|"
                       r"privacy (settings|choices)|manage (settings|choices))\b")


def ctas(page: str, base: str) -> list:
    # Links styled as buttons first: on most sites those carry the offer. Then real button tags.
    found = []
    for url, label, attrs in links_of(page, base):
        if re.search(r"""class\s*=\s*["'][^"']*(btn|button|cta)""", attrs, re.I):
            found.append(label)
    for m in re.finditer(r"(?is)<button\b[^>]*>(.*?)</button>", page):
        found.append(market.one_line(html.unescape(re.sub(r"<[^>]+>", " ", m.group(1))), 50))
    keep = [f for f in found if f and not market.INSTRUCTION_RX.search(f) and not CHROME_RX.search(f)]
    return clean_list(keep, 10, 50)


def first_match(pairs: list, code: str) -> list:
    return [label for label, rx in pairs if re.search(rx, code, re.I)]


def sentence_with(text: str, rx: re.Pattern) -> list:
    out = []
    for line in text.splitlines():
        if rx.search(line) and not market.INSTRUCTION_RX.search(line):
            out.append(line)
    return clean_list(out, 5, 160)


def scan(url: str, page: str) -> dict:
    code = page.lower()
    text = visible_text(page)
    emails_in = re.findall(r"""<input\b[^>]*type\s*=\s*["']email["']""", page, re.I)
    forms = re.findall(r"(?is)<form\b.*?</form>", page)
    big_form = [f for f in forms if len(re.findall(r"<(input|textarea|select)\b", f, re.I)) >= 3]
    found = {
        "email_capture": bool(emails_in) or bool(SUBSCRIBE.search(text) and forms),
        "lead_magnet": sentence_with(text, LEAD_MAGNET),
        "offer": sentence_with(text, OFFER),
        "booking": first_match(BOOKING, page),
        "trial_demo": sentence_with(text, TRIAL),
        "form": bool(big_form),
        "phone_link": bool(re.search(r"""href\s*=\s*["']tel:""", page, re.I)),
        "meta_pixel": bool(re.search(PIXELS[0][1], code)),
        "google_tag": bool(re.search(PIXELS[1][1], code)),
        "other_pixel": first_match(PIXELS[2:], code),
        "email_tool": first_match(EMAIL_TOOLS, code),
        "chat": first_match(CHAT, code),
        "proof": first_match(PROOF, page),
        "prices": sentence_with(text, market.AMOUNT_RX),
        "checkout": first_match(SHOPS, page),
        "ctas": ctas(page, url),
        "headline": "",
        "words": len(text.split()),
    }
    if not found["booking"] and any(BOOK_BUTTON.search(c) for c in found["ctas"]):
        found["booking"] = ["Appointment request button"]
    if not found["trial_demo"] and any(TRIAL.search(c) for c in found["ctas"]):
        found["trial_demo"] = [c for c in found["ctas"] if TRIAL.search(c)][:2]
    h1 = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", page)
    if h1:
        found["headline"] = clean_item(re.sub(r"<[^>]+>", " ", h1.group(1)), 140) or ""
    return found


def scan_text(text: str) -> dict:
    """The same pieces from page text saved by Claude's own web fetch. Code only pieces cannot be seen, so they stay unchecked."""
    text = fix_text(text)
    return {
        "email_capture": bool(SUBSCRIBE.search(text)), "lead_magnet": sentence_with(text, LEAD_MAGNET), "offer": sentence_with(text, OFFER),
        "booking": ["Booking words on the page"] if (BOOK_BUTTON.search(text) or re.search(r"(?i)\bbook (now|online)\b", text)) else [],
        "trial_demo": sentence_with(text, TRIAL), "phone_link": bool(PHONE_TEXT.search(text)),
        "proof": ["Testimonials"] if re.search(PROOF[1][1], text, re.I) else [], "prices": sentence_with(text, market.AMOUNT_RX),
        "checkout": ["Add to cart words"] if re.search(r"(?i)add to (cart|bag|basket)", text) else [], "ctas": [], "headline": "",
        "words": len(text.split()),
    }


def has(value) -> bool:
    return bool(value) if not isinstance(value, list) else len(value) > 0


def pick_pages(home_url: str, page: str, extra: list, most: int) -> list:
    picks = []
    for url in extra:
        if market.safe_url(url) and url not in picks:
            picks.append(url)
    for url, label, _ in links_of(page, home_url):
        if len(picks) >= most * 2:
            break
        if not same_site(url, home_url) or url in picks:
            continue
        if SKIP_PATH.search(urllib.parse.urlsplit(url).path or "") or re.search(r"\.(pdf|jpg|jpeg|png|gif|zip|mp4)$", url, re.I):
            continue
        if WANT_LINK.search(url) or WANT_LINK.search(label):
            picks.append(url)
    return picks


def empty_result(name: str, site: str) -> dict:
    return {"name": name, "site": site, "date": market.today(), "status": "unread", "reason": "", "pages": [],
            "found": {k: [] for k in SIGNALS}, "checked": [], "ctas": [], "headline": "", "notes": [], "clues": {}}


def add_found(result: dict, url: str, f: dict) -> None:
    for k in SIGNALS:
        v = f.get(k)
        if has(v):
            result["found"][k].append({"url": url, "detail": v if isinstance(v, list) else []})
    for c in f.get("ctas") or []:
        if c not in result["ctas"]:
            result["ctas"].append(c)
    if not result["headline"] and f.get("headline"):
        result["headline"] = f["headline"]


def clues_of(page: str, text: str) -> dict:
    out = {}
    for t, rxs in TYPE_CLUES.items():
        hits = [rx for rx in rxs if re.search(rx, text + "\n" + page)]
        if hits:
            out[t] = len(hits)
    return out


def read_site(name: str, site: str, extra: list, most: int) -> dict:
    result = empty_result(name, site)
    status, final, page, why = get(site)
    if not page:
        result["reason"] = why or f"the home page could not be read (it answered {status})"
        return result
    if not same_site(final, site):
        result["reason"] = f"its home page sends visitors to another site ({urllib.parse.urlsplit(final).hostname})"
        return result
    pages, seen = [(final, page)], {canon(final), canon(site)}
    cl = canonical_link(page, final)
    if cl:
        seen.add(canon(cl))
    dupes = 0
    for url in pick_pages(final, page, extra, max(0, most - 1)):
        if len(pages) >= most:
            break
        if canon(url) in seen:
            dupes += 1
            continue
        time.sleep(PACE)
        st, fin, body, why2 = get(url)
        if body and not same_site(fin, final):
            result["notes"].append(f"Skipped {url}: it sends visitors to another site.")
            continue
        key = canon(fin) if body else canon(url)
        cl = canonical_link(body, fin) if body else ""
        if key in seen or (cl and canon(cl) in seen):
            dupes += 1
            continue
        seen.add(key)
        if cl:
            seen.add(canon(cl))
        if body:
            pages.append((fin, body))
        elif st == -1:
            result["notes"].append(f"Skipped {url}: its robots.txt asks automated readers to stay out.")
    if dupes:
        result["notes"].append("The same page answers at more than one address on this site (for example /page and /page.html). "
                               "Each page was read and counted once.")
    words_total = 0
    clues: dict = {}
    for url, body in pages:
        f = scan(url, body)
        words_total += f["words"]
        result["pages"].append({"url": url, "title": title_of(body), "headline": f["headline"]})
        add_found(result, url, f)
        for k, v in clues_of(body, visible_text(body)).items():
            clues[k] = clues.get(k, 0) + v
    result["status"] = "read"
    result["clues"] = clues
    result["checked"] = [s for s in SIGNALS if s not in TEXT_ONLY or words_total >= 60]
    if words_total < 60:
        result["notes"].append("Its pages show very few words in their code, so they are probably built with scripts. Offers, prices "
                               "and free downloads were not checked.")
    result["ctas"] = result["ctas"][:12]
    return result


def read_saved(name: str, site: str, folder: Path) -> dict:
    result = empty_result(name, site)
    files = sorted(folder.glob("*.md")) if folder.is_dir() else []
    if not files:
        result["reason"] = f"no saved pages in {folder}"
        return result
    seen, words_total, clues = set(), 0, {}
    for f in files[:12]:
        text = f.read_text(encoding="utf-8", errors="replace")
        src = re.search(r"^Source:\s*(\S+)", text, re.M)
        url = src.group(1) if src else f.name
        key = canon(url) if src else f.name
        if key in seen:
            continue
        seen.add(key)
        body = re.sub(r"^(Source|Title|Read):.*$", "", text, flags=re.M)
        s = scan_text(body)
        words_total += s["words"]
        title = re.search(r"^Title:\s*(.+)$", text, re.M)
        result["pages"].append({"url": url, "title": clean_item(title.group(1), 120) if title else "", "headline": ""})
        add_found(result, url, s)
        for k, v in clues_of("", body).items():
            clues[k] = clues.get(k, 0) + v
    result["status"] = "read"
    result["clues"] = clues
    result["checked"] = [s for s in SIGNALS if s not in CODE_ONLY and (s not in TEXT_ONLY or words_total >= 60)]
    result["notes"].append("Read from pages saved with Claude's own web fetch, which keeps the words but not the page code, so ad pixels, "
                           "email tools, chat boxes and forms were not checked.")
    return result


def classify(r: dict) -> tuple:
    """The type of business from the owner's own pages: (type, the clues behind it)."""
    clues = dict(r.get("clues") or {})
    f = r.get("found") or {}
    if f.get("checkout"):
        clues["ecommerce"] = clues.get("ecommerce", 0) + 3
    if f.get("trial_demo"):
        clues["software"] = clues.get("software", 0) + 2
    if f.get("booking") or f.get("phone_link"):
        clues["local"] = clues.get("local", 0) + 2
    if f.get("email_capture") and not f.get("prices") and not f.get("checkout"):
        clues["online"] = clues.get("online", 0) + 2
    if not clues:
        return ("local" if f.get("phone_link") else "online"), {}
    order = ["ecommerce", "software", "local", "b2b", "online"]
    best = max(order, key=lambda t: (clues.get(t, 0), -order.index(t)))
    return best, clues


def type_path(root: Path) -> Path:
    return root / "brain" / "marketing" / "business-type.json"


def business_type(root: Path) -> str:
    data = market.load_json(type_path(root), {}) or {}
    return data.get("type") if data.get("type") in TYPES else "local"


def save_type(root: Path, t: str, by: str, clues: dict) -> None:
    old = market.load_json(type_path(root), {}) or {}
    if old.get("set_by") == "owner" and by != "owner":
        return
    market.save_json(type_path(root), {"type": t, "label": TYPES[t], "main_action": MAIN_WORDS[t], "set_by": by, "clues": clues,
                                       "date": market.today()})


def cell(r: dict, k: str) -> str:
    if r.get("status") != "read":
        return "Could Not Read"
    if k not in r.get("checked", []):
        return "Not Checked"
    return "Yes" if r["found"].get(k) else "No"


def write_md(path: Path, r: dict, relevant: list | None = None) -> None:
    lines = [f"# Funnel: {r['name']}", ""]
    if r.get("status") != "read":
        lines += [f"Could Not Read: {r['reason']}.", "", "Nothing below was checked, so nothing is rated."]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        return
    lines += [f"Read {r['date']}: {plural(len(r['pages']), 'public page')} of {r['site']}.", ""]
    if r["headline"]:
        lines += [f"Main headline: \"{r['headline']}\"", ""]
    if r["ctas"]:
        lines += ["Main buttons: " + ", ".join(f"\"{c}\"" for c in r["ctas"][:8]), ""]
    keys = relevant or SIGNALS
    for stage in ("land", "capture", "follow up"):
        rows = [s for s in keys if STAGE_OF[s] == stage]
        if not rows:
            continue
        lines += [f"## {stage.title()}", ""]
        for k in rows:
            c = cell(r, k)
            if c == "Yes":
                hits = r["found"][k]
                details = sorted({d for h in hits for d in h["detail"]})
                lines.append(f"- Yes: {NAMES[k]}" + (f" ({'; '.join(details[:3])})" if details else "") + f". Seen on {hits[0]['url']}")
            elif c == "No":
                lines.append(f"- No sign of {NAMES[k]}.")
            else:
                lines.append(f"- Not checked: {NAMES[k]}.")
        lines.append("")
    for n in r["notes"]:
        lines.append(f"Note: {n}")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")


def you_dir(root: Path) -> Path:
    return root / "brain" / "marketing" / "you"


def on_site(url: str, site: str) -> str:
    """The ad research keeps a landing page's host and path only. On the competitor's own host, read it the way their site is served."""
    u, h = urllib.parse.urlsplit(url), urllib.parse.urlsplit(site or "")
    if u.hostname and u.hostname == h.hostname:
        return urllib.parse.urlunsplit((h.scheme, h.netloc, u.path, u.query, ""))
    return url


def cmd_read(a) -> int:
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    most = max(1, min(a.pages, 12))
    if a.you:
        you_dir(root).mkdir(parents=True, exist_ok=True)
        if a.from_pages:
            site = a.url or (market.load_json(you_dir(root) / "funnel.json", {}) or {}).get("site", "")
            r = read_saved("You", site, you_dir(root) / "pages")
        else:
            if not market.safe_url(a.url):
                say("Give your website with --url, starting with https://")
                return 2
            r = read_site("You", a.url, [], most)
        market.save_json(you_dir(root) / "funnel.json", r)
        if r["status"] != "read":
            write_md(you_dir(root) / "funnel.md", r)
            say(f"Your site could not be read: {r['reason']}.")
            for_claude("read the owner's home page and two or three pages it links to (offer, prices, contact or sign up) with your "
                       "own web fetch, save each word for word in brain/marketing/you/pages/<short-name>.md starting with Source:, Title: "
                       "and Read: lines, then run funnel.py read --you --from-pages. Never change who the reader says it is.")
            return 0
        t, clues = classify(r)
        save_type(root, t, "code", clues)
        t = business_type(root)
        write_md(you_dir(root) / "funnel.md", r, RELEVANT[t])
        say(f"Read {plural(len(r['pages']), 'page')} of your site. It looks like {a_an(TYPES[t])}, so the main action that matters is "
            f"{MAIN_WORDS[t]}.")
        for n in r["notes"]:
            say("Note: " + n)
        for_claude(f"tell the owner the type in one line and ask if it is right; if not, run funnel.py type --set <type>, one of "
                   f"{', '.join(TYPES)}. Write it into business.md under Type Of Business.")
        return 0
    comps = [c for c in market.load_list(root)["competitors"] if c.get("status", "active") == "active"]
    if not comps:
        say("There is no confirmed competitor list yet.")
        for_claude("find them first, then run market.py confirm --yes after the owner's yes.")
        return 2
    if a.slug:
        comps = [c for c in comps if c["slug"] == a.slug]
        if not comps:
            say(f"No competitor with the short name {a.slug} is on the confirmed list.")
            return 2
    t = business_type(root)
    unread = []
    for c in comps:
        folder = market.market_dir(root) / c["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        if a.from_pages:
            src = market.latest_sources(root, c["slug"])
            r = read_saved(c["name"], c["site"], (src / "pages") if src else folder / "missing")
        else:
            landing = sorted(market.ad_destinations(root, c).items(), key=lambda kv: (-kv[1][0], -kv[1][1]))
            extra = [on_site(u, c["site"]) for u, _ in landing[:3]]
            r = read_site(c["name"], c["site"], extra, most)
            r["ad_landing_pages"] = [{"url": on_site(u, c["site"]), "ads": n, "longest_days": d} for u, (n, d) in landing[:5]]
        market.save_json(folder / "funnel.json", r)
        write_md(folder / "funnel.md", r, RELEVANT[t])
        if r["status"] != "read":
            unread.append(c)
            say(f"{c['name']}: could not read it, because {r['reason']}.")
            continue
        got = sum(1 for k in RELEVANT[t] if r["found"][k])
        say(f"{c['name']}: read {plural(len(r['pages']), 'page')}, found {got} of the {len(RELEVANT[t])} funnel pieces that matter for {a_an(TYPES[t])}.")
    if unread:
        for_claude("for each site that could not be read, read its home page and offer or sign up pages with your own web fetch, save them "
                   "in the pages folder market.py start printed for it, then run funnel.py read --slug <slug> --from-pages. If that fails "
                   "too, leave it as Could Not Read. Never change who the reader says it is.")
    return 0


def cmd_type(a) -> int:
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    if a.set:
        if a.set not in TYPES:
            say(f"The type is one of: {', '.join(f'{k} ({v})' for k, v in TYPES.items())}.")
            return 2
        save_type(root, a.set, "owner", {})
        say(f"Saved: {a_an(TYPES[a.set])}. The main action that matters is {MAIN_WORDS[a.set]}. Run funnel.py board again to update the findings.")
        return 0
    data = market.load_json(type_path(root), None)
    if not data:
        say("Not worked out yet. Read your site first: funnel.py read --you --url <your website>")
        return 2
    say(f"Type of business: {data['label']} (set by {'you' if data.get('set_by') == 'owner' else 'reading your site'}). "
        f"Main action: {data['main_action']}.")
    return 0


def cmd_board(a) -> int:
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    you = market.load_json(you_dir(root) / "funnel.json", None)
    if not isinstance(you, dict) or you.get("status", "read") != "read":
        say("Your own site has not been read yet.")
        for_claude("run funnel.py read --you --url <their website> (or --from-pages if it turned the reader away) first.")
        return 2
    you.setdefault("checked", SIGNALS)
    t = business_type(root)
    keys = RELEVANT[t]
    comps = []
    for c in market.load_list(root)["competitors"]:
        if c.get("status", "active") != "active":
            continue
        r = market.load_json(market.market_dir(root) / c["slug"] / "funnel.json", None)
        if not isinstance(r, dict):
            r = dict(empty_result(c["name"], c["site"]), reason="it was not read yet")
        r.setdefault("status", "read" if r.get("pages") else "unread")
        r.setdefault("checked", SIGNALS if r.get("pages") else [])
        comps.append((c, r))
    read = [(c, r) for c, r in comps if r["status"] == "read"]
    unread = [(c, r) for c, r in comps if r["status"] != "read"]
    items = []
    main = MAIN_ACTION[t]
    have_main = [k for k in main if cell(you, k) == "Yes"]

    def nm(k: str) -> str:
        return NAME_FOR.get((t, k), NAMES[k])

    if have_main:
        k = have_main[0]
        items.append({"kind": "yours", "signal": k, "stage": STAGE_OF[k], "score": 9.0,
                      "why": f"Your site's main action is in place: {nm(k)}", "evidence": {"pages_read": len(you["pages"])},
                      "examples": [], "link": you["found"][k][0]["url"], "detail": (you["found"][k][0].get("detail") or [])[:2]})
    elif all(cell(you, k) == "No" for k in main):
        k = main[0]
        checked = [(c, r) for c, r in read if cell(r, k) in ("Yes", "No")]
        with_it = [c["name"] for c, r in checked if cell(r, k) == "Yes"]
        why = f"Your site has no sign of {MAIN_WORDS[t]}, the main way {a_an(TYPES[t])} turns a visitor into a customer"
        if checked:
            why += f". {len(with_it)} of {plural(len(checked), 'competitor')} read {has_have(len(with_it))} one"
        items.append({"kind": "fix", "signal": k, "stage": "capture", "score": 10.0, "why": why,
                      "evidence": {"competitors_with_it": len(with_it), "competitors_read": len(checked)}, "examples": with_it[:4],
                      "link": "", "detail": []})
    for k in keys:
        if any(x["signal"] == k for x in items) or cell(you, k) == "Not Checked":
            continue
        checked = [(c, r) for c, r in read if cell(r, k) in ("Yes", "No")]
        with_it = [c["name"] for c, r in checked if cell(r, k) == "Yes"]
        n = len(checked)
        if cell(you, k) == "No" and with_it:
            share = len(with_it) / n
            example = next((r["found"][k][0] for c, r in checked if r["found"].get(k)), {})
            items.append({"kind": "fix", "signal": k, "stage": STAGE_OF[k], "score": round(WEIGHT[k] * (0.5 + share), 2),
                          "why": f"You have no sign of {nm(k)}. {len(with_it)} of {plural(n, 'competitor')} read {has_have(len(with_it))} it",
                          "evidence": {"competitors_with_it": len(with_it), "competitors_read": n},
                          "examples": with_it[:4], "link": example.get("url", ""), "detail": (example.get("detail") or [])[:2]})
        elif cell(you, k) == "No" and WEIGHT[k] >= 4:
            why = (f"You have no sign of {nm(k)}, and none of the {plural(n, 'competitor')} read {has_have(0 if n != 1 else 1)} it either, so it is an opening"
                   if n else f"You have no sign of {nm(k)}")
            items.append({"kind": "fix", "signal": k, "stage": STAGE_OF[k], "score": round(WEIGHT[k] * 0.5, 2), "why": why,
                          "evidence": {"competitors_with_it": 0, "competitors_read": n}, "examples": [], "link": "", "detail": []})
        if n >= 2 and len(with_it) >= max(2, math.ceil(n / 2)):
            items.append({"kind": "working", "signal": k, "stage": STAGE_OF[k], "score": round(WEIGHT[k] * len(with_it) / n, 2),
                          "why": f"{len(with_it)} of {plural(n, 'competitor')} read use {nm(k)}",
                          "evidence": {"competitors_with_it": len(with_it), "competitors_read": n}, "examples": with_it[:4],
                          "link": next((r["found"][k][0]["url"] for c, r in checked if r["found"].get(k)), ""),
                          "detail": sorted({d for c, r in checked for h in r["found"].get(k, []) for d in h["detail"]})[:3]})
    for c, r in read:
        for lp in (r.get("ad_landing_pages") or [])[:1]:
            if lp.get("ads", 0) >= 2 or lp.get("longest_days", 0) >= 30:
                items.append({"kind": "working", "signal": "ad_landing_page", "stage": "land", "score": 3.0,
                              "why": f"{c['name']} sends {plural(lp['ads'], 'of its Meta ads', 'of its Meta ads')} to one page, the longest for "
                                     f"{plural(lp['longest_days'], 'day')}",
                              "evidence": {"ads_pointing_here": lp["ads"], "longest_ad_days": lp["longest_days"]},
                              "examples": [c["name"]], "link": lp["url"], "detail": []})
    items.sort(key=lambda x: (x["kind"] != "fix", x["kind"] != "yours", -x["score"]))
    for i, x in enumerate(items, 1):
        x["id"] = f"F{i:02d}"
    out = {"date": market.today(), "you": you.get("site"), "type": t, "type_label": TYPES[t], "competitors_read": len(read),
           "competitors_not_read": [{"name": c["name"], "reason": r.get("reason", "")} for c, r in unread], "items": items,
           "you_have": [k for k in keys if cell(you, k) == "Yes"]}
    folder = root / "brain" / "marketing"
    market.save_json(folder / "funnels.json", out)
    total = len(comps)
    lines = ["# Funnels: You Against Your Competitors", "",
             f"Read {market.today()}. Your site, judged as {a_an(TYPES[t])}, and {len(read)} of {plural(total, 'competitor')}, from their public pages. "
             f"The main action that matters here is {MAIN_WORDS[t]}.", ""]
    if unread:
        lines += ["Could Not Read, so not counted in anything below: " + "; ".join(f"{c['name']} ({r.get('reason') or 'not read'})" for c, r in unread) + ".", ""]
    fixes = [x for x in items if x["kind"] == "fix"]
    lines += ["## What Is Missing From Yours", ""]
    lines += [f"- **{x['id']}** {x['why']}." + (f" For example: {', '.join(x['examples'][:3])}." if x["examples"] else "") for x in fixes] \
        or ["- Nothing obvious. Your funnel has every piece that matters for this type of business that the others have."]
    yours = [x for x in items if x["kind"] == "yours"]
    if yours:
        lines += ["", "## What Is In Place", ""] + [f"- **{x['id']}** {x['why']}." for x in yours]
    working = [x for x in items if x["kind"] == "working"]
    if working:
        lines += ["", "## What Most Of Them Do", ""]
        lines += [f"- **{x['id']}** {x['why']}." + (f" ({'; '.join(x['detail'])})" if x["detail"] else "") + (f" {x['link']}" if x["link"] else "")
                  for x in working]
    lines += ["", "## Side By Side", "", "| Piece | You | " + " | ".join(market.one_line(c["name"], 24) for c, _ in comps) + " |",
              "|---|---|" + "---|" * len(comps)]
    lines.append("| Pages read | " + str(len(you["pages"])) + " | " + " | ".join(str(len(r["pages"])) if r["status"] == "read" else "Could Not Read"
                                                                       for _, r in comps) + " |")
    for k in keys:
        lines.append(f"| {SHORT[k]} | {cell(you, k)} | " + " | ".join(cell(r, k) for _, r in comps) + " |")
    (folder / "funnels.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    say(f"Compared your funnel with {len(read)} of {plural(total, 'competitor')}: {plural(len(fixes), 'thing')} missing from yours, "
        f"{plural(len(working), 'pattern')} working for them." + (f" Could not read {plural(len(unread), 'site')}, not counted." if unread else ""))
    for x in items[:8]:
        say(f"  {x['id']} {x['why']}")
    return 0


def main() -> int:
    if market.refuse_key_args(sys.argv[1:]):
        say(market.KEY_REFUSAL)
        return 2
    ap = market.QuietParser(description="Read and compare funnels.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("read")
    p.add_argument("--you", action="store_true")
    p.add_argument("--url")
    p.add_argument("--slug")
    p.add_argument("--all", action="store_true")
    p.add_argument("--pages", type=int, default=6)
    p.add_argument("--from-pages", action="store_true")
    p = sub.add_parser("type")
    p.add_argument("--set")
    sub.add_parser("board")
    a = ap.parse_args()
    try:
        if a.cmd == "read":
            if not (a.you or a.slug or a.all):
                say("Say whose funnel: --you --url <your site>, --slug <competitor>, or --all.")
                return 2
            return cmd_read(a)
        if a.cmd == "type":
            return cmd_type(a)
        return cmd_board(a)
    except KeyboardInterrupt:
        say("Stopped.")
        return 1
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong ({type(exc).__name__}). Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
