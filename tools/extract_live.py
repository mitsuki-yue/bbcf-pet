"""Live-capture BBCF and cut the characters out by background subtraction.

The training stage is static, so a median of many frames is a clean plate.
Pixels that differ from it belong to characters / effects.  The top HUD strip
and bottom strip are cropped away.

Run:  python tools/extract_live.py out_prefix [seconds]
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

import numpy as np
from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32


class BIH(ctypes.Structure):
    _fields_ = [("s", wt.DWORD), ("w", wt.LONG), ("h", wt.LONG), ("p", wt.WORD),
                ("bc", wt.WORD), ("comp", wt.DWORD), ("si", wt.DWORD),
                ("x", wt.LONG), ("y", wt.LONG), ("cu", wt.DWORD), ("ci", wt.DWORD)]


class BI(ctypes.Structure):
    _fields_ = [("bmiHeader", BIH), ("bmiColors", wt.DWORD * 3)]


def find_window(part="BLAZBLUE"):
    res = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        n = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, n, 256)
        if part.lower() in n.value.lower():
            res.append((hwnd, n.value))
        return True

    u.EnumWindows(cb, 0)
    return res


def grab(hwnd):
    r = wt.RECT()
    u.GetClientRect(hwnd, ctypes.byref(r))
    w, h = r.right, r.bottom
    hdc = u.GetDC(hwnd)
    mem = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h)
    g.SelectObject(mem, bmp)
    g.BitBlt(mem, 0, 0, w, h, hdc, 0, 0, 0x00CC0020)
    bi = BI()
    bi.bmiHeader.s = ctypes.sizeof(BIH)
    bi.bmiHeader.w = w
    bi.bmiHeader.h = -h
    bi.bmiHeader.p = 1
    bi.bmiHeader.bc = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    arr = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 4)[:, :, [2, 1, 0]]
    g.DeleteObject(bmp)
    g.DeleteDC(mem)
    u.ReleaseDC(hwnd, hdc)
    return arr.copy()


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else "live"
    secs = float(sys.argv[2]) if len(sys.argv) > 2 else 4.0
    wins = find_window()
    if not wins:
        print("no window")
        return
    hwnd, title = wins[0]
    print("window", title, hwnd)
    frames = []
    t0 = time.time()
    last = 0
    while time.time() - t0 < secs:
        f = grab(hwnd)
        frames.append(f)
        if len(frames) > 40:
            frames.pop(0)
        if time.time() - last > 0.5:
            last = time.time()
            print("frames", len(frames), f.shape)
        time.sleep(1 / 30)
    stack = np.stack(frames)
    bg = np.median(stack, axis=0).astype(np.uint8)
    cur = frames[-1]
    diff = np.abs(cur.astype(np.int16) - bg.astype(np.int16)).max(axis=2)
    mask = diff > 26
    # crop the HUD strip
    h, w = mask.shape
    mask[: int(h * 0.20)] = False
    mask[int(h * 0.97):] = False
    rgba = np.dstack([cur, (mask * 255).astype(np.uint8)])
    Image.fromarray(bg).save(f"{prefix}_bg.png")
    Image.fromarray(cur).save(f"{prefix}_cur.png")
    Image.fromarray(rgba, "RGBA").save(f"{prefix}_cut.png")
    ys, xs = np.nonzero(mask)
    if len(xs):
        print("cut bbox", xs.min(), ys.min(), xs.max(), ys.max(), "pixels", len(xs))
    print("saved", prefix + "_*.png")


if __name__ == "__main__":
    main()
