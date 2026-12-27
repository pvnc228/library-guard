# library-guard

![written in Blood](https://img.shields.io/badge/written%20in-Blood-crimson)
![built by AI agents](https://img.shields.io/badge/built%20by-AI%20agents%20in%20~1.5%20hours-orange)
![license MIT](https://img.shields.io/badge/license-MIT-green)

**A safety-first metadata guard for your local music library, written in [Blood](https://blood-lang.org).**

`library-guard` scans MP3 (ID3v2.3 / v2.4) and FLAC (Vorbis comments), shows exactly what would change, and applies tag fixes **atomically** — without touching audio, cover art, lyrics, seek tables, or unknown metadata blocks.

> **Written in Blood, literally.** The whole product — ID3/FLAC codecs, normalization rules, CLI, tests, and native GUI — is Blood 0.0.23 code. It was built by AI agents in about 1.5 hours as a real-world test of Blood's standard library, ownership/effects model, and native `pkg/ui` toolkit. Independent review passes found and fixed 4 defects; stress runs covered 25,216 property cases with zero failures.
>
> After building it: **[a candid review of Blood 0.0.23](docs/blood-review.md)** (Russian) — what worked, what broke, and where the pre-alpha edges are.

![library-guard native GUI](docs/gui/01-main-real-library.png)

## What it does

| Command | Behavior |
|---|---|
| `library-guard scan <dir>` | Read-only audit. Prints a deterministic JSON report. Reads only ID3 tags / FLAC metadata headers, never whole audio files. |
| `library-guard fix <dir>` | Dry-run: prints the plan, writes nothing. |
| `library-guard fix <dir> --apply [--backup <dir>] [--only <relpath>]` | Applies fixes atomically; full original file is backed up **outside** the library before every write. |
| `library-guard-gui.exe [--library <dir>]` | Native Blood GUI (Russian UI): metrics, virtualized list, search/filter, before → after diff, confirmation dialog, apply + rescan. |
| `library-guard --help` / `--version` | Usage / version. Exit codes: `0` ok, `1` runtime/write errors, `2` usage error. |

Example report fields: `root`, counters (`files_scanned`, `audio`, `mp3`, `flac`, `m4a`, `readable_mp3`, `readable_flac`, `ok_mp3`, `fixable_mp3`, `ok_flac`, `fixable_flac`, `ok`, `fixable`, `unreadable`, `unsupported`, `with_warnings`), `warnings_summary`, and `tracks[]` with relative `path`, `format`, `status`, ID3 version, current tags, `issues`, `warnings`, and ordered `changes[{frame,before,after}]`.

### What gets fixed

**MP3 (ID3v2.3 / v2.4, version preserved):**
- `TXXX:MusicBrainz Album Id` → canonical `md5(trim(lower(albumartist)) + "---" + trim(lower(album)))` formatted as `8-4-4-4-12` (album artist = `TPE2`, falling back to `TPE1`).
- `TDRC` / `TYER` → first `(19|20)\d{2}` year (`2024-07-10` → `2024`); missing year is never invented.
- `TPE1` → safe collab cleanup: tight `/` (`i61/tuborosho` → `i61 / tuborosho`), `;`, `feat.` / `ft.` / `featuring`, `SpotubeDL.com`, NULs, edge whitespace, case-insensitive dedupe. `AC/DC` is protected; `,`, `&`, ` x ` are not split.
- `TIT2` → spam/NUL/trim cleanup, leading `N. ` track-number stripping (fills `TRCK` only when it is empty), empty title recovery from `Artist - Title` filename.
- `TALB` empty → `Singles`.
- `TPOS` empty / `0` → `1/1`.

**FLAC (Vorbis comments):**
- `MUSICBRAINZ_ALBUMID` → same canonical formula.
- `DATE` → first 4-digit year (`2026-12-25` → `2026`).
- `ARTIST` → same safe collab normalization as `TPE1`; `ALBUMARTIST` is read-only.
- `TITLE` / `TRACKNUMBER` → same cleanup, leading-number, filename-recovery rules.
- `ALBUM` empty → `Singles`; `DISCNUMBER` empty / `0` → `1/1`.
- Key spelling is preserved for existing keys; newly added keys are uppercase. Vendor string, comment order, duplicate non-target keys (`GENRE`, …), `PICTURE`, `SEEKTABLE`, `APPLICATION`, `STREAMINFO`, and audio frames are preserved byte-for-byte. Changing `VORBIS_COMMENT` absorbs/grows the `PADDING` block so audio offsets stay stable when possible.

**Never touched:** audio bytes, `APIC` / `USLT` / `SYLT` / `COMM` / `TLEN` / `PRIV` / unknown ID3 frames, ID3 major version, ID3v1 trailer, `TPE2`, `TRCK` `n/total`, `TALB == TIT2`, `TCON`, FLAC `PICTURE` / `SEEKTABLE` / `APPLICATION` / `STREAMINFO` / vendor / non-target comments. M4A is counted but never modified. No network calls. `fix` does not regroup albums, rename files, or touch `.lrc` files.

### Safety model

1. `scan` and `fix` dry-run are read-only; `scan` reads only metadata blocks (not 24 GB of MP3 / 32 GB of FLAC audio).
2. Read-only files fail before any backup or write.
3. Original full file is copied to a backup directory **outside** the library (default: sibling `library-guard-backups/<timestamp>`, or `--backup <dir>`; a backup inside the library is rejected).
4. New file bytes are built in memory, re-parsed with the same parser, and verified **before** writing: target values match the plan, every foreign ID3 frame / FLAC metadata block and all non-target FLAC comments are byte-identical, and the audio tail has the same length and SHA-256.
5. Write goes through Blood's durable atomic replace (`std.sys.Fs.write`: sibling temp → fsync → rename). No in-place writes.
6. Written file is read back and verified again; on mismatch the original is restored from the in-memory backup bytes.
7. Per-file errors (I/O, read-only, verify, backup) are reported individually and do not corrupt the file or stop the batch; exit code is `1` if any file failed.

## Numbers on the author's library

Snapshot: 2026-12-27, read-only `scan` of `Q:\music\library`. The library changes over time, so your numbers will differ.

| Metric | Value |
|---|---:|
| Files scanned | 7,952 |
| Audio files | 5,691 — 3,840 MP3, 1,754 FLAC, 97 M4A |
| Tracks in report (MP3 + FLAC) | 5,594 |
| Readable | 3,836 MP3 + 1,754 FLAC |
| In order | 5,495 |
| **Fixable** | **95** files — 77 MP3 + 18 FLAC; **177 tag changes** |
| Unreadable | 4 (3 zero-byte MP3 + 1 LRC text renamed to `.mp3`) |
| Warnings (not auto-fixed) | 2,224 files — mostly `missing_year` (1,328) and `track n/total` (1,441) |

Fix breakdown on that snapshot:
- **MP3 (141 changes across 77 files):** canonical MB id 76, `TPOS` 42, `TPE1` 17, `TALB` 4, `TIT2` 1, `TDRC` 1.
- **FLAC (36 changes across 18 files):** the 18 root `Король` files — `DATE 2026-12-25 → 2026` and `MUSICBRAINZ_ALBUMID → 4329dac5-22c0-f683-c3c7-299521175a42`.
- Warm scan time: **~1.3–3.8 s** (reads metadata only). First cold scan on a spinning disk was much slower (~97 s).

> During development, `fix --apply` was only ever run on fixture copies and copies of real files in `scratch/`, **never on the live library**. If you use `--apply` on your own library, keep the backup it creates (or back up yourself).

## Build

Tested on Windows 11 x64 with **Blood 0.0.23** (`#5451f8f8`), LLVM/Clang **21.1.8**, Visual Studio 2022 C++ build tools, and Windows SDK 10.0.26100. Blood on Windows is experimental.

Prerequisites:
- Blood 0.0.23 compiler + its `std-store` from the [Blood releases](https://github.com/anomalyco/blood/releases/tag/v0.0.23).
- Clang 16+ and `lld-link.exe` (LLVM 21.1.8 is what Blood's CI pins), plus MSVC C++ Build Tools + Windows SDK for native builds.
- `clang.exe` and `blood.exe` on `PATH` (or `BLOOD_CC` pointing at `clang.exe`).
- Network access once for `blood pkg fetch` (`pkg/ui` is pinned in `package.lock` to Blood `v0.0.23`).

```powershell
# from the repository root, with blood + clang on PATH
blood pkg fetch
blood check
BLOOD_NO_VERDICT_CACHE=1 blood test    # fresh run: 75 tests (48 core + 27 GUI headless)

blood build library_guard.main     -o library-guard.exe
blood build library_guard.gui.main -o library-guard-gui.exe
```

On PowerShell 5.1 set the env var as `$env:BLOOD_NO_VERDICT_CACHE='1'`. If the cache directory is rejected for being inside the checkout, use a cache outside the project. Detailed setup notes from this machine: [docs/toolchain.md](docs/toolchain.md).

There is no prebuilt release yet; build from source. Tests and CLI use only Blood's standard library; the GUI depends on `pkg/ui` from the Blood repository.

## Usage

```powershell
# read-only audit → JSON report
.\library-guard.exe scan Q:\music\library > report.json

# see the plan without writing anything
.\library-guard.exe fix Q:\music\library

# apply fixes; backup defaults to <library parent>\library-guard-backups\<timestamp>
.\library-guard.exe fix Q:\music\library --apply

# apply to one file and use an explicit backup directory
.\library-guard.exe fix Q:\music\library --apply --only "Bladee — GLUEE\1. Bladee - Deletee (Intro).mp3" --backup Q:\backups\lg

# native GUI (Russian UI); path can be passed as an argument
.\library-guard-gui.exe --library Q:\music\library
```

The GUI opens in an empty state; press **Сканировать** (`F5`/`Enter`). It shows cards (tracks, in order, fixable, warnings, broken), a virtualized list with search and filters, per-track diff, and an **Применить N правок…** button with a confirmation dialog. Application rescans the library afterwards and reports the real backup path.

More GUI screenshots: [docs/gui/](docs/gui/) — scanned, FLAC detail, dialog, applied, error.

## Verification & tests

- **75 / 75** tests pass on a fresh run: 48 core (`norm`, `id3`, `flac`, `cli`) + 27 headless GUI tests (`ui.Scene` + fake shell, no window needed).
- **Stress/flakiness check:** 10/10 full runs; 11,001 unique seeds per Tape property test (25,216 property cases), plus fuzzing — 0 failures; 5/5 real-library `scan` runs byte-identical; 5/5 `fix --apply` runs on fresh copies identical. See [docs/flakiness.md](docs/flakiness.md).
- **End-to-end:** synthetic MP3/FLAC fixtures and copies of real files were fixed and independently checked with Python + mutagen 1.48.1: ID3 major version preserved, foreign frames/blocks and non-target comments byte-identical, FLAC audio offset/size preserved (padding absorbed deltas), audio-tail SHA-256 unchanged, backups byte-identical to originals, second apply = 0 changes.
- **Independent review:** [docs/review-core.md](docs/review-core.md) — 4 real defects found and fixed (duplicate MB `TXXX`, read-only file overwritten, `--only ""` disabling the filter, non-ASCII frame IDs), with regression tests.
- **Live GUI E2E:** real mouse clicks on fixture copies (scan → select FLAC track → confirm dialog → apply → rescan) verified on disk by script; real library was only scanned, never modified; 7,952-file snapshot before/after unchanged.

## Known limitations & non-goals

- **M4A (97 files here) is counted, not parsed or fixed.** No OGG/Opus.
- No network lookups (Last.fm/Deezer), no album regrouping, no file renaming, no `.lrc` handling, no `TRCK n/total` normalization, no canonical-artist dictionary/transliteration (the data source has a `suicideboys → "$"` bug — deliberately excluded).
- MP3 parsing supports ID3v2.3/2.4 only; files with unsupported header flags, duplicate target keys, encrypted/compressed target frames, or broken structure are reported as `unsupported`/`unreadable` and left untouched. FLAC requires `fLaC` at byte 0 (ID3-prefixed FLAC is unsupported); duplicate target Vorbis keys and multiple `VORBIS_COMMENT` blocks are rejected.
- The GUI runs `scan` and `fix` on the UI thread after painting the "Сканирую…" / "Применяю…" frame. Scans are typically a few seconds; applying 95 files with a ~0.5 GB backup can freeze the window longer. Moving work to a worker thread is a future improvement.
- GUI text is Russian only; no scrollbar thumb, no arrow-key list navigation, no transliteration search; Windows DPI 125–150% was not visually tested.
- `pkg/ui` on Windows is experimental in Blood 0.0.x; MVPs on other platforms would need `pkg/ui` support there (core CLI logic is stdlib-only).
- UI generator/authoring paths in the specs (`Q:\...`) are from the original development machine.
- Blood is pre-alpha and has no backward compatibility before 1.0; the project pins `pkg/ui` via `package.lock` and targets Blood 0.0.23.

## Repository layout

```text
library-guard/
├── model.blood          # shared JSON report/fix models
├── norm.blood           # MB album id, artist/title/year/name normalization
├── id3.blood            # ID3v2.3/2.4 parser, planner, writer, verifier
├── flac.blood           # FLAC metadata / VORBIS_COMMENT parser, planner, writer, verifier
├── cli.blood            # arg parsing, scan_root, fix_root, apply/backup/verify, main
├── gui_model.blood      # GUI view-model, filters/search/labels (pure)
├── gui_state.blood      # GUI state, messages, update (pure)
├── gui_view.blood       # native UI drawing
├── gui_main.blood       # window loop, real scan/apply wiring, entry library_guard.gui.main
├── *_tests.blood        # 48 core + 27 GUI headless tests
├── package.blood        # package manifest (deps: pkg/ui)
├── package.lock         # pins pkg/ui to Blood v0.0.23
├── fixtures/            # synthetic MP3/FLAC fixtures + Python generators/oracles
├── docs/                # specs, API notes, reviews, GUI screenshots
├── LICENSE              # MIT
└── README.md
```

## Documentation

- [docs/blood-review.md](docs/blood-review.md) — honest review of Blood 0.0.23 after building this project (Russian): strengths, bugs, tooling gotchas, verdict, wishlist.
- [docs/mvp-spec.md](docs/mvp-spec.md) — MP3 rules, canonical MB album id formula, library measurements (initial scope).
- [docs/flac-spec.md](docs/flac-spec.md) — FLAC metadata structure, rules, byte-level rebuild/verify algorithm, fixtures.
- [docs/review-core.md](docs/review-core.md) — independent core review: defects found/fixed, edge cases, residual risks.
- [docs/flakiness.md](docs/flakiness.md) — seed sweeps, repeat runs, determinism checks.
- [docs/gui/gui-design.md](docs/gui/gui-design.md) — GUI design system, state machine, integration notes, screenshots.
- [docs/blood-api.md](docs/blood-api.md) — verified Blood 0.0.23 syntax/API cheat sheet used while building.
- [docs/toolchain.md](docs/toolchain.md) — exact Windows toolchain setup (LLVM 21.1.8 + Blood 0.0.23, checksums).
- [docs/gui-spike.md](docs/gui-spike.md) — feasibility spike for native `pkg/ui` on Windows.

## License & credits

MIT © 2026 pvnc228. See [LICENSE](LICENSE).

Built with [Blood](https://blood-lang.org) by anomaly. **Written in Blood** — literally. Built by AI agents in about 1.5 hours; independent review and test passes are documented in `docs/`.
