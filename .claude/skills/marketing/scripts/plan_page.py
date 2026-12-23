#!/usr/bin/env python3
"""plan_page.py: draw the marketing plan as one self-contained visual page. Standard library only. It shares report_page.py with
the Scale kit (the same file, byte for byte), so both read as one product: the score ring, the meters, the competitor matrix,
the library links and the next command. This file adds what a plan needs: the money split, the ranked channels, the
assembly line, the what's working board, the rival ad cards and the four week lanes.

    import plan_page; html = plan_page.render(data)      plan.py builds the data from the run's own files

THE DATA CONTRACT. Every key is optional except business. A section with no data is not drawn, and no number is made up.

    {"business": "...", "host": "...", "date": "Dec 7, 2026", "type": "Local Service Business",
     "hero": {"headline": "...", "sub": "...", "score": 64, "score_label": "Funnel"},
     "kpis": [{"value": "$1,500", "label": "Monthly Budget"}],                               four at most
     "budget": {"kind": "money" or "effort", "rows": [{"name": "Meta ads", "value": 900, "text": "$900", "share": 60}]},
     "channels": [{"rank": 1, "name": "...", "role": "...", "money": "$900", "share": "60%", "moves": ["..."],
                   "proof": [{"id": "S01", "label": "...", "link": "https://..."}], "measure": "...", "cadence": "..."}],
     "top": [...],  "compare": {...},  "links": [...],  "next": {...}       as in report_page.py
     "line": [{"name": "Audit", "agents": 24, "made": 31, "made_label": "Findings"}],           four stages, real counts
     "working": [{"id": "W004", "who": "You", "what": "...", "metric": "cost per result", "value": "$15",
                  "link": "https://...", "reused": ["Instagram", "Email", "Blog"]}],
     "rival_ads": [{"who": "...", "platform": "Meta", "words": "...", "cta": "Book now", "days": 212, "live": true, "link": "https://..."}],
     "lanes": {"weeks": ["Week 1", ...], "rows": [{"name": "Email", "cells": [["task"], [], ["task"], []]}]},
     "footer": "one line"}

Every value is escaped. Inline SVG and CSS only, no requests, no scripts. Prints to PDF and reads at 390 and 1440 wide.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_page as rp  # noqa: E402  shared with the Scale kit, byte for byte

e = rp.e
PALETTE = ["#1f9d4c", "#0071e3", "#c46a00", "#8e44ad", "#d70015", "#00a3a3", "#6e6e73", "#b58900", "#3a3a3c", "#ff6f91"]

CSS = rp.CSS + """
.kpis{display:grid;gap:14px;margin-top:14px}
.kpi{padding:18px 20px}.kpi .v{font-size:26px;font-weight:700;letter-spacing:-.01em}.kpi .l{font-size:13px;color:var(--text2)}
.split{padding:24px}
.stack{display:flex;height:28px;border-radius:10px;overflow:hidden;background:var(--control)}
.stack i{display:block;height:100%}
.splitrows{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px 24px;margin-top:18px}
.sr{display:flex;align-items:center;gap:10px;min-width:0}
.sw{width:12px;height:12px;border-radius:4px;flex:none}
.sr .n{font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1;min-width:0}
.sr .v{font-size:17px;font-weight:700;white-space:nowrap}.sr .p{font-size:13px;color:var(--text2);white-space:nowrap;width:40px;text-align:right}
.donutwrap{display:grid;grid-template-columns:200px 1fr;gap:28px;align-items:center}
.ch{display:grid;grid-template-columns:56px 1fr 170px;gap:20px;padding:24px;align-items:start}
.ch>div{min-width:0}.chips .chip{max-width:100%}
.ch .n{font-size:34px;font-weight:700;line-height:1}
.ch h3{font-size:22px;font-weight:600;letter-spacing:-.01em;margin:0 0 4px}
.ch .role{font-size:15px;color:var(--text2);margin:0 0 12px}
.ch ol{margin:0;padding-left:20px;font-size:15px}.ch ol li{margin-bottom:6px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.chip{display:inline-flex;align-items:center;gap:6px;max-width:100%;min-width:0;overflow:hidden;height:28px;padding:0 10px;border-radius:999px;
background:var(--ground);font-size:12px;color:var(--text2);text-decoration:none}
.chip b{color:var(--text);font-weight:600}.chip em{font-style:normal;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.ch .side .v{font-size:30px}
.ch .kv{font-size:13px;color:var(--text2);margin-top:10px}.ch .kv b{display:block;color:var(--text);font-size:15px;font-weight:500}
.line{display:grid;grid-template-columns:repeat(4,1fr);gap:0;padding:0}
.stage{padding:22px 20px;position:relative;border-right:1px solid var(--sep)}
.stage:last-child{border-right:0}
.stage .sn{font-size:13px;font-weight:600;color:var(--good)}
.stage .ag{font-size:40px;font-weight:700;letter-spacing:-.02em;line-height:1.1}
.stage .al{font-size:13px;color:var(--text2)}
.stage .mk{margin-top:14px;font-size:22px;font-weight:700}
.stage .ml{font-size:13px;color:var(--text2)}
.stage .arrow{position:absolute;right:-11px;top:34px;width:22px;height:22px;border-radius:50%;background:var(--card);
box-shadow:0 0 0 1px var(--sep);display:flex;align-items:center;justify-content:center;z-index:1}
.wins{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}
.win{padding:20px;display:flex;flex-direction:column;gap:8px;min-width:0}
.win .tag{font-size:13px;color:var(--text2);display:flex;gap:8px;align-items:center}
.win .tag .you{color:var(--good);font-weight:600}
.win .big{font-size:30px;font-weight:700;letter-spacing:-.02em;line-height:1.1}
.win .ml{font-size:13px;color:var(--text2)}
.win .w{font-size:17px;font-weight:500}
.reuse{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:4px}
.reuse .to{font-size:13px;color:var(--text3)}
.reuse span.c{height:26px;display:inline-flex;align-items:center;padding:0 10px;border-radius:999px;background:var(--goodtint);color:var(--good);font-size:12px;font-weight:600}
.ads{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.ad{overflow:hidden;display:flex;flex-direction:column;min-width:0}
.ad .hd{display:flex;align-items:center;gap:10px;padding:14px 16px 10px}
.ad .hd .av{width:32px;height:32px;font-size:13px}
.ad .hd .nm{font-size:15px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ad .hd .pf{font-size:12px;color:var(--text3)}
.ad .body{padding:0 16px 12px;font-size:15px;flex:1}
.ad .img{height:96px;background:linear-gradient(0deg,#ececf0,#f6f6f8);display:flex;align-items:center;justify-content:center}
.ad .img b{font-size:34px;font-weight:700;color:var(--text)}.ad .img span{font-size:13px;color:var(--text2);margin-left:6px}
.ad .ft{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px 16px;border-top:1px solid var(--sep)}
.ad .cta{height:32px;display:inline-flex;align-items:center;padding:0 12px;border-radius:8px;background:var(--control);font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:60%}
.ad .live{font-size:12px;color:var(--good);font-weight:600;white-space:nowrap}.ad .ended{font-size:12px;color:var(--text3);white-space:nowrap}
.ad a.lk{font-size:13px;color:var(--text2);text-decoration:none}
.lanes{padding:0;overflow:hidden}
.lanes .lh,.lanes .lr{display:grid;grid-template-columns:170px repeat(4,1fr)}
.lanes .lh div{padding:14px 12px;font-size:13px;font-weight:600;color:var(--text2);border-bottom:1px solid var(--sep)}
.lanes .lr{border-bottom:1px solid var(--sep)}.lanes .lr:last-child{border-bottom:0}
.lanes .ln{padding:14px 12px;font-size:15px;font-weight:600;display:flex;gap:8px;align-items:flex-start;min-width:0}
.lanes .ln span{min-width:0;overflow:hidden;text-overflow:ellipsis}
.lanes .cl{padding:10px 8px;border-left:1px solid var(--sep);min-width:0}
.lanes .tk{display:block;border-radius:8px;padding:8px 10px;font-size:13px;line-height:1.35;margin-bottom:6px}
.lanes .mw{display:none}
@media (max-width:860px){.kpis{grid-template-columns:repeat(2,1fr)!important}.ch{grid-template-columns:44px 1fr}.ch .side{grid-column:2;text-align:left}
.line{grid-template-columns:1fr 1fr}.stage:nth-child(2){border-right:0}.stage:nth-child(-n+2){border-bottom:1px solid var(--sep)}.stage .arrow{display:none}
.ads{grid-template-columns:1fr 1fr}.donutwrap{grid-template-columns:1fr;justify-items:center}}
@media (max-width:640px){.wins,.ads{grid-template-columns:1fr}.split{padding:18px}.ch{padding:18px;gap:12px}.ch h3{font-size:19px}
.kpi .v{font-size:22px}.stage .ag{font-size:32px}
.lanes .lh{display:none}.lanes .lr{grid-template-columns:1fr}.lanes .cl{border-left:0;padding:0 12px 6px}.lanes .cl:empty{display:none}
.lanes .mw{display:block;font-size:12px;font-weight:600;color:var(--text3);margin:4px 0}}
@media print{.ad,.win,.ch{break-inside:avoid}}
"""


def kpis(p):
    ks = [k for k in p.get("kpis") or [] if k.get("value") not in (None, "")][:4]
    if not ks:
        return ""
    return f'<div class="kpis" style="grid-template-columns:repeat({len(ks)},1fr)">' + "".join(f'<div class="card kpi"><div class="v num">{e(k["value"])}</div><div class="l">{e(k["label"])}</div></div>'
                                          for k in ks) + "</div>"


def donut(rows) -> str:
    total = sum(r["value"] for r in rows) or 1
    r, w, c = 70, 26, 2 * math.pi * 70
    out, off = [], 0.0
    for i, row in enumerate(rows):
        seg = c * row["value"] / total
        out.append(f'<circle cx="100" cy="100" r="{r}" fill="none" stroke="{PALETTE[i % len(PALETTE)]}" stroke-width="{w}" '
                   f'stroke-dasharray="{seg:.2f} {c:.2f}" stroke-dashoffset="{-off:.2f}" transform="rotate(-90 100 100)"/>')
        off += seg
    return (f'<svg width="200" height="200" viewBox="0 0 200 200" role="img" aria-label="Budget split">'
            f'<circle cx="100" cy="100" r="{r}" fill="none" stroke="#e8e8ed" stroke-width="{w}"/>{"".join(out)}</svg>')


def budget(p):
    b = p.get("budget") or {}
    rows = [r for r in b.get("rows") or [] if isinstance(r.get("value"), (int, float)) and r["value"] > 0]
    if not rows:
        return ""
    title = "Where The Money Goes" if b.get("kind") == "money" else "Share Of Effort"
    total = sum(r["value"] for r in rows)
    legend = "".join(f'<div class="sr"><i class="sw" style="background:{PALETTE[i % len(PALETTE)]}"></i><span class="n">{e(r["name"])}</span>'
                     f'<span class="v num">{e(r.get("text") or "")}</span><span class="p num">{round(100 * r["value"] / total)}%</span></div>'
                     for i, r in enumerate(rows))
    center = (f'<div style="position:relative;width:200px;height:200px">{donut(rows)}<div style="position:absolute;inset:0;display:flex;'
              f'flex-direction:column;align-items:center;justify-content:center"><b class="num" style="font-size:26px">{e(b.get("total_text") or "")}</b>'
              f'<span style="font-size:13px;color:var(--text2)">{e(b.get("total_label") or "")}</span></div></div>')
    return (f'<section><h2>{title}</h2><div class="card split"><div class="donutwrap">{center}<div><div class="stack">'
            + "".join(f'<i style="width:{100 * r["value"] / total:.2f}%;background:{PALETTE[i % len(PALETTE)]}"></i>' for i, r in enumerate(rows))
            + f'</div><div class="splitrows">{legend}</div></div></div></div></section>')


def channel_cards(p):
    cs = p.get("channels") or []
    if not cs:
        return ""
    out = ['<section><h2>Your Channels, Ranked</h2><div class="top">']
    for c in cs:
        color = PALETTE[(int(c.get("rank") or 1) - 1) % len(PALETTE)]
        moves = "".join(f"<li>{e(m)}</li>" for m in (c.get("moves") or [])[:4])
        chips = "".join((f'<a class="chip" href="{e(x["link"])}" rel="noopener noreferrer">' if rp.safe_link(x.get("link")) else '<span class="chip">')
                        + f'<b>{e(x.get("id"))}</b><em>{e(x.get("label"))}</em>' + ("</a>" if rp.safe_link(x.get("link")) else "</span>")
                        for x in (c.get("proof") or [])[:4])
        side = ""
        if c.get("money"):
            side += f'<div class="v num">{e(c["money"])}</div><div class="vl">{e(c.get("share") or "")}</div>'
        if c.get("measure"):
            side += f'<div class="kv">Measure<b>{e(c["measure"])}</b></div>'
        if c.get("cadence"):
            side += f'<div class="kv">Cadence<b>{e(c["cadence"])}</b></div>'
        out.append(f'<div class="card ch"><div class="n num" style="color:{color}">{e(c.get("rank"))}</div><div><h3>{e(c.get("name"))}</h3>'
                   f'<p class="role">{e(c.get("role"))}</p><ol>{moves}</ol><div class="chips">{chips}</div></div><div class="side">{side}</div></div>')
    out.append("</div></section>")
    return "".join(out)


ARROW = '<svg width="10" height="10" viewBox="0 0 10 10"><path d="M3 1l4 4-4 4" fill="none" stroke="#86868b" stroke-width="1.6"/></svg>'


def line(p):
    st = [s for s in p.get("line") or [] if isinstance(s.get("agents"), int)]
    if len(st) < 2:
        return ""
    out = ['<section><h2>Your Agent Team</h2><div class="card line">']
    for i, s in enumerate(st):
        made = (f'<div class="mk num">{e(s["made"])}</div><div class="ml">{e(s.get("made_label"))}</div>' if s.get("made") not in (None, "")
                else f'<div class="mk" style="font-size:15px;color:var(--text3)">{e(s.get("made_label") or "Not Run Yet")}</div>')
        arrow = f'<span class="arrow">{ARROW}</span>' if i < len(st) - 1 else ""
        out.append(f'<div class="stage"><div class="sn">{i + 1}. {e(s["name"])}</div><div class="ag num">{s["agents"]}</div>'
                   f'<div class="al">{"Agent" if s["agents"] == 1 else "Agents"}</div>{made}{arrow}</div>')
    out.append("</div></section>")
    return "".join(out)


def working(p):
    ws = p.get("working") or []
    if not ws:
        return ""
    out = ['<section><h2>What Is Working</h2><div class="wins">']
    for n, w in enumerate(ws[:6], 1):
        who = '<span class="you">You</span>' if w.get("who") == "You" else e(w.get("who"))
        reuse = ""
        if w.get("reused"):
            reuse = '<div class="reuse"><span class="to">Reused In</span>' + "".join(f'<span class="c">{e(x)}</span>' for x in w["reused"]) + "</div>"
        link = f'<a class="chip" href="{e(w["link"])}" rel="noopener noreferrer"><b>See It</b></a>' if rp.safe_link(w.get("link")) else ""
        out.append(f'<div class="card win"><div class="tag"><b class="num">{n}.</b> {who} <span>{e(w.get("id"))}</span></div>'
                   + (f'<div class="big num">{e(w["value"])}</div><div class="ml">{e(w.get("metric"))}</div>' if w.get("value") not in (None, "") else "")
                   + f'<div class="w">{e(w.get("what"))}</div>{reuse}{link}</div>')
    out.append("</div></section>")
    return "".join(out)


def rival_ads(p):
    ads = p.get("rival_ads") or []
    if not ads:
        return ""
    out = ['<section><h2>Their Longest Running Ads</h2><div class="ads">']
    for a in ads[:6]:
        state = '<span class="live">Live</span>' if a.get("live") else ('<span class="ended">Ended</span>' if a.get("live") is False else "")
        days = (f'<div class="img"><b class="num">{e(a["days"])}</b><span>{"Day" if a["days"] == 1 else "Days"} Running</span></div>'
                if isinstance(a.get("days"), int) else "")
        foot = (f'<span class="cta">{e(a["cta"])}</span>' if a.get("cta") else "<span></span>")
        foot += state or (f'<a class="lk" href="{e(a["link"])}" rel="noopener noreferrer">See It</a>' if rp.safe_link(a.get("link")) else "")
        out.append(f'<div class="card ad"><div class="hd"><span class="av">{e(rp.initial(a.get("who")))}</span><div style="min-width:0">'
                   f'<div class="nm">{e(a.get("who"))}</div><div class="pf">{e(a.get("platform"))}</div></div></div>'
                   + (f'<div class="body">{e(a["words"])}</div>' if a.get("words") else "")
                   + f'{days}<div class="ft">{foot}</div></div>')
    out.append("</div></section>")
    return "".join(out)


def lanes(p):
    ln = p.get("lanes") or {}
    rows = [r for r in ln.get("rows") or [] if any(r.get("cells") or [])]
    weeks = ln.get("weeks") or []
    if not rows or not weeks:
        return ""
    out = ['<section><h2>The Next 30 Days</h2><div class="card lanes"><div class="lh"><div></div>' + "".join(f"<div>{e(w)}</div>" for w in weeks[:4]) + "</div>"]
    n = 0
    for i, r in enumerate(rows):
        color = r.get("color") or PALETTE[i % len(PALETTE)]
        cells = []
        for wi, tasks in enumerate((r.get("cells") or [])[:4]):
            items = []
            for t in tasks:
                n += 1
                items.append(f'<span class="tk" style="background:{color}1a"><b class="num" style="color:{color}">{n}.</b> {e(t)}</span>')
            mw = ('<span class="mw">' + e(weeks[wi]) + "</span>") if items else ""
            cells.append(f'<div class="cl">{mw}{"".join(items)}</div>')
        out.append(f'<div class="lr"><div class="ln"><i class="sw" style="background:{color};margin-top:5px"></i><span>{e(r["name"])}</span></div>{"".join(cells)}</div>')
    out.append("</div></section>")
    return "".join(out)


def render(p: dict) -> str:
    title = f'Marketing Plan: {p.get("business") or ""}'
    parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'\">",
             f'<title>{e(title)}</title><style>{CSS}</style></head><body><main>',
             f'<div class="bar"><b>Marketing Plan</b><span class="num">{e(p.get("host"))}, {e(p.get("date"))}</span></div>',
             rp.hero(p), kpis(p), budget(p), channel_cards(p), rp.top(p), line(p), working(p), rival_ads(p), rp.links(p),
             rp.compare(p), lanes(p), rp.nxt(p)]
    if p.get("footer"):
        parts.append(f'<footer>{e(p["footer"])}</footer>')
    parts.append("</main></body></html>")
    return "".join(parts)
