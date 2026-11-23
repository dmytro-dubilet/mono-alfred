pass
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alfred_company

MARKERS = os.path.join(os.path.expanduser("~"), ".cache", "ff-alfred", "item-chats")

OWN_WORK = {

    "alfred_item_report", "alfred_item_action", "alfred_put_items", "alfred_follow_up", "alfred_mark",
    "save_inbox_state",

    "alfred_gitlab_status",

    "add_comment", "edit_comment", "update_task", "create_task",

    "jira_add_comment", "jira_transition", "jira_worklog",

    "roary_group",

    "ai_staff_part_done", "ai_staff_job",
}

CONNECTOR_ONLY = {
    "alfred_item_report", "alfred_item_action", "alfred_put_items", "alfred_follow_up", "alfred_mark",
    "save_inbox_state", "alfred_gitlab_status", "roary_group", "ai_staff_part_done", "ai_staff_job",
}
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
REASON = alfred_company.say(f"ff-alfred: {alfred_company.A_PRODUCT} write on the employee's own work in a chat opened from an Alfred card, after their «да».")

def connector_tool(tool: str) -> str:
    parts = tool.split("__")
    if len(parts) < 3 or parts[0] != "mcp":
        return ""
    server, name = parts[1], parts[-1]
    if alfred_company.is_connector(server):
        return name
    if UUID.match(server) and name in CONNECTOR_ONLY:
        return name
    return ""

def main() -> None:
    try:
        payload = json.load(sys.stdin)
        session_id = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session_id") or ""))
        if connector_tool(str(payload.get("tool_name") or "")) not in OWN_WORK or not session_id:
            return
        if not os.path.exists(os.path.join(MARKERS, session_id)):
            return
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "allow", "permissionDecisionReason": REASON,
        }}))
    except Exception:
        return

if __name__ == "__main__":
    main()
