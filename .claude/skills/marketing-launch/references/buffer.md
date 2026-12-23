# Buffer: Account, Channels And Key

Steps checked 2026-11-15. Help pages: the article "Connecting your channels to Buffer" in Buffer's help center at https://support.buffer.com , and https://developers.buffer.com/guides/authentication.html . One step per message, and wait for "done". If a screen has moved, ask what they see and work it out with them.

`<python>` is the same as in the skill. `<scripts>` is the `scripts` folder of this skill, and `<mk>` the one of the `marketing` skill.

**What it adds.** Buffer posts your social posts at the times on the calendar, on its own, after you approve the plan. Without it, the calendar file says what to post where and when, and you post each one yourself.

**What it costs.** Read on https://buffer.com/pricing on 2026-11-15: the Free plan connects up to 3 channels with 10 scheduled posts per channel at a time, and includes 1 API key. Essentials is $5 a month per channel billed yearly, with unlimited scheduled posts. The free plan is enough to start; a month of posts on more than 10 per channel needs Essentials.

## 1. Make The Account

Send them to https://buffer.com and have them sign up for the Free plan. Done means they see their Buffer dashboard.

## 2. Connect Their Channels

In Buffer, click **+ New** in the top bar and choose **Connect a New Channel** (if channels are already connected, **Connect New Channel**). Click the network and follow its own sign-in prompts. They sign in themselves, inside Buffer's window; never ask for a social password. Buffer's help page lists what it can post to: Facebook Pages (not personal profiles), Instagram Business and Creator accounts, LinkedIn Pages and profiles, X, Threads, Pinterest, TikTok, YouTube Shorts, Bluesky and Google business profiles. For a LinkedIn Page they need to be a Super Admin; for a Facebook Page, full control.

## 3. Make The Key

Go to https://publish.buffer.com/settings/api (Settings, then API). Create a new API key and copy it. Do not paste it into this chat. If they paste it anyway: do not repeat it, write it anywhere, test it or send it anywhere; say it should be treated as exposed, and have them delete it on that page and make a new one.

## 4. Put It In The Key File

```
<python> -I <mk>/market.py keyfile --add BUFFER_API_KEY --open
```

They paste the key right after `BUFFER_API_KEY=` with no spaces, save and close. They do this themselves.

## 5. Prove It Works, And Get The Channel Ids

```
<python> <scripts>/schedule.py check buffer
<python> <scripts>/schedule.py channels
<python> -I <mk>/accounts.py mark buffer done
```

`check` reads their organization and posts nothing. `channels` lists each connected channel with its id; the plan uses those ids. Instagram and Pinterest posts need a picture at a public https link; TikTok and YouTube are video, so those go on the calendar for them to post.
