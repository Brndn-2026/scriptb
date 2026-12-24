import os
import json
import shutil
import zipfile
import tempfile
import subprocess
import urllib.request
import hashlib
import threading
import queue
import uuid
import stat

import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

OWNER = "Brndn-2026"
REPO = "scriptb"

LOCAL = Path(os.environ.get(
    "LOCALAPPDATA",
    Path.home() / "AppData" / "Local"
))

ROAMING = Path(os.environ.get(
    "APPDATA",
    Path.home() / "AppData" / "Roaming"
))

DESKTOP = Path.home() / "Desktop"

PROGRAMS = {
    "ScriptB": {
        "folder": "ScriptB",
        "keywords": ["scriptb"],
        "exclude": ["studio"],
        "expected_exe": "scriptb",
    },

    "ScriptB Studio": {
        "folder": "Studio",
        "keywords": ["studio"],
        "exclude": [],
        "expected_exe": "studio",
    },
}

API_URL = (
    f"https://api.github.com/repos/"
    f"{OWNER}/{REPO}/releases?per_page=100"
)

USER_AGENT = "ScriptB-Installer/2.0"

ui_queue = queue.Queue()

buttons = []
controls = []


# ==========================================
# GITHUB
# ==========================================

def github_request(url):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json",
        }
    )

    with urllib.request.urlopen(
        request,
        timeout=60
    ) as response:
        return response.read()


def get_releases():
    data = json.loads(github_request(API_URL))

    if not isinstance(data, list):
        raise Exception("GitHub returned an invalid release list.")

    return data


def get_release(program):

    config = PROGRAMS[program]
    releases = get_releases()

    for release in releases:

        if release.get("draft"):
            continue

        if release.get("prerelease"):
            continue

        matching = []

        for asset in release.get("assets", []):

            name = asset.get("name", "").lower()
            extension = Path(name).suffix

            if extension not in (".zip", ".exe"):
                continue

            if not all(
                keyword in name
                for keyword in config["keywords"]
            ):
                continue

            if any(
                excluded in name
                for excluded in config["exclude"]
            ):
                continue

            matching.append(asset)

        if matching:

            # Prefer ZIP packages over standalone executables.
            matching.sort(
                key=lambda asset: (
                    not asset["name"].lower().endswith(".zip"),
                    len(asset["name"])
                )
            )

            return release, matching[0]

    raise Exception(
        f"No compatible release asset found for {program}."
    )


# ==========================================
# DOWNLOAD AND VERIFICATION
# ==========================================

def download_file(asset, destination):

    url = asset.get("browser_download_url")

    if not url or not url.startswith("https://"):
        raise Exception("Invalid GitHub download URL.")

    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT}
    )

    with urllib.request.urlopen(
        request,
        timeout=120
    ) as response:

        with open(destination, "wb") as output:
            shutil.copyfileobj(response, output)

    if not destination.exists() or destination.stat().st_size == 0:
        raise Exception("The downloaded file is empty.")

    verify_download(asset, destination)


def verify_download(asset, file_path):

    digest = asset.get("digest")

    # Older GitHub releases might not provide a digest.
    if not digest:
        return

    if ":" not in digest:
        raise Exception("Invalid GitHub asset digest.")

    algorithm, expected = digest.split(":", 1)

    if algorithm.lower() != "sha256":
        raise Exception(
            f"Unsupported checksum algorithm: {algorithm}"
        )

    hasher = hashlib.sha256()

    with open(file_path, "rb") as file:

        while True:
            chunk = file.read(1024 * 1024)

            if not chunk:
                break

            hasher.update(chunk)

    actual = hasher.hexdigest()

    if actual.lower() != expected.lower():
        raise Exception(
            "Download verification failed. "
            "The downloaded file does not match GitHub's SHA-256 digest."
        )


# ==========================================
# INSTALLATION DIRECTORIES
# ==========================================

def get_install_dir(program):

    return (
        LOCAL
        / "Programs"
        / PROGRAMS[program]["folder"]
    )


def find_executable(directory, program):

    config = PROGRAMS[program]

    executables = list(directory.rglob("*.exe"))

    if not executables:
        raise Exception(
            f"No executable was found for {program}."
        )

    expected = config["expected_exe"]

    matching = []

    for exe in executables:

        name = exe.stem.lower()

        if any(
            excluded in name
            for excluded in config["exclude"]
        ):
            continue

        if expected in name:
            matching.append(exe)

    # Prefer an exact executable name.
    exact = [
        exe for exe in matching
        if exe.stem.lower() == expected
    ]

    if len(exact) == 1:
        return exact[0]

    if len(matching) == 1:
        return matching[0]

    if len(executables) == 1:
        return executables[0]

    raise Exception(
        f"Could not identify the correct executable for {program}.\n\n"
        "Multiple executables were found. "
        "Check the ZIP package and executable names."
    )


# ==========================================
# SAFE ZIP EXTRACTION
# ==========================================

def extract_zip(zip_path, destination):

    root = destination.resolve()

    with zipfile.ZipFile(zip_path, "r") as archive:

        members = archive.infolist()

        if len(members) > 10000:
            raise Exception(
                "The ZIP contains too many files."
            )

        total_size = sum(
            member.file_size for member in members
        )

        if total_size > 2 * 1024 * 1024 * 1024:
            raise Exception(
                "The ZIP exceeds the 2 GB extraction limit."
            )

        for member in members:

            target = (
                destination / member.filename
            ).resolve()

            # Prevent ZIP path traversal.
            if (
                target != root
                and root not in target.parents
            ):
                raise Exception(
                    "Unsafe path detected in ZIP archive."
                )

            # Reject symbolic links.
            mode = member.external_attr >> 16

            if stat.S_ISLNK(mode):
                raise Exception(
                    "Symbolic links are not allowed in installation archives."
                )

        archive.extractall(destination)


# ==========================================
# SHORTCUTS
# ==========================================

def get_shortcut_paths(program):

    start_menu = (
        ROAMING
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / program
    )

    return [
        start_menu / f"{program}.lnk",
        DESKTOP / f"{program}.lnk"
    ]


def create_shortcut(program, exe, install_dir):

    start_menu = (
        ROAMING
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / program
    )

    start_menu.mkdir(
        parents=True,
        exist_ok=True
    )

    DESKTOP.mkdir(
        parents=True,
        exist_ok=True
    )

    icon_files = list(
        install_dir.rglob("*.ico")
    )

    icon = (
        str(icon_files[0])
        if icon_files
        else str(exe)
    )

    shortcuts = get_shortcut_paths(program)

    powershell_script = r"""
    $shell = New-Object -ComObject WScript.Shell

    $link = $shell.CreateShortcut($env:SB_LINK)

    $link.TargetPath = $env:SB_TARGET
    $link.WorkingDirectory = $env:SB_WORKDIR
    $link.IconLocation = $env:SB_ICON

    $link.Save()
    """

    created = []

    try:

        for shortcut in shortcuts:

            env = os.environ.copy()

            env["SB_LINK"] = str(shortcut)
            env["SB_TARGET"] = str(exe)
            env["SB_WORKDIR"] = str(install_dir)
            env["SB_ICON"] = icon

            subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    powershell_script
                ],
                env=env,
                check=True,
                timeout=30,
                capture_output=True,
                text=True,
                creationflags=getattr(
                    subprocess,
                    "CREATE_NO_WINDOW",
                    0
                )
            )

            created.append(shortcut)

    except Exception:

        for shortcut in created:
            shortcut.unlink(missing_ok=True)

        raise Exception(
            "Could not create application shortcuts. "
            "Check that Windows PowerShell is available."
        )


# ==========================================
# INSTALLATION
# ==========================================

def install_release(program):

    install_dir = get_install_dir(program)
    install_dir.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    status_update(
        f"Checking GitHub for {program}..."
    )

    release, asset = get_release(program)

    status_update(
        f"Found {asset['name']} "
        f"({release.get('tag_name', 'Latest')})"
    )

    staging = Path(
        tempfile.mkdtemp(
            prefix=".scriptb-staging-",
            dir=install_dir.parent
        )
    )

    backup = (
        install_dir.parent
        / f".{install_dir.name}-backup-{uuid.uuid4().hex}"
    )

    old_moved = False
    new_moved = False

    try:

        with tempfile.TemporaryDirectory() as temp:

            downloaded = (
                Path(temp) / asset["name"]
            )

            status_update(
                f"Downloading {asset['name']}..."
            )

            download_file(asset, downloaded)

            status_update(
                f"Preparing {program}..."
            )

            if downloaded.suffix.lower() == ".zip":

                extract_zip(
                    downloaded,
                    staging
                )

            elif downloaded.suffix.lower() == ".exe":

                # Assumes this is a portable application executable,
                # not a separate setup wizard.
                destination = (
                    staging / f"{program}.exe"
                )

                shutil.copy2(
                    downloaded,
                    destination
                )

            else:
                raise Exception(
                    "Unsupported installation file."
                )

        # Validate the installation BEFORE replacing anything.
        exe = find_executable(
            staging,
            program
        )

        relative_exe = exe.relative_to(staging)

        status_update(
            f"Installing {program}..."
        )

        # Preserve the old installation.
        if install_dir.exists():

            os.replace(
                install_dir,
                backup
            )

            old_moved = True

        try:

            os.replace(
                staging,
                install_dir
            )

            new_moved = True

            final_exe = (
                install_dir / relative_exe
            )

            create_shortcut(
                program,
                final_exe,
                install_dir
            )

        except Exception:

            # Restore the previous installation if something fails.
            if new_moved and install_dir.exists():

                shutil.rmtree(
                    install_dir,
                    ignore_errors=True
                )

            if old_moved and backup.exists():

                os.replace(
                    backup,
                    install_dir
                )

            raise

        # Installation succeeded. Remove the backup.
        if backup.exists():

            shutil.rmtree(
                backup,
                ignore_errors=True
            )

        status_update(
            f"{program} installed successfully!"
        )

    finally:

        if staging.exists():

            shutil.rmtree(
                staging,
                ignore_errors=True
            )


# ==========================================
# UNINSTALLATION
# ==========================================

def uninstall_program(program):

    install_dir = get_install_dir(program)

    status_update(
        f"Uninstalling {program}..."
    )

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

    if start_menu.exists():

        shutil.rmtree(start_menu)

    desktop_shortcut = (
        DESKTOP / f"{program}.lnk"
    )

    desktop_shortcut.unlink(
        missing_ok=True
    )

    status_update(
        f"{program} uninstalled successfully!"
    )


# ==========================================
# THREADING AND GUI COMMUNICATION
# ==========================================

def status_update(message):

    ui_queue.put(
        ("status", message)
    )


def set_buttons(enabled):

    state = "normal" if enabled else "disabled"

    for control in controls:

        control.config(state=state)


def run_background_task(task, success_message):

    set_buttons(False)

    status.set("Working...")

    def worker():

        try:

            task()

            ui_queue.put(
                ("success", success_message)
            )

        except Exception as error:

            ui_queue.put(
                ("error", str(error))
            )

    threading.Thread(
        target=worker,
        daemon=True
    ).start()


def process_queue():

    try:

        while True:

            event, value = ui_queue.get_nowait()

            if event == "status":

                status.set(value)

            elif event == "success":

                set_buttons(True)

                status.set(value)

                messagebox.showinfo(
                    "Complete",
                    value
                )

            elif event == "error":

                set_buttons(True)

                status.set("Operation failed.")

                messagebox.showerror(
                    "Error",
                    value
                )

    except queue.Empty:
        pass

    root.after(
        100,
        process_queue
    )


# ==========================================
# INSTALL BUTTONS
# ==========================================

def install_selected():

    program = selected_program.get()

    if not program:
        return

    def task():

        install_release(program)

    run_background_task(
        task,
        f"{program} installed successfully!"
    )


def install_both():

    def task():

        for program in PROGRAMS:

            install_release(program)

    run_background_task(
        task,
        "ScriptB and ScriptB Studio installed successfully!"
    )


# ==========================================
# UNINSTALL BUTTONS
# ==========================================

def request_uninstall(program):

    confirmed = messagebox.askyesno(
        "Confirm Uninstallation",
        f"Are you sure you want to uninstall {program}?"
    )

    if not confirmed:
        return

    def task():

        uninstall_program(program)

    run_background_task(
        task,
        f"{program} has been uninstalled."
    )


# ==========================================
# GUI
# ==========================================

root = tk.Tk()

root.title("ScriptB Installer")

root.geometry("460x465")

root.resizable(False, False)

frame = ttk.Frame(
    root,
    padding=25
)

frame.pack(
    fill="both",
    expand=True
)


# Title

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


# Program selection

ttk.Label(
    frame,
    text="Choose what to install:",
    font=("Segoe UI", 11, "bold")
).pack(anchor="w")


selected_program = tk.StringVar(
    value="ScriptB"
)


radio_scriptb = ttk.Radiobutton(
    frame,
    text="ScriptB",
    variable=selected_program,
    value="ScriptB"
)

radio_scriptb.pack(
    anchor="w",
    pady=5
)

controls.append(radio_scriptb)


radio_studio = ttk.Radiobutton(
    frame,
    text="ScriptB Studio",
    variable=selected_program,
    value="ScriptB Studio"
)

radio_studio.pack(
    anchor="w",
    pady=5
)

controls.append(radio_studio)


# Installation buttons

install_button = ttk.Button(
    frame,
    text="Install Selected",
    command=install_selected
)

install_button.pack(
    fill="x",
    pady=(15, 5)
)

buttons.append(install_button)
controls.append(install_button)


both_button = ttk.Button(
    frame,
    text="Install Both",
    command=install_both
)

both_button.pack(
    fill="x",
    pady=5
)

buttons.append(both_button)
controls.append(both_button)


ttk.Separator(
    frame
).pack(
    fill="x",
    pady=15
)


# Uninstallation

ttk.Label(
    frame,
    text="Uninstall",
    font=("Segoe UI", 10, "bold")
).pack(anchor="w")


for program in PROGRAMS:

    button = ttk.Button(
        frame,
        text=f"Uninstall {program}",
        command=lambda p=program: request_uninstall(p)
    )

    button.pack(
        fill="x",
        pady=3
    )

    buttons.append(button)
    controls.append(button)


# Status

status = tk.StringVar(
    value="Ready."
)

ttk.Label(
    frame,
    textvariable=status,
    foreground="gray",
    wraplength=400
).pack(
    pady=(12, 0)
)


# Start queue processing

root.after(
    100,
    process_queue
)


# Launch GUI
def launch_gui():
    root.mainloop()


if __name__ == "__main__":
    launch_gui()