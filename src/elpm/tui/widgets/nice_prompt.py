from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Static


class NicePromptScreen(ModalScreen[int | None]):
    BINDINGS = [Binding("escape", "cancel", show=False)]

    def __init__(self, title: str, message: str, current_nice: int):
        super().__init__()
        self.title = title
        self.message = message
        self.current_nice = current_nice

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static(self.title, classes="modal-title"),
            Static(self.message),
            Input(str(self.current_nice), id="nice-value"),
            Static("", id="nice-error"),
            Button("Apply", variant="primary", id="apply"),
            Button("Cancel", id="cancel"),
            id="nice-dialog",
        )

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "cancel":
            self.dismiss(None)
            return

        self._submit_value()

    def on_input_submitted(self, event: Input.Submitted):
        self._submit_value()

    def _submit_value(self):
        value = self.query_one("#nice-value", Input).value
        try:
            nice_value = int(value)
        except ValueError:
            self.query_one("#nice-error", Static).update("Enter an integer from -20 to 19.")
            return

        if not -20 <= nice_value <= 19:
            self.query_one("#nice-error", Static).update("Enter an integer from -20 to 19.")
            return

        self.dismiss(nice_value)

    def action_cancel(self):
        self.dismiss(None)
