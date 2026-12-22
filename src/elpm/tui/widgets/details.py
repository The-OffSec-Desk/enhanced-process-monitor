from rich.text import Text
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from elpm.core.process_details import DetailProgress, DetailRow


def render_details(process, ascii_mode: bool = False) -> Text:
    output = Text()
    if process is None:
        output.append("Select a process to view details.")
        return output

    from elpm.core.process_details import build_process_details

    for section in build_process_details(process):
        output.append(f"=== {section.title} ===\n", style=section.color)
        for item in section.items:
            if isinstance(item, DetailRow):
                output.append(f"{item.label} ", style="#a0a0a0")
                output.append(f"{item.value}\n", style=item.color)
            elif isinstance(item, DetailProgress):
                filled = max(0, min(20, int(item.value / 5)))
                fill = "#" if ascii_mode else "█"
                output.append(f"[{fill * filled}{' ' * (20 - filled)}]\n", style=item.color)
            else:
                output.append(f"{item.value}\n", style=item.color)
    return output


class DetailsPane(Vertical):
    def compose(self):
        yield Static("Process Details", classes="pane-title")
        yield Static("Select a process to view details.", id="detail-content")

    def show_process(self, process, ascii_mode: bool = False):
        self.query_one("#detail-content", Static).update(
            render_details(process, ascii_mode)
        )


class DetailsScreen(ModalScreen[None]):
    BINDINGS = [("escape", "dismiss", "Close")]

    def __init__(self, process, ascii_mode: bool = False):
        super().__init__()
        self.process = process
        self.ascii_mode = ascii_mode

    def compose(self):
        yield Vertical(
            Static("Process Details", classes="modal-title"),
            Static(
                render_details(self.process, self.ascii_mode),
                id="details-modal-content",
            ),
            Button("Close", id="close-details"),
            id="details-dialog",
        )

    def on_button_pressed(self, event: Button.Pressed):
        self.dismiss()

    def action_dismiss(self):
        self.dismiss()
