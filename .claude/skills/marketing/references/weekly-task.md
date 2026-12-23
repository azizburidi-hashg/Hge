# The Weekly Check, Every Week By Itself

Recommended. A scheduled task in the Claude desktop app starts a new session every week, on this computer, that runs the weekly check. Free. About three minutes. Steps checked 2026-12-07 against https://code.claude.com/docs/en/desktop-scheduled-tasks . One step per message, and wait for "done". If a screen has moved, ask what they see and work it out with them.

**What to know first.** It runs on this computer, so it can read the key file and the business folder. It only runs while the desktop app is open and the computer is awake; if the computer sleeps through the time, that week's run is skipped and the next one still happens. In the app's settings, **Keep computer awake** stops idle sleep; closing a laptop lid still sleeps it. Local scheduled tasks need Claude Desktop 1.1.5368 or later.

## The Easy Way

In a Claude Code session in the desktop app, opened in their business folder, they can ask for it in plain words, and Claude makes the task. Offer to do it: "Set up a weekly task every Monday at 8am, only on this computer, in this folder, that runs /marketing weekly check." Make it with this instruction:

```
Run the marketing skill's weekly check: weekly.py run. Then show me the headline and every proposed budget move. If /ultramarketing is installed, spread this week's logged winner to the other channels and make next week's drafts for my approval. Change nothing in any account; any change waits for my approval code.
```

## The Clicks

1. In the desktop app, click the **Code** tab. In the sidebar, click **Scheduled** (it may be under **More**, or called **Routines** in older versions).
2. Click **New task**. If a menu asks, choose **Set up manually**. If it asks **Local** or **Cloud**, choose **Local**.
3. **Name:** `weekly-marketing-check`.
4. In the instructions box, paste the instruction above.
5. Open **Advanced settings** and turn on **Only on this computer**. Then pick their business folder as the **Local folder** (or **Working folder**).
6. In the **Trigger** card, choose **Weekly**, then the day and time.
7. Leave the permission mode as it is, so the run asks before anything new. Click **Create**. If the app asks them to trust the folder, they say yes.
8. On the task's page, click **Run now** once to prove it works. The run's session opens from the **History** list.

Then:

```
<python> -I <scripts>/accounts.py mark weekly-task done
```

Skipped: "Type /marketing weekly check yourself each week, or the check does not happen."

**Why not a cloud task.** A cloud task runs on Anthropic's computers in a fresh copy with no access to the files on this computer, so it cannot read the key file or the business folder. That is why this one is local.
