#!/usr/bin/env python3
"""plan.py: check the marketing plan against the research, then write it as a page to open and a markdown file.

Run it as: python -I <scripts>/plan.py ... from the folder Claude Code was opened in, never from the scripts folder.

    python plan.py evidence          list every proof point the plan may cite, with its id
    python plan.py check             check brain/marketing/plan.json; every FIX line has to be fixed
    python plan.py build [--open]    check, then write brain/marketing/plan.html and plan.md (and open the page)

The plan may only stand on proof that is in the files: competitors' ranked wins (S01 from brain/market/steal-first.json),
funnel findings (F01 from brain/marketing/funnels.json), audit findings (A01 from brain/marketing/audit.json) and the
what's working log (W001 from brain/marketing/working.jsonl). Every channel and every fix cites at least one, every number in
a reason must be in what it cites, the money adds up to the monthly budget, and no first move repeats five or more of a
competitor's own words. Standard library only. The page has no scripts and loads nothing from anywhere else.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
import market  # noqa: E402
import worklog  # noqa: E402
from words import plural, for_claude  # noqa: E402

# What a plan may not recommend to each type of business: actions that belong to another kind of business.
NOT_FOR = {
    "online": r"(?i)google (business|reviews?)|reviews? on google|online booking|book(ing)? (a |an )?(visit|appointment)|tap to call|quote form|walk.?ins?",
    "software": r"(?i)google (business|reviews?)|reviews? on google|book(ing)? (a |an )?(visit|appointment)|tap to call|walk.?ins?",
    "ecommerce": r"(?i)book(ing)? (a |an )?(visit|appointment)|online booking|tap to call|quote form",
    "b2b": r"(?i)walk.?ins?|book(ing)? (a |an )?(visit|appointment)",
    "local": r"(?!x)x",
}
TYPE_LABEL = {"local": "local service business", "online": "online or content business", "ecommerce": "online shop",
              "software": "software business", "b2b": "business to business service"}

NUM_RX = re.compile(r"(?<![\w.$])(\d[\d,]*(?:\.\d+)?)(?![\w%])")
DASH_RX = market.DASH_RX


def say(msg: str = "") -> None:
    print(msg, flush=True)


def numbers_in(value) -> set:
    out = set()
    if isinstance(value, bool):
        return out
    if isinstance(value, (int, float)):
        out.add(f"{value:g}")
        out.add(str(value))
        if float(value).is_integer():
            out.add(str(int(value)))
            out.add(f"{int(value):,}")
        return out
    if isinstance(value, dict):
        for v in value.values():
            out |= numbers_in(v)
        return out
    if isinstance(value, list):
        for v in value:
            out |= numbers_in(v)
        return out
    for n in NUM_RX.findall(str(value or "")):
        out.add(n)
        out.add(n.replace(",", ""))
    return out


def evidence(root: Path) -> dict:
    """Every proof point the plan may cite: id -> what it is, whose, the link, the numbers it carries, their own words."""
    out = {}
    steal = market.load_json(root / "brain" / "market" / "steal-first.json", {}) or {}
    for x in steal.get("items") or []:
        if isinstance(x, dict) and x.get("id"):
            out[x["id"]] = {"label": x.get("why", ""), "who": x.get("competitor", ""), "link": x.get("link", ""), "kind": x.get("kind", ""),
                            "platform": x.get("platform", ""), "numbers": numbers_in(x.get("evidence")) | numbers_in(x.get("why")),
                            "words": x.get("words", ""), "source": "competitor research"}
    for name, label in (("funnels.json", "funnel check"), ("audit.json", "audit")):
        data = market.load_json(root / "brain" / "marketing" / name, {}) or {}
        for x in data.get("items") or []:
            if isinstance(x, dict) and x.get("id"):
                # A fix is about the owner, so it names no competitor; a pattern that works names who uses it.
                who = "" if x.get("kind") in ("fix", "broken", "gap") else (", ".join(x.get("examples") or []) or x.get("who", ""))
                out[x["id"]] = {"label": x.get("why", ""), "who": who, "link": x.get("link", ""),
                                "kind": x.get("kind", ""), "platform": x.get("channel", x.get("stage", "")),
                                "numbers": numbers_in(x.get("evidence")) | numbers_in(x.get("why")), "words": x.get("words", ""), "source": label}
    for r in worklog.read_log(root):
        out[r["id"]] = {"label": f"{r.get('what')} ({r.get('metric')}: {r.get('value')})", "who": "you" if r.get("whose") == "yours" else r.get("who", ""),
                        "link": r.get("link", ""), "kind": "log", "platform": r.get("channel", ""),
                        "numbers": numbers_in(r.get("value")) | numbers_in(r.get("what")), "words": r.get("words", ""), "source": "what's working log"}
    return out


def words(text: str) -> list:
    return re.findall(r"[a-z0-9$%']+", str(text or "").lower())


def copies(mine: str, theirs: str, size: int = 5) -> bool:
    a, b = words(mine), words(theirs)
    grams = {tuple(b[i:i + size]) for i in range(len(b) - size + 1)}
    return any(tuple(a[i:i + size]) in grams for i in range(len(a) - size + 1))


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


def business_type(root: Path) -> str:
    data = market.load_json(root / "brain" / "marketing" / "business-type.json", {}) or {}
    return data.get("type") if data.get("type") in NOT_FOR else "local"


def rival_names(root: Path) -> list:
    names = [c.get("name", "") for c in market.load_list(root)["competitors"] if c.get("status", "active") == "active"]
    return [n for n in names if len(n) >= 3]


def owner_text(plan: dict) -> list:
    """(where, text) for every part of the plan written as the owner's own move, not as proof."""
    out = [("summary", str(plan.get("summary") or ""))]
    for c in plan.get("channels") or []:
        if isinstance(c, dict):
            out += [(f"channel {c.get('name')}", str(c.get(k) or "")) for k in ("name", "role", "measure", "cadence")]
            out += [(f"channel {c.get('name')}", str(m)) for m in c.get("first_moves") or []]
    for f in plan.get("fixes") or []:
        if isinstance(f, dict):
            out.append((f"fix {f.get('title')}", str(f.get("title") or "")))
    for w in plan.get("weeks") or []:
        if isinstance(w, dict):
            out += [(f"week {w.get('week')}", str(w.get("focus") or ""))] + [(f"week {w.get('week')}", str(t)) for t in w.get("tasks") or []]
    return out


def problems(plan: dict, ev: dict, ptype: str = "local", rivals: list | None = None) -> list:
    out = []
    if not isinstance(plan, dict):
        return ["plan.json has to be one JSON object (see the skill)."]
    if any(DASH_RX.search(s) for s in strings(plan)):
        out.append("A long dash is in the plan. Use a comma, a colon or a full stop instead.")
    biz = plan.get("business") or {}
    if not str(biz.get("name") or "").strip() or not market.safe_url(biz.get("site")):
        out.append("business needs a name and the site address starting with https://")
    if not 20 <= len(str(plan.get("summary") or "")) <= 400:
        out.append("summary is one or two sentences: the plan in plain words, 20 to 400 characters.")
    chans = plan.get("channels")
    if not isinstance(chans, list) or not 1 <= len(chans) <= 10:
        return out + ["channels is a list of 1 to 10 channels, best first."]
    budget = plan.get("monthly_budget")
    ranks = []
    for i, c in enumerate(chans, 1):
        label = f"Channel {i} ({c.get('name') if isinstance(c, dict) else '?'})"
        if not isinstance(c, dict):
            out.append(f"{label}: has to be an object.")
            continue
        for need in ("name", "role", "why", "measure"):
            if not str(c.get(need) or "").strip():
                out.append(f"{label}: needs {need}.")
        ranks.append(c.get("rank"))
        cited = c.get("evidence") or []
        if not isinstance(cited, list) or not cited:
            out.append(f"{label}: cite at least one proof point in evidence, such as S01 or F02. Run plan.py evidence to see them.")
            cited = []
        unknown = [e for e in cited if e not in ev]
        if unknown:
            out.append(f"{label}: {', '.join(map(str, unknown))} is not a proof point in the files. Run plan.py evidence.")
        allowed = set().union(*(ev[e]["numbers"] for e in cited if e in ev)) if cited else set()
        for n in NUM_RX.findall(str(c.get("why") or "")):
            if n not in allowed and n.replace(",", "") not in allowed:
                out.append(f"{label}: the number {n} in why is not in what it cites ({', '.join(cited) or 'nothing'}). Use the real numbers.")
        moves = c.get("first_moves")
        if not isinstance(moves, list) or not 1 <= len(moves) <= 6 or not all(isinstance(m, str) and m.strip() for m in moves):
            out.append(f"{label}: first_moves is a list of 1 to 6 short steps.")
            moves = []
        for e in cited:
            theirs = (ev.get(e) or {}).get("words") or ""
            if theirs and any(copies(m, theirs) for m in moves + [str(c.get("role") or "")]):
                out.append(f"{label}: a first move repeats five or more of {ev[e]['who'] or 'a competitor'}'s own words from {e}. "
                           "Take the structure, write it in the owner's words.")
        if budget is not None and not isinstance(c.get("budget"), (int, float)):
            out.append(f"{label}: give budget as a number (0 for a free channel), since the plan has a monthly_budget.")
    if sorted(r for r in ranks if isinstance(r, int)) != list(range(1, len(chans) + 1)):
        out.append("Each channel needs its own rank, 1 to the number of channels, with 1 the best.")
    if budget is not None:
        if not isinstance(budget, (int, float)) or budget < 0:
            out.append("monthly_budget is a number, the most the owner said they will spend a month, or leave it out.")
        else:
            total = sum(c.get("budget") or 0 for c in chans if isinstance(c, dict) and isinstance(c.get("budget"), (int, float)))
            if abs(total - budget) > 1:
                out.append(f"The channel budgets add up to {total:g}, but monthly_budget is {budget:g}. Make them match.")
    fixes = plan.get("fixes") or []
    if not isinstance(fixes, list) or len(fixes) > 12:
        out.append("fixes is a list of up to 12 things to fix in the owner's own marketing.")
        fixes = []
    for i, f in enumerate(fixes, 1):
        if not isinstance(f, dict) or not str(f.get("title") or "").strip() or not str(f.get("why") or "").strip():
            out.append(f"Fix {i}: needs a title and a why.")
            continue
        cited = f.get("evidence") or []
        if not cited or any(e not in ev for e in cited):
            out.append(f"Fix {i} ({f['title']}): cite proof points that are in the files, such as F01.")
            continue
        allowed = set().union(*(ev[e]["numbers"] for e in cited))
        for n in NUM_RX.findall(str(f.get("why"))):
            if n not in allowed and n.replace(",", "") not in allowed:
                out.append(f"Fix {i} ({f['title']}): the number {n} is not in what it cites. Use the real numbers.")
    if isinstance(plan, dict):
        for where, text in owner_text(plan):
            if re.search(NOT_FOR.get(ptype, NOT_FOR["local"]), text):
                out.append(f"The {where} recommends something for another kind of business (\"{market.one_line(text, 60)}\"). This is "
                           f"{'an' if TYPE_LABEL[ptype][:1] in 'aeiou' else 'a'} {TYPE_LABEL[ptype]}: recommend its own main action instead, or correct the type with funnel.py type --set.")
            for name in rivals or []:
                if re.search(r"(?i)(?<![\w])" + re.escape(name) + r"(?![\w])", text):
                    out.append(f"The {where} names {name}. Name topics and moves, never a rival's brand; keep their name to the proof.")
    weeks = plan.get("weeks") or []
    if not isinstance(weeks, list) or len(weeks) > 6 or any(not isinstance(w, dict) or not isinstance(w.get("tasks"), list) for w in weeks):
        out.append("weeks is a list of up to 6 weeks, each with a focus and a list of tasks.")
    return out


# ---------------------------------------------------------------- the page

CSS = """
:root{--ground:#f5f2ec;--surface:#fffdf8;--ink:#1f2328;--ink2:#575d64;--ink3:#80868c;--line:#e3ddd2;--accent:#2d6a4f;--accent-soft:#e3eee8;
--warn:#9a4b1c;--warn-soft:#f6e9df;--s1:4px;--s2:8px;--s3:16px;--s4:24px;--s5:32px;--s6:48px;--r:12px;
--serif:Charter,"Bitstream Charter","Sitka Text",Cambria,Georgia,serif;--sans:-apple-system,"Segoe UI",system-ui,Roboto,sans-serif}
*{box-sizing:border-box}html{background:var(--ground)}body{margin:0;color:var(--ink);font:16px/1.55 var(--sans);background:var(--ground)}
a{color:var(--accent)}a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.wrap{max-width:1120px;margin:0 auto;padding:var(--s5) var(--s4) var(--s6)}
.top{display:flex;justify-content:space-between;align-items:baseline;gap:var(--s3);color:var(--ink2);font-size:13px;border-bottom:1px solid var(--line);padding-bottom:var(--s2)}
.top b{color:var(--ink);font-weight:600}.nowrap{white-space:nowrap}
h1{font:600 32px/1.25 var(--serif);margin:var(--s5) 0 var(--s4);max-width:30ch;letter-spacing:-.01em}
h2{font:600 22px/1.3 var(--serif);margin:var(--s6) 0 var(--s3)}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:var(--s3)}
.stat{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);padding:var(--s3)}
.stat .v{font:600 26px/1.2 var(--serif);font-variant-numeric:tabular-nums;white-space:nowrap}.stat .k{font-size:13px;color:var(--ink2)}
.bar{display:flex;height:14px;border-radius:7px;overflow:hidden;background:var(--line);margin:var(--s3) 0 var(--s2)}
.bar span{display:block;height:100%}.legend{display:flex;flex-wrap:wrap;gap:var(--s2) var(--s4);font-size:13px;color:var(--ink2)}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);padding:var(--s4);margin-bottom:var(--s3)}
.chan{display:grid;grid-template-columns:56px 1fr 300px;gap:var(--s4)}
.rank{font:600 40px/1 var(--serif);color:var(--accent);font-variant-numeric:tabular-nums}
.chan h3{font:600 20px/1.3 var(--serif);margin:0 0 var(--s1)}.role{color:var(--ink2);margin:0 0 var(--s3)}
.why{margin:0 0 var(--s3)}
.side{border-left:1px solid var(--line);padding-left:var(--s4)}
.money{font:600 24px/1.2 var(--serif);font-variant-numeric:tabular-nums;white-space:nowrap}.share{font-size:13px;color:var(--ink2)}
.kv{margin-top:var(--s3);font-size:14px}.kv div{margin-bottom:var(--s2)}.kv span{display:block;font-size:12px;color:var(--ink3);text-transform:uppercase;letter-spacing:.04em}
ol.moves{margin:0;padding-left:20px}ol.moves li{margin-bottom:var(--s1)}
.chips{display:flex;flex-wrap:wrap;gap:var(--s2);margin-top:var(--s3)}
.chip{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);border-radius:999px;padding:3px 10px;font-size:13px;color:var(--ink2);text-decoration:none;max-width:100%;min-width:0;overflow:hidden}
.chip b{color:var(--ink);font-weight:600;white-space:nowrap}.chip em{font-style:normal;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.chan>div,.fix>div,.proof>div,.weeks>div{min-width:0}
a.chip:hover{border-color:var(--accent)}
.fix{display:grid;grid-template-columns:1fr auto;gap:var(--s3);padding:var(--s3) 0;border-top:1px solid var(--line)}
.fix:first-of-type{border-top:0}.fix h4{margin:0 0 var(--s1);font-size:16px}.fix p{margin:0;color:var(--ink2)}
.pill{display:inline-block;white-space:nowrap;font-size:12px;border-radius:999px;padding:3px 10px;background:var(--warn-soft);color:var(--warn);height:fit-content}
.pill.up{background:var(--accent-soft);color:var(--accent)}
.proof{display:grid;grid-template-columns:repeat(2,1fr);gap:var(--s3)}
.proof .card{margin:0}.who{font-size:12px;color:var(--ink3);text-transform:uppercase;letter-spacing:.04em}
.proof p{margin:var(--s1) 0 var(--s2)}
.weeks{display:grid;grid-template-columns:repeat(4,1fr);gap:var(--s3)}.weeks .card{margin:0}
.weeks h4{margin:0 0 var(--s1);font:600 16px/1.3 var(--serif)}.weeks .focus{color:var(--ink2);font-size:14px;margin:0 0 var(--s2)}
.weeks ul{margin:0;padding-left:18px;font-size:14px}
.loop{display:grid;grid-template-columns:repeat(3,1fr);gap:var(--s3)}
.loop .card{margin:0}.loop b{display:block;font:600 16px/1.3 var(--serif);margin-bottom:var(--s1)}.loop span{color:var(--ink2);font-size:14px}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--accent);margin-right:6px}
footer{margin-top:var(--s6);padding-top:var(--s3);border-top:1px solid var(--line);font-size:13px;color:var(--ink3)}
@media (max-width:860px){.chan{grid-template-columns:44px 1fr}.side{grid-column:2;border-left:0;padding-left:0;border-top:1px solid var(--line);padding-top:var(--s3)}
.weeks{grid-template-columns:repeat(2,1fr)}}
@media (max-width:640px){.wrap{padding:var(--s4) var(--s3) var(--s5)}h1{font-size:26px}.stats{grid-template-columns:repeat(2,1fr)}
.chan{grid-template-columns:1fr;gap:var(--s2)}.side{grid-column:1}.rank{font-size:28px}.proof,.weeks,.loop{grid-template-columns:1fr}
.top{flex-wrap:wrap}.fix{grid-template-columns:1fr}.pill{justify-self:start}}
"""
SHADES = ["#2d6a4f", "#5a8f76", "#8bb3a0", "#b9d3c6", "#d8c9a8", "#c2a477", "#9a7b4f", "#6e5a3c", "#4b4b4b", "#9aa0a6"]


def ad_links(root: Path, country: str = "US") -> list:
    """Each competitor whose ads were not pulled, with the two public library searches to look at them by hand."""
    out = []
    for c in market.load_list(root)["competitors"]:
        if c.get("status", "active") != "active":
            continue
        src = market.latest_sources(root, c["slug"])
        has_meta = bool(src and (src / "meta-ads.json").is_file())
        has_google = bool(src and (src / "google-ads.json").is_file())
        if has_meta and has_google:
            continue
        meta = "https://www.facebook.com/ads/library/?" + urllib.parse.urlencode(
            {"active_status": "active", "ad_type": "all", "country": country, "q": c["name"], "search_type": "keyword_unordered", "media_type": "all"})
        dom = market.domain_of(c.get("site")) or ""
        google = ("https://adstransparency.google.com/?" + urllib.parse.urlencode({"region": "anywhere", "domain": dom})) if dom else "https://adstransparency.google.com/"
        out.append({"name": c["name"], "meta": None if has_meta else meta, "google": None if has_google else google})
    return out


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def money(value, currency: str) -> str:
    sign = {"USD": "$", "CAD": "$", "AUD": "$", "NZD": "$", "GBP": chr(0xA3), "EUR": chr(0x20AC)}.get(currency, "")
    text = f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"
    return f"{sign}{text}" if sign else f"{text} {currency}"


def chip(eid: str, ev: dict) -> str:
    e = ev.get(eid) or {}
    label = market.one_line(e.get("label"), 70)
    who = market.one_line(e.get("who"), 30)
    inner = f"<b>{esc(eid)}</b><em>{esc((who + ': ') if who and who != 'you' else '')}{esc(label)}</em>"
    if market.safe_url(e.get("link")):
        return f'<a class="chip" href="{esc(e["link"])}" rel="noopener noreferrer">{inner}</a>'
    return f'<span class="chip">{inner}</span>'


def page(plan: dict, ev: dict, links: list | None = None) -> str:
    biz = plan["business"]
    cur = str(plan.get("currency") or "USD").upper()
    chans = sorted(plan["channels"], key=lambda c: c["rank"])
    budget = plan.get("monthly_budget")
    cited = list(dict.fromkeys(e for c in chans for e in c.get("evidence") or []))
    proof_ids = [e for e in cited if ev.get(e, {}).get("who") not in ("", "you")][:6]
    h = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width,initial-scale=1">',
         "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'\">",
         f"<title>Marketing Plan, {esc(biz['name'])}</title><style>{CSS}</style></head><body><main class=\"wrap\">",
         f'<div class="top"><span><b>{esc(biz["name"])}</b> &middot; Marketing Plan</span><span class="nowrap">{esc(plan.get("date") or market.today())}</span></div>',
         f"<h1>{esc(plan['summary'])}</h1>", '<section class="stats">']
    nf = len(plan.get("fixes") or [])
    stats = ([(money(budget, cur), "Monthly Budget")] if isinstance(budget, (int, float)) else []) + [
        (str(len(chans)), "Channel" if len(chans) == 1 else "Channels"), (str(nf), "Fix" if nf == 1 else "Fixes"),
        (str(len(cited)), "Proof Point" if len(cited) == 1 else "Proof Points")]
    h += [f'<div class="stat"><div class="v">{esc(v)}</div><div class="k">{esc(k)}</div></div>' for v, k in stats]
    h.append("</section>")
    if isinstance(budget, (int, float)) and budget > 0:
        h.append('<h2>Where The Money Goes</h2><div class="bar">')
        for i, c in enumerate(chans):
            share = 100 * (c.get("budget") or 0) / budget
            if share > 0:
                h.append(f'<span style="width:{share:.2f}%;background:{SHADES[i % len(SHADES)]}"></span>')
        h.append('</div><div class="legend">')
        for i, c in enumerate(chans):
            h.append(f'<span class="nowrap"><i style="background:{SHADES[i % len(SHADES)]}"></i>{esc(c["name"])} {esc(money(c.get("budget") or 0, cur))}</span>')
        h.append("</div>")
    h.append("<h2>Your Channels, Ranked</h2>")
    for c in chans:
        side = []
        if isinstance(budget, (int, float)):
            pct = f"{100 * (c.get('budget') or 0) / budget:.0f}% of the month" if budget else ""
            side.append(f'<div class="money">{esc(money(c.get("budget") or 0, cur))}</div><div class="share">{esc(pct or "Free")}</div>')
        side.append('<div class="kv">')
        side.append(f'<div><span>Measure</span>{esc(c["measure"])}</div>')
        if c.get("cadence"):
            side.append(f'<div><span>Cadence</span>{esc(c["cadence"])}</div>')
        side.append("</div>")
        h.append(f'<article class="card chan"><div class="rank">{esc(c["rank"])}</div><div><h3>{esc(c["name"])}</h3>'
                 f'<p class="role">{esc(c["role"])}</p><p class="why">{esc(c["why"])}</p><ol class="moves">'
                 + "".join(f"<li>{esc(m)}</li>" for m in c["first_moves"]) + '</ol><div class="chips">'
                 + "".join(chip(e, ev) for e in c.get("evidence") or []) + f'</div></div><div class="side">{"".join(side)}</div></article>')
    fixes = plan.get("fixes") or []
    if fixes:
        h.append('<h2>Fix These First</h2><section class="card">')
        for f in fixes:
            h.append(f'<div class="fix"><div><h4>{esc(f["title"])}</h4><p>{esc(f["why"])}</p><div class="chips">'
                     + "".join(chip(e, ev) for e in f.get("evidence") or []) + "</div></div>"
                     + (f'<span class="pill">{esc(f.get("effort"))}</span>' if f.get("effort") else "<span></span>") + "</div>")
        h.append("</section>")
    if proof_ids:
        h.append('<h2>What Is Working For Them</h2><section class="proof">')
        for e in proof_ids:
            x = ev[e]
            link = f'<a href="{esc(x["link"])}" rel="noopener noreferrer">See it</a>' if market.safe_url(x.get("link")) else ""
            h.append(f'<div class="card"><div class="who">{esc(e)} &middot; {esc(market.one_line(x["who"], 40))}</div>'
                     f'<p>{esc(market.one_line(x["label"], 180))}</p>{link}</div>')
        h.append("</section>")
    if links:
        h.append('<h2>Look At Their Ads</h2><section class="card">')
        for x in links:
            parts = []
            if x["meta"]:
                parts.append(f'<a href="{esc(x["meta"])}" rel="noopener noreferrer">Meta Ad Library</a>')
            if x["google"]:
                parts.append(f'<a href="{esc(x["google"])}" rel="noopener noreferrer">Google Ads Transparency Center</a>')
            h.append(f'<div class="fix"><div><h4>{esc(x["name"])}</h4><p>{" &middot; ".join(parts)}</p></div><span></span></div>')
        h.append("</section>")
    weeks = plan.get("weeks") or []
    if weeks:
        h.append('<h2>The Next 30 Days</h2><section class="weeks">')
        for w in weeks:
            h.append(f'<div class="card"><h4>Week {esc(w.get("week"))}</h4><p class="focus">{esc(w.get("focus") or "")}</p><ul>'
                     + "".join(f"<li>{esc(t)}</li>" for t in w.get("tasks") or []) + "</ul></div>")
        h.append("</section>")
    h.append('<h2>Every Week</h2><section class="loop">'
             '<div class="card"><b><span class="dot"></span>Check</b><span>Customers by channel, from your connected accounts</span></div>'
             '<div class="card"><b><span class="dot"></span>Propose</b><span>Budget moves toward what brings customers</span></div>'
             '<div class="card"><b><span class="dot"></span>Your Yes</b><span>Nothing changes until you approve each move</span></div></section>')
    h.append(f'<footer>Built {esc(plan.get("date") or market.today())} from public pages, the Meta Ad Library and the Google Ads '
             f'Transparency Center. Ad run times and post engagement are public signs, not anyone\'s private numbers.</footer></main></body></html>')
    return "\n".join(h)


# ---------------------------------------------------------------- the data for the visual page (plan_page.py)

CHANNEL_KEYS = {"email": ("email", "newsletter", "welcome", "beehiiv", "subscriber", "inbox"), "meta": ("meta", "facebook", "pixel", "instagram ad"),
                "google": ("google ads", "search ad", "google search ads"), "blog": ("blog", "guide page", "article", "post on your site"),
                "seo": ("search console", "rank", "search description", "page title", "open page"), "linkedin": ("linkedin",),
                "youtube": ("youtube", "video", "short"), "instagram": ("instagram", "reel"), "tiktok": ("tiktok",), "facebook": ("facebook",),
                "website": ("home page", "signup", "sign up", "booking", "button", "landing")}
PRETTY = {"meta-ads": "Meta Ads", "google-ads": "Google Ads", "instagram": "Instagram", "facebook": "Facebook", "tiktok": "TikTok",
          "youtube": "YouTube", "linkedin": "LinkedIn", "email": "Email", "blog": "Blog", "seo": "Search", "google-business": "Google Business",
          "website": "Website", "reviews": "Reviews"}
EFFORT = {"an hour": 1, "a day": 2, "a week": 3}


def lane_key(name: str) -> str:
    low = name.lower()
    for key in ("email", "meta", "google", "blog", "seo", "linkedin", "youtube", "instagram", "tiktok", "facebook", "website"):
        if key in low or (key == "seo" and "search" in low) or (key == "blog" and "guide" in low):
            return key
    return ""


def page_data(root: Path, plan: dict, ev: dict, links: list) -> dict:
    import funnel as fn
    from datetime import date as _date
    biz = plan["business"]
    cur = str(plan.get("currency") or "USD").upper()
    chans = sorted(plan["channels"], key=lambda c: c["rank"])
    budget = plan.get("monthly_budget")
    btype = market.load_json(root / "brain" / "marketing" / "business-type.json", {}) or {}
    t = btype.get("type") if btype.get("type") in fn.TYPES else "local"
    try:
        day = _date.fromisoformat(str(plan.get("date") or market.today())).strftime("%b %d, %Y").replace(" 0", " ")
    except ValueError:
        day = market.today()
    p = {"business": biz.get("name"), "host": (urllib.parse.urlsplit(biz.get("site") or "").hostname or "").removeprefix("www."),
         "date": day, "type": fn.TYPES[t].title()}
    boards = market.load_json(root / "brain" / "marketing" / "funnels.json", {}) or {}
    top_name = str(chans[0]["name"])
    hero = {"headline": f"{top_name.title()} First" if len(top_name.split()) <= 3 else "Your Marketing Plan", "sub": plan.get("summary")}
    if boards.get("you") and isinstance(boards.get("you_have"), list):
        rel = fn.RELEVANT[boards.get("type") if boards.get("type") in fn.RELEVANT else t]
        hero.update(score=round(100 * len([k for k in boards["you_have"] if k in rel]) / max(1, len(rel))), score_label="Funnel")
    p["hero"] = hero
    cited = list(dict.fromkeys(x for c in chans for x in c.get("evidence") or []))
    nf = len(plan.get("fixes") or [])
    p["kpis"] = ([{"value": money(budget, cur), "label": "Monthly Budget"}] if isinstance(budget, (int, float)) else []) + [
        {"value": str(len(chans)), "label": "Channel" if len(chans) == 1 else "Channels"}, {"value": str(nf), "label": "Fix" if nf == 1 else "Fixes"},
        {"value": str(len(cited)), "label": "Proof Point" if len(cited) == 1 else "Proof Points"}]
    if isinstance(budget, (int, float)) and budget > 0:
        p["budget"] = {"kind": "money", "total_text": money(budget, cur), "total_label": "A Month",
                       "rows": [{"name": c["name"], "value": c.get("budget") or 0, "text": money(c.get("budget") or 0, cur)} for c in chans]}
    elif any(isinstance(c.get("share"), (int, float)) for c in chans):
        p["budget"] = {"kind": "effort", "total_text": "100%", "total_label": "Of Effort",
                       "rows": [{"name": c["name"], "value": c.get("share") or 0, "text": ""} for c in chans]}
    p["channels"] = []
    for c in chans:
        money_text = money(c.get("budget") or 0, cur) if isinstance(budget, (int, float)) and c.get("budget") else ""
        share = f"{round(100 * (c.get('budget') or 0) / budget)}% Of The Month" if money_text and budget else ""
        p["channels"].append({"rank": c["rank"], "name": c["name"], "role": c["role"], "money": money_text, "share": share,
                              "moves": c["first_moves"], "measure": c.get("measure"), "cadence": c.get("cadence"),
                              "proof": [{"id": x, "label": market.one_line(ev[x]["label"], 60), "link": ev[x].get("link", "")} for x in c.get("evidence") or [] if x in ev]})
    fitems = {x.get("id"): x for x in boards.get("items") or []}
    top = []
    for n, f in enumerate((plan.get("fixes") or [])[:3], 1):
        fi = next((fitems[x] for x in f.get("evidence") or [] if x in fitems), {})
        evd = fi.get("evidence") or {}
        item = {"rank": n, "title": f["title"], "channel": "Website", "fix": f["why"],
                "impact": min(10, 2 * fn.WEIGHT.get(fi.get("signal"), 3)) if fi else max(4, 9 - 2 * n), "effort": EFFORT.get(str(f.get("effort")), 2)}
        if evd.get("competitors_read"):
            item.update(number=f"{evd['competitors_with_it']} of {evd['competitors_read']}", number_label="Competitors Have It")
        top.append(item)
    p["top"] = top
    comps = [c for c in market.load_list(root)["competitors"] if c.get("status", "active") == "active"]
    you = market.load_json(root / "brain" / "marketing" / "you" / "funnel.json", None)
    if isinstance(you, dict) and you.get("status", "read") == "read" and comps:
        you.setdefault("checked", fn.SIGNALS)
        rs = []
        for c in comps:
            r = market.load_json(root / "brain" / "market" / c["slug"] / "funnel.json", None) or {"status": "unread"}
            r.setdefault("status", "read" if r.get("pages") else "unread")
            r.setdefault("checked", fn.SIGNALS if r.get("pages") else [])
            rs.append((c, r))
        rs = sorted(rs, key=lambda cr: cr[1]["status"] != "read")[:6]  # the read ones first, six at most so it fits a phone
        cols = [{"name": "You", "you": True, "read": True}] + [{"name": c["name"], "read": r["status"] == "read"} for c, r in rs]

        def val(r, k):
            v = fn.cell(r, k)
            return {"Yes": True, "No": False, "Not Checked": None}.get(v, "Could Not Read")
        p["compare"] = {"columns": cols, "rows": [{"label": fn.SHORT[k], "values": [val(you, k)] + [val(r, k) for _, r in rs]} for k in fn.RELEVANT[t]]}
    team = market.load_json(root / "brain" / "marketing" / "team" / "team.json", None)
    if isinstance(team, dict) and team.get("sizes"):
        s = team["sizes"]
        audit = market.load_json(root / "brain" / "marketing" / "audit.json", {}) or {}
        drafts = market.load_json(root / "brain" / "marketing" / "drafts.json", [])
        drafts = drafts.get("drafts") if isinstance(drafts, dict) else drafts
        launched = 0
        for f in (root / "brain" / "marketing" / "launch").rglob("*.pushed.json") if (root / "brain" / "marketing" / "launch").is_dir() else []:
            got = market.load_json(f, {}) or {}
            launched += len(got.get("items") or got.get("pushed") or [])
        p["line"] = [{"name": "Audit", "agents": int(s.get("audit", 0)), "made": len(audit.get("items") or []) or None, "made_label": "Findings"},
                     {"name": "Strategy", "agents": int(s.get("strategy", 0)), "made": len(chans), "made_label": "Channels"},
                     {"name": "Create", "agents": int(s.get("create", 0)), "made": len(drafts or []) or None,
                      "made_label": "Drafts" if drafts else "Not Run Yet"},
                     {"name": "Launch", "agents": 1, "made": launched or None, "made_label": "Launched" if launched else "Waits For Your Yes"}]
    rows = sorted(worklog.read_log(root), key=worklog.score)[:6]
    p["working"] = []
    for r in rows:
        v = r.get("value")
        shown = f"{v:,}" if isinstance(v, int) else (f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else v)
        p["working"].append({"id": r["id"], "who": "You" if r.get("whose") == "yours" else r.get("who"), "what": r.get("what"),
                             "metric": str(r.get("metric") or "").title(), "value": "" if v in (None, "") else shown,
                             "link": r.get("link", ""), "reused": [PRETTY.get(x, x.title()) for x in r.get("spread_to") or []]})
    steal = market.load_json(root / "brain" / "market" / "steal-first.json", {}) or {}
    p["rival_ads"] = [{"who": x.get("competitor"), "platform": "Meta" if x.get("platform") == "meta" else "Google",
                       "words": x.get("words"), "cta": x.get("cta"), "days": (x.get("evidence") or {}).get("days_running") or (x.get("evidence") or {}).get("days_shown"),
                       "live": (x.get("evidence") or {}).get("live"), "link": x.get("link")}
                      for x in steal.get("items") or [] if x.get("kind") == "ad"][:6]
    p["links"] = links
    weeks = [w for w in plan.get("weeks") or [] if isinstance(w, dict)][:4]
    if weeks:
        lane_names = {}
        for c in chans:
            k = lane_key(c["name"])
            if k and k not in lane_names:
                lane_names[k] = c["name"]
        order = list(lane_names) + ["other"]
        cells = {k: [[] for _ in weeks] for k in order}
        for wi, w in enumerate(weeks):
            for task in w.get("tasks") or []:
                text = str(task.get("do") if isinstance(task, dict) else task)
                low = text.lower()
                key = next((k for k in lane_names if any(word in low for word in CHANNEL_KEYS.get(k, (k,)))), "other")
                cells[key][wi].append(text)
        p["lanes"] = {"weeks": [f"Week {w.get('week')}" for w in weeks],
                      "rows": [{"name": lane_names.get(k, "Setup And Other"), "cells": cells[k]} for k in order]}
    p["next"] = ({"command": "/marketing-launch", "label": "Approve And Launch"} if isinstance(team, dict)
                 else {"command": "/ultramarketing", "label": "Build Your Agent Team"})
    p["footer"] = (f"Built {day} from public pages, the Meta Ad Library and the Google Ads Transparency Center. Ad run times and post "
                   "engagement are public signs, not anyone's private numbers.")
    return p


def markdown(plan: dict, ev: dict, links: list | None = None) -> str:
    cur = str(plan.get("currency") or "USD").upper()
    budget = plan.get("monthly_budget")
    out = [f"# Marketing Plan: {plan['business']['name']}", "", f"Built {plan.get('date') or market.today()}.", "", plan["summary"], ""]
    if isinstance(budget, (int, float)):
        out += [f"Monthly budget: {money(budget, cur)}", ""]
    out += ["## Your Channels, Ranked", ""]
    for c in sorted(plan["channels"], key=lambda c: c["rank"]):
        out += [f"### {c['rank']}. {c['name']}" + (f" ({money(c.get('budget') or 0, cur)} a month)" if isinstance(budget, (int, float)) else ""), "",
                f"**Role:** {c['role']}", "", f"**Why:** {c['why']}", "", "**First Moves:**", ""]
        out += [f"{i}. {m}" for i, m in enumerate(c["first_moves"], 1)]
        out += ["", f"**Measure:** {c['measure']}" + (f". **Cadence:** {c['cadence']}" if c.get("cadence") else ""), "",
                "**Proof:** " + "; ".join(f"{e} ({market.one_line(ev[e]['label'], 90)})" + (f" {ev[e]['link']}" if ev[e].get("link") else "")
                                         for e in c["evidence"]), ""]
    if plan.get("fixes"):
        out += ["## Fix These First", ""]
        out += [f"- **{f['title']}**" + (f" ({f['effort']})" if f.get("effort") else "") + f": {f['why']} Proof: {', '.join(f['evidence'])}."
                for f in plan["fixes"]]
        out.append("")
    if plan.get("weeks"):
        out += ["## The Next 30 Days", ""]
        for w in plan["weeks"]:
            out += [f"### Week {w.get('week')}: {w.get('focus') or ''}", ""] + [f"- {t}" for t in w.get("tasks") or []] + [""]
    if links:
        out += ["## Look At Their Ads", ""]
        out += [f"- {x['name']}: " + "; ".join(v for v in (f"Meta Ad Library {x['meta']}" if x["meta"] else "",
                                                           f"Google Ads Transparency Center {x['google']}" if x["google"] else "") if v) for x in links]
        out.append("")
    out += ["## Every Week", "", "A weekly check reads your connected accounts, finds which channel brought customers, and proposes budget moves. "
            "Nothing changes until you approve each move.", ""]
    return "\n".join(out)


def load_plan(root: Path):
    path = root / "brain" / "marketing" / "plan.json"
    data = market.load_json(path, None)
    if data is None:
        say(f"There is no plan yet at {path}, or it is not valid JSON. Write it as the skill shows, then run this again.")
    return path, data


def open_file(path: Path) -> bool:
    try:
        if os.name == "nt":
            os.startfile(str(path))  # noqa: S606  opens the page in their own browser
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return True
    except (OSError, AttributeError):
        return False


def main() -> int:
    if market.refuse_key_args(sys.argv[1:]):
        say(market.KEY_REFUSAL)
        return 2
    ap = market.QuietParser(description="Check and write the marketing plan.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("evidence")
    sub.add_parser("check")
    p = sub.add_parser("build")
    p.add_argument("--open", action="store_true")
    a = ap.parse_args()
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    try:
        ev = evidence(root)
        if a.cmd == "evidence":
            if not ev:
                say("No proof points yet. Run the research first (competitors, funnels), then this again.")
                return 2
            for eid, e in sorted(ev.items()):
                say(f"{eid} [{e['source']}] {market.one_line(e['who'], 30)}: {market.one_line(e['label'], 140)}")
            return 0
        path, plan = load_plan(root)
        if plan is None:
            return 2
        found = problems(plan, ev, business_type(root), rival_names(root))
        if found:
            for f in found:
                for_claude("FIX " + f)
            for_claude(f"{plural(len(found), 'thing')} to fix in {path} before the plan can be written. Fix them and run this again "
                       "before showing the owner anything; these lines are not for the owner.")
            return 1
        if a.cmd == "check":
            for_claude("the plan passes: every channel and fix stands on proof in the files. Run plan.py build --open next.")
            return 0
        plan.setdefault("date", market.today())
        folder = path.parent
        links = ad_links(root, str(plan.get("country") or "US").upper())
        import plan_page
        (folder / "plan.html").write_text(plan_page.render(page_data(root, plan, ev, links)), encoding="utf-8", newline="\n")
        (folder / "plan.md").write_text(markdown(plan, ev, links), encoding="utf-8", newline="\n")
        say(f"Wrote {folder / 'plan.html'} and {folder / 'plan.md'}.")
        if a.open:
            say("Opened the page in your browser." if open_file(folder / "plan.html") else f"Open it yourself: {folder / 'plan.html'}")
        return 0
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong ({type(exc).__name__}). Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
