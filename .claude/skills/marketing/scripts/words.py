#!/usr/bin/env python3
"""words.py: small helpers shared by the marketing kit's scripts, so what the owner reads is right everywhere.

    plural(3, "competitor")          "3 competitors"; plural(1, "competitor") is "1 competitor"
    has_have(1)                      "has"; has_have(2) is "have"
    fix_text(s)                      repairs text that was decoded with the wrong character set
    clean_item(s, most)              one tidy line, or None for junk: broken characters, mostly symbols, empty
    clean_list(items, most, chars)   the tidy, unique items, at most `most` of them
    for_claude(msg)                  prints a line meant only for Claude, marked so it is never passed on to the owner

Standard library only.
"""
from __future__ import annotations

import html
import re

# The marks wrong decoding leaves behind: UTF-8 bytes read as Windows-1252 or Latin-1.
MOJIBAKE = re.compile("(" + chr(0xE2) + chr(0x20AC) + "|" + chr(0xC3) + "[" + chr(0x80) + "-" + chr(0xBF) + "]|" + chr(0xC2) + "["
                      + chr(0xA0) + "-" + chr(0xBF) + "]|" + chr(0xEF) + chr(0xBB) + chr(0xBF) + ")")
CLAUDE_MARK = "For Claude:"


def plural(n, one: str, many: str | None = None) -> str:
    number = f"{n:,}" if isinstance(n, int) else f"{n:g}"
    return f"{number} {one if n == 1 else (many or one + 's')}"


def has_have(n) -> str:
    return "has" if n == 1 else "have"


def fix_text(text: str) -> str:
    text = str(text or "")
    for _ in range(2):
        if not MOJIBAKE.search(text):
            break
        for enc in ("cp1252", "latin-1"):
            try:
                text = text.encode(enc).decode("utf-8")
                break
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
        else:
            break
    return text


def clean_item(text, most: int = 160):
    s = " ".join(fix_text(html.unescape(str(text or ""))).split())
    if not s or chr(0xFFFD) in s or MOJIBAKE.search(s):
        return None
    letters = sum(ch.isalnum() for ch in s)
    if letters < 2 or letters < 0.5 * len(s.replace(" ", "")):
        return None
    s = s.replace("<", "(").replace(">", ")").replace("|", "/")
    return s if len(s) <= most else s[: most - 3].rstrip() + "..."


def clean_list(items, most: int = 10, chars: int = 160) -> list:
    out, seen = [], set()
    for it in items or []:
        c = clean_item(it, chars)
        if c and c.lower() not in seen:
            seen.add(c.lower())
            out.append(c)
        if len(out) >= most:
            break
    return out


def decode(raw: bytes, header_charset: str | None) -> str:
    """UTF-8 first, then what the server or the page says, then Windows-1252, then repair what is left."""
    try:
        return fix_text(raw.decode("utf-8"))
    except UnicodeDecodeError:
        pass
    m = re.search(rb"""<meta[^>]+charset\s*=\s*["']?([A-Za-z0-9_-]+)""", raw[:4096], re.I)
    for cs in (header_charset, m.group(1).decode("ascii", "ignore") if m else None, "cp1252"):
        if cs:
            try:
                return fix_text(raw.decode(cs))
            except (LookupError, UnicodeDecodeError):
                continue
    return raw.decode("utf-8", "replace")


def for_claude(msg: str) -> None:
    print(f"{CLAUDE_MARK} {msg}", flush=True)
