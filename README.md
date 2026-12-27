# library-guard

Inspect MP3 and FLAC tags, review proposed edits and back up originals before saving. Library Guard runs offline on Windows. The command-line tool and native desktop app share the same scanner and writer, both written in [Blood](https://blood-lang.org).

The [original development report](docs/blood-review.md) covers the 90-minute prototype. The [follow-up](docs/upgrade.md#rechecking-the-original-findings) revisits the Windows and UI findings on Blood 0.0.25.

![Proposed changes for a FLAC test file](docs/gui/en/detail.png)

**Before you apply changes**, check the proposed album IDs. This tool uses a local grouping convention. It can replace a genuine MusicBrainz release ID with a synthetic one. There is no switch to exclude individual tag rules.

## Build on Windows

Use the [Blood 0.0.25 Windows x64 release](https://github.com/anomalyco/blood/releases/tag/v0.0.25) with its bundled standard library. Install the Visual Studio C++ build tools and Windows SDK. Put `blood.exe`, `clang.exe` and `lld-link.exe` on PATH. The [toolchain guide](docs/toolchain.md) lists the versions tested.

Run these commands in PowerShell from the repository root. Fetching the locked packages requires GitHub access on a fresh machine.

```powershell
blood --version
blood pkg fetch
blood check
$env:BLOOD_NO_VERDICT_CACHE = '1'
blood test
blood build library_guard.main -o library-guard.exe
blood build library_guard.gui.main -o library-guard-gui.exe
```

The test suite includes 48 core tests and 28 GUI tests. The GUI tests run without an open window. See the [0.0.25 verification report](docs/upgrade.md) for the results and limitations.

## Try it on copies

Start with the included test files. The following example makes a new temporary directory for each run. Some of the files are intentionally malformed.

```powershell
$demo = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
$music = Join-Path $demo 'Music'
New-Item -ItemType Directory -Path $music | Out-Null
Copy-Item -Path .\fixtures\library, .\fixtures\flac_library -Destination $music -Recurse
.\library-guard.exe scan $music
.\library-guard.exe fix $music
```

Both commands are read-only. Expect 17 track reports, eight fixable files and 23 proposed tag changes. The extra fixture manifest counts as a file, not a track.

### Desktop app

```powershell
.\library-guard-gui.exe --library $music
```

Choose **Scan** or press **F5** or **Enter**. Select a track to compare the current and proposed tags. **Apply** opens a confirmation dialog showing totals and the backup folder. The app rescans after saving.

**Search, tabs and the selected row only affect the view.** Confirming applies the rules to the entire folder, including hidden rows. The app scans again when applying, so avoid editing the folder between preview and confirmation. Use the CLI for a single file.

English is the default. Add `--lang ru` for Russian. For your own collection, pass its folder with `--library` or edit the path field before scanning. [See the interface](docs/upgrade.md#interface).

### Command line

To change one test file, use its path relative to the scanned folder. Run this on the fresh demo before applying changes in the GUI.

```powershell
$track = 'library/Singles/03_no_year.mp3'
.\library-guard.exe fix $music --only $track
.\library-guard.exe fix $music --only $track --apply --backup (Join-Path $demo 'Originals')
.\library-guard.exe fix $music --only $track
```

Use the exact relative path listed by the scanner. Matching ignores ASCII case only. The final preview should have `changed_count = 0`. To fix all remaining demo files, run `.\library-guard.exe fix $music --apply`. A new default backup folder is created beside the library when a file needs writing.

| Command | Result |
|---|---|
| `scan <dir>` | JSON counts, warnings and per-track fields including relative path, status, issues and ordered before/after changes |
| `fix <dir> [--only <relative-path>]` | JSON preview. The `changed` array lists candidates. No files are written. |
| `fix <dir> --apply [--only <relative-path>] [--backup <dir>]` | Per-file results and the backup location. Check `failed_count` even if other files succeeded. |
| `--help` or `--version` | Usage or application version |

Exit status 0 means the command completed, including scans that found unreadable tracks. Status 1 indicates a runtime or write failure. Status 2 indicates incorrect usage. In a dry run, a candidate can appear as `skipped` in `results` because no write occurred. Inspect `changed` for the plan.

## What changes

| Field | Rule |
|---|---|
| Artist | Clean whitespace, NULs and known download spam. Normalize supported separators such as `feat.`, semicolons and tight slashes. Preserve `AC/DC`. Commas, ampersands and spaced `x` are left alone. |
| Title and track | Clean the title and remove recognized leading track numbers. Fill an empty track number where possible. Recover missing titles from filenames when possible. Existing track totals stay intact. |
| Album and disc | An empty album becomes `Singles`. An empty or zero disc becomes `1/1`. |
| Date | Extract the first year from 1900 through 2099 from `TDRC` (ID3v2.4), `TYER` (ID3v2.3) or `DATE` (FLAC). Missing or unrecognized years are left alone. |
| Album ID | Use the trimmed album artist, falling back to the normalized track artist, and the final trimmed album. Lowercase both, join with `---`, hash with MD5 and group the hex digits as `8-4-4-4-12`. FLAC skips this rule if both artist fields are empty. |

The ID goes into `TXXX:MusicBrainz Album Id` or `MUSICBRAINZ_ALBUMID`. This is a grouping key. There is no online lookup. Album artist is read-only. The tool does not move files, regroup folders or contact a music server.

## What to check before a large run

- Keep an independent backup and enough free space for full originals and a temporary replacement. Use a fresh backup folder outside the library. Reusing an explicit path can overwrite an earlier backup.
- Each write replaces one file. There is no batch rollback or lock across runs. Close other tag editors and avoid overlapping runs.
- The writer verifies the proposed file in memory, checks the backup length, replaces the file and verifies it again. A failed readback triggers an attempt to restore the original. Check errors for a failed restore. Audio, foreign frames and non-target metadata are checked for preservation.
- Scans inspect metadata. Applying changes reads entire files into memory. Both operations run on the GUI thread and can temporarily block input.
- MP3 support covers ID3v2.3 and v2.4. FLAC requires a native FLAC stream and a supported Vorbis comment block. The scanner reports missing tags, unsupported structures and unreadable files separately. M4A is counted only. There is no Ogg or Opus tag editor.

## Engineering notes

- [Experience report](docs/blood-review.md) and [0.0.25 rechecks](docs/upgrade.md) cover the original 0.0.23 build and what changed on retesting.
- [MP3 design](docs/mvp-spec.md), [FLAC specification](docs/flac-spec.md) and [GUI behavior](docs/gui/gui-design.md) explain the implementation.
- [Core review](docs/review-core.md) and [early determinism tests](docs/flakiness.md) document earlier builds and their test scope.
- [Blood API notes](docs/blood-api.md) and [native GUI experiment](docs/gui-spike.md) record the original development work.

[MIT license](LICENSE)
