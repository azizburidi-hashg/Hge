# Samat Alsakan: the fast website

A static, Arabic (right-to-left) real-estate website for سمات السكن built from the same 26 listings as the app.
Built for speed: no framework, no web fonts, no trackers, no external requests.

- **Home page:** about 8 KB gzipped HTML with all CSS inlined and ~1 KB of JS (search + filters by sale/rent/wanted and type)
- **Photos:** AVIF with WebP fallback, sized for the screen (360 / 720 / 1080 px), lazy-loaded below the fold,
  with width/height set so nothing jumps while loading
- **One page per property** in `p/`, with WhatsApp (message pre-filled with the property) and call buttons,
  plus schema.org data for search engines
- Measured locally in Chromium: page loaded in ~0.13 s, largest paint ~0.29 s (from disk; real numbers depend on the network)

## Rebuild after listings change
```
python3 samat-app/scripts/sync_listings.py   # pull the latest listings from samat-alsakan.com into the app
python3 fast-site/build.py                   # regenerate fast-site/public
```
Needs Python 3.9+ and Pillow. Then commit `fast-site/public`.

## Put it online (free, GitHub Pages)
1. Repo **Settings > Pages > Build and deployment > Source: GitHub Actions**.
2. Run **Actions > Deploy fast site > Run workflow** (or push a change to `fast-site/public`).
   By default GitHub Pages only deploys from the repo's default branch; deploy from there, or allow this branch under
   **Settings > Environments > github-pages**.

Or open `fast-site/public/index.html` directly, or upload the `public` folder to any static host.
