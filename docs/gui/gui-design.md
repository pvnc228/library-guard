# Library Guard GUI design and validation

This document records the original Blood 0.0.23 Windows implementation and its tests. The original screenshots show the Russian UI. The current build defaults to English, with Russian available through `--lang ru`. See [upgrade notes](../upgrade.md) for the later run.

## 1. Overview

The native GUI and CLI share the same scanner and writer. The GUI starts empty, reads the selected folder on demand, previews individual changes and asks for confirmation before writing. It rescans after saving. Only fixture copies were used for write tests.

The original build passed 48 core and 27 GUI tests. The interactive test applied 23 tag changes across eight fixture files. A separate read-only run scanned the real library in 2.31 seconds. All 7,952 file sizes and modification timestamps matched before and after.

## 2. Files and boundaries

| File | Responsibility |
|---|---|
| package.blood and package.lock | CLI entry and explicit UI FFI and relayout permissions. The original lock pinned ui, abi and ui.* to f3fc22cb. |
| gui_model.blood | Launch options, counters, labels, display fallbacks, search and filtering, independent of UI and I/O |
| gui_state.blood | App, Msg, Mode, Dialog, Toast, Effect, pure update logic, selection, scrolling and result handling |
| gui_view.blood | Palette, layout, custom controls and drawing without ui.kit |
| gui_main.blood | WindowHost, input loop, scan and fix, backup preview and error conversion |
| gui_tests.blood | Model, state transitions, headless Scene and FakeShell interactions, integration with real fixture reports |

See the [build instructions](../../README.md#build-on-windows) and [current screenshots](../upgrade.md#interface).

## 3. Core integration

### 3.1 Reports and counters

The GUI consumes ScanReport, TrackReport, Change and FixReport directly. Track indices refer to one path-sorted report. A new scan replaces that report. A missing title falls back to the filename, then the path, then Untitled.

- Total is the number of track rows. Readable MP3 and FLAC counts are separate. M4A files counted by the scanner have no editable rows.
- OK and Fixable come from track status. The number of proposed changes sums the change lists of fixable rows. The primary action uses this sum, not the file count.
- Warnings counts tracks with at least one warning, including fixable tracks. The most frequent warning comes from warnings_summary. Broken combines unreadable, unsupported and no_id3.
- The model also tracks per-format OK and fixable counts. No production totals are hardcoded.

### 3.2 Window loop and effects

The application uses a public host loop to display a busy frame before running a blocking operation. A [separate experiment](../upgrade.md#an-effectful-handler-works-with-uirun) confirmed that ui.run also accepts a filesystem-aware handler when the entry point supplies the capability.

```text
Open a window at 1180 × 760, minimum 1140 × 680
Create the scene, step the host and present the first frame
While the window remains open
    Poll inputs with a 16 ms timeout, draw and update
    Present any frame produced during event routing
    If a scan or apply is pending
        Finish presenting the busy state
        Run the blocking core call in the effect-capable scope
        Redraw with the result
Close the window on exit
```

Scan clears filters, selection and the previous notification. It sets Scanning and schedules Effect.Scan. Scans are ignored while a dialog is open. Confirmation enters Applying and schedules Effect.Apply. Further confirmations and cancellations are ignored while applying.

On scan success, default_backup_dir supplies the preview. The list selects and scrolls to the first fixable track, falling back to the first row. I/O failure enters Error with the reported path problem. Edit path restores focus, and Retry scan runs the same scanner. F5 and Enter request a scan when the dialog is closed.

Apply calls `fix_root(path, true, "", preview_backup_dir)` and rescans the folder. The preview is passed through as the actual backup argument. If unavailable, the core chooses the default path. The result notification reports changed files, failures, tag changes and the actual backup location.

- A partial failure shows the first failed result and keeps remaining candidates visible. When Fixable empties, the view switches to All and retains the selected track where possible.
- A GuardError or IoError during fix keeps the existing report, reports failure and re-enables the action.
- If the write completes but the rescan fails, the result stays visible. Error mode clears stale tracks.
- Notifications persist until dismissed or replaced by another scan or apply. The prototype's timer, mock flags, demo data and simulated progress were removed.

The busy frame is visible during I/O. Input handling pauses until the synchronous operation returns. A long operation can trigger Windows' unresponsive-window indicator. A background worker and result channel would allow the UI to remain interactive.

### 3.3 Layout and interaction

The dark surfaces use #14120F, #1E1B17 and #26221D. Accent, success, warning and danger are #E8A33D, #86D9A0, #E8C468 and #F07A6A. Segoe UI Variable and Cascadia Mono rendered Cyrillic in the captured windows.

The source bar accepts `--library <dir>` or `--library=<dir>`, with a machine-specific initial value when omitted. Set the folder explicitly before scanning. Help prints usage. Unknown flags exit 2. The empty screen offers a read-only scan. Scanning shows skeleton rows and a static description of ID3 and Vorbis work.

Metric cards open the corresponding Fixable, Warnings or Broken filter when populated. Fixable turns neutral at zero. Broken distinguishes unreadable-only results from mixed problems. All four tabs include counts. Case-insensitive multiword search checks title, artist, album, album artist and path, including Cyrillic. Clearing search restores field focus. Empty results offer a filter reset.

The virtual list uses 56-point rows with title, path, artist, album and a status chip. The detail pane shows status, file path, MP3 ID3 version or FLAC Vorbis format, current tags and before/after cards. A missing value is marked unset. Raw frame names are preserved. Hints match ID3 and Vorbis keys case-insensitively, including date, artist, albumartist, album, title, tracknumber, discnumber and both MusicBrainz album ID spellings.

Issues and warnings are separate. Cases include empty album, disc or title, spam, missing artist or album artist and invalid dates. The sticky footer explains preservation of MP3 APIC/USLT or FLAC PICTURE, seek tables and other comments. **Filters and selection do not restrict writes.** Confirming triggers a fresh scan of the entire folder. The confirmation dialog shows fixable files, changes, OK files and the backup path. Escape or a click on the scrim cancels. Clicking the dialog background does nothing. Both buttons are disabled during writes.

## 4. Original screenshots

The numbered captures below are archived with the original 0.0.23 build. They show the author’s test environment. For portable examples see the [current gallery](../upgrade.md#interface).

| Capture | Observed state |
|---|---|
| [01](https://github.com/pvnc228/library-guard/blob/392e44c0ab83d13e9cc1ae137a5597ac2eda6501/docs/gui/01-main-real-library.png) | Real scan. 5,594 tracks, 5,495 OK, 95 fixable, 177 changes, 2,224 with warnings and four broken. The selected FLAC date changes from 2026-12-25 to 2026. No writes. |
| [02](https://github.com/pvnc228/library-guard/blob/392e44c0ab83d13e9cc1ae137a5597ac2eda6501/docs/gui/02-scanning-real.png) | Real scan in progress with disabled button and skeletons |
| [03](https://github.com/pvnc228/library-guard/blob/392e44c0ab83d13e9cc1ae137a5597ac2eda6501/docs/gui/03-empty.png) | Initial view with the folder prefilled |
| [04](https://github.com/pvnc228/library-guard/blob/392e44c0ab83d13e9cc1ae137a5597ac2eda6501/docs/gui/04-fixture-scanned.png) | 17 rows, four readable MP3s and six readable FLACs. The selected MP3 shows a TIT2 change. |
| [05](https://github.com/pvnc228/library-guard/blob/392e44c0ab83d13e9cc1ae137a5597ac2eda6501/docs/gui/05-fixture-flac-detail.png) | Third fixable row, 02_fix.flac. Six changes including i61/tuborosho → i61 / tuborosho. |
| [06](https://github.com/pvnc228/library-guard/blob/392e44c0ab83d13e9cc1ae137a5597ac2eda6501/docs/gui/06-fixture-dialog.png) | Eight files, 23 changes, two OK and the real preview path |
| [07](https://github.com/pvnc228/library-guard/blob/392e44c0ab83d13e9cc1ae137a5597ac2eda6501/docs/gui/07-fixture-applied.png) | Eight fixed, zero errors, ten OK, zero fixable, three warnings, seven broken |
| [08](https://github.com/pvnc228/library-guard/blob/392e44c0ab83d13e9cc1ae137a5597ac2eda6501/docs/gui/08-fixture-rescanned.png) | No changes remaining. Apply is disabled. |
| [09](https://github.com/pvnc228/library-guard/blob/392e44c0ab83d13e9cc1ae137a5597ac2eda6501/docs/gui/09-error.png) | Missing folder, retry and edit path actions |

## 5. Original validation

### 5.1 Commands

Check and lint exited 0. Lint emitted three swappable_str_params advisories, two in cli.blood and one in metric_card. With BLOOD_NO_VERDICT_CACHE=1, all 75 tests executed and passed. Both builds exited 0. The CLI was 875,008 bytes and the GUI 1,913,344 bytes. The CLI reported library-guard 0.1.0.

The read-only CLI scan took 3.77 seconds with empty stderr. Of 7,952 files, 3,836 MP3s were readable (3,759 OK and 77 fixable), as were 1,754 FLACs (1,736 OK and 18 fixable). There were 97 M4As, four unreadable tracks and zero unsupported rows. Warning counts were missing_year 1,328, spam_url 19, tpe2_collab 47 and track_total_present 1,441. Categories overlap.

### 5.2 The original 27 GUI tests

Tests covered launch arguments, localized labels, plural forms, counters, top warning selection, Unicode search, tabs, no matches, selection, scroll clamping and state transitions. Headless checks exercised field focus and commits, clear and reset, keyboard shortcuts, metric cards, pointer events, dialog cancellation and confirmation, duplicate actions, toasts, errors, retry and the minimum window size. Scanning the two actual fixture directories yielded six and eleven tracks. Derived counters and FLAC chips were checked against the core reports.

### 5.3 Interactive fixture run

The original harness combined both fixture trees without manifest.json. The 17 files comprised five MP3s and twelve FLACs. Four were unreadable, two unsupported and one lacked ID3. Eight were fixable, evenly split by format.

The original e2e_fixture.ps1 clicked Scan (1038,100), Fixable (165,272), the third row (220,462), Apply (953,707), the detected confirm button center (719,546) and Scan again. verify_fixture.py used Python 3.13.3, mutagen 1.48.1 and separate ID3 and FLAC checks. It exited 0 with VERIFY OK.

- Exactly eight files changed. The other nine matched their inputs. The backup folder 261456493660700 contained eight byte-identical originals.
- Rescanning found ten OK and zero fixable. A CLI dry run reported zero changes and failures.
- Four MP3 audio tails and major ID3 versions matched. Mutagen reported the planned tag values.
- Four FLAC audio streams and all blocks except VORBIS_COMMENT and PADDING matched. Comments contained the planned values.

### 5.4 Real library, read only

The e2e_real_scan.ps1 run took 2.31 seconds from click to ready. The window remained responsive during polling. The harness stopped the process forcibly (exit −1). It never clicked Apply. The before and after JSON snapshots matched all 7,952 sizes and LastWriteTimeUtc ticks. No CLI or GUI processes remained.

## 6. Limits

Writing the 95 real files and backing up roughly half a gigabyte was never attempted. Partial writes, guard errors and failed rescans were tested headlessly. The live error case covered a missing folder. Live keyboard entry, hover and press animations, resizing, normal title-bar close and DPI at 125–150% were outside the original run. Captures used 100%. There is no scrollbar thumb, arrow-key navigation, transliteration or morphological search. Windows support in the original UI package was experimental.
