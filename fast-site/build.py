"""Build the ultra-fast Samat Alsakan website (static, Arabic, RTL).

    python3 fast-site/build.py

Reads the listings already in the app (samat-app/src/data/listings.generated.ts) and their photos,
and writes a complete static site to fast-site/public/:
  - index.html          every listing, inline CSS, ~1 KB of inline JS for filters, no frameworks, no web fonts
  - p/<id>.html         one page per property, with WhatsApp / call buttons
  - img/<id>-<w>.avif|webp   small responsive photos
Needs Python 3.9+ and Pillow (with WebP and AVIF support).
"""
import html
import json
import os
import re
import shutil

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
APP = os.path.join(REPO, "samat-app")
SRC_TS = os.path.join(APP, "src", "data", "listings.generated.ts")
IMG_SRC = os.path.join(APP, "assets", "listings")
MARK_SVG = os.path.join(APP, "brand", "mark.svg")
OUT = os.path.join(HERE, "public")

# Same business details as samat-app/src/config.ts (as shown on samat-alsakan.com).
BIZ = {
    "name": "سمات السكن",
    "sub": "للاستثمار العقاري",
    "tagline": "نقدم العقار بصورة تليق بقيمته، ونصنع لكل فرصة حضوراً يلفت الانتباه ويقود إلى القرار الصحيح.",
    "whatsapp": "966555282922",
    "phones": ["+966555282922", "+966559955075"],
    "email": "Sematalsakan@hotmail.com",
    "website": "https://samat-alsakan.com",
    "fal": "1100304235",
    "cr": "7052161564",
    "map": "https://maps.app.goo.gl/Evt2CyFEZKeCjdh99",
    "social": [
        ("Instagram", "https://www.instagram.com/samatalsakan"),
        ("X", "https://x.com/samatAlsakan"),
        ("Snapchat", "https://www.snapchat.com/add/samatalsakan"),
        ("TikTok", "https://www.tiktok.com/@samatalsakan"),
        ("Telegram", "https://t.me/jeddah3qarat"),
    ],
}

CARD_WIDTHS = (360, 720)
HERO_WIDTH = 1080
AR_DIGITS = str.maketrans("0123456789", "0123456789")  # keep Western digits, as on the website

e = html.escape


def load_listings():
    with open(SRC_TS, encoding="utf-8") as f:
        ts = f.read()
    rows = re.findall(r"\{ \.\.\.(\{.*?\}), image: require", ts)
    if not rows:
        raise SystemExit("No listings found in " + SRC_TS)
    items = [json.loads(r) for r in rows]
    items.sort(key=lambda x: x["order"])
    return items


def num(n):
    if n is None:
        return ""
    return f"{n:,.0f}" if float(n).is_integer() else f"{n:,.2f}".rstrip("0").rstrip(".")


def price_label(x):
    if x["purpose"] == "wanted":
        return "طلب"
    if x["price"]:
        return num(x["price"]) + " ريال"
    if x["priceText"]:
        return x["priceText"]
    return "السعر عند التواصل"


PURPOSE_AR = {"sale": "للبيع", "rent": "للإيجار", "wanted": "مطلوب"}


def make_images(x):
    """Write AVIF + WebP at a few widths. Returns (width, height) of the source."""
    src = os.path.join(IMG_SRC, x["id"] + ".jpg")
    im = Image.open(src).convert("RGB")
    w0, h0 = im.size
    for w in CARD_WIDTHS + (HERO_WIDTH,):
        w = min(w, w0)
        h = round(h0 * w / w0)
        small = im.resize((w, h), Image.LANCZOS)
        base = os.path.join(OUT, "img", f"{x['id']}-{w}")
        small.save(base + ".avif", quality=50, speed=6)
        small.save(base + ".webp", quality=72, method=6)
    return w0, h0


def picture(x, size, widths, sizes, eager=False, alt=""):
    w0, h0 = size
    ws = sorted({min(w, w0) for w in widths})
    def srcset(ext, prefix):
        return ", ".join(f"{prefix}img/{x['id']}-{w}.{ext} {w}w" for w in ws)
    return lambda prefix: (
        f'<picture><source type="image/avif" srcset="{srcset("avif", prefix)}" sizes="{sizes}">'
        f'<img src="{prefix}img/{x["id"]}-{ws[-1]}.webp" srcset="{srcset("webp", prefix)}" sizes="{sizes}" '
        f'width="{w0}" height="{h0}" alt="{e(alt)}" decoding="async" '
        + ('fetchpriority="high"' if eager else 'loading="lazy"')
        + "></picture>"
    )


CSS = """
*{box-sizing:border-box;margin:0}
:root{--n:#00264D;--nd:#001A36;--g:#C8A45D;--bg:#F4F6F5;--t:#16363B;--m:#667A7D;--b:#E2E7E6;--wa:#1EBE5A}
html{-webkit-text-size-adjust:100%}
body{font:16px/1.6 system-ui,-apple-system,"Segoe UI",Tahoma,"Noto Sans Arabic",sans-serif;background:var(--bg);color:var(--t)}
a{color:inherit;text-decoration:none}
.w{max-width:1180px;margin:auto;padding:0 16px}
header{background:var(--n);color:#fff}
.top{display:flex;align-items:center;gap:12px;padding:12px 0}
.top svg{width:44px;height:44px;flex:none}
.top b{font-size:20px;display:block;line-height:1.2}.top small{color:var(--g)}
.top .cta{margin-inline-start:auto}
.cta{display:inline-flex;align-items:center;gap:6px;background:var(--wa);color:#fff;border-radius:10px;padding:9px 16px;font-weight:700}
.cta.alt{background:var(--g);color:var(--nd)}
.hero{padding:28px 0 34px}
.hero h1{font-size:clamp(24px,4.5vw,38px);line-height:1.3}
.hero p{color:#cfd8e3;max-width:640px;margin-top:8px}
.bar{position:sticky;top:0;z-index:5;background:#fffffff2;border-bottom:1px solid var(--b);backdrop-filter:blur(6px)}
.bar .w{display:flex;flex-wrap:wrap;gap:8px;padding:10px 16px;align-items:center}
.bar input{flex:1 1 220px;font:inherit;padding:8px 12px;border:1px solid var(--b);border-radius:10px;background:#fff}
.chip{font:inherit;font-size:14px;padding:6px 12px;border:1px solid var(--b);border-radius:99px;background:#fff;color:var(--t);cursor:pointer}
.chip[aria-pressed=true]{background:var(--n);color:#fff;border-color:var(--n)}
#n{color:var(--m);font-size:14px;margin:14px 0 6px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:16px;padding-bottom:32px}
.card{background:#fff;border:1px solid var(--b);border-radius:14px;overflow:hidden;display:flex;flex-direction:column;content-visibility:auto;contain-intrinsic-size:auto 380px}
.card:hover{box-shadow:0 6px 20px #00264d1f}
.ph{aspect-ratio:4/3;background:#dfe5e4;overflow:hidden;position:relative}
.ph img{width:100%;height:100%;object-fit:cover;display:block}
.tag{position:absolute;top:10px;inset-inline-start:10px;background:var(--n);color:#fff;font-size:13px;padding:2px 10px;border-radius:99px}
.tag.wanted{background:var(--g);color:var(--nd)}.tag.rent{background:#006D7A}
.cb{padding:12px 14px 14px;display:flex;flex-direction:column;gap:4px;flex:1}
.cb h2{font-size:16px;line-height:1.45}
.loc{color:var(--m);font-size:14px}
.pr{margin-top:auto;padding-top:6px;color:var(--n);font-weight:800}
.meta{display:flex;gap:10px;color:var(--m);font-size:13px}
footer{background:var(--nd);color:#cfd8e3;padding:28px 0;font-size:14px}
footer .w{display:grid;gap:8px}
footer a{color:var(--g)}
.soc{display:flex;flex-wrap:wrap;gap:12px}
.det{display:grid;gap:20px;padding:20px 16px 40px;grid-template-columns:1fr}
@media(min-width:900px){.det{grid-template-columns:3fr 2fr}}
.det .ph{aspect-ratio:auto;border-radius:14px}.det .ph img{height:auto}
.box{background:#fff;border:1px solid var(--b);border-radius:14px;padding:18px}
.box h1{font-size:clamp(20px,3.4vw,28px);line-height:1.4}
.big{font-size:24px;color:var(--n);font-weight:800;margin:8px 0}
.box ul{padding-inline-start:20px;margin-top:10px}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin:12px 0}
.facts div{background:var(--bg);border-radius:10px;padding:8px 10px;font-size:14px}.facts b{display:block;font-size:16px}
.acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.back{display:inline-block;margin:16px 16px 0;color:var(--n);font-weight:700}
[hidden]{display:none!important}
"""

JS = (
    "(()=>{const q=document.getElementById('q'),c=[...document.querySelectorAll('.card')],"
    "n=document.getElementById('n'),f={p:'',t:''};"
    "function go(){const s=q.value.trim();let k=0;for(const e of c){"
    "const ok=(!f.p||e.dataset.p==f.p)&&(!f.t||e.dataset.t==f.t)&&(!s||e.dataset.s.includes(s));"
    "e.hidden=!ok;ok&&k++}n.textContent=k+' عقار'}"
    "document.querySelectorAll('.chip').forEach(b=>b.onclick=()=>{const g=b.dataset.g;"
    "document.querySelectorAll('.chip[data-g='+g+']').forEach(x=>x.setAttribute('aria-pressed',x==b));"
    "f[g]=b.dataset.v;go()});q.oninput=go})()"
)


def mark():
    with open(MARK_SVG, encoding="utf-8") as f:
        svg = f.read().strip()
    svg = re.sub(r'\s(width|height)="\d+"', "", svg, count=2)
    return svg.replace("<svg ", '<svg aria-hidden="true" ', 1)


def wa_link(text):
    from urllib.parse import quote
    return f"https://wa.me/{BIZ['whatsapp']}?text={quote(text)}"


def page(title, desc, body, prefix, canonical_path, extra_head=""):
    return (
        "<!doctype html><html lang=ar dir=rtl><head><meta charset=utf-8>"
        '<meta name=viewport content="width=device-width,initial-scale=1">'
        f"<title>{e(title)}</title><meta name=description content=\"{e(desc)}\">"
        '<meta name=theme-color content="#00264D">'
        f'<link rel=icon href="{prefix}favicon.svg" type="image/svg+xml">'
        f"<meta property=og:title content=\"{e(title)}\"><meta property=og:description content=\"{e(desc)}\">"
        f"{extra_head}<style>{min_css()}</style></head><body>{body}</body></html>"
    )


def min_css():
    return re.sub(r"\s*\n\s*", "", CSS).strip()


def header(prefix, hero=True):
    h = (
        f'<header><div class="w top"><a href="{prefix}index.html" style="display:flex;gap:12px;align-items:center">'
        f"{mark()}<span><b>{e(BIZ['name'])}</b><small>{e(BIZ['sub'])}</small></span></a>"
        f'<a class=cta href="{wa_link("السلام عليكم، أرغب في الاستفسار عن عقار")}" rel=noopener>واتساب</a></div>'
    )
    if hero:
        h += (
            '<div class="w hero"><h1>عقارات مختارة في جدة ومكة المكرمة والطائف</h1>'
            f"<p>{e(BIZ['tagline'])}</p></div>"
        )
    return h + "</header>"


def footer():
    soc = "".join(f'<a href="{u}" rel=noopener>{e(l)}</a>' for l, u in BIZ["social"])
    phones = " · ".join(f'<a href="tel:{p}" dir=ltr>{p}</a>' for p in BIZ["phones"])
    return (
        f"<footer><div class=w><b style=\"color:#fff\">{e(BIZ['name'])} {e(BIZ['sub'])}</b>"
        f"<div>هاتف: {phones}</div>"
        f"<div>البريد: <a href=\"mailto:{BIZ['email']}\">{BIZ['email']}</a> · "
        f"<a href=\"{BIZ['map']}\" rel=noopener>الموقع على الخريطة</a></div>"
        f"<div>رخصة فال: {BIZ['fal']} · السجل التجاري: {BIZ['cr']}</div>"
        f"<div class=soc>{soc}</div></div></footer>"
    )


def card(x, pic, i):
    where = " – ".join(v for v in (x["location"], x["city"]) if v)
    meta = []
    if x["area"]:
        meta.append(f"{num(x['area'])} م²")
    if x["rooms"]:
        meta.append(f"{num(x['rooms'])} غرف")
    if x["baths"]:
        meta.append(f"{num(x['baths'])} حمامات")
    search = " ".join([x["title"], x["type"], x["city"], x["location"], x["description"]])
    return (
        f'<a class=card href="p/{x["id"]}.html" data-p="{x["purpose"]}" data-t="{e(x["type"])}" data-s="{e(search)}">'
        f'<div class=ph>{pic("")}<span class="tag {x["purpose"]}">{PURPOSE_AR[x["purpose"]]}</span></div>'
        f'<div class=cb><h2>{e(x["title"])}</h2>'
        + (f"<div class=loc>{e(where)}</div>" if where else "")
        + (f'<div class=meta>{"".join(f"<span>{m}</span>" for m in meta)}</div>' if meta else "")
        + f'<div class=pr>{e(price_label(x))}</div></div></a>'
    )


def chips(items):
    purposes = [p for p in ("sale", "rent", "wanted") if any(x["purpose"] == p for x in items)]
    types = []
    for x in items:
        if x["type"] not in types:
            types.append(x["type"])
    out = '<button class=chip data-g=p data-v="" aria-pressed=true>الكل</button>'
    out += "".join(f'<button class=chip data-g=p data-v="{p}" aria-pressed=false>{PURPOSE_AR[p]}</button>' for p in purposes)
    out += '<button class=chip data-g=t data-v="" aria-pressed=true>كل الأنواع</button>'
    out += "".join(f'<button class=chip data-g=t data-v="{e(t)}" aria-pressed=false>{e(t)}</button>' for t in types)
    return out


def detail(x, pic):
    where = " – ".join(v for v in (x["location"], x["city"]) if v)
    facts = [("الغرض", PURPOSE_AR[x["purpose"]]), ("النوع", x["type"])]
    if x["area"]:
        facts.append(("المساحة", f"{num(x['area'])} م²"))
    if x["rooms"]:
        facts.append(("الغرف", num(x["rooms"])))
    if x["baths"]:
        facts.append(("الحمامات", num(x["baths"])))
    facts_html = "".join(f"<div>{k}<b>{e(v)}</b></div>" for k, v in facts)
    details = "".join(f"<li>{e(d)}</li>" for d in x["details"])
    msg = f"السلام عليكم، أرغب في الاستفسار عن: {x['title']}"
    if x["url"]:
        msg += f"\n{x['url']}"
    body = (
        header("../", hero=False)
        + '<a class=back href="../index.html">→ كل العقارات</a>'
        + '<main class="w det">'
        + f'<div class=ph>{pic("../")}</div>'
        + f'<div class=box><h1>{e(x["title"])}</h1>'
        + (f"<div class=loc>{e(where)}</div>" if where else "")
        + f'<div class=big>{e(price_label(x))}</div>'
        + f"<div class=facts>{facts_html}</div>"
        + f"<p>{e(x['description'])}</p>"
        + (f"<ul>{details}</ul>" if details else "")
        + '<div class=acts>'
        + f'<a class=cta href="{e(wa_link(msg))}" rel=noopener>تواصل عبر واتساب</a>'
        + f'<a class="cta alt" href="tel:{BIZ["phones"][0]}">اتصال</a>'
        + "</div></div></main>"
        + footer()
    )
    ld = {
        "@context": "https://schema.org",
        "@type": "RealEstateListing",
        "name": x["title"],
        "description": x["description"],
    }
    if x["price"] and x["purpose"] != "wanted":
        ld["offers"] = {"@type": "Offer", "price": x["price"], "priceCurrency": "SAR"}
    head = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
    return page(f"{x['title']} | {BIZ['name']}", x["description"][:155], body, "../", f"p/{x['id']}.html", head)


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "img"))
    os.makedirs(os.path.join(OUT, "p"))
    items = load_listings()

    cards = []
    for i, x in enumerate(items):
        size = make_images(x)
        card_pic = picture(x, size, CARD_WIDTHS, "(min-width:600px) 360px, 100vw", eager=i < 2, alt=x["title"])
        hero_pic = picture(x, size, CARD_WIDTHS + (HERO_WIDTH,), "(min-width:900px) 680px, 100vw", eager=True, alt=x["title"])
        cards.append(card(x, card_pic, i))
        with open(os.path.join(OUT, "p", x["id"] + ".html"), "w", encoding="utf-8") as f:
            f.write(detail(x, hero_pic))

    body = (
        header("")
        + '<div class=bar><div class=w><input id=q type=search placeholder="ابحث: حي، مدينة، نوع العقار" aria-label="بحث">'
        + chips(items)
        + "</div></div>"
        + f'<main class=w><p id=n>{len(items)} عقار</p><div class=grid>{"".join(cards)}</div></main>'
        + footer()
        + f"<script>{JS}</script>"
    )
    first = items[0]["id"]
    preload = (
        f'<link rel=preload as=image type="image/avif" imagesrcset="img/{first}-360.avif 360w, img/{first}-720.avif 720w" '
        'imagesizes="(min-width:600px) 360px, 100vw">'
    )
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page(f"{BIZ['name']} {BIZ['sub']} | عقارات جدة ومكة", BIZ["tagline"], body, "", "index.html", preload))
    with open(os.path.join(OUT, "favicon.svg"), "w", encoding="utf-8") as f:
        f.write(mark())
    with open(os.path.join(OUT, "404.html"), "w", encoding="utf-8") as f:
        f.write(page("الصفحة غير موجودة", "", header("", hero=False)
                     + '<main class=w style="padding:40px 16px"><h1>الصفحة غير موجودة</h1>'
                     + '<p><a class=back href="index.html" style="margin:0">→ كل العقارات</a></p></main>', "", "404.html"))
    open(os.path.join(OUT, ".nojekyll"), "w").close()

    total = sum(os.path.getsize(os.path.join(d, n)) for d, _, ns in os.walk(OUT) for n in ns)
    idx = os.path.getsize(os.path.join(OUT, "index.html"))
    print(f"Built {len(items)} listings into {OUT}")
    print(f"index.html: {idx/1024:.1f} KB  |  whole site: {total/1024/1024:.2f} MB")


if __name__ == "__main__":
    main()
