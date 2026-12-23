#!/usr/bin/env python3
"""check_rsa.py: check new Google search ads before anyone pastes them into Google Ads.

    python check_rsa.py --rsa rsa.json --winners winners.json [--facts facts.txt] [--keywords keywords.txt] [--csv rsa.csv]

rsa.json:
    {"ads": [{"name": "Drain Cleaning", "final_url": "https://...", "path1": "drains", "path2": "same-day",
              "headlines": ["...", "..."], "descriptions": ["...", "..."], "landing_notes": "..."}]}

Checks Google's limits for responsive search ads (3 to 15 headlines of up to 30 characters, 2 to 4
descriptions of up to 90, two paths of up to 15, wide characters such as Chinese or Japanese count
as 2), repeated headlines, any run of 5 or more words shared with a competitor's ad, and any number
or strong claim that also appears in a competitor's ad but not in your facts file.
Exit 0 when clean, 1 when not. Writes the paste-ready CSV only when clean. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

LIMITS = {"headline": 30, "description": 90, "path": 15}
COUNTS = {"headlines": (3, 15), "descriptions": (2, 4)}
RUN = 5
CLAIM_RX = re.compile(r"\$?\d[\d,.]*\s?%?(?:\s?(?:x|k|m|stars?|years?|days?|hours?|minutes?|customers?|clients?|reviews?))?"
                      r"|\b(?:guarantee[ds]?|#\s?1|number one|best in|award.?winning|certified|licensed|free)\b", re.I)


def width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def words(text: str) -> list:
    return re.findall(r"[a-z0-9$%']+", text.lower())


def shared_runs(mine: str, theirs: str, size: int = RUN) -> list:
    a, b = words(mine), words(theirs)
    grams = {tuple(b[i:i + size]) for i in range(len(b) - size + 1)}
    out, i = [], 0
    while i <= len(a) - size:
        if tuple(a[i:i + size]) in grams:
            j = i + size
            while j < len(a) and tuple(a[j - size + 1:j + 1]) in grams:
                j += 1
            out.append(" ".join(a[i:j]))
            i = j
        else:
            i += 1
    return out


def claims(text: str) -> set:
    return {" ".join(m.group(0).lower().split()).rstrip(".,") for m in CLAIM_RX.finditer(text)}


def check_ad(ad: dict, n: int) -> list:
    name = ad.get("name") or f"ad {n}"
    problems = []
    for field, (low, high) in COUNTS.items():
        items = [x for x in ad.get(field) or [] if isinstance(x, str) and x.strip()]
        if not low <= len(items) <= high:
            problems.append(f"{name}: {len(items)} {field}. Google needs {low} to {high}.")
        limit = LIMITS[field[:-1]]
        for x in items:
            if width(x) > limit:
                problems.append(f"{name}: {field[:-1]} is {width(x)} characters, the limit is {limit}: \"{x}\"")
        seen = {}
        for x in items:
            key = re.sub(r"\W+", " ", x.lower()).strip()
            if key in seen:
                problems.append(f"{name}: the same {field[:-1]} twice: \"{x}\". Google rejects repeats.")
            seen[key] = True
    for field in ("path1", "path2"):
        value = ad.get(field) or ""
        if width(value) > LIMITS["path"]:
            problems.append(f"{name}: {field} is {width(value)} characters, the limit is {LIMITS['path']}.")
        if " " in value.strip():
            problems.append(f"{name}: {field} has a space. Use a word or join words with a hyphen.")
    if not re.match(r"https?://\S+\.\S+", ad.get("final_url") or ""):
        problems.append(f"{name}: no landing page. Give the full link the ad should go to.")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description="Check new Google search ads.")
    ap.add_argument("--rsa", required=True)
    ap.add_argument("--winners", help="winners.json from the ad board")
    ap.add_argument("--facts", help="a text file of things that are true about this business")
    ap.add_argument("--keywords", help="a text file with one keyword per line")
    ap.add_argument("--csv", help="where to write the paste-ready CSV when everything passes")
    a = ap.parse_args()
    try:
        data = json.loads(Path(a.rsa).read_text(encoding="utf-8-sig"))
        rivals = json.loads(Path(a.winners).read_text(encoding="utf-8-sig")) if a.winners else []
        facts = Path(a.facts).read_text(encoding="utf-8-sig") if a.facts else ""
        keywords = [k.strip().lower() for k in Path(a.keywords).read_text(encoding="utf-8-sig").splitlines() if k.strip()] if a.keywords else []
    except (OSError, ValueError) as exc:
        print(f"I could not read one of those files: {exc}")
        return 2
    ads = data.get("ads") if isinstance(data, dict) else None
    if not isinstance(ads, list) or not ads:
        print("rsa.json has no ads in it. It needs {\"ads\": [...]} with headlines and descriptions.")
        return 2
    allowed = claims(facts)
    problems, notes = [], []
    for n, ad in enumerate(ads, 1):
        if not isinstance(ad, dict):
            problems.append(f"ad {n} is not written as an object.")
            continue
        problems += check_ad(ad, n)
        mine = " ".join((ad.get("headlines") or []) + (ad.get("descriptions") or []))
        for rival in rivals if isinstance(rivals, list) else []:
            if not isinstance(rival, dict):
                continue
            theirs = f"{rival.get('headline', '')} {rival.get('description', '')}"
            who = rival.get("advertiser", "a competitor")
            for run in shared_runs(mine, theirs):
                problems.append(f"{ad.get('name') or f'ad {n}'}: copied words from {who}: \"{run}\". Rewrite it in your own words.")
            for claim in claims(mine) & claims(theirs):
                if claim not in allowed:
                    problems.append(f"{ad.get('name') or f'ad {n}'}: same claim as {who}: \"{claim}\". Keep it only if it is true and in the facts file.")
        if keywords and not any(k in h.lower() for h in ad.get("headlines") or [] for k in keywords):
            notes.append(f"{ad.get('name') or f'ad {n}'}: no headline uses one of your keywords. Google suggests at least one does.")
    problems = list(dict.fromkeys(problems))
    for p in problems:
        print(p)
    for x in notes:
        print("Note: " + x)
    if problems:
        print(f"{len(problems)} things to fix. No CSV written.")
        return 1
    if a.csv:
        head = ["Ad", "Final URL", "Path 1", "Path 2"] + [f"Headline {i}" for i in range(1, 16)] + [f"Description {i}" for i in range(1, 5)]
        with open(a.csv, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(head)
            for ad in ads:
                hs = list(ad.get("headlines") or [])[:15]
                ds = list(ad.get("descriptions") or [])[:4]
                row = [ad.get("name", ""), ad.get("final_url", ""), ad.get("path1", ""), ad.get("path2", "")] + hs + [""] * (15 - len(hs)) + ds + [""] * (4 - len(ds))
                w.writerow(["'" + c if isinstance(c, str) and c.startswith(("=", "@", "+", "-")) else c for c in row])
        print(f"Clean: within Google's limits, no copied words or borrowed claims found. Wrote {a.csv}.")
    else:
        print("Clean: within Google's limits, no copied words or borrowed claims found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
