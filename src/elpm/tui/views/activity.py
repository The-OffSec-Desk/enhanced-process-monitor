from rich.text import Text
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, RichLog, Static

from elpm.core.activity import (
    clear_activity_history,
    record_action_entry,
    record_search_entry,
)


class ActivityView(Vertical):
    def __init__(self):
        super().__init__(id="activity-view")
        self.search_history = []
        self.action_history = []

    def compose(self):
        yield Horizontal(
            Static("Activity History", classes="pane-title"),
            Button("Clear", id="clear-history"),
            id="history-controls",
        )
        yield Horizontal(
            Vertical(
                Static("Search History", classes="pane-title"),
                RichLog(id="search-history", max_lines=100, markup=False),
                classes="history-panel",
            ),
            Vertical(
                Static("Process Actions", classes="pane-title"),
                RichLog(id="action-history", max_lines=100, markup=False),
                classes="history-panel",
            ),
            id="history-layout",
        )

    def add_search_entry(self, query_text: str):
        entry = record_search_entry(self.search_history, query_text)
        if entry is not None:
            self.query_one("#search-history", RichLog).write(
                Text(entry, style="#00d4ff")
            )
        return entry

    def add_action_entry(self, action_text: str, success: bool = True):
        entry = record_action_entry(self.action_history, action_text, success)
        color = "#51cf66" if success else "#ff6b6b"
        self.query_one("#action-history", RichLog).write(Text(entry, style=color))
        return entry

    def clear_history(self):
        self.query_one("#search-history", RichLog).clear()
        self.query_one("#action-history", RichLog).clear()
        clear_activity_history(self.search_history, self.action_history)
