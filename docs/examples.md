# Examples

## Print and repeat

```text
print Hello from ScriptB!
repeat 3 print Learning by repetition!
```

This is also the content of the repository's [example.bscript](../example.bscript), which can be run with:

```powershell
.\scriptb.exe .\example.bscript
```

## Wait

```text
print Starting
wait 1
print One second later
```

`wait` accepts an integer number of seconds.

## Try the prompt

Start `scriptb.exe` without a script path, then enter:

```text
print hello
repeat 2 print again
```

The repository's `test.bscript` is a broader command exercise, not a no-side-effects beginner example. Inspect it before running because it can perform file and package operations.

## GUI

```text
gui create window ScriptB Window
gui create text hello
gui pos text1 50% 50%
gui run
```

Supported element types are `text`, `button`, and `entry`. Elements receive an
automatic ID (`text1`, `button1`, or `entry1`) unless you provide an ID after
the text. Positions accept pixels or percentages.

## A larger GUI

```text
gui create window My Application
gui window size 800x600
gui window center
gui create text Welcome #title
gui style #title fontsize 28
gui pos #title 50% 15%
gui create entry Enter your name #name
gui pos #name 50% 35% 240 32
gui create checkbox Subscribe #subscribe
gui pos #subscribe 50% 50%
gui create dropdown Small|Medium|Large #size
gui pos #size 50% 60%
gui create button Continue #continue
gui pos #continue 50% 75%
gui bind #continue click print Continue clicked
gui run
```

Available element types include `text`, `button`, `entry`, `textbox`,
`checkbox`, `radio`, `dropdown`, `slider`, `progress`, `frame`, `canvas`,
`list`, and `separator`.

Other commands:

```text
gui get #name
gui set #name Ada
gui size #name 300 40
gui style #name bg white
gui hide #name
gui show #name
gui remove #name
gui dialog openfile
gui dialog folder
gui dialog color
gui dialog question Continue?
## More language commands

```text
setvar score 10
increment score
mul score 3
print !getvar score!
calc 2 + 3 * 4
random 1 10
upper hello world
len hello world
if 5 > 3 print Five is larger
date %Y-%m-%d
wait 1
writefile notes.txt Hello from ScriptB
readfile notes.txt
```
gui window title Updated Title
gui window alpha 0.95
```

## Runnable example folder

The [examples folder](../examples/) contains 22 numbered `.sb` programs,
covering variables, math, text, conditions, files, GUI controls, events,
canvas drawing, dialogs, and IoT commands.

For more involved programs, try the [number guessing challenge](../examples/18-number-guess.sb),
[URL-to-beeps encoder](../examples/19-url-beeps.sb), or
[three-door text adventure](../examples/20-text-adventure.sb). The URL example
encodes the entered URL itself, not the webpage, and runs on Windows.

The [platformer](../examples/21-platformer.sb) demonstrates the built-in GUI
game. [IoT fetch](../examples/22-iot-fetch.sb) demonstrates GET and JSON POST
requests limited to relative paths on the configured `IOT_API`.

The [beep music example](../examples/23-beepmusic.sb) accepts an HTTPS audio
or YouTube URL and approximates its strongest pitch as short Windows beeps.
It requires `yt-dlp` and FFmpeg; setup is described in the root README.

Use `runfile <path.sb>` to execute another ScriptB file. Relative paths resolve
from the current script's directory, which makes the helper example work when
run from the repository root:

```powershell
python source\main.py examples\24-runfile-main.sb
```

Built-in commands such as GUI, IoT fetch, and audio commands also run inside
compiled library functions because the library function uses the same ScriptB
command interpreter. Platform-specific commands and optional dependencies
retain their normal requirements.
