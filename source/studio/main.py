
import asyncio

from pathlib import Path

from rich.text import Text

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import (
    Header,
    Footer,
    DirectoryTree,
    TextArea,
    RichLog,
    Static,
    Input,
)

from scriptb_studio.runtime import ScriptBRuntime


SUPPORTED_EXTENSIONS = {
    ".sb",
    ".bscript",
    ".txt",
}


class PathPrompt(ModalScreen[str | None]):

    BINDINGS = [
        ("escape", "cancel", "Cancel"),
    ]

    def __init__(
        self,
        title: str,
        default: str = "",
    ):
        super().__init__()
        self.prompt_title = title
        self.default = default

    def compose(self) -> ComposeResult:
        with Vertical(id="prompt"):
            yield Static(self.prompt_title)
            yield Input(
                value=self.default,
                placeholder="Enter file path...",
                id="path_input",
            )
            yield Static("Enter to confirm | Esc to cancel")

    def on_mount(self) -> None:
        self.query_one(Input).focus()

    def on_input_submitted(
        self,
        event: Input.Submitted,
    ) -> None:
        self.dismiss(event.value.strip())

    def action_cancel(self) -> None:
        self.dismiss(None)


class ScriptBStudio(App):

    TITLE = "ScriptB Studio"
    SUB_TITLE = "ScriptB Development Environment"

    CSS = """
    Screen {
        background: #101820;
    }

    #main {
        height: 1fr;
    }

    #explorer {
        width: 28;
        min-width: 20;
        border: round #34495e;
        background: #172331;
    }

    #workspace {
        width: 1fr;
    }

    #editor {
        height: 3fr;
        border: round #34495e;
    }

    #output {
        height: 1fr;
        border: round #34495e;
        background: #101820;
    }

    #status {
        height: 1;
        background: #263449;
        color: #65d6a5;
        padding-left: 1;
    }

    #prompt {
        width: 65%;
        height: auto;
        max-height: 12;
        padding: 2;
        border: round #65d6a5;
        background: #172331;
        align: center middle;
    }

    #prompt Input {
        margin: 1 0;
    }
    """

    BINDINGS = [
        ("ctrl+n", "new_file", "New"),
        ("ctrl+o", "open_file", "Open"),
        ("ctrl+s", "save_file", "Save"),
        ("ctrl+shift+s", "save_as", "Save As"),
        ("f5", "run_file", "Run"),
        ("ctrl+shift+c", "clear_output", "Clear Output"),
        ("ctrl+q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()

        self.current_file: Path | None = None
        self.dirty = False
        self.loading = False
        self.running = False

        self.runtime = ScriptBRuntime()
        self.project_dir = Path.cwd()

    def compose(self) -> ComposeResult:
        yield Header()

        with Horizontal(id="main"):

            with Vertical(id="explorer"):
                yield Static(" PROJECT FILES")

                yield DirectoryTree(
                    str(self.project_dir),
                    id="file_tree",
                )

            with Vertical(id="workspace"):

                yield Static(
                    " Untitled.sb",
                    id="filename",
                )

                yield TextArea.code_editor(
                    "",
                    soft_wrap=False,
                    tab_behavior="indent",
                    theme="vscode_dark",
                    id="editor",
                )

                yield Static(" OUTPUT")

                yield RichLog(
                    id="output",
                    wrap=True,
                    highlight=True,
                    markup=False,
                )

        yield Static(
            "Ready | F5 Run | Ctrl+S Save",
            id="status",
        )

        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#editor", TextArea).focus()

        self.write_output("Welcome to ScriptB Studio!")
        self.write_output("Open a .sb file or create a new project.")

    def write_output(self, message: object) -> None:
        output = self.query_one("#output", RichLog)
        output.write(Text(str(message)), expand=True)

    def set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)

    def set_filename(self) -> None:
        name = (
            self.current_file.name
            if self.current_file
            else "Untitled.sb"
        )

        if self.dirty:
            name += " *"

        self.query_one("#filename", Static).update(
            f" {name}"
        )

    def on_text_area_changed(
        self,
        event: TextArea.Changed,
    ) -> None:
        if self.loading:
            return

        self.dirty = True
        self.set_filename()

    def load_file(self, path: str | Path) -> None:
        path = Path(path).expanduser().resolve()

        if not path.is_file():
            self.set_status("File does not exist.")
            return

        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            self.set_status("Unsupported file type.")
            return

        try:
            source = path.read_text(
                encoding="utf-8-sig"
            )

            if "\x00" in source:
                self.set_status(
                    "Binary files cannot be opened."
                )
                return

            editor = self.query_one(
                "#editor",
                TextArea,
            )

            self.loading = True

            editor.text = source

            self.current_file = path
            self.dirty = False

            self.set_filename()
            self.set_status(f"Opened {path.name}")

            editor.focus()

        except (OSError, UnicodeError, ValueError) as error:
            self.write_output(
                f"Could not open file: {error}"
            )
            self.set_status("File opening failed.")

        finally:
            self.loading = False

    def on_directory_tree_file_selected(
        self,
        event: DirectoryTree.FileSelected,
    ) -> None:
        path = Path(event.path)

        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            self.set_status(
                f"Unsupported file type: {path.suffix or 'unknown'}"
            )
            return

        try:
            self.load_file(path)

        except Exception as error:
            self.write_output(
                f"File opening error: {error}"
            )
            self.set_status("Could not open file.")

    def save_to(self, path: str | Path) -> bool:
        path = Path(path).expanduser().resolve()

        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            path = path.with_suffix(".sb")

        try:
            path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            source = self.query_one(
                "#editor",
                TextArea,
            ).text

            path.write_text(
                source,
                encoding="utf-8",
                newline="\n",
            )

        except OSError as error:
            self.write_output(f"Save failed: {error}")
            self.set_status("Save failed.")
            return False

        self.current_file = path
        self.dirty = False

        self.set_filename()
        self.set_status(f"Saved {path.name}")

        return True

    def action_new_file(self) -> None:
        if self.dirty:
            self.set_status(
                "Save your changes before creating a new file."
            )
            return

        self.loading = True
        self.query_one("#editor", TextArea).text = ""
        self.loading = False

        self.current_file = None
        self.dirty = False

        self.set_filename()
        self.set_status("New file created.")

    def action_open_file(self) -> None:
        self.push_screen(
            PathPrompt(
                "Open ScriptB file",
                str(self.project_dir),
            ),
            self.open_prompt_result,
        )

    def open_prompt_result(
        self,
        result: str | None,
    ) -> None:
        if result:
            self.load_file(result)

    def action_save_file(self) -> None:
        if self.current_file:
            self.save_to(self.current_file)
        else:
            self.action_save_as()

    def action_save_as(self) -> None:
        self.push_screen(
            PathPrompt(
                "Save ScriptB file",
                str(self.project_dir / "main.sb"),
            ),
            self.save_prompt_result,
        )

    def save_prompt_result(
        self,
        result: str | None,
    ) -> None:
        if result:
            self.save_to(result)

    async def action_run_file(self) -> None:
        if self.running:
            self.set_status("A program is already running.")
            return

        if self.current_file is None:
            self.push_screen(
                PathPrompt(
                    "Save before running",
                    str(self.project_dir / "main.sb"),
                ),
                self.run_save_result,
            )
            return

        if not self.save_to(self.current_file):
            return

        await self.execute_current_file()

    async def run_save_result(
        self,
        result: str | None,
    ) -> None:
        if not result:
            return

        if not self.save_to(result):
            return

        await self.execute_current_file()

    async def execute_current_file(self) -> None:
        path = self.current_file

        if path is None:
            return

        if path.suffix.lower() != ".sb":
            self.write_output(
                "The current interpreter only supports "
                ".sb execution through runfile."
            )
            return

        self.running = True

        self.write_output("")
        self.write_output("=" * 35)
        self.write_output(f"Running: {path.name}")
        self.write_output("=" * 35)

        self.set_status("Running ScriptB program...")

        try:
            result = await asyncio.to_thread(
                self.runtime.run_file,
                path,
            )

            if result["output"]:
                self.write_output(result["output"])

            if result["errors"]:
                self.write_output("ERROR:")
                self.write_output(result["errors"])

            if not result["errors"]:
                self.write_output("Execution finished.")

            self.set_status("Execution completed.")

        except Exception as error:
            self.write_output(f"Runtime error: {error}")
            self.set_status("Execution failed.")

        finally:
            self.running = False

    def action_clear_output(self) -> None:
        self.query_one("#output", RichLog).clear()
        self.set_status("Output cleared.")


if __name__ == "__main__":
    ScriptBStudio().run()
