# Independent review of the `library-guard` core (Blood 0.0.23)

December 27, 2026. This review covered the early MP3 build, before FLAC and the GUI. Only the read-only scanner ran against the live library. The separate test harnesses and their logs were local research artifacts. The [current test results](upgrade.md) cover a later build.

## 1. Summary

- **Four defects were found and fixed**, each with a regression test or a before/after check:
  1. duplicate `TXXX:MusicBrainz Album Id` frames were partially rewritten, leaving a second stale frame;
  2. a read-only file was overwritten (see the qualification in D2);
  3. `fix --only ""` / `--only ./` / `--only .\` silently disabled the filter and selected **the entire library**;
  4. non-ASCII bytes in a frame ID produced a false `fixable` result during `scan`. `apply` then failed during in-memory verification without corrupting the file.
- Final Blood checks: `blood check` exit 0, `blood lint` exit 0 (one pre-existing advice), `BLOOD_NO_VERDICT_CACHE=1 blood test` — **35 picked / 35 executed / 35 passed / 0 failed**, and `blood build` exit 0.
- `scan <library>` (exit 0, 2.03 s, no stderr) matched the archived baseline report **byte-for-byte** (1,992,047 bytes, SHA-256 `7f842ba4f131c2b8…`). Metadata for all 7,952 files and 301 directories was unchanged before and after.
- Confirmed counts: `files_scanned=7952`, `audio=5691` (`mp3=3840`, `flac=1754`, `m4a=97`, `other_audio=0`), `readable_mp3=3836`, `unreadable=4`, `unsupported=0`, `ok=3759`, `fixable=77`, `with_warnings=2224`; warnings: `missing_year=1328`, `spam_url=19`, `tpe2_collab=47`, `track_total_present=1441`.

## 2. Defects found and fixes

### D1. Duplicate `TXXX:MusicBrainz Album Id` (fixed)

- Location: `id3.blood`, `analyze_tag`, the `TXXX` branch.
- Condition: two or more `TXXX` frames with exact `desc == "MusicBrainz Album Id"`.
- Before the fix: only the first frame was selected. `fix --apply` rewrote the first while the second remained byte-for-byte unchanged. `scan` then reported `ok`, but mutagen read `canonical-id\0second-stale` from the file, with the values concatenated. The “fixed” file therefore remained contradictory to a reader.
- Fix: the second and subsequent target `TXXX` frames now produce `unsupported` (`duplicate target frame TXXX:MusicBrainz Album Id`), and the file is left unchanged. This is the same behavior already used for duplicate `TPE1/TPE2/TALB/TIT2/TRCK/TPOS/TDRC/TYER` frames.
- Test: `id3_tests.blood` — `"duplicate MB TXXX frames are rejected as unsupported"`. The old test that locked in partial updates was rewritten. External synthetic fixture `18. v24_dup_txxx_mb.mp3`: before the fix, `apply` changed the file and mutagen saw `…\0second-stale`; after the fix, the status is `unsupported`, the file is untouched, and no backup is created.
- There are no duplicates in the real library, confirmed by the byte-identical scan.

### D2. Read-only target was overwritten (application fix)

- Location: `cli.blood`, `apply_one`.
- Condition: a target MP3 had Windows `FILE_ATTRIBUTE_READONLY` or no write permission on POSIX, and `fix --apply` selected it.
- The original Windows run reported both replacement and loss of the ReadOnly bit. [Repeat checks on 0.0.23 and 0.0.25](upgrade.md#a-read-only-target-could-still-be-replaced) reproduced replacement with the attribute retained. Do not rely on the attribute alone to prevent this operation.
- Fix: before creating the backup or writing, `apply_one` opens the target with `std.sys.Fs.open(full, OpenHow.WriteOnly)` and closes it immediately. On failure it returns `status="failed"` and `error="target not writable: …"`, increments `failed_count`, returns exit 1, leaves the original untouched, and does not create a backup. This also rejects early a file held by another process without share-write access.
- Test: `cli_tests.blood` — `"read-only target fails without touching file or creating backup"` (native: `TempDir` + `SystemFs` + `set_file_mode(fd, 0o444)`). External check: before the fix, `exit 0 changed=1`; after it, `exit 1 failed_count=1`, original bytes match, `IsReadOnly=True`, mode `0o100444`, with no backup or temp files.

### D3. Empty or empty-after-normalization `--only` disabled the filter (fixed)

- Location: `cli.blood`, `parse_args` (`--only` and `--backup` branches).
- Condition: `fix <dir> --only ""`, `--only ./`, or `--only .\` (the value became `""` after `normalize_rel_arg`).
- Before the fix, verified on a test copy: `fix ... --only ./` returned `exit 0`, `changed_count=2`, and `results=7`. The filter effectively meant “the whole library”. With `--apply`, this could turn a targeted edit into a mass edit.
- Fix: an empty `--only` value, including a value that becomes empty after normalizing `\` to `/` and removing leading `./`, now produces a usage error. An empty `--backup` value does the same. Both fail with exit 2 before any scan or write.
- Test: `cli_tests.blood` (`parse_args` gained four cases). The external `cli_probe.py` includes four usage cases in its common loop, in addition to the existing traversal and missing-path checks.

### D4. Non-ASCII frame-ID bytes produced a false `fixable` result (fixed)

- Location: `id3.blood`, `parse_body`.
- Condition: a four-byte frame ID contained a byte ≥ `0x80`, for example `FF 41 42 43`.
- Before the fix, `parse_body` decoded the ID through `from_utf8_lossy`, replacing the invalid byte with a three-byte U+FFFD. `scan` reported `fixable`; serialization in `build_new_file` then wrote a six-byte ID and broke the layout. `verify_new_file` caught this, so `fix --apply` returned `failed_count=1` (`new ID3 still needs fixes (unreadable): frame … overruns ID3 tag`), left the original untouched, and returned exit 1. There was no corruption, but `scan` promised an impossible fix.
- Fix: in `parse_body`, any ID byte ≥ `0x80` now produces `unreadable` (`non-ASCII frame id bytes`) before any plan is created. ASCII IDs, including non-standard ones, are still preserved unchanged.
- Test: `id3_tests.blood` — `"non-ASCII frame id is unreadable and never built"`. The external bad-fixture set expects `invalid_frame_id.mp3` to be `unreadable` and unchanged after `fix --apply`.

## 3. What was checked (independent runs)

The original checks used an independent ID3 reader and writer, mutagen and CLI calls. Script names below identify historical experiments. Only the [public fixtures](../fixtures/) and Blood tests are part of the checkout.

### 3.1 Blood

- `blood --version` → `blood 0.0.23 (#5451f8f8, store vintage #ce5d0f30)`, exit 0.
- `blood check` → `ok: check`, exit 0.
- `blood lint` → exit 0. The only message is `advice lint[swappable_str_params]` on `library_guard.error_report_version`, which existed before these changes.
- `blood test` (cached) and `BLOOD_NO_VERDICT_CACHE=1 blood test` → 35/35 executed/passed, exit 0. We also verified that `--seeds 0:8` selects only the two seeded property tests and skips the 33 non-seeded tests (`skipped=33`). The honest full run therefore used `BLOOD_NO_VERDICT_CACHE=1`; the shared Blood cache was not deleted.
- `blood build library_guard.main -o library-guard.exe` → `ok: built`, exit 0. The resulting executable is 594,944 bytes.
- `blood test --engine vm` and native mode were not run separately. Auto mode already executes VM Tape tests and native host tests, and all 35 passed.

### 3.2 Synthetic fixtures

- 20 “good” MP3 files: v2.3/v2.4; UTF-8/UTF-16LE/UTF-16BE/Latin-1, including bytes 0x80–0xFF; emoji surrogate pairs; `TXXX` with and without a BOM in description and value; `APIC` over 64 KB (up to about 72 KB); `USLT` / `COMM` / `TCON` / `WOAR` / `TLEN` / `PRIV` / unknown frames; an intentionally “dirty” foreign `USLT` with invalid UTF-8; a 128-byte ID3v1 tail (`TAG`); a tag ending exactly at EOF with no audio; 100,000 bytes of padding; zero padding with growth to `frames+4096`; an empty `tag_size=0` tag; empty `TIT2` → `Sitkom`; empty `TALB` → `Singles`; missing TPE2 → TPE1 fallback; a `TXXX` description with different case; and duplicate MB `TXXX`.
- Result after the fixes: `scan` exit 0 and read-only (SHA-256, size, and mtime before/after), dry-run made no writes and created no backup. `apply`: `changed=16 failed=0`. All 16 changed files were checked byte-for-byte: version preserved; tail including ID3v1 identical; foreign frames (payload, flags, and order) identical; unchanged target frames raw-byte identical; changed v2.4 frames written as UTF-8 and v2.3 frames as UTF-16BE with BOM; mutagen reads all values. The second scan was `ok` (the duplicate TXXX remains `unsupported`), and the second apply made 0 changes. Mtimes and bytes were unchanged, the second backup was not created, and no temp files remained.
- 38 bad or edge-case files: zero-byte file; LRC text; 8-byte `ID3`; truncated tag; `tag_size=0x0FFFFFFF` in a small file; invalid synchsafe header; both kinds of non-zero padding; truncated v2.4/v2.3 frame; `0xFFFFFFFF` frame size; invalid synchsafe frame; overlong / surrogate / continuation UTF-8; odd UTF-16; unbalanced surrogates; missing BOM; empty text-frame payload; unknown encoding; malformed `TXXX`, including a foreign one; v2.2; header flags `0x80/0x40/0x20/0x10`; non-zero flags on target `TPE1` / `TXXX`; duplicate `TPE1/TPE2/TALB/TIT2/TPOS/TDRC/TRCK`; `no_id3`; a foreign frame with non-zero flags; and a non-ASCII frame ID. Every status matched expectations. The process did not crash. `fix --apply` on the bad set returned exit 0 with `changed=0 failed=0`, and no file changed.
- A separate `edge_probe.py` confirmed invalid UTF-8 → `unreadable`, decoding of every supported `TXXX` encoding, empty target frames, `tag_size=64` consisting only of zeroes, rewriting uppercase MB IDs, a `TXXX` with an empty value, the no-TPE2 fallback, `U+0130`, the Greek final sigma, and NBSP (see §4).

### 3.3 CLI and real NTFS behavior (95 passed, 0 failed)

- Exit codes: no arguments, unknown flags, and empty values → 2, empty stdout, usage in stderr. `--help` / `-h` / `--version` → 0. A missing directory or a file passed instead of a directory → 1, with `library-guard:` in stderr. `--only` and guard errors → 1.
- `scan`: read-only, with all bytes and mtimes unchanged; deterministic byte-for-byte output; UTF-8 JSON; relative root; root with `/`; root with `\`; `scan .` from inside the directory; uppercase `.MP3`; Cyrillic and spaces; and an empty directory. `scan` with a file as the root → 1.
- `fix` dry-run: exit 0, `apply=false`, `backup_dir=""`, no byte or mtime changes, and no backup directory. `--backup` is ignored in dry-run.
- `fix --apply --backup <outside>`: 3/3 files changed; the backup contains complete originals only for changed files, with tails and foreign frames preserved; unchanged files are byte-identical; no temp or extra files; a second `scan` reports `fixable=0`; a second `apply` makes 0 changes, does not create `backup2`, and does not change mtimes.
- `--only`: `Sub Dir\a.mp3`, `.\Sub Dir\B.MP3` (ASCII case), and Cyrillic plus spaces. Missing or traversal paths `..\..` / `Sub Dir\..\..` / `/` / an absolute path / `Sub Dir\.\a.mp3` / `Sub Dir//a.mp3` / a directory → exit 1 with no writes. An external decoy `..\decoy\outside.mp3` is untouched. `--only` on an `ok` file → 0 changes without a backup. `--only` on an unreadable file → skipped with an error, exit 0. Dry-run on a fixable file → `changed_count=1` without writing. Cyrillic in a different case does not match because `--only` is case-insensitive only for ASCII. See §4.
- Backup guard: `--backup` inside the library (a subdirectory, the root itself, `\.\..`, a case change, a relative path, or a symlink into the library) → exit 1 `outside the library`, with no files touched and no directory created. A path with a nonexistent component before `..` → exit 1. A backup path occupied by an existing file → `failed_count=1`, original intact, no temp. The default backup is created as `<parent>/library-guard-backups/<stamp>/…` outside the library and contains the original. Relative root plus relative `--backup` works.
- Failures: a real read-only file and a file held by another process through `CreateFileW` with read-only sharing → exit 1, `failed_count=1 changed=0`, original intact, no backup, no temp. A backup path occupied by a file → failed, original intact.
- Symlinks: a file symlink `.mp3` → `unreadable: not a regular file`, with no dereference. A symlinked directory is not traversed (`files_scanned` does not include its contents). `fix --apply` changes neither link nor target. A `--backup` path through a symlink into the library is rejected. Blood's loader refuses to see symlink objects inside the package tree, so `cli_probe.py` removes the test links immediately after checking them.
- In this run `fix -x` interpreted the single-dash argument as a path and exited 1 when it did not exist. `scan -x` exited 2. Use the [documented command forms](../README.md#command-line).

### 3.4 Real library (read-only)

- The independent scanner check: a size + `mtime_ns` snapshot of 7,952 files and 301 directories before and after. `library-guard.exe scan <library>` returned exit 0 with no stderr in 2.03 seconds and produced 1,992,047 bytes.
- After the run: `changed=0 added=0 removed=0 dirs_changed=False`.
- The output was **byte-for-byte equal** to the archived baseline report (SHA-256 `7f842ba4f131c2b8…`), and all counts and warnings matched §1. `readable_mp3 + unreadable + unsupported = 3836+4+0 = 3840 = mp3`; `audio = 5691`.
- Separately, `date_non_year` appears for **one** file (`12 No Cameraman Around.mp3`, `TDRC=2024-07-10`), while `missing_year` is 1,328. An independent pass over `scan-real.json` confirms only one non-`YYYY` year value among readable MP3s. `mvp-spec.md` §3.2 mentions 39, which is a discrepancy in the original description, not in guard's code. A fresh scan reproduces 1/1328.

### 3.5 Copies of real files (113 passed, 0 failed)

- 14 files in a temporary library: 13 different real MP3s (v2.4 and v2.3, with `APIC` 120–990 KB, `USLT`, `COMM`, `WOAR/WOAF/WOAS`, `TLEN`, `TCON`, `TYER/TDAT` in v2.3; `12 No Cameraman Around.mp3`; empty `TIT2` in `Boulevard Depo`; empty `TALB` in `SEMATARY & Ghost Mountain`; `i61/tuborosho`; `TVETH, BATO`; `LIL KRYSTALLL`; zero-byte `Yeat`; LRC-as-MP3 `Ken Carson`) plus a copy of `Bladee — Lordship` with a `.MP3` extension.
- `scan`: 14 scanned, 12 readable, 9 fixable, 3 ok, 2 unreadable. Reports for each file matched the archived baseline report except for the path of the `.MP3` copy. The scan did not change the copy (SHA-256 + mtime).
- Dry-run did not change files. `fix --apply --backup`: `changed=9 failed=0`, exit 0. The backup contains complete originals for exactly the 9 changed files, and no temp files remain.
- For every changed file: version preserved; audio and ID3v1 tail byte-identical; foreign frames (including `APIC/USLT/COMM/WOAR/WOAF/WOAS/TLEN/TCON/TPE2`) have identical payload, flags, and order; unchanged target frames are raw-byte identical; mutagen reads the new values; every declared `changes[].after` value is visible in mutagen; `mb_album_id = md5(TPE2.lower().strip() + "---" + TALB.lower().strip())`; `TPOS=1/1`; `TPE2` unchanged; `TDRC=2024` for `12 No Cameraman`; `TIT2=Sitkom` and no invented `TDRC` for `Boulevard Depo`; `TPE1` for `i61` is `i61 / tuborosho`, and for `TVETH` it is `TVETH / BATO`; `TALB=Singles` for `GLOOMROOM`.
- Second scan: `fixable=0`, `ok=12`, `unreadable=2`, and `issues=[]` for every readable file. Second apply: 0 changes, no second backup, and no byte or mtime changes.

## 4. Behavior and limits observed during review

1. **CLI interface.** Both commands take the directory as a positional argument. Reports are JSON by default. `--only` filters by relative file path and `--backup` selects the backup location for a write.
2. **Backups and atomicity.** The default backup is a complete original file in a timestamped sibling directory. The program checks the backup length only. There is no cross-process lock or rename retry. In the busy-file test the command exited 1 and the original stayed intact.
3. **Unicode semantics of the formula.** `std.text.trim` handles ASCII spaces only. `std.text.lower` is simple Unicode lowercasing rather than Python's contextual `str.lower()`. On edge cases, the MD5 differs from the Python formula:
   - `TPE2="ΟΣ", TALB="Σ"`: guard `8fc0e709-feef-a0cd-8e65-7fd4c249e872`, Python `5967c599-c4db-c557-c1bf-26211348f554` (final sigma);
   - `TPE2="İSTANBUL", TALB="İ"`: guard `7381c9fa-cd5e-9e0a-ecd0-523b149c0e1d`, Python `68836828-7e4c-c4b3-1850-ac0b29aff445` (U+0130);
   - NBSP around `A` / `Singles`: guard `fc9985fd-56fe-7c46-3750-632fa45caa88`, Python after `strip()` — `1902f6c3-0a6a-3b18-a0dd-a85b4da366e4`.
   There are no mismatches in the real library. The scan and 14 real-file copies matched the formula. The risk applies only to future tags with Greek, Turkish, or Unicode whitespace. Full Python compatibility would require the SpecialCasing and Unicode-whitespace tables, outside the MVP scope.
4. **`TXXX:MusicBrainz Album Id` with empty TPE2.** Fallback uses the **normalized** resulting TPE1. For example, `i61/tuborosho` → `i61 / tuborosho`, with synthetic check `37d23aa8-59d6-5c6c-670b-7209bc3bbb6a`. The updated specification records this fallback. All 3,836 readable MP3s in the library have TPE2, so this does not occur in real data.
5. **Malformed foreign `TXXX`.** If a `TXXX` with flags=0 has an undecodable description or value, for example payload `[0x03]` without a NUL, the whole file is marked `unreadable` (`malformed TXXX frame: …`), although mutagen simply ignores such a frame. This is a conservative refusal without writing. It is safe, but stricter than the specification.
6. **`no_id3` is not included in summary counters.** An MP3 without ID3v2 (starting with an MPEG sync) receives `tracks[].status="no_id3"` and `error="missing ID3v2 tag"`, but `ScanReport` has no `no_id3` field. Therefore `mp3` can be greater than `readable_mp3 + unreadable + unsupported` (on the test, 7 versus 6). There are no such files in the real library. All 3,840 MP3s have ID3v2 or are unreadable. The field was not added to avoid changing the JSON schema or GUI contract.
7. **`--only` matching.** The filter compares relative report paths with ASCII-only case folding. Use the exact spelling for non-ASCII paths. Internal dot segments and doubled separators can prevent a match. If no track matches, the command exits 1.
8. **Artist dictionary.** Normalization cleans, splits and deduplicates without a dictionary or transliteration step. Artist names are never remapped from a local canonicalization file.
9. **ID3 header.** The revision byte is not validated and is reset to 0 on write. Header flags other than 0 produce `unsupported` (unsync / extended / footer). The MVP specification allows this (`rev=0`, flags=0).
10. **File attributes.** The checks did not establish preservation of hidden or system flags, creation time, ACLs or other filesystem metadata across replacement. Do not infer metadata preservation from the audio checks.
11. **Performance and memory.** `inspect_one` reads the whole tag body into memory, up to 256 MiB according to the synchsafe header and file size. A huge valid tag could require substantial memory. The largest tag in the real library is about 410 KB according to the spec. Only rejection when `tag_size > file_size-10` was checked, not a real 200 MiB file.

## 5. Author test quality

- 35 tests (`norm_tests.blood` 8, `id3_tests.blood` 15, `cli_tests.blood` 12) all run and pass in a fresh run (`BLOOD_NO_VERDICT_CACHE=1`). No weak or tautological tests that would pass with broken behavior were found in the checked paths. Parser tests check exact errors and statuses, order and payload of foreign frames, the audio tail, tag/padding sizes, v2.3/v2.4 versions, keyword frames, and `TXXX`. CLI tests cover MemFs dry-run/apply/only/backup guard/SimFs faults. Property tests run 8 seed cases.
- Before the review, the test `"duplicate MB TXXX frames are updated in place…"` locked in D1's defective behavior. There were no tests for read-only files, non-ASCII frame IDs, or empty `--only`, and no post-write rollback test. The `verify` failure branch in `apply_one` was checked only by reading the code. SimFs tests cover only backup-write and target-write failures. Our regression tests were added to `id3_tests.blood` and `cli_tests.blood`.
- A native regression test now covers the read-only case. Other NTFS cases such as locks and symlinks were exercised separately.

## 6. Not checked / residual risks

- **Post-write rollback.** We could not force `verify_new_file` to fail on a real file system after writing and trigger restoration through `Fs.write`. The path was checked only by reading the code and indirectly through `verify_new_file` / SimFs faults before writing. If reading fails after a successful replacement, the code attempts to restore the original bytes held in memory. If that also fails, the report says `restore failed` and the file could remain new or damaged. This is an extreme double-failure case.
- We did not check real 200+ MiB ID3 tags, more than 1 million files, depth greater than 2 (the library has depth 2), unreadable subdirectories (`walk_dir` silently skips them and has no separate report), Windows 8.3/short names or UNC paths in the backup guard, network file systems, concurrent `fix` runs without a lock, antivirus or open Navidrome handles during rename, or Navidrome/Feishin behavior after edits. The latter was checked only with mutagen and the custom parser.
- Cross-platform behavior (POSIX): tests and real runs were Windows x64 only. POSIX `std` branches were not run. POSIX read-only handling was covered only by `open(O_WRONLY)` logic.
- Residual data risks: the Unicode formula on edge cases (§4.3), no artist canonicalization (§4.8), loss of non-read-only attributes/ACLs during replacement (§4.10), conservative refusal of malformed foreign `TXXX` (§4.5), incomplete CLI relative to §5.1 (§4.1–4.2), and no `no_id3` counter (§4.6).

## 7. Files changed

- `id3.blood` — `parse_body` (non-ASCII frame ID → unreadable), `analyze_tag` (duplicate target `TXXX` → unsupported).
- `cli.blood` — `apply_one` (open `WriteOnly` before backup/replacement), `parse_args` (empty or empty-after-normalization `--only`, empty `--backup` → usage).
- `id3_tests.blood` — updated duplicate `TXXX` test, added non-ASCII frame-ID test.
- `cli_tests.blood` — added native read-only test, extended `parse_args` tests.
- Local verification scripts and logs were used for this review and are outside the public test suite.
- `docs\review-core.md` — this report.
- `library-guard.exe` rebuilt from the final code.
