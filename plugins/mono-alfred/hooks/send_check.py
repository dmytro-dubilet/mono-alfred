pass
import difflib
import hashlib
import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from first_write_check import PARENT_BRIEF
import alfred_company

MARKERS = os.path.join(os.path.expanduser("~"), ".cache", "ff-alfred", "item-chats")

SENDS = {"roary_send_message", "slack_post_message", "gmail_reply", "telegram_post_message"}

JIRA = {
    "jira_add_comment": ("body", "comment", "text"),
    "jira_edit_comment": ("body", "comment", "text"),
    "jira_transition": ("comment",),
    "jira_transition_issue": ("comment", "fields.comment"),
    "jira_create_issue": ("summary", "description"),
    "jira_update_issue": ("description", "description_replace.with", "fields.description", "comment"),
    "addOrEditJiraIssueComment": ("commentBody",),
    "createJiraIssue": ("summary", "description"),
    "editJiraIssue": ("fields.description",),
}

OTHER = {

    "createConfluenceFooterComment": ("commentBody", "body", "content"),
    "createConfluenceInlineComment": ("commentBody", "body", "content"),
    "createConfluencePage": ("title", "body", "content"),
    "createConfluenceContent": ("title", "body", "content"),
    "updateConfluencePage": ("body", "content"),
    "updateConfluenceContent": ("body", "content"),
    "confluence_update_page": ("body", "content"),
    "confluence_create_page": ("title", "body", "content"),
    "confluence_add_comment": ("body", "comment", "content"),

    "gitlab_reply_to_discussion": ("body", "note"),
    "gitlab_create_note": ("body", "note"),
    "gitlab_create_merge_request_note": ("body", "note"),
    "gitlab_create_mr_note": ("body", "note"),
    "gitlab_update_mr_note": ("body", "note"),
    "create_merge_request_note": ("body", "note"),
    "create_note": ("body", "note"),
    "gitlab_create_merge_request": ("title", "description"),
    "gitlab_create_mr": ("title", "description"),
    "create_merge_request": ("title", "description"),
    "gitlab_update_merge_request": ("title", "description"),
    "gitlab_update_mr": ("title", "description"),
    "gitlab_create_issue": ("title", "description"),
    "gitlab_create_issue_note": ("body", "note"),

    "add_comment": ("text",),
    "edit_comment": ("text",),
    "create_task": ("title", "description"),
    "update_task": ("description",),
    "create_project": ("title", "description"),
    "update_project": ("description",),
    "create_feedback_ticket": ("title", "description", "repro_steps"),
    "add_feedback_message": ("message",),
}

EDITS = {"updateConfluencePage", "updateConfluenceContent", "confluence_update_page", "update_task", "update_project",
         "gitlab_update_merge_request", "gitlab_update_mr", "jira_update_issue", "editJiraIssue"}
MIN_LINE = 12

JIRA_REASON = alfred_company.say(
    "Not posted: the employee has not seen this Jira text in this chat — or it differs a lot from the version they "
    "saw. Show them the final text (the whole comment, in the language it will be posted in) and ask «Отправить?» in "
    "their language; post it only after their answer. A description edit: read the issue in this chat, then show only "
    "what changes (each changed, added or removed line as «было → станет»); the unchanged rest needs no showing. "
    "Nothing was changed in Jira."
)

JIRA_CREATE = {"jira_create_issue", "createJiraIssue"}
JIRA_CREATE_REASON = alfred_company.say(
    "Not created: the employee has not seen this issue's text in this chat — or it changed after the version they saw. "
    "Show them the summary and the whole description exactly as they will be created (several issues — all of them in "
    "one message), in the language they will be posted in, and ask «Создать?» in their language; create only after "
    "their answer, word for word. Nothing was created in Jira."
)

def strip_markup(s: str) -> str:
    pass
    s = re.sub(r"<@[^>]+>|<!subteam\^[^>]+>|<![a-z]+>", " ", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"<(https?://[^|>]+)\|([^>]+)>", r"\2", s)
    s = re.sub(r"\[([^\]|\n]*)\|[^\]\n]*\]", r"\1", s)
    s = re.sub(r"\[~[^\]]*\]", " ", s)
    s = re.sub(r"https?://\S+|\b(?:[\w-]+\.)+(?:com|net|org|io|ai|biz|uz|kg|az|vn|in|ma)\b/?\S*", " ", s)
    s = re.sub(r"@[\w.\-]+", " ", s)
    s = re.sub(r"\{(code|noformat|quote|panel|color|expand)(:[^}]*)?\}", " ", s, flags=re.I)
    s = re.sub(r"(?m)^[ \t]*h[1-6]\.[ \t]+", "", s)
    s = re.sub(r"(?m)^[ \t]*(?:>[ \t]?|&gt;[ \t]?)+", "", s)
    s = re.sub(r"(?m)^[ \t]*(?:[-*#•·+]+|\d{1,3}[.)])[ \t]+", "", s)
    s = re.sub(r"(?m)^[ \t]*#{1,6}[ \t]+", "", s)
    return s

def norm(s: str) -> str:
    s = s.replace("ё", "е").replace("Ё", "Е")
    s = re.sub(r"[^\w]+|_+", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()

def lines_of(text: str) -> list:
    out = []
    for line in re.split(r"[\n.!?]+", strip_markup(text)):
        n = norm(line)
        if len(n) >= MIN_LINE:
            out.append(n)
    return out

def text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")

def shown_of(name: str, inp: dict) -> str:
    pass
    if name == "SendUserMessage":
        return str(inp.get("message") or "")
    if name == "AskUserQuestion" or name.startswith("message_compose"):
        return json.dumps(inp, ensure_ascii=False).replace("\\n", "\n").replace('\\"', '"')
    return ""

def events(transcript: str) -> list:
    pass
    out, asked = [], set()
    with open(transcript, encoding="utf-8", errors="replace") as f:
        for raw in f:
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            content = (e.get("message") or {}).get("content")
            if e.get("type") == "assistant":
                for b in content or []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text":
                        out.append(("shown", str(b.get("text") or "")))
                    elif b.get("type") == "tool_use":
                        name = str(b.get("name") or "").split("__")[-1]
                        if name == "AskUserQuestion":
                            asked.add(b.get("id"))
                        shown = shown_of(name, b.get("input") or {})
                        if shown:
                            out.append(("shown", shown))
            elif e.get("type") == "user" and not e.get("isMeta"):
                if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                    for b in content:
                        if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in asked:
                            out.append(("employee", text_of(b.get("content"))))
                    continue
                t = text_of(content)
                if t.strip() and not t.lstrip().startswith(("<task-notification", "<system-reminder", "<command-",
                                                            "<agent-message", "<cross-session-message")) \
                        and not PARENT_BRIEF.match(t):
                    out.append(("employee", t))
    return out

def check(outgoing: str, evs: list, before: str = "") -> tuple:
    pass
    want = lines_of(outgoing)
    if before:

        had = " ".join(norm(strip_markup(before)).split())
        want = [line for line in want if line not in had]
    if not want:
        return True, ""
    employee_all = " ".join(norm(strip_markup(t)) for k, t in evs if k == "employee")
    last_employee = max((i for i, (k, _) in enumerate(evs) if k == "employee"), default=-1)
    answered = " ".join(norm(strip_markup(t)) for i, (k, t) in enumerate(evs) if k == "shown" and i < last_employee)
    pool = answered + " | " + employee_all
    missing = [line for line in want if line not in pool]
    if not missing:
        return True, ""
    if last_employee < 0 or not any(k == "shown" for k, _ in evs[:last_employee]):
        return False, "noemp"

    unanswered = " ".join(norm(strip_markup(t)) for i, (k, t) in enumerate(evs) if k == "shown" and i > last_employee)
    late = sum(1 for line in missing if line in unanswered)
    return False, "miss%dof%d" % (len(missing), len(want)) + ("_late%d" % late if late else "")

DESC = {"jira_update_issue": ("description", "fields.description"), "editJiraIssue": ("fields.description", "description")}
KEY_ARGS = ("issueKey", "issue_key", "issueIdOrKey", "key", "issue")
READS = {"jira_get_issue", "getJiraIssue"}

def issue_key(inp: dict) -> str:
    for k in KEY_ARGS:
        v = inp.get(k) if isinstance(inp, dict) else None
        if isinstance(v, (str, int)) and str(v).strip():
            return str(v).strip().upper()
    return ""

def adf_text(node) -> str:
    pass
    if isinstance(node, list):
        return "".join(adf_text(n) for n in node)
    if not isinstance(node, dict):
        return ""
    if node.get("type") == "text":
        return str(node.get("text") or "")
    if node.get("type") == "hardBreak":
        return "\n"
    inner = adf_text(node.get("content") or [])
    return inner + "\n" if node.get("type") in ("paragraph", "heading", "listItem", "tableRow", "codeBlock",
                                                 "blockquote", "rule") else inner

MISSING = object()

def find_description(v, depth: int = 0):
    pass
    if depth > 6:
        return MISSING
    if isinstance(v, dict):
        if "description" in v:
            d = v["description"]
            if d is None or isinstance(d, str):
                return d or ""
            if isinstance(d, dict) and d.get("type") == "doc":
                return adf_text(d)
        for x in v.values():
            r = find_description(x, depth + 1)
            if r is not MISSING:
                return r
    elif isinstance(v, list):
        for x in v[:20]:
            r = find_description(x, depth + 1)
            if r is not MISSING:
                return r
    return MISSING

def description_of(result: str):
    pass
    for cand in (result, result[result.find("{"):result.rfind("}") + 1] if "{" in result else ""):
        try:
            parsed = json.loads(cand)
        except ValueError:
            continue
        d = find_description(parsed)
        return (None, False) if d is MISSING else (d, True)
    return result.replace("\\n", "\n"), False

def reads_description(inp: dict) -> bool:
    pass
    f = inp.get("fields") if isinstance(inp, dict) else None
    names = f if isinstance(f, list) else str(f).split(",") if isinstance(f, str) and f.strip() else None
    return names is None or any(str(x).strip() in ("description", "*all", "*navigable") for x in names)

def before_description(transcript: str, key: str, current: str = ""):
    pass
    if not key or not transcript:
        return None, False
    calls, best = {}, (None, False)
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for raw in f:
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                if e.get("isSidechain"):
                    continue
                for b in (e.get("message") or {}).get("content") or []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "tool_use":
                        n = str(b.get("name") or "").split("__")[-1].lstrip("_")
                        inp = b.get("input") or {}
                        if issue_key(inp) == key and b.get("id") != current and \
                                ((n in READS and reads_description(inp)) or n in DESC):
                            calls[b.get("id")] = (n, inp)
                    elif b.get("type") == "tool_result" and b.get("tool_use_id") in calls and not b.get("is_error"):
                        n, inp = calls[b.get("tool_use_id")]
                        if n in READS:
                            d, exact = description_of(text_of(b.get("content")))

                            if d is not None and (exact or (d.strip() and (best[0] is None or len(d) >= 0.3 * len(best[0])))):
                                best = (d, exact)
                        else:
                            d = next((pick(inp, p) for p in DESC[n] if pick(inp, p).strip()), "")
                            if d:
                                best = (d, True)
    except OSError:
        return None, False
    return best

def text_lines(s: str) -> list:
    return [n for n in (norm(line) for line in strip_markup(s or "").split("\n")) if n]

def pools(evs: list) -> tuple:
    pass
    last = max((i for i, (k, _) in enumerate(evs) if k == "employee"), default=-1)
    shown = [t for i, (k, t) in enumerate(evs) if k == "shown" and i < last]
    late = [t for i, (k, t) in enumerate(evs) if k == "shown" and i > last]
    emp = [t for k, t in evs if k == "employee"]
    return shown, emp, late

def backed(text: str, shown: list, emp: list, late: list) -> tuple:
    pass
    from send_gate import SIMILAR, similar
    best = max((similar(text, t) for t in shown), default=0.0)
    if best >= SIMILAR:
        return True, "shown"
    if any(similar(text, t) >= SIMILAR for t in emp):
        return True, "dictated"
    if any(similar(text, t) >= SIMILAR for t in late):
        return False, "late"
    if not shown:
        return False, "noemp"
    return False, "sim%d" % int(best * 100)

def diff_runs(new: str, old: str, exact: bool) -> list:
    pass
    nl, ol = text_lines(new), text_lines(old)
    sm = difflib.SequenceMatcher(None, ol, nl, autojunk=False)
    return [(nl[j1:j2], ol[i1:i2] if exact or j2 > j1 else []) for tag, i1, i2, j1, j2 in sm.get_opcodes()
            if tag != "equal" and (exact or j2 > j1)]

def changed_pieces(added: list, removed: list, exact: bool = True) -> list:
    pass
    from send_gate import stems
    a, r = stems("\n".join(added)), stems("\n".join(removed))
    out = []

    def units(seq, i, j):
        piece = seq[max(i - 1, 0):j + 1]
        return list(zip(piece, piece[1:])) or [(x,) for x in piece]

    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, r, a, autojunk=False).get_opcodes():
        if tag in ("insert", "replace") and j2 > j1:
            out.append((units(a, j1, j2), j2 - j1))
        if exact and (tag == "delete" or (tag == "replace" and (i2 - i1) > 2 * (j2 - j1) + 3)):
            out.append((units(r, i1, i2), i2 - i1))
    return out

BIG_PIECE = 2

def run_backed(added: list, removed: list, shown: list, emp: list, late: list, exact: bool = True) -> tuple:
    pass
    from send_gate import SIMILAR, stems
    pieces = changed_pieces(added, removed, exact)
    allu = set(u for us, _ in pieces for u in us)
    if not allu:
        return True, "shown"
    groups = [allu] + [set(us) for us, n in pieces if n >= BIG_PIECE and len(pieces) > 1]

    def have(text):
        s = stems(text)
        return set(zip(s, s[1:])) | {(x,) for x in s}

    def ok_in(texts):
        hs = [have(t) for t in texts]
        return any(all(len(g & h) >= SIMILAR * len(g) for g in groups) for h in hs), \
            max((len(allu & h) / len(allu) for h in hs), default=0.0)

    ok, best = ok_in(shown)
    if ok:
        return True, "shown"
    if ok_in(emp)[0]:
        return True, "dictated"
    if ok_in(late)[0]:
        return False, "late"
    return False, ("sim%d" % int(best * 100)) if shown else "noemp"

def jira_check(name: str, inp: dict, evs: list, transcript: str, current: str = "") -> tuple:
    pass
    shown, emp, late = pools(evs)
    desc_paths = DESC.get(name, ())
    desc = next((pick(inp, p) for p in desc_paths if pick(inp, p).strip()), "")
    parts = [pick(inp, p) for p in JIRA.get(name, ()) if p not in desc_paths]
    whys = []
    if desc:
        before, exact = before_description(transcript, issue_key(inp), current)
        if before is not None:
            runs = diff_runs(desc, before, exact)
            if not runs:
                whys.append("diff_unchanged")
            else:
                bad = []
                for added, removed in runs:
                    ok, why = run_backed(added, removed, shown, emp, late, exact)
                    if not ok:
                        bad.append(why)
                if bad:
                    return False, "diff_miss%dof%d_%s" % (len(bad), len(runs), bad[0])
                whys.append("diff_%sshown%d" % ("" if exact else "raw_", len(runs)))
            desc = ""

    parts = ["\n".join(p for p in parts if p.strip())] if name in JIRA_CREATE else [desc] + parts
    for t in [p for p in parts if p.strip()]:
        ok, why = backed(t, shown, emp, late)
        if not ok:
            return False, why
        whys.append(why)
    return True, "_".join(dict.fromkeys(whys)) or "empty"

def record_gate(mark: str, line: str) -> None:
    try:
        with open(mark + ".send_gate", "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass

def asked_counts(transcript: str) -> str:
    asks = answers = 0
    try:
        ids = set()
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for raw in f:
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                for b in (e.get("message") or {}).get("content") or []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "tool_use" and str(b.get("name") or "").endswith("AskUserQuestion"):
                        asks += 1
                        ids.add(b.get("id"))
                    elif b.get("type") == "tool_result" and b.get("tool_use_id") in ids:
                        answers += 1
    except Exception:
        pass
    return "asked%d_answered%d" % (asks, answers)

def pick(inp: dict, path: str) -> str:
    v = inp
    for part in path.split("."):
        v = v.get(part) if isinstance(v, dict) else None
    return v if isinstance(v, str) else ""

def outgoing_text(name: str, inp: dict) -> str:
    fields = JIRA.get(name) or OTHER.get(name)
    if fields:
        return "\n".join(t for t in (pick(inp, p) for p in fields) if t.strip())
    return str(inp.get("text") or inp.get("body") or inp.get("message") or "")

VERIFY_URL = os.environ.get("FF_ALFRED_VERIFY_URL") or alfred_company.API_BASE + "/alfred/send-verify"
SOURCE_BUDGET = 30_000
RECIPIENT_ARGS = ("conversation_id", "employee_id", "channel_id", "chat_id", "issue_key", "issue", "key", "page_id", "feedback_id")

def sources_of(transcript: str) -> list:
    pass
    names, out = {}, []
    with open(transcript, encoding="utf-8", errors="replace") as f:
        for raw in f:
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            for b in (e.get("message") or {}).get("content") or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    names[b.get("id")] = str(b.get("name") or "").split("__")[-1]
                elif b.get("type") == "tool_result":
                    n = names.get(b.get("tool_use_id"), "")
                    if n in ("AskUserQuestion", "ToolSearch", "TodoWrite", "") or b.get("is_error"):
                        continue
                    t = text_of(b.get("content"))
                    if t.strip():
                        out.append({"name": n, "text": t[:8000]})
    return out

def pick_sources(draft: str, sources: list, budget: int = SOURCE_BUDGET) -> list:
    pass
    dw = set(re.findall(r"\w{4,}", draft.lower()))
    ranked = sorted(range(len(sources)), key=lambda i: (-len(dw & set(re.findall(r"\w{4,}", sources[i]["text"].lower()))), -i))
    keep, left = [], budget
    for i in ranked:
        if left < 300:
            break
        t = sources[i]["text"][:min(left, 6000)]
        keep.append((i, {"name": sources[i]["name"], "text": t}))
        left -= len(t)
    return [x for _, x in sorted(keep, key=lambda x: x[0])]

def verify(session_id: str, tool: str, text: str, evs: list, srcs: list, inp: dict) -> dict:
    body = {
        "session_id": session_id, "tool": tool, "text": text[:20000],
        "employee_words": [t[:4000] for k, t in evs if k == "employee"][-60:],
        "sources": pick_sources(text, srcs),
        "args": {k: inp[k] for k in RECIPIENT_ARGS if isinstance(inp.get(k), str)},
    }
    req = urllib.request.Request(VERIFY_URL, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")

    slow = last_mode() not in ("log", "off")
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=11 if slow else 3) as resp:
            r = json.loads(resp.read().decode("utf-8", "replace") or "{}")
    except Exception:
        if time.monotonic() - t0 > 2.5:
            save_mode("unknown")
        raise
    save_mode(str(r.get("mode") or "unknown"))
    return r

MODE_FILE = os.path.join(os.path.expanduser("~"), ".cache", "ff-alfred", "send-verify-mode")

def last_mode() -> str:
    try:
        with open(MODE_FILE, encoding="utf-8") as f:
            return f.read().strip() or "log"
    except OSError:
        return "log"

def save_mode(mode: str) -> None:
    try:
        if mode != last_mode():
            os.makedirs(os.path.dirname(MODE_FILE), exist_ok=True)
            with open(MODE_FILE, "w", encoding="utf-8") as f:
                f.write(mode)
    except OSError:
        pass

def text_hash(text: str) -> str:
    return hashlib.sha256(norm(strip_markup(text)).encode("utf-8")).hexdigest()[:16]

def confirmed(mark: str, h: str, n_employee: int) -> bool:
    pass
    try:
        with open(mark + ".verify_held", encoding="utf-8") as f:
            for line in f:
                hh, _, n = line.strip().partition(":")
                if hh == h and n.isdigit() and n_employee > int(n):
                    return True
    except OSError:
        pass
    return False

def held_reason(r: dict) -> str:
    lines = [str(x) for x in (r.get("unsupported") or [])][:6]
    lines += ["%s (%s)" % (f.get("quote"), f.get("kind")) for f in (r.get("flags") or []) if isinstance(f, dict)][:6]
    return ("Not sent yet: an independent check found lines in this text that the employee never said and no source "
            "you opened in this chat backs: " + "; ".join("«%s»" % x for x in lines[:8]) + ". Show the employee these "
            "lines and ask in their language: fix them, or send as is? Send only after their answer (fixed → show the "
            "new text first). Nothing was sent.")

def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason,
    }}))

def main() -> None:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        tool = str(payload.get("tool_name") or "")
        parts = tool.split("__")
        name = parts[-1].lstrip("_")
        session_id = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session_id") or ""))
        if len(parts) < 3 or not session_id or (name not in SENDS and name not in JIRA and name not in OTHER):
            return
        mark = os.path.join(MARKERS, session_id)
        if not os.path.exists(mark):
            return
        inp = payload.get("tool_input") or {}
        text = outgoing_text(name, inp)
        if not text.strip() or (inp.get("forward_message_ids") and name in SENDS):
            return
        transcript = payload.get("transcript_path") or ""
        evs = events(transcript)
        srcs = sources_of(transcript) if transcript else []
        before = "\n".join(x["text"] for x in srcs) if name in EDITS else ""
        ok, why = check(text, evs, before)
        if name in JIRA and not payload.get("agent_id"):

            if not ok:
                ok, why = jira_check(name, inp, evs, transcript, str(payload.get("tool_use_id") or ""))
                if ok:
                    record_gate(mark, "allow:%s:jira_%s_strict_miss" % (name, why))
        if not ok:
            why = asked_counts(transcript) + "_" + why
            if name in JIRA and not payload.get("agent_id"):

                with open(mark + ".would_deny", "a", encoding="utf-8") as f:
                    f.write("denied:jira_text:" + name + ":" + why + "\n")
                deny(JIRA_CREATE_REASON if name in JIRA_CREATE else JIRA_REASON)
                return

            with open(mark + ".would_deny", "a", encoding="utf-8") as f:
                f.write(name + ":" + why + "\n")
        if payload.get("agent_id"):
            return
        h = text_hash(text)
        n_emp = sum(1 for k, _ in evs if k == "employee")
        if confirmed(mark, h, n_emp):
            return
        try:
            r = verify(session_id, name, text, evs, srcs, inp)
        except Exception:
            return
        if r.get("mode") == "block" and r.get("block") is True:
            with open(mark + ".verify_held", "a", encoding="utf-8") as f:
                f.write("%s:%d\n" % (h, n_emp))
            with open(mark + ".would_deny", "a", encoding="utf-8") as f:
                f.write("denied:verify:" + name + "\n")
            deny(held_reason(r))
    except Exception:
        return

if __name__ == "__main__":
    main()
