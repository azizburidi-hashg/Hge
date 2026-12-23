# Customers By Channel

Recommended. Ad accounts only know about ads. This file tells the weekly check how many customers came from every channel, including Google search, social posts, email and referrals, so the plan can move money toward the channels that really bring customers. Free. About five minutes, then once a week (or let the weekly task remind them). Steps checked 2026-12-07 against Google's help page: https://support.google.com/analytics/answer/9317657 . One step per message, and wait for "done". If a screen has moved, ask what they see and work it out with them.

`<python>` and `<scripts>` mean the same as in the skill.

## Pick Where Customers Are Counted

Ask in one line: "Where do you see your new customers: Google Analytics, your booking tool, your shop, or your CRM?" Then take the matching way below.

## From Google Analytics

This works when their site counts a booking, a form or a purchase as a key event in Google Analytics.

1. Open https://analytics.google.com and pick their property at the top.
2. In the left menu, click **Reports**, then **Acquisition**, then **Traffic acquisition**.
3. At the top right, set the dates to the last 7 days.
4. In the top right of the report, click **Share this report**, then **Download File**, then **Download CSV**.
5. The file lands in their Downloads folder. Ask for its name.

The file has a channel column (such as Session primary channel group) and a **Key events** column. If Key events shows 0 everywhere, their bookings or forms are not counted as key events yet: say so plainly and use another way below for now.

## From A Booking Tool, A Shop Or A CRM

Most of these can export new customers or bookings with where they came from (often called source, referral or channel). Look up that tool's current help page for exporting, turn it into clicks, and walk them through it. If the tool does not record where customers came from, they can keep the file by hand: a spreadsheet saved as CSV with two columns.

```
channel,customers
Google search,6
Instagram,3
Email,2
Referral,4
```

An optional third column, `spend`, holds what that channel cost that week.

## Tell The Check Where It Is

```
<python> -I <scripts>/accounts.py remember --customers "<full path to the file>"
<python> -I <scripts>/accounts.py mark customers done
```

Each week they replace the file with the new one in the same place, or tell you its new name. Skipped: "The weekly check sees only ads, so free channels like search, social posts and email are judged by nothing."
