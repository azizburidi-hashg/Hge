# Connect Your Newsletter Tool

Checked 2026-11-15 on each tool's own pages, linked below. If a screen looks different, ask what they see and work it out with them. One step per message, wait for "done".

`<python>` and `<scripts>` mean the same as in the skill. `<mk>` is the `scripts` folder of the `marketing` skill.

The newsletter only goes to people who signed up in this tool. Ask which tool they use. If they use none, Kit's free plan is the simplest start.

## Kit (Formerly ConvertKit)

Kit's pricing page lists the API on every plan, including Free, which covers up to 10,000 subscribers with unlimited broadcasts (https://kit.com/pricing).

1. Sign in at kit.com.
2. Open account settings, then the **Developer** tab: https://app.kit.com/account_settings/developer_settings
3. Create a **V4 API key**. Copy it.
4. Run `<python> -I <mk>/market.py keyfile --add KIT_API_KEY --open`, paste the key after `KIT_API_KEY=`, save. Not in the chat.
5. Prove it: `<python> <scripts>/esp.py check --esp kit`, then `<python> -I <mk>/accounts.py mark newsletter done`.

Help: https://developers.kit.com/api-reference/authentication

## Mailchimp

Scheduling a campaign needs a paid Mailchimp plan (Essentials, Standard or Premium); the Free plan does not include email scheduling. Standard starts at $20 a month (https://mailchimp.com/pricing/marketing/).

1. Sign in at mailchimp.com.
2. Click the profile icon and choose **Profile**. Click the **Extras** drop-down, then **API keys**, then **Create A Key**, and name it "Email skill". Copy the whole key, including the part after the dash, like `-us21`. Keys made since June 22, 2026 expire after one year. Mailchimp's guide: https://mailchimp.com/help/about-api-keys/
3. Run `<python> -I <mk>/market.py keyfile --add MAILCHIMP_API_KEY --open`, paste it, save.
4. Prove it and find the audience ID: `<python> <scripts>/esp.py check --esp mailchimp`. It lists each audience with its ID. Then `<python> -I <mk>/accounts.py mark newsletter done`.

## beehiiv

Creating and scheduling posts by API is on the Pro and Enterprise plans only (https://developers.beehiiv.com/api-reference/posts/create). Pro is listed at $95 a month billed yearly (https://www.beehiiv.com/pricing).

1. Sign in at beehiiv.com.
2. Click **Settings**, then **API** under the **Workspace Settings** section, and create a key, as in beehiiv's guide: https://developers.beehiiv.com/welcome/create-an-api-key . Copy it.
3. Run `<python> -I <mk>/market.py keyfile --add BEEHIIV_API_KEY --open`, paste it, save.
4. Prove it and find the publication ID (it starts with `pub_`): `<python> <scripts>/esp.py check --esp beehiiv`. Then `<python> -I <mk>/accounts.py mark newsletter done`.

## Any Other Tool (Klaviyo, ActiveCampaign, Flodesk And Others)

`<python> <scripts>/esp.py export --work brain/marketing/launch/newsletter` writes each issue as a text file and an HTML file named by its send date. Look up that tool's current help page for scheduling a campaign, and walk them through scheduling the first one, one click at a time. The rest follow the same steps.
