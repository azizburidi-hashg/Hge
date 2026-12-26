# لافتة (Lafta)

A web app for Saudi real estate brokers, in Arabic. The broker pastes a messy WhatsApp property ad. Lafta reads it into fields (purpose, type, district, area, price, rooms, streets, licences…) and gives back:

- ready text for 10 outputs: Instagram, WhatsApp, TikTok, Snapchat, X (fits 280), formal, property portal, English, a 15-second reel script, and hashtags
- a poster to download: 5 templates × 3 sizes (story 1080×1920, post 1080×1350, square 1080×1080)
- a checklist of the details REGA's advertising rules ask for (advertiser name, ad licence number, FAL licence number)

Free users get 2 templates with a small "صُمّم بـ لافتة" mark, which works as free advertising. Pro (all templates, their own photo, logo and QR, no mark) is switched on with a signed activation code that you sell.

Everything runs in the browser. There is no server, no build step and no account. The ad text and photos never leave the user's device.

## Files

| File | What it is |
|---|---|
| `index.html`, `styles.css` | The page (RTL, light/dark, phone-first) |
| `config.js` | **The only file you edit**: brand, WhatsApp number, prices, payment links, public key |
| `parser.js` | Reads Arabic ads: Arabic and Latin digits, "مليون/ألف/نص", district names, per-metre prices, etc. |
| `copy.js` | Writes the text for each platform |
| `poster.js` | Draws the posters on a canvas |
| `license.js` | Checks activation codes (ECDSA P-256, public key only) |
| `app.js` | Wires it together |
| `owner.html` | **Your** panel for issuing codes. Not linked from the app |
| `supabase/lafta.sql` | Optional table that records subscription requests |
| `launch/` | Launch plan, ready-to-post content, demo video and sample posters |

## Run it on your computer

Open a terminal in this folder and run `python -m http.server 8000`, then open http://localhost:8000. Opening `index.html` by double-click mostly works too, but some browsers block code checking on `file://` pages.

## Put it online (free)

Any static host works. Upload the whole `lafta` folder.

- **Netlify Drop**: go to app.netlify.com/drop and drag the `lafta` folder in. You get a link in under a minute. You can add your own domain later.
- **Cloudflare Pages**: Create a project, choose "Direct upload" and upload the folder.
- **GitHub Pages**: this repository is **public**, so anything committed here can be read by anyone. Never commit the private key.

After you have a domain, put it in `config.js` as `siteDomain` (for example `lafta.sa`, without `https://`). It then shows on free posters and in share messages.

## Configure (`config.js`)

- `whatsapp` / `email`: where subscription requests go. Both are **empty**, so no number or email shows anywhere and the subscribe window says subscriptions open soon. To sell anonymously, use a WhatsApp number or an email that is not linked to you or your office (WhatsApp format: international, without `+`).
- `plans`: name, price in SAR, how many days a code lasts (`0` = lifetime), and `payLink`. Paste a Moyasar or Tap payment link there and the subscribe window shows a "pay now" button next to WhatsApp. Leave it empty to take payment by bank transfer through WhatsApp.
- `licensePublicKey`: the public half of your signing key. It is safe to publish.
- `supabase`: leave empty, or see below.

The founders plan says "لأول 100 مشترك فقط" (first 100 subscribers only). Keep that promise: count founders codes in the owner panel's log and delete that plan from `config.js` at 100.

## Staying anonymous

The app itself names no person, office or number. Things that can still reveal the owner:

- **Payment**: payment-gateway pages and bank transfers show the legal name of the account that receives the money.
- **The law**: Saudi Arabia's E-Commerce Law (article 6) requires online sellers to disclose certain details on their store. Check what applies before selling anonymously.
- **Where it is hosted**: a shared claude.ai artifact may show the account that made it (not checked). A static host such as Netlify under a neutral site name shows nothing about you.
- **This repository** is public under your GitHub username. Make it private if you don't want the code linked to you.
- **Sending codes**: the owner panel's WhatsApp button sends from whatever WhatsApp you are logged into. Use the separate number, or copy the message into the separate email.

## How a sale works

1. The broker taps a plan, fills in name and number, and taps "send on WhatsApp". You receive a message with the plan.
2. You send a payment link (Moyasar/Tap) or your bank details.
3. When the money arrives, open the **owner panel**, type their name and number, choose the plan and tap "إنشاء الكود".
4. Tap "إرسال عبر واتساب". The message has a link that activates Pro in one tap, plus the code to paste by hand.

The same code works on all of the customer's devices. Codes carry an expiry date; the app refuses expired codes and asks for renewal.

## The signing key

- The **public key** is in `config.js`. The app can only check codes with it, not make them.
- The **private key** makes codes. It is **not** in this repository. Your private owner-panel artifact on claude.ai holds it **encrypted**; the passphrase that unlocks it was given to you separately, in the Claude chat where Lafta was built. Open the panel, type the passphrase once (that browser then keeps the key), tap "إدارة المفتاح" then "نسخة احتياطية من المفتاح", and save the text in a password manager. The panel alone, without the passphrase, cannot make codes.
- If the private key leaks, anyone can make codes. Then open `owner.html`, tap "إنشاء مفتاح جديد", put the new public key in `config.js` and publish again. Old codes stop working, so re-issue codes to paying customers.
- `owner.html` in this folder holds no key. When you open it on your computer, paste the private key once and it is kept in that browser only.

## Optional: record subscription requests (Supabase)

1. In Supabase, open the SQL editor and run `supabase/lafta.sql`.
2. Put the project URL and the anon (or publishable) key in `config.js` under `supabase`.
3. Each time someone taps "send on WhatsApp", a row with plan, name, number, FAL number and site is added. Visitors can only add rows; you read them in the dashboard.

If you turn this on, you are collecting personal data. Saudi Arabia's Personal Data Protection Law applies: say on the page what you collect and why, and keep it only as long as you need it.

## What was tested

- The ad reader on sample ads in Node: land with a per-metre price, a villa with licences, a yearly flat rent, a "wanted" request with a budget, a building with income, land given as 20×30 with a bid and a seller's limit, and a daily rest-house rent.
- The whole page in Chromium (Playwright) on desktop and on a phone-sized screen: pasting, all 10 text outputs, all 15 poster combinations, no script errors, no sideways scrolling on the phone.
- Codes: issuing in the owner panel, one-tap activation in the app, a tampered code is refused.

Not tested: Safari on a real iPhone, older Android browsers, real payments.

## Honest limits

- Pro is checked in the browser. Someone technical could edit the page to unlock it. The codes stop casual sharing, not a determined developer. That is normal for a low-price tool.
- The REGA checklist helps brokers remember the required details. It is not legal advice; the rules can change, and REGA's own pages are the reference.
- The ad reader is rule-based. It handles common Saudi ad wording well, but brokers should always check the fields before posting.
