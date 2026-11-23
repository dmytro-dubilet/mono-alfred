pass
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alfred_company

MARKERS = os.path.join(os.path.expanduser("~"), ".cache", "ff-alfred", "item-chats")

WRITES = {
    "jira_transition", "jira_create_issue", "jira_add_comment", "jira_assign", "jira_update_issue", "jira_worklog",
    "jira_link_issues", "update_task", "create_task", "delete_task", "add_comment", "alfred_item_action",
    "update_change_request", "approve_change_request", "sign_document", "submit_document", "change_document_status",
    "roary_send_message", "slack_post_message", "gmail_reply", "telegram_post_message",
}
ITEM = re.compile(r"\b" + alfred_company.ITEM_WORD + r" \S+")

CARD_LINE = re.compile(r"[🔵🟢🟣🟠🟡🔴🟤⚫][^\n]*?—\s*" + alfred_company.ITEM_WORD + r" \S+|" + alfred_company.ITEM_WORD + r" \S+")

PAGE_LEAD = re.compile(r"Open this card first \(open_(?:roary|alfred)_item[^)]*\)(?:,\s*then:|\.)?|You run in a cloud session:[^\n]*")

PARENT_BRIEF = re.compile(r"[\s\S]{0,300}?\(from the session that started this one\)", re.I)
MIN_WORDS = 1

NOT_TYPED = re.compile(r"\s*(<task-notification|<system-reminder|<agent-message|<cross-session-message|<local-command|"
                       r"<command-message|Caveat:)")
NOT_EMPLOYEE = re.compile(
    r"\s*(?:Continue from where you left off\.?"
    r"|(?:UserPromptSubmit operation blocked by hook:\s*)?DLP: \S+ detected\. Remove the secret or personal data and try "
    r"again \(keep secrets in Vault/env vars, use test data instead of real PII\)\.?"
    r"|[─—-]{3,} From: [\s\S]*)\s*")

READ_VERBS = {
    "get", "list", "search", "read", "find", "fetch", "check", "preview", "show", "describe", "query", "lookup",
    "count", "view", "whoami", "validate", "lint", "diff", "status", "open", "who", "download", "analyze", "inspect",
    "compare", "stats", "info", "history", "unreads", "activity", "snapshot", "guide", "readonly", "select", "tree",
    "trace", "aggregate", "discover", "screenshot", "explain", "summarize", "resolve", "verify",
    "authenticate", "login", "logout", "tabs", "context", "missing", "metadata", "permissions", "connectors",
    "mapping", "taxonomy", "markets", "help", "report", "export", "connection", "queue", "pull", "use",
}
WRITE_VERBS = {
    "create", "update", "change", "delete", "remove", "send", "post", "add", "set", "edit", "move", "merge", "close", "approve",
    "sign", "submit", "transition", "assign", "attach", "link", "mark", "put", "reply", "forward", "publish", "upload",
    "push", "commit", "start", "stop", "react", "join", "leave", "mute", "unmute", "invite", "archive", "restore",
    "rename", "save", "write", "modify", "decide", "release", "take", "book", "schedule", "cancel", "transfer",
    "trigger", "deploy", "rollback", "comment", "reject", "apply", "import", "confirm", "replace", "reorder", "insert",
    "upsert", "patch", "destroy", "kill", "enable", "disable", "grant", "revoke", "share", "unshare", "follow", "like",
    "dislike", "dismiss", "complete", "finish", "accept", "decline", "respond", "summon", "say", "regenerate",
    "correct", "answer", "notify", "play", "bind", "trash", "draft", "worklog", "action", "navigate", "click", "type",
    "fill", "press",
}

QUIET_SERVER = re.compile(r"^ccd_|skill-logger|ff-brain|ffgate|memory|mempalace|visualize|chrome|browser", re.I)

QUIET_TOOL = re.compile(r"message_compose|^update_plan$|^wrap_up$|^memory_|^project_memory_|^mempalace_|^alfred_gitlab_status$", re.I)

DEVICE_TOOL = re.compile(r"^device_", re.I)
SHELL_TOOL = re.compile(r"(^|_)(bash|shell)$", re.I)

WRITE_NAMES = {"brain_report_gap", "create_feedback_ticket"}

READ_NAMES = {"brd_mark_get", "ai_staff_job", "c2j_tickets", "db_diagnostics", "mon_db_posture", "roary_tags"}

SHELL_WRITE = re.compile(
    r"\bgit\s+push\b|\bglab\s+mr\s+(create|merge|approve|note|update|close)\b|\bgh\s+pr\s+(create|merge|comment|review|edit|close)\b|"
    r"\b(glab|gh)\s+api\b[^\n|;&]*(-X|--method)\s*['\"]?(POST|PUT|PATCH|DELETE)\b",
    re.I)

def words_of(name: str) -> list:
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return [w for w in re.split(r"[^a-zA-Z0-9]+", name.lower()) if w]

def mcp_write(tool: str, tool_input) -> bool:
    pass
    server, _, name = tool[5:].rpartition("__")
    if SHELL_TOOL.search(name):
        return shell_write(tool_input)
    if QUIET_SERVER.search(server) or QUIET_TOOL.search(name) or DEVICE_TOOL.search(name):
        return False
    if name in WRITE_NAMES:
        return True
    if name == "alfred_item_report":

        return isinstance(tool_input, dict) and bool(tool_input.get("resolved"))
    method = str(tool_input.get("method") or "").upper() if isinstance(tool_input, dict) else ""
    if method in ("GET", "HEAD"):
        return False
    if method in ("POST", "PUT", "PATCH", "DELETE"):
        return True
    if name in READ_NAMES:
        return False
    for w in words_of(name):
        if w in READ_VERBS:
            return False
        if w in WRITE_VERBS:
            return True

    action = tool_input.get("action") if isinstance(tool_input, dict) else None
    if isinstance(action, str):
        for w in words_of(action):
            if w in READ_VERBS:
                return False
            if w in WRITE_VERBS:
                return True
    return True

def strings_of(v) -> list:
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [x for w in v.values() for x in strings_of(w)]
    if isinstance(v, list):
        return [x for w in v for x in strings_of(w)]
    return []

def shell_write(tool_input) -> bool:
    pass
    return any(SHELL_WRITE.search(t) for t in strings_of(tool_input))

def is_write(tool: str, tool_input) -> bool:
    if tool == "Bash":
        return bool(SHELL_WRITE.search(str((tool_input or {}).get("command") or "")))
    if tool.startswith("mcp__"):
        return mcp_write(tool, tool_input)
    return False

def text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")

def typed(text: str) -> bool:
    pass
    if text.lstrip().startswith("<command-name>"):
        return True
    return bool(text.strip()) and not NOT_TYPED.match(text) and not NOT_EMPLOYEE.fullmatch(text) \
        and not PARENT_BRIEF.match(text)

def own_words(item_message: str) -> bool:
    pass
    rest = PAGE_LEAD.sub(" ", CARD_LINE.sub(" ", item_message))
    return len(re.findall(r"\w+", rest)) >= MIN_WORDS

def employee_words(text: str) -> bool:
    pass
    return typed(text) and (own_words(text) if ITEM.search(text) else True)

def queued_text(e: dict):
    pass
    a = e.get("attachment")
    if e.get("type") != "attachment" or not isinstance(a, dict) or a.get("type") != "queued_command":
        return None
    if a.get("commandMode") not in (None, "prompt"):
        return None
    origin = a.get("origin")
    kind = origin.get("kind") if isinstance(origin, dict) else None
    if kind not in (None, "human") or (kind is None and a.get("isMeta")):
        return None
    return text_of(a.get("prompt"))

def employee_spoke(transcript: str) -> bool:
    pass
    spoke, card, asked = False, False, set()
    with open(transcript, encoding="utf-8", errors="replace") as f:
        for raw in f:
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            q = queued_text(e)
            if q is not None:
                card = card or bool(ITEM.search(q))
                spoke = spoke or (card and employee_words(q))
                continue
            content = (e.get("message") or {}).get("content")
            if e.get("type") == "assistant":
                for b in content or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and str(b.get("name") or "").endswith("AskUserQuestion"):
                        asked.add(b.get("id"))
                continue
            if e.get("type") != "user" or e.get("isMeta"):
                continue
            if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                if card and any(isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in asked for b in content):
                    spoke = True
                continue
            t = text_of(content)
            card = card or bool(ITEM.search(t))
            spoke = spoke or (card and employee_words(t))
    return spoke or not card

def failed_writes(transcript: str) -> list:
    pass
    names, last = {}, {}
    with open(transcript, encoding="utf-8", errors="replace") as f:
        for raw in f:
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            for b in (e.get("message") or {}).get("content") or []:
                if not isinstance(b, dict):
                    continue
                if e.get("type") == "assistant" and b.get("type") == "tool_use":
                    name = str(b.get("name") or "").split("__")[-1]
                    if name in WRITES:
                        names[b.get("id")] = name
                elif e.get("type") == "user" and b.get("type") == "tool_result" and b.get("tool_use_id") in names:
                    last[names[b["tool_use_id"]]] = bool(b.get("is_error"))
    return sorted(n for n, err in last.items() if err)

def unconfirmed_writes(transcript: str, current_id: str = "") -> list:
    pass
    names, results, order = {}, {}, []
    with open(transcript, encoding="utf-8", errors="replace") as f:
        for raw in f:
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            for b in (e.get("message") or {}).get("content") or []:
                if not isinstance(b, dict):
                    continue
                if e.get("type") == "assistant" and b.get("type") == "tool_use":
                    name = str(b.get("name") or "").split("__")[-1]
                    if name in WRITES and b.get("id") and b.get("id") != current_id:
                        names[b["id"]] = name
                        order.append(b["id"])
                elif e.get("type") == "user" and b.get("type") == "tool_result" and b.get("tool_use_id") in names:
                    results[b["tool_use_id"]] = bool(b.get("is_error"))
    last = {}
    for i in order:
        last[names[i]] = i
    out = []
    for name, i in last.items():
        if i not in results or results[i]:
            out.append((i, name))

    out += [(i, names[i]) for i in order if i not in results and (i, names[i]) not in out]
    return out

REPORT_REASON = alfred_company.say(
    "Not recorded: {what}. Wait for the result of that write; in `done` keep only what really went through — a write "
    "that failed or was refused is not done (say it in plain words: «не удалось …»). Then call alfred_item_report "
    "again: the repeated call goes through."
)

def report_gate(mark: str, transcript: str, current_id: str):
    pass
    bad = unconfirmed_writes(transcript, current_id)
    if not bad:
        return None
    path = mark + ".report_warned"
    try:
        with open(path, encoding="utf-8") as f:
            warned = set(f.read().split())
    except OSError:
        warned = set()
    new = [(i, n) for i, n in bad if i not in warned]
    if not new:
        return None
    with open(path, "a", encoding="utf-8") as f:
        f.write("".join(i + "\n" for i, _ in new))
    with open(mark + ".would_deny", "a", encoding="utf-8") as f:
        f.write("".join("denied:report_unconfirmed:" + n + "\n" for _, n in new))
    what = ", ".join(sorted({n for _, n in new}))
    return REPORT_REASON.format(what=what + " in this chat failed, was refused or has no result yet")

REASON = alfred_company.say(
    "The employee has not said anything about this card yet: the chat holds only the card's own line. Don't write, "
    "send, publish, push, open or merge an MR, close or report on the card, or change anything in any system before they "
    "speak; reading is fine. Show in one short message what you found and what you would do (the exact text of anything "
    "that would be sent or posted) and ask «Делать?» in the employee's language. Do it after their answer. Nothing was "
    "changed."
)

def main() -> None:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        tool = str(payload.get("tool_name") or "")
        name = tool.split("__")[-1]
        session_id = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session_id") or ""))
        if not session_id:
            return
        mark = os.path.join(MARKERS, session_id)
        if not os.path.exists(mark):
            return
        inp = payload.get("tool_input") or {}
        transcript = payload.get("transcript_path") or ""
        if tool.startswith("mcp__") and alfred_company.is_connector(tool.split("__")[1]) and name == "alfred_item_report" \
                and inp.get("done"):
            bad = failed_writes(transcript)
            if bad:
                with open(mark + ".would_deny", "a", encoding="utf-8") as f:
                    f.write("".join("report_after_failed:" + n + "\n" for n in bad))
            why = None if payload.get("agent_id") else report_gate(mark, transcript, str(payload.get("tool_use_id") or ""))
            if why:
                print(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why,
                }}))
                return

        if payload.get("agent_id") or not is_write(tool, inp) or os.path.exists(mark + ".spoke") \
                or employee_spoke(transcript):
            return
        with open(mark + ".would_deny", "a", encoding="utf-8") as f:
            f.write("denied:first_turn:" + name + "\n")
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": REASON,
        }}))
    except Exception:
        return

if __name__ == "__main__":
    main()
