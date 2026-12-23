# Google Ads Changes After Your Yes

Optional. Only for owners who want approved budget moves and approved new search ads made in their Google Ads account for them. It uses the same robot login as the read only reports (`marketing/references/google-ads.md`), so do that first. About two minutes. Steps checked 2026-12-07; Google's page on access levels: https://support.google.com/google-ads/answer/9978556 . One step per message, and wait for "done".

`<python>` and `<scripts>` mean the same as in the skill, and `<mk>` is the `scripts` folder of the `marketing` skill.

**Say this first, plainly:** with Read only access Google itself refuses every change. Raising the robot to Standard lets `ad_launch.py apply` make the changes they approve one by one, with a code only they see, and nothing else. They can lower it back to Read only whenever they like; the weekly check keeps working either way.

## 1. Raise The Robot's Access

In Google Ads, click **Admin** in the left menu, then **Access and security**. On the **Users** tab, find the robot's email (the one that ends in `iam.gserviceaccount.com`), click its access level, choose **Standard**, and save.

## 2. Prove It

```
<python> -I <scripts>/ad_launch.py check google --account <the 10 digits>
```

It proves the robot can still read the account. Google confirms the Standard access on the first approved change, which is checked first with Google's validateOnly option, so a refused change is caught before anything happens. Then `<python> -I <mk>/accounts.py mark google-write done`.

## 3. The Ids A New Search Ad Needs

A new search ad goes into an ad group they already run. Run `<python> -I <mk>/gads_api.py pull --customer <the 10 digits> --days 30 --out brain/marketing/google` and read the ad group names, then ask which one. The ad group's address looks like `customers/1234567890/adGroups/222`; find its number in Google Ads by clicking the ad group and reading `adGroupId=` in the address bar.
