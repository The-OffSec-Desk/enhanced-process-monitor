"""UI-independent activity history recording."""

from datetime import datetime


def record_search_entry(search_history, query_text: str):
    if not query_text.strip():
        return None

    timestamp = datetime.now().strftime("%H:%M:%S")
    entry_text = f"[{timestamp}] 🔍 {query_text}"
    search_history.append(entry_text)

    if len(search_history) > 100:
        search_history.pop()

    return entry_text


def record_action_entry(action_history, action_text: str, success: bool = True):
    timestamp = datetime.now().strftime("%H:%M:%S")
    icon = "✅" if success else "❌"
    entry_text = f"[{timestamp}] {icon} {action_text}"
    action_history.append(entry_text)

    if len(action_history) > 100:
        action_history.pop()

    return entry_text


def clear_activity_history(search_history, action_history):
    search_history.clear()
    action_history.clear()
