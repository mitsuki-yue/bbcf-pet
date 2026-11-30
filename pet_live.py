"""BBCF live-capture desktop pet.

The training stage is a flat colour screen (patched pac), so the game frame can
be unmixed (chroma-keyed with spill removal) and composited into a transparent,
always-on-top window.

Modes / config
    pet_config.txt next to the exe (or cwd):
        fullscreen=1     # 1 = 1:1 fullscreen (60 fps), 0 = 50% band at the bottom
        key=auto         # auto | green | magenta | cyan
        hud=0            # 1 = hide the top/bottom HUD bands
    Environment variables PET_FULLSCREEN / PET_KEY / PET_HUD override the file.

Hotkeys (global, work while the game / browser has focus)
    Ctrl+Shift+B  arm: give keyboard focus to the game window
    Ctrl+Shift+H  hide / show the pet
    Ctrl+Shift+F  toggle fullscreen / window mode
    Ctrl+Shift+Q  quit
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import sys
import threading
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overlay  # Overlay + BITMAPINFO

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

USER32 = ctypes.windll.user32
GDI32 = ctypes.windll.gdi32
KERNEL32 = ctypes.windll.kernel32
WINMM = ctypes.windll.winmm
try:
    WINMM.timeBeginPeriod(1)
except Exception:
    pass

TARGET_FPS = 60
MOD_CTRL, MOD_SHIFT, MOD_NOREPEAT = 0x2, 0x4, 0x4000
NTHREADS = 4
HOTKEYS = ((1, 0x42), (2, 0x48), (3, 0x51), (4, 0x46))  # B H Q F

_state = {"key": "green"}


def log(msg: str):
    for folder in (os.path.dirname(os.path.abspath(sys.executable)), os.environ.get("TEMP", ".")):
        try:
            with open(os.path.join(folder, "pet_log.txt"), "a", encoding="utf-8") as f:
                f.write(time.strftime("%H:%M:%S ") + msg + "\n")
            return
        except Exception:
            continue


def window_title(hwnd) -> str:
    n = ctypes.create_unicode_buffer(256)
    USER32.GetWindowTextW(hwnd, n, 256)
    return n.value


def load_config() -> dict:
    cfg = {}
    for base in (os.path.dirname(os.path.abspath(sys.executable)), os.getcwd()):
        path = os.path.join(base, "pet_config.txt")
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8-sig") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    cfg[k.strip().lower()] = v.strip()
        except Exception:
            pass
        break
    return cfg


def _truthy(value, default=False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() not in ("0", "false", "no", "off")


def detect_key(arr) -> str:
    """Guess the flat backdrop colour from the dominant quantised colour."""
    sub = arr[::16, ::16, :3].astype(np.int16)
    b, g, r = sub[:, :, 0], sub[:, :, 1], sub[:, :, 2]
    q = ((b >> 5) << 6) | ((g >> 5) << 3) | (r >> 5)
    vals, counts = np.unique(q, return_counts=True)
    top = int(vals[counts.argmax()])
    bb = ((top >> 6) & 7) * 32 + 16
    gg = ((top >> 3) & 7) * 32 + 16
    rr = (top & 7) * 32 + 16
    if gg > 160 and rr < 120 and bb < 120:
        return "green"
    if rr > 160 and bb > 160 and gg < 120:
        return "magenta"
    if gg > 160 and bb > 160 and rr < 120:
        return "cyan"
    return "green"


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(wt.ULONG))]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT)]


class _INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


def _tap_key(vk: int):
    inp = _INPUT()
    inp.type = 1
    inp.ki.wVk = vk
    inp.ki.wScan = USER32.MapVirtualKeyW(vk, 0)
    inp.ki.dwFlags = 0
    USER32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))
    inp.ki.dwFlags = 2
    USER32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


def focus_window(hwnd) -> bool:
    """Bring hwnd to the foreground; returns True when it really owns focus."""
    u = USER32
    if u.GetForegroundWindow() == hwnd:
        return True
    try:
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)  # SW_RESTORE
    except Exception:
        pass

    # SwitchToThisWindow still works from a background process (plain
    # SetForegroundWindow is blocked by the foreground lock).
    try:
        u.SwitchToThisWindow(hwnd, True)
    except Exception:
        pass
    if u.GetForegroundWindow() == hwnd:
        return True

    try:
        _tap_key(0x87)  # VK_F24: make us the last input process
    except Exception:
        pass
    try:
        u.SwitchToThisWindow(hwnd, True)
    except Exception:
        pass
    if u.GetForegroundWindow() == hwnd:
        return True
    if u.SetForegroundWindow(hwnd) and u.GetForegroundWindow() == hwnd:
        return True

    fg = u.GetForegroundWindow()
    ft = u.GetWindowThreadProcessId(fg, None)
    ct = KERNEL32.GetCurrentThreadId()
    for attach_first, attach_second in ((ct, ft), (ft, ct)):
        if not ft or ft == ct:
            break
        try:
            if not u.AttachThreadInput(attach_first, attach_second, True):
                continue
            u.BringWindowToTop(hwnd)
            u.SetForegroundWindow(hwnd)
            u.SetFocus(hwnd)
            u.AttachThreadInput(attach_first, attach_second, False)
        except Exception:
            pass
        if u.GetForegroundWindow() == hwnd:
            return True
    return u.GetForegroundWindow() == hwnd


class GameGrabber:
    """Owns the game window DC and blits straight into the overlay DIB."""

    def __init__(self, title="BLAZBLUE"):
        self.hwnd = self.find(title)
        if not self.hwnd:
            raise RuntimeError("game window not found")
        r = wt.RECT()
        USER32.GetClientRect(self.hwnd, ctypes.byref(r))
        self.w, self.h = r.right, r.bottom
        self.ow, self.oh = self.w, self.h
        self.src_dc = USER32.GetDC(self.hwnd)
        self.arr = None

    @staticmethod
    def find(part="BLAZBLUE"):
        res = []

        @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        def cb(hwnd, _):
            n = ctypes.create_unicode_buffer(256)
            USER32.GetWindowTextW(hwnd, n, 256)
            if part.lower() in n.value.lower():
                res.append(hwnd)
            return True

        USER32.EnumWindows(cb, 0)
        return res[0] if res else 0

    def bind(self, dest_dc, bits_ptr, w, h):
        self.dest_dc = dest_dc
        buf = (ctypes.c_uint8 * (w * h * 4)).from_address(bits_ptr.value)
        self.arr = np.ctypeslib.as_array(buf).reshape(h, w, 4)

    def grab(self):
        GDI32.SetStretchBltMode(self.dest_dc, 3)  # COLORONCOLOR
        GDI32.StretchBlt(self.dest_dc, 0, 0, self.ow, self.oh,
                         self.src_dc, 0, 0, self.w, self.h, 0x00CC0020)
        return self.arr

    def close(self):
        USER32.ReleaseDC(self.hwnd, self.src_dc)


def key_chunk(sub, d):
    """Unmix one horizontal band of the frame in place."""
    b = sub[:, :, 0]
    g = sub[:, :, 1]
    r = sub[:, :, 2]
    key = _state["key"]
    if key == "magenta":
        m = np.minimum(r, b)
        np.subtract(m, np.minimum(g, m), out=d)      # d = max(m - G, 0)
        np.subtract(255, d, out=sub[:, :, 3])
        np.subtract(r, d, out=sub[:, :, 2])
        np.subtract(b, d, out=sub[:, :, 0])
    elif key == "cyan":
        m = np.minimum(g, b)
        np.subtract(m, np.minimum(r, m), out=d)      # d = max(m - R, 0)
        np.subtract(255, d, out=sub[:, :, 3])
        np.subtract(g, d, out=sub[:, :, 1])
        np.subtract(b, d, out=sub[:, :, 0])
    else:
        mx = np.maximum(r, b)
        np.subtract(np.maximum(g, mx), mx, out=d)    # d = max(G - max(R,B), 0)
        np.subtract(255, d, out=sub[:, :, 3])
        np.minimum(g, mx, out=sub[:, :, 1])          # despill


def make_overlay(gb, fullscreen):
    ow = gb.w if fullscreen else gb.w // 2
    oh = gb.h if fullscreen else gb.h // 2
    gb.ow, gb.oh = ow, oh
    ov = overlay.Overlay(ow, oh)
    gb.bind(ov.mem_dc, ov.bits, ow, oh)
    scr_w, scr_h = USER32.GetSystemMetrics(0), USER32.GetSystemMetrics(1)
    if fullscreen and (ow, oh) == (scr_w, scr_h):
        ov.place(0, 0)
    else:
        ov.place((scr_w - ow) // 2, scr_h - oh - 4)
    ov.show(True)
    return ov


def main():
    cfg = load_config()
    fullscreen = _truthy(os.environ.get("PET_FULLSCREEN", cfg.get("fullscreen")), True)
    hud_mask = _truthy(os.environ.get("PET_HUD", cfg.get("hud")), False)
    key_override = (os.environ.get("PET_KEY") or cfg.get("key", "")).strip().lower()
    log(f"config={cfg} fullscreen={fullscreen} hud={hud_mask} key={key_override or 'auto'}")

    gb = GameGrabber()
    ov = make_overlay(gb, fullscreen)
    hotkey_ok = True

    def register(win):
        nonlocal hotkey_ok
        hotkey_ok = True
        for ident, vk in HOTKEYS:
            if not win.register_hotkey(ident, vk, MOD_CTRL | MOD_SHIFT | MOD_NOREPEAT):
                hotkey_ok = False

    gb.grab()
    if key_override in ("green", "magenta", "cyan"):
        _state["key"] = key_override
    else:
        _state["key"] = detect_key(gb.arr)
    log(f"start game={gb.hwnd} {gb.w}x{gb.h} overlay={gb.ow}x{gb.oh} "
        f"fullscreen={fullscreen} key={_state['key']}")

    armed, hidden, running = False, False, True
    bounds, scratch = [], []

    def rebuild_buffers():
        nonlocal bounds, scratch
        bounds = [(gb.oh * i // NTHREADS, gb.oh * (i + 1) // NTHREADS) for i in range(NTHREADS)]
        scratch = [np.empty((b - a, gb.ow), np.uint8) for a, b in bounds]

    rebuild_buffers()

    def toggle(ident: int):
        nonlocal armed, hidden, running, ov, fullscreen
        if ident == 1:
            armed = not armed
            if armed:
                ok = False
                for _attempt in range(3):
                    ok = focus_window(gb.hwnd)
                    if ok:
                        break
                    time.sleep(0.15)
                USER32.SetWindowPos(gb.hwnd, 1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
                if USER32.GetForegroundWindow() != gb.hwnd:
                    ok = focus_window(gb.hwnd)
                fg = USER32.GetForegroundWindow()
                log(f"arm={armed} focus={ok} fg={window_title(fg)!r} fg_is_game={fg == gb.hwnd}")
                if not ok:
                    USER32.MessageBoxW(
                        0,
                        "无法把键盘焦点切到游戏窗口。\n\n"
                        "如果 BBCF（或 Steam）是以管理员身份运行的，请右键本程序选择\n"
                        "「以管理员身份运行」再试；否则请确认游戏窗口标题包含 BLAZBLUE。",
                        "BBCF Pet",
                        0x30,
                    )
        elif ident == 2:
            hidden = not hidden
            ov.show(not hidden)
        elif ident == 4:
            fullscreen = not fullscreen
            old = ov
            ov = make_overlay(gb, fullscreen)
            old.destroy()
            ov.on_hotkey = toggle
            register(ov)
            rebuild_buffers()
            gb.grab()
            ov.present_dib()
            log(f"mode fullscreen={fullscreen} overlay={gb.ow}x{gb.oh} hotkeys={hotkey_ok}")
        else:
            running = False

    ov.on_hotkey = toggle
    register(ov)
    log(f"hotkeys registered={hotkey_ok}")

    def run_keying():
        threads = []
        for (y0, y1), d in zip(bounds, scratch):
            t = threading.Thread(target=key_chunk, args=(gb.arr[y0:y1], d), daemon=True)
            threads.append(t)
            t.start()
        for t in threads:
            t.join()

    fps_t, fps_n = time.perf_counter(), 0
    prev = {}
    frame_dt = 1.0 / TARGET_FPS
    next_t = time.perf_counter()

    while running:
        ov.pump()
        if not hotkey_ok:
            ctrl = bool(USER32.GetAsyncKeyState(0x11) & 0x8000)
            shift = bool(USER32.GetAsyncKeyState(0x10) & 0x8000)
            for ident, vk in HOTKEYS:
                down = ctrl and shift and bool(USER32.GetAsyncKeyState(vk) & 0x8000)
                if down and not prev.get(ident, False):
                    toggle(ident)
                prev[ident] = down

        arr = gb.grab()
        run_keying()
        if hud_mask:
            arr[: int(gb.oh * 0.26)] = 0
            arr[gb.oh - int(gb.oh * 0.04):] = 0
        ov.present_dib()

        fps_n += 1
        now = time.perf_counter()
        if now - fps_t > 3:
            log(f"fps {fps_n/(now-fps_t):.1f}")
            fps_t, fps_n = now, 0
        next_t += frame_dt
        sl = next_t - time.perf_counter()
        if sl > 0:
            time.sleep(sl)
        else:
            next_t = time.perf_counter()

    gb.close()
    ov.destroy()
    try:
        WINMM.timeEndPeriod(1)
    except Exception:
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"fatal {exc!r}")
        USER32.MessageBoxW(
            0,
            f"启动失败：{exc}\n\n请先启动 BBCF 并进入训练模式（1P Izanami / 2P Noel），\n"
            "并确认已经用 install_stage.bat 安装过纯色训练场景。",
            "BBCF Pet",
            0x10,
        )
