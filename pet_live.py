"""BBCF live-capture desktop pet, 60 fps target.

The training stage is a solid green screen (patched), so the game frame can be
chroma-keyed and composited into a transparent, always-on-top window.

Pipeline per frame (all buffers reused, no per-frame allocations):
    StretchBlt game window -> 1280x720 DIB (BGRA)
    green key in place on the DIB
    memmove DIB -> layered window + UpdateLayeredWindow

Hotkeys:
    Ctrl+Shift+B  arm (focus the game window so it receives input)
    Ctrl+Shift+H  hide / show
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
import overlay

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

USER32 = ctypes.windll.user32
GDI32 = ctypes.windll.gdi32
WINMM = ctypes.windll.winmm
try:
    WINMM.timeBeginPeriod(1)
except Exception:
    pass

SCALE = 0.5          # 2560x1440 -> 1280x720
TARGET_FPS = 60
KEY_DIFF = 80        # green dominance
HUD_MASK = os.environ.get("PET_HUD", "0") == "1"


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
    print("game", gb.hwnd, gb.w, gb.h, "->", gb.ow, gb.oh)
    ov = overlay.Overlay(gb.ow, gb.oh)
    scr_w, scr_h = USER32.GetSystemMetrics(0), USER32.GetSystemMetrics(1)
    ov.place((scr_w - gb.ow) // 2, scr_h - gb.oh - 4)
    ov.show(True)

    running, armed, hidden = True, False, False
    prev = {}
    frame_dt = 1.0 / TARGET_FPS
    next_t = time.perf_counter()
    fps_t, fps_n = time.perf_counter(), 0
    print("Ctrl+Shift+B arm  Ctrl+Shift+H hide  Ctrl+Shift+Q quit")

    while running:
        ctrl = bool(USER32.GetAsyncKeyState(0x11) & 0x8000)
        shift = bool(USER32.GetAsyncKeyState(0x10) & 0x8000)
        for ident, vk in ((1, 0x42), (2, 0x48), (3, 0x51)):
            down = ctrl and shift and bool(USER32.GetAsyncKeyState(vk) & 0x8000)
            if down and not prev.get(ident, False):
                if ident == 1:
                    armed = not armed
                    if armed:
                        USER32.SetForegroundWindow(gb.hwnd)
                        USER32.SetWindowPos(gb.hwnd, 1, 0, 0, 0, 0,
                                            0x0001 | 0x0002 | 0x0010)
                elif ident == 2:
                    hidden = not hidden
                    ov.show(not hidden)
                else:
                    running = False
            prev[ident] = down

        arr = gb.grab()  # BGRA view, reused buffer
        g = arr[:, :, 1]
        green = (g > 190) & (arr[:, :, 0] < 80) & (arr[:, :, 2] < 80)
        # premultiplied: the green channel is the only non-zero channel of the
        # background, so zeroing G + alpha is enough (no 4-channel scatter)
        g[green] = 0
        al = arr[:, :, 3]
        al[:] = 255
        al[green] = 0
        if HUD_MASK:
            arr[: int(gb.oh * 0.26)] = 0
            arr[int(gb.oh * 0.96):] = 0
        ov.present(arr)

        fps_n += 1
        now = time.perf_counter()
        if now - fps_t > 3:
            print(f"fps {fps_n/(now-fps_t):.1f}", flush=True)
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
        USER32.MessageBoxW(
            0,
            f"启动失败：{exc}\n\n请先启动 BBCF 并进入训练模式（1P Izanami / 2P Noel），\n"
            "并确认已经用 install_stage.bat 安装过绿色训练场景。",
            "BBCF Pet",
            0x10,
        )
