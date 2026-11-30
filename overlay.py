"""Transparent, click-through, always-on-top Win32 layered window.

Shared by the live-capture desktop pet.  No game logic here.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt

import numpy as np

USER32 = ctypes.windll.user32
GDI32 = ctypes.windll.gdi32
KERNEL32 = ctypes.windll.kernel32

WS_POPUP = 0x80000000
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
WM_HOTKEY = 0x0312


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
        ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", wt.BYTE), ("BlendFlags", wt.BYTE),
                ("SourceConstantAlpha", wt.BYTE), ("AlphaFormat", wt.BYTE)]


WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_longlong, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
hinst = KERNEL32.GetModuleHandleW(None)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HANDLE),
        ("hCursor", wt.HANDLE), ("hbrBackground", wt.HANDLE), ("lpszMenuName", wt.LPCWSTR),
        ("lpszClassName", wt.LPCWSTR),
    ]


class Overlay:
    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.pos = (0, 0)
        self.visible = True
        self.on_hotkey = None
        self._proc = WNDPROC(self._wndproc)

        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.lpszClassName = "BBCFPetOverlay"
        wc.hCursor = USER32.LoadCursorW(0, 32512)
        USER32.RegisterClassW(ctypes.byref(wc))

        ex = WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT
        self.hwnd = USER32.CreateWindowExW(ex, "BBCFPetOverlay", "BBCF Pet", WS_POPUP,
                                          -3000, -3000, w, h, 0, 0, hinst, None)
        self.size = wt.SIZE(w, h)
        self.src_pt = wt.POINT(0, 0)

        self.bmi = BITMAPINFO()
        self.bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        self.bmi.bmiHeader.biWidth = w
        self.bmi.bmiHeader.biHeight = -h
        self.bmi.bmiHeader.biPlanes = 1
        self.bmi.bmiHeader.biBitCount = 32
        self.bmi.bmiHeader.biCompression = 0

        self.mem_dc = GDI32.CreateCompatibleDC(0)
        self.bits = ctypes.c_void_p()
        self.dib = GDI32.CreateDIBSection(self.mem_dc, ctypes.byref(self.bmi), 0,
                                          ctypes.byref(self.bits), None, 0)
        GDI32.SelectObject(self.mem_dc, self.dib)
        self.blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)

    def _wndproc(self, hwnd, msg, wp, lp):
        if msg == WM_HOTKEY:
            cb = getattr(self, "on_hotkey", None)
            if cb:
                cb(int(wp))
            return 0
        if msg == 0x0014:  # WM_ERASEBKGND
            return 1
        return USER32.DefWindowProcW(hwnd, msg, wp, lp)

    def register_hotkey(self, ident: int, vk: int, mods: int) -> bool:
        return bool(USER32.RegisterHotKey(self.hwnd, ident, mods, vk))

    def pump(self):
        msg = wt.MSG()
        while USER32.PeekMessageW(ctypes.byref(msg), 0, 0, 0, 1):
            USER32.TranslateMessage(ctypes.byref(msg))
            USER32.DispatchMessageW(ctypes.byref(msg))

    def place(self, x: int, y: int):
        self.pos = (x, y)
        USER32.SetWindowPos(self.hwnd, -1, x, y, self.w, self.h, 0x0010 | 0x0040)

    def show(self, visible: bool = True):
        self.visible = visible
        USER32.ShowWindow(self.hwnd, 8 if visible else 0)
        if visible:
            USER32.SetWindowPos(self.hwnd, -1, self.pos[0], self.pos[1], 0, 0,
                                0x0001 | 0x0002 | 0x0010)

    def present(self, bgra_premultiplied: np.ndarray):
        """bgra_premultiplied: (h, w, 4) uint8, top-down."""
        ctypes.memmove(self.bits, bgra_premultiplied.ctypes.data, self.w * self.h * 4)
        pt = wt.POINT(*self.pos)
        USER32.UpdateLayeredWindow(self.hwnd, 0, ctypes.byref(pt), ctypes.byref(self.size),
                                   self.mem_dc, ctypes.byref(self.src_pt), 0,
                                   ctypes.byref(self.blend), ULW_ALPHA)

    def present_dib(self):
        """Push the current DIB contents (caller drew/keyed it in place)."""
        pt = wt.POINT(*self.pos)
        USER32.UpdateLayeredWindow(self.hwnd, 0, ctypes.byref(pt), ctypes.byref(self.size),
                                   self.mem_dc, ctypes.byref(self.src_pt), 0,
                                   ctypes.byref(self.blend), ULW_ALPHA)

    def destroy(self):
        USER32.DestroyWindow(self.hwnd)
