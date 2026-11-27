import ctypes
import sys
import time
import tkinter as tk
from pathlib import Path

try:
    import winsound
except ImportError:
    winsound = None

TRANSPARENT_KEY = "#010203"
TAP_WAV = str(Path(__file__).parent / "tap.wav")

# Windows API constants for click-through transparent overlay
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
VK_LBUTTON = 0x01
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_P = 0x50


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def make_click_through(hwnd: int):
    if sys.platform != "win32":
        return
    user32 = ctypes.windll.user32
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW)


def get_cursor_pos() -> tuple[int, int]:
    if sys.platform != "win32":
        return 300, 300
    pt = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def is_key_down(vk: int) -> bool:
    if sys.platform != "win32":
        return False
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


class PointerPopApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("PointerPop — Cartoon Pointer Stick & Click Flash")
        self.root.geometry("420x520")
        self.root.resizable(False, False)
        self.root.configure(bg="#0b0f14")

        self.enabled = tk.BooleanVar(value=True)
        self.show_stick = tk.BooleanVar(value=True)
        self.click_flash = tk.BooleanVar(value=True)
        self.tap_sound = tk.BooleanVar(value=True)
        self.size_scale = tk.DoubleVar(value=1.0)
        self.glove_color = "#ffffff"
        self.hand_style = "point"  # "point" | "big" | "star"

        self.prev_lbutton = False
        self.prev_hotkey = False
        self.flash_until = 0.0
        self.flash_pos = (0, 0)

        self._build_ui()
        self._build_overlay()
        self._tick()

    def _build_ui(self):
        pad = {"padx": 20}

        hdr = tk.Frame(self.root, bg="#0b0f14")
        hdr.pack(fill="x", pady=(18, 8), **pad)
        tk.Label(hdr, text="PointerPop", font=("Segoe UI", 18, "bold"), fg="#eef2f6", bg="#0b0f14").pack(side="left")
        tk.Label(hdr, text="Ctrl+Alt+P to Toggle", font=("Segoe UI", 9, "bold"), fg="#1d9bf0", bg="#122b40", padx=10, pady=4).pack(side="right")

        # Main enable button
        self.toggle_btn = tk.Button(
            self.root,
            text="Overlay: ON",
            command=self._toggle_enabled,
            font=("Segoe UI", 11, "bold"),
            bg="#00ba7c",
            fg="#ffffff",
            relief="flat",
            pady=9,
            cursor="hand2",
        )
        self.toggle_btn.pack(fill="x", pady=(4, 14), **pad)

        # Hand Style
        s_frame = tk.Frame(self.root, bg="#131921", highlightthickness=1, highlightbackground="#26303d")
        s_frame.pack(fill="x", pady=6, **pad)
        tk.Label(s_frame, text="Pointer Style", font=("Segoe UI", 10, "bold"), fg="#eef2f6", bg="#131921").pack(anchor="w", padx=14, pady=(10, 6))
        btn_row = tk.Frame(s_frame, bg="#131921")
        btn_row.pack(fill="x", padx=14, pady=(0, 12))

        for label, key in [("Cartoon Point", "point"), ("Big Glove", "big"), ("Sparkle Wand", "star")]:
            tk.Button(
                btn_row,
                text=label,
                command=lambda k=key: setattr(self, "hand_style", k),
                font=("Segoe UI", 9, "bold"),
                bg="#19212c",
                fg="#eef2f6",
                relief="flat",
                padx=10,
                pady=6,
                cursor="hand2",
            ).pack(side="left", expand=True, fill="x", padx=3)

        # Color Swatches
        c_frame = tk.Frame(self.root, bg="#131921", highlightthickness=1, highlightbackground="#26303d")
        c_frame.pack(fill="x", pady=6, **pad)
        tk.Label(c_frame, text="Glove Color", font=("Segoe UI", 10, "bold"), fg="#eef2f6", bg="#131921").pack(anchor="w", padx=14, pady=(10, 6))
        sw_row = tk.Frame(c_frame, bg="#131921")
        sw_row.pack(fill="x", padx=14, pady=(0, 12))

        for col in ["#ffffff", "#ffd60a", "#ff4d67", "#1d9bf0", "#00ba7c", "#a855f7"]:
            tk.Button(
                sw_row,
                bg=col,
                activebackground=col,
                width=4,
                height=1,
                relief="flat",
                cursor="hand2",
                command=lambda c=col: setattr(self, "glove_color", c),
            ).pack(side="left", padx=4)

        # Options & Size Slider
        o_frame = tk.Frame(self.root, bg="#131921", highlightthickness=1, highlightbackground="#26303d")
        o_frame.pack(fill="x", pady=6, **pad)

        togs = tk.Frame(o_frame, bg="#131921")
        togs.pack(fill="x", padx=14, pady=(10, 6))
        for text, var in [("Show Stick", self.show_stick), ("Click Flash", self.click_flash), ("Tap Sound", self.tap_sound)]:
            tk.Checkbutton(
                togs, text=text, variable=var, bg="#131921", fg="#eef2f6",
                selectcolor="#0b0f14", activebackground="#131921", activeforeground="#eef2f6",
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left", expand=True)

        tk.Label(o_frame, text="Pointer Size", font=("Segoe UI", 9, "bold"), fg="#93a1b3", bg="#131921").pack(anchor="w", padx=14, pady=(4, 0))
        tk.Scale(
            o_frame, from_=0.7, to=1.8, resolution=0.1, orient="horizontal",
            variable=self.size_scale, bg="#131921", fg="#eef2f6",
            highlightthickness=0, troughcolor="#0b0f14",
        ).pack(fill="x", padx=14, pady=(0, 10))

        tk.Label(
            self.root,
            text="Clicks pass right through the overlay to your apps.\nPress Ctrl+Alt+P anytime to hide or show.",
            font=("Segoe UI", 9),
            fg="#93a1b3",
            bg="#0b0f14",
            justify="center",
        ).pack(pady=(10, 12))

    def _build_overlay(self):
        self.ov = tk.Toplevel(self.root)
        self.ov.overrideredirect(True)
        self.ov.attributes("-topmost", True)
        if sys.platform == "win32":
            self.ov.attributes("-transparentcolor", TRANSPARENT_KEY)

        self.sw = self.root.winfo_screenwidth()
        self.sh = self.root.winfo_screenheight()
        self.ov.geometry(f"{self.sw}x{self.sh}+0+0")

        self.canvas = tk.Canvas(self.ov, width=self.sw, height=self.sh, bg=TRANSPARENT_KEY, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.ov.update_idletasks()
        make_click_through(self.ov.winfo_id())

    def _toggle_enabled(self):
        val = not self.enabled.get()
        self.enabled.set(val)
        if val:
            self.toggle_btn.configure(text="Overlay: ON", bg="#00ba7c")
            self.ov.deiconify()
        else:
            self.toggle_btn.configure(text="Overlay: OFF", bg="#26303d")
            self.canvas.delete("all")
            self.ov.withdraw()

    def _play_tap(self):
        if not self.tap_sound.get() or winsound is None:
            return
        try:
            if Path(TAP_WAV).is_file():
                winsound.PlaySound(TAP_WAV, winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception:
            pass

    def _draw_pointer(self, x: int, y: int):
        self.canvas.delete("all")
        s = self.size_scale.get()
        col = self.glove_color

        # 1. Click flash ripple
        now = time.time()
        if self.click_flash.get() and now < self.flash_until:
            fx, fy = self.flash_pos
            prog = 1.0 - (self.flash_until - now) / 0.22
            r = int(14 + prog * 36 * s)
            self.canvas.create_oval(fx - r, fy - r, fx + r, fy + r, outline="#ffd60a", width=max(2, int(5 * (1 - prog))))
            r2 = int(6 + prog * 18 * s)
            self.canvas.create_oval(fx - r2, fy - r2, fx + r2, fy + r2, outline="#ffffff", width=2)

        # 2. Pointer Stick (angles down-right from glove cuff)
        wrist_x = x + int(22 * s)
        wrist_y = y + int(34 * s)
        if self.show_stick.get():
            stick_end_x = wrist_x + int(125 * s)
            stick_end_y = wrist_y + int(175 * s)
            self.canvas.create_line(wrist_x, wrist_y, stick_end_x, stick_end_y, fill="#111111", width=max(4, int(9 * s)), capstyle="round")
            self.canvas.create_line(wrist_x, wrist_y, stick_end_x, stick_end_y, fill="#3f3f46", width=max(2, int(4 * s)), capstyle="round")

        # 3. Cartoon Glove / Hand
        if self.hand_style == "star":
            # Sparkle wand tip
            r = int(14 * s)
            self.canvas.create_oval(x - r, y - r, x + r, y + r, fill=col, outline="#111111", width=3)
            self.canvas.create_line(x - int(20 * s), y, x + int(20 * s), y, fill="#ffd60a", width=3)
            self.canvas.create_line(x, y - int(20 * s), x, y + int(20 * s), fill="#ffd60a", width=3)
        else:
            mult = 1.28 if self.hand_style == "big" else 1.0
            k = s * mult
            # Pointing finger + glove palm polygon
            pts = [
                x, y,
                x + int(14 * k), y + int(6 * k),
                x + int(22 * k), y + int(20 * k),
                x + int(34 * k), y + int(18 * k),
                x + int(42 * k), y + int(28 * k),
                x + int(36 * k), y + int(46 * k),
                x + int(18 * k), y + int(48 * k),
                x + int(6 * k), y + int(36 * k),
                x + int(2 * k), y + int(24 * k),
            ]
            self.canvas.create_polygon(pts, fill=col, outline="#111111", width=3, smooth=True)
            # Glove cuff
            cx0, cy0 = wrist_x - int(10 * k), wrist_y - int(4 * k)
            self.canvas.create_oval(cx0, cy0, cx0 + int(24 * k), cy0 + int(14 * k), fill=col, outline="#111111", width=3)

    def _tick(self):
        # Global hotkey Ctrl + Alt + P
        hotkey = is_key_down(VK_CONTROL) and is_key_down(VK_MENU) and is_key_down(VK_P)
        if hotkey and not self.prev_hotkey:
            self._toggle_enabled()
        self.prev_hotkey = hotkey

        if self.enabled.get():
            x, y = get_cursor_pos()
            lbtn = is_key_down(VK_LBUTTON)
            if lbtn and not self.prev_lbutton:
                self.flash_until = time.time() + 0.22
                self.flash_pos = (x, y)
                self._play_tap()
            self.prev_lbutton = lbtn
            self._draw_pointer(x, y)

        self.root.after(16, self._tick)


if __name__ == "__main__":
    root = tk.Tk()
    PointerPopApp(root)
    root.mainloop()
