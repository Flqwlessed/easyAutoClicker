"""autoclicker.py — classic black-panel Minecraft autoclicker.

Run:   python autoclicker.py
Deps:  none (ctypes + tkinter, stdlib on Windows).
Hotkey toggles clicking globally; works while Minecraft has focus.
"""

import ctypes
import ctypes.wintypes as wt
import threading
import time
import tkinter as tk
from tkinter import font as tkfont

u32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_MOUSE = 0
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010

VK = {
    "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "F5": 0x74, "F6": 0x75,
    "F7": 0x76, "F8": 0x77, "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B,
    "INSERT": 0x2D, "HOME": 0x24, "END": 0x23, "DELETE": 0x2E,
    "PAGEUP": 0x21, "PAGEDOWN": 0x22, "PAUSE": 0x13, "SCROLLLOCK": 0x91,
    "CAPSLOCK": 0x14, "NUMLOCK": 0x90, "TAB": 0x09, "SPACE": 0x20,
}
VK_NAME = {v: k for k, v in VK.items()}
U32 = ctypes.windll.user32

# Modifier keys — any of these held means the hotkey is part of a chord
# (Alt+Tab, Shift+Tab, Ctrl+F8, Win+F8) and must not toggle the clicker.
MODIFIER_VKS = (0x10, 0x11, 0x12, 0x5B, 0x5C)  # SHIFT, CONTROL, MENU/ALT, LWIN, RWIN


def modifiers_down() -> bool:
    return any((U32.GetAsyncKeyState(vk) & 0x8000) != 0 for vk in MODIFIER_VKS)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT)]
    _anonymous_ = ("i",)
    _fields_ = [("type", wt.DWORD), ("i", _I)]


def send_click(button: str):
    down = MOUSEEVENTF_LEFTDOWN if button == "left" else MOUSEEVENTF_RIGHTDOWN
    up = MOUSEEVENTF_LEFTUP if button == "left" else MOUSEEVENTF_RIGHTUP
    for flag in (down, up):
        inp = INPUT(type=INPUT_MOUSE)
        inp.mi = MOUSEINPUT(0, 0, 0, flag, 0, 0)
        u32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


class Clicker:
    def __init__(self):
        self.active = False
        self.enabled = True
        self.cps = 10.0
        self.buttons = {"left"}
        self.hold_mode = False
        self.jitter = 0.0
        self.hotkey = "F8"
        self.hotkey_vk = VK[self.hotkey]
        self.lock = threading.Lock()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def set_cps(self, v):
        with self.lock:
            self.cps = max(1.0, float(v))

    def set_buttons(self, buttons):
        with self.lock:
            self.buttons = set(buttons) or {"left"}

    def set_hotkey(self, name):
        with self.lock:
            self.hotkey = name
            self.hotkey_vk = VK[name]

    def _loop(self):
        held = False
        period = 0.1
        next_t = time.perf_counter()
        while True:
            now = time.perf_counter()
            down = (u32.GetAsyncKeyState(self.hotkey_vk) & 0x8000) != 0
            with self.lock:
                hold = self.hold_mode
                cps = self.cps
                buttons = tuple(self.buttons)
            if hold:
                self.active = down and not modifiers_down()
            else:
                if down and not held and not modifiers_down():
                    self.active = not self.active
                held = down
            if self.active:
                for b in buttons:
                    send_click(b)
                period = 1.0 / max(1.0, cps)
                next_t += period
                sleep = next_t - time.perf_counter()
                if sleep > 0:
                    time.sleep(sleep)
                else:
                    next_t = time.perf_counter()
            else:
                next_t = time.perf_counter()
                time.sleep(0.005)

    def stop_all(self):
        self.active = False


class App:
    def __init__(self, root):
        self.root = root
        self.clicker = Clicker()
        self.capturing = False

        root.title("easyAC")
        root.configure(bg="black")
        root.resizable(False, False)
        root.attributes("-topmost", True)

        f = tkfont.Font(family="Consolas", size=10)
        fb = tkfont.Font(family="Consolas", size=10, weight="bold")
        fh = tkfont.Font(family="Consolas", size=13, weight="bold")

        def label(parent, text, **kw):
            kw.setdefault("fg", "#e0e0e0")
            kw.setdefault("font", f)
            return tk.Label(parent, text=text, bg="black", **kw)

        frame = tk.Frame(root, bg="black", padx=14, pady=12)
        frame.pack()

        tk.Label(frame, text="easyAC", bg="black", fg="white", font=fh).grid(
            row=0, column=0, columnspan=2, pady=(0, 10), sticky="w")

        row = 1
        label(frame, "CPS").grid(row=row, column=0, sticky="w", pady=3)
        self.cps_var = tk.StringVar(value="10")
        self.cps_spin = tk.Spinbox(
            frame, from_=1, to=50, width=8, textvariable=self.cps_var,
            bg="#111111", fg="white", insertbackground="white",
            buttonbackground="#222222", relief="flat", highlightthickness=1,
            highlightbackground="#444444", highlightcolor="#888888", font=f,
            command=self.on_cps)
        self.cps_spin.grid(row=row, column=1, sticky="e", pady=3)
        self.cps_spin.bind("<KeyRelease>", self.on_cps)
        row += 1

        label(frame, "CLICK").grid(row=row, column=0, sticky="w", pady=3)
        self.btn_vars = {
            "left": tk.BooleanVar(value=True),
            "right": tk.BooleanVar(value=False),
        }
        btns = tk.Frame(frame, bg="black")
        btns.grid(row=row, column=1, sticky="e", pady=3)
        for name in ("left", "right"):
            tk.Checkbutton(
                btns, text=name.upper(), variable=self.btn_vars[name],
                command=self.on_buttons, bg="black", fg="#e0e0e0", selectcolor="#1a1a1a",
                activebackground="black", activeforeground="white", font=f,
                highlightthickness=0, bd=0).pack(side="left", padx=(6, 0))
        row += 1

        label(frame, "HOTKEY").grid(row=row, column=0, sticky="w", pady=3)
        self.hk_btn = tk.Button(
            frame, text="F8", width=8, bg="#111111", fg="white", font=fb,
            activebackground="#222222", activeforeground="white", relief="flat",
            highlightthickness=1, highlightbackground="#444444",
            command=self.start_capture)
        self.hk_btn.grid(row=row, column=1, sticky="e", pady=3)
        row += 1

        label(frame, "MODE").grid(row=row, column=0, sticky="w", pady=3)
        self.mode_var = tk.StringVar(value="toggle")
        modes = tk.Frame(frame, bg="black")
        modes.grid(row=row, column=1, sticky="e", pady=3)
        for name in ("toggle", "hold"):
            tk.Radiobutton(
                modes, text=name.upper(), variable=self.mode_var, value=name,
                command=self.on_mode, bg="black", fg="#e0e0e0", selectcolor="#1a1a1a",
                activebackground="black", activeforeground="white", font=f,
                highlightthickness=0, bd=0).pack(side="left", padx=(6, 0))
        row += 1

        self.status = tk.Label(
            frame, text="IDLE", bg="black", fg="#888888", font=fb, anchor="w")
        self.status.grid(row=row, column=0, columnspan=2, sticky="we", pady=(10, 0))
        row += 1

        self.hint = label(frame, "paste the hotkey button, then press a key", fg="#555555")
        self.hint.config(font=tkfont.Font(family="Consolas", size=8))
        self.hint.grid(row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.bind("<KeyPress>", self.on_keypress)
        self.root.bind("<FocusOut>", lambda e: self.cancel_capture())
        self.tick_status()

    def on_cps(self, *_):
        try:
            v = max(1.0, min(50.0, float(self.cps_var.get())))
            self.clicker.set_cps(v)
        except ValueError:
            pass

    def on_buttons(self):
        chosen = {name for name, var in self.btn_vars.items() if var.get()}
        if not chosen:
            chosen = {"left"}
            self.btn_vars["left"].set(True)
        self.clicker.set_buttons(chosen)

    def on_mode(self):
        self.clicker.hold_mode = self.mode_var.get() == "hold"

    def start_capture(self):
        self.capturing = True
        self.hk_btn.config(text="...", fg="#ffd050")

    def cancel_capture(self):
        if self.capturing:
            self.capturing = False
            self.hk_btn.config(text=self.clicker.hotkey, fg="white")

    def on_keypress(self, event):
        if not self.capturing:
            return
        name = event.keysym.upper()
        if name in VK:
            self.clicker.set_hotkey(name)
            self.hk_btn.config(text=name, fg="white")
            self.capturing = False

    def tick_status(self):
        active = self.clicker.active
        if active:
            self.status.config(text=f"CLICKING  {self.clicker.hotkey}", fg="#5adc5a")
        else:
            self.status.config(text=f"IDLE  {self.clicker.hotkey}", fg="#888888")
        self.root.after(60, self.tick_status)

    def on_close(self):
        self.clicker.stop_all()
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
