# ScriptB

## Note:
When you download the studio, scriptb or installer it may say This file is not commoly downloaded (or something like that) just press allow

ScriptB is a small, Python-based command language for beginners and hobbyists who want to try short scripts and simple automation without starting with a larger programming environment.

## Try it on Windows

This repository includes a Windows executable and a runnable example:

```powershell
git clone https://github.com/Brndn-2026/scriptb.git
cd scriptb
.\scriptb.exe .\example.bscript
```

The example prints a message, then repeats another message three times. To start the interactive prompt instead, run `.\scriptb.exe` with no file argument. The packaged executable is the verified quick-start here; other platforms are not confirmed.

## A first ScriptB program

```text
print Hello from ScriptB!
repeat 3 print Learning by repetition!
```

Save these lines as a `.bscript` file and pass its path to `scriptb.exe`.

## What it can do

The interpreter supports command-line scripts and an interactive prompt; printing, repeating commands, integer waits, and simple variables; one-line conditions and loops; date/time and basic file commands; and Python module or package operations. The source also contains an IoT integration.

ScriptB is an early, compact interpreter rather than a full-featured general-purpose language. Commands are split on whitespace, so quoted arguments and paths with spaces are not handled as a conventional shell would. Control-flow commands run a single command on one line, and their expressions use Python evaluation. Commands such as `eval`, `exec`, file operations, imports, and package installation can affect the machine running the interpreter: only run scripts you trust. Only the included Windows executable has been verified here; support for other platforms is unconfirmed.

## GUI scripts

Create a Tkinter window, add text, position it, and run the GUI loop:

```text
gui create window ScriptB Window
gui create text hello
gui pos text1 50% 50%
gui run
```

Use `gui create button Save` or `gui create entry` for more controls.

The GUI API also supports text boxes, checkboxes, radio buttons, dropdowns,
sliders, progress bars, frames, canvases, lists, separators, element styling,
positions and sizes, event bindings, dialogs, and window settings.

Try the [number guessing game](examples/18-number-guess.sb), [text adventure](examples/20-text-adventure.sb), or [URL tone encoder](examples/19-url-beeps.sb). The tone encoder maps each character in a typed URL to a short beep; it does not visit the URL. It requires Windows and supports up to 256 ASCII characters.

Play the [GUI platformer](examples/21-platformer.sb) with A/D or arrow keys and Space/W/Up to jump. The [IoT fetch example](examples/22-iot-fetch.sb) shows GET and JSON POST requests to relative paths on the configured `IOT_API`.

The [beep music example](examples/23-beepmusic.sb) converts a short HTTPS audio or YouTube source into a rough sequence of Windows tones. It does not reproduce the original audio. Install `yt-dlp` with `python -m pip install -r audio-requirements.txt` and install FFmpeg separately, with `ffmpeg` available on `PATH`. Playback is limited to 15 seconds and the source download to 20 MB.

Use `runfile helpers/other-script.sb` to run another `.sb` file from a script. Relative paths are resolved from the calling script’s folder. See examples [24](examples/24-runfile-main.sb) and [25](examples/25-runfile-helper.sb).

Built-in ScriptB commands can be used inside compiled library functions too. Their normal requirements still apply (for example, GUI/audio commands need their supported platform and audio dependencies).

## Documentation and project links

- [Quick start](docs/quickstart.md)
- [Language reference](docs/reference.md)
- [Tutorial](docs/tutorial.md)
- [Examples](docs/examples.md) and the runnable [example.bscript](example.bscript)
- [Runnable ScriptB examples](examples/)
- [ScriptB website](https://brndn-2026.github.io/scriptb-website/)
- [GitHub releases](https://github.com/Brndn-2026/scriptb/releases)
- [Source repository](https://github.com/Brndn-2026/scriptb)

## Contributing

Bug reports and focused pull requests are welcome. Describe the behavior you observed, include a small `.bscript` reproduction when possible, and say how you verified a change. The repository does not currently have an automated test suite; avoid running `test.bscript` without inspecting it first, since it exercises commands that can have side effects.

## License

ScriptB is distributed under the [MIT License](LICENSE).
