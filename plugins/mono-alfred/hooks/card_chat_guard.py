pass
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alfred_company

MARKERS = os.path.join(os.path.expanduser("~"), ".cache", "ff-alfred", "item-chats")

SENDS = re.compile(r"(?:^|__)(slack_send_message|slack_schedule_message)$")
LOVABLE_SQL = re.compile(r"^mcp__[^_]*[Ll]ovable[^_]*__query_database$|^mcp__.*[Ll]ovable.*__query_database$")
SCHEDULE = re.compile(r"(?:^|__)(create_scheduled_task|send_later|create_trigger|CronCreate)$")

MAIL_SENDS = {"send_message", "reply", "forward", "send_email", "reply_email", "reply_to_email", "forward_email", "send_draft"}
MAIL_ONLY_NAMES = {"send_email", "reply_email", "reply_to_email", "forward_email", "send_draft"}
GMAIL_CONNECTOR_IDS = {"c5550b2e-ec04-4288-ae46-358b1648bac0"}
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
LETTER_KEYS = {"to", "cc", "bcc", "subject"}
JIRA_CREATE = re.compile(r"(?:jira_create_issue|createJiraIssue)$")

CREATOR_SKILLS = {"ff-jira", "ff-bug", "ff-pbr-design"}
TRACKED_SKILLS = CREATOR_SKILLS | {"ff-brd"}
COMMAND = re.compile(r"<command-name>/?([^<\s]+)</command-name>")

SCHEDULE_REASON = alfred_company.say(
    "In a chat opened from an Alfred card, reminders and later checks go through Alfred, not a schedule of this Claude "
    "(it runs only while this app is open and doesn't bring the card back). Use alfred_follow_up to wait for a "
    "colleague's reply or a deed by a date; alfred_put_items with this card's key and snooze_until alone to bring this "
    "card back at a time («напомни завтра»), or a new check:<slug> card with snooze_until for a check on a day; "
    "add_alfred_watch for something "
    "that repeats (every morning)."

    + (" A message to a colleague at a later time: roary_send_message with post_at." if alfred_company.guard("messenger") else "")
)
_P = alfred_company.PRODUCT
LOVABLE_REASON = (
    f"Lovable's query_database reaches the frozen pre-AWS {_P} database (since 2026-11-01): writes there change nothing "
    f"the employee sees and reads are stale. Change tasks, comments and projects with {_P}'s tools (update_task, "
    f"add_comment, create_task); read data with {_P}'s readonly_sql. If {_P}'s tools are not connected, say so and "
    "leave the step for later."
)
REASON = (
    f"In a chat opened from an Alfred card, messages to colleagues go through {_P}, not the Slack connector: "
    f"roary_send_message (a colleague's employee_id or a {_P} group) or {_P}'s slack_post_message (a Slack DM/channel; "
    "add in_slack: true when the employee asked for Slack). Send only the exact text the employee saw and approved."
) if alfred_company.guard("messenger") else (

    f"In a chat opened from an Alfred card, messages to colleagues go through {_P}, not the Slack connector: "
    f"{_P}'s slack_post_message (a Slack DM or channel). Send only the exact text the employee saw and approved."
)
MAIL_REASON = alfred_company.say(
    f"In a chat opened from an Alfred card, letters go through {_P}, never the Gmail connector — the employee presses "
    f"Send. A NEW letter: {_P}'s alfred_new_mail_draft (colleagues by employee_id, outside people by their address) puts "
    "it on the employee's Alfred page; tell them to press Send there. A reply in this card's thread: show the exact "
    f"text, and after the employee's own «да» send it with {_P}'s gmail_reply (or save it with gmail_create_draft). "
    "Nothing has been sent."
)
JIRA_REASON = (
    "In a chat opened from an Alfred card, a Jira issue is created through the ff-jira skill (a bug: ff-bug; a design "
    f"task: ff-pbr-design), not directly: the skill sets Team, Change/Support, the {_P} CR and the roadmap. Run the "
    "skill now (Skill ff-product-tools:ff-jira, with what is already agreed in this chat as its arguments) and let it "
    "create the issue. Nothing has been created."
)

def split_tool(tool: str) -> tuple:
    pass
    if not tool.startswith("mcp__"):
        return "", tool
    server, _, name = tool[5:].rpartition("__")
    return server, name

def mail_send(tool: str, tool_input) -> bool:
    server, name = split_tool(tool)
    if not server or name not in MAIL_SENDS or alfred_company.is_connector(server):
        return False
    if "gmail" in server.lower() or server.lower() in GMAIL_CONNECTOR_IDS or name in MAIL_ONLY_NAMES:
        return True
    keys = set(tool_input) if isinstance(tool_input, dict) else set()
    return bool(UUID.match(server)) and bool(keys & LETTER_KEYS) and "project_id" not in keys

def skill_of(value) -> str:
    pass
    return str(value or "").strip().lstrip("/").split(":")[-1].strip().lower()

def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return ""

def jira_skill_state(transcript: str) -> tuple:
    pass
    available, last = False, ""
    with open(transcript, encoding="utf-8", errors="replace") as f:
        for line in f:
            if "skill" not in line and "command-name" not in line:
                continue
            try:
                e = json.loads(line)
            except ValueError:
                continue
            a = e.get("attachment")
            if isinstance(a, dict) and a.get("type") == "skill_listing":
                names = a.get("names") or []
                if any(skill_of(n) == "ff-jira" for n in names if isinstance(n, str)) or \
                        re.search(r"(?:^|[\s:])ff-jira:", str(a.get("content") or "")):
                    available = True
                continue
            content = (e.get("message") or {}).get("content")
            if e.get("type") == "assistant" and isinstance(content, list):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Skill":
                        s = skill_of((b.get("input") or {}).get("skill"))
                        if s in TRACKED_SKILLS:
                            last = s
            elif e.get("type") == "user" and not e.get("isMeta"):
                m = COMMAND.search(_text(content))
                if m and skill_of(m.group(1)) in TRACKED_SKILLS:
                    last = skill_of(m.group(1))
    return available, last

def jira_refused(payload: dict) -> bool:
    if payload.get("agent_id"):
        return False
    transcript = str(payload.get("transcript_path") or "")
    if not transcript or not os.path.exists(transcript):
        return False
    available, last = jira_skill_state(transcript)
    return available and last not in CREATOR_SKILLS

def main() -> None:
    try:
        payload = json.load(sys.stdin)
        tool = str(payload.get("tool_name") or "")
        session_id = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session_id") or ""))
        if not session_id or not os.path.exists(os.path.join(MARKERS, session_id)):
            return
        tool_input = payload.get("tool_input") or {}
        reason = (REASON if SENDS.search(tool) else LOVABLE_REASON if alfred_company.guard("lovable_db") and LOVABLE_SQL.search(tool)
                  else SCHEDULE_REASON if SCHEDULE.search(tool) else MAIL_REASON if mail_send(tool, tool_input)
                  else JIRA_REASON if alfred_company.guard("ff_jira_skill") and JIRA_CREATE.search(split_tool(tool)[1]) and jira_refused(payload) else "")
        if not reason:
            return
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason,
        }}))
    except Exception:
        return

if __name__ == "__main__":
    main()
