# library-guard — FLAC (Vorbis Comment) support specification

This document combines the original design with the implemented [FLAC parser and writer](../flac.blood). The December 27, 2026 measurements used Python 3.13.3 and mutagen 1.48.1. The source library was read only. Write tests used independent copies.

See also the [MP3 rules and grouping key](mvp-spec.md) and [Blood API notes](blood-api.md).

## 0. Summary

| Metric | Value |
|---|---|
| FLAC files in the library | **1,754**. Every file starts with `fLaC` at byte 0 and has no ID3v2 prefix. |
| Readable FLAC | **1,754** (`0` `unreadable`, `0` `unsupported`) |
| `ok` FLAC | **1,736** |
| `fixable` FLAC | **18**, exactly the `Король` album in the library root (`01 Жучий флекс.flac` through `18 На войне как на войне.flac`) |
| Issues in those 18 files | `mb_id_mismatch` (`a53a9fa8-c667-4e43-bbf2-5c06ba773475` → `4329dac5-22c0-f683-c3c7-299521175a42`) and `date_non_year` (`2026-12-25` → `2026`) |
| FLAC warnings | **0** for all 1,754 files, including `missing_year`, `spam_url`, `tpe2_collab`, and `track_total_present` |
| Change in those 18 files | Two values each. `DATE` loses 6 bytes, the 36-byte album ID remains 36 bytes, VC shrinks by 6 bytes, PADDING grows by 6 bytes, and the audio offset and audio tail stay unchanged. |
| M4A | **97** files are counted only and are outside this scope. |

When FLAC is included in the common report, the measured library totals are
`tracks.len() = 5594`, `ok = 5495` (3,759 MP3 + 1,736 FLAC), `fixable = 95`
(77 MP3 + 18 FLAC), `unreadable = 4` (all MP3), `unsupported = 0`,
`readable_mp3 = 3836`, `readable_flac = 1754`, and `with_warnings = 2224`.

## 1. Read-only facts about the 1,754 FLAC files

### 1.1 Files and sizes

- Total size is **32,497,382,955 bytes** (~30.27 GiB). The smallest file is
  1,897,081 bytes and the largest is 101,551,047 bytes.
- Eighteen files are directly under `library\` (the `Король` album and date
  `2026-12-25`). The other 1,736 files are in subdirectories.
- Metadata through the start of audio totals **1,472,081,358 bytes**. The
  `audio_offset` range is 38,761 to 10,853,012 bytes, with an average of
  839,271 bytes.
- The audio tail (`file_size - audio_offset`) ranges from 1,077,138 to
  100,608,362 bytes. No file has an empty audio tail.
- All files start with `fLaC` at byte 0. No file has an ID3v2 prefix. All 4-byte
  magic values and metadata blocks parsed successfully.

### 1.2 Metadata blocks

A block consists of one byte `(last_flag << 7) | type`, a three-byte big-endian
body length, and the body. Types are 0 `STREAMINFO`, 1 `PADDING`, 2
`APPLICATION`, 3 `SEEKTABLE`, 4 `VORBIS_COMMENT`, 5 `CUESHEET`, 6 `PICTURE`,
7–126 reserved, and 127 invalid.

| Type | Total blocks | Files | Notes |
|---|---:|---:|---|
| `STREAMINFO` | 1,754 | 1,754 | Always first, always 34 bytes, `last=0`; never change the body. |
| `VORBIS_COMMENT` | 1,754 | 1,754 | Exactly one per file, always `last=0`; 206–154,176 bytes. |
| `PICTURE` | 1,754 | 1,754 | Exactly one per file, `last=0`; 22,521–10,821,779 bytes. |
| `PADDING` | 1,754 | 1,754 | Exactly one per file, always last (`last=1`), all zero bytes; 1,608–486,154 bytes. |
| `SEEKTABLE` | 1,228 | 1,228 | `last=0`; 198–3,870 bytes. |
| `APPLICATION` | 256 | 64 | Four per file, `last=0`, application id `riff`, lengths 16/28/226/12. |
| `CUESHEET` | 0 | 0 | Not present. |

There are 8,500 blocks in total and no zero-length blocks. Seven block orders
occur:

| Block order | Files |
|---|---:|
| `STREAMINFO, SEEKTABLE, VORBIS_COMMENT, PICTURE, PADDING` | 1,026 |
| `STREAMINFO, VORBIS_COMMENT, PICTURE, PADDING` | 304 |
| `STREAMINFO, PICTURE, VORBIS_COMMENT, PADDING` | 222, including all 18 `Король` files |
| `STREAMINFO, VORBIS_COMMENT, SEEKTABLE, PICTURE, PADDING` | 101 |
| `STREAMINFO, SEEKTABLE, APPLICATION×4, VORBIS_COMMENT, PICTURE, PADDING` | 64 |
| `STREAMINFO, VORBIS_COMMENT, PICTURE, SEEKTABLE, PADDING` | 36 |
| `STREAMINFO, SEEKTABLE, PICTURE, VORBIS_COMMENT, PADDING` | 1 |

`VORBIS_COMMENT` is never after `PADDING`. After the VC block there is one
block in 223 files, two blocks in 1,394 files, and three blocks in 137 files.
The only `last=1` flag is on the final block, which is always PADDING in the
real library.

PICTURE blocks are not decoded or changed. They contain type 3 front covers in
1,260 files and type 0 other pictures in 494 files. MIME values are JPEG 1,605,
PNG 124, JPG 24, and empty in one file. 579 pictures have a non-empty
description. Eighteen `Король` pictures are 7,372,754 bytes each.

### 1.3 Vorbis comments

There are 25 vendor strings. The vendor is empty in 86 files. The most common
values include `Mutagen 1.47.0` (309), `reference libFLAC 1.3.1 20141125`
(273), `Mutagen 1.45.1` (188), `Lavf58.45.100` (176), and `Lavf63.1.102`
(18, all root `Король` files). The vendor string must be preserved byte for
byte.

Files contain 9 comments (472 files), 10 (836), 11 (35), 12 (164), 13 (112),
14 (12), 16 (35), 19 (69), 25 (1), 80 (13), or 84 (5). There are no trailing
bytes after the declared comments.

Target keys are matched case-insensitively, without spaces or underscores:

| Target | Present | Spellings | Duplicates | Empty values |
|---|---:|---|---:|---:|
| `artist` | 1,754 | `ARTIST` 1,392, `artist` 362 | 0 | 0 |
| `albumartist` | 1,754 | `ALBUMARTIST` 1,342, `albumartist` 412 | 0 | 0 |
| `album` | 1,754 | `ALBUM` 1,574, `album` 180 | 0 | 0 |
| `title` | 1,754 | `TITLE` 1,754 | 0 | 0 |
| `tracknumber` | 1,754 | `TRACKNUMBER` 1,754 | 0 | 0 |
| `discnumber` | 1,754 | `DISCNUMBER` 1,754 | 0 | 0 |
| `date` | 1,754 | `date` 1,723, `DATE` 31 | 0 | 0 |
| `musicbrainz_albumid` | 1,754 | lowercase 1,736, `MUSICBRAINZ_ALBUMID` 18 | 0 | 0 |

The 18 `Король` files also contain `ALBUM ARTIST` and `ALBUM_ARTIST`. These are
different keys and must not be used for the album-id formula or changed.

All other comments are preserved. Important examples are `LYRICS` (1,728
files), `GENRE` (2,886 comments in 1,287 files, including duplicate values in
428 files), `ARTISTS*`, `MUSICBRAINZ_ARTISTID`, `UNSYNCEDLYRICS`, and the 70–74
extra fields in each `Король` file. No target value contains NUL bytes. Target
values are non-empty, `discnumber` is always `1`, and `tracknumber` is always a
number from 1 to 34. `date` is a four-digit year in 1,736 files and
`2026-12-25` in 18. There are 226 distinct album-id values.

### 1.4 The 18 fixable files

All 18 are `Платина — Король` with `ARTIST=Платина`, `ALBUMARTIST=Платина`,
`ALBUM=Король`, `DATE=2026-12-25`, and album id
`a53a9fa8-c667-4e43-bbf2-5c06ba773475`. They use vendor `Lavf63.1.102`, have
`STREAMINFO, PICTURE, VORBIS_COMMENT, PADDING`, 80 or 84 comments, and a
7,372,754-byte picture. Their combined size is **463,108,951 bytes** (~441.7
MiB).

Each file changes `DATE` to `2026` and the album id to
`4329dac5-22c0-f683-c3c7-299521175a42`, which is
`md5("платина---король")` formatted as `8-4-4-4-12`. Key spelling remains
uppercase. VC shrinks by 6 bytes and PADDING grows by 6, so file size, audio
offset, and audio tail remain unchanged.

## 2. VORBIS_COMMENT binary format

The block body uses little-endian `uint32` lengths and UTF-8 strings without
NUL terminators:

```text
u32 vendor_length
bytes[vendor_length] vendor_string
u32 comment_count
repeat comment_count:
    u32 length
    bytes[length] "FIELDNAME=value"
```

The field name is ASCII `0x20`–`0x7D` except `=`. Names are compared
case-insensitively while retaining their original spelling. Values are UTF-8,
may contain newlines, spaces, Cyrillic, or be empty. There are no NUL values or
trailing bytes in the measured library. The maximum FLAC block length is 24
bits (`0xFFFFFF`). The writer rejects a new VC body of 16 MiB or more.

For vendor `"v"` and one `ARTIST=A` comment, the bytes are
`01 00 00 00 76 01 00 00 00 08 00 00 00 41 52 54 49 53 54 3D 41`.
An empty vendor and zero comments are `00 00 00 00 00 00 00 00`.

## 3. FLAC normalization rules

Rules operate on decoded target values. Key lookup is case-insensitive, and a
missing key has value `""`. Reuse `clean_meta`, `normalize_artist`,
`parse_leading_title`, `recover_title_from_filename`, `extract_year`,
`mb_album_id`, and `has_spam_url` from `norm.blood` with the same semantics as
the MP3 path. Only the storage and write rules differ.

### 3.1 `ARTIST`

Apply `normalize_artist` as for `TPE1`: remove NUL and SpotubeDL markers, split
on `/` except `AC/DC`, semicolons, and feat/ft/featuring markers, trim parts,
deduplicate case-insensitively, then join with `" / "`. Do not split commas,
ampersands, or ` x `. Do not change `ALBUMARTIST`. A changed result gives
`artist_needs_norm`, and a cleanup of an otherwise non-empty value also gives
`spam_meta`. A missing artist only gives `missing_artist`.

### 3.2 `DATE`

Missing or empty date gives warning `missing_year` and is not added. Otherwise,
extract the first `(19|20)\d{2}`. If it is a substring, issue `date_non_year`
and replace the value with the year. If no year exists, issue warning
`date_non_year` and leave the value unchanged.

### 3.3 `ALBUM`

Clean the value. An empty value becomes `Singles` with issue `album_empty`.
Cleaning a non-empty value adds `spam_meta`. The original key spelling is kept.

### 3.4 `TITLE` and `TRACKNUMBER`

Clean the title. If empty, recover it from the filename by removing the leading
`N. ` and taking the part after the first ` - `. Recovery gives `title_empty`,
or `missing_title` if it fails. A leading `N. ` gives `title_leading_number`.
If `TRACKNUMBER` is empty, the number is copied there. An existing track number,
including `n/total`, is never changed. Title and track-number changes are
recorded next to each other in that order.

### 3.5 `DISCNUMBER`

Missing, empty, or `0` becomes `1/1` with issue `disc_empty`. Existing `1` and
`n/total` values are preserved.

### 3.6 `MUSICBRAINZ_ALBUMID`

Use trimmed `ALBUMARTIST`, falling back to the normalized `ARTIST`, and the
cleaned album (or `Singles`). If both artists are empty, add warning
`missing_album_artist` and do not create or change an album id. Otherwise use
`md5(trim(lower(albumartist)) + "---" + trim(lower(album)))`, lower-case hex,
formatted `8-4-4-4-12`. A missing key gives `mb_id_missing`; a different value
gives `mb_id_mismatch`.

### 3.7 Never change

Never change `ALBUMARTIST`, `LYRICS`, `GENRE`, `UNSYNCEDLYRICS`, `ACOUSTID_*`,
other `MUSICBRAINZ_*` keys, `REPLAYGAIN_*`, `ALBUM ARTIST`, `ALBUM_ARTIST`,
track/disc values outside the rules above, unknown comments, vendor, any block
other than VC/PADDING, block order, audio tail, or file and directory names.

### 3.8 Warnings and status

Warnings are `missing_year`, `date_non_year` when no year can be extracted,
`spam_url` for `vk.com`/`vk.ru`, `tpe2_collab` for `ALBUMARTIST` containing
`" / "` or `" & "`, `track_total_present` for a slash in `TRACKNUMBER`,
`missing_artist`, `missing_title`, and `missing_album_artist`. The measured
library has zero of all seven FLAC warning codes. Do not warn for missing genre
or lyrics. Issues have the MP3-compatible codes `mb_id_missing`,
`mb_id_mismatch`, `date_non_year`, `artist_needs_norm`, `spam_meta`,
`album_empty`, `title_empty`, `title_leading_number`, and `disc_empty`.
Their order is ARTIST, DATE, ALBUM, TITLE, TRACKNUMBER, DISCNUMBER, MB. A track
is `fixable` when `changes` is non-empty, otherwise `ok`.

### 3.9 Key spelling and write order

For an existing key, change only its value and retain the original key bytes.
Missing keys are appended in canonical uppercase order `ALBUM`, `TITLE`,
`TRACKNUMBER`, `DISCNUMBER`, `MUSICBRAINZ_ALBUMID`. `ARTIST`, `ALBUMARTIST`, and
`DATE` are never added. Copy every other raw `KEY=value` entry, vendor bytes,
and original order unchanged.

The full-library simulation produced 18 `fixable`, 1,736 `ok`, zero unreadable,
zero unsupported, and zero warnings. Every fixable file has issues
`[date_non_year, mb_id_mismatch]` and exactly the two changes described above.

## 4. Parsing, rebuilding, and verification

### 4.1 Strict parser

`inspect_flac` used by `scan` must not read all 32.5 GB of FLAC data. Open a
read-only descriptor and use `read_exact_at` for headers and VC only.

1. Empty files are `unreadable` with `empty file`.
2. The first four bytes must be `fLaC`. An ID3 prefix is `unsupported` with
   `ID3v2 prefix before FLAC is not supported`; any other magic is `unreadable`
   with `not a FLAC file (missing fLaC magic)`.
3. Parse each four-byte block header, validate type and length using subtraction
   in `u64`, require a first 34-byte non-last STREAMINFO, and stop at `last=1`.
   Missing or truncated headers and invalid type 127 are errors.
4. Require exactly one VORBIS_COMMENT. Zero is `unsupported` with
   `missing VORBIS_COMMENT block`; more than one is `unsupported` with
   `multiple VORBIS_COMMENT blocks`.
5. Parse vendor length, comment count, every comment length, the first `=`, key
   character range, UTF-8 value, and trailing bytes strictly. Return
   `unreadable` on any overrun or invalid field, with the specific errors used
   by the fixture manifest.
6. Reject duplicate target keys as `unsupported` with
   `duplicate VORBIS_COMMENT key: <original key>`. Non-target duplicates are
   allowed.
7. Apply section 3 and return the report. Filesystem errors are per-file
   `unreadable` reports, so one bad file cannot abort a scan.

The fix path may use the same analysis over a complete `Vec<u8>` because
`apply_one` already reads the file before writing.

### 4.2 Rebuild without in-place mutation

Keep raw bodies for every block and raw vendor/comment entries. Replace only
changed target values and append missing target keys. Rebuild VC with little-
endian lengths and reject bodies at or above 16 MiB.

Let `delta = new_vc_len - old_vc_len`. If PADDING exists, reduce it by `delta`
when possible, grow it when `delta` is negative, and fill it with zeroes. If
the delta is larger than PADDING, make PADDING length zero and let the audio
offset move by the remainder. Do not add a new PADDING block. If no PADDING
exists, the audio offset moves by `delta`.

Copy every other block body, type, order, and `last` flag byte-for-byte. Emit
`fLaC`, the rebuilt block headers and bodies, then the original bytes from
`orig_audio_offset` to EOF. Verification must re-analyze the new file, require
`ok` with no changes, compare all non-VC/PADDING blocks byte-for-byte, verify
vendor and untouched comments, validate PADDING, and compare audio-tail length
and SHA-256. If PADDING absorbed the delta, the audio offset must be unchanged.

The existing `apply_one` path handles the full backup outside the library,
atomic write, readback verification, and restoration on error. Do not use
`mutagen.FLAC.save()` in production. It was used only on copies for comparison.

### 4.3 Copy-based checks

Four real files were rebuilt on copies. The cases included a fixable file at the library root,
a file with four `riff` APPLICATION blocks and SEEKTABLE, one with VC after
PICTURE/SEEKTABLE, and one with lowercase keys plus empty lyrics and duplicate
genres. `mutagen` read all results, `ffprobe` exited 0, and full `ffmpeg`
decoding exited 0. STREAMINFO, pictures, seek tables, applications, vendor,
untouched comments, audio tails, and SHA-256 values were preserved. The root
file changed VC 2,467→2,461 bytes and PADDING 6,570→6,576 bytes with the same
22,666,872-byte file size.

## 5. Report model and CLI integration

Each track has a `format` of `mp3` or `flac`. FLAC leaves `id3_version` empty. See [model.blood](../model.blood) for the exact report fields, including per-format counters.

`tracks` contains all MP3 and FLAC reports, sorted by path. M4A is excluded.
`tracks.len() == mp3 + flac`. Readable counts equal `ok + fixable` per format.
The existing `ok`, `fixable`, `unreadable`, `unsupported`, `with_warnings`, and
`warnings_summary` fields aggregate both formats. `Change.frame` is the actual
existing Vorbis key spelling, or canonical uppercase for an appended key.

`scan_root` dispatches FLAC to `inspect_flac`. The writer shares backup, atomic replacement, readback and recovery with MP3. See [the CLI](../cli.blood) and [FLAC tests](../flac_tests.blood).

The original library snapshot produced the following scan totals. The apply row is a projection assuming every planned write succeeds.

| Field | MP3 core | MP3 + FLAC |
|---|---:|---:|
| `files_scanned` | 7,952 | 7,952 |
| `audio / mp3 / flac / m4a` | 5,691 / 3,840 / 1,754 / 97 | unchanged |
| `tracks.len()` | 3,840 | **5,594** |
| `readable_mp3 / ok_mp3 / fixable_mp3` | 3,836 / 3,759 / 77 | unchanged |
| `readable_flac / ok_flac / fixable_flac` | — | **1,754 / 1,736 / 18** |
| `ok / fixable` | 3,759 / 77 | **5,495 / 95** |
| `unreadable / unsupported` | 4 / 0 | 4 / 0 |
| `with_warnings` | 2,224 | 2,224 |
| dry-run `changed_count / results.len()` | 77 / 3,840 | **95 / 5,594** |
| Projected successful apply, files changed | 77 | **95** |

## 6. Test vectors and fixtures

The album-id vectors from `norm_tests.blood` include:

| album artist | album | result |
|---|---|---|
| `Bladee` | `GLUEE` | `9f64390d-51e0-316b-018d-8a09ff14ce3a` |
| `  Bladee ` | ` GLUEE ` | `9f64390d-51e0-316b-018d-8a09ff14ce3a` |
| `Платина` | `Король` | `4329dac5-22c0-f683-c3c7-299521175a42` |
| `$uicideboy$` | `Singles` | `dc66ac99-a1a5-4730-2e8c-67edd27a4ab1` |
| `Tyler, The Creator` | `CHROMAKOPIA` | `e474c590-245d-3dd4-70e9-9e78958d7aef` |
| `KURT92` | `ПЯТЬ ЦИФР НА ДВОИХ` | `d529ef50-a17e-a88d-94a9-e02b74662075` |
| `og buda` | `FREERIO 3` | `725f4fd0-5695-a1bd-c491-379ace67d531` |
| `AC/DC` | `Singles` | `3c611d9e-d9c3-cd4e-a4a9-9bd040efe77e` |
| `A` | `Singles` | `1902f6c3-0a6a-3b18-a0dd-a85b4da366e4` |

Normalization vectors include `i61/tuborosho` → `i61 / tuborosho`, protected
`AC/DC`, `OG Buda feat. X` → `OG Buda / X`, unchanged `Tyler, The Creator` and
`A x B`, `A;B` → `A / B`, and title recovery from `8. Artist - Title.flac`.
`extract_year("2026-12-25")` is `2026`; `parse_leading_title("7. 404Error")`
returns digits `7` and rest `404Error`.

Vorbis hex vectors are vendor `v` plus `ARTIST=A` →
`01 00 00 00 76 01 00 00 00 08 00 00 00 41 52 54 49 53 54 3D 41`, and empty
vendor/comments → `00 00 00 00 00 00 00 00`. UTF-8 byte lengths count bytes,
not characters, so `TITLE=Король` has length 19.

Fixtures are generated by `fixtures\make_flac_fixtures.py` and described by
`fixtures\flac_library\manifest.json`. `01_clean.flac` is already `ok`.
`02_fix.flac` exercises artist/date/title/track/disc/album-id changes while
preserving lyrics, duplicate genre, ReplayGain, AcoustID, custom metadata,
picture, seek table, application, and audio tail. `03_lowercase.flac` verifies
key spelling. `06_no_padding.flac` verifies that VC can remain the final block.
`8. Artist - Title.flac` verifies empty album/title/disc and the `AC/DC`
fallback. `07_empty_artist.flac` is `ok` with `missing_artist` and
`missing_album_artist` warnings. The five broken fixtures cover bad magic,
truncation, missing VC, invalid VC length, and duplicate target key.

All readable fixtures were checked with `mutagen.flac.FLAC`; simulated fixes
re-scan as `ok`, preserve the audio-tail SHA-256, and preserve non-target
blocks. The project parser is intentionally stricter than mutagen for malformed
VC lengths. See the [fixture generator](../fixtures/make_flac_fixtures.py).

## 7. Acceptance criteria

### 7.1 Real-library scan

`scan <library>` should leave sizes, modification times and contents unchanged. For the original snapshot it should
produce the totals in section 5, exactly 18 fixable FLAC root tracks, deterministic
JSON sorted by path, and zero FLAC warnings.

### 7.2 Expected result on an isolated copy

The snapshot implies 177 tag edits across 95 files. A dry run should write nothing. A successful apply on a full copy should change 95
files, create 95 original files in a backup directory outside the library, and
leave no temporary or `.bak` files in the library. Every `Король` file must
retain size, audio offset, audio-tail SHA-256, STREAMINFO, picture, vendor,
untouched comments, block order, and `last` flags. A second scan must show
`fixable_mp3 = 0`, `fixable_flac = 0`, and `ok = 5,590`. A second apply must
report zero changes and create no new backups.

### 7.3 Fixtures

All 11 manifest expectations must match. Fixes must be idempotent. Broken files
must produce `unreadable` or `unsupported` reports and be skipped. Simulated
backup and write failures must restore the original and remove the temporary
file. A backup path inside `library` must be rejected before writing.

## 8. Out of scope

M4A (97 files) is counted as `m4a` only and never enters `tracks` or status and
warning aggregates. OGG/OPUS (zero files), network access, Navidrome API,
`data/*.json`, `.lrc` files, external cover files, file and directory renaming,
`ALBUMARTIST` changes, `n/total` normalization, and canonical artist lookup are
outside this implementation.

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| `scan` reads 32.5 GB of FLAC | Read block headers and VC through a descriptor. Skip picture, seek-table, and application bodies by offset. |
| Rebuild loses a non-target block | Copy raw bodies and verify every non-VC/PADDING block and flag. |
| Audio tail is corrupted or shifted | Copy the original tail, compare length and SHA-256, and use PADDING to preserve the offset when possible. |
| Vendor, duplicate genre, lyrics, or custom fields are lost | Copy raw vendor and untouched `KEY=value` entries and compare them during verification. |
| Key spelling changes | Update existing values in place. Append only canonical uppercase names. |
| VC length overflow or malformed input | Validate every boundary in `u64`, cap new blocks at 16 MiB, and report `unreadable` instead of partially parsing. |
| A foreign or broken FLAC aborts the process | Catch errors per file and return `unreadable` or `unsupported`. |
| In-place `mutagen.save()` damages a file | Production uses `apply_one` with backup, atomic replacement, readback verification, and restore. |
| Large backup and temporary space | The 18 FLAC backup is about 463 MB and is written outside the library. |
| Missing or small PADDING | Reduce PADDING first; let only the remainder move the audio offset while preserving the tail. |
| Non-zero PADDING | The measured library has zero-filled PADDING. Rebuilt PADDING is zero-filled. |
| STREAMINFO content is invalid | Validate only type, position, and length 34. Do not rewrite its body. |
| Race with Navidrome or another reader | Use the same atomic replacement and error handling as MP3. |

## 10. Scope of the original format study

Verified facts include the read-only measurement of all 1,754 FLAC files, the
simulation of section 3 (18 fixable, 1,736 ok, zero warnings), generation and
verification of 11 fixtures, and manual rebuilding of four real-file copies.
`mutagen`, `ffprobe`, and full `ffmpeg` decoding succeeded on the checked
copies, with unchanged audio tails and non-target data.

The following remain outside this research run: the final Blood implementation
and its new report fields, a real `fix --apply` against the music library, the
Navidrome rescan after rewriting the 18 files, concurrent reads during replace,
decoding synthetic fixture audio, FLAC with an ID3 prefix or CUESHEET, and M4A.
