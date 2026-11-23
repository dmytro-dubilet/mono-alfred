# Alfred: plugin protocol

These are the mechanics of Alfred issues. The content (what to show, how to analyse, what
«так» / "yes" and "OK" mean) is in the rules that come from Alfred in `get_inbox_state`.

## 1. Rules: where they come from and which wins

`get_inbox_state` returns:
- `rules` — the company rules (version + full text). This is the only source of
  digest rules: the plugin holds no copies. No `rules` or an error — do not build
  the issue; say in one line that Alfred is unavailable.
- **Rules — once per chat.** The full rules text (~33k characters) used to pile up
  in the day's chat every hour and made every next step more expensive. So pass
  `rules_version` to `get_inbox_state` and `get_alfred_snapshot` — the version whose FULL
  TEXT you can currently see in this chat. If it is current, `rules` comes back as
  `{version, unchanged: true}` without text — work from the text read earlier in this
  chat. First call in the chat, the chat was compacted, or you are not sure you see the
  whole text — do not pass `rules_version`: the full text comes back; read all of it.
  Do not pass the version to helpers — they have a fresh context.
- `personal_rules` — the employee's personal rules.

Order of precedence: company rules → personal rules → requests in the session. A personal
rule applies only if it does not contradict the company rules. Hard limits (section 1 of
the company rules) cannot be overridden by a personal rule.

## 2. The employee's personal rules

- **Add** («запам'ятай: …» / "remember: …", «надалі …» / "from now on …", «не показуй
  мені …» / "don't show me …"): phrase one clear rule, check that it does not contradict
  the company rules, show it to the employee and after «так» / "yes" save it with
  `add_inbox_personal_rule`. If it contradicts — do not save, and explain in one line which
  company rule it conflicts with. If it contradicts another personal rule of the employee —
  ask which one wins and record the answer as a clarification in the rule (choosing silently
  is not allowed).
- **Show** («мої правила» / "my rules"): `list_inbox_personal_rules`, as a numbered list.
- **Delete** («видали правило 2» / "delete rule 2"): `delete_inbox_personal_rule` by id from the list.
- **Suggest a rule:** if the employee corrects the same thing a second time — ask once,
  in the employee's language: "Make this your rule?"
- **Up to the Alfred owner:** never offer this yourself. Only if the employee asks to pass
  on a suggestion or complaint — a feedback ticket per the company rules (section 7a).
  Neither the employee nor the assistant changes the company rules themselves.

## 3. Cycle mechanics

- **Helpers (speed).** Collection and analysis (steps 2–3 below) are done by two plugin
  helpers launched AT THE SAME TIME — both calls in one message:
  `mono-alfred:alfred-mail` (mail) and `mono-alfred:alfred-slack` (Slack); Coachella cards come
  from the page itself. If they are not found that way — the same
  names without `mono-alfred:`. Any Alfred subagent — a helper or a general agent in its
  place — is launched with the Sonnet model (`model: "sonnet"`, if the subagent tool has
  that field): Opus for collection and drafts costs three times as much for no benefit.
  Each one's task contains ONLY the local issue time, the issue language, and whether this
  is the first issue; in the Claude Code terminal — also the line "no alfred_mark". Nothing
  else: no hints about what to check or show ("see whether the colleague replied"). Only unread
  messages get into the issue, even a reply to the employee's own message; something they
  have read does not become an item. If the employee asked "did X reply" themselves — answer
  them in the dialog, not in the issue. The server checks this: a new Slack item
  that is not among the unread in the latest snapshot will not be saved by `save_inbox_state`
  (`not_unread`, with keys) — remove those items from the issue and from `pending_upsert`
  and save again.
  Each returns JSON: `new` / `changed` items with a ready card (`card`),
  `unchanged` without a card, `gone` — handled ones. `unknown` (the item had no `fp`
  yet) the helper rebuilds as new, without "🔄 updated". No helpers (no subagent
  tool) — do the same yourself, and read Slack with one
  `get_alfred_snapshot` call.
- **Do not rebuild what has not changed.** An `unchanged` item (the object has the same `fp`
  as saved in `pending`) is shown from the saved `card` in full, word for word: the source
  and links are not re-read, the opinion and draft are not rewritten. Only `new` and
  `changed` are rebuilt (marked "🔄 updated").
- **Do not bloat the day's chat.** Only finished items come back into the chat, without
  raw emails and messages.
- **Snoozed items (`snoozed`).** The command «N. відклади <коли>» / "N. snooze <when>"
  (rules, section 8) puts into `snoozed[<key>]` the time until which the item is not shown:
  `until` — local time with zone, `since` — when it was snoozed, `summary` — one line.
  The time follows the employee's words: «до 15:00» / "until 15:00", «на 2 години» / "for 2
  hours", «до завтра» / "until tomorrow" / no time — the first issue tomorrow (07:M),
  «до понеділка» / "until Monday" — the first issue on Monday. Reply in one line, in the
  employee's language: "⏰ N — snoozed until <time>, will send it in the <HH:M> issue". Save
  `set.snoozed` right away (replies session). In the cycle a snoozed item lives as a normal
  one (helpers check it, `pending` is updated, `gone` removes it from `snoozed` too), but
  until `until` has come it does not get into the issue or the number map. The first issue
  after `until` shows it as a full card marked "⏰ reminder: snoozed <since>" (and
  "🔄 updated" if it changed) and removes it from `snoozed`. At the end of the issue, one
  line if there are snoozed items: "⏰ Snoozed: N (next — <time>)". Do not mark the mail of
  a snoozed item as read.
- **Quiet issue (nothing changed).** A scheduled cycle first cheaply checks whether anything
  has changed since the last issue, and if not — does not launch the helpers, and the issue
  is one line. The check (step 2 of the cycle order); everything must hold:
  - the cycle is scheduled (task, `[ALFRED-CHAIN]`, `[ALFRED-CRON …]`), not «онови» / "refresh"
    and not the morning 07:M that opens the day's chat;
  - the last full issue (`issues`, from the end — the first one without `quiet`) is today, in
    this chat, and not older than 3 hours;
  - no item in `snoozed` has reached its `until`;
  - `get_alfred_snapshot(phase = "quiet_check")` — one call, both sources: all keys have
    `pending_status` = `unchanged`; not a single object (`slack_unreads.items`,
    `slack_channels` and their messages with `key`) with a key that is not in `pending`; no `rate_limited` and nothing unchecked in `coverage`;
  - Gmail — two searches: unread in the last 7 days (`is:unread newer_than:7d {in:inbox in:sent}`) —
    exactly the same threads as the `mail:` keys in `pending` (without `mail_handled`); and
    no unread emails newer than `last_check.mail` (`after:<unix time>`).
  If even one does not hold — a normal full cycle (steps 2–7) with no notes about the check.
  If all hold — a quiet issue:
  - text: the heading `## 📥 Alfred HH:MM` and one line "Nothing new. N items pending —
    they are in the HH:MM issue above, reply to them as usual" (HH:MM — the time of the
    last full issue); the "⏰ Snoozed" line, if any. N = 0 —
    "Nothing to show";
  - `save_inbox_state(patch)`: append a new issue to the END of `set.issues`:
    `{"id": <time>, "quiet": true, "map": <map of the last full issue>}` —
    replies by number under the quiet line work on the same map; `last_check` —
    the time of this check. Do not touch `pending`;
  - the chain is already set in step 1a.
- **State between cycles** is stored on the Alfred page: read with `get_inbox_state`,
  saved with `save_inbox_state` — changes only (`patch`), schema in section 4.
  Do not use local files for state.
- **Cycle order:**
  1. `get_inbox_state(phase = "cycle")` — profile, rules, personal rules, state and its
     `updated_at`; an issue the employee asked for themselves («онови» / "refresh" etc.) — `phase = "manual"`.
     If `rules.weekend_skip` came — do only what `rules.body` says. The slot was cancelled (`skip_slot`) — this is a cancelled issue firing.
     `ui_mode` = `web` and `mail_on_server` = true — go no further: section 3a (no schedule).
  1a. Right away, before collecting data, set the next cycle per the chain rules (decided by
     the profile and `runner` from step 1). That way a cycle that breaks off midway (connection
     lost, Alfred did not answer, Cowork was closed) does not stop the issues for the rest of
     the day: the next one still comes. A service step: do not mention it in the issue (except
     the lines about a switch-over, a skip and a cancellation).
  2. Scheduled cycle — the "Quiet issue" check (above); nothing changed —
     quiet issue, then step 7. Otherwise — launch the three helpers
     at the same time (above, "Helpers").
  3. All helpers have returned — immediately, as the very first action, `alfred_mark(event = "helpers_done")`
     (cycle timing; no such tool — skip it; in the Claude Code terminal do not call it — it
     is not in the permission list, the prompt would stop the scheduled issue). Assemble the items: `new`/`changed` — the helpers' cards, `unchanged` — `card`
     from `pending`, `gone` — delete from `pending` (and from `snoozed`). Items in
     `snoozed` whose `until` has not come yet — set aside, do not show
     (above, "Snoozed items"). New and changed items — with `fp`
     and `card`; `last_check` and `waiting_author` — from the helpers' answers.
  4. Assemble the issue: the main list, then "📢 Slack channels", the 📅 lines and
     the helpers' notes (`notes`) — one line each.
  5. `save_inbox_state(patch, if_updated_at = updated_at from step 1, plugin_version = version from SKILL.md)` — before sending
     the issue, so the number map is already saved. The `patch` holds ONLY changes:
     `pending_upsert` — `new`/`changed` items in full (with `fp` and `card`),
     `pending_delete` — keys of `gone` and handled items, `set` — `last_check`, `issues`,
     `shown`, `waiting_author`, `skip_slot`, `snoozed` (each field whole, if it
     changed; do not leave keys in `snoozed` that are not in `pending`).
     Do NOT pass unchanged items and their `card`: they are already saved. Answer
     `state_changed` (another session saved first) — `get_inbox_state` again,
     carry over your changes, save again.
  6. The next cycle is already set (step 1a). If it could not be set in step 1a — set it
     now.
  7. Send the issue.
- **Email on «так» / "yes".** «так» / "yes" on an item with an email draft — send the email, do not
  create a draft: reply in the same thread (`reply` of the Gmail connector; a new email —
  `send_message`), exactly the text shown, to the same recipients as in the draft
  (to all original ones — only if that is the practice in the thread). After sending — remove
  "unread" from the thread and drop the item (`pending_delete`). Sending failed (no
  tool, no permission, an error) — create a Gmail draft in the same thread and say in one
  line, in the employee's language: "Couldn't send the email (reason) — draft in Gmail: link";
  the item stays until "OK".
- **Replies session.** After carrying out the employee's commands: a fresh `get_inbox_state(phase = "replies")`
  → record what was handled and what remains → `save_inbox_state(patch)` with `if_updated_at` and `plugin_version`
  (handled — in `pending_delete`, changed items — in `pending_upsert`)
  (the hourly cycle may have saved the state while the employee was replying).
- **Command counter (`actions`).** In every `save_inbox_state` after carrying out the employee's
  commands (replies session, email on «так» / "yes", cycle on «онови» / "refresh") pass `actions` —
  how many items the commands processed SINCE THIS SESSION'S PREVIOUS SAVE (not a running
  total; do not pass zeros). Count by the result, not by the word: `executed` —
  Alfred did an action outside the chat: sent an email / message,
  published a comment, carried out an «Ал, …» / "Al, …" instruction; `handled` — the item
  was only marked as handled (including "OK" on the channels block = 1); `gist` — the employee
  replied with the gist (count it also when the draft was then sent — that is also `executed`);
  `instruction` — the employee gave an «Ал, …» / "Al, …" instruction; `snooze` — the item was snoozed; `refresh` — the employee asked to
  «онови» / "refresh". Do not count unsubscribes and personal rules — the page sees them. Numbers only, no text.
  Save rejected (`state_changed`) — pass the same `actions` on the retry.

## 3a. Web mode (`profile.ui_mode` = `web`)

The employee replies to items on the Alfred page, not in the chat.

**The page reads everything itself (`profile.mail_on_server` = true).** The page finds what is new and
changed in mail, Slack and Coachella and wakes the employee's Claude itself (routine): the
message `[ALFRED-WEB cycle] …` — call `get_alfred_raw_items` and carry out its `instructions`
(each item's source is already there; cards — with one `alfred_put_items`), read nothing else.
Alfred then has no schedule of its own:
- the `Alfred` task, the chain (`[ALFRED-CHAIN]`, `[INBOX-CHAIN]`) or the terminal schedule
  (`[ALFRED-CRON …]`) fired — after step 1 of the cycle collect nothing, do NOT set the next cycle,
  and say one line in the chat: "Alfred works on the Alfred page — the page wakes me itself, there are
  no scheduled issues". Do not delete tasks and scheduled messages (deleting them needs the
  employee's confirmation) — the chain dies out by itself, the morning task answers with this line;
- «онови» / "refresh" and any request for a fresh issue — the same line and a link to the Alfred page.

**The page does not read mail (`mail_on_server` absent or false)** — a scheduled cycle, as in section 3,
with differences:
- No issue in the chat: no heading, cards, numbers, `issues`, quiet issue or "⏰ Snoozed" line.
  The chain (step 1a) and helpers — as usual; add the line "web mode" to the helpers' task —
  they return `fields` instead of `card`.
- The cycle's result (instead of steps 4–5 and 7) — one `alfred_put_items` call: `items` — `new` / `changed` items
  (`key`, `fp`, `type`, `ref`, `link`, `from`, `at`, `fields`), `gone` — keys of the ones gone, `last_check`,
  `lang`, `plugin_version`. Do not pass `unchanged`. Do not call `save_inbox_state` in the cycle.
  Answer `rejected` — those items were not saved: fix them per `errors` and pass them again, only them.
- In the chat — one line: "Alfred: N new, M updated, K gone" (nothing — "Alfred: nothing new").

In both cases replies from the page (`[ALFRED-WEB send …]`) follow the rules (section 8); the result goes through the same
`alfred_put_items`: done — a line in `fields.done` and a rebuilt card, closed — in `gone`.

## 4. State schema (`save_inbox_state`)

A normal save is a `patch` (changes only, step 5 above); the whole `state` —
only on the first save. Below is the full state schema. First issue (`updated_at = null` or no `issues`) —
only the last 3 days across all sources (mail, Slack, channels); anything older —
do not show; the issue is sent even if it is empty.

```json
{
  "version": 1,
  "mail_address": "the mailbox the employee chose during setup (null — profile.email)",
  "last_check": {
    "mail": "ISO time",
    "slack": "ISO time",
    "slack_channels": "ISO time"
  },
  "issues": [
    {
      "id": "2026-10-05T14:00+03:00 (local issue time with zone; for an early issue — with minutes, 2026-10-05T13:45+03:00)",
      "map": {
        "1": { "key": "mail:18f2a9c3d4e5b6a7", "type": "mail" },
        "2": { "key": "slack:D0123:1790000000.123", "type": "slack" }
      }
    }
  ],
  "pending": {
    "<key>": {
      "type": "mail | slack | slack_channel",
      "ref": { "…": "thread id / channel_id+ts+thread_ts" },
      "link": "https://…",
      "summary": "one line",
      "fp": "the object's fingerprint exactly as the helper / get_alfred_snapshot returned it — the next cycle uses it to tell whether the item changed",
      "card": "the full item text from the last issue (who, where, quote, context, 🧭 opinion and plan, draft, link) — on repeat show it in full, without shortening; if the source changed — rebuild it and mark «🔄 updated: what changed»",
      "first_shown": "ISO time"
    }
  },
  "waiting_author": {
    "<short_id>": { "my_comment_ids": ["…"], "since": "ISO time", "link": "https://…" }
  },
  "shown": { "<key>": "ISO time of first showing" },
  "skip_slot": "2026-10-05T14:00+03:00 — a scheduled issue cancelled by an early one (or null)",
  "runner": { "kind": "cowork | cli", "tag": "terminal task tag (cli only)", "session_id": "terminal session id (cli only)", "since": "ISO time", "cron_created_at": "ISO time (cli only)" },
  "schedule": { "from_hour": 7, "to_hour": 21, "minute": "null — profile.slot_minute" },
  "snoozed": {
    "<key>": { "until": "2026-10-09T15:00+03:00", "since": "ISO time", "summary": "one line" }
  }
}
```

- Keys — exactly as the helper / `get_alfred_snapshot` returned them (`key`): `mail:<thread_id>`,
  `dm:<channel_id>`, `slack:<channel_id>:<ts>`, `thread:<channel_id>:<thread_ts>`,
  `channel:<channel_id>`.
  There are no other forms: the server itself saves `slack_channel:<id>` as `channel:<id>`.
- `issues` — the last 3 issues by time: oldest first, NEWEST — LAST (append a new issue
  at the end; the server sorts and keeps 3 itself). "The last issue" everywhere = the last
  element of the list. `shown` — only for the last 3 days.
- A draft (of an email, a Slack reply, a comment) is stored only inside `card` — the block
  "✍️ **Draft**"; there is no separate field. On «так» / "yes" exactly the text of this block is sent.
- A handled item is deleted from `pending` the moment it is handled.
