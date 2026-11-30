"""BBCF live-capture desktop pet, 60 fps target.

The training stage is a solid green screen (patched), so the game frame can be
chroma-keyed and composited into a transparent, always-on-top window.

Hotkeys (registered globally, so they work while the game / browser has focus):
    Ctrl+Shift+B  arm: give keyboard focus to the game window
    Ctrl+Shift+H  hide / show the pet
    Ctrl+Shift+Q  quit
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import sys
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

FULLSCREEN = os.environ.get("PET_FULLSCREEN", "1") != "0"
SCALE = 1.0 if FULLSCREEN else 0.5   # 2560x1440 -> 1280x720
TARGET_FPS = 60
KEY_DIFF = 80
HUD_MASK = os.environ.get("PET_HUD", "0") == "1"
KEY = os.environ.get("PET_KEY", "green").strip().lower()
MOD_CTRL, MOD_SHIFT, MOD_NOREPEAT = 0x2, 0x4, 0x4000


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


def window_pid(hwnd) -> int:
    pid = wt.DWORD()
    USER32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def integrity(pid: int) -> str:
    """Token integrity level of a process: high / medium / low / ?"""
    adv = ctypes.windll.advapi32
    h = KERNEL32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not h:
        return "?"
    tok = wt.HANDLE()
    try:
        if not adv.OpenProcessToken(h, 0x0008, ctypes.byref(tok)):
            return "?"
        size = wt.DWORD(0)
        adv.GetTokenInformation(tok, 25, None, 0, ctypes.byref(size))  # TokenIntegrityLevel
        buf = ctypes.create_string_buffer(size.value)
        if not adv.GetTokenInformation(tok, 25, buf, size.value, ctypes.byref(size)):
            return "?"
        sid = ctypes.c_void_p.from_buffer(buf).value
        adv.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
        count = adv.GetSidSubAuthorityCount(sid).contents.value
        adv.GetSidSubAuthority.restype = ctypes.POINTER(wt.DWORD)
        rid = adv.GetSidSubAuthority(sid, count - 1).contents.value
        return "high" if rid >= 0x3000 else ("medium" if rid >= 0x2000 else "low")
    except Exception:
        return "?"
    finally:
        KERNEL32.CloseHandle(h)


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(wt.ULONG))]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT)]


class _INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


def _tap_key(vk: int):
    """Send a harmless key press; being the last input sender grants us the
    right to call SetForegroundWindow from a background process."""
    inp = _INPUT()
    inp.type = 1  # INPUT_KEYBOARD
    inp.ki.wVk = vk
    inp.ki.wScan = USER32.MapVirtualKeyW(vk, 0)
    inp.ki.dwFlags = 0
    USER32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))
    inp.ki.dwFlags = 2  # KEYEVENTF_KEYUP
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

    # Make ourselves the last input process, then try both APIs again.
    try:
        _tap_key(0x87)  # VK_F24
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

    # Queue-attach fallback.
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
    def __init__(self, title="BLAZBLUE"):
        self.hwnd = self.find(title)
        if not self.hwnd:
            raise RuntimeError("game window not found")
        r = wt.RECT()
        USER32.GetClientRect(self.hwnd, ctypes.byref(r))
        self.w, self.h = r.right, r.bottom
        self.ow, self.oh = int(self.w * SCALE), int(self.h * SCALE)
        self.hdc = USER32.GetDC(self.hwnd)
        self.mem = GDI32.CreateCompatibleDC(self.hdc)
        self.bmp = GDI32.CreateCompatibleBitmap(self.hdc, self.ow, self.oh)
        GDI32.SelectObject(self.mem, self.bmp)
        GDI32.SetStretchBltMode(self.mem, 3)  # COLORONCOLOR
        self.bi = overlay.BITMAPINFO()
        self.bi.bmiHeader.biSize = ctypes.sizeof(overlay.BITMAPINFOHEADER)
        self.bi.bmiHeader.biWidth = self.ow
        self.bi.bmiHeader.biHeight = -self.oh
        self.bi.bmiHeader.biPlanes = 1
        self.bi.bmiHeader.biBitCount = 32
        self.buf = ctypes.create_string_buffer(self.ow * self.oh * 4)
        self.arr = np.frombuffer(self.buf, dtype=np.uint8).reshape(self.oh, self.ow, 4)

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

    def grab(self):
        GDI32.StretchBlt(self.mem, 0, 0, self.ow, self.oh, self.hdc, 0, 0, self.w, self.h, 0x00CC0020)
        GDI32.GetDIBits(self.mem, self.bmp, 0, self.oh, self.buf, ctypes.byref(self.bi), 0)
        return self.arr

    def close(self):
        GDI32.DeleteObject(self.bmp)
        GDI32.DeleteDC(self.mem)
        USER32.ReleaseDC(self.hwnd, self.hdc)


def main():
    gb = GameGrabber()
    ov = overlay.Overlay(gb.ow, gb.oh)
    scr_w, scr_h = USER32.GetSystemMetrics(0), USER32.GetSystemMetrics(1)
    if FULLSCREEN:
        ov.place(0, 0)
    else:
        ov.place((scr_w - gb.ow) // 2, scr_h - gb.oh - 4)
    ov.show(True)
    log(f"start game={gb.hwnd} {gb.w}x{gb.h} overlay={gb.ow}x{gb.oh} "
        f"game_integrity={integrity(window_pid(gb.hwnd))} "
        f"self_integrity={integrity(os.getpid())}")

    key = os.environ.get("PET_KEY", "").strip().lower() or detect_key(gb.grab())
    armed, hidden, running = False, False, True
    hotkey_ok = True
    for ident, vk in ((1, 0x42), (2, 0x48), (3, 0x51)):
        if not ov.register_hotkey(ident, vk, MOD_CTRL | MOD_SHIFT | MOD_NOREPEAT):
            hotkey_ok = False
    log(f"hotkeys registered={hotkey_ok} key={key} size={gb.ow}x{gb.oh} fullscreen={FULLSCREEN}")

    def toggle(ident: int):
        nonlocal armed, hidden, running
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
        else:
            running = False

    ov.on_hotkey = toggle

    fps_t, fps_n = time.perf_counter(), 0
    d = np.empty((gb.oh, gb.ow), np.uint8)
    prev = {}
    frame_dt = 1.0 / TARGET_FPS
    next_t = time.perf_counter()

    while running:
        ov.pump()  # delivers WM_HOTKEY
        if not hotkey_ok:  # fallback when RegisterHotKey is unavailable
            ctrl = bool(USER32.GetAsyncKeyState(0x11) & 0x8000)
            shift = bool(USER32.GetAsyncKeyState(0x10) & 0x8000)
            for ident, vk in ((1, 0x42), (2, 0x48), (3, 0x51)):
                down = ctrl and shift and bool(USER32.GetAsyncKeyState(vk) & 0x8000)
                if down and not prev.get(ident, False):
                    toggle(ident)
                prev[ident] = down

        arr = gb.grab()  # BGRA view, reused buffer
        # Unmix the solid green backdrop instead of a binary key:
        #   pixel = alpha*fg + (1-alpha)*(0,255,0)
        # greenness d = G - max(R,B) gives (1-alpha)*255, so
        #   alpha = 255 - d,  premultiplied fg = pixel - (1-alpha)*(0,255,0)
        # which removes green spill from edges and shadows (they get their
        # true colour back instead of staying green).
        b = arr[:, :, 0]
        g = arr[:, :, 1]
        r = arr[:, :, 2]
        if key == "magenta":
            m = np.minimum(r, b)
            np.subtract(m, np.minimum(g, m), out=d)   # d = max(m - G, 0)
            np.subtract(255, d, out=arr[:, :, 3])
            np.subtract(r, d, out=arr[:, :, 2])
            np.subtract(b, d, out=arr[:, :, 0])
        elif key == "cyan":
            m = np.minimum(g, b)
            np.subtract(m, np.minimum(r, m), out=d)   # d = max(m - R, 0)
            np.subtract(255, d, out=arr[:, :, 3])
            np.subtract(g, d, out=arr[:, :, 1])
            np.subtract(b, d, out=arr[:, :, 0])
        else:
            mx = np.maximum(r, b)
            # d = max(G - max(R,B), 0) in uint8 (no signed math, no wraparound)
            np.subtract(np.maximum(g, mx), mx, out=d)
            np.subtract(255, d, out=arr[:, :, 3])   # alpha
            np.minimum(g, mx, out=arr[:, :, 1])     # unpremultiplied green = max(R,B)
        if HUD_MASK:
            arr[: int(gb.oh * 0.26)] = 0
            arr[int(gb.oh * 0.96):] = 0
        ov.present(arr)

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
    except Exception as exc:  # no console in the packaged exe: show a message box
        log(f"fatal {exc!r}")
        USER32.MessageBoxW(
            0,
            f"启动失败：{exc}\n\n请先启动 BBCF 并进入训练模式（1P Izanami / 2P Noel），\n"
            "并确认已经用 install_stage.bat 安装过绿色训练场景。",
            "BBCF Pet",
            0x10,
        )
