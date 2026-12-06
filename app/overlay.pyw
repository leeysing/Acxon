"""Small always-on-top system monitor that sits in a screen corner.

Drag to move, double-click to jump to the next corner, right-click for the menu.
"""
import ctypes
import json
import os
import sys
import threading
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config, monitor  # noqa: E402

SETTINGS = config.DATA / "overlay.json"
ENGLISH = os.environ.get("ACXON_LANG") == "en"  # set by the server from the language chosen in the app
TEXT = ({"tr": "Top right", "br": "Bottom right", "bl": "Bottom left", "tl": "Top left", "close": "Close monitor",
         "ram": "RAM", "gpu": "GPU", "vram": "VRAM"} if ENGLISH else
        {"tr": "右上角", "br": "右下角", "bl": "左下角", "tl": "左上角", "close": "关闭监视",
         "ram": "内存", "gpu": "显卡", "vram": "显存"})
CORNERS = [(key, TEXT[key]) for key in ("tr", "br", "bl", "tl")]
BG, FG, MUTED, BAR, HOT = "#1c1b19", "#ece9e2", "#a29c90", "#d9774d", "#f28b82"
WIDTH, HEIGHT, MARGIN = 230, 128, 10


def single_instance() -> bool:
    single_instance.handle = ctypes.windll.kernel32.CreateMutexW(None, False, "AcxonMonitorOverlay")
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def work_area():
    rect = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
    return rect.left, rect.top, rect.right, rect.bottom


class Overlay:
    def __init__(self):
        self.root = root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True, "-alpha", 0.92)
        root.configure(bg=BG)
        self.scale = root.winfo_fpixels("1i") / 96
        self.width, self.height = int(WIDTH * self.scale), int(HEIGHT * self.scale)
        self.canvas = tk.Canvas(root, width=self.width, height=self.height, bg=BG, highlightthickness=0)
        self.canvas.pack()
        try:
            self.corner = json.loads(SETTINGS.read_text(encoding="utf-8"))["corner"]
        except (OSError, ValueError, KeyError):
            self.corner = "br"
        menu = tk.Menu(root, tearoff=0)
        for key, label in CORNERS:
            menu.add_command(label=label, command=lambda k=key: self.place(k))
        menu.add_separator()
        menu.add_command(label=TEXT["close"], command=root.destroy)
        self.canvas.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
        self.canvas.bind("<ButtonPress-1>", lambda e: setattr(self, "grab", (e.x, e.y)))
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<Double-Button-1>", self.next_corner)
        self.data = None
        self.place(self.corner)
        threading.Thread(target=self.collect, daemon=True).start()
        self.draw()

    def place(self, corner):
        left, top, right, bottom = work_area()
        margin = int(MARGIN * self.scale)
        x = left + margin if corner.endswith("l") else right - self.width - margin
        y = top + margin if corner.startswith("t") else bottom - self.height - margin
        self.root.geometry(f"{self.width}x{self.height}+{x}+{y}")
        self.corner = corner
        config.DATA.mkdir(exist_ok=True)
        SETTINGS.write_text(json.dumps({"corner": corner}), encoding="utf-8")

    def next_corner(self, _event=None):
        keys = [k for k, _ in CORNERS]
        self.place(keys[(keys.index(self.corner) + 1) % len(keys)])

    def drag(self, event):
        self.root.geometry(f"+{event.x_root - self.grab[0]}+{event.y_root - self.grab[1]}")

    def collect(self):
        wait = threading.Event()
        while True:
            self.data = monitor.sample()
            wait.wait(2)

    def row(self, y, label, percent, text):
        s, c = self.scale, self.canvas
        font = ("Segoe UI", 9)
        c.create_text(10 * s, y * s, text=label, fill=MUTED, anchor="w", font=font)
        c.create_text((WIDTH - 10) * s, y * s, text=text, fill=FG, anchor="e", font=font)
        c.create_rectangle(10 * s, (y + 10) * s, (WIDTH - 10) * s, (y + 13) * s, fill="#3a3833", width=0)
        if percent:
            color = HOT if percent >= 90 else BAR
            c.create_rectangle(10 * s, (y + 10) * s, (10 + (WIDTH - 20) * percent / 100) * s, (y + 13) * s,
                               fill=color, width=0)

    def draw(self):
        self.canvas.delete("all")
        d = self.data
        if d:
            g = d["gpu"]
            self.row(14, "CPU", d["cpu"], f"{d['cpu']}%" if d["cpu"] is not None else "…")
            self.row(44, TEXT["ram"], d["ram"]["percent"], f"{d['ram']['used']} / {d['ram']['total']} GB")
            if g:
                self.row(74, TEXT["gpu"], g["percent"], f"{g['percent']}% · {g['temp']}°C · {g['power']}W")
                self.row(104, TEXT["vram"], round(100 * g["used"] / g["total"]), f"{g['used']} / {g['total']} GB")
        self.root.after(1000, self.draw)


if __name__ == "__main__":
    if single_instance():
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
        Overlay().root.mainloop()
