"""Parsers for BlazBlue Centralfiction .pac / .hip / .hpl files.

Format reference: https://github.com/super-continent/arcsys (MIT), by Pangaea.
Reimplemented in Python so the desktop-pet build only needs Python + Pillow.
"""
from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass

MAGIC_PAC = b"FPAC"
MAGIC_PAC_COMPRESSED = b"DFASFPAC"
MAGIC_HIP = b"HIP\0"
MAGIC_HPL = b"HPAL"


def _u32(b: bytes, o: int) -> int:
    return struct.unpack_from("<I", b, o)[0]


def _pad_plain(n: int, step: int) -> int:
    rem = n % step
    return 0 if rem == 0 else step - rem


def _pad_excess(n: int, step: int) -> int:
    rem = n % step
    return step if rem == 0 else step - rem


def decompress_pac(data: bytes) -> bytes:
    if not data.startswith(MAGIC_PAC_COMPRESSED):
        return data
    return zlib.decompress(data[16:])


@dataclass
class PacEntry:
    name: str
    contents: bytes


def parse_pac(data: bytes) -> list[PacEntry]:
    raw = decompress_pac(data)
    if raw[:4] != MAGIC_PAC:
        raise ValueError("not a BBCF pac (bad magic)")
    data_start = _u32(raw, 4)
    file_count = _u32(raw, 12)
    string_size = _u32(raw, 20)

    pos = 0x20
    meta: list[tuple[str, int]] = []
    for _ in range(file_count):
        name = raw[pos : pos + string_size].split(b"\0", 1)[0].decode("utf-8", "replace")
        size = _u32(raw, pos + string_size + 8)
        pos += string_size + 12
        pos += _pad_excess(string_size + 12, 0x10)
        meta.append((name, size))
    # sanity: metas should end exactly at data_start
    assert pos == data_start, f"pac meta end 0x{pos:x} != data start 0x{data_start:x}"

    entries: list[PacEntry] = []
    p = data_start
    for name, size in meta:
        entries.append(PacEntry(name, raw[p : p + size]))
        p += size + _pad_plain(size, 0x10)
    return entries


PAL_CHANNELS = ("b", "g", "r", "a")


@dataclass
class Hip:
    version: int
    width: int
    height: int
    x_offset: int
    y_offset: int
    encoding: int
    rgba: bytes | None = None
    idx: bytes | None = None
    palette: list[bytes] | None = None


def parse_hip(data: bytes) -> Hip:
    if data[:4] != MAGIC_HIP:
        raise ValueError("not a BBCF hip (bad magic)")
    version = _u32(data, 4)
    palette_size = _u32(data, 12)
    tex_w = _u32(data, 16)
    tex_h = _u32(data, 20)
    encoding = data[24]
    extra_size = _u32(data, 28)

    pos = 0x20
    width, height = tex_w, tex_h
    x_off = y_off = 0
    if extra_size >= 0x10:
        width = _u32(data, pos)
        height = _u32(data, pos + 4)
        x_off = _u32(data, pos + 8)
        y_off = _u32(data, pos + 12)
        pos += extra_size

    npx = width * height
    if encoding == 0x01:  # palette indexed, run-length encoded
        palette = []
        base = pos
        for i in range(palette_size):
            b, g, r, a = data[base + i * 4 : base + i * 4 + 4]
            palette.append(bytes((r, g, b, a)))
        pos = base + palette_size * 4
        idx = bytearray()
        while len(idx) < npx:
            v, run = data[pos], data[pos + 1]
            pos += 2
            if run == 0:
                break
            if len(idx) + run > npx:
                run = npx - len(idx)
            idx.extend(bytes([v]) * run)
        if len(idx) < npx:
            idx.extend(bytes(npx - len(idx)))
        return Hip(version, width, height, x_off, y_off, encoding, None, bytes(idx), palette)

    if encoding == 0x10:  # ARGB run encoded: a,r,g,b,run
        out = bytearray()
        while len(out) < npx * 4:
            a, r, g, b, run = data[pos : pos + 5]
            pos += 5
            if run == 0:
                break
            if len(out) + run * 4 > npx * 4:
                run = (npx * 4 - len(out)) // 4
            out.extend(bytes((r, g, b, a)) * run)
        out.extend(bytes(npx * 4 - len(out)))
        return Hip(version, width, height, x_off, y_off, encoding, bytes(out))

    if encoding == 0x04:  # luma16 run encoded
        out = bytearray()
        while len(out) < npx * 4:
            value, run = struct.unpack_from("<H", data, pos)[0], data[pos + 2]
            pos += 3
            if run == 0:
                break
            v = value >> 8
            if len(out) + run * 4 > npx * 4:
                run = (npx * 4 - len(out)) // 4
            out.extend(bytes((v, v, v, 255)) * run)
        out.extend(bytes(npx * 4 - len(out)))
        return Hip(version, width, height, x_off, y_off, encoding, bytes(out))

    raise ValueError(f"unknown hip encoding 0x{encoding:02x}")


def hip_to_pil(hip: Hip, palette: list[bytes] | None = None):
    """Render a hip to an RGBA PIL image.

    ``palette`` overrides the embedded palette (BBCF ships real character
    palettes in char_XX_pal.pac; the palette embedded in the .hip is a debug
    placeholder).  The background key colour (0,255,0) is made transparent.
    """
    from PIL import Image
    import numpy as np

    if hip.idx is not None:
        pal = palette or hip.palette or []
        flat = []
        for c in pal[:256]:
            flat.extend(c[:3])
        flat.extend([0, 0, 0] * (256 - len(flat) // 3))
        im = Image.frombytes("P", (hip.width, hip.height), hip.idx)
        im.putpalette(flat)
        rgba = np.array(im.convert("RGBA"))
        # palette index 0 is the transparent/background key for BBCF chips
        rgba[np.frombuffer(hip.idx, dtype=np.uint8).reshape(hip.height, hip.width) == 0] = (0, 0, 0, 0)
        rgba[rgba[:, :, 3] == 0] = (0, 0, 0, 0)
        return Image.fromarray(rgba, "RGBA")
    if hip.rgba is not None:
        return Image.frombytes("RGBA", (hip.width, hip.height), hip.rgba)
    raise ValueError("hip has no image data")


def parse_hpl(data: bytes) -> list[bytes]:
    if data[:4] != MAGIC_HPL:
        raise ValueError("not a BBCF hpl")
    count = _u32(data, 12)
    colors = []
    for i in range(count):
        b, g, r, a = data[0x20 + i * 4 : 0x20 + i * 4 + 4]
        colors.append(bytes((r, g, b, a)))
    return colors
