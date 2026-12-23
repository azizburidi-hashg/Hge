# Google Ads, Read Only

Lets the weekly check read what each Google Ads campaign spent and brought in, live, with no downloads. About 15 minutes, once. Free. Only needed if they run Google ads. Steps checked November 2026 against Google's own guide: https://developers.google.com/google-ads/api/docs/get-started/make-first-call . One step per message, and wait for "done". If a button has moved, ask what they see and work it out with them.

**What changed in 2026:** Google retired developer tokens on September 9, 2026. Access now comes from a Google Cloud project, and no manager account is needed. https://developers.google.com/google-ads/api/docs/api-policy/developer-token

**How it stays read only:** they add a robot login (a service account) to their Google Ads account with the **Read only** access level. Google itself then refuses any change made with it. On top of that, `gads_api.py` has no code that changes anything. Say both.

`<python>` and `<scripts>` mean the same as in the skill.

## 1. Make A Google Cloud Project

Send them to https://console.cloud.google.com and sign in with the Google login they use for Google Ads. At the top, click the project picker, then **New project**, name it something like "Ads Reader", and click **Create**. If Google asks them to accept terms or add billing for a free trial, they can accept the terms. This does not need billing.

## 2. Turn On The Google Ads API

Open https://console.cloud.google.com/flows/enableapi?apiid=googleads.googleapis.com with the new project picked at the top, and click **Enable** or **Next** until it says enabled.

## 3. Ask For Explorer Access

Open https://console.cloud.google.com/google/ads-apis/overview . It shows the access level. If it says **Test**, expand **Upgrade access level** and follow it to apply for **Explorer**. Google says it usually approves this automatically. Explorer allows 2,880 requests a day on a real account, and a pull uses about 5. https://developers.google.com/google-ads/api/docs/api-policy/access-levels

## 4. Make The Robot Login And Its Key

Open https://console.cloud.google.com/iam-admin/serviceaccounts and click **Create service account**. Name it "ads-reader", click **Create and continue**, skip the optional roles, and click **Done**. Then click the new account, open the **Keys** tab, click **Add key**, **Create new key**, pick **JSON**, and click **Create**. A file downloads. Do not open it or paste it anywhere.

If Google says key creation is blocked by an organization policy, their company's Google Workspace stops it. Use the report files instead, and say so.

## 5. Install The Key

Ask where the file landed, usually the Downloads folder, and its name. Then:

```
<python> -I <scripts>/gads_api.py install-key --from "<path to the downloaded .json file>"
```

It copies the key into `~/.config/claude-skills/google-ads-key.json` without showing it, and prints the robot's email address. Ask them to delete the downloaded copy.

## 6. Add The Robot To Google Ads As Read Only

In Google Ads, click **Admin** in the left menu, then **Access and security**. On the **Users** tab, click the plus button. Paste the email address from step 5, set the access level to **Read only**, and click **Add account**. https://support.google.com/google-ads/answer/9978556

## 7. Prove It Works

The account number is the 10 digits at the top of the Google Ads screen, like 123-456-7890.

```
<python> -I <scripts>/gads_api.py check --customer 123-456-7890
```

The right result names the account and its currency, and says nothing was changed. Then:

```
<python> -I <scripts>/accounts.py mark google-read done
<python> -I <scripts>/accounts.py remember --google <the 10 digits>
```

If it says the project only has Test access, go back to step 3. If it says the key cannot see the account, check step 6 and the number. If it says the API is not turned on, go back to step 2.

**Later, for changes.** If they want approved budget moves and new search ads applied for them, `marketing-launch` walks them through raising this same robot login from Read only to Standard. Until they do, Google itself refuses any change.
