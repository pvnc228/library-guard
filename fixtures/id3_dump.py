"""Independent ID3v2.3/2.4 dumper used as test oracle.

Usage: python id3_dump.py <file.mp3> [<file2.mp3> ...]
Prints JSON per file: version, declared size, frames, audio bytes after tag.
"""
import json
import sys
from pathlib import Path


def synchsafe(b: bytes) -> int:
    if any(x & 0x80 for x in b):
        raise ValueError("invalid synchsafe byte")
    return (b[0] << 21) | (b[1] << 14) | (b[2] << 7) | b[3]


def decode_text(payload: bytes) -> str:
    enc = payload[0]
    raw = payload[1:]
    if enc == 0:
        return raw.decode("latin-1")
    if enc == 1:
        return raw.decode("utf-16")
    if enc == 2:
        return raw.decode("utf-16-be")
    if enc == 3:
        return raw.decode("utf-8")
    raise ValueError(f"bad encoding {enc}")


def split_term(payload: bytes, encoding: int):
    if encoding in (1, 2):
        i = 0
        while i + 1 < len(payload):
            if payload[i : i + 2] == b"\x00\x00":
                return payload[:i], payload[i + 2 :]
            i += 2
        return payload, b""
    i = payload.find(b"\x00")
    if i < 0:
        return payload, b""
    return payload[:i], payload[i + 1 :]


def parse(path: Path) -> dict:
    data = path.read_bytes()
    out = {"file": str(path), "size": len(data)}
    if len(data) < 10 or data[:3] != b"ID3":
        out["id3"] = None
        return out
    major, rev, flags = data[3], data[4], data[5]
    size = synchsafe(data[6:10])
    out["id3"] = {"major": major, "rev": rev, "flags": flags, "tag_size": size}
    if flags & 0x80:
        out["id3"]["unsync"] = True
    if flags & 0x40:
        # extended header: skip it
        ext_size = struct_size = int.from_bytes(data[10:14], "big")
        start = 10 + (synchsafe(data[10:14]) if major == 4 else ext_size)
    else:
        start = 10
    end = 10 + size
    out["tag_end"] = end
    out["audio_size"] = len(data) - end
    frames = []
    pos = start
    while pos + 10 <= end:
        fid = data[pos : pos + 4]
        if fid == b"\x00\x00\x00\x00" or not fid.strip(b"\x00"):
            break
        raw_size = data[pos + 4 : pos + 8]
        if major == 4:
            fsize = synchsafe(raw_size)
        else:
            fsize = int.from_bytes(raw_size, "big")
        fflags = data[pos + 8 : pos + 10]
        body = data[pos + 10 : pos + 10 + fsize]
        if pos + 10 + fsize > end:
            frames.append({"id": fid.decode("latin-1"), "error": "frame overruns tag"})
            break
        entry = {"id": fid.decode("latin-1"), "size": fsize, "flags": fflags.hex()}
        if fid.startswith(b"T") and fid != b"TXXX":
            entry["value"] = decode_text(body)
        elif fid == b"TXXX":
            enc = body[0]
            desc, rest = split_term(body[1:], enc)
            entry["desc"] = decode_text(bytes([enc]) + desc)
            entry["value"] = decode_text(bytes([enc]) + rest)
        elif fid == b"USLT":
            enc = body[0]
            lang = body[1:4].decode("latin-1")
            desc, rest = split_term(body[4:], enc)
            entry["lang"] = lang
            entry["desc"] = decode_text(bytes([enc]) + desc)
            entry["value"] = decode_text(bytes([enc]) + rest)
        elif fid == b"APIC":
            enc = body[0]
            mime, rest = split_term(body[1:], 0)
            pic_type = rest[0] if rest else None
            rest2 = rest[1:] if rest else b""
            desc, img = split_term(rest2, enc)
            entry["mime"] = mime.decode("latin-1")
            entry["pic_type"] = pic_type
            entry["desc"] = decode_text(bytes([enc]) + desc)
            entry["image_len"] = len(img)
            entry["image_hex"] = img.hex()
        elif fid == b"PRIV":
            owner, rest = split_term(body, 0)
            entry["owner"] = owner.decode("latin-1")
            entry["data_hex"] = rest.hex()
        frames.append(entry)
        pos += 10 + fsize
    out["frames"] = frames
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for arg in sys.argv[1:]:
        print(json.dumps(parse(Path(arg)), ensure_ascii=False, indent=2))
