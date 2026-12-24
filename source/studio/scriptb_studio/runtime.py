
import os
import subprocess

from pathlib import Path
from typing import TypedDict


class RuntimeResult(TypedDict):
    output: str
    errors: str
    returncode: int


class ScriptBRuntime:
    """Launches the installed ScriptB interpreter."""

    def __init__(self) -> None:
        self.install_dir = self.get_install_directory()

    @staticmethod
    def get_install_directory() -> Path:
        local = Path(
            os.environ.get(
                "LOCALAPPDATA",
                Path.home() / "AppData" / "Local",
            )
        )

        return local / "Programs" / "ScriptB"

    def find_executable(self) -> Path:
        """Find scriptb.exe in the installation directory."""

        if not self.install_dir.exists():
            raise FileNotFoundError(
                "ScriptB is not installed.\n"
                f"Expected directory: {self.install_dir}"
            )

        exact = self.install_dir / "scriptb.exe"

        if exact.is_file():
            return exact

        matches = list(
            self.install_dir.rglob("scriptb.exe")
        )

        if len(matches) == 1:
            return matches[0]

        if not matches:
            raise FileNotFoundError(
                "Could not find scriptb.exe in:\n"
                f"{self.install_dir}"
            )

        raise RuntimeError(
            "Multiple ScriptB executables were found."
        )

    def run_file(
        self,
        path: str | Path,
        timeout: int = 120,
    ) -> RuntimeResult:
        """Execute a ScriptB source file."""

        path = Path(path).expanduser().resolve()

        if not path.is_file():
            raise FileNotFoundError(
                f"ScriptB file does not exist: {path}"
            )

        if path.suffix.lower() != ".sb":
            raise ValueError(
                "ScriptB Studio only executes .sb files."
            )

        executable = self.find_executable()

        try:
            result = subprocess.run(
                [
                    str(executable),
                    str(path),
                ],
                cwd=str(path.parent),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
                creationflags=getattr(
                    subprocess,
                    "CREATE_NO_WINDOW",
                    0,
                ),
            )

        except subprocess.TimeoutExpired:
            return {
                "output": "",
                "errors": "ScriptB execution timed out.",
                "returncode": -1,
            }

        except OSError as error:
            return {
                "output": "",
                "errors": str(error),
                "returncode": -1,
            }

        return {
            "output": result.stdout,
            "errors": result.stderr,
            "returncode": result.returncode,
        }
