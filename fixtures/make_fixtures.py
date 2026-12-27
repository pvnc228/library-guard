"""Generate tiny synthetic MP3+ID3v2 fixtures for library-guard tests.

Only test assets live here; audio is 3 silent MPEG-1 Layer III frames.
"""
from pathlib import Path
import hashlib
import struct

ROOT = Path(__file__).resolve().parent / "library"


def synchsafe(n: int) -> bytes:
    return bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])


def frame(version: int, fid: str, data: bytes) -> bytes:
    size = synchsafe(len(data)) if version == 4 else struct.pack(">I", len(data))
    return fid.encode("ascii") + size + b"\x00\x00" + data


def text_payload(text: str, encoding: int) -> bytes:
    if encoding == 3:
        return b"\x03" + text.encode("utf-8")
    if encoding == 1:
        return b"\x01" + b"\xfe\xff" + text.encode("utf-16-be")
    return b"\x00" + text.encode("latin-1")


def terminator(encoding: int) -> bytes:
    return b"\x00\x00" if encoding in (1, 2) else b"\x00"


def txxx_payload(desc: str, value: str, encoding: int) -> bytes:
    if encoding == 3:
        body = desc.encode("utf-8") + b"\x00" + value.encode("utf-8")
        return b"\x03" + body
    body = desc.encode("utf-16-be") + b"\x00\x00" + value.encode("utf-16-be")
    return b"\x01" + b"\xfe\xff" + body


def apic_payload(mime: str, pic_type: int, desc: str, img: bytes) -> bytes:
    return b"\x00" + mime.encode("ascii") + b"\x00" + bytes([pic_type]) + desc.encode("ascii") + b"\x00" + img


def uslt_payload(lang: str, desc: str, text: str) -> bytes:
    return b"\x03" + lang.encode("ascii") + desc.encode("utf-8") + b"\x00" + text.encode("utf-8")


def priv_payload(owner: str, data: bytes) -> bytes:
    return owner.encode("ascii") + b"\x00" + data


def build_tag(version: int, frames: list[bytes], padding: int = 16) -> bytes:
    body = b"".join(frames) + b"\x00" * padding
    return b"ID3" + bytes([version, 0, 0]) + synchsafe(len(body)) + body


def audio_frames(n: int = 3) -> bytes:
    # MPEG-1 Layer III, 128 kbps, 44.1 kHz, no padding: frame length 417 bytes.
    return (b"\xff\xfb\x90\x00" + b"\x00" * 413) * n


def mb_album_id(artist: str, album: str) -> str:
    digest = hashlib.md5((artist.lower() + "---" + album.lower()).encode("utf-8")).hexdigest()
    return f"{digest[:8]}-{digest[8:12]}-{digest[12:16]}-{digest[16:20]}-{digest[20:]}"


def write(rel: str, version: int, frames: list[bytes], audio: bool = True) -> None:
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (build_tag(version, frames) if version else b"") + (audio_frames() if audio else b"")
    path.write_bytes(data)
    print(f"{rel}: {len(data)} bytes, id3v2.{version}")


def main() -> None:
    # 1) v2.4 with UTF-8 tags, wrong mb id, APIC + USLT + unknown PRIV to preserve.
    write(
        "Artist — Album/01. Track One.mp3",
        4,
        [
            frame(4, "TPE1", text_payload("og buda / платина", 3)),
            frame(4, "TPE2", text_payload("og buda", 3)),
            frame(4, "TALB", text_payload("FREERIO 3", 3)),
            frame(4, "TIT2", text_payload("7. 404Error", 3)),
            frame(4, "TRCK", text_payload("7", 3)),
            frame(4, "TDRC", text_payload("2024", 3)),
            frame(4, "TXXX", txxx_payload("MusicBrainz Album Id", "00000000-0000-0000-0000-000000000000", 3)),
            frame(4, "APIC", apic_payload("image/jpeg", 3, "", b"\xff\xd8\xff\xd9")),
            frame(4, "USLT", uslt_payload("eng", "", "line one\nline two")),
            frame(4, "PRIV", priv_payload("library-guard-test", b"\x01\x02\x03")),
        ],
    )

    # 2) v2.3 with UTF-16 tags, leading number in title, no mb id.
    write(
        "Artist — Album/02. Сайфер.mp3",
        3,
        [
            frame(3, "TPE1", text_payload("OG Buda", 1)),
            frame(3, "TPE2", text_payload("OG Buda", 1)),
            frame(3, "TALB", text_payload("FREERIO 3", 1)),
            frame(3, "TIT2", text_payload("1111. Сайфер", 1)),
            frame(3, "TRCK", text_payload("2", 1)),
            frame(3, "TYER", text_payload("2024", 1)),
            frame(3, "APIC", apic_payload("image/png", 3, "", b"\x89PNG\r\n\x1a\n")),
            frame(3, "USLT", uslt_payload("rus", "", "строка")),
        ],
    )

    # 3) v2.4 single with missing year/track/mb id.
    write(
        "Singles/03_no_year.mp3",
        4,
        [
            frame(4, "TPE1", text_payload("SALUKI", 3)),
            frame(4, "TPE2", text_payload("SALUKI", 3)),
            frame(4, "TALB", text_payload("Singles", 3)),
            frame(4, "TIT2", text_payload("Властелин Калек", 3)),
        ],
    )

    # 4) normalized except for the missing TPOS; fix only adds TPOS=1/1.
    write(
        "Singles/04_clean.mp3",
        4,
        [
            frame(4, "TPE1", text_payload("OG Buda", 3)),
            frame(4, "TPE2", text_payload("OG Buda", 3)),
            frame(4, "TALB", text_payload("FREERIO 3", 3)),
            frame(4, "TIT2", text_payload("404Error", 3)),
            frame(4, "TRCK", text_payload("7", 3)),
            frame(4, "TDRC", text_payload("2024", 3)),
            frame(4, "TXXX", txxx_payload("MusicBrainz Album Id", mb_album_id("OG Buda", "FREERIO 3"), 3)),
            frame(4, "APIC", apic_payload("image/jpeg", 3, "", b"\xff\xd8\xff\xd9")),
        ],
    )

    # 5) audio-only file: no ID3 tag.
    write("No Tags.mp3", 0, [])

    # 6) FLAC magic header only: MVP scans but does not modify it.
    flac = ROOT / "Singles/06_not_mp3.flac"
    flac.parent.mkdir(parents=True, exist_ok=True)
    flac.write_bytes(b"fLaC" + b"\x80\x00\x00\x22" + b"\x00" * 34)
    print(f"Singles/06_not_mp3.flac: {flac.stat().st_size} bytes")


if __name__ == "__main__":
    main()
