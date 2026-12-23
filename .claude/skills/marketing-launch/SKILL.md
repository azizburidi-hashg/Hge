---
name: marketing-launch
description: The launch stage of the marketing kit. Shows the owner every post, blog, email, ad and budget move that is ready, takes their approval once per batch with a code only they see (and for ad accounts, a yes to each change), and then publishes through their own connected tools on schedule. Social posts through Buffer, blog posts through WordPress, emails to their own list through Kit, Mailchimp or beehiiv, new Meta and Google ads (paused unless approved as live) and budget moves through their ad accounts. Nothing publishes, sends or changes without that approval. Use after marketing-create checks the drafts, after the weekly check proposes budget moves, as the last stage of /ultramarketing, or when the person says launch it, schedule my posts, approve the batch, apply the budget moves, connect Buffer, connect WordPress or connect my newsletter.
---

# Marketing Launch

The last stage. Everything made for the owner waits here until they approve it. Then their own tools carry it out on their schedule. That is what "runs automatically" means in this kit: after their yes, the connected tools do the work, and the weekly check keeps proposing where the money goes next.

`<python>` is the first of these that works: `python3`, `py -3`, `python`. `<scripts>` is the `scripts` folder beside this file; `<mk>` and `<create>` are the `scripts` folders of `marketing` and `marketing-create`. Run every command from the folder Claude Code was opened in. Every rule in the `marketing` skill holds here too.

## How Approval Works, Said Plainly

Each tool's `review` shows you every piece, and writes an approval code to a file only the owner opens; the code is never printed. Paste every piece into your message, because the owner cannot see the command output, then give them the one line `review` printed. They run it themselves with the code from the file. A plain yes in chat is not approval. Any edit after approval cancels it. Never read, open, print or search the approval code file, and never work the code out.

## 1. Connect The Tools They Want

One at a time, after saying what each adds; "skip" means that part is listed for them to do by hand. Prove each before the next.

| Tool | What It Adds | Cost | Steps |
|---|---|---|---|
| Buffer | Posts approved social posts at their times | Free for 3 channels; Essentials $5 a month per channel billed yearly | `references/buffer.md` |
| WordPress | Schedules approved blog posts | Free with their own WordPress site | `references/wordpress.md` |
| Kit, Mailchimp or beehiiv | Schedules approved emails to their own list | Kit has a free plan; Mailchimp scheduling needs a paid plan | `references/newsletter-tools.md` |
| Meta changes | Applies approved budget moves and makes approved new ads | Free; the ads spend from their own budgets | `references/meta-writes.md` |
| Google Ads changes | The same for Google | Free | `references/google-writes.md` |

## 2. Route The Drafts

After `marketing-create`'s `drafts.py check` passes, ask the owner their time zone offset, which Buffer channel goes with which platform (`<python> -I <scripts>/schedule.py channels` lists them), whether blogs go to WordPress, and for ads, which ad set and Page (Meta) and which ad group (Google) the new ads go into, and whether approved ads should start paused (the default) or live. Then:

```
<python> -I <create>/drafts.py route --utc-offset=-05:00 --buffer instagram=<id> --buffer facebook=<id> --wordpress --meta-account act_<n> --meta-adset <id> --meta-page <id> --google-adgroup customers/<10 digits>/adGroups/<id>
```

Leave out what they do not use. It writes `brain/marketing/launch/`: `content-plan.json` (posts and blogs), `newsletter/` (emails), `ad-changes.json` (new ads) and, for ads with no account named, `ads-by-hand.md`.

## 3. Posts And Blogs

```
<python> <scripts>/schedule.py calendar --plan brain/marketing/launch/content-plan.json
<python> <scripts>/schedule.py review --plan brain/marketing/launch/content-plan.json
```

`calendar` writes the calendar (and a calendar file they can open). `review` shows every piece and puts the code in the owner's file. After they run their approve line:

```
<python> <scripts>/schedule.py push --plan brain/marketing/launch/content-plan.json
<python> <scripts>/schedule.py push --plan brain/marketing/launch/content-plan.json --confirm
```

The first lists what it will do; the second schedules it: posts on Buffer and blogs on WordPress as future posts, never published right now. Pieces marked by hand stay on the calendar for them.

## 4. Emails To Their Own List

Only to people who signed up in their newsletter tool, never a bought or scraped list.

```
<python> <scripts>/esp.py review --work brain/marketing/launch/newsletter --esp kit --time 09:00 --utc-offset=-05:00
```

(`--list <audience id>` for Mailchimp, `--publication pub_<id>` for beehiiv.) After they run their approve line: `esp.py schedule` with the same options puts each approved email on its day in their tool. Without a tool, `esp.py export --work brain/marketing/launch/newsletter` writes each email as a file to paste.

## 5. Ads And Budget Moves

New ads from `ad-changes.json`, and budget moves from the weekly check's `brain/marketing/weekly/moves-<date>.json`, go through the same three steps:

```
<python> <scripts>/ad_launch.py review --changes <file>
```

It shows each change in plain words: the budget from and to and why, or the new ad's text, picture, link and whether it starts paused or live. The owner runs the line it prints, keeping `--yes all` or naming only the changes they say yes to, like `--yes 1,3`. Then:

```
<python> <scripts>/ad_launch.py apply --changes <file>
<python> <scripts>/ad_launch.py apply --changes <file> --confirm
```

It makes only the approved changes, each once. A budget moves at most half in one change, and only if it is still what it was when the check read it; otherwise nothing changes and it says to run the check again. Without Meta or Google changes connected, give them each change to make by hand in Ads Manager or Google Ads, one click at a time.

## 6. Say What Happened

One line per tool: how many posts, blogs, emails and ads were scheduled or made, when the first goes out, anything left for them to do by hand, and anything refused and why. Then remind them in one line: the weekly check proposes the next moves, and nothing changes without their yes.

## Rules

- Nothing publishes, sends or changes without the owner's own approval code for that batch, and for ad accounts, their yes to each change.
- New ads start paused unless the owner approved them as live, and they spend only from budgets the owner already set.
- Emails go only to the owner's own signed up list. Their tool adds the unsubscribe link and address footer.
- The owner is responsible for what they publish and for the rules of each platform and place.
