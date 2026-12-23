#!/usr/bin/env python3
"""report_page.py: draw one self-contained report page from one dict. Standard library only. No external requests: every
chart is inline SVG or plain HTML, the one picture is a data URI, and the fonts are the ones already on the computer.

    python report_page.py page.json report.html        draw a page from a saved page.json
    import report_page; html = report_page.render(page)

THE DATA CONTRACT. Every key is optional except business; a section with no data is not drawn, and no number is made up.

    {"kind": "Marketing Audit", "business": "Brightside Dental", "host": "brightside.example", "date": "Dec 7, 2026", "type": "Local Service",
     "hero": {"headline": "ten words or fewer", "sub": "one sentence", "score": 62, "score_label": "Overall",
              "screenshot": "data:image/jpeg;base64,..." or null},
     "channels": [{"name": "Website", "score": 55, "status": "Needs Work", "fixes": 3}],      score null means Not Checked
     "ranks": [{"search": "teeth whitening plano", "position": 3, "total": 8,
                "rows": [{"position": 1, "name": "Lakeside Family Dental", "you": false, "rival": true}]}],
     "top": [{"rank": 1, "title": "...", "channel": "Website", "number": "2 of 3", "number_label": "Competitors Book Online",
              "before": "current text, if any", "after": "proposed text, if any", "impact": 8, "effort": 1, "fix": "..."}],
                                                                       impact is 1 to 10, effort 1 (quick) to 3 (ongoing)
     "compare": {"columns": [{"name": "...", "you": true, "read": true}],
                 "rows": [{"label": "Online Booking", "values": [true, false, "Could Not Read", null, 3]}]},
                                                                       true, false, a number, "Could Not Read", or null for Not Checked
     "groups": [{"channel": "SEO", "items": [{"n": 4, "title": "...", "fix": "..."}]}],
     "plan": [{"week": "Week 1", "items": [{"channel": "Website", "do": "..."}]}],
     "links": [{"name": "...", "meta": "https://...", "google": "https://..."}],
     "blind": [{"what": "...", "loss": "...", "unlock": "..."}],
     "next": {"command": "/scale-team", "label": "Build Your Agent Team"},
     "footer": "one line"}

Every value is escaped. The page prints to PDF cleanly and reads at 390 and 1440 wide.
"""
from __future__ import annotations

import html
import json
import math
import re
import sys
from pathlib import Path

GOOD, WARN, BAD, MUTED, ACCENT = "#1f9d4c", "#c46a00", "#d70015", "#aeaeb2", "#1f9d4c"
STATE_COLOR = {"Good": GOOD, "Needs Work": WARN, "Broken": BAD, "Not Checked": MUTED, "Partly Checked": "#8e8e93"}

CSS = """
:root{--ground:#f5f5f7;--card:#fff;--text:#1d1d1f;--text2:#6e6e73;--text3:#86868b;--sep:rgba(0,0,0,.07);--control:#e8e8ed;
--good:#1f9d4c;--goodtint:#e7f6ec;--warn:#c46a00;--warntint:#fff4e5;--bad:#d70015;--badtint:#fdecee;--muted:#aeaeb2;--r:16px}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0;background:var(--ground);color:var(--text);font:15px/1.5 Geist,-apple-system,"SF Pro Text","Segoe UI",system-ui,sans-serif}
main{max-width:1040px;margin:0 auto;padding:28px 32px 64px}
.num{font-variant-numeric:tabular-nums}
.bar{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:var(--text2);padding-bottom:20px}
.bar b{color:var(--text);font-size:15px;font-weight:600}
.card{background:var(--card);border-radius:var(--r);box-shadow:0 1px 2px rgba(0,0,0,.04)}
section{margin-top:40px}
h2{font-size:24px;font-weight:700;letter-spacing:-.01em;margin:0 0 14px}
.hero{display:grid;grid-template-columns:1fr 440px;gap:32px;padding:32px;align-items:center}
.hero.noshot{grid-template-columns:1fr}
.who{font-size:15px;color:var(--text2);margin-bottom:6px}
.hero h1{font-size:40px;line-height:1.1;letter-spacing:-.025em;font-weight:700;margin:0 0 10px}
.sub{font-size:17px;color:var(--text2);margin:0 0 22px;max-width:560px}
.scorerow{display:flex;align-items:center;gap:18px}
.scorerow .lbl{font-size:13px;color:var(--text2)}
.scorerow .big{font-size:17px;font-weight:600}
.shot{border-radius:12px;overflow:hidden;border:1px solid var(--sep);background:#fbfbfd}
.shot .chrome{height:28px;display:flex;align-items:center;gap:6px;padding:0 10px;border-bottom:1px solid var(--sep);background:#f2f2f5}
.shot .chrome i{width:9px;height:9px;border-radius:50%;background:#d1d1d6;display:block}
.shot .chrome span{margin-left:10px;font-size:11px;color:var(--text3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.shot img{display:block;width:100%;height:auto;max-height:300px;object-fit:cover;object-position:top}
.chan{padding:8px 24px}
.crow{display:grid;grid-template-columns:190px 1fr 64px 76px;gap:16px;align-items:center;min-height:56px;border-bottom:1px solid var(--sep)}
.crow:last-child{border-bottom:0}
.crow .nm{font-size:17px;font-weight:500}
.crow .note{font-size:12px;font-weight:400;color:var(--text3);line-height:1.3;margin-top:2px}
.track{height:12px;border-radius:999px;background:var(--control);overflow:hidden}
.track i{display:block;height:100%;border-radius:999px}
.crow .sc{font-size:26px;font-weight:700;text-align:right}
.crow .nc{font-size:15px;font-weight:600;color:var(--text3);text-align:right;white-space:nowrap}
.crow .fx{font-size:13px;color:var(--text2);text-align:right;white-space:nowrap}
.ranks{padding:8px 24px}
.rk{display:grid;grid-template-columns:150px 1fr;gap:24px;align-items:center;padding:18px 0;border-bottom:1px solid var(--sep)}
.rk:last-child{border-bottom:0}
.rk .pos{font-size:34px;font-weight:700;letter-spacing:-.02em;line-height:1;white-space:nowrap}
.rk .pos .nf{font-size:22px;color:var(--bad)}
.rk .pos small{font-size:15px;font-weight:500;color:var(--text2)}
.rk .q{font-size:15px;color:var(--text2);margin-top:6px}
.ladder{display:flex;gap:6px}
.ladder div{flex:1;min-width:0}
.ladder b{display:flex;align-items:center;justify-content:center;height:40px;border-radius:10px;background:var(--control);color:var(--text3);font-size:15px;font-weight:600}
.ladder .r b{background:#3a3a3c;color:#fff}
.ladder .y b{background:var(--good);color:#fff}
.ladder span{display:block;font-size:12px;color:var(--text3);text-align:center;margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ladder .y span{color:var(--good);font-weight:600}
.ladder .r span{color:var(--text)}
.ladder .out b{background:var(--badtint);color:var(--bad)}
.top{display:grid;gap:14px}
.tc{display:grid;grid-template-columns:56px 1fr 190px;gap:20px;padding:24px;align-items:start}
.tc .n{font-size:34px;font-weight:700;color:var(--good);line-height:1}
.tc h3{font-size:22px;font-weight:600;letter-spacing:-.01em;margin:0 0 6px;line-height:1.25}
.tc .ch{font-size:13px;color:var(--text2);margin-bottom:12px}
.tc .fix{font-size:15px;margin:0}
.tc .before{font-size:13px;color:var(--text2);background:var(--ground);border-radius:10px;padding:8px 12px;margin:0 0 10px}
.tc .before b{color:var(--text);font-weight:600}
.side{text-align:right}
.side .v{font-size:30px;font-weight:700;letter-spacing:-.02em;line-height:1.1}
.side .vl{font-size:13px;color:var(--text2);margin-bottom:14px}
.meter{display:flex;justify-content:flex-end;align-items:center;gap:8px;font-size:13px;color:var(--text2);margin-top:6px}
.segs{display:flex;gap:3px}
.segs i{width:10px;height:8px;border-radius:2px;background:var(--control);display:block}
.segs i.on{background:var(--text)}
.segs.imp i.on{background:var(--good)}
.cmp{padding:8px 0;overflow:hidden}
.cmp table{width:100%;border-collapse:collapse}
.cmp th,.cmp td{padding:12px 10px;text-align:center;border-bottom:1px solid var(--sep);font-size:15px}
.cmp tr:last-child td{border-bottom:0}
.cmp th{vertical-align:bottom;font-weight:500;font-size:13px;color:var(--text2)}
.cmp th:first-child,.cmp td:first-child{text-align:left;padding-left:24px;width:30%;font-size:15px;color:var(--text)}
.cmp .you{background:var(--goodtint)}
.av{display:inline-flex;width:34px;height:34px;border-radius:50%;align-items:center;justify-content:center;background:var(--control);color:var(--text);font-weight:700;font-size:15px}
.you .av{background:var(--good);color:#fff}
.off .av{background:#f2f2f5;color:var(--muted)}
.hn{display:block;margin-top:6px;max-width:130px;margin-left:auto;margin-right:auto;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dot{display:inline-block;width:14px;height:14px;border-radius:50%;vertical-align:middle}
.dot.y{background:var(--text)}
.you .dot.y{background:var(--good)}
.dot.n{border:2px solid #c7c7cc}
.you .dot.n{border-color:var(--bad)}
.cnr{font-size:12px;color:var(--muted);white-space:nowrap}
.legend{display:flex;gap:16px;justify-content:flex-end;font-size:13px;color:var(--text2);margin:-6px 0 10px}
.legend .dot{width:10px;height:10px;margin-right:5px}
details.grp{margin-bottom:10px}
details.grp summary{list-style:none;display:flex;align-items:center;gap:14px;padding:16px 24px;cursor:pointer;font-size:17px;font-weight:600}
details.grp summary::-webkit-details-marker{display:none}
details.grp summary .cnt{margin-left:auto;font-size:13px;color:var(--text2);font-weight:500}
details.grp summary .chev{width:8px;height:8px;border-right:2px solid var(--muted);border-bottom:2px solid var(--muted);transform:rotate(45deg);margin:0 4px 4px 0}
details[open].grp summary .chev{transform:rotate(-135deg);margin-bottom:-4px}
details.grp summary:focus-visible{outline:2px solid var(--good);outline-offset:2px;border-radius:var(--r)}
.items{list-style:none;margin:0;padding:0 24px 8px}
.items li{display:grid;grid-template-columns:36px 1fr;gap:10px;padding:12px 0;border-top:1px solid var(--sep)}
.items .n{font-size:15px;font-weight:600;color:var(--text3)}
.items .t{font-size:17px;font-weight:500}
.items .f{font-size:15px;color:var(--text2)}
.weeks{display:grid;grid-template-columns:repeat(4,1fr);gap:0;padding:0}
.wk{padding:20px;border-right:1px solid var(--sep)}
.wk:last-child{border-right:0}
.wk .wl{font-size:13px;font-weight:600;color:var(--good);margin-bottom:10px}
.wk ol{margin:0;padding-left:18px;font-size:15px}
.wk li{margin-bottom:10px}
.wk li span{display:block;font-size:12px;color:var(--text3)}
.rows{padding:0 24px}
.row{display:grid;grid-template-columns:220px 1fr auto;gap:16px;align-items:center;min-height:56px;padding:10px 0;border-bottom:1px solid var(--sep)}
.row:last-child{border-bottom:0}
.row .t{font-size:17px;font-weight:500}
.row .s{font-size:13px;color:var(--text2)}
.row .u{font-size:13px;color:var(--text2);text-align:right}
.btn{display:inline-flex;align-items:center;height:34px;padding:0 14px;border-radius:10px;background:var(--control);color:var(--text);text-decoration:none;font-size:13px;font-weight:600;white-space:nowrap;margin-left:6px}
.btn:focus-visible{outline:2px solid var(--good);outline-offset:2px}
.next{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:24px 28px;background:var(--text);color:#fff;border-radius:var(--r)}
.next .l{font-size:22px;font-weight:600}
.next code{font:600 17px ui-monospace,"SF Mono",Menlo,Consolas,monospace;background:var(--good);color:#fff;border-radius:12px;padding:12px 18px;white-space:nowrap}
footer{margin-top:28px;font-size:12px;color:var(--text3)}
@media (max-width:860px){.hero{grid-template-columns:1fr}.tc{grid-template-columns:44px 1fr}.tc .side{grid-column:2;text-align:left}.meter{justify-content:flex-start}
.weeks{grid-template-columns:1fr 1fr}.wk:nth-child(2){border-right:0}.wk:nth-child(-n+2){border-bottom:1px solid var(--sep)}}
@media (max-width:640px){main{padding:18px 14px 40px}.hero{padding:22px;gap:20px}.hero h1{font-size:30px}.sub{font-size:15px}
section{margin-top:32px}h2{font-size:21px}.chan,.ranks{padding:4px 16px}
.crow{grid-template-columns:118px 1fr 44px;gap:10px}.crow .fx{display:none}.crow .sc{font-size:22px}.crow .nm{font-size:15px}.crow .nc{grid-column:3;font-size:11px;white-space:normal;line-height:1.1}
.rk{grid-template-columns:1fr;gap:12px}.ladder{gap:3px}.ladder b{height:34px;font-size:13px;border-radius:8px}.ladder span{display:none}
.tc{padding:18px;gap:12px}.tc h3{font-size:19px}.side .v{font-size:24px}
.cmp th,.cmp td{padding:10px 4px;font-size:13px}.cmp th:first-child,.cmp td:first-child{padding-left:14px;font-size:13px}.hn{display:none}.av{width:28px;height:28px;font-size:13px}
.cnr{font-size:10px;white-space:normal}.legend{justify-content:flex-start;flex-wrap:wrap}
.items{padding:0 16px 6px}details.grp summary{padding:14px 16px}
.weeks{grid-template-columns:1fr}.wk{border-right:0;border-bottom:1px solid var(--sep)}.wk:last-child{border-bottom:0}
.rows{padding:0 16px}.row{grid-template-columns:1fr;gap:4px}.row .u{text-align:left}
.next{flex-direction:column;align-items:flex-start;padding:20px}.next .l{font-size:19px}}
@media print{body{background:#fff}main{padding:0;max-width:none}.card{box-shadow:none;border:1px solid #e5e5ea}section{break-inside:avoid}.btn{display:none}}
"""


def e(text) -> str:
    return html.escape(str(text if text is not None else ""), quote=True)


def state_of(score):
    if score is None:
        return "Not Checked"
    return "Good" if score >= 80 else ("Needs Work" if score >= 50 else "Broken")


def ring(score, label, size=132):
    r, w = 52, 12
    c = 2 * math.pi * r
    color = STATE_COLOR[state_of(score)]
    dash = c * max(0, min(100, score)) / 100
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 132 132" role="img" aria-label="{e(label)} score {score} of 100">'
            f'<circle cx="66" cy="66" r="{r}" fill="none" stroke="#e8e8ed" stroke-width="{w}"/>'
            f'<circle cx="66" cy="66" r="{r}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" '
            f'stroke-dasharray="{dash:.1f} {c:.1f}" transform="rotate(-90 66 66)"/>'
            f'<text x="66" y="74" text-anchor="middle" font-size="36" font-weight="700" fill="#1d1d1f" '
            f'font-family="Geist,-apple-system,Segoe UI,system-ui,sans-serif">{score}</text></svg>')


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def initial(name: str) -> str:
    m = re.search(r"[A-Za-z0-9]", name or "")
    return m.group(0).upper() if m else "?"


def safe_link(url) -> str:
    return url if isinstance(url, str) and re.match(r"^https://", url) else ""


def safe_img(uri) -> str:
    return uri if isinstance(uri, str) and re.match(r"^data:image/(png|jpeg);base64,[A-Za-z0-9+/=]+$", uri) else ""


def hero(p):
    h = p.get("hero") or {}
    shot = safe_img(h.get("screenshot"))
    out = [f'<div class="card hero{"" if shot else " noshot"}"><div>', f'<div class="who">{e(p.get("business"))}'
           + (f' <span class="num">({e(p.get("type"))})</span>' if p.get("type") else "") + '</div>',
           f'<h1>{e(h.get("headline") or p.get("business"))}</h1>']
    if h.get("sub"):
        out.append(f'<p class="sub">{e(h["sub"])}</p>')
    if isinstance(h.get("score"), (int, float)):
        st = state_of(h["score"])
        out.append(f'<div class="scorerow">{ring(int(h["score"]), h.get("score_label") or "Overall")}'
                   f'<div><div class="lbl">{e(h.get("score_label") or "Overall")} Score</div>'
                   f'<div class="big" style="color:{STATE_COLOR[st]}">{e(st)}</div><div class="lbl num">Out Of 100</div></div></div>')
    out.append("</div>")
    if shot:
        out.append(f'<div class="shot"><div class="chrome"><i></i><i></i><i></i><span>{e(p.get("host"))}</span></div>'
                   f'<img src="{shot}" alt="{e(p.get("business"))} home page"></div>')
    out.append("</div>")
    return "".join(out)


def channels(p):
    rows = p.get("channels") or []
    if not rows:
        return ""
    out = ['<section><h2>Your Scores</h2><div class="card chan">']
    for c in rows:
        sc = c.get("score")
        st = c.get("status") or state_of(sc)
        color = STATE_COLOR.get(st, MUTED)
        fx = c.get("fixes") or 0
        fixes = f'{fx} Fix' + ("" if fx == 1 else "es")
        note = f'<div class="note">{e(c["note"])}</div>' if c.get("note") else ""
        if sc is None:
            out.append(f'<div class="crow"><div class="nm">{e(c.get("name"))}{note}</div><div class="track"></div>'
                       f'<div class="nc">Not Checked</div><div class="fx num">{e(fixes)}</div></div>')
        else:
            out.append(f'<div class="crow"><div class="nm">{e(c.get("name"))}{note}</div><div class="track"><i style="width:{max(3, min(100, int(sc)))}%;background:{color}"></i></div>'
                       f'<div class="sc num" style="color:{color}">{int(sc)}</div><div class="fx num">{e(fixes)}</div></div>')
    out.append("</div></section>")
    return "".join(out)


def ranks(p):
    rk = [r for r in p.get("ranks") or [] if r.get("rows")]
    if not rk:
        return ""
    out = ['<section><h2>Where You Show Up</h2><div class="legend"><span><i class="dot" style="background:var(--good)"></i>You</span>'
           '<span><i class="dot" style="background:#3a3a3c"></i>Competitor</span></div><div class="card ranks">']
    for r in rk:
        pos, total = r.get("position"), r.get("total") or len(r["rows"])
        big = f'{ordinal(pos)} <small>Of {total}</small>' if pos else f'<span class="nf">Not In Top {total}</span>'
        cells = []
        for row in r["rows"]:
            cls = "y" if row.get("you") else ("r" if row.get("rival") else "")
            cells.append(f'<div class="{cls}"><b class="num">{row.get("position")}</b><span>{e("You" if row.get("you") else row.get("name"))}</span></div>')
        if not pos:
            cells.append('<div class="out"><b>You</b><span>Not Found</span></div>')
        out.append(f'<div class="rk"><div><div class="pos num">{big}</div><div class="q">{e(r.get("search"))}</div></div>'
                   f'<div class="ladder">{"".join(cells)}</div></div>')
    out.append("</div></section>")
    return "".join(out)


def segs(n, of, cls=""):
    return f'<span class="segs {cls}">' + "".join(f'<i class="{"on" if i < n else ""}"></i>' for i in range(of)) + "</span>"


def top(p):
    items = p.get("top") or []
    if not items:
        return ""
    out = ['<section><h2>Fix These First</h2><div class="top">']
    for t in items:
        side = ""
        if t.get("number"):
            side += f'<div class="v num">{e(t["number"])}</div><div class="vl">{e(t.get("number_label"))}</div>'
        imp = max(1, min(10, int(t.get("impact") or 1)))
        eff = max(1, min(3, int(t.get("effort") or 1)))
        side += f'<div class="meter">Impact {segs(imp, 10, "imp")}</div><div class="meter">Effort {segs(eff, 3)}</div>'
        body = f'<h3>{e(t.get("title"))}</h3><div class="ch">{e(t.get("channel"))}</div>'
        if t.get("before"):
            body += f'<p class="before"><b>Now</b> {e(t["before"])}' + (f'<br><b>New</b> {e(t["after"])}' if t.get("after") else "") + "</p>"
        body += f'<p class="fix">{e(t.get("fix"))}</p>'
        out.append(f'<div class="card tc"><div class="n num">{e(t.get("rank"))}</div><div>{body}</div><div class="side">{side}</div></div>')
    out.append("</div></section>")
    return "".join(out)


def compare(p):
    c = p.get("compare") or {}
    cols, rows = c.get("columns") or [], c.get("rows") or []
    if len(cols) < 2 or not rows:
        return ""
    head = ['<th></th>']
    for col in cols:
        cls = "you" if col.get("you") else ("off" if not col.get("read") else "")
        head.append(f'<th class="{cls}"><span class="av">{e(initial(col.get("name")))}</span><span class="hn">{e(col.get("name"))}</span></th>')
    body = []
    for r in rows:
        cells = [f'<td>{e(r.get("label"))}</td>']
        for col, v in zip(cols, r.get("values") or []):
            cls = "you" if col.get("you") else ""
            if v == "Could Not Read" or not col.get("read"):
                inner = '<span class="cnr">Could Not Read</span>'
            elif v is True:
                inner = '<i class="dot y" title="Yes"></i>'
            elif v is False:
                inner = '<i class="dot n" title="No"></i>'
            elif v is None:
                inner = '<span class="cnr">Not Checked</span>'
            else:
                inner = f'<b class="num">{e(v)}</b>'
            cells.append(f'<td class="{cls}">{inner}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    names = "".join(f'<span>{e(initial(col.get("name")))} {e(col.get("name"))}</span>' for col in cols)
    return (f'<section><h2>You Against Your Competitors</h2><div class="legend"><span><i class="dot y" style="background:#1d1d1f"></i>Has It</span>'
            f'<span><i class="dot n"></i>Missing</span></div><div class="card cmp"><table><thead><tr>{"".join(head)}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'
            f'<div class="legend" style="justify-content:flex-start;margin-top:10px">{names}</div></section>')


def groups(p):
    gs = [g for g in p.get("groups") or [] if g.get("items")]
    if not gs:
        return ""
    out = ['<section><h2>Every Fix</h2>']
    for g in gs:
        n = len(g["items"])
        out.append(f'<details class="card grp" open><summary>{e(g.get("channel"))}<span class="cnt num">{n} Fix{"" if n == 1 else "es"}</span>'
                   f'<span class="chev"></span></summary><ol class="items">')
        for it in g["items"]:
            out.append(f'<li><span class="n num">{e(it.get("n"))}</span><div><div class="t">{e(it.get("title"))}</div><div class="f">{e(it.get("fix"))}</div></div></li>')
        out.append("</ol></details>")
    out.append("</section>")
    return "".join(out)


def plan(p):
    weeks = [w for w in p.get("plan") or [] if w.get("items")]
    if not weeks:
        return ""
    out = ['<section><h2>Your 30 Day Plan</h2><div class="card weeks">']
    for w in weeks[:4]:
        out.append(f'<div class="wk"><div class="wl">{e(w.get("week"))}</div><ol>')
        for it in w["items"]:
            out.append(f'<li>{e(it.get("do"))}<span>{e(it.get("channel"))}</span></li>')
        out.append("</ol></div>")
    out.append("</div></section>")
    return "".join(out)


def links(p):
    ls = [l for l in p.get("links") or [] if safe_link(l.get("meta")) or safe_link(l.get("google"))]
    if not ls:
        return ""
    out = ['<section><h2>Check Their Ads</h2><div class="card rows">']
    for l in ls:
        btns = ""
        if safe_link(l.get("meta")):
            btns += f'<a class="btn" href="{e(l["meta"])}" rel="noopener noreferrer">Meta Ad Library</a>'
        if safe_link(l.get("google")):
            btns += f'<a class="btn" href="{e(l["google"])}" rel="noopener noreferrer">Google Ads</a>'
        out.append(f'<div class="row"><div class="t">{e(l.get("name"))}</div><div></div><div>{btns}</div></div>')
    out.append("</div></section>")
    return "".join(out)


def blind(p):
    bs = p.get("blind") or []
    if not bs:
        return ""
    out = ['<section><h2>What I Could Not See</h2><div class="card rows">']
    for b in bs:
        out.append(f'<div class="row"><div class="t">{e(b.get("what"))}</div><div class="s">{e(b.get("loss"))}</div><div class="u">{e(b.get("unlock"))}</div></div>')
    out.append("</div></section>")
    return "".join(out)


def nxt(p):
    n = p.get("next") or {}
    if not n.get("command"):
        return ""
    return f'<section><div class="next"><div class="l">{e(n.get("label") or "Next")}</div><code>{e(n["command"])}</code></div></section>'


def render(p: dict) -> str:
    title = f'{p.get("kind") or "Report"}: {p.get("business") or ""}'
    parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'\">",
             f'<title>{e(title)}</title><style>{CSS}</style></head><body><main>',
             f'<div class="bar"><b>{e(p.get("kind") or "Report")}</b><span class="num">{e(p.get("host"))}, {e(p.get("date"))}</span></div>',
             hero(p), channels(p), top(p), ranks(p), compare(p), groups(p), plan(p), links(p), blind(p), nxt(p)]
    if p.get("footer"):
        parts.append(f'<footer>{e(p["footer"])}</footer>')
    parts.append("</main></body></html>")
    return "".join(parts)


def main() -> int:
    if len(sys.argv) != 3:
        print("Use: report_page.py page.json report.html")
        return 2
    page = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    Path(sys.argv[2]).write_text(render(page), encoding="utf-8", newline="\n")
    print(f"Wrote {sys.argv[2]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
