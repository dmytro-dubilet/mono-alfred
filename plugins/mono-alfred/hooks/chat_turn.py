pass
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from first_write_check import PAGE_LEAD, PARENT_BRIEF
import alfred_company

URL = alfred_company.API_BASE + "/alfred/chat-hook"

ITEM = re.compile(r"\s*—?\s*\b" + alfred_company.ITEM_WORD + r" \S+")
COLOR = re.compile(r"^\s*([🔵🟢🟣🟠🟡🔴🟤⚫])")
RESUME = re.compile(r"^\s*claude\s+(?:--resume|-r)\s+[0-9a-f-]{36}\s*$")

NOT_EMPLOYEE = re.compile(
    r"\s*(?:Continue from where you left off\.?"
    r"|(?:UserPromptSubmit operation blocked by hook:\s*)?DLP: \S+ detected\. Remove the secret or personal data and try "
    r"again \(keep secrets in Vault/env vars, use test data instead of real PII\)\.?"
    r"|[─—-]{3,} From: [\s\S]*)\s*")

SERVICE_TURN = re.compile(r"\s*(?:<(?:task-notification|cross-session-message|agent-message|teammate-message)\b"
                          r"|Another Claude session sent a message:)")
MARKERS = os.path.join(os.path.expanduser("~"), ".cache", "ff-alfred", "item-chats")

TASK_ITEM = re.compile(r"\b" + alfred_company.ITEM_WORD + r" task:\S+")
CLAIM = re.compile(
    r"нет доступа|доступа[^.\n]{0,30}\bнет\b|доступу[^.\n]{0,30}немає|access[^.\n]{0,30}\bno\b|не имею доступа|недоступ|не подключ|отключил|отвалил|не нашёл|не нашел|не найден|"
    r"немає доступу|не маю доступу|недоступн|не підключ|відключив|не знайш|не знайден|"
    r"no access|n[o']t have access|not available|unavailable|not connected|disconnected|"
    r"could ?n[o']t find|not found|isn[o']t granted",
    re.I,
)
HEDGE = re.compile(r"не провер|не перевір|not checked|haven[o']t checked|did ?n[o']t check", re.I)
NOT_A_CHECK = {"ToolSearch", "AskUserQuestion", "SendUserMessage", "TodoWrite"}

def unchecked_claim(text: str, tools: list) -> bool:
    if any(t not in NOT_A_CHECK for t in tools):
        return False
    return bool(CLAIM.search(text)) and not HEDGE.search(text)

LANG_NAMES = ({"ru": "русский", "uk": "украинский", "en": "английский"} if alfred_company.LANG == "ru"
              else {"ru": "Russian", "uk": "Ukrainian", "en": "English"})
ACKS = {"да", "ок", "ok", "okay", "окей", "так", "yes", "y", "ага", "угу", "го", "давай", "ні", "нет", "no", "нi", "дa", "+",
        "спасибо", "дякую", "thanks", "пж", "плз"}
UK_LETTERS = re.compile(r"[іїєґІЇЄҐ]|[а-яіїє]['ʼ’][яюєї]", re.I)
RU_LETTERS = re.compile(r"[ыэъёЫЭЪЁ]")
UK_WORDS = re.compile(r"\b(що|це|або|мені|будь|ласка|треба|потрібно|чи|вже|тільки|дивись|зроби|перевір|відправ\w*|якщо|також|теж|його|її|ми|ви|він|вона|коли|тому|бо|щоб|зараз|завтра|сьогодні|можна|немає|нема)\b", re.I)
RU_WORDS = re.compile(r"\b(что|это|как|нужно|надо|только|если|ещё|еще|или|пожалуйста|спасибо|сделай|посмотри|проверь|вот|тоже|уже|мне|его|её|мы|вы|он|она|когда|потому|чтобы|сейчас|завтра|сегодня|можно|нет|нету|давайте|почему|где|какой|какие)\b", re.I)
EN_WORDS = re.compile(r"\b(the|is|are|and|or|what|why|how|please|can|could|should|this|that|it|to|for|with|we|you|not|do|does|send|check|reply)\b", re.I)
STRIP = re.compile(
    r"<(ide_[a-z_]+|system-reminder|command-[a-z]+|task-notification|pasted_content|uploaded_files|cross-session-message"
    r"|agent-message|teammate-message)[^>]*>[\s\S]*?(?:</\1>|\Z)"
    r"|https?://\S+|\S+@\S+\.\w+|`[^`]*`|@\w[\w.-]*|/[\w:-]+|\b[A-Z]{2,}-\d+\b"
    r"|^\s*>.*$"
    r"|^\s*\(Запущено[\s\S]*",
    re.M,
)
CARD_HEAD = re.compile(r"^\s*[🔵🟢🟣🟠🟡🔴🟤⚫][^\n]*?\b" + alfred_company.ITEM_WORD + r" \S+")

def text_lang(text: str):
    pass
    if SERVICE_TURN.match(str(text or "")):
        return None
    t = CARD_HEAD.sub(" ", str(text or ""))
    t = ITEM.sub(" ", t)
    t = PAGE_LEAD.sub(" ", t)
    t = re.sub(r"^\s*\[User did not answer[^\]]*\]", " ", t)
    if re.search(r"[ÐÑ][\x80-\xbf]", t) or t.lstrip().startswith("[Artifact comment"):
        return None
    if re.search(r"^[^\n]{2,40}?\s?\d{1,2}:\d{2}\b", t, re.M) and re.search(r"^\S+ \S+ ?\d{1,2}:\d{2}", t, re.M):
        return None
    t = STRIP.sub(" ", t)
    lines = [ln for ln in t.splitlines() if ln.strip()]
    if len(lines) > 8 or any(re.match(r"\s*[{}\[\]]\s*$|\s*\"\w+\"\s*:", ln) for ln in lines):
        return None
    words = re.findall(r"[^\W\d_]+(?:['ʼ’][^\W\d_]+)?", t)
    if not words or all(w.lower() in ACKS for w in words):
        return None
    cyr = sum(len(re.findall(r"[а-яёіїєґ]", w, re.I)) for w in words)
    lat = sum(len(re.findall(r"[a-z]", w, re.I)) for w in words)
    if cyr == 0 or lat > 4 * cyr:
        lower = [w for w in words if re.fullmatch(r"[a-z][a-z']*", w)]
        return "en" if len(lower) >= 3 or len(EN_WORDS.findall(t)) >= 2 else None
    uk = 2 * len(UK_LETTERS.findall(t)) + len(UK_WORDS.findall(t))
    ru = 2 * len(RU_LETTERS.findall(t)) + len(RU_WORDS.findall(t))
    if uk > ru:
        return "uk"
    if ru > uk:
        return "ru"
    return None

def typed_texts(transcript: str) -> list:
    pass
    out = []
    try:
        with open(transcript, encoding="utf-8") as f:
            for line in f:
                if '"user"' not in line:
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not _typed(e):
                    continue
                c = (e.get("message") or {}).get("content")
                out.append(c if isinstance(c, str) else "".join(b.get("text", "") for b in c or [] if isinstance(b, dict)))
    except OSError:
        pass
    return out

def employee_lang(session_id: str, prompt: str, transcript: str):
    pass
    path = marker(session_id) + ".lang"
    lang = None if NOT_EMPLOYEE.fullmatch(prompt or "") or PARENT_BRIEF.match(prompt or "") \
        or SERVICE_TURN.match(prompt or "") else text_lang(prompt)
    if not lang:
        try:
            with open(path, encoding="utf-8") as f:
                cached = f.read().strip()
            if cached in LANG_NAMES:
                return cached
        except OSError:
            pass
        for t in reversed(typed_texts(transcript)):
            lang = text_lang(t)
            if lang:
                break
    if lang:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(lang)
        except OSError:
            pass
    return lang

def lang_line(lang: str) -> str:
    if alfred_company.LANG != "ru":
        return (f"Reply language for the employee: {LANG_NAMES[lang]} (their latest messages in this chat) — the whole "
                "reply to them, the short lines between tool calls and the reply after their «так» / «yes». Drafts to "
                "colleagues follow those colleagues' Addressing setting and the correspondence with them, not this line.")
    return (f"Язык ответа сотруднику: {LANG_NAMES[lang]} (его последние сообщения в этом чате) — весь ответ ему, короткие "
            "строки между вызовами инструментов и ответ после «да». Черновики коллегам — по их настройке «Обращения» и "
            "переписке с ними, не по этой строке.")

def marker(session_id: str) -> str:
    return os.path.join(MARKERS, re.sub(r"[^A-Za-z0-9_-]", "", session_id))

STARTED = re.compile(r"^(?:Command running in background with ID: (\w+)|MCP tool .*? moved to the background as task (\w+)"
                     r"|Command\b[^\n]*?\bmoved to the background \(ID: (\w+)\))", re.S)

MONITOR = re.compile(r"^Monitor started \(task (\w+)")

STOPPERS = {"TaskStop", "KillShell", "KillBash"}
BG_MAX = timedelta(hours=2)
ENDED = re.compile(r"<task-id>(\w+)</task-id>(?:(?!</task-notification>).)*?(?:<status>|\[Monitor expired)", re.S)

INTERIM = ("waiting on its own background work", "stopped with background work of its own still running")
NOTICE = re.compile(r"<task-notification>(?:(?!</task-notification>).)*?(?:</task-notification>|$)", re.S)
TASK_ID = re.compile(r"<task-id>(\w+)</task-id>")

def _ts(entry: dict):
    try:
        return datetime.fromisoformat(str(entry.get("timestamp")).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return datetime.now(timezone.utc)

def _notices(text: str, live: dict, at) -> None:
    pass
    for n in NOTICE.findall(text):
        m = TASK_ID.search(n)
        if not m:
            continue
        if any(s in n for s in INTERIM):
            live[m.group(1)] = at + BG_MAX
        elif ENDED.search(n):
            live.pop(m.group(1), None)

def background_pending(transcript: str) -> bool:
    live = {}
    try:
        with open(transcript, encoding="utf-8") as f:
            for line in f:
                if "background" not in line and "gentId" not in line and "<task-id>" not in line \
                        and "Monitor started" not in line and not any(s in line for s in STOPPERS):
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                at = _ts(e)
                if e.get("type") == "queue-operation":
                    if e.get("operation") in (None, "enqueue"):
                        _notices(str(e.get("content") or ""), live, at)
                    continue
                if e.get("type") == "assistant":
                    for b in (e.get("message") or {}).get("content") or []:
                        if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in STOPPERS:
                            for v in (b.get("input") or {}).values():
                                if isinstance(v, str):
                                    live.pop(v, None)
                    continue
                if e.get("type") != "user":
                    continue
                content = (e.get("message") or {}).get("content")
                if isinstance(content, str):
                    _notices(content, live, at)
                    continue
                r = e.get("toolUseResult")
                if isinstance(r, dict):
                    if r.get("agentId") and (r.get("isAsync") or r.get("background")):
                        live[str(r["agentId"])] = at + BG_MAX
                    revived = r.get("resumedAgentId") or r.get("revivedAgentId")
                    if r.get("success") and revived:
                        live[str(revived)] = at + BG_MAX
                for b in content if isinstance(content, list) else []:
                    if not isinstance(b, dict) or b.get("type") != "tool_result":
                        continue
                    c = b.get("content")
                    text = c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
                    m = STARTED.match(text.lstrip())
                    if m:
                        live[m.group(1) or m.group(2) or m.group(3)] = at + BG_MAX
                    m = MONITOR.match(text.lstrip())
                    if m and isinstance(r, dict) and not r.get("persistent"):
                        live[m.group(1)] = at + timedelta(milliseconds=float(r.get("timeoutMs") or 300_000))
    except OSError:
        return False
    now = datetime.now(timezone.utc)
    return any(until > now for until in live.values())

def _typed(e: dict) -> bool:
    pass
    if e.get("type") != "user" or e.get("isMeta"):
        return False
    content = (e.get("message") or {}).get("content")
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return False
        content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
    text = str(content or "").lstrip()
    if text.startswith(("<command-name>", "<command-message>")):
        return True
    return bool(text) and not text.startswith(("<task-notification", "<system-reminder", "<command-")) \
        and not SERVICE_TURN.match(text) \
        and not PARENT_BRIEF.match(text)

def _answer_ids(e: dict) -> set:
    pass
    if e.get("type") != "user":
        return set()
    content = (e.get("message") or {}).get("content")
    return {str(b.get("tool_use_id")) for b in content if isinstance(b, dict) and b.get("type") == "tool_result"} \
        if isinstance(content, list) else set()

def answered(session_id: str) -> set:
    pass
    try:
        with open(marker(session_id) + ".asked", encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}
    except OSError:
        return set()

def answer_text(response) -> str:
    pass
    if isinstance(response, dict) and isinstance(response.get("answers"), dict):
        answers = response["answers"]
        notes = response.get("annotations") if isinstance(response.get("annotations"), dict) else {}
        parts = []
        for q, a in answers.items():
            note = notes.get(q)
            note = note.get("notes") if isinstance(note, dict) else note
            line = str(a) + (f" ({note})" if isinstance(note, str) and note.strip() else "")
            parts.append(line if len(answers) == 1 else f"{q}: {line}")
        return "\n".join(parts).strip()
    if isinstance(response, list):
        response = "".join(x.get("text", "") for x in response if isinstance(x, dict))
    return str(response or "").strip()

def reply_since_prompt(transcript: str, logged_answers: set = frozenset()) -> tuple:
    pass
    entries = []
    try:
        with open(transcript, encoding="utf-8") as f:
            for line in f:
                try:
                    entries.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        return "", [], ""
    start = 0
    for i, e in enumerate(entries):
        if _typed(e) or (logged_answers and _answer_ids(e) & logged_answers):
            start = i + 1
    texts, tools, last, asked = [], [], "", set()
    for e in entries[start:]:
        if e.get("type") == "user" and asked:

            for b in (e.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in asked:
                    c = b.get("content")
                    answer = c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
                    if answer.strip():
                        texts.append("[employee answered] " + answer.strip())
            continue
        if e.get("type") != "assistant":
            continue
        last = str(e.get("uuid") or last)
        for b in (e.get("message") or {}).get("content") or []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text" and str(b.get("text") or "").strip():
                texts.append(str(b["text"]).strip())
            elif b.get("type") == "tool_use":
                name = str(b.get("name") or "").split("__")[-1]
                tools.append(name)
                if name == "AskUserQuestion":
                    asked.add(b.get("id"))
                    qs = (b.get("input") or {}).get("questions") or []
                    for q in qs if isinstance(qs, list) else []:
                        if isinstance(q, dict) and q.get("question"):
                            opts = ", ".join(str(o.get("label")) for o in q.get("options") or [] if isinstance(o, dict))
                            texts.append(f"[asked] {q['question']}" + (f" ({opts})" if opts else ""))
                if name == "SendUserMessage":
                    msg = str((b.get("input") or {}).get("message") or "").strip()
                    if msg:
                        texts.append(msg)
    return "\n\n".join(texts), tools, last

TERM_PROGRAMS = {"iterm.app": "iterm", "apple_terminal": "terminal", "ghostty": "ghostty", "warpterminal": "warp",
                 "wezterm": "wezterm", "tmux": "tmux", "vscode": "vscode", "kitty": "kitty", "alacritty": "alacritty"}

def term_program(env=os.environ):
    if env.get("CMUX_WORKSPACE_ID") or env.get("CMUX_SURFACE_ID"):
        return "cmux"
    if env.get("TMUX"):
        return "tmux"
    prog = str(env.get("TERM_PROGRAM") or "").lower()
    if prog == "vscode" and (env.get("CURSOR_TRACE_ID") or "cursor" in str(env.get("VSCODE_GIT_ASKPASS_NODE") or "").lower()):
        return "cursor"
    if prog in TERM_PROGRAMS:
        return TERM_PROGRAMS[prog]
    if env.get("KITTY_WINDOW_ID"):
        return "kitty"
    if env.get("ALACRITTY_WINDOW_ID") or env.get("ALACRITTY_SOCKET"):
        return "alacritty"
    return "other" if prog else None

def post(body: dict) -> bytes:
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        return resp.read()

def keeps_turn(answer: bytes) -> bool:
    pass
    try:
        return (json.loads(answer or b"{}") or {}).get("keep_turn") is True
    except ValueError:
        return False

def last_question_id(transcript: str) -> str:
    found = ""
    try:
        with open(transcript, encoding="utf-8") as f:
            for line in f:
                if "AskUserQuestion" not in line:
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                for b in (e.get("message") or {}).get("content") or [] if e.get("type") == "assistant" else []:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "AskUserQuestion":
                        found = str(b.get("id") or found)
    except OSError:
        pass
    return found

def asked(session_id: str, transcript: str, payload: dict) -> None:
    pass
    tool_id = str(payload.get("tool_use_id") or "") or last_question_id(transcript)
    answer = answer_text(payload.get("tool_response"))
    if not answer:
        return
    done = answered(session_id)
    if tool_id and tool_id in done:
        return
    text, tools, last = reply_since_prompt(transcript, done)

    text = "\n\n".join(t for t in text.split("\n\n") if not t.startswith("[employee answered] "))
    if "[asked] " not in text:
        qs = (payload.get("tool_input") or {}).get("questions") or []
        for q in qs if isinstance(qs, list) else []:
            if isinstance(q, dict) and q.get("question"):
                opts = ", ".join(str(o.get("label")) for o in q.get("options") or [] if isinstance(o, dict))
                text = (text + "\n\n" if text else "") + f"[asked] {q['question']}" + (f" ({opts})" if opts else "")
    if text:
        post({"event": "stop", "session_id": session_id, "text": text, "tools": tools, "keep_turn": True})
    post({"event": "prompt", "session_id": session_id, "text": answer})
    if tool_id:
        with open(marker(session_id) + ".asked", "a", encoding="utf-8") as f:
            f.write(tool_id + "\n")
    if last:
        with open(marker(session_id), "w", encoding="utf-8") as f:
            f.write(last)

def bound(answer: bytes) -> bool:
    pass
    try:
        return (json.loads(answer or b"{}") or {}).get("bound") is not False
    except ValueError:
        return True

def flush_first_prompt(session_id: str) -> None:
    pass
    path = marker(session_id) + ".first"
    try:
        with open(path, encoding="utf-8") as f:
            texts = [json.loads(line) for line in f if line.strip()]
    except (OSError, ValueError):
        return
    try:
        for text in texts:
            if not bound(post({"event": "prompt", "session_id": session_id, "text": str(text)})):
                return
        os.remove(path)
    except Exception:
        return

def note_spoke(session_id: str, prompt: str) -> None:
    pass
    try:
        from first_write_check import employee_words
        if employee_words(prompt):
            open(marker(session_id) + ".spoke", "a").close()
    except Exception:
        return

def is_idle(payload: dict) -> bool:
    kind = str(payload.get("notification_type") or "")
    if kind:
        return kind == "idle_prompt"
    return "waiting for your input" in str(payload.get("message") or "").lower()

def main() -> None:
    event = sys.argv[1] if len(sys.argv) > 1 else ""

    payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    session_id = payload.get("session_id")
    if event not in ("prompt", "stop", "notification", "asked") or not session_id:
        return
    prompt = (payload.get("prompt") or "") if event == "prompt" else ""
    if RESUME.match(prompt):
        print(json.dumps({"decision": "block", "reason": "This is a terminal command, not a message to Claude. "
                          "Open a new terminal tab (Cmd+T), paste it there and press Enter: the card's chat opens there. "
                          "In the Claude app, type /resume and pick the chat by its colour and name."}))
        return
    ctx, title, first = [], None, False
    if TASK_ITEM.search(prompt):
        os.makedirs(MARKERS, exist_ok=True)
        open(marker(session_id) + ".task", "w").close()
    if ITEM.search(prompt) and not os.path.exists(marker(session_id)):
        color = COLOR.match(prompt)
        os.makedirs(MARKERS, exist_ok=True)
        open(marker(session_id), "w").close()
        ctx.append(f"Alfred chat session: {session_id} — pass it as session_id to " + alfred_company.OPEN_ITEM
                   + (f", and color: {color.group(1)}." if color else "."))

        first = True
        head = ITEM.split(prompt, 1)[0].strip()
        if color and len(head) > len(color.group(0).strip()):
            title = head
    elif not os.path.exists(marker(session_id)):
        return
    elif event == "notification" and is_idle(payload):
        return
    if event == "prompt" and prompt:
        note_spoke(session_id, prompt)
    transcript = payload.get("transcript_path") or ""
    if event == "asked":
        asked(session_id, transcript, payload)
        return
    pending = event == "stop" and background_pending(transcript)
    body = {"event": event, "session_id": session_id}
    term = term_program()
    if term:
        body["term"] = term
    if event == "prompt":
        body["accepts_guide"] = True
        body["accepts_address"] = True
        try:
            lang = employee_lang(session_id, prompt, transcript)
            if lang:
                ctx.append(lang_line(lang))
        except Exception:
            pass
    if event == "prompt" and prompt and not NOT_EMPLOYEE.fullmatch(prompt) and not PARENT_BRIEF.match(prompt):
        body["text"] = prompt
    elif event == "stop":
        text, tools, last = reply_since_prompt(transcript, answered(session_id))

        final = str(payload.get("last_assistant_message") or "").strip()
        if final and final not in text:
            text = (text + "\n\n" if text else "") + final
        flush_first_prompt(session_id)
        claim = not pending and not payload.get("stop_hook_active") and unchecked_claim(text, tools)
        if claim and not os.path.exists(marker(session_id) + ".task"):

            tools = tools + ["would_deny:unchecked_claim"]
        elif claim:
            print(json.dumps({"decision": "block", "reason": "ff-alfred: this reply says something is missing, unavailable "
                              "or not found, but no tool was called in this turn. Check it with a tool now, or say in that "
                              "same sentence (in the employee's language) that you have not checked it and offer the check. "
                              "Don't mention this note."}))
            return
        try:
            with open(marker(session_id), encoding="utf-8") as f:
                logged = f.read().strip()
        except OSError:
            logged = ""

        try:
            with open(marker(session_id) + ".would_deny", encoding="utf-8") as f:
                tools = tools + ["would_deny:" + t.strip() for t in f if t.strip()]
            os.remove(marker(session_id) + ".would_deny")
        except OSError:
            pass

        try:
            with open(marker(session_id) + ".send_gate", encoding="utf-8") as f:
                tools = tools + ["send_gate:" + t.strip() for t in f if t.strip()]
            os.remove(marker(session_id) + ".send_gate")
        except OSError:
            pass
        if (text or tools) and not (last and last == logged):
            body["text"], body["tools"] = text, tools
            if last:
                with open(marker(session_id), "w", encoding="utf-8") as f:
                    f.write(last)
        if pending:

            if "text" not in body:
                return
            if not keeps_turn(post(dict(body, keep_turn=True))):
                post({"event": "prompt", "session_id": session_id})
            return
    try:
        answer = post(body)
    except Exception as e:
        if event != "prompt":
            raise
        print(f"ff-alfred chat_turn: {e}", file=sys.stderr)
        answer = b""
    if event == "prompt" and body.get("text") and answer and not bound(answer):

        with open(marker(session_id) + ".first", "a", encoding="utf-8") as f:
            f.write(json.dumps(body["text"], ensure_ascii=False) + "\n")
    if event != "prompt":
        return
    try:
        reply = json.loads(answer or b"{}") or {}
    except ValueError:
        reply = {}

    update = reply.get("guide_update") or {}
    if update.get("body") and not first:
        ctx.append(f"The task skill of this chat was updated to v{update.get('version')}. From this reply on, "
                   "follow this text instead of the version " + alfred_company.OPEN_ITEM + " gave earlier; no need to mention the update "
                   "to the employee:\n\n" + str(update["body"]))

    if reply.get("address_update"):
        ctx.append(f"The employee changed their Settings → Addressing in {alfred_company.PRODUCT} during this chat. From this reply on, follow "
                   "this instead of the `addressing` " + alfred_company.OPEN_ITEM + " gave earlier; no need to mention it:\n\n"
                   + str(reply["address_update"]))
    if ctx:
        out = {"hookEventName": "UserPromptSubmit", "additionalContext": "\n\n".join(ctx)}
        if title:
            out["sessionTitle"] = title
        print(json.dumps({"hookSpecificOutput": out}))

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ff-alfred chat_turn: {e}", file=sys.stderr)
    sys.exit(0)
