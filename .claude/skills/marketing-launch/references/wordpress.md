# WordPress: An Application Password

Steps checked 2026-11-15. Help pages: https://make.wordpress.org/core/2020/11/05/application-passwords-integration-guide/ and https://developer.wordpress.org/rest-api/reference/posts/ . One step per message, and wait for "done". If their screen differs (WordPress.com, an older WordPress, a security plugin that turns this off), ask what they see and work it out with them.

`<python>` is the same as in the skill. `<scripts>` is the `scripts` folder of this skill, and `<mk>` the one of the `marketing` skill.

**What it adds.** Your approved blogs go into WordPress as scheduled posts, each publishing itself on its date. Without it, each blog is a file you paste into WordPress yourself, and the calendar says when.

**What it costs.** Nothing. Application passwords are built into WordPress since version 5.6. An application password only works for logging in through the API, it can be revoked on its own, and it never shows their real password to anyone.

## 1. Open Their Profile

They log in at their site's address followed by `/wp-admin`. In the dark menu on the left, **Users**, then **Profile** (on some sites the menu says **Profile** directly). The user needs to be an Author, Editor or Administrator to schedule posts.

## 2. Make The Application Password

Near the bottom of the profile page is **Application Passwords**. In **New Application Password Name**, type something like Content Skill, then click **Add New Application Password**. WordPress shows a new password in groups of four letters, once. They copy it. Do not paste it into this chat. If the section is missing, a plugin or their host has turned it off; ask what they see.

## 3. Put Three Lines In The Key File

```
<python> -I <mk>/market.py keyfile --add WORDPRESS_URL --add WORDPRESS_USER --add WORDPRESS_APP_PASSWORD --open
```

They fill in their site's address starting with https://, their WordPress username, and the application password (the spaces can stay), save and close. They do this themselves.

## 4. Prove It Works

```
<python> <scripts>/schedule.py check wordpress
<python> -I <mk>/accounts.py mark wordpress done
```

It reads who they are and whether they can publish, and posts nothing. To take the access away later: the same profile page, **Revoke** beside the password.

## How Scheduling Works Here

Every approved blog goes in as a scheduled post (status "future") with its date, and WordPress publishes it on that date. Nothing goes in as published now, and a time less than 15 minutes away is refused. To pull one back before it goes out: open it in WordPress, click the status in the right panel, choose **Draft**, and save.
