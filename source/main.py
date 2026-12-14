
import sys
import os
import re
import shlex
import json
import zipfile
import ast
import math
import random
import time
import datetime
import logger
import config
import iot
import gui
import music


# -------------------------------
# ScriptB Runtime
# -------------------------------

variables = {}
libraries = {}
functions = {}
call_stack = []
script_file_stack = []

LIBRARY_FORMAT = "SCRIPTB_LIBRARY"
LIBRARY_VERSION = 1


class ScriptBError(Exception):
    pass


def current_variables():
    if call_stack:
        return call_stack[-1]["variables"]
    return variables


def get_variable(name):
    if call_stack and name in call_stack[-1]["variables"]:
        return call_stack[-1]["variables"][name]

    if name in variables:
        return variables[name]

    raise ScriptBError(f"Variable '{name}' does not exist")


def calculate(expression):
    allowed_names = {
        name: getattr(math, name)
        for name in (
            "sqrt", "pow", "sin", "cos", "tan",
            "asin", "acos", "atan", "floor", "ceil",
            "fabs", "log", "log10", "exp", "radians", "degrees",
            "pi", "e",
        )
    }

    tree = ast.parse(expression, mode="eval")

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.Name) and node.id in allowed_names:
            return allowed_names[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and isinstance(
            node.op,
            (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.FloorDiv),
        ):
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.Pow):
                return left ** right
            if isinstance(node.op, ast.Mod):
                return left % right
            return left // right
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            function = allowed_names.get(node.func.id)
            if callable(function):
                return function(*(evaluate(arg) for arg in node.args))
        raise ScriptBError("Invalid or unsafe math expression")

    return evaluate(tree)


# -------------------------------
# Library Compiler
# -------------------------------

def compile_library(folder):

    folder = os.path.abspath(folder)

    if not os.path.isdir(folder):
        print(f"Error: Folder '{folder}' does not exist.")
        return False

    library_name = os.path.basename(folder.rstrip(os.sep))

    compiled_functions = {}

    source_files = []

    for root, dirs, files in os.walk(folder):
        dirs.sort()

        for filename in sorted(files):
            if filename.endswith(".sb"):
                source_files.append(
                    os.path.join(root, filename)
                )

    if not source_files:
        print("Error: No .sb files found.")
        return False

    try:
        for filepath in source_files:

            with open(filepath, "r", encoding="utf-8") as file:
                lines = file.readlines()

            current_function = None
            function_args = []
            function_code = []

            for line_number, line in enumerate(lines, start=1):

                line = line.strip()

                if not line or line.startswith("#"):
                    continue

                parts = shlex.split(line)
                command = parts[0].lower()

                if command == "func":

                    if current_function is not None:
                        raise ScriptBError(
                            f"Nested function at {filepath}:{line_number}"
                        )

                    if len(parts) < 2:
                        raise ScriptBError(
                            f"Invalid function at {filepath}:{line_number}"
                        )

                    current_function = parts[1]
                    function_args = parts[2:]
                    function_code = []

                elif command == "end":

                    if current_function is None:
                        raise ScriptBError(
                            f"Unexpected end at {filepath}:{line_number}"
                        )

                    if len(set(function_args)) != len(function_args):
                        raise ScriptBError(
                            f"Duplicate argument in {current_function}"
                        )

                    function_key = (
                        f"{library_name}.{current_function}"
                    )

                    if function_key in compiled_functions:
                        raise ScriptBError(
                            f"Duplicate function: {function_key}"
                        )

                    compiled_functions[function_key] = {
                        "args": function_args,
                        "code": function_code
                    }

                    current_function = None
                    function_args = []
                    function_code = []

                elif current_function is not None:
                    function_code.append(line)

                else:
                    raise ScriptBError(
                        f"Code outside function at {filepath}:{line_number}"
                    )

            if current_function is not None:
                raise ScriptBError(
                    f"Function '{current_function}' is missing 'end'"
                )

        if not compiled_functions:
            raise ScriptBError("No functions were defined.")

        # Create compiled library
        output_file = os.path.join(
            os.getcwd(),
            library_name + ".sblib"
        )

        manifest = {
            "format": LIBRARY_FORMAT,
            "version": LIBRARY_VERSION,
            "name": library_name,
            "functions": compiled_functions
        }

        with zipfile.ZipFile(
            output_file,
            "w",
            compression=zipfile.ZIP_DEFLATED
        ) as archive:

            archive.writestr(
                "manifest.json",
                json.dumps(manifest, indent=4)
            )

        print("--------------------------------")
        print("ScriptB Library Compiler")
        print("--------------------------------")
        print(f"Library: {library_name}")
        print(f"Functions: {len(compiled_functions)}")
        print(f"Output: {output_file}")
        print("Compilation successful!")
        print("--------------------------------")

        return True

    except Exception as e:
        print(f"Library compilation failed: {e}")
        return False


# -------------------------------
# Library Importer
# -------------------------------

def load_library(filepath):

    if not filepath.endswith(".sblib"):
        filepath += ".sblib"

    if not os.path.isfile(filepath):
        # Also check the libraries directory
        alternative = os.path.join(
            "libraries",
            os.path.basename(filepath)
        )

        if os.path.isfile(alternative):
            filepath = alternative
        else:
            logger.log(f"Library '{filepath}' not found.")
            return False

    try:
        with zipfile.ZipFile(filepath, "r") as archive:

            if "manifest.json" not in archive.namelist():
                raise ScriptBError("Invalid library: Missing manifest.")

            manifest = json.loads(
                archive.read("manifest.json").decode("utf-8")
            )

        if manifest.get("format") != LIBRARY_FORMAT:
            raise ScriptBError("Invalid library format.")

        if manifest.get("version") != LIBRARY_VERSION:
            raise ScriptBError("Unsupported library version.")

        library_name = manifest["name"]
        library_functions = manifest["functions"]

        for name, function in library_functions.items():

            if not name.startswith(library_name + "."):
                raise ScriptBError(
                    f"Invalid function namespace: {name}"
                )

            if not isinstance(function.get("args"), list):
                raise ScriptBError(f"Invalid arguments: {name}")

            if not isinstance(function.get("code"), list):
                raise ScriptBError(f"Invalid code: {name}")

        # Only register after validating the complete manifest
        functions.update(library_functions)
        libraries[library_name] = filepath

        logger.log(
            f"Library '{library_name}' imported successfully."
        )

        return True

    except Exception as e:
        logger.log(f"Library import failed: {e}")
        return False


# -------------------------------
# Function Executor
# -------------------------------

def call_function(function_name, supplied_args):

    if function_name not in functions:
        raise ScriptBError(
            f"Function '{function_name}' does not exist."
        )

    function = functions[function_name]

    required_args = function["args"]

    if len(supplied_args) != len(required_args):
        raise ScriptBError(
            f"{function_name} requires {len(required_args)} "
            f"arguments, got {len(supplied_args)}."
        )

    local_variables = dict(zip(required_args, supplied_args))

    frame = {
        "variables": local_variables,
        "returned": False,
        "value": None
    }

    call_stack.append(frame)

    try:

        for code_line in function["code"]:

            if frame["returned"]:
                break

            result = runcommand(code_line)

            if result is False:
                raise ScriptBError(
                    f"Error inside function '{function_name}'."
                )

        return frame["value"]

    finally:
        call_stack.pop()


# -------------------------------
# Command Interpreter
# -------------------------------

def runcommand(command_line, line_number=None):

    command_line = command_line.strip()

    if not command_line:
        return True

    suffix = (
        f" (line {line_number})"
        if line_number is not None else ""
    )

    try:

        # Evaluate !commands!
        pattern = r"!([^!]+)!"

        def evaluate(match):

            result = runcommand(match.group(1))

            if result is False or result is None or result is True:
                raise ScriptBError(
                    "Command substitution failed."
                )

            return str(result)

        command_line = re.sub(
            pattern,
            evaluate,
            command_line
        )

        parts = shlex.split(command_line)

        if not parts:
            return True

        command = parts[0].lower()
        args = parts[1:]

        # EXIT
        if command == "exit":
            logger.log(f"Exiting program{suffix}")
            sys.exit(0)

        # PRINT
        elif command == "print":

            if not args:
                raise ScriptBError("print requires a message.")

            message = " ".join(args)
            logger.log(message)
            return message

                # REVERSE
        elif command == "reverse":


            message = " ".join(args)
            result = message[::-1]

            logger.log(result)
            return result

        # HELP
        elif command == "help":

            logger.log("ScriptB Commands")
            logger.log("Core:")
            logger.log("  print <message>")
            logger.log("  setvar <name> <value>")
            logger.log("  getvar <name>")
            logger.log("  increment <name> [amount]")
            logger.log("  decrement <name> [amount]")
            logger.log("  add|sub|mul|div <name> <number>")
            logger.log("  random <minimum> <maximum>")
            logger.log("  calc <safe math expression>")
            logger.log("  len|upper|lower|title <text>")
            logger.log("  substr <text> <start> [length]")
            logger.log("  replace <text> <find> <with>")
            logger.log("  contains|startswith|endswith <text> <part>")
            logger.log("  concat <text> <text>...")
            logger.log("  if <left> <==|!=|>|>=|<|<=|contains> <right> <command>")
            logger.log("  import <library>")
            logger.log("  call <library.function> <args>")
            logger.log("  repeat <count> <command[/command]>")
            logger.log("  wait <seconds>")
            logger.log("  date [format]")
            logger.log("  time")
            logger.log("  datetime")
            logger.log("  readfile <path>")
            logger.log("  runfile <path.sb> (runs another ScriptB file)")
            logger.log("  writefile <path> <text>")
            logger.log("  appendfile <path> <text>")
            logger.log("  listdir [path]")
            logger.log("  fileexists <path>")
            logger.log("  mkdir <path>")
            logger.log("  removefile <path>")
            logger.log("  input <prompt>")
            logger.log("  inputvar <name> <prompt>")
            logger.log("  beep [frequency] [duration]")
            logger.log("  beeptext <text> (Windows, max 256 ASCII characters)")
            logger.log("  beepmusic <https-url> (Windows; converts short audio into tone notes)")
            logger.log("  connectiot <key> | senddataiot <data> | getdataiot <name>")
            logger.log("  fetchiot get <relative-api-path>")
            logger.log("  fetchiot post <relative-api-path> [JSON body]")
            logger.log("    Fetch routes are limited to the configured IOT_API.")
            logger.log("  deletelogs")
            logger.log("  help | guihelp | acchelp")
            logger.log("")
            logger.log("GUI setup:")
            logger.log("  gui create window [title]")
            logger.log("  gui create <type> [text] [#id]")
            logger.log("  GUI types: text, button, entry, textbox, checkbox, radio")
            logger.log("  dropdown, slider, progress, frame, canvas, list, separator")
            logger.log("  gui run | gui close")
            logger.log("  gui platformer (play the built-in platform game)")
            logger.log("")
            logger.log("GUI layout:")
            logger.log("  gui pos <id> <x> <y> [width height]")
            logger.log("  gui move <id> <x> <y>")
            logger.log("  gui size <id> <width> <height>")
            logger.log("  gui hide <id> | gui show <id>")
            logger.log("  gui remove <id> | gui clear <id>")
            logger.log("")
            logger.log("GUI content:")
            logger.log("  gui settext <id> <text>")
            logger.log("  gui append <id> <text>")
            logger.log("  gui get <id>")
            logger.log("  gui set <id> <value>")
            logger.log("  gui list")
            logger.log("")
            logger.log("GUI appearance:")
            logger.log("  gui style <id> <foreground|background|font|fontsize|padding|anchor|cursor> <value>")
            logger.log("  gui background <color>")
            logger.log("  gui enable <id> | gui disable <id>")
            logger.log("  gui focus <id>")
            logger.log("  gui cursor <id> <cursor>")
            logger.log("")
            logger.log("GUI window:")
            logger.log("  gui window title <text>")
            logger.log("  gui window size|geometry <800x600>")
            logger.log("  gui window center|resize <true|false> <true|false>")
            logger.log("  gui window alpha <0.0-1.0> | topmost <true|false>")
            logger.log("  gui window fullscreen <true|false> | minimize | maximize | restore")
            logger.log("")
            logger.log("GUI events and dialogs:")
            logger.log("  gui bind <id> <click|right|enter|leave|key|return|change> <ScriptB command>")
            logger.log("  gui dialog <openfile|savefile|folder|color|message|question> [text]")
            logger.log("  gui clipboard get|set|clear [text]")
            logger.log("  gui canvas <id> <line|rectangle|oval|text|delete> ...")
            logger.log("")
            logger.log("GUI utilities:")
            logger.log("  gui refresh | gui wait <seconds>")
            logger.log("  exit")

        elif command == "guihelp":
            runcommand("help")

        # ACCOUNT HELP
        elif command == "acchelp":

            logger.log("--------------------------------")
            logger.log(f"Github Repository: {config.GITHUB_REPO}")
            logger.log(f"Website: {config.WEBSITE}")
            logger.log(f"IoT Website: {config.IOT_WEBSITE}")
            logger.log("--------------------------------")

        # SET VARIABLE
        elif command == "setvar":

            if len(args) < 2:
                raise ScriptBError(
                    "setvar requires a name and value."
                )

            name = args[0]
            value = " ".join(args[1:])

            current_variables()[name] = value

            logger.log(
                f"Variable '{name}' set to '{value}'{suffix}"
            )

            return value

        # GET VARIABLE
        elif command == "getvar":

            if not args:
                raise ScriptBError(
                    "getvar requires a variable name."
                )

            return get_variable(args[0])

        # IMPORT LIBRARY
        elif command == "import":

            if not args:
                raise ScriptBError(
                    "import requires a library name."
                )

            return load_library(args[0])

        # CALL LIBRARY FUNCTION
        elif command == "call":

            if not args:
                raise ScriptBError(
                    "call requires a function name."
                )

            return call_function(
                args[0],
                args[1:]
            )

        # RETURN
        elif command == "return":

            if not call_stack:
                raise ScriptBError(
                    "return can only be used inside a function."
                )

            frame = call_stack[-1]

            frame["value"] = " ".join(args)
            frame["returned"] = True

            return frame["value"]

        # DELETE LOGS
        elif command == "deletelogs":

            with open("log.txt", "w", encoding="utf-8") as log:
                log.write("")

            return True
        elif command == "runfile":
            if len(args) != 1:
                raise ScriptBError("runfile requires one .sb file path.")
            if not args[0].lower().endswith(".sb"):
                raise ScriptBError("runfile only runs files ending in .sb.")
            return run_custom_file(args[0])
        elif command in ("increment", "decrement", "add", "sub", "mul", "div"):
            if not args:
                raise ScriptBError(f"{command} requires a variable name.")

            name = args[0]
            amount = float(args[1]) if len(args) >= 2 else 1
            try:
                current = float(get_variable(name))
            except (TypeError, ValueError):
                raise ScriptBError(f"Variable '{name}' is not numeric.")

            if command in ("increment", "add"):
                result = current + amount
            elif command in ("decrement", "sub"):
                result = current - amount
            elif command == "mul":
                result = current * amount
            else:
                if amount == 0:
                    raise ScriptBError("Cannot divide by zero.")
                result = current / amount

            result_text = str(int(result)) if result.is_integer() else str(result)
            current_variables()[name] = result_text
            return result_text
        elif command == "calc":
            if not args:
                raise ScriptBError("calc requires a math expression.")
            result = calculate(" ".join(args))
            result_text = str(int(result)) if isinstance(result, float) and result.is_integer() else str(result)
            return result_text
        elif command == "random":
            minimum = int(args[0]) if args else 0
            maximum = int(args[1]) if len(args) >= 2 else 100
            if minimum > maximum:
                raise ScriptBError("Random minimum cannot be greater than maximum.")
            return str(random.randint(minimum, maximum))
        elif command == "len":
            return str(len(" ".join(args)))
        elif command in ("upper", "lower", "title"):
            value = " ".join(args)
            if command == "upper":
                return value.upper()
            if command == "lower":
                return value.lower()
            return value.title()
        elif command == "substr":
            if len(args) < 2:
                raise ScriptBError("substr requires text and a start position.")
            value = args[0]
            start = int(args[1])
            length = int(args[2]) if len(args) >= 3 else None
            return value[start:] if length is None else value[start:start + length]
        elif command == "replace":
            if len(args) < 3:
                raise ScriptBError("replace requires text, find text, and replacement text.")
            return args[0].replace(args[1], " ".join(args[2:]))
        elif command in ("contains", "startswith", "endswith"):
            if len(args) < 2:
                raise ScriptBError(f"{command} requires text and a comparison part.")
            value = " ".join(args[:-1])
            part = args[-1]
            if command == "contains":
                return str(part in value).lower()
            if command == "startswith":
                return str(value.startswith(part)).lower()
            return str(value.endswith(part)).lower()
        elif command == "concat":
            return "".join(args)
        elif command == "if":
            if len(args) < 4:
                raise ScriptBError("if requires left, operator, right, and a command.")

            left = args[0]
            operator = args[1].lower()
            right = args[2]
            nested_command = " ".join(args[3:])

            try:
                left_number = float(left)
                right_number = float(right)
            except ValueError:
                left_number = right_number = None

            if operator == "==":
                matched = left == right
            elif operator == "!=":
                matched = left != right
            elif operator == "contains":
                matched = right in left
            elif left_number is not None and right_number is not None:
                if operator == ">":
                    matched = left_number > right_number
                elif operator == ">=":
                    matched = left_number >= right_number
                elif operator == "<":
                    matched = left_number < right_number
                elif operator == "<=":
                    matched = left_number <= right_number
                else:
                    raise ScriptBError(f"Unknown comparison operator '{operator}'.")
            else:
                raise ScriptBError(f"Comparison operator '{operator}' requires numeric values.")

            return runcommand(nested_command, line_number) if matched else True
        elif command == "wait":
            if len(args) != 1:
                raise ScriptBError("wait requires a number of seconds.")
            seconds = float(args[0])
            if seconds < 0:
                raise ScriptBError("Wait time cannot be negative.")
            time.sleep(seconds)
            return True
        elif command == "date":
            date_format = " ".join(args) if args else "%Y-%m-%d"
            return datetime.datetime.now().strftime(date_format)
        elif command == "time":
            return datetime.datetime.now().strftime("%H:%M:%S")
        elif command == "datetime":
            return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        elif command in ("readfile", "writefile", "appendfile"):
            if len(args) < 1:
                raise ScriptBError(f"{command} requires a file path.")
            filepath = args[0]
            if command == "readfile":
                with open(filepath, "r", encoding="utf-8") as file:
                    return file.read()
            if len(args) < 2:
                raise ScriptBError(f"{command} requires text.")
            mode = "w" if command == "writefile" else "a"
            with open(filepath, mode, encoding="utf-8") as file:
                file.write(" ".join(args[1:]))
            return True
        elif command == "listdir":
            directory = args[0] if args else "."
            return os.linesep.join(sorted(os.listdir(directory)))
        elif command == "fileexists":
            if not args:
                raise ScriptBError("fileexists requires a path.")
            return str(os.path.exists(args[0])).lower()
        elif command == "mkdir":
            if not args:
                raise ScriptBError("mkdir requires a path.")
            os.makedirs(args[0], exist_ok=True)
            return True
        elif command == "removefile":
            if not args:
                raise ScriptBError("removefile requires a path.")
            if os.path.isdir(args[0]):
                raise ScriptBError("removefile cannot remove directories.")
            os.remove(args[0])
            return True
        elif command == "input":
            return input(" ".join(args) + " ")
        elif command == "inputvar":
            if len(args) < 2:
                raise ScriptBError("inputvar requires a variable name and prompt.")
            name = args[0]
            value = input(" ".join(args[1:]) + " ")
            current_variables()[name] = value
            return value
        elif command == "beep":
            frequency = int(args[0]) if args else 800
            duration = int(args[1]) if len(args) >= 2 else 200
            if os.name == "nt":
                import winsound
                winsound.Beep(frequency, duration)
            return True
        elif command == "beeptext":
            if os.name != "nt":
                raise ScriptBError("beeptext is currently supported on Windows only.")
            if not args:
                raise ScriptBError("beeptext requires text to encode.")

            value = " ".join(args)
            if len(value) > 256:
                raise ScriptBError("beeptext is limited to 256 characters.")
            if not value.isascii():
                raise ScriptBError("beeptext currently supports ASCII text only.")

            import winsound
            for character in value:
                frequency = 500 + (ord(character) * 15)
                winsound.Beep(frequency, 45)
                time.sleep(0.015)
            return True
        elif command == "beepmusic":
            if len(args) != 1:
                raise ScriptBError("beepmusic requires one HTTPS audio or YouTube URL.")
            return music.play_url(args[0])
        elif command == "repeat":
                if len(args) >= 2 and args[0].isdigit():
                    repeat_count = int(args[0])
                    repeat_command = " ".join(args[1:])
                    repeat_steps = [step.strip() for step in repeat_command.split("/") if step.strip()]
                    for _ in range(repeat_count):
                        for step in repeat_steps:
                            runcommand(step, line_number)
        elif command == "connectiot":
            if len(args) >= 1 and args[0].isdigit():
                iot.connect(args[0])
            else:
                raise ScriptBError(
                    "Error: not a number"
                )
        elif command == "senddataiot":
            if len(args) >= 1:
                iot.senddata(args[0])
            else:
                raise ScriptBError(
                    "Error: invalid data"
                )
        elif command == "getdataiot":
            if len(args) >= 1:
                iot.getdata(args[0])
        elif command == "fetchiot":
            if len(args) < 2:
                raise ScriptBError(
                    "Usage: fetchiot get <relative-api-path> | "
                    "fetchiot post <relative-api-path> [JSON body]"
                )

            method = args[0].lower()
            endpoint = args[1]
            payload = None

            if method == "post" and len(args) >= 3:
                try:
                    payload = json.loads(" ".join(args[2:]))
                except json.JSONDecodeError as error:
                    raise ScriptBError(f"Invalid JSON request body: {error}")
            elif method not in ("get", "post"):
                raise ScriptBError("fetchiot supports only get and post.")

            return iot.fetch(method, endpoint, payload)
        elif command == "gui":
            if not args:
                raise ScriptBError(
                    "gui requires a subcommand."
                )

            gui_command = args[0].lower()
            gui_args = args[1:]

            if gui_command == "create":
                return gui.create(gui_args)
            if gui_command == "pos":
                return gui.position(gui_args)
            if gui_command == "settext":
                return gui.set_text(gui_args)
            if gui_command == "run":
                return gui.run(gui_args)
            if gui_command == "platformer":
                return gui.platformer(gui_args)
            if gui_command == "close":
                return gui.close(gui_args)
            if gui_command == "get":
                return gui.get_value(gui_args)
            if gui_command == "set":
                return gui.set_value(gui_args)
            if gui_command == "size":
                return gui.size(gui_args)
            if gui_command == "style":
                return gui.style(gui_args)
            if gui_command == "window":
                return gui.window(gui_args)
            if gui_command == "hide":
                return gui.hide(gui_args)
            if gui_command == "show":
                return gui.show(gui_args)
            if gui_command == "remove":
                return gui.remove(gui_args)
            if gui_command == "bind":
                return gui.bind(gui_args)
            if gui_command == "dialog":
                return gui.dialog(gui_args)
            if gui_command == "enable":
                return gui.enable(gui_args)
            if gui_command == "disable":
                return gui.disable(gui_args)
            if gui_command == "append":
                return gui.append(gui_args)
            if gui_command == "clear":
                return gui.clear(gui_args)
            if gui_command == "focus":
                return gui.focus(gui_args)
            if gui_command == "cursor":
                return gui.element_cursor(gui_args)
            if gui_command == "background":
                return gui.background(gui_args)
            if gui_command == "list":
                return gui.list_elements(gui_args)
            if gui_command == "refresh":
                return gui.refresh(gui_args)
            if gui_command == "wait":
                return gui.wait(gui_args)
            if gui_command == "clipboard":
                return gui.clipboard(gui_args)
            if gui_command == "canvas":
                return gui.canvas(gui_args)
            if gui_command == "move":
                return gui.position(gui_args)

            raise ScriptBError(
                f"Unknown GUI subcommand '{gui_command}'."
            )

        else:
            raise ScriptBError(
                f"Unknown command '{command}'{suffix}"
            )

        return True

    except Exception as e:

        logger.log(
            f"Error executing command{suffix}: {e}"
        )

        return False


# -------------------------------
# REPL
# -------------------------------

def repl_mode():

    global isinrepl

    isinrepl = True

    print("ScriptB REPL.")
    print("Type 'help' for commands.")
    print("Type 'exit' to quit.")

    while True:

        try:
            line = input(">>> ")
            runcommand(line)

        except EOFError:
            print("\nExiting REPL.")
            break

        except KeyboardInterrupt:
            print("\nExiting REPL.")
            break


# -------------------------------
# Script File Runner
# -------------------------------

def run_custom_file(filepath):
    if len(script_file_stack) >= 32:
        logger.log("Error: Maximum nested runfile depth (32) reached.")
        return False

    if not os.path.isabs(filepath):
        base_directory = (
            os.path.dirname(script_file_stack[-1])
            if script_file_stack
            else os.getcwd()
        )
        filepath = os.path.join(base_directory, filepath)
    filepath = os.path.abspath(filepath)

    if not os.path.isfile(filepath):
        logger.log(f"Error: File '{filepath}' not found.")
        return False

    script_file_stack.append(filepath)
    try:
        with open(filepath, "r", encoding="utf-8") as file:
            for line_num, line in enumerate(file, start=1):
                result = runcommand(line, line_num)
                if result is False:
                    logger.log(f"Execution stopped at line {line_num}")
                    return False
        return True
    except (OSError, UnicodeError) as error:
        logger.log(f"Error reading file '{filepath}': {error}")
        return False
    finally:
        script_file_stack.pop()


# -------------------------------
# Main
# -------------------------------

def main():

    # sb createlib <foldername>
    if len(sys.argv) == 3 and sys.argv[1].lower() == "createlib":

        compile_library(sys.argv[2])
        return

    # Script debug mode
    if len(sys.argv) == 3 and sys.argv[2] == "debug":

        print("DEBUG")

        try:
            run_custom_file(sys.argv[1])

        except Exception as e:
            print(f"Error: {e}")
            input("Press Enter to exit...")

        return

    # REPL
    if len(sys.argv) != 2:
        repl_mode()
        return

    # Run ScriptB source
    if not sys.argv[1].endswith(".sb"):
        print("Error: ScriptB source files must end in .sb")
        return

    run_custom_file(sys.argv[1])


if __name__ == "__main__":
    main()
