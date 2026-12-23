# Firecrawl: Account And Key

Steps checked 2026-11-14. Help pages: https://docs.firecrawl.dev/introduction and https://www.firecrawl.dev/pricing . One step per message, and wait for "done". If a button has moved, ask what they see and work it out with them.

`<python>` and `<scripts>` mean the same as in the skill.

## 1. Make The Account

Send them to https://www.firecrawl.dev/signin?view=signup . They should see a sign-up form; they can use email or a Google account. Firecrawl's free plan has 1,000 credits a month and needs no card, so if a screen asks for a card or a plan, they choose Free.

Done means they can see the Firecrawl dashboard.

## 2. Copy The Key

Send them to https://www.firecrawl.dev/app/api-keys . They should see their API key, a line of letters and numbers that starts with `fc-`, with a copy button beside it. Click copy. Do not paste it into this chat.

If they paste it into the chat anyway: do not repeat it, write it anywhere, test it or send it anywhere. Say in one line that a key pasted in chat should be treated as exposed, so they make a new one on this same page and put the new one in the key file themselves (step 3), then wait for "done".

## 3. Put It In The Key File

```
<python> -I <scripts>/market.py keyfile --add FIRECRAWL_API_KEY --open
```

That opens the key file in their text editor, and prints how to open it if it could not. They paste the key right after `FIRECRAWL_API_KEY=` with no spaces, save and close. They do this themselves; you never write a key into that file, by any tool.

## 4. Prove It Works

```
<python> -I <scripts>/fetch.py check firecrawl
```

The right result says the key works. It reads one test page, which uses 1 of their 1,000 free credits. Then:

```
<python> -I <scripts>/market.py mark firecrawl done
```

If it says Firecrawl rejected the key, they copied it wrong, so go back to step 2. If it could not reach Firecrawl, check their internet connection and try again.

## What It Costs

Free plan: 1,000 credits every month, no card. A page read is 1 credit, a site map is 1 credit, and a search is 2 credits per 10 results. A full run of 10 competitors uses at most about 70 credits. The free plan allows 10 requests a minute, so the skill waits between calls.

Hobby is $19 a month, or $16 a month billed yearly, for 5,000 credits. Only needed for many markets or frequent refreshes. On any paid plan, Firecrawl adds credits automatically when they run out unless they set a monthly pay-as-you-go limit in their billing settings: enter 0 there to turn it off, or a cap they are comfortable with.

## Their Ceiling

Nothing they run through this skill can use more than 150 Firecrawl credits in one run unless they say so. To change that, they add one line to the key file themselves, such as `FIRECRAWL_MAX_CREDITS=300`. You never edit that line, and no flag goes past it.
