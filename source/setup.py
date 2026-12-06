
import os
import json
import shutil
import zipfile
import tempfile
import subprocess
import urllib.request
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

OWNER = "Brndn-2026"
REPO = "scriptb"

LOCAL = Path(os.environ["LOCALAPPDATA"])
ROAMING = Path(os.environ["APPDATA"])
DESKTOP = Path.home() / "Desktop"

PROGRAMS = {
    "ScriptB": {
        "folder": "ScriptB",
        "keywords": ["scriptb"],
    },
    "ScriptB Studio": {
        "folder": "Studio",
        "keywords": ["studio"],
    },
}


def github_request(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ScriptB-Installer"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def get_releases():
    url = (
        f"https://api.github.com/repos/"
        f"{OWNER}/{REPO}/releases?per_page=100"
    )
    return json.loads(github_request(url))


def get_release(program):
    releases = get_releases()

    keywords = PROGRAMS[program]["keywords"]

    for release in releases:
        if release.get("draft") or release.get("prerelease"):
            continue

        assets = release.get("assets", [])

        # Look for downloadable assets matching this program.
        matching = []

        for asset in assets:
            name = asset["name"].lower()

            if not name.endswith((".zip", ".exe")):
                continue

            if any(word in name for word in keywords):
                matching.append(asset)

        if matching:
            matching.sort(
                key=lambda asset: (
                    not asset["name"].lower().endswith(".zip")
                )
            )
            return matching[0]

    raise Exception(
        f"No published download found for {program}."
    )


def download_file(asset, destination):
    request = urllib.request.Request(
        asset["browser_download_url"],
        headers={"User-Agent": "ScriptB-Installer"}
    )

    with urllib.request.urlopen(request, timeout=120) as response:
        with open(destination, "wb") as output:
            shutil.copyfileobj(response, output)


def get_install_dir(program):
    return LOCAL / "Programs" / PROGRAMS[program]["folder"]


def create_shortcut(program, exe, install_dir):
    start_menu = (
        ROAMING
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / program
    )

    start_menu.mkdir(parents=True, exist_ok=True)

    icon_files = list(install_dir.rglob("*.ico"))

    icon = (
        str(icon_files[0])
        if icon_files
        else str(exe)
    )

    shortcuts = [
        start_menu / f"{program}.lnk",
        DESKTOP / f"{program}.lnk"
    ]

    command = """
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut($env:SB_LINK)
    $link.TargetPath = $env:SB_TARGET
    $link.WorkingDirectory = $env:SB_WORKDIR
    $link.IconLocation = $env:SB_ICON
    $link.Save()
    """

    for shortcut in shortcuts:
        env = os.environ.copy()
        env["SB_LINK"] = str(shortcut)
        env["SB_TARGET"] = str(exe)
        env["SB_WORKDIR"] = str(install_dir)
        env["SB_ICON"] = icon

        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                command
            ],
            env=env,
            check=True,
            creationflags=getattr(
                subprocess,
                "CREATE_NO_WINDOW",
                0
            )
        )


def install_release(program):
    install_dir = get_install_dir(program)

    status.set(f"Checking GitHub for {program}...")
    root.update()

    asset = get_release(program)

    with tempfile.TemporaryDirectory() as temp:
        downloaded = Path(temp) / asset["name"]

        status.set(f"Downloading {asset['name']}...")
        root.update()

        download_file(asset, downloaded)

        status.set(f"Installing {program}...")
        root.update()

        install_dir.mkdir(parents=True, exist_ok=True)

        if downloaded.suffix.lower() == ".zip":
            with zipfile.ZipFile(downloaded) as archive:
                root_path = install_dir.resolve()

                for member in archive.infolist():
                    target = (
                        install_dir / member.filename
                    ).resolve()

                    if (
                        target != root_path
                        and root_path not in target.parents
                    ):
                        raise Exception(
                            "Unsafe path found in ZIP archive."
                        )

                archive.extractall(install_dir)

        else:
            destination = install_dir / f"{program}.exe"
            shutil.copy2(downloaded, destination)

    executables = list(install_dir.rglob("*.exe"))

    if not executables:
        raise Exception(
            f"No executable was found for {program}."
        )

    # Prefer an executable matching the program name.
    expected = (
        "studio"
        if program == "ScriptB Studio"
        else "scriptb"
    )

    exe = next(
        (
            item for item in executables
            if expected in item.stem.lower()
        ),
        None
    )

    if exe is None:
        if len(executables) == 1:
            exe = executables[0]
        else:
            raise Exception(
                f"Could not identify the correct executable "
                f"for {program}."
            )

    create_shortcut(program, exe, install_dir)


def install_selected():
    program = selected_program.get()

    if not program:
        return

    set_buttons(False)

    try:
        install_release(program)

        status.set(f"{program} installed successfully!")

        messagebox.showinfo(
            "Installation complete",
            f"{program} has been installed!\n\n"
            "Check your Desktop and Start Menu."
        )

    except Exception as error:
        status.set("Installation failed.")

        messagebox.showerror(
            "Installation Error",
            str(error)
        )

    finally:
        set_buttons(True)


def install_both():
    set_buttons(False)

    try:
        for program in PROGRAMS:
            install_release(program)

        status.set("Both programs installed!")

        messagebox.showinfo(
            "Installation complete",
            "ScriptB and ScriptB Studio were installed!"
        )

    except Exception as error:
        status.set("Installation failed.")

        messagebox.showerror(
            "Installation Error",
            str(error)
        )

    finally:
        set_buttons(True)


def uninstall_program(program):
    if not messagebox.askyesno(
        "Uninstall",
        f"Are you sure you want to uninstall {program}?"
    ):
        return

    try:
        install_dir = get_install_dir(program)

        if install_dir.exists():
            shutil.rmtree(install_dir)

        start_menu = (
            ROAMING
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
            / program
        )

        desktop_shortcut = DESKTOP / f"{program}.lnk"

        shutil.rmtree(start_menu, ignore_errors=True)
        desktop_shortcut.unlink(missing_ok=True)

        messagebox.showinfo(
            "Uninstalled",
            f"{program} has been removed."
        )

    except Exception as error:
        messagebox.showerror(
            "Uninstall Error",
            str(error)
        )


def set_buttons(enabled):
    state = "normal" if enabled else "disabled"

    for button in buttons:
        button.config(state=state)

    root.update()


# -------------------------------
# GUI
# -------------------------------

root = tk.Tk()
root.title("ScriptB Installer")
root.geometry("460x440")
root.resizable(False, False)

frame = ttk.Frame(root, padding=25)
frame.pack(fill="both", expand=True)

ttk.Label(
    frame,
    text="ScriptB Installer",
    font=("Segoe UI", 23, "bold")
).pack(pady=(5, 5))

ttk.Label(
    frame,
    text="Install the latest version from GitHub Releases",
    font=("Segoe UI", 9)
).pack(pady=(0, 20))

ttk.Label(
    frame,
    text="Choose what to install:",
    font=("Segoe UI", 11, "bold")
).pack(anchor="w")

selected_program = tk.StringVar(value="ScriptB")

ttk.Radiobutton(
    frame,
    text="ScriptB",
    variable=selected_program,
    value="ScriptB"
).pack(anchor="w", pady=5)

ttk.Radiobutton(
    frame,
    text="ScriptB Studio",
    variable=selected_program,
    value="ScriptB Studio"
).pack(anchor="w", pady=5)

buttons = []

install_button = ttk.Button(
    frame,
    text="Install Selected",
    command=install_selected
)
install_button.pack(fill="x", pady=(15, 5))
buttons.append(install_button)

both_button = ttk.Button(
    frame,
    text="Install Both",
    command=install_both
)
both_button.pack(fill="x", pady=5)
buttons.append(both_button)

ttk.Separator(frame).pack(fill="x", pady=15)

ttk.Label(
    frame,
    text="Uninstall",
    font=("Segoe UI", 10, "bold")
).pack(anchor="w")

for program in PROGRAMS:
    button = ttk.Button(
        frame,
        text=f"Uninstall {program}",
        command=lambda p=program: uninstall_program(p)
    )
    button.pack(fill="x", pady=3)

status = tk.StringVar(value="Ready.")

ttk.Label(
    frame,
    textvariable=status,
    foreground="gray",
    wraplength=400
).pack(pady=(12, 0))

root.mainloop()
