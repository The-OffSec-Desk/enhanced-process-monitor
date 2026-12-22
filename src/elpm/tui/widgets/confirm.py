from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS = [Binding("escape", "cancel", show=False)]

    def __init__(self, title: str, message: str, *, command: str = ""):
        super().__init__()
        self.title = title
        self.message = message
        self.command = command

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static(self.title, classes="modal-title"),
            Static(self.message, id="confirm-message"),
            Static(self.command, id="confirm-command"),
            Button("Confirm", variant="error", id="confirm"),
            Button("Cancel", id="cancel"),
            id="confirm-dialog",
        )

    def on_button_pressed(self, event: Button.Pressed):
        self.dismiss(event.button.id == "confirm")

    def action_cancel(self):
        self.dismiss(False)
