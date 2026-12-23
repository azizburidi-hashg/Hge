#!/usr/bin/env python3
"""weekly.py: the weekly check. Reads what each channel spent and brought in, and proposes moving budget toward what brings customers.

Run it as: python -I <scripts>/weekly.py ... from the folder Claude Code was opened in, never from the scripts folder.

    python weekly.py run [--meta act_123] [--google 123-456-7890] [--customers customers.csv] [--days 7] [--step 20]
                         [--conversion lead] [--allow-increase]

With no options it uses what accounts.py remember saved. It READS ONLY: Meta through meta_audit.py's read function with the
read only token (META_ACCESS_TOKEN), Google Ads through gads_api.py's search with the read only robot login, and a customers
by channel file the owner exported (Google Analytics, a booking tool or a CRM). It changes nothing anywhere.

What it writes, in brain/marketing/weekly/:
  <date>.md and <date>.html   customers and cost per customer by channel, and the proposed moves
  moves-<date>.json           the proposed budget moves, in the shape marketing-launch's ad_launch.py reviews. Nothing applies
                              until the owner approves each move there with a code only they see.
It also adds this week's best result to the shared what's working log (worklog.py), so every team learns from it.

The rules are starting rules, judged against the owner's own average cost per result across the channels read:
  raise    at least 3 results and a cost per result at or under three quarters of the average
  lower    nothing after spending twice the average, or half again over the average after spending twice the average
  step     each move changes one budget by at most --step percent (20 by default), once a week
  money    moves are budget neutral: raises only use what the lowers free up, unless --allow-increase
They do not know margins, seasons or sales cycles, and the report says so. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
import market  # noqa: E402
import worklog  # noqa: E402
import accounts  # noqa: E402
from words import plural, for_claude  # noqa: E402

RAISE_RATIO, LOWER_RATIO, MIN_RESULTS, SPEND_RATIO = 0.75, 1.5, 3, 2.0
MIN_DAILY_MINOR = 100  # never propose a daily budget under 1.00 in the account's currency
CUSTOMER_COLS = ("customers", "new customers", "key events", "conversions", "leads", "bookings", "sales", "transactions", "purchases")
CHANNEL_COLS = ("channel", "session default channel group", "first user default channel group", "default channel group", "source / medium", "source")
SPEND_COLS = ("spend", "cost", "ad spend")


def say(msg: str = "") -> None:
    print(msg, flush=True)


def num(v) -> float:
    try:
        return float(str(v).replace(",", "").replace("$", "").strip() or 0)
    except ValueError:
        return 0.0


# ---------------------------------------------------------------- Meta, read only

def read_meta(account: str, days: int, conversion: str, allow_broad: bool) -> dict:
    import meta_audit as ma  # the ads kit's read only Meta reader, byte for byte
    token = ma.read_token()
    if not token:
        raise RuntimeError("There is no read only Meta key yet, so Meta was not read.")
    granted = [p.get("permission") for p in ma.graph_read("me/permissions", token).get("data", []) if p.get("status") == "granted"]
    if "ads_management" in granted and not allow_broad:
        raise RuntimeError("The Meta key for the weekly check can also change ads, so it was not used and nothing was read. "
                           "The weekly check needs a key that can only read.")
    preset = ma.DATE_PRESETS.get(days, "last_7d")
    currency = (ma.graph_read(account, token, {"fields": "currency"}).get("currency") or "USD").upper()
    ma.set_currency(currency)
    rows = ma.read_all(f"{account}/insights", token, {"date_preset": preset, "level": "adset", "limit": 200, "fields": ma.INSIGHT_FIELDS})
    adsets = {a.get("id"): a for a in ma.read_all(f"{account}/adsets", token, {"fields": ma.ADSET_FIELDS, "limit": 200})}
    camps = {c.get("id"): c for c in ma.read_all(f"{account}/campaigns", token,
                                                {"fields": "id,name,daily_budget,lifetime_budget,effective_status", "limit": 200})}
    action = ma.choose_action(rows, conversion)
    units, notes, by_campaign = [], [], {}
    for r in rows:
        a = adsets.get(r.get("adset_id")) or {}
        if a.get("effective_status", "ACTIVE") != "ACTIVE":
            continue
        spend, results = num(r.get("spend")), ma.action_total(r, action) if action else 0.0
        if num(a.get("daily_budget")):
            units.append({"platform": "meta", "level": "adset", "id": a["id"], "name": f"{r.get('campaign_name', '')} / {r.get('adset_name', '')}",
                          "budget_minor": int(num(a["daily_budget"])), "spend": spend, "results": results})
        else:
            c = by_campaign.setdefault(r.get("campaign_id"), {"spend": 0.0, "results": 0.0, "name": r.get("campaign_name", "")})
            c["spend"] += spend
            c["results"] += results
    for cid, agg in by_campaign.items():
        c = camps.get(cid) or {}
        if num(c.get("daily_budget")) and c.get("effective_status", "ACTIVE") == "ACTIVE":
            units.append({"platform": "meta", "level": "campaign", "id": cid, "name": agg["name"], "budget_minor": int(num(c["daily_budget"])),
                          "spend": agg["spend"], "results": agg["results"]})
        elif agg["spend"]:
            notes.append(f"Meta campaign {agg['name']} has a lifetime budget, so no weekly move is proposed for it.")
    return {"platform": "meta", "account": account, "currency": currency, "unit": ma.UNIT, "action": action or "none found",
            "units": units, "notes": notes}


# ---------------------------------------------------------------- Google Ads, read only

def read_google(customer: str, days: int) -> dict:
    import gads_api as ga  # the Google Ads kit's read only reader, byte for byte
    cid = ga.customer_id(customer)
    token = ga.access_token(ga.read_key())
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=days - 1)
    cur = ga.search(token, cid, "SELECT customer.currency_code FROM customer")
    currency = (ga.dig(cur[0], "customer.currencyCode", "USD") if cur else "USD").upper()
    rows = ga.search(token, cid, "SELECT campaign.id, campaign.name, campaign.status, campaign_budget.resource_name, "
                                 "campaign_budget.amount_micros, campaign_budget.explicitly_shared, metrics.cost_micros, metrics.conversions "
                                 f"FROM campaign WHERE segments.date BETWEEN '{start}' AND '{end}' AND campaign.status = 'ENABLED'")
    units, notes = [], []
    for r in rows:
        name = ga.dig(r, "campaign.name", "")
        if ga.dig(r, "campaignBudget.explicitlyShared", False):
            notes.append(f"Google campaign {name} uses a shared budget, so no move is proposed for it alone.")
            continue
        units.append({"platform": "google", "level": "budget", "id": ga.dig(r, "campaignBudget.resourceName", ""), "name": name,
                      "budget_micros": int(ga.num(ga.dig(r, "campaignBudget.amountMicros"))), "customer": cid,
                      "spend": ga.num(ga.dig(r, "metrics.costMicros")) / 1_000_000, "results": ga.num(ga.dig(r, "metrics.conversions"))})
    return {"platform": "google", "account": cid, "currency": currency, "action": "conversions", "units": units, "notes": notes}


# ---------------------------------------------------------------- customers by channel, from a file

def read_customers(path: Path) -> list:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        raise RuntimeError(f"I could not open the customers file at {path}.") from None
    # Google Analytics exports start with comment lines.
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    reader = csv.DictReader(lines)
    head = {h.lower().strip(): h for h in reader.fieldnames or []}
    ch = next((head[c] for c in CHANNEL_COLS if c in head), None) or next((v for k, v in head.items() if "channel group" in k), None)
    cu = next((head[c] for c in CUSTOMER_COLS if c in head), None)
    sp = next((head[c] for c in SPEND_COLS if c in head), None)
    if not ch or not cu:
        raise RuntimeError("The customers file needs a channel column and a customers column (or Key events, Conversions, Leads or "
                           "Bookings), so it was not read.")
    totals: dict = {}
    for row in reader:
        name = market.one_line(row.get(ch), 60)
        if not name or name.lower() in ("total", "grand total"):
            continue
        t = totals.setdefault(name, {"channel": name, "customers": 0.0, "spend": 0.0})
        t["customers"] += num(row.get(cu))
        t["spend"] += num(row.get(sp)) if sp else 0.0
    return sorted(totals.values(), key=lambda t: -t["customers"])


# ---------------------------------------------------------------- the moves

def cash(value: float, currency: str) -> str:
    sign = {"USD": "$", "CAD": "$", "AUD": "$", "NZD": "$", "GBP": chr(0xA3), "EUR": chr(0x20AC)}.get(currency, "")
    return f"{sign}{value:,.2f}" if sign else f"{value:,.2f} {currency}"


def propose(units: list, step: int, allow_increase: bool) -> tuple:
    live = [u for u in units if u["spend"] > 0]
    spend, results = sum(u["spend"] for u in live), sum(u["results"] for u in live)
    if not live or not results:
        return [], 0.0, "No results were counted in this window, so there is nothing to judge the budgets by."
    avg = spend / results
    lowers, raises = [], []
    for u in live:
        cpr = u["spend"] / u["results"] if u["results"] else None
        u["cpr"] = round(cpr, 2) if cpr else None
        if (not u["results"] and u["spend"] >= SPEND_RATIO * avg) or (cpr and cpr >= LOWER_RATIO * avg and u["spend"] >= SPEND_RATIO * avg):
            lowers.append(u)
        elif u["results"] >= MIN_RESULTS and cpr and cpr <= RAISE_RATIO * avg:
            raises.append(u)
    moves, freed = [], 0.0

    def current(u) -> float:
        return u["budget_minor"] / u.get("unit", 100) if u["platform"] == "meta" else u["budget_micros"] / 1_000_000

    for u in sorted(lowers, key=lambda u: -(u["cpr"] or 1e9)):
        old = current(u)
        new = max(old * (100 - step) / 100, MIN_DAILY_MINOR / 100)
        if new >= old:
            continue
        freed += old - new
        cur = u.get("currency", "USD")
        moves.append((u, old, new, f"{cash(u['spend'], cur)} spent, {plural(u['results'], 'result')}"
                      + (f" at {cash(u['cpr'], cur)} each" if u["cpr"] else "") + f", against your average of {cash(avg, cur)} a result"))
    room = freed if not allow_increase else float("inf")
    for u in sorted(raises, key=lambda u: u["cpr"]):
        old = current(u)
        want = old * step / 100
        give = min(want, room)
        if give < 0.5:
            continue
        room -= give
        cur = u.get("currency", "USD")
        moves.append((u, old, old + give, f"{cash(u['spend'], cur)} spent, {plural(u['results'], 'result')} at {cash(u['cpr'], cur)} each, "
                      f"against your average of {cash(avg, cur)} a result"))
    note = ""
    if raises and not lowers and not allow_increase:
        note = ("Some budgets are earning well, but nothing is costing enough to take money from, and the moves never add spend on "
                "their own. Say how much more you want to spend and the winners can be raised.")
    return moves, avg, note


def change_record(n: int, u: dict, old: float, new: float, why: str, currency: str, unit: int) -> dict:
    rec = {"id": f"M{n:02d}", "kind": "budget", "platform": u["platform"], "name": u["name"], "currency": currency, "why": why,
           "from": round(old, 2), "to": round(new, 2), "per": "day"}
    if u["platform"] == "meta":
        rec.update({"level": u["level"], "target_id": u["id"], "field": "daily_budget",
                    "from_minor": u["budget_minor"], "to_minor": int(round(new * unit))})
    else:
        rec.update({"customer": u["customer"], "budget_resource": u["id"], "from_micros": u["budget_micros"],
                    "to_micros": int(round(new * 100)) * 10_000})
    return rec


def write_html(path: Path, report: dict) -> None:
    import plan as pl
    e = pl.esc
    cur = report["currency"]
    h = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
         "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'\">",
         f"<title>Weekly Check, {e(report['date'])}</title><style>{pl.CSS}</style></head><body><main class=\"wrap\">",
         f'<div class="top"><span><b>Weekly Check</b> &middot; last {e(report["days"])} days</span><span class="nowrap">{e(report["date"])}</span></div>',
         f"<h1>{e(report['headline'])}</h1><section class=\"stats\">"]
    stats = [(pl.money(report["spend"], cur), "Ad Spend"), (f"{report['results']:g}", "Result From Ads" if report["results"] == 1 else "Results From Ads"),
             (pl.money(report["average"], cur) if report["average"] else "None Yet", "Cost Per Result"),
             (str(len(report["moves"])), "Move Proposed" if len(report["moves"]) == 1 else "Moves Proposed")]
    h += [f'<div class="stat"><div class="v">{e(v)}</div><div class="k">{e(k)}</div></div>' for v, k in stats]
    h.append("</section>")
    if report["moves"]:
        h.append('<h2>Moves For Your Yes</h2><section class="card">')
        for m in report["moves"]:
            arrow = "Raise" if m["to"] > m["from"] else "Lower"
            h.append(f'<div class="fix"><div><h4>{e(m["id"])} &middot; {e(arrow)} {e(m["name"])}</h4><p>{e(m["why"])}</p></div>'
                     f'<span class="pill{" up" if arrow == "Raise" else ""}">{e(pl.money(m["from"], cur))} to {e(pl.money(m["to"], cur))} a day</span></div>')
        h.append("</section>")
    if report["channels"]:
        h.append('<h2>Customers By Channel</h2><section class="card">')
        for c in report["channels"]:
            cost = f" &middot; {e(pl.money(c['spend'] / c['customers'], cur))} each" if c.get("spend") and c.get("customers") else ""
            h.append(f'<div class="fix"><div><h4>{e(c["channel"])}</h4><p>{e(plural(c["customers"], "customer"))}{cost}</p></div><span></span></div>')
        h.append("</section>")
    if report["units"]:
        h.append('<h2>Every Budget Read</h2><section class="card">')
        for u in report["units"]:
            cpr = (pl.money(u["cpr"], cur) + " each") if u.get("cpr") else "no cost per result yet"
            h.append(f'<div class="fix"><div><h4>{e(u["platform"].title())} &middot; {e(u["name"])}</h4>'
                     f'<p>{e(pl.money(u["spend"], cur))} spent, {e(plural(u["results"], "result"))}, {e(cpr)}</p></div><span></span></div>')
        h.append("</section>")
    h.append(f'<footer>Read only. Nothing was changed. {e(" ".join(report["notes"]))}</footer></main></body></html>')
    path.write_text("\n".join(h), encoding="utf-8", newline="\n")


def cmd_run(a) -> int:
    root = market.business_folder_or_stop()
    if root is None:
        return 3
    keep = accounts.remembered()
    meta, google, customers = a.meta or keep.get("meta"), a.google or keep.get("google"), a.customers or keep.get("customers")
    if not (meta or google or customers):
        say("Nothing is connected for the weekly check yet: it needs your Meta ad account, Google Ads or a customers file.")
        for_claude("offer step 5 of the marketing skill (connect their accounts), then run this again.")
        return 2
    sources, notes, units = [], [], []
    for label, fn in (("Meta", (lambda: read_meta(meta, a.days, a.conversion, a.allow_broad_token)) if meta else None),
                      ("Google Ads", (lambda: read_google(google, a.days)) if google else None)):
        if not fn:
            continue
        try:
            got = fn()
        except RuntimeError as exc:
            notes.append(f"{label}: {exc}")
            say(f"{label}: {exc}")
            continue
        except Exception as exc:  # any read problem stops that source only
            # Meta's reader raises Stop with a plain sentence; anything else is named, never dumped.
            notes.append(f"{label}: {exc}" if type(exc).__name__ == "Stop" else f"{label} could not be read ({type(exc).__name__}).")
            say(notes[-1])
            continue
        sources.append(got)
        notes += got["notes"]
        units += [dict(u, currency=got["currency"], unit=got.get("unit", 100)) for u in got["units"]]
    currencies = {s["currency"] for s in sources}
    moves_raw, avg, note = [], 0.0, ""
    if len(currencies) > 1:
        notes.append("Meta and Google bill in different currencies here, so each is judged on its own.")
        for s in sources:
            mv, _, nt = propose([u for u in units if u["platform"] == s["platform"]], a.step, a.allow_increase)
            moves_raw += mv
            note = note or nt
    elif units:
        moves_raw, avg, note = propose(units, a.step, a.allow_increase)
    if note:
        notes.append(note)
    currency = next(iter(currencies), "USD")
    moves = [change_record(i, u, old, new, why, u["currency"], u.get("unit", 100)) for i, (u, old, new, why) in enumerate(moves_raw, 1)]
    channels = []
    for s in sources:
        sp = sum(u["spend"] for u in s["units"])
        rs = sum(u["results"] for u in s["units"])
        channels.append({"channel": "Meta ads" if s["platform"] == "meta" else "Google Ads", "customers": rs, "spend": sp, "counted_as": s["action"]})
    if customers:
        try:
            channels += read_customers(Path(customers))
        except RuntimeError as exc:
            notes.append(str(exc))
            say(str(exc))
    spend, results = sum(u["spend"] for u in units), sum(u["results"] for u in units)
    best = sorted([c for c in channels if c["customers"]], key=lambda c: (-(c["customers"]), -(c.get("spend") or 0)))
    headline = (f"{best[0]['channel']} brought the most customers this week: {best[0]['customers']:g}." if best
                else "No customers were counted this week from what is connected.")
    if moves:
        headline += f" {len(moves)} budget move{'s wait' if len(moves) != 1 else ' waits'} for your yes."
    today = market.today()
    report = {"date": today, "days": a.days, "currency": currency, "spend": round(spend, 2), "results": results,
              "average": round(spend / results, 2) if results else 0, "headline": headline, "channels": channels,
              "units": units, "moves": moves, "notes": notes}
    folder = root / "brain" / "marketing" / "weekly"
    folder.mkdir(parents=True, exist_ok=True)
    market.save_json(folder / f"{today}.json", report)
    market.save_json(folder / f"moves-{today}.json", {"kind": "changes", "date": today, "source": "weekly check", "changes": moves})
    md = [f"# Weekly Check, {today}", "", headline, "", f"Read only, last {a.days} days. Nothing was changed.", "", "## Customers By Channel", ""]
    md += [f"- {c['channel']}: {plural(c['customers'], 'customer')}" + (f", {cash(c['spend'], currency)} spent" if c.get("spend") else "") for c in channels] or ["- Nothing read."]
    md += ["", "## Moves For Your Yes", ""]
    md += [f"- {m['id']} {m['name']} ({m['platform'].title()}): {cash(m['from'], m['currency'])} to {cash(m['to'], m['currency'])} a day. {m['why']}." for m in moves] or ["- No moves this week."]
    md += ["", "These are starting rules against your own average. They do not know your margins, your season or your sales cycle."]
    md += [""] + [f"Note: {n}" for n in notes]
    (folder / f"{today}.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    write_html(folder / f"{today}.html", report)
    winners = sorted([u for u in units if u["results"] >= MIN_RESULTS and u.get("cpr")], key=lambda u: u["cpr"])
    if winners:
        w = winners[0]
        got = worklog.add(root, {"channel": "meta-ads" if w["platform"] == "meta" else "google-ads", "whose": "yours", "who": "you",
                                 "what": f"Your best {w['platform'].title()} budget this week: {market.one_line(w['name'], 120)}",
                                 "metric": "cost per result", "value": w["cpr"], "source": f"weekly check {today}", "link": "", "words": ""})
        say(f"Logged this week's best result as {got['id']} in the what's working log.")
    say(headline)
    for m in moves:
        say(f"  {m['id']} {m['name']}: {m['from']:.2f} to {m['to']:.2f} {m['currency']} a day. {m['why']}")
    for n in notes:
        say("Note: " + n)
    say(f"Wrote {folder / (today + '.html')} and {folder / ('moves-' + today + '.json')}. Nothing was changed.")
    return 0


def main() -> int:
    if market.refuse_key_args(sys.argv[1:]):
        say(market.KEY_REFUSAL)
        return 2
    ap = market.QuietParser(description="The weekly check. Reads only.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--meta")
    p.add_argument("--google")
    p.add_argument("--customers")
    p.add_argument("--days", type=int, default=7, choices=[7, 14, 28, 30])
    p.add_argument("--step", type=int, default=20)
    p.add_argument("--conversion")
    p.add_argument("--allow-increase", action="store_true")
    p.add_argument("--allow-broad-token", action="store_true")
    a = ap.parse_args()
    if not 5 <= a.step <= 50:
        say("--step is between 5 and 50 percent.")
        return 2
    try:
        return cmd_run(a)
    except Exception as exc:  # a stranger should never see a stack trace
        say(f"Something went wrong ({type(exc).__name__}). Nothing was changed. Tell me what you were doing and I will look.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
