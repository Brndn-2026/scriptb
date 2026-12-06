import sys
import time
import tkinter as tk
from tkinter import ttk, filedialog, colorchooser


root = None
elements = {}
next_element_id = 1


def _refresh():
    if root is not None:
        try:
            root.update()
        except tk.TclError:
            pass


def _number(value, relative_size):
    value = str(value).strip()
    if value.endswith("%"):
        return int((float(value[:-1]) / 100.0) * relative_size)
    return int(value)


def _split_value_and_id(args, default_type):
    element_id = None
    value = " ".join(args[1:])

    if len(args) >= 3:
        if args[-1].startswith("#"):
            element_id = args[-1][1:]
            value = " ".join(args[1:-1])
        elif args[-1].startswith("id:"):
            element_id = args[-1][3:]
            value = " ".join(args[1:-1])

    if not element_id:
        global next_element_id
        element_id = f"{default_type}{next_element_id}"
        next_element_id += 1

    return element_id, value


def _run_script(command):
    if not command:
        return

    main_module = sys.modules.get("main")
    runner = getattr(main_module, "runcommand", None)
    if not callable(runner):
        main_module = sys.modules.get("__main__")
        runner = getattr(main_module, "runcommand", None)

    if not callable(runner):
        raise RuntimeError("Could not find the ScriptB command runner for this GUI event.")

    runner(command)


def create(args):
    global root

    if not args:
        raise ValueError("gui create requires a window or element type.")

    element_type = args[0].lower()

    if element_type in ("window", "win"):
        if root is not None:
            raise ValueError("A GUI window already exists.")

        root = tk.Tk()
        root.title(" ".join(args[1:]) if len(args) > 1 else "ScriptB")
        root.geometry("640x480")
        root.configure(bg="#f4f6f8")
        _refresh()
        return "window"

    if root is None:
        root = tk.Tk()
        root.title("ScriptB")
        root.geometry("640x480")

    element_id, value = _split_value_and_id(args, element_type)

    if element_id in elements:
        raise ValueError(f"GUI element '{element_id}' already exists.")

    if element_type == "text":
        element = ttk.Label(root, text=value)
        element.place(relx=0.5, rely=0.5, anchor="center")
    elif element_type == "button":
        element = ttk.Button(root, text=value)
        element.place(relx=0.5, rely=0.5, anchor="center")
    elif element_type == "entry":
        element = ttk.Entry(root)
        element.place(relx=0.5, rely=0.5, anchor="center")
    elif element_type in ("textbox", "textarea", "multiline"):
        element = tk.Text(root, width=40, height=10)
        element.place(relx=0.5, rely=0.5, anchor="center")
        if value:
            element.insert("1.0", value)
    elif element_type in ("checkbox", "check"):
        element = tk.BooleanVar(root, value=False)
        widget = ttk.Checkbutton(root, text=value, variable=element)
        widget.place(relx=0.5, rely=0.5, anchor="center")
        element = {"variable": element, "widget": widget}
        widget = element["widget"]
    elif element_type in ("radio", "radiobutton"):
        element = tk.StringVar(root, value=value)
        widget = ttk.Radiobutton(root, text=value, variable=element, value=value)
        widget.place(relx=0.5, rely=0.5, anchor="center")
        element = {"variable": element, "widget": widget}
        widget = element["widget"]
    elif element_type in ("dropdown", "select", "combobox"):
        choices = [item.strip() for item in value.split("|")]
        element = ttk.Combobox(root, values=choices, state="readonly")
        if choices:
            element.set(choices[0])
        element.place(relx=0.5, rely=0.5, anchor="center")
    elif element_type in ("slider", "scale"):
        element = ttk.Scale(root, from_=0, to=100, orient="horizontal")
        element.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.4)
    elif element_type in ("progress", "progressbar"):
        element = ttk.Progressbar(root, length=240, maximum=100)
        element.place(relx=0.5, rely=0.5, anchor="center")
    elif element_type in ("frame", "panel"):
        element = ttk.Frame(root, relief="groove")
        element.place(relx=0.5, rely=0.5, anchor="center", width=240, height=160)
    elif element_type == "canvas":
        element = tk.Canvas(root, width=320, height=240, bg="white")
        element.place(relx=0.5, rely=0.5, anchor="center")
    elif element_type in ("list", "listbox"):
        items = [item.strip() for item in value.split("|")]
        element = tk.Listbox(root)
        for item in items:
            element.insert("end", item)
        element.place(relx=0.5, rely=0.5, anchor="center")
    elif element_type == "separator":
        element = ttk.Separator(root, orient="horizontal")
        element.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.8)
    else:
        raise ValueError(f"Unknown GUI element type '{element_type}'.")

    if element_type in ("checkbox", "check", "radio", "radiobutton"):
        widget = element["widget"]
    else:
        widget = element

    elements[element_id] = {
        "element": widget,
        "type": element_type,
        "text": value,
        "value": element if element_type in ("checkbox", "check", "radio", "radiobutton") else None,
    }
    _refresh()
    return element_id


def position(args):
    if root is None:
        raise ValueError("Create a GUI window first.")
    if len(args) < 3:
        raise ValueError("gui pos requires an element id and x and y positions.")

    element_id = args[0]
    record = elements.get(element_id)

    if record is None:
        record = next(
            (
                item for item in elements.values()
                if item["text"].lower() == element_id.lower()
                and item["type"] == args[0].lower()
            ),
            None,
        )

    if record is None:
        matches = [
            (key, item) for key, item in elements.items()
            if item["text"].lower() == args[0].lower()
        ]
        if len(matches) == 1:
            element_id, record = matches[0]

    if record is None:
        raise ValueError(f"GUI element '{element_id}' does not exist.")

    x_value = args[1]
    y_value = args[2]
    element = record["element"]
    options = {
        "x": _number(x_value, root.winfo_width()),
        "y": _number(y_value, root.winfo_height()),
    }
    if len(args) >= 5:
        options["width"] = _number(args[3], root.winfo_width())
        options["height"] = _number(args[4], root.winfo_height())

    element.place(**options)
    _refresh()
    return element_id


def set_text(args):
    if len(args) < 2:
        raise ValueError("gui settext requires an element id and text.")

    element_id = args[0]
    record = elements.get(element_id)
    if record is None:
        raise ValueError(f"GUI element '{element_id}' does not exist.")

    value = " ".join(args[1:])
    element = record["element"]

    if record["type"] in ("textbox", "textarea", "multiline"):
        element.delete("1.0", "end")
        element.insert("1.0", value)
    elif record["type"] in ("entry",):
        element.delete(0, "end")
        element.insert(0, value)
    elif record["type"] in ("dropdown", "select", "combobox"):
        element.set(value)
    elif hasattr(element, "configure"):
        element.configure(text=value)

    record["text"] = value
    _refresh()
    return value


def get_value(args):
    if len(args) != 1:
        raise ValueError("gui get requires one element id.")

    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")

    element_type = record["type"]
    element = record["element"]

    if element_type in ("checkbox", "check"):
        return str(record["value"]["variable"].get()).lower()
    if element_type in ("radio", "radiobutton"):
        return record["value"]["variable"].get()
    if element_type in ("textbox", "textarea", "multiline"):
        return element.get("1.0", "end-1c")
    if element_type in ("entry", "dropdown", "select", "combobox", "slider", "scale"):
        if element_type in ("slider", "scale"):
            return str(round(float(element.get())))
        if hasattr(element, "get"):
            return element.get()
    if element_type in ("list", "listbox"):
        selected = element.curselection()
        return element.get(selected[0]) if selected else ""

    return record["text"]


def size(args):
    if len(args) != 3:
        raise ValueError("gui size requires an element id, width, and height.")

    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")

    record["element"].configure(
        width=_number(args[1], root.winfo_width()),
        height=_number(args[2], root.winfo_height()),
    )
    _refresh()
    return True


def style(args):
    if len(args) < 3:
        raise ValueError("gui style requires an element id, property, and value.")

    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")

    element = record["element"]
    property_name = args[1].lower()
    value = " ".join(args[2:])
    options = {}

    if property_name in ("fg", "foreground", "color"):
        options["foreground"] = value
    elif property_name in ("bg", "background"):
        options["background"] = value
    elif property_name == "font":
        options["font"] = value
    elif property_name == "fontsize":
        options["font"] = ("Segoe UI", int(value))
    elif property_name == "padding":
        options["padding"] = int(value)
    elif property_name == "anchor":
        element.configure(anchor=value)
    elif property_name == "cursor":
        element.configure(cursor=value)
    else:
        raise ValueError(f"Unknown GUI style property '{property_name}'.")

    if options:
        element.configure(**options)
    _refresh()
    return True


def window(args):
    global root
    if root is None:
        raise ValueError("Create a GUI window first.")
    if not args:
        raise ValueError("gui window requires a subcommand.")

    command = args[0].lower()
    if command == "title" and len(args) >= 2:
        root.title(" ".join(args[1:]))
    elif command in ("size", "geometry") and len(args) == 2:
        root.geometry(args[1])
    elif command in ("widthheight", "size") and len(args) == 3:
        root.geometry(f"{args[1]}x{args[2]}")
    elif command == "resize" and len(args) == 3:
        root.resizable(args[1].lower() == "true", args[2].lower() == "true")
    elif command == "center":
        root.update_idletasks()
        width = root.winfo_width()
        height = root.winfo_height()
        x = (root.winfo_screenwidth() - width) // 2
        y = (root.winfo_screenheight() - height) // 2
        root.geometry(f"+{x}+{y}")
    elif command == "alpha" and len(args) == 2:
        root.attributes("-alpha", float(args[1]))
    elif command == "topmost" and len(args) == 2:
        root.attributes("-topmost", args[1].lower() == "true")
    elif command == "fullscreen" and len(args) == 2:
        root.attributes("-fullscreen", args[1].lower() == "true")
    elif command == "minimize":
        root.iconify()
    elif command == "maximize":
        root.state("zoomed")
    elif command == "restore":
        root.state("normal")
    elif command == "background" and len(args) == 2:
        root.configure(bg=args[1])
    elif command == "icon" and len(args) == 2:
        root.iconbitmap(args[1])
    else:
        raise ValueError(f"Unknown or invalid gui window subcommand '{command}'.")

    _refresh()
    return True


def hide(args):
    if len(args) != 1:
        raise ValueError("gui hide requires one element id.")
    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")
    record["element"].place_forget()
    return True


def show(args):
    if len(args) != 1:
        raise ValueError("gui show requires one element id.")
    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")
    record["element"].place(relx=0.5, rely=0.5, anchor="center")
    return True


def remove(args):
    if len(args) != 1:
        raise ValueError("gui remove requires one element id.")
    record = elements.pop(args[0], None)
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")
    record["element"].destroy()
    return True


def bind(args):
    if len(args) < 3:
        raise ValueError("gui bind requires an element id, event, and command.")

    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")

    event_name = args[1].lower()
    command = " ".join(args[2:])
    event_map = {
        "click": "<Button-1>",
        "left": "<Button-1>",
        "right": "<Button-3>",
        "enter": "<Enter>",
        "leave": "<Leave>",
        "key": "<Key>",
        "return": "<Return>",
        "change": "<KeyRelease>",
    }
    tkinter_event = event_map.get(event_name)
    if tkinter_event is None:
        tkinter_event = f"<{event_name}>"

    record["element"].bind(
        tkinter_event,
        lambda event, script=command: _run_script(script),
    )
    return True


def set_value(args):
    if len(args) < 2:
        raise ValueError("gui set requires an element id and value.")

    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")

    value = " ".join(args[1:])
    element_type = record["type"]
    element = record["element"]

    if element_type in ("checkbox", "check"):
        record["value"]["variable"].set(value.lower() in ("true", "1", "yes", "on"))
    elif element_type in ("radio", "radiobutton"):
        record["value"]["variable"].set(value)
    elif element_type in ("slider", "scale", "progress", "progressbar"):
        element.set(float(value))
    elif element_type in ("entry", "textbox", "textarea", "multiline", "dropdown", "select", "combobox"):
        if element_type in ("dropdown", "select", "combobox"):
            element.set(value)
        else:
            set_text([args[0], value])
    elif element_type in ("list", "listbox"):
        element.delete(0, "end")
        for item in value.split("|"):
            element.insert("end", item.strip())
    else:
        raise ValueError(f"GUI element '{args[0]}' cannot have a value.")
    return True


def enable(args, enabled=True):
    if len(args) != 1:
        raise ValueError("gui enable/disable requires one element id.")
    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")
    record["element"].configure(state="normal" if enabled else "disabled")
    return True


def disable(args):
    return enable(args, False)


def append(args):
    if len(args) < 2:
        raise ValueError("gui append requires an element id and text.")
    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")

    value = " ".join(args[1:])
    element = record["element"]
    if record["type"] in ("textbox", "textarea", "multiline"):
        element.insert("end", value)
    elif record["type"] in ("entry",):
        element.insert("end", value)
    elif record["type"] in ("list", "listbox"):
        element.insert("end", value)
    elif hasattr(element, "configure"):
        element.configure(text=f"{record['text']}{value}")
        record["text"] = f"{record['text']}{value}"
    return True


def clear(args):
    if len(args) != 1:
        raise ValueError("gui clear requires one element id.")
    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")

    element = record["element"]
    if record["type"] in ("textbox", "textarea", "multiline"):
        element.delete("1.0", "end")
    elif record["type"] in ("entry",):
        element.delete(0, "end")
    elif record["type"] in ("list", "listbox"):
        element.delete(0, "end")
    elif record["type"] in ("dropdown", "select", "combobox"):
        element.set("")
    elif record["type"] in ("checkbox", "check"):
        record["value"]["variable"].set(False)
    elif record["type"] in ("radio", "radiobutton"):
        record["value"]["variable"].set("")
    else:
        if hasattr(element, "configure"):
            element.configure(text="")
    record["text"] = ""
    return True


def focus(args):
    if len(args) != 1:
        raise ValueError("gui focus requires one element id.")
    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")
    record["element"].focus_set()
    return True


def element_cursor(args):
    if len(args) != 2:
        raise ValueError("gui cursor requires an element id and cursor name.")
    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")
    record["element"].configure(cursor=args[1])
    return True


def background(args):
    if len(args) != 1:
        raise ValueError("gui background requires a color.")
    if root is None:
        raise ValueError("Create a GUI window first.")
    root.configure(bg=args[0])
    return True


def list_elements(args):
    return ",".join(elements.keys())


def refresh(args):
    _refresh()
    return True


def wait(args):
    if len(args) != 1:
        raise ValueError("gui wait requires a number of seconds.")
    seconds = float(args[0])
    if seconds < 0:
        raise ValueError("GUI wait time cannot be negative.")
    if root is not None:
        root.update()
    time.sleep(seconds)
    if root is not None:
        root.update()
    return True


def clipboard(args):
    if not args:
        raise ValueError("gui clipboard requires get, set, or clear.")

    command = args[0].lower()
    if command == "get":
        try:
            return root.clipboard_get()
        except tk.TclError:
            return ""
    if command == "set" and len(args) >= 2:
        root.clipboard_clear()
        root.clipboard_append(" ".join(args[1:]))
        return True
    if command == "clear":
        root.clipboard_clear()
        return True
    raise ValueError("Usage: gui clipboard get|set|clear [text]")


def canvas(args):
    if len(args) < 2:
        raise ValueError("gui canvas requires an element id and drawing command.")

    record = elements.get(args[0])
    if record is None:
        raise ValueError(f"GUI element '{args[0]}' does not exist.")
    if record["type"] != "canvas":
        raise ValueError(f"GUI element '{args[0]}' is not a canvas.")

    element = record["element"]
    command = args[1].lower()

    if command == "delete":
        element.delete("all")
        return True
    if command == "line" and len(args) >= 7:
        return str(element.create_line(
            int(args[2]), int(args[3]), int(args[4]), int(args[5]),
            fill=args[6],
            width=int(args[7]) if len(args) >= 8 else 1,
        ))
    if command == "rectangle" and len(args) >= 7:
        return str(element.create_rectangle(
            int(args[2]), int(args[3]), int(args[4]), int(args[5]),
            outline=args[6],
            fill=args[7] if len(args) >= 8 else "",
        ))
    if command == "oval" and len(args) >= 7:
        return str(element.create_oval(
            int(args[2]), int(args[3]), int(args[4]), int(args[5]),
            outline=args[6],
            fill=args[7] if len(args) >= 8 else "",
        ))
    if command == "text" and len(args) >= 6:
        return str(element.create_text(
            int(args[2]), int(args[3]),
            text=" ".join(args[5:]),
            fill=args[4],
        ))

    raise ValueError(
        "Canvas usage: line x1 y1 x2 y2 color [width] | "
        "rectangle|oval x1 y1 x2 y2 outline [fill] | "
        "text x y color text"
    )


def platformer(args):
    global root

    if root is not None:
        raise ValueError("Close the current GUI before starting the platformer.")

    root = tk.Tk()
    root.title("ScriptB Platformer")
    root.resizable(False, False)

    width = 800
    height = 500
    canvas_widget = tk.Canvas(
        root,
        width=width,
        height=height,
        bg="#91d8ff",
        highlightthickness=0,
    )
    canvas_widget.pack()
    canvas_widget.create_text(
        width // 2,
        18,
        text="Move: A/D or arrows    Jump: W, Up, or Space    Reach the flag!",
        fill="#17324d",
        font=("Segoe UI", 12, "bold"),
    )

    platforms = [
        (0, 460, 160, 500),
        (220, 390, 350, 410),
        (410, 320, 540, 340),
        (590, 250, 720, 270),
        (735, 400, 800, 500),
    ]
    for x1, y1, x2, y2 in platforms:
        canvas_widget.create_rectangle(
            x1, y1, x2, y2,
            fill="#547d36",
            outline="#355321",
            width=2,
        )

    coins = [
        {"x": 285, "y": 365, "collected": False},
        {"x": 475, "y": 295, "collected": False},
        {"x": 650, "y": 225, "collected": False},
    ]
    for coin in coins:
        coin["item"] = canvas_widget.create_oval(
            coin["x"] - 9, coin["y"] - 9,
            coin["x"] + 9, coin["y"] + 9,
            fill="#ffd43b",
            outline="#d28b00",
            width=2,
        )

    canvas_widget.create_rectangle(
        765, 340, 771, 400, fill="#49351f", outline=""
    )
    canvas_widget.create_polygon(
        771, 340, 798, 350, 771, 362,
        fill="#e84b3c",
        outline="",
    )

    player = {
        "x": 30.0,
        "y": 420.0,
        "vx": 0.0,
        "vy": 0.0,
        "grounded": False,
    }
    player_item = canvas_widget.create_rectangle(
        30, 420, 54, 450,
        fill="#3155c6",
        outline="#182d73",
        width=2,
    )
    score = 0
    keys = set()
    running = True
    status_item = canvas_widget.create_text(
        15,
        42,
        anchor="nw",
        text="Coins: 0/3",
        fill="#17324d",
        font=("Segoe UI", 12, "bold"),
    )
    message_item = None

    def key_down(event):
        nonlocal keys
        key = event.keysym.lower()
        keys.add(key)
        if key in ("space", "up", "w") and player["grounded"] and running:
            player["vy"] = -13
            player["grounded"] = False

    def key_up(event):
        keys.discard(event.keysym.lower())

    def close_game():
        nonlocal running
        global root
        running = False
        try:
            root.destroy()
        finally:
            root = None
            elements.clear()

    def tick():
        nonlocal score, running, message_item
        if not running:
            return

        old_bottom = player["y"] + 30
        horizontal = 0
        if keys.intersection({"left", "a"}):
            horizontal -= 5
        if keys.intersection({"right", "d"}):
            horizontal += 5

        player["x"] = max(0, min(width - 24, player["x"] + horizontal))
        player["vy"] = min(player["vy"] + 0.65, 14)
        player["y"] += player["vy"]
        player["grounded"] = False

        new_bottom = player["y"] + 30
        if player["vy"] >= 0:
            for x1, y1, x2, _ in platforms:
                overlaps_x = player["x"] + 24 > x1 and player["x"] < x2
                crossed_top = old_bottom <= y1 and new_bottom >= y1
                if overlaps_x and crossed_top:
                    player["y"] = y1 - 30
                    player["vy"] = 0
                    player["grounded"] = True
                    break

        if player["y"] > height:
            player.update(x=30.0, y=420.0, vx=0.0, vy=0.0)

        for coin in coins:
            overlaps_x = player["x"] < coin["x"] + 9 and player["x"] + 24 > coin["x"] - 9
            overlaps_y = player["y"] < coin["y"] + 9 and player["y"] + 30 > coin["y"] - 9
            if not coin["collected"] and overlaps_x and overlaps_y:
                coin["collected"] = True
                score += 1
                canvas_widget.itemconfigure(coin["item"], state="hidden")
                canvas_widget.itemconfigure(status_item, text=f"Coins: {score}/3")

        canvas_widget.coords(
            player_item,
            player["x"], player["y"],
            player["x"] + 24, player["y"] + 30,
        )

        if player["x"] + 24 >= 755 and player["y"] + 30 >= 340:
            running = False
            message_item = canvas_widget.create_text(
                width // 2,
                height // 2,
                text=f"You reached the flag! Coins: {score}/3",
                fill="#17324d",
                font=("Segoe UI", 22, "bold"),
            )
            canvas_widget.tag_raise(message_item)
            return

        root.after(16, tick)

    root.bind_all("<KeyPress>", key_down)
    root.bind_all("<KeyRelease>", key_up)
    root.protocol("WM_DELETE_WINDOW", close_game)
    canvas_widget.focus_set()
    root.after(16, tick)
    root.mainloop()
    return True


def dialog(args):
    if not args:
        raise ValueError("gui dialog requires a subcommand.")

    command = args[0].lower()
    if command == "openfile":
        return filedialog.askopenfilename() or ""
    if command == "savefile":
        return filedialog.asksaveasfilename() or ""
    if command == "folder":
        return filedialog.askdirectory() or ""
    if command == "color":
        return colorchooser.askcolor()[1] or ""
    if command == "message":
        from tkinter import messagebox
        messagebox.showinfo("ScriptB", " ".join(args[1:]))
        return True
    if command == "question":
        from tkinter import messagebox
        return str(messagebox.askyesno("ScriptB", " ".join(args[1:])))
    raise ValueError(f"Unknown GUI dialog '{command}'.")


def run(args):
    if root is None:
        raise ValueError("Create a GUI window first.")
    root.mainloop()
    return True


def close(args):
    global root
    if root is not None:
        root.destroy()
        root = None
        elements.clear()
    return True
