"""Generate tiny synthetic FLAC+FLAC-Vorbis-Comment fixtures for library-guard tests.

Only test assets live here. STREAMINFO is valid enough for mutagen; bytes after the
last metadata block are deterministic pseudo-audio (not decodable), which is what the
lossless-tail tests hash.

Layout of fixtures/flac_library/ (see docs/flac-spec.md):
  Artist — Album/01_clean.flac        already canonical -> ok, no changes
  Artist — Album/02_fix.flac          fixable: artist/date/title/track/disc/mb
  Artist — Album/03_lowercase.flac    fixable: lowercase/mixed key spelling preserved
  Artist — Album/06_no_padding.flac    fixable, VC grows, no PADDING -> audio offset +1
  Singles/8. Artist - Title.flac      empty ALBUM/TITLE, missing DATE/DISCNUMBER/ALBUMARTIST/MB
  Singles/07_empty_artist.flac        no ARTIST/ALBUMARTIST -> warnings only, no mb invented
  Singles/05_broken_magic.flac        unreadable: no fLaC magic
  Singles/05_broken_truncated.flac    unreadable: metadata block overruns file
  Singles/05_broken_no_vc.flac        unsupported: valid FLAC without VORBIS_COMMENT
  Singles/05_broken_vc_len.flac       unreadable: comment length overruns VC block
  Singles/05_broken_dup_artist.flac   unsupported: duplicate ARTIST key
  manifest.json                       expected status/changes/block layout/hashes
"""
from __future__ import annotations

import hashlib
import json
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "flac_library"
VENDOR = b"library-guard-flac-fixtures 0.1"

BLOCK_STREAMINFO = 0
BLOCK_PADDING = 1
BLOCK_APPLICATION = 2
BLOCK_SEEKTABLE = 3
BLOCK_VORBIS_COMMENT = 4
BLOCK_CUESHEET = 5
BLOCK_PICTURE = 6
BLOCK_NAMES = {
    0: "STREAMINFO", 1: "PADDING", 2: "APPLICATION", 3: "SEEKTABLE",
    4: "VORBIS_COMMENT", 5: "CUESHEET", 6: "PICTURE",
}


def mb_album_id(album_artist: str, album: str) -> str:
    digest = hashlib.md5(f"{album_artist.strip().lower()}---{album.strip().lower()}".encode("utf-8")).hexdigest()
    return f"{digest[:8]}-{digest[8:12]}-{digest[12:16]}-{digest[16:20]}-{digest[20:]}"


def streaminfo(total_samples: int = 441000, sample_rate: int = 44100,
               channels: int = 2, bits_per_sample: int = 16,
               md5: bytes = b"\x00" * 16) -> bytes:
    assert len(md5) == 16
    packed = ((sample_rate & 0xFFFFF) << 44) | (((channels - 1) & 0x7) << 41) | (((bits_per_sample - 1) & 0x1F) << 36) | (total_samples & 0xFFFFFFFFF)
    return struct.pack(">HH", 4096, 4096) + b"\x00\x00\x00" + b"\x00\x00\x00" + struct.pack(">Q", packed) + md5


def vorbis_comment(vendor: bytes, comments: list[tuple[bytes, bytes]]) -> bytes:
    out = bytearray()
    out += struct.pack("<I", len(vendor))
    out += vendor
    out += struct.pack("<I", len(comments))
    for key, value in comments:
        raw = key + b"=" + value
        out += struct.pack("<I", len(raw))
        out += raw
    return bytes(out)


def picture(mime: bytes = b"image/jpeg", pic_type: int = 3, desc: bytes = b"",
            width: int = 1, height: int = 1, depth: int = 24, colors: int = 0,
            data: bytes = b"\xff\xd8\xff\xe0library-guard-fixture\xff\xd9") -> bytes:
    out = bytearray()
    out += struct.pack(">I", pic_type)
    out += struct.pack(">I", len(mime)) + mime
    out += struct.pack(">I", len(desc)) + desc
    out += struct.pack(">IIII", width, height, depth, colors)
    out += struct.pack(">I", len(data)) + data
    return bytes(out)


def seektable() -> bytes:
    # One placeholder seek point (sample=0xFF..FF, offset=0, frame_samples=0).
    return struct.pack(">QQH", 0xFFFFFFFFFFFFFFFF, 0, 0)


def application() -> bytes:
    return b"LGT1" + b"\x01\x02\x03"


def pseudo_audio(seed: int, length: int = 256) -> bytes:
    out = bytearray()
    x = (seed * 2654435761 + 17) & 0xFFFFFFFF
    for i in range(length):
        x = (x * 1664525 + 1013904223) & 0xFFFFFFFF
        out.append((x >> 16) & 0xFF)
    return bytes(out)


def build_flac(blocks: list[tuple[int, bytes]], audio: bytes) -> bytes:
    out = bytearray(b"fLaC")
    for i, (btype, body) in enumerate(blocks):
        last = 0x80 if i == len(blocks) - 1 else 0
        out += bytes([last | btype]) + len(body).to_bytes(3, "big") + body
    out += audio
    return bytes(out)


def layout(blocks: list[tuple[int, bytes]]) -> list[dict]:
    out = []
    for i, (btype, body) in enumerate(blocks):
        out.append({"type": BLOCK_NAMES.get(btype, str(btype)), "length": len(body), "last": i == len(blocks) - 1})
    return out


MANIFEST: dict[str, dict] = {}


def write(rel: str, data: bytes, expected: dict, blocks: list[tuple[int, bytes]] | None = None, audio: bytes | None = None) -> None:
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    entry = {"file": rel, "size": len(data)}
    entry.update(expected)
    if blocks is not None and audio is not None:
        offset = 4 + sum(4 + len(body) for _, body in blocks)
        # sanity: metadata offset matches serialized bytes
        assert data[offset:] == audio
        entry["blocks"] = layout(blocks)
        entry["audio_offset"] = offset
        entry["audio_tail_len"] = len(audio)
        entry["audio_tail_sha256"] = hashlib.sha256(audio).hexdigest()
    MANIFEST[rel] = entry
    print(f"{rel}: {len(data)} bytes, expected {expected.get('expected_status')}")


def comments_bytes(pairs: list[tuple[str, str]]) -> list[tuple[bytes, bytes]]:
    return [(k.encode("utf-8"), v.encode("utf-8")) for k, v in pairs]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if ROOT.exists():
        shutil.rmtree(ROOT)
    ROOT.mkdir(parents=True)

    # 1) 01_clean.flac — canonical tags, must be a no-op.
    mb_clean = mb_album_id("OG Buda", "FREERIO 3")
    c01 = comments_bytes([
        ("ARTIST", "OG Buda"),
        ("ALBUMARTIST", "OG Buda"),
        ("ALBUM", "FREERIO 3"),
        ("TITLE", "404Error"),
        ("TRACKNUMBER", "7"),
        ("DISCNUMBER", "1/1"),
        ("DATE", "2024"),
        ("MUSICBRAINZ_ALBUMID", mb_clean),
        ("GENRE", "Hip-Hop"),
        ("LYRICS", "line one\nline two"),
    ])
    blocks = [
        (BLOCK_STREAMINFO, streaminfo()),
        (BLOCK_SEEKTABLE, seektable()),
        (BLOCK_VORBIS_COMMENT, vorbis_comment(VENDOR, c01)),
        (BLOCK_PICTURE, picture(desc=b"cover")),
        (BLOCK_PADDING, b"\x00" * 128),
    ]
    audio = pseudo_audio(1)
    write("Artist — Album/01_clean.flac", build_flac(blocks, audio),
          {"expected_status": "ok", "expected_error": "", "expected_issues": [], "expected_warnings": [],
           "expected_changes": [], "format": "flac", "id3_version": ""},
          blocks, audio)

    # 2) 02_fix.flac — every fixable rule; extra fields + duplicate genre + blocks preserved.
    mb_02 = mb_album_id("og buda", "FREERIO 3")
    lyrics_02 = "первая строка\n  вторая строка с пробелами  "
    c02 = comments_bytes([
        ("albumartist", "og buda"),
        ("album", "FREERIO 3"),
        ("artist", "i61/tuborosho"),
        ("title", "7. 404Error"),
        ("discnumber", ""),
        ("date", "2026-12-25"),
        ("musicbrainz_albumid", "00000000-0000-0000-0000-000000000000"),
        ("lyrics", lyrics_02),
        ("genre", "Hip-Hop"),
        ("genre", "Cloud Rap"),
        ("replaygain_track_gain", "-5.50 dB"),
        ("acoustid_id", "11111111-2222-3333-4444-555555555555"),
        ("MY_CUSTOM_KEY", " keep this value "),
    ])
    blocks = [
        (BLOCK_STREAMINFO, streaminfo()),
        (BLOCK_SEEKTABLE, seektable()),
        (BLOCK_APPLICATION, application()),
        (BLOCK_VORBIS_COMMENT, vorbis_comment(VENDOR, c02)),
        (BLOCK_PICTURE, picture(desc=b"cover", data=b"\x89PNG\r\n\x1a\nFAKEPNG")),
        (BLOCK_PADDING, b"\x00" * 512),
    ]
    audio = pseudo_audio(2)
    write("Artist — Album/02_fix.flac", build_flac(blocks, audio),
          {"expected_status": "fixable", "expected_error": "",
           "expected_issues": ["artist_needs_norm", "date_non_year", "title_leading_number", "disc_empty", "mb_id_mismatch"],
           "expected_warnings": [],
           "expected_changes": [
               {"frame": "artist", "before": "i61/tuborosho", "after": "i61 / tuborosho"},
               {"frame": "date", "before": "2026-12-25", "after": "2026"},
               {"frame": "title", "before": "7. 404Error", "after": "404Error"},
               {"frame": "TRACKNUMBER", "before": "", "after": "7"},
               {"frame": "discnumber", "before": "", "after": "1/1"},
               {"frame": "musicbrainz_albumid", "before": "00000000-0000-0000-0000-000000000000", "after": mb_02},
           ],
           "format": "flac", "id3_version": "",
           "preserve": ["lyrics", "genre(x2)", "replaygain_track_gain", "acoustid_id", "MY_CUSTOM_KEY", "PICTURE", "SEEKTABLE", "APPLICATION", "PADDING size", "audio tail"]},
          blocks, audio)

    # 3) 03_lowercase.flac — lowercase/mixed-case keys; spelling must stay as-is.
    mb_03 = mb_album_id("OG Buda", "FREERIO 3")
    c03 = comments_bytes([
        ("artist", "OG Buda"),
        ("AlbumArtist", "OG Buda"),
        ("album", "FREERIO 3"),
        ("title", "404Error"),
        ("tracknumber", "7"),
        ("discnumber", "1/1"),
        ("date", "2019-03-04"),
        ("musicbrainz_albumid", "11111111-1111-1111-1111-111111111111"),
    ])
    blocks = [
        (BLOCK_STREAMINFO, streaminfo()),
        (BLOCK_VORBIS_COMMENT, vorbis_comment(VENDOR, c03)),
        (BLOCK_PICTURE, picture()),
        (BLOCK_PADDING, b"\x00" * 128),
    ]
    audio = pseudo_audio(3)
    write("Artist — Album/03_lowercase.flac", build_flac(blocks, audio),
          {"expected_status": "fixable", "expected_error": "",
           "expected_issues": ["date_non_year", "mb_id_mismatch"], "expected_warnings": [],
           "expected_changes": [
               {"frame": "date", "before": "2019-03-04", "after": "2019"},
               {"frame": "musicbrainz_albumid", "before": "11111111-1111-1111-1111-111111111111", "after": mb_03},
           ],
           "format": "flac", "id3_version": "",
           "preserve": ["key spelling (artist, AlbumArtist, album, title, tracknumber, discnumber, date, musicbrainz_albumid)", "PICTURE", "audio tail"]},
          blocks, audio)

    # 4) 06_no_padding.flac — no PADDING block; VC is last block and grows by 4 bytes.
    mb_06 = mb_album_id("A", "Singles")
    c06 = comments_bytes([
        ("ARTIST", "A;B"),
        ("ALBUMARTIST", "A"),
        ("ALBUM", "Singles"),
        ("TITLE", "Hello"),
        ("TRACKNUMBER", "1"),
        ("DISCNUMBER", "0"),
        ("DATE", "2024"),
        ("MUSICBRAINZ_ALBUMID", mb_06),
    ])
    blocks = [
        (BLOCK_STREAMINFO, streaminfo()),
        (BLOCK_VORBIS_COMMENT, vorbis_comment(VENDOR, c06)),
    ]
    audio = pseudo_audio(6)
    write("Artist — Album/06_no_padding.flac", build_flac(blocks, audio),
          {"expected_status": "fixable", "expected_error": "",
           "expected_issues": ["artist_needs_norm", "disc_empty"], "expected_warnings": [],
           "expected_changes": [
               {"frame": "ARTIST", "before": "A;B", "after": "A / B"},
               {"frame": "DISCNUMBER", "before": "0", "after": "1/1"},
           ],
           "format": "flac", "id3_version": "",
           "expected_audio_offset_after": None,  # filled below
           "expected_audio_offset_delta": 4,
           "preserve": ["STREAMINFO bytes", "no PADDING added", "VC stays last block", "audio tail bytes"]},
          blocks, audio)
    MANIFEST["Artist — Album/06_no_padding.flac"]["expected_audio_offset_after"] = MANIFEST["Artist — Album/06_no_padding.flac"]["audio_offset"] + 4

    # 5) Singles/8. Artist - Title.flac — empty ALBUM/TITLE, missing DATE/DISCNUMBER/ALBUMARTIST/MB.
    mb_04 = mb_album_id("AC/DC", "Singles")
    c04 = comments_bytes([
        ("ARTIST", "AC/DC"),
        ("TITLE", ""),
        ("GENRE", "Rock"),
    ])
    blocks = [
        (BLOCK_STREAMINFO, streaminfo()),
        (BLOCK_VORBIS_COMMENT, vorbis_comment(VENDOR, c04)),
        (BLOCK_PICTURE, picture()),
        (BLOCK_PADDING, b"\x00" * 128),
    ]
    audio = pseudo_audio(4)
    write("Singles/8. Artist - Title.flac", build_flac(blocks, audio),
          {"expected_status": "fixable", "expected_error": "",
           "expected_issues": ["album_empty", "title_empty", "disc_empty", "mb_id_missing"],
           "expected_warnings": ["missing_year"],
           "expected_changes": [
               {"frame": "ALBUM", "before": "", "after": "Singles"},
               {"frame": "TITLE", "before": "", "after": "Title"},
               {"frame": "DISCNUMBER", "before": "", "after": "1/1"},
               {"frame": "MUSICBRAINZ_ALBUMID", "before": "", "after": mb_04},
           ],
           "format": "flac", "id3_version": "",
           "preserve": ["ARTIST=AC/DC unchanged", "GENRE=Rock", "no DATE key added", "no ALBUMARTIST key added", "audio tail"]},
          blocks, audio)

    # 6) Singles/07_empty_artist.flac — both ARTIST and ALBUMARTIST empty -> warning only, no mb id invented.
    c07 = comments_bytes([
        ("ALBUM", "Singles"),
        ("TITLE", "No Artist Track"),
        ("TRACKNUMBER", "1"),
        ("DISCNUMBER", "1"),
        ("DATE", "2024"),
        ("GENRE", "Test"),
    ])
    blocks = [
        (BLOCK_STREAMINFO, streaminfo()),
        (BLOCK_VORBIS_COMMENT, vorbis_comment(VENDOR, c07)),
        (BLOCK_PADDING, b"\x00" * 32),
    ]
    audio = pseudo_audio(7)
    write("Singles/07_empty_artist.flac", build_flac(blocks, audio),
          {"expected_status": "ok", "expected_error": "",
           "expected_issues": [], "expected_warnings": ["missing_artist", "missing_album_artist"],
           "expected_changes": [], "format": "flac", "id3_version": "",
           "preserve": ["no MUSICBRAINZ_ALBUMID key added", "no ARTIST/ALBUMARTIST keys added", "audio tail"]},
          blocks, audio)

    # 7) Broken/unsupported cases.
    bad = b"not a FLAC file\n" + b"\x00" * 64
    write("Singles/05_broken_magic.flac", bad,
          {"expected_status": "unreadable", "expected_error": "not a FLAC file (missing fLaC magic)",
           "expected_issues": [], "expected_warnings": [], "expected_changes": [], "format": "flac", "id3_version": ""})

    trunc = b"fLaC" + bytes([BLOCK_STREAMINFO]) + (34).to_bytes(3, "big") + b"\x00" * 10
    write("Singles/05_broken_truncated.flac", trunc,
          {"expected_status": "unreadable", "expected_error": "metadata block overruns file",
           "expected_issues": [], "expected_warnings": [], "expected_changes": [], "format": "flac", "id3_version": ""})

    blocks = [
        (BLOCK_STREAMINFO, streaminfo()),
        (BLOCK_PADDING, b"\x00" * 32),
    ]
    audio = pseudo_audio(8)
    write("Singles/05_broken_no_vc.flac", build_flac(blocks, audio),
          {"expected_status": "unsupported", "expected_error": "missing VORBIS_COMMENT block",
           "expected_issues": [], "expected_warnings": [], "expected_changes": [], "format": "flac", "id3_version": ""},
          blocks, audio)

    # VORBIS_COMMENT block length is 16, inner comment length says 50 (overruns block).
    vc_body = struct.pack("<I", 4) + b"test" + struct.pack("<I", 1) + struct.pack("<I", 50)
    assert len(vc_body) == 16
    blocks = [
        (BLOCK_STREAMINFO, streaminfo()),
        (BLOCK_VORBIS_COMMENT, vc_body),
    ]
    audio = pseudo_audio(9)
    write("Singles/05_broken_vc_len.flac", build_flac(blocks, audio),
          {"expected_status": "unreadable", "expected_error": "Vorbis comment 0 overruns VORBIS_COMMENT block",
           "expected_issues": [], "expected_warnings": [], "expected_changes": [], "format": "flac", "id3_version": ""},
          blocks, audio)

    # Two ARTIST comments -> duplicate target key -> unsupported.
    cdup = comments_bytes([
        ("ARTIST", "A"),
        ("ARTIST", "B"),
        ("ALBUMARTIST", "A"),
        ("ALBUM", "Singles"),
        ("TITLE", "Dup"),
        ("TRACKNUMBER", "1"),
        ("DISCNUMBER", "1"),
        ("DATE", "2024"),
        ("MUSICBRAINZ_ALBUMID", mb_album_id("A", "Singles")),
    ])
    blocks = [
        (BLOCK_STREAMINFO, streaminfo()),
        (BLOCK_VORBIS_COMMENT, vorbis_comment(VENDOR, cdup)),
        (BLOCK_PADDING, b"\x00" * 32),
    ]
    audio = pseudo_audio(10)
    write("Singles/05_broken_dup_artist.flac", build_flac(blocks, audio),
          {"expected_status": "unsupported", "expected_error": "duplicate VORBIS_COMMENT key: ARTIST",
           "expected_issues": [], "expected_warnings": [], "expected_changes": [], "format": "flac", "id3_version": ""},
          blocks, audio)

    (ROOT / "manifest.json").write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"manifest.json: {len(MANIFEST)} entries")


if __name__ == "__main__":
    main()
