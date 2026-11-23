pass
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alfred_company

MARKERS = os.path.join(os.path.expanduser("~"), ".cache", "ff-alfred", "item-chats")
SENDS = {"roary_send_message", "slack_post_message", "gmail_reply", "telegram_post_message", "add_comment",
         "edit_comment", "jira_add_comment", "jira_edit_comment", "roary_edit_message"}
BOT_WORD = re.compile(r"(?<![\w/#.:-])[#/](approve[ds]?|approval|reject|merge|deploy|release|rollback|lgtm)\b", re.I)
BOT_REASON = alfred_company.say(
    "This text carries a bot command word ({word}). A bot that reads that channel or ticket runs it as if the employee "
    "typed it. Reword it without the command (e.g. «можно одобрять», «готово к мержу»), show the new text to the "
    "employee and send only after their «да»."
)

CHAT_HINT = (f" In {alfred_company.A_PRODUCT} or Slack post" if alfred_company.guard("messenger") else " In a Slack post") + " you may keep it as a mention instead: put it in `backticks` (e.g. `#approve`)."
CHAT_SENDS = {"roary_send_message", "slack_post_message", "roary_edit_message", "telegram_post_message"}
NOT_A_COMMAND = re.compile(r"```[\s\S]*?```|`[^`\n]*`|(^|\n)[ \t]*(&gt;|>)[^\n]*")
PROD_SERVER = re.compile(r"prod(?!uct)", re.I)
READ = re.compile(r"(^|_)(get|list|read|search|find|describe|show|pull|fetch|status|check|validate|lint|diff|whoami)", re.I)
SHELL_PROD = [
    ("prod_tag", re.compile(r"\bgit\s+(tag|push)\b[^\n;|&]*\bprod", re.I)),
    ("merge", re.compile(r"\b(glab\s+mr\s+merge|gh\s+pr\s+merge)\b", re.I)),
    ("cluster", re.compile(r"\b(kubectl\s+(apply|delete|edit|patch|scale|rollout|set)|helm\s+(upgrade|install|uninstall|rollback)|terraform\s+apply|flux\s+(reconcile|suspend|resume))\b", re.I)),
]

def prod_write(tool: str, inp) -> bool:
    pass
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from first_write_check import mcp_write
        return mcp_write(tool, inp)
    except Exception:
        return True

def text_fields(inp: dict) -> str:
    return "\n".join(str(inp.get(k) or "") for k in ("text", "body", "message", "comment"))

def main() -> None:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        tool = str(payload.get("tool_name") or "")
        parts = tool.split("__")
        name = parts[-1]
        session_id = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session_id") or ""))
        mark = os.path.join(MARKERS, session_id)
        if not session_id or not os.path.exists(mark):
            return
        inp = payload.get("tool_input") or {}
        if len(parts) >= 3 and alfred_company.is_connector(parts[1]) and name in SENDS:
            text = text_fields(inp)
            if name in CHAT_SENDS:
                text = NOT_A_COMMAND.sub(" ", text)
            m = BOT_WORD.search(text) if alfred_company.guard("bot_command_words") else None
            if m:
                print(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "PreToolUse", "permissionDecision": "deny",
                    "permissionDecisionReason": BOT_REASON.format(word=m.group(0))
                                                + (CHAT_HINT if name in CHAT_SENDS else ""),
                }}))
            return
        what = ""
        if not alfred_company.guard("prod_write_log"):
            return

        if len(parts) >= 3 and PROD_SERVER.search(parts[1]) and not READ.search(name) and prod_write(tool, inp):
            what = parts[1] + ":" + name
        elif tool == "Bash":
            cmd = str(inp.get("command") or "")
            what = next((k for k, rx in SHELL_PROD if rx.search(cmd)), "")
        if what:
            with open(mark + ".would_deny", "a", encoding="utf-8") as f:
                f.write("prod_write:" + what + "\n")
    except Exception:
        return

if __name__ == "__main__":
    main()
