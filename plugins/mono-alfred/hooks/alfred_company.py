pass
import json
import os

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "company.json"), encoding="utf-8") as _f:
    CFG = json.load(_f)

API_BASE = CFG["api_base"].rstrip("/")
CONNECTOR_MATCH = CFG["connector_match"].lower()
LANG = CFG["instruction_language"]
GUARDS = CFG["guards"]

PRODUCT = CFG["product"]
A_PRODUCT = ("an " if PRODUCT[:1].lower() in "aeiou" else "a ") + PRODUCT

OPEN_ITEM = CFG["open_item_tool"]

OPEN_ITEM_NAMES = ("open_roary_item", "open_alfred_item")

ITEM_WORD = r"(?:Roary|Alfred) item"

def is_connector(server: str) -> bool:
    return CONNECTOR_MATCH in str(server or "").lower()

def guard(name: str) -> bool:
    return bool(GUARDS.get(name))

EXAMPLES = {
    "«да» / «ок» / «отправляй»": "«так» / «ок» / «надсилай» (yes / ok / send it)",
    "«да»": "«так» / «yes»",
    "«Делать?»": "«Робити?» / «Do it?»",
    "«не удалось …»": "«не вдалося …» / «failed …»",
    "«Отправить?»": "«Надіслати?» / «Send?»",
    "«Создать?»": "«Створити?» / «Create?»",
    "«было → станет»": "«було → стане» / «was → becomes»",
    "«можно одобрять», «готово к мержу»": "«можна погоджувати», «готово до мержу» / «ok to approve», «ready to merge»",
    "«напомни завтра»": "«нагадай завтра» / «remind me tomorrow»",
}

def say(text: str) -> str:
    if LANG == "ru":
        return text
    for ru, other in EXAMPLES.items():
        text = text.replace(ru, other)
    return text
