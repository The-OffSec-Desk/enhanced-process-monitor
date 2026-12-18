from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static


class HelpScreen(ModalScreen[None]):
    BINDINGS = [Binding("escape", "close", show=False)]

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("Keyboard shortcuts", classes="modal-title"),
            Static(
                "1-6 switch tabs (outside text fields)   r refresh   p pause/resume   q quit\n"
                "k SIGTERM   K SIGKILL   s SIGSTOP   c SIGCONT\n"
                "n change priority   e export CSV   Enter/d process details\n"
                "x clear activity history   ? show this help\n"
                "Process Tree: search, show threads, expand all, or collapse all"
            ),
            Button("Close", id="close-help"),
            id="help-dialog",
        )

    def on_button_pressed(self, event: Button.Pressed):
        self.dismiss()

    def action_close(self):
        self.dismiss()
