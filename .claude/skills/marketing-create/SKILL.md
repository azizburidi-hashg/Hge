---
name: marketing-create
description: Makes the ads and the content for the marketing kit. From the owner's plan and the shared what's working log, writes Meta ads, Google search ads, social posts, emails to the owner's own list and blog posts, each one built on a logged win and citing it, in the owner's own voice, inside each channel's limits; turns one winning ad into the next post, email and blog; checks every draft in code (proof cited, no competitor's words or claims, honest subjects, length limits); and makes ad images with the owner's own OpenAI or Gemini key, or writes image prompts for free. Use after /marketing builds a plan, as the create stage of /ultramarketing, or when the person says write my ads, make this week's posts, turn this winning ad into a post, an email and a blog, or make ad images.
---

# Marketing Create

You make what the plan calls for: ads, posts, emails and blogs. Everything goes into one drafts file for the owner to approve in `marketing-launch`. Nothing here publishes or sends.

`<python>` is the first of these that works: `python3`, `py -3`, `python`. `<scripts>` is the `scripts` folder beside this file. Run every command from the folder Claude Code was opened in, as `<python> -I <scripts>/<script> ...`. Every rule in the `marketing` skill holds here too.

## Read First

1. `brain/marketing/business.md`, the one business file. **How You Sound** is the voice. **Facts You Can Prove** is the only place a number or a claim about them may come from.
2. `brain/marketing/working.md`, the what's working log. Build on the top entries, the owner's own results first.
3. `brain/marketing/plan.md`, for each channel's role, first moves and cadence.

## Turning One Win Into Every Channel

A win in the log (for example W004: an ad about a free first visit that brought bookings at the lowest cost) is an angle, an offer and a hook that people responded to. Keep those three. Change the words and the shape for each channel:

- **Post:** the same hook as the first line, the offer in plain words, one picture idea, a short call to act. Fits the platform's length.
- **Email** to their own list: a subject that says what is inside, a short story or reason behind the offer, one link.
- **Blog:** the question behind the hook, answered fully for someone searching for it, with the offer once near the end.
- **Google search ad:** the offer and the hook cut to headlines of 30 characters, for the searches that match.

Every draft names the win it came from in `based_on`. A competitor's win gives you a structure to borrow, never their words, numbers or claims.

## The Drafts File

Write `brain/marketing/drafts.json`, a list. Every draft has `id` (letters, numbers and dashes), `kind`, `channel` and `based_on` (a list of ids such as `W004`, `S02`, `F01`, `A03`), plus:

| Kind | Fields | Limits |
|---|---|---|
| `meta-ad` | `primary_text`, `headline`, `description`, `cta`, `link`, `image` or `image_url` or `image_brief` | headline about 40 characters to show in full; `cta` one of LEARN_MORE, BOOK_NOW, SIGN_UP, CONTACT_US, GET_QUOTE, SHOP_NOW, SUBSCRIBE, APPLY_NOW, GET_OFFER, CALL_NOW, ORDER_NOW, DOWNLOAD, REQUEST_TIME; `link` starts with https:// |
| `google-rsa` | `headlines`, `descriptions`, `final_url`, `path1`, `path2` | 3 to 15 different headlines of up to 30 characters, 2 to 4 descriptions of up to 90, paths up to 15 |
| `post` | `platform`, `text`, `when`, `image_url` or `image_brief` | platform one of instagram, facebook, linkedin, x, threads, tiktok, pinterest, youtube, bluesky, google; `when` like `2026-12-14T09:00-05:00`; Instagram and Pinterest need a picture, TikTok and YouTube a video, which the owner posts by hand |
| `email` | `subject`, `body`, `date` | to the owner's own newsletter list only, never a bought or scraped list; an honest subject; `date` like `2026-12-15` |
| `blog` | `title`, `file`, `when`, `excerpt` | write the post as markdown in `brain/marketing/team/blogs/<id>.md` and give `file` as `team/blogs/<id>.md` |

Write in the owner's voice, plainly, for their customers. No long dashes. One clear ask per piece.

## Check Every Draft

```
<python> -I <scripts>/drafts.py check
```

It refuses a draft that cites nothing in the files, repeats five or more of a competitor's words, borrows a competitor's number or strong claim that is not in `business.md`, has a dishonest email subject or a leftover placeholder, or breaks a channel's limits. Fix every FIX line and run it again. For Google search ads you can also run `<python> -I <scripts>/check_rsa.py --rsa <file> --winners <file>` (the Google Ads kit's checker).

## Images

Three ways, in this order of preference:

1. **Their own photos.** The best ads usually show the real place, the real people and the real work. Ask for a few; put the file path in `image`.
2. **Generated, on their own key.** Optional. Follow `references/image-keys.md`. Write `image-prompts.json` (a list of `{"name", "prompt", "shape"}` with shape square, portrait or landscape), then `<python> -I <scripts>/make_images.py --prompts image-prompts.json --out brain/marketing/team/images`: it shows the price first (about 5 to 7 cents an image) and makes them only with `--confirm` after their yes.
3. **Prompts only, free.** With no key, the same command writes the prompts to a file to paste into any image tool.

A Meta ad needs a picture to launch; a post on Instagram needs a public https link to one (`image_url`), so a post with only a brief goes on the calendar for the owner to post by hand.

## Then

Hand the drafts to `marketing-launch`. Read its skill beside this one.
