# Meta Changes After Your Yes

Optional. Only for owners who want approved budget moves and approved new ads made in their Meta ad account for them. Without it, every move and every ad is listed for them to make by hand in Ads Manager, and nothing else changes. About ten minutes. Steps checked 2026-12-07; Meta's guide to creating an ad creative: https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/basic-ad-creation/create-an-ad-creative . One step per message, and wait for "done". If a screen has moved, ask what they see and work it out with them.

`<python>` and `<scripts>` mean the same as in the skill, and `<mk>` is the `scripts` folder of the `marketing` skill.

**Say this first, plainly:** this is a second, separate key that can change their ads. It lives in their key file next to the read only one and is used only by `ad_launch.py apply`, only for changes they approved one by one with a code only they see. They can delete it any time, and Meta lets them remove the app's access in their Facebook settings.

## 1. Use The Same App

They made an app for the read only key (`marketing/references/meta-account.md`). Open it at https://developers.facebook.com/apps and go to the Marketing API use case's **Tools**, or use the Graph API Explorer at https://developers.facebook.com/tools/explorer with their app picked in **Meta App** and **User Token** chosen.

## 2. Make The Change Key

Tick `ads_management` and `ads_read`. To make new ads that run from their Facebook Page, also tick the page permissions Meta offers, such as `pages_show_list`, `pages_read_engagement` and `pages_manage_ads`, and approve their Page in the popup. Click **Get Token** (or **Generate Access Token**). Copy it, and do not paste it into this chat.

## 3. Put It In The Key File

```
<python> -I <mk>/market.py keyfile --add META_WRITE_TOKEN --open
```

They paste it right after `META_WRITE_TOKEN=`, then save and close. Never into `META_ACCESS_TOKEN`: that one stays read only.

## 4. Prove It

```
<python> -I <scripts>/ad_launch.py check meta --account act_<number>
```

The right result names their ad account and says nothing was changed. Then `<python> -I <mk>/accounts.py mark meta-write done`.

## 5. The Ids A New Ad Needs

A new ad goes into an ad set they already run, from their Facebook Page. Both ids are on screen and are not secrets: in Ads Manager, click the ad set and read its id in the side panel or the address bar; the Page id is in the Page's **About** section, under Page transparency. Ask them to tell you both.

If the token expires (Meta says a token like this lasts about 2 months), make a new one the same way.
