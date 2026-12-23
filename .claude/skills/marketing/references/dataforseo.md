# DataForSEO: Account, Login And Monthly Ceiling

Checked 2026-11-15. Help pages: https://docs.dataforseo.com/v3/auth/ and https://dataforseo.com/help-center/minimum-payment . One step per message, and wait for "done". If a screen has moved, ask what they see and work it out with them.

`<python>` and `<scripts>` mean the same as in the skill.

**What it adds.** Nobody outside a business can see its real website visits. DataForSEO estimates them from who ranks for what on Google and how often people search. This skill uses it twice: to rank each competitor's pages by estimated monthly visits from Google (so "the pages bringing them the most traffic" has a number behind it), and to find more competitors that win the same searches as you.

**What it costs.** Read on https://dataforseo.com/pricing/dataforseo-labs/dataforseo-google-api on 2026-11-15: $0.012 a request plus $0.00012 a row. The top 20 pages of 10 competitors is about $0.15, and looking for more competitors is about $0.02. New accounts get a $1 trial credit. The smallest top up is $50 (https://dataforseo.com/pricing), and the balance does not expire.

## 1. Make The Account

Send them to https://app.dataforseo.com/register . They fill in the form and confirm their email.

Done means they can see the DataForSEO dashboard.

## 2. Find The API Login And Password

Send them to https://app.dataforseo.com/api-access . It shows an API login, which is their email, and an API password. The API password is made for them and is not the password they chose. It shows for the first 24 hours after sign up; after that a **Send by e-mail** button sends it. Do not paste either into this chat.

If they paste them into the chat anyway: do not repeat them, write them anywhere, test them or send them anywhere. Say in one line that a password pasted in chat should be treated as exposed, so they change the API password on that page and put the new one in the key file themselves (step 3), then wait for "done".

## 3. Put Them In The Key File, With A Monthly Ceiling

```
<python> -I <scripts>/market.py keyfile --add DATAFORSEO_LOGIN --add DATAFORSEO_PASSWORD --add DATAFORSEO_MAX_USD --open
```

They fill in all three themselves, save and close:

```
DATAFORSEO_LOGIN=the email they signed up with
DATAFORSEO_PASSWORD=the API password from step 2
DATAFORSEO_MAX_USD=3
```

The last line is the most this computer may spend there in a calendar month. They pick the number. Until that line has a number in it, nothing is bought there. You never set or change it. If another skill already put these lines there, they are the same login and nothing needs to change.

## 4. Prove It Works

```
<python> -I <scripts>/fetch.py check dataforseo
```

This call is free and shows the balance. Then:

```
<python> -I <scripts>/market.py mark dataforseo done
```

If it says the login was refused, the password is probably the account one instead of the API one: back to step 2.

## 5. Top Up Only If They Want More

The $1 trial covers several runs. If they want more, the top up is in the same dashboard, $50 at least. Ask what they see there; do not guess at the screen.
