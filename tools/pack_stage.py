"""Write a valid BBCF .pac with solid-colour stage textures (proper serializer)."""
import os
import shutil
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(__file__))
from bbcf import parse_pac  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME_BG = r"D:\Steam\steamapps\common\BlazBlue Centralfiction\data\BG\main_cf"
PAC = "bg_training_2_img.pac"
BACKUP = os.path.join(ROOT, "bg_backup")
WORK = os.path.join(ROOT, "tmpbg3")


def pad_excess(n, step):
    rem = n % step
    return step if rem == 0 else step - rem


def pad_plain(n, step):
    rem = n % step
    return 0 if rem == 0 else step - rem


def solid_dds(raw, color=(0, 255, 0)):
    h, w = struct.unpack_from("<II", raw, 12)
    fourcc = raw[84:88]
    r, g, b = color
    c = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
    out = bytearray(raw[:128])
    bw, bh = max(1, w // 4), max(1, h // 4)
    n = bw * bh
    if fourcc == b"DXT1":
        out += struct.pack("<HHI", c, c, 0) * n
    elif fourcc == b"DXT5":
        blk = bytes([255, 255, 0, 0, 0, 0, 0, 0]) + struct.pack("<HHI", c, c, 0)
        out += blk * n
    else:
        raise ValueError(f"unsupported {fourcc}")
    return bytes(out)


def build_pac(entries, string_size, unknown=1):
    count = len(entries)
    data_start = 0x20 + count * (string_size + 12 + pad_excess(string_size + 12, 0x10))
    body = bytearray()
    offsets = []
    for e in entries:
        offsets.append(len(body))
        body += e["data"]
        body += b"\0" * pad_plain(len(e["data"]), 0x10)
    total = data_start + len(body)
    out = bytearray()
    out += b"FPAC"
    out += struct.pack("<IIIII", data_start, total, count, unknown, string_size)
    out += b"\0" * 8
    for e, off in zip(entries, offsets):
        name = e["name"].encode("utf-8")[: string_size]
        out += name + b"\0" * (string_size - len(name))
        out += struct.pack("<III", e["id"], off, len(e["data"]))
        out += b"\0" * pad_excess(string_size + 12, 0x10)
    assert len(out) == data_start, (len(out), data_start)
    out += body
    assert len(out) == total
    return bytes(out)


COLORS = {"green": (0, 255, 0), "magenta": (255, 0, 255), "cyan": (0, 255, 255)}


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "green"
    color = COLORS.get(name)
    if color is None and len(name) == 6:
        color = tuple(int(name[i:i + 2], 16) for i in (0, 2, 4))
    if color is None:
        sys.exit(f"unknown color {name}; use green|magenta|cyan|RRGGBB")
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(BACKUP, exist_ok=True)
    for f in ("bg_training_2.pac", "bg_training_2_img.pac", "bg_training_2_vtx.pac"):
        if not os.path.exists(os.path.join(BACKUP, f)):
            shutil.copy2(os.path.join(GAME_BG, f), os.path.join(BACKUP, f))
    orig = open(os.path.join(BACKUP, PAC), "rb").read()
    uncompressed = zlib.decompress(orig[16:]) if orig.startswith(b"DFASFPAC") else orig
    string_size = struct.unpack_from("<I", uncompressed, 20)[0]
    unknown = struct.unpack_from("<I", uncompressed, 16)[0]
    entries = [{"name": e.name, "id": i, "data": e.contents}
               for i, e in enumerate(parse_pac(orig))]
    changed = 0
    for e in entries:
        if e["name"].lower().endswith(".dds") and len(e["data"]) > 128:
            e["data"] = solid_dds(e["data"], color)
            changed += 1
    pac = build_pac(entries, string_size, unknown)
    payload = b"DFASFPAC" + struct.pack("<II", len(pac), len(zlib.compress(pac, 9))) + zlib.compress(pac, 9)
    fname = "bg_training_2_img.pac" if name == "green" else f"bg_training_2_img_{name}.pac"
    out = os.path.join(ROOT, "stage_mod", fname)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "wb").write(payload)
    print(f"built {out}: {len(payload)} bytes, {changed} textures, entries={len(entries)}")
    # self check
    chk = parse_pac(payload)
    print("reparse ok, sizes:", [len(e.contents) for e in chk])
    return 0


if __name__ == "__main__":
    sys.exit(main())
