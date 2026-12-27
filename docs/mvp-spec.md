# MP3 tags and album grouping

This guide describes the MP3 rules implemented in [id3.blood](../id3.blood) and [norm.blood](../norm.blood). The original design studied one local collection and its existing tagging scripts. Those scripts, their artist dictionary and the music server are **not dependencies**. The project also supports [FLAC](flac-spec.md).

## 1. Synthetic album ID

The rule groups releases by artist and album without considering year or edition. It can merge distinct releases with the same artist and title. It can also overwrite a real MusicBrainz release ID. Review the plan before applying.

1. Take the trimmed album artist (TPE2). When blank, use the final normalized track artist (TPE1).
2. Take the final album name (TALB), including the Singles fallback.
3. Trim and lowercase both values using Blood string functions, join them with three hyphens and compute MD5 over UTF-8 bytes.
4. Format the lowercase hex digest with hyphens after digits 8, 12, 16 and 20. This gives a UUID-shaped grouping key with no registry lookup.

The MP3 implementation still computes a key when both artists are empty. The FLAC implementation skips that case. The following reference matches the vectors below. Python and Blood can differ for some Unicode inputs, as shown in the [core review](review-core.md#4-behavior-and-limits-observed-during-review).

```python
import hashlib

def make_album_id(artist, album):
    key = artist.strip().lower() + "---" + album.strip().lower()
    h = hashlib.md5(key.encode("utf-8")).hexdigest()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"
```

### Formula test vectors

| albumartist | album | result |
|---|---|---|
| `Bladee` | `GLUEE` | `9f64390d-51e0-316b-018d-8a09ff14ce3a` |
| `  Bladee ` | ` GLUEE ` | `9f64390d-51e0-316b-018d-8a09ff14ce3a` |
| `Платина` | `Король` | `4329dac5-22c0-f683-c3c7-299521175a42` |
| `$uicideboy$` | `Singles` | `dc66ac99-a1a5-4730-2e8c-67edd27a4ab1` |
| `Tyler, The Creator` | `CHROMAKOPIA` | `e474c590-245d-3dd4-70e9-9e78958d7aef` |
| `KURT92` | `ПЯТЬ ЦИФР НА ДВОИХ` | `d529ef50-a17e-a88d-94a9-e02b74662075` |

## 2. Normalization rules

- **Artist.** Clean known download spam, NULs and surrounding whitespace. Split supported collaboration separators, deduplicate case-insensitively and join with ` / `. Protect `AC/DC`. Preserve commas, ampersands and spaced `x`. Never split the album artist. Names such as `Tyler, The Creator` illustrate why more aggressive splitting would be risky.
- **Date.** Use TDRC in v2.4 and TYER in v2.3. Extract the first four-digit substring beginning with 19 or 20. Missing or unrecognized years produce warnings. Never derive a year from the folder or another file.
- **Album.** Clean the tag. A missing or empty value becomes `Singles`. A title matching the album is not itself a reason to change it.
- **Title.** Clean the tag and try the filename when empty. A recognized leading number on the resulting title is removed and copied to TRCK only if the existing number is blank. Existing totals such as `3/12` are preserved. Filename recovery can already have discarded a filename prefix.
- **Disc.** A missing, empty or zero TPOS becomes `1/1`.
- **Album ID.** Apply section 1 to the final values. Preserve unrelated TXXX frames.

Warnings are independent of whether the scanner can fix other tags. For example, a track may have a missing year and a repairable disc number. See the [report structs](../model.blood) for the actual fields.

The measured MP3 plan contained **141 edits on 77 files**. It included 76 album IDs, 42 disc numbers, 17 artists, four albums, one title and one date. The earlier mutagen survey translated legacy date fields, so its counts of displayed dates are not counts of writable raw ID3 frames.

## 3. Library facts (read-only measurement, 2026-12-27)

### 3.1 Files, paths, and size

- Total files: **7,952**. Audio: **5,691** (`5,691 = 3,840 .mp3 + 1,754 .flac + 97 .m4a`; no `.opus` / `.ogg`). Non-audio: 2,181 `.lrc`, 49 `.jpg`, 28 `.txt`, and 3 `.nfo`.
- Audio occupied 57.11 GB, including 24.34 GB of MP3s. The snapshot contained 300 top-level folders, with 19 audio files at the root and 5,672 in folders. Among all 7,952 files, 7,498 had non-ASCII paths.
- Four MP3 paths were unreadable. Three files were empty and one contained lyric text.

### 3.2 MP3 / ID3

- Readable MP3s: 3,836. ID3 versions: **v2.4 — 3,794, v2.3 — 42** (no ID3v2.2).

- ID3 header flags in a sample of 200 files plus all v2.3 files were always `0`: no unsynchronization, extended header, experimental flag, or footer. Every file has padding (usually about 4 KB; v2.3 exactly 4,096). ID3v1 (`TAG`) is present in 74 files.
- Text-frame encodings: v2.4 — UTF-8 22,031, UTF-16 15,466, Latin-1 161; v2.3 — UTF-16 363, Latin-1 80.
- About 10 frames per file on average. Key-frame presence out of 3,836:

| Frame | Count | Share |
|---|---|---|
| `TPE1` | 3836 | 100% |
| `TPE2` | 3836 | 100% |
| `TIT2` | 3835 | 99.97% (empty in 1: `Boulevard Depo — OTRICALA\8. Boulevard Depo - Sitkom.mp3`) |
| `TALB` | 3832 | 99.9% (empty in 4) |
| `TRCK` | 3826 | 99.7% (`n/total` in 1,441) |
| `TPOS` | 3794 | 98.9% (missing in 42 v2.3 files; `1/1` in the rest) |
| `TCON` | 3256 | 84.9% |
| Date reported by the original mutagen survey | 2508 | 65.4% (2,469 year-only, 39 other, 1,328 missing). The version-specific writer proposed only one MP3 date edit. |
| `TXXX:MusicBrainz Album Id` | 3794 | 98.9% (3,760 match the formula, 34 do not, 42 missing) |
| `USLT:*` | 3086 | 80.4% (`USLT::eng` 2,286, `USLT:vknext.net:eng` 638, `USLT::XXX` 162) |
| `APIC:*` | 2362 | 61.6% (`APIC:vknext.net` 1,982, `APIC:Cover` 227, `APIC:` 117, `APIC:cover.jpg` 57) |
| `COMM:vknext.net:rus` | 42 | 1.1% |
| `TLEN`, `WOAF/WOAS`, `WOAR` | 38–42 | v2.3 files only |
| Other (`TCMP`, `TBPM`, `TLAN`, `TPUB`, `TIPL`, `TDOR`, `TSRC`, `TXXX:*`, etc.) | 1 each | 1 file from Discogs tags |

The 34 mismatches plus 42 missing album IDs explain the 76 planned ID edits. No duplicate target MusicBrainz frames were observed in the original sample.

### 3.3 Other formats

The same scan found 18 fixable FLAC tracks. Those add 36 edits to the MP3 plan for a total of 177 edits across 95 files. M4A contributes to audio counts only.

## 4. ID3v2 parsing and writing

### 4.1 Parsing scope

- All readable MP3s in the snapshot used ID3v2.3 or v2.4. No ID3v2.2 tags were observed.
- Header: 10 bytes — `"ID3"`, major version (3/4), revision, flags, and size (28-bit synchsafe, 7 bits per byte). If flags are not 0 (unsync / extended / footer), the scanner reports the file as unsupported.
- Frame: 10-byte header (4 ASCII ID, size, 2 flags). Frame size is synchsafe 28-bit in v2.4 and ordinary big-endian uint32 in v2.3. Frame flags (grouping / compression / encryption / unsync / data length) were not checked in detail in the library. The writer preserves foreign-frame payloads **as-is**, and expects `0x00 0x00` flags for target text frames. The scanner rejects flagged target text frames.
- End of frame/tag: zero-byte padding to the end of the tag. Tag size includes padding. The tail after the tag is MPEG audio, with a possible ID3v1 record in the final 128 bytes.

### 4.2 Target frames to read/write

| Frame | Payload | MVP |
|---|---|---|
| `TPE1` | encoding(1) + string | read/write |
| `TPE2` | encoding(1) + string | read only (for mb_id and report) |
| `TALB` | encoding(1) + string | read/write (empty → `Singles`) |
| `TIT2` | encoding(1) + string | read/write (empty → filename; leading number) |
| `TDRC` (v2.4) or `TYER` (v2.3) | encoding + string | normalize an existing year, preserve TDAT |
| `TRCK` | encoding + string | fill only when blank and a title prefix provides the number |
| `TPOS` | encoding + string | set an empty or zero disc to `1/1` |
| `TXXX` (`desc == "MusicBrainz Album Id"`) | encoding + desc + NUL + value | read/write; preserve other `TXXX` frames as foreign |
| `APIC`, `USLT`, `SYLT`, `COMM`, `TLEN`, `WOAF/WOAS/WOAR`, `TCON`, `TIPL`, `TDOR`, `TXXX:*`, `PRIV`, … | any | **do not touch**, preserve byte-for-byte |

Text encodings: `0` Latin-1, `1` UTF-16 with BOM (LE/BE), `2` UTF-16BE (v2.4), `3` UTF-8 (v2.4). Write UTF-8 (`3`) in v2.4 and UTF-16 with BOM (`1`, valid for Cyrillic) in v2.3. In `TXXX` / `USLT` / `APIC`, the separator is NUL in the same width as the encoding (1 byte for 0/3, 2 bytes for 1/2).

### 4.3 Rewriting while preserving foreign frames

1. Read the header and the entire tag block (10 + tag_size bytes) once. Parse all frames into `(id, flags, raw_payload_bytes)` without decoding foreign payloads.
2. Use the fields from section 2. Check for duplicate target frames before constructing a plan.
3. If there are no changes, do not open the file for writing. Skip it.
4. Build a new frame list. Replace payloads only for changed frames, preserving their position and ID. Set target-frame flags to `0x00 0x00`. Append missing target frames as needed. Insert all other frames using their **original bytes without re-encoding**. Preserve foreign-frame order. Add new frames at the end, before padding.
5. Serialize using the **same major version** as the original file. Do not upgrade v2.3 to v2.4. v2.4 uses synchsafe frame and tag sizes. v2.3 uses big-endian uint32 frame sizes and an ordinary 28-bit synchsafe tag size (the v2.3 tag size is also synchsafe by specification). Header: `ID3`, version, rev=0, flags=0, size. Keep the old tag size when the new block fits by reusing padding. Otherwise append 4,096 bytes of padding. The tag must be smaller than 256 MiB. Do not touch an ID3v1 tail. If a `TAG` is present, it stays as-is.
6. Copy audio data and the file tail byte-for-byte. After writing, compare the length and SHA-256 of the region after the tag with the original.

Checked on temporary copies with mutagen 1.48.1, never in the library:

- v2.4: `audio.save()` (v2.4 by default) preserves `APIC` / `USLT` payloads byte-for-byte and the audio tail byte-for-byte, and reuses padding (body 234697 → 234697, padding 4290 → 4284).
- v2.3: `save()` by default **upgrades to v2.4** and rewrites every frame (`TYER/TDAT` → `TDRC`, UTF-16 → UTF-8; `USLT/COMM/WOAR` bytes change). `save(v2_version=3)` without `update_to_v23()` writes v2.4 frames (`TDRC`) inside a v2.3 header, while `update_to_v23()` removes some v2.4 frames. This motivated the version-preserving writer.
- `ID3.save()` in mutagen writes **in place** (`insert_bytes` / `delete_bytes` + write). This is non-atomic for the real library and can corrupt the file on failure.
## 5. CLI behavior and write safety

### 5.1 Commands

The [README](../README.md#command-line) contains tested PowerShell examples. Both commands take the library folder as a positional argument and emit JSON by default. `scan <dir>` and `fix <dir>` are read-only. Add `--apply` to fix to authorize writes. `--only` limits the selection to a relative file path, not a title or a folder. A missing match gives an error.

### 5.2 Per-file processing

The [CLI](../cli.blood) scans again when applying. It loads a complete candidate file, builds and checks the replacement in memory, checks write access, saves the full original and compares the backup length. It then writes the replacement using `std.sys.Fs.write` and verifies the result on disk. A failed readback triggers an attempted restore from the original in memory. Look for restore failures in the report.

### 5.3 Preserved data

The writer keeps the ID3 major version, album artist, existing track numbers, unrelated frames, audio and any ID3v1 tail. It leaves artwork and lyrics alone. It does not rename files, contact a server or modify sidecar files.

### 5.4 Backups and concurrency

By default the root folder's parent receives `library-guard-backups/<stamp>`. An explicit `--backup` must point outside the scanned tree. Use a fresh directory, since reusing an existing backup name can replace a previous copy. Backups contain complete files with their relative paths. No manifest or cross-process lock is created. The application does not retry busy files. Atomic replacement is per file and there is no batch rollback.

### 5.5 Snapshot expectations

The historical library was scanned read-only. The MP3-only estimate of 77 changed files applies to the MP3 subset. The [combined snapshot](flac-spec.md#5-report-model-and-cli-integration) includes FLAC. No full-library apply result is claimed. Verify any write behavior on isolated copies.

### 5.6 Suggested checks on disposable fixtures

1. **`mb_album_id` formula:** six test vectors from §1, including Cyrillic, `strip()`, and `---`; idempotent set, where the second call makes no change.
2. **Idempotency:** a fixture with canonical tags already in place → `fix` performs 0 writes and does not open the file for writing (mtime unchanged); running `fix` twice on a problematic fixture → 0 changes on the second pass.
3. **Write failures.** Verify that a read-only target is rejected before backup. Check that the report exposes write and recovery failures. Busy-file behavior depends on the platform and open handles.
4. **Backups.** For successful writes, compare each complete original with its backup. Verify an unchanged audio tail and a second dry run with no changes.
5. **Preserving foreign frames:** a v2.4 fixture with `APIC` (JPEG), `USLT::eng`, `COMM`, `TLEN`, `WOAR`, `TXXX:Script`, and `TCON` → after changing `TPE1/TALB/TIT2/TDRC`, every foreign frame and all audio are byte-identical.
6. **ID3v2.3:** a fixture with `TYER=2026`, `TDAT=1208`, UTF-16, `APIC`, and `USLT` → after the change it remains ID3v2.3, `TYER` stays intact, foreign frames stay intact, and added `TXXX` and `TPOS` are readable by mutagen. A `TDRC` fix must not write a v2.4 frame into a v2.3 file.
7. **Unicode:** paths with Cyrillic and spaces (`Платина — Король`, `Моя музыка`, `Boulevard Depo — OTRICALA`) and values `ПЯТЬ ЦИФР НА ДВОИХ`, `$uicideboy$`, and `Tyler, The Creator`. Verify that a comma in `TPE2` is not changed and the artist string is preserved without a dictionary lookup.
8. **Edge files:** zero-byte MP3, MP3 containing LRC text, MP3 without ID3, and MP3 with ID3v2.2 or unsync flags are skipped with a report and no crash. Empty `TIT2` comes from the filename. Empty `TALB` becomes `Singles`. `TDRC=2026-08-12` becomes `2026`. Missing `TDRC` is not invented. `TRCK=3/12` is unchanged. `TPE1=i61/tuborosho` becomes `i61 / tuborosho`. `SpotubeDL.com` is removed.
9. **Dry-run:** `fix` without `--apply` prints the plan and changes no hash or mtime.
10. **No side writes:** `scan` does not write `data/*.json`, create files in `library`, or access the network.

### 5.7 Out of scope

Network lookups, folder-based album regrouping, renaming, rewriting the album artist, downloading audio, deleting unrelated frames, normalizing track totals, generating lyrics and triggering server scans are outside this tool. FLAC is supported separately. M4A and Ogg have no writer.

## 6. Limits

The original survey used mutagen 1.48.1 on Windows. The source collection was read only. The reported counts describe a single snapshot. Concurrent readers, interrupted writes, unusual Unicode casing and files with unsupported ID3 extensions need separate consideration. See the [independent review](review-core.md) and [current verification](upgrade.md).
