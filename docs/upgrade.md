# Blood 0.0.25 on Windows · upgrade and rechecks

The [original review](blood-review.md) describes Library Guard on Blood 0.0.23. This follow-up separates the application tests from small experiments with the public Blood API. All writes below used disposable files.

## Build and compatibility

The [v0.0.25 release](https://github.com/anomalyco/blood/releases/tag/v0.0.25) identifies Windows x64 support as experimental. The Windows ZIP matched the published SHA-256, `5a1b0c39c73243f5371d05e60f9f9880255f1d8e3b5069a86c4c77f4bf81b914`. The compiler reported `#02fef4fd` and store vintage `#e480e909`.

`blood pkg update` moved the [root lock](../package.lock) to Blood commit `427981f4d5a53da52eaa1f70b75170bd23c2de46`. The UI package still declares version 0.1.0. The Blood tag and commit identify its source. The lock gained color, gpu and motion. The [historical counter example](examples/ui-counter/) keeps its old lock.

The original 75 tests passed on the upgraded toolchain before localization. With the new language test, a clean copy of the public files in a directory containing a space and a fresh external cache produced the following results using the [README commands](../README.md#build-on-windows).

| Check | Result |
|---|---|
| Package fetch | 10 verified dependencies |
| Check and native builds | Check, CLI and GUI builds passed |
| Tests with verdict cache disabled | 76 picked, 76 executed, 76 passed |
| Next run with default caching | 35 executed and 41 cached, 76 passed |
| Unmatched test filter | `blood test -k missing_example_xyz` exited 2 with no matching tests |
| Lint | Exit 0 with three `swappable_str_params` advisories |
| README demo | 17 audio files, eight fixable, 23 proposed changes. Single-file preview, apply and preview again returned counts of 1, 1 and 0. Applying the rest changed seven files. The next preview was empty. |

The early [stress report](flakiness.md) concerns a 33-test MP3 build. Those stress totals do not describe the current suite.

## Interface

The GUI defaults to English. `--lang ru` and `--lang=ru` select Russian. A missing value after `--lang` or an unsupported code exits 2. Music tags, paths and CLI JSON fields are independent of the interface language.

[Start](gui/en/empty.png) · [Scan results](gui/en/scanned.png) · [FLAC details](gui/en/detail.png) · [Rescan](gui/en/rescanned.png) · [Missing folder](gui/en/error.png)

The native Windows test sent window messages to the GUI using a combined copy of the fixture folders. It exercised the Russian scan, the English error screen and the English scan, selection, confirmation, write and rescan flow. All 23 edits applied to eight files. A separate Python and mutagen check verified the eight original backups, nine unchanged files, four MP3 audio tails and ID3 versions, four FLAC audio streams and unaffected blocks, and the planned values. A second dry run found no changes. The test excluded the live collection.

## Rechecking the original findings

### A read-only target could still be replaced

We tested the following program on Windows with both 0.0.23 and 0.0.25, in a disposable package containing only a test file named `sample.txt`. Its initial contents were `before` and its Windows attributes were ReadOnly and Archive.

```blood
namespace probe
pub fn main() -> u8 needs { std.sys.Fs, std.sys.Stdio } fails { std.sys.IoError } {
    std.sys.Stdio.write_out(std.path.join("a","b"))?
    std.sys.Stdio.write_out(std.path.join_in(std.path.host_flavor(), "a","b"))?
    std.sys.Fs.write("sample.txt", [97u8,102u8,116u8,101u8,114u8])?
    0u8
}
```

Both programs exited 0 and the contents became `after`. **Both runs retained ReadOnly and Archive.** PowerShell confirmed the same result on a repeat. The original observation of a lost attribute did not reproduce. These results concern Windows file attributes only. They say nothing about ACL preservation.

The 0.0.25 description from `blood show --docs std.sys.Fs.write` covers atomic replacement and POSIX modes without specifying Windows read-only handling. Library Guard separately checks writability before creating a backup. Its read-only regression test passed.

### An effectful handler works with ui.run

The original review overstated the restriction. We modified the [counter](examples/ui-counter/main.blood) in isolated copies, using each compiler with the corresponding UI lock. We kept the state and draw function, omitted the example's separate headless test and used this handler and entry point.

```blood
fn on(mut s: State, move msg: Msg, move cmds: ui.Cmds<Msg>) -> ui.Cmds<Msg> needs { std.sys.Fs } {
    let _ = try std.sys.write_text("clicked.txt", "called")
    match msg {
        .Add => s.count += 1
        .Reset => s.count = 0
    }
    move cmds
}

pub fn main() -> u8 {
    provide { ui.WindowHost, std.sys.SystemFs } { ui.run("Counter", 320.0, 160.0, State {}, draw, on) }
}
```

Both native builds ran, and activating the button created `clicked.txt` with the expected content on both versions. On 0.0.25, leaving only WindowHost in the entry point failed with `service_wiring`. Declaring Fs on main or providing SystemFs at the entry point passed the check.

This establishes that the callback can use a filesystem capability. It does not show that a blocking scan runs in the background. Library Guard's [custom loop](gui/gui-design.md#32-window-loop-and-effects) presents a busy frame before the synchronous call.

### Button alignment still depends on text trim

On Windows with 0.0.25, we built a second copy with only the `text_trim: .Cap` settings removed from the shared button helper. Both builds used the same font, center alignment and window size. The 36-point Scan and 44-point Scan library labels shifted toward the upper left in the copy. The normal build centered both labels. The experiment did not establish a universal height threshold or test other platforms.

[Without the trim setting](gui/en/no-cap.png) · [With the setting](gui/en/empty.png)

### Other 0.0.25 checks

| Experiment | Observation |
|---|---|
| Set BLOOD_CACHE_DIR under the package and run `blood check` | Exit 2. The diagnostic asks for a directory outside the checkout. |
| `blood pkg add ui --dry-run` in a bare package | Exit 3 requesting FFI and the relayout callback. The root manifest already grants both. |
| `blood pkg add http --dry-run` | Exit 3 requesting six direct capabilities plus transitive grants including TLS. Library Guard has no HTTP dependency. |
| Build a minimal main and the native counter for `wasm32-wasip1` | The minimal module built. The counter failed to link with a symbol type mismatch for `blood_ui_live_relayout_cb`. This did not test the separate web adapter. |
| Check text-writing calls | `std.sys.write_text` compiled. The compiler rejected `std.sys.Fs.write_text` and suggested the free function. |
| Path joins in the program above | Both versions produced `a/b` for join and `a\b` for join_in with the Windows host flavor. |
| Check `let mut` and an untyped endless loop | Rejected as `old_syntax` and `infinite_loop_without_type`, respectively. |

No new cross-platform runs, clean-room performance benchmarks, full stress campaigns or concurrent write tests were performed.
