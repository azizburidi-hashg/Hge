# Lafta launch plan

## First, the honest maths

Nothing was sold overnight. A new app does not make $1M in one night, and I will not pretend otherwise or fake numbers.

What $1M means here: $1M ≈ 3.75M SAR (the riyal is pegged at 3.75 to the dollar). On the yearly plan (399 SAR) that is about 9,400 subscribers. Saudi Arabia had **more than 86,000 licensed real estate brokers** in July 2025 ([Okaz](https://www.okaz.com.sa/economy/na/2205560)). So $1M a year would need roughly 1 broker in 9 to pay. That is a multi-year goal, not a week.

What is realistic: brokers post ads every day, and every ad needs text for several platforms and a design. Lafta saves that work in seconds, free, from a phone. The free posters carry "صُمّم بـ لافتة", so every free poster a broker posts advertises the app to other brokers. The plan below is about getting the first paying users this week, then letting that loop grow.

Targets for week 1 (targets, not predictions): 300 people try it, 30 subscription requests on WhatsApp, 10 paid.

## If you want to stay anonymous

The app shows no person, office or number. To keep it that way: launch from new accounts made only for Lafta (Instagram, TikTok, X, Snapchat), skip messages to people who know you, and put a WhatsApp number or email that is not linked to you in `config.js`. Payment pages and bank transfers still show the receiving account's legal name, and Saudi Arabia's E-Commerce Law asks online sellers to disclose certain details, so fully anonymous selling may not be possible. Check before you take money.

## Morning checklist (about an hour)

1. **Try it yourself.** Open the app link, paste one of your own real ads, download a poster. If a field is read wrong, tell me the ad and I'll fix the reader.
2. **Put it online.** Fastest: drag the `lafta` folder onto app.netlify.com/drop and you get a public link. (The claude.ai artifact link is private to you until you share it from claude.ai, and downloads are more awkward there for visitors.)
3. **Payment.** Today: take bank transfer or STC Pay through WhatsApp. This week: open a [Moyasar](https://moyasar.com/en/) or [Tap](https://www.tap.company/en-sa) account and create payment links for 49, 399 and 299 SAR, then paste them as `payLink` in `config.js`. Both need a commercial registration (or a freelance document) and a Saudi bank account. Their fees are not on their public pages; check them when you sign up. Ask your accountant whether your current CR covers selling software subscriptions.
4. **Owner panel.** Open the private owner-panel link. Back up the private key (it shows how). Issue a test code to yourself and activate it.
5. **Post** the launch content from `CONTENT.md` on your accounts, with the demo video from `media/`.
6. **Message 20 brokers you know personally** (template in `CONTENT.md`). Personal messages only. Never bulk-message strangers: WhatsApp bans numbers for it, and it burns the brand.

## Pricing

| Plan | Price | Why |
|---|---|---|
| Free | 0 | Unlimited text and 2 templates with the Lafta mark. It is the growth engine; keep it generous. |
| Monthly | 49 SAR | Less than one paid design on a freelance site. Easy yes. |
| Yearly | 399 SAR | Equals 33 SAR a month. Main plan to push. |
| Founders (lifetime) | 299 SAR | First 100 only. Brings in early cash and loyal users. **Keep the promise**: count founders codes in the owner panel log and remove the plan at 100. |

Later, when brokers ask: an office plan (for example 5 codes for 999 SAR a year), and custom templates in an office's own branding as a paid setup.

If your business is VAT-registered, prices must include 15% VAT or say clearly that they don't.

## Channels, in order of expected return

1. **Your own network**: brokers you already know, your office's contacts, broker WhatsApp groups you are a member of (where the rules allow promotion).
2. **Value-first messages**: when a broker posts an ad on X or a property site, make a free poster from their ad with Lafta and send it to them: "صممت إعلانك هذا بلافتة، خذه مجاناً". Five a day, by hand, personal. It shows the product instead of describing it.
3. **Short videos** (TikTok, Reels, Snapchat): the before/after is the hook: an ugly WhatsApp ad turns into a clean poster in seconds. Scripts are in `CONTENT.md`.
4. **Useful posts about REGA's ad rules.** Brokers must show the advertiser name, the ad licence number and the FAL licence number in ads ([Bayut summary](https://www.bayut.sa/blog/en/market-trends/rega-regulations/)). REGA approved new real estate marketing and advertising regulations in May 2026 ([LexisNexis](https://www.lexisnexis.com/blogs/amppage/192/ksa-real-estate-authority-approves-marketing-advertising-regulations)) and runs an ad-licence lookup service ([REGA](https://rega.gov.sa/en/media-center/news-announcements/rega-launches-real-estate-advertisement-license-inquiry-service/)). Lafta's checklist covers the three details above. Some news summaries also mention a QR code requirement; I could not confirm that in the regulation text, so don't claim it.
5. **Offices and FAL course providers**: one office manager can buy for 5 to 20 brokers.

## The first 7 days

| Day | Do |
|---|---|
| 1 | Publish the site. Post the launch video on every account. Personal messages to 20 brokers. |
| 2 | Before/after reel. Reply to every comment and DM within the hour. 5 value-first posters. |
| 3 | X thread: "what must every property ad show" (REGA details) with the checklist, ending with Lafta. 5 value-first posters. |
| 4 | Visit or call 5 offices. Offer the founders plan for the manager and a quote for the team. |
| 5 | Share real results only: a real poster a customer posted, with their permission. Post the real founders count. |
| 6 | TikTok: "3 mistakes that make buyers skip your ad". 5 value-first posters. |
| 7 | Review the numbers below. Ask every paying user what to improve and whether you may quote them. |

## Numbers to watch

The app has no tracking (by design, for privacy). To count visits, add Cloudflare Web Analytics or Plausible, which don't use cookies. Count every day:

- visits (from analytics), subscription requests on WhatsApp, codes issued (owner panel log), money received
- which post or message each buyer came from (ask them)

If requests come but nobody pays: make paying easier (payment links) or offer the monthly plan first. If nobody asks: the message or the channel is wrong; try a different hook, not a lower price.

## Next steps I can do with you

- Type `/marketing` and paste the live link: it studies competitors and their ads and builds a full plan.
- `marketing-council` can debate the offer and hooks; `sellbird-outreach` can help with first messages and replies.
- I can add analytics, a team plan, more templates, or an English version once you see what brokers ask for.

## Risks

- REGA's rules can change. Re-check the checklist against REGA's pages every few months.
- Pro is checked in the browser, so it can be bypassed by a developer. Fine at this price; revisit if it grows.
- This repository is public. The private signing key is not in it, and must never be added.
- If you turn on Supabase lead capture you collect personal data, so the Personal Data Protection Law applies.
