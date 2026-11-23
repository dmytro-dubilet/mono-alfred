pass
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from send_check import norm, strip_markup
from first_write_check import PARENT_BRIEF
import alfred_company

MODE = "deny"
MARKERS = os.path.join(os.path.expanduser("~"), ".cache", "ff-alfred", "item-chats")
SIMILAR = 0.5

TOOLS = {
    "roary_send_message": (("text",), ("conversation_id", "employee_id", "employee_ids", "emails", "email")),
    "roary_edit_message": (("text",), ("message_id",)),
    "slack_post_message": (("text",), ("channel", "channel_id", "user", "slack_user_id")),
    "gmail_reply": (("text", "body"), ("thread_id", "message_id")),
    "telegram_post_message": (("text",), ("chat_id", "group", "chat")),
    "jira_add_comment": (("body", "comment", "text"), ("issue", "issue_key", "key")),
    "jira_edit_comment": (("body", "comment", "text"), ("issue", "issue_key", "key", "comment_id")),
    "jira_transition": (("comment",), ("issue", "issue_key", "key")),
    "addOrEditJiraIssueComment": (("commentBody",), ("issueIdOrKey",)),
    "add_comment": (("text",), ("id", "task_id")),
    "edit_comment": (("text",), ("comment_id", "id")),
    "create_change_request": (("title", "description"), ()),
    "update_change_request": (("title", "description"), ("id",)),
    "create_feedback_ticket": (("title", "description", "repro_steps"), ()),
    "add_feedback_message": (("message", "text"), ("feedback_id", "id")),
}
EDIT_TOOLS = {"roary_edit_message", "edit_comment", "jira_edit_comment"}
DRAFT_RECIPIENT = ("conversation_id", "slack_user_id", "slack_user_ids", "channel_id", "mail_thread_id", "email", "to")
FF_SKILLS = re.compile(r"ff-(jira|brd|bug|pbr-design)")

SHOW_FIRST = re.compile(
    r"покажи\s+(?:мне\s+|нам\s+)?(?:сначала|сперва|перед|текст|черновик|финальн|итогов|что\s+(?:напишешь|отправишь|получилось)|"
    r"как\s+(?:будет|напишешь)|до\s+отправки|спочатку|спершу|чернетку)"
    r"|(?:сначала|сперва|спочатку|спершу)\s+(?:мне\s+)?покажи"
    r"|покажи[^.?!\n]{0,40}(?:перед\s+отправк|прежде\s+чем|до\s+того\s+как|перед\s+тим\s+як)"
    r"|я\s+(?:подтвержу|утвержу|согласую|підтверджу|погоджу)|(?:подтвержу|підтверджу)\b"
    r"|дам\s+(?:ок|окей|ok|добро|апрув|знать)|(?:без|до)\s+(?:моего|мого)\s+(?:ок|окей|ok|подтвержд|одобрен|согласи|підтвердж|апрув)"
    r"|на\s+(?:подтверждение|согласование|апрув|підтвердження|погодження)"
    r"|не\s+(?:отправляй|отсылай|пиши|публикуй|відправляй|надсилай|пиши)\s+(?:пока|без|сам|поки|до)"
    r"|show\s+(?:me\s+)?(?:it\s+)?(?:first|the\s+(?:text|draft|message|final)|before)"
    r"|let\s+me\s+(?:see|review|approve|check|confirm)|before\s+(?:you\s+)?(?:send|post)"
    r"|i(?:'ll|\s+will)\s+(?:confirm|approve)|wait\s+for\s+my\s+(?:ok|okay|approval|go)|don'?t\s+send\s+(?:yet|until|before)",
    re.I)
APPROVE = re.compile(
    r"(?<![\w-])(?:да|ага|угу|ок|окей|ok|okay|yes|yep|sure|давай|го|норм|нормально|отлично|супер|согласен|согласна|"
    r"подходит|подойдет|подойдёт|верно|так|добре|гаразд|звісно|відправ\w*|надсила\w*|надішли|шли|отправ\w*|"
    r"отсылай|посылай|send|post|publish|публикуй|опублікуй|пиши|пишите|напиши|созда\w*|заводи|створюй|lgtm|"
    r"approved?|погнали|поехали|vamos|good|fine|great)(?![\w-])|👍|✅|^\s*\+\s*$",
    re.I)
NOT_APPROVE = re.compile(r"\bне\s+(?:отправ|шли|надсила|відправ|пиши|публику)|don'?t\s+send|подожди|зачекай|стоп\b|^\s*нет\b|^\s*ні\b|\bwait\b",
                         re.I)

CARD_TASK = re.compile(alfred_company.ITEM_WORD + r" task:([0-9a-f-]{36})")
ME_JSON = re.compile(r'"me"\s*:\s*(\{[^{}]*\})')

def me_of(transcript: str) -> dict:
    pass
    me, ids = {}, set()
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for raw in f:
                if not any(n in raw for n in alfred_company.OPEN_ITEM_NAMES) and not any(i in raw for i in ids if i):
                    continue
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                if e.get("isSidechain"):
                    continue
                for b in (e.get("message") or {}).get("content") or []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "tool_use" and str(b.get("name") or "").split("__")[-1] in alfred_company.OPEN_ITEM_NAMES:
                        ids.add(b.get("id"))
                    elif b.get("type") == "tool_result" and b.get("tool_use_id") in ids and not b.get("is_error"):
                        m = ME_JSON.search(text_of(b.get("content")))
                        try:
                            got = json.loads(m.group(1)) if m else None
                        except ValueError:
                            got = None
                        if isinstance(got, dict) and got.get("employee_id"):
                            me = got
    except OSError:
        pass
    return me

def to_self(name: str, inp: dict, me: dict) -> bool:
    pass
    if not me.get("employee_id"):
        return False
    if name == "roary_send_message":
        if inp.get("employee_ids") or inp.get("emails") or inp.get("email"):
            return False
        conv = re.sub(r"(?::-?\d+)?(?::n\d+)?$", "", re.sub(r"^chat:", "", str(inp.get("conversation_id") or "").strip()))
        if conv:
            return conv == str(me.get("saved_conversation_id") or "")
        return str(inp.get("employee_id") or "").strip() == str(me["employee_id"])
    if name == "slack_post_message":
        uid = str(me.get("slack_user_id") or "")
        dest = next((str(inp[k]).strip() for k in ("channel", "channel_id", "user", "slack_user_id") if inp.get(k)), "")
        return bool(uid) and dest == uid
    return False

def own_note(evs: list, name: str, inp: dict, me: dict = None) -> str:
    emp = [t for k, t, _ in evs if k == "employee"]
    if name == "add_comment" and str(inp.get("entity") or "task") == "task" and inp.get("id") and \
            any(str(inp["id"]) in CARD_TASK.findall(t) for t in emp):
        return "own_task_note"
    if to_self(name, inp, me or {}):
        return "self_note"
    return ""

DENY_A = alfred_company.say(
    "Not sent: in this chat the employee has not seen any version of this text — no draft of it was shown to them and "
    "answered, and it is not their own words. Show them the text you want to send (whole, in the language it will go "
    "in, and to whom) and wait for their answer; send it after that. Edits they ask for after seeing it need no second "
    "«да». Nothing was sent."
)
DENY_CHILD = alfred_company.say(
    "Not sent: this session was started by another Claude session, and its first message is that session's brief — "
    "not the employee's words; their «да» in the other chat does not reach this one. Show the employee the whole text "
    "and to whom it goes here, and send only after their answer in this session — or leave the sending to the session "
    "that started this one and put the text in your report. Nothing was sent."
)
DENY_B = alfred_company.say(
    "Not sent: the employee asked to see the text first and approve it, and there is no approval after a version of "
    "this text was shown. Show them the exact text now (whole, and to whom) and wait for their «да» / «ок» / "
    "«отправляй»; send only after it. Nothing was sent."
)

def stems(text: str) -> list:
    return [w[:5] for w in norm(strip_markup(text or "")).split() if len(w) >= 3 or w.isdigit()]

def similar(text: str, shown: str) -> float:
    pass
    o = stems(text)
    if not o:
        return 1.0
    s = stems(shown)
    if len(o) < 4:
        return len(set(o) & set(s)) / len(set(o))
    po = set(zip(o, o[1:]))
    ps = set(zip(s, s[1:]))
    return len(po & ps) / len(po)

UNION_PART = 0.25

def pairs(text: str) -> set:
    s = stems(text)
    return set(zip(s, s[1:])) if len(s) >= 4 else set(s)

def covered(text: str, parts: list) -> float:
    pass
    o = stems(text)
    if not o:
        return 1.0
    po = pairs(text)
    pool = set()
    for t in parts:
        pool |= pairs(t) if len(o) >= 4 else set(stems(t))
    return len(po & pool) / len(po)

def approves(text: str) -> bool:
    return bool(APPROVE.search(text or "")) and not NOT_APPROVE.search(text or "") and not SHOW_FIRST.search(text or "")

def decide(evs: list, dest: str, text: str, edit: bool = False) -> tuple:
    pass
    since = -1
    if not edit and dest:

        last_emp_any = max((i for i, (k, _, _) in enumerate(evs) if k == "employee"), default=-1)
        since = max((i for i, (k, _, d) in enumerate(evs) if k == "send" and d == dest and i < last_emp_any), default=-1)
    emp = [i for i, (k, _, _) in enumerate(evs) if k == "employee" and i > since]
    last_emp = emp[-1] if emp else -1
    dictated = [i for i in emp if similar(text, evs[i][1]) >= SIMILAR]
    shown = [i for i, (k, t, _) in enumerate(evs) if k == "shown" and since < i < last_emp and similar(text, t) >= SIMILAR]
    union = False
    if not dictated and not shown:
        parts = [evs[i][1] for i in emp]
        parts += [t for i, (k, t, _) in enumerate(evs) if k == "shown" and since < i < last_emp and similar(text, t) >= UNION_PART]
        if edit:
            parts += [t for k, t, _ in evs if k in ("read", "send") and similar(text, t) >= UNION_PART]
        if not emp or covered(text, parts) < SIMILAR:
            return False, "A_not_shown" + ("_since_send" if since >= 0 else "")
        union = True
    asks = [i for i in emp if SHOW_FIRST.search(evs[i][1])]
    if asks:
        ask = asks[-1]
        if any(i > ask for i in dictated):
            return True, "B_dictated"
        for s in (i for i in shown if i > ask):
            if any(i > s and approves(evs[i][1]) for i in emp):
                return True, "B_approved"
        return False, "B_no_ok_after_show"
    if union:
        return True, "A_union_edit" if edit else "A_union"
    return True, "A_dictated" if dictated and not shown else "A_shown"

def pick(inp: dict, field: str) -> str:
    v = inp.get(field) if isinstance(inp, dict) else None
    return v if isinstance(v, str) else ""

def outgoing(name: str, inp: dict) -> list:
    pass
    if not isinstance(inp, dict):
        return []
    if name == "alfred_put_items":
        out = []
        for item in inp.get("items") or []:
            if not isinstance(item, dict) or item.get("send") is not True:
                continue
            for d in ((item.get("fields") or {}).get("drafts") or []):
                if not isinstance(d, dict) or not str(d.get("text") or "").strip():
                    continue
                rec = next((d[k] for k in DRAFT_RECIPIENT if d.get(k)), "")
                rec = ",".join(sorted(map(str, rec))) if isinstance(rec, list) else str(rec)
                if rec == "source":
                    rec = "source:" + str(item.get("key") or "")
                out.append(("draft:" + rec, str(d["text"]), False))
        return out
    fields, rec_fields = TOOLS.get(name, ((), ()))
    text = "\n".join(t for t in (pick(inp, f) for f in fields) if t.strip())
    if not text.strip():
        return []
    rec = next((",".join(sorted(map(str, inp[k]))) if isinstance(inp[k], list) else str(inp[k])
                for k in rec_fields if isinstance(inp.get(k), (str, int, list)) and inp[k]), "")
    dest = name.replace("roary_edit_message", "roary_send_message") + ":" + rec if rec else name
    return [(dest, text, name in EDIT_TOOLS)]

def text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")

def answers_of(result: str) -> str:
    pass
    got = re.findall(r'"[^"]*"="([^"]*)"', result or "")
    return "\n".join(got) if got else (result or "")

NOT_TYPED = re.compile(r"\s*(<task-notification|<system-reminder|<agent-message|<cross-session-message|<local-command|"
                       r"<command-message|<command-name|<scheduled-task|Caveat:)")

NOT_EMPLOYEE = re.compile(
    r"\s*(?:Continue from where you left off\.?"
    r"|(?:UserPromptSubmit operation blocked by hook:\s*)?DLP: \S+ detected\. Remove the secret or personal data and try "
    r"again \(keep secrets in Vault/env vars, use test data instead of real PII\)\.?"
    r"|[─—-]{3,} From: [\s\S]*)\s*")

def typed(t: str) -> bool:
    return bool(t.strip()) and not NOT_TYPED.match(t) and not NOT_EMPLOYEE.fullmatch(t) and not PARENT_BRIEF.match(t)

def shown_of(name: str, inp: dict) -> str:
    if name == "SendUserMessage":
        return str(inp.get("message") or "")
    if name == "AskUserQuestion" or name.startswith("message_compose"):
        return json.dumps(inp, ensure_ascii=False).replace("\\n", "\n").replace('\\"', '"')
    return ""

def events(transcript: str, current: str = "") -> list:
    pass
    entries = []
    with open(transcript, encoding="utf-8", errors="replace") as f:
        for raw in f:
            try:
                entries.append(json.loads(raw))
            except ValueError:
                continue
    failed, asked = set(), set()
    for e in entries:
        for b in (e.get("message") or {}).get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error"):
                failed.add(b.get("tool_use_id"))
    out = []
    for e in entries:
        if e.get("isSidechain"):
            continue
        a = e.get("attachment")
        if e.get("type") == "attachment" and isinstance(a, dict) and a.get("type") == "queued_command":
            origin = a.get("origin")
            if a.get("commandMode") in (None, "prompt") and (not isinstance(origin, dict) or origin.get("kind") in (None, "human")):
                t = text_of(a.get("prompt"))
                if typed(t):
                    out.append(("employee", t, ""))
            continue
        content = (e.get("message") or {}).get("content")
        if e.get("type") == "assistant":
            for b in content or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text":
                    out.append(("shown", str(b.get("text") or ""), ""))
                elif b.get("type") == "tool_use":
                    name = str(b.get("name") or "").split("__")[-1].lstrip("_")
                    inp = b.get("input") or {}
                    if name == "AskUserQuestion":
                        asked.add(b.get("id"))
                    s = shown_of(name, inp)
                    if s:
                        out.append(("shown", s, ""))
                    if b.get("id") not in failed and b.get("id") != current and (name in TOOLS or name == "alfred_put_items"):
                        for dest, text, _ in outgoing(name, inp):
                            out.append(("send", text, dest))
        elif e.get("type") == "user" and not e.get("isMeta"):
            if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                for b in content:
                    if not isinstance(b, dict) or b.get("type") != "tool_result" or b.get("is_error"):
                        continue
                    if b.get("tool_use_id") in asked:
                        out.append(("employee", answers_of(text_of(b.get("content"))), ""))
                    else:

                        r = text_of(b.get("content")).replace("\\n", "\n").replace('\\"', '"')
                        if r.strip():
                            out.append(("read", r, ""))
                continue
            t = text_of(content)
            if typed(t):
                out.append(("employee", t, ""))
    return out

def started_by_session(transcript: str) -> bool:
    pass
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for raw in f:
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                if e.get("isSidechain") or e.get("type") != "user" or e.get("isMeta"):
                    continue
                content = (e.get("message") or {}).get("content")
                if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                    continue
                t = text_of(content)
                if t.strip():
                    return bool(PARENT_BRIEF.match(t))
    except OSError:
        pass
    return False

def ff_skill_used(transcript: str) -> bool:
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            return any(FF_SKILLS.search(line) for line in f if '"Skill"' in line or "command-name" in line)
    except OSError:
        return False

def service_ticket(name: str, inp: dict, payload: dict) -> bool:
    pass
    return name == "create_feedback_ticket" and str((inp or {}).get("product") or "") == "claude_skills" and (
        bool(payload.get("agent_id")) or ff_skill_used(str(payload.get("transcript_path") or "")))

def record(mark: str, line: str) -> None:
    try:
        with open(mark + ".send_gate", "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass

def main() -> None:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        tool = str(payload.get("tool_name") or "")
        parts = tool.split("__")
        name = parts[-1].lstrip("_")
        session_id = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session_id") or ""))
        if len(parts) < 3 or not session_id or (name not in TOOLS and name != "alfred_put_items"):
            return
        mark = os.path.join(MARKERS, session_id)
        transcript = str(payload.get("transcript_path") or "")
        has_transcript = bool(transcript) and os.path.exists(transcript)

        child = has_transcript and not payload.get("agent_id") and started_by_session(transcript)
        if not os.path.exists(mark) and not child:
            return
        inp = payload.get("tool_input") or {}
        sends = outgoing(name, inp)
        if not sends:
            return
        if payload.get("agent_id"):
            record(mark, "allow:%s:subagent" % name)
            return
        if service_ticket(name, inp, payload):
            record(mark, "allow:%s:service_ticket" % name)
            return
        if not has_transcript:
            record(mark, "allow:%s:no_transcript" % name)
            return
        evs = events(transcript, str(payload.get("tool_use_id") or ""))
        note = own_note(evs, name, inp, me_of(transcript))
        if note:
            record(mark, "allow:%s:%s" % (name, note))
            return

        while evs and evs[-1][0] == "send" and any(evs[-1][1] == t and evs[-1][2] == d for d, t, _ in sends):
            evs.pop()
        for dest, text, edit in sends:
            ok, why = decide(evs, dest, text, edit)
            if ok:
                continue
            if child:
                why = "C_child_" + why
            if MODE != "deny":
                record(mark, "would_deny:%s:%s" % (name, why))
                return
            record(mark, "deny:%s:%s" % (name, why))
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "deny",
                "permissionDecisionReason": DENY_CHILD if why.startswith("C") else DENY_B if why.startswith("B") else DENY_A,
            }}))
            return
        record(mark, "allow:%s:%s%s" % (name, "child_" if child else "", why))
    except Exception:
        return

if __name__ == "__main__":
    main()
