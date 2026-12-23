# Apify: Account, Token And Limit

Steps checked 2026-11-14. Help pages: https://docs.apify.com/platform/integrations/api and https://docs.apify.com/platform/console/billing . One step per message, and wait for "done". If a button has moved, ask what they see and work it out with them.

`<python>` and `<scripts>` mean the same as in the skill.

## 1. Make The Account

Send them to https://console.apify.com/sign-up . They should see a sign-up form; they can use email or a Google account. Apify says no credit card is needed for the free plan. If it asks them to confirm their email, they do that first.

Done means they can see the Apify Console, with a menu down the left side.

## 2. Copy The Token

In the left menu, click **Settings**, then **API & Integrations**. The direct link is https://console.apify.com/settings/integrations .

They should see a section called Personal API tokens, usually with one called Default. Click the copy icon beside it. If there is none, click **Create a new token** first. Do not paste it into this chat.

If they paste it into the chat anyway: do not repeat it, write it anywhere, test it or send it anywhere. Say in one line that a token pasted in chat should be treated as exposed, so they click **Create a new token** on this same page and put the new one in the key file themselves (step 3), then wait for "done".

## 3. Put It In The Key File

```
<python> -I <scripts>/market.py keyfile --add APIFY_TOKEN --open
```

They paste the token right after `APIFY_TOKEN=` with no spaces, save and close. They do this themselves; you never write a token into that file, by any tool. If another skill already put an `APIFY_TOKEN` line there, it is the same token and nothing needs to change.

## 4. Prove It Works

```
<python> -I <scripts>/fetch.py check apify
```

The right result says the token works and names their plan. This spends nothing. Then:

```
<python> -I <scripts>/market.py mark apify done
```

If it says Apify rejected the token, they copied it wrong, so go back to step 2.

## 5. Set A Monthly Limit In Apify Itself

Recommended. Everything this skill does to hold spending down is a check it runs on itself. The one limit nothing here can get around is the one Apify enforces. Send them to https://console.apify.com/billing#/limits , the Limits tab of Billing, and have them set a monthly usage limit they are comfortable with. Apify's help page says that when usage passes the limit, its services are suspended so nothing is charged beyond it. On the free plan, runs already stop when the $5 of monthly use is gone. Then:

```
<python> -I <scripts>/market.py mark apify-limit done
```

## What It Costs

Free plan: $5 of use a month, no card. Starter is $19 a month and includes $19 of use (https://apify.com/pricing). A full run of 10 competitors at free plan rates: 20 Meta ads, 20 Google ads and 30 reviews each is about $1.72, and 20 social posts on each platform they link is at most about $3.50 more if every one of them is on all five (Instagram, Facebook, TikTok, YouTube, LinkedIn). So the free $5 covers about one full run a month; Starter covers several.

## Their Ceiling

Nothing they run through this skill can cost more than $5 in one run unless they say so. To change that, they add one line to the key file themselves, such as `APIFY_MAX_USD=20`. You never edit that line, and no flag goes past it. Other skills that use Apify read the same line.
