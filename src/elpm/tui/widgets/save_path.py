from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Static


class SavePathScreen(ModalScreen[str | None]):
    BINDINGS = [Binding("escape", "cancel", show=False)]

    def __init__(self, filename: str):
        super().__init__()
        self.filename = filename

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("Export Process List", classes="modal-title"),
            Input(self.filename, id="save-path"),
            Button("Export", variant="primary", id="export"),
            Button("Cancel", id="cancel"),
            id="save-path-dialog",
        )

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "cancel":
            self.dismiss(None)
            return
        self.dismiss(self.query_one("#save-path", Input).value)

    def action_cancel(self):
        self.dismiss(None)
