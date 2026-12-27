# Blood 0.0.23 — A review after building library-guard

> **Updated after [testing 0.0.25](upgrade.md#rechecking-the-original-findings).** Two conclusions changed. Both versions ran an effectful UI callback when the entry point supplied the service. Both replaced a read-only file, but neither repeat lost the attribute. The Windows button alignment issue reproduced on 0.0.25.

**Date:** 27 December 2026
**Version:** Blood 0.0.23 (`#5451f8f8`, store vintage `#ce5d0f30`), Windows 11 x64, LLVM/Clang 21.1.8, Visual Studio 2022 + Windows SDK 10.0.26100
**Context:** `library-guard` was written from scratch in Blood. It audits and safely normalizes MP3/FLAC tags through a CLI and native GUI. The [original checkout](https://github.com/pvnc228/library-guard/tree/392e44c0ab83d13e9cc1ae137a5597ac2eda6501) contains 8,915 lines across 15 top-level `.blood` files (5,066 application lines, 3,843 test lines and a six-line manifest, including comments and blank lines). It includes 75 tests and nine screenshots. The original build produced two executables (CLI 875 KB, GUI 1.9 MB). AI agents built it in about 1.5 hours. Independent reviews and stress runs are documented in `docs/`.

These notes come from building the application, reading the library sources and running the [Windows UI tests](gui/gui-design.md). The [core review](review-core.md) covers the file-writing defects and their regression tests.

---

## In brief

Blood 0.0.23 is **surprisingly usable for a pre-alpha**. It is genuinely possible to build a complete Windows tool with a CLI, tests, and a native GUI in one sitting, without C wrappers, a garbage collector, or lifetime annotations. The effect system, `provide` layers, and test file systems are the language's strongest part. They materially change how you write and test code with side effects. The standard library is broad, the compiler is fast, and the diagnostics are understandable most of the time.

At the same time, this is a language I would use for **prototypes and internal tools**. There is no backward compatibility before 1.0, the Windows build and `pkg/ui` are officially experimental, parts of the documentation diverge from the code, and a couple of things that matter to a “safe” tool behave differently from what you would expect. Read-only files and button alignment are discussed below.

On a scale of how ready the language is for what it promises, I would give it **7/10 for its pre-alpha category** and **3/10 for serious production use**.

---

## What worked well

### 1. Effects (`needs` / `fails` / `provide`) are the main feature

Signatures such as

```blood
fn fix_root(root: str, apply: bool, only: str, backup_arg: str) -> FixReport
    needs { std.sys.Fs, std.sys.Clock }
    fails { std.sys.IoError, GuardError }
```

stop being decoration once you get to testing. `provide { std.sys.MemFs }` replaces the file system with an in-memory one. `provide { std.sim.SimDisk, std.sys.SimFs }` together with `std.sim.Disk.faults(SimFsFaults { eio_at: 2, space: 0 })` gives controlled disk failures. `std.sys.Clock.Fixed` removes time from the equation. For a tool that rewrites a music library, this is a direct hit. In tests, we reproduced “the disk failed while writing after the backup” and verified that the original stayed intact, without a single mock and without touching a real disk.

At the same time, `main` receives default services (`SystemFs`, `SystemClock`) automatically, so the CLI does not accumulate `provide` boilerplate. The CLI entry point can declare its requirements directly.

### 2. The standard library really has the batteries included

- `std.sys.Fs.write` on `SystemFs` is a **durable atomic replace**: a temporary file next to the target, `fsync`, an atomic rename, and directory synchronization. For our MVP, this is a ready-made foundation for safe writes rather than a hand-rolled temp-plus-rename sequence.
- `std.fs_ops.walk_dir` recursively walks directories in sorted order without dereferencing symlinks.
- `std.crypto.md5` / `sha256` work out of the box. MD5, incidentally, lives in `std.crypto`, not `std.hash`, as discussed under “Rough edges”.
- `@derive(std.Json)` together with `std.json.encode_pretty` and `std.json.decode` meant that our JSON report for 5,594 tracks (about 2.8 MB) and our test-manifest parsing required no third-party library.
- The byte APIs (`std.bytes.load_u32_be`, `Bytes.push_u16_be`, `std.enc.hex_str`, `std.text.from_utf8`) made it possible to write our own ID3v2.3/2.4 and FLAC Vorbis Comment parsers and writers without FFI.
- `std.path.join_in(std.path.host_flavor(), ...)`, `std.text` with correct Cyrillic handling, and `std.sys.Fs.read_at` all work.

### 3. Compiler and feedback loop

- `blood check` and `blood build` are fast. The GUI built with `pkg/ui` in about 10–12 seconds, and `blood check` was noticeably faster.
- Diagnostics are mostly written for humans: `no method ".to_u64" on u64`, `untyped_literal` in `assert_eq`, `non_exhaustive_match` with the uncovered error type, and `invalid_copy: field ... holds text, which never copies`. The diagnostic often makes the fix obvious.
- `blood map --sig`, `blood show --docs`, `blood guide`, and the bundled standard-library sources let you find the actual signature when the documentation is behind the implementation.
- `BLOOD_NO_VERDICT_CACHE=1 blood test` gives a genuinely fresh run of all 75 tests. `blood test` automatically separates Tape tests in the VM from host tests running natively.

### 4. Native GUI with `pkg/ui` works and looks good

This is probably the second strongest argument after effects. `pkg/ui` draws a real window through Win32 + Direct3D 12 + DirectWrite, without a browser, Electron, or external DLLs. Cyrillic text, custom colors, fonts and rounded corners, a virtualized list of 5,594 rows, search, tabs, a modal dialog, a toast, and an entrance animation are all there. The live window is genuinely clickable with a mouse. We verified this with real clicks in an E2E run on fixture copies: scan → select a FLAC track → Apply → confirm → rescan.

Headless GUI tests through `ui.Scene.open` + `ui.FakeShell` + `ui.OutlineText` are excellent. All 27 GUI tests run without opening a window and without a GPU.

### 5. Property tests and refinement types

`test "..." (seed: u64, mut t: std.Tape)` with `t.uint_span` / `t.utf8` and automatic shrinking is a pleasant tool. The [early MP3 stress run](flakiness.md) exercised 11,001 distinct seeds per Tape test. Including repeats across both properties, 25,216 cases passed. `type Month = u8 where self >= 1 && self <= 12` with `.check` and literal matching is clean and readable.

### 6. The language overall

- `let` is mutable already, so there is no `mut` spaghetti. Parameters are read-borrowed by default, while `mut`/`move` at the call site become clear and strict once you get used to them.
- There is no GC and no lifetime annotation syntax (`view str` instead of `&'a str`), while the borrow checker still catches moving a value with an active view.
- String interpolation such as `"hi $name (${u.age + 1})"` with `Show` checking is convenient.
- `@derive(std.Json)` on report structures, enums with payloads, and fully checked `match` expressions keep the code compact. The two binary formats (ID3/FLAC), normalization, CLI and GUI fit in roughly 5,100 lines, with tests counted separately.

---

## What was frustrating: rough edges, bugs, and oddities

### 1. Atomic replacement can overwrite read-only files on Windows

A Windows test showed that `std.sys.Fs.write` could replace a read-only file. The initial reviewer also reported a lost attribute. In a separate [two-version check](upgrade.md#a-read-only-target-could-still-be-replaced), the content changed but the ReadOnly and Archive bits survived on both versions. We could reproduce the overwrite only. Library Guard checks that it can open the target for writing before backup or replacement. The 0.0.25 API help describes POSIX mode handling but leaves the Windows behavior unspecified.

### 2. Passing filesystem access to a UI callback

Our first attempt to call the scanner from `ui.run` failed. We originally attributed that to a restriction on effects in the callback. That explanation was wrong. A [small counter example](upgrade.md#an-effectful-handler-works-with-uirun) built and wrote a test file on both versions when `on` declared `needs { std.sys.Fs }` and the entry point supplied `std.sys.SystemFs` alongside `ui.WindowHost`.

We kept the [application loop](../gui_main.blood) because it lets us present a busy frame before doing synchronous work. The pure state update schedules the operation. The loop performs it, invalidates the scene and presents the result. Input still pauses while the operation runs. A documented example of a worker delivering results to the UI would help.

### 3. Windows `pkg/ui` bug: text on tall buttons ignores alignment

In the original Windows build, text on tall buttons appeared above and to the left of center despite center alignment. The original report associated this with the wrapped-text path for heights above 2.2 times the font size. Setting `text_trim: .Cap` centered the text. A [controlled comparison on 0.0.25](upgrade.md#button-alignment-still-depends-on-text-trim) reproduced the difference on two buttons. We did not independently verify the exact threshold or the rendering implementation.

### 4. `pkg/ui` on Windows is experimental, and it shows

- Building requires Clang 16+ / `lld-link.exe`, MSVC C++ Build Tools, and the Windows SDK. Unpacking LLVM 21.1.8 took about 4 GB on our machine, although that is a one-time cost.
- The native UI dependency needs explicit FFI and callback grants. A dry run for the optional HTTP package requested six capabilities plus transitive grants. The [0.0.25 checks](upgrade.md#other-0025-checks) confirmed both prompts.
- The WASM spike did not work. A regular module built for `wasm32-wasip1`, but `ui` failed at link time with `wasm-ld: error: symbol type mismatch: blood_ui_live_relayout_cb`. `ui.web` is a separate adapter without a ready-to-run build example. “The same GUI on macOS/Linux/browser” is still more of a goal than a ready scenario.
- Headless tests and rendering work, and the window opens, but I would not base a critical product on Windows `pkg/ui` yet.

### 5. Cache and test-runner oddities

- An in-tree `BLOOD_CACHE_DIR` caused a checkout error. On 0.0.25, even `blood check` on a minimal package exited 2 with an explicit instruction to choose an external directory.
- On the early 33-test build a cached run executed ten tests and reused 23 verdicts. The current 76-test suite also distinguishes executed and cached results. Set `$env:BLOOD_NO_VERDICT_CACHE = "1"` in PowerShell to execute all of them. Seed flags apply only to seeded tests.
- `blood lint` emits three `advice lint[swappable_str_params]` messages for functions with several string arguments. Exit 0 means it is not an error, but it adds noise.
- `blood test` exits with code 2 when no tests match `-k ...`, which is surprising for scripts.

### 6. Parts of the documentation lag behind the code

- `skills/blood/SKILL.md` warns that the `v0.0.23` snapshot matches the syntax, but `docs/guide/ui.md` and `pkg/ui/README.md` describe different entry points in places. We had to read the sources (`view.blood`, `encode.blood`, `win/text_win.c`) to understand why buttons were not centered.
- `std.sys.Fs.write_text` is not a service method but the free function `std.sys.write_text`. The compiler catches it, but only after some trial and error.
- On Windows, `std.path.join` always produces POSIX `/`, while `walk_dir` returns `\`. The correct call is `join_in(host_flavor(), ...)`. It is documented in `docs/guide/traps.md`, but you still trip over it.
- `std.r#test` versus `std.test` appears in the sources and diagnostics. Both compile, but it looks odd.

### 7. Small syntax and API details that take getting used to

These are not bugs, just the cost of novelty. I am listing them so the next agent or person does not waste time:

- `let` is already mutable (`let mut` is an error); there is no `as`, no `++`, and strings are not concatenated with `+` (`push` / interpolation). `let x = 1 + 1` in `assert_eq` requires a type annotation.
- `@derive(Copy)` cannot be used with `str` / `Vec`; there is no `@derive(Clone)` because `.clone()` is built in.
- `needs { ... } fails { ... }` come after `-> T`, not before it. `catch` must cover every error type, and a catch-all for several types can only rethrow or ignore.
- Examples use both `{ x => ... }` and `|x| ...` for inline callbacks. See the [field handlers](../gui_view.blood). Parentheses are sometimes required in `if` / `for` headers containing closures.
- The compiler rejects a `loop` without `break` / `return` (`infinite_loop_without_type`). For a server, we had to add an unreachable `if port == 0 { return }`.
- `Map` / `Set` are not seeded and are not protected against HashDoS. Untrusted keys require `SecureMap`. We accounted for this, but it is worth knowing in advance.
- `str.len()` counts bytes, not characters, and slicing at a non-UTF-8 boundary traps. The [original Unicode checks](review-core.md) found differences from Python for Greek final sigma, dotted capital I and nonbreaking spaces during lowercasing or trimming. Our `mb_album_id` formula matched on the real library, but the reviewer noted the residual risk.
- Overflow arithmetic traps even in release builds. You need `checked_*`, `wrapping_*`, or `@overflow`. Array indexing traps out of bounds.

### 8. Landing-page claims versus the README

The original project page emphasized memory safety and the absence of lifetime annotations. The [0.0.23 README](https://github.com/anomalyco/blood/blob/v0.0.23/README.md) warned that the ownership checker has known holes and accepts unsafe programs, that crypto and TLS have not been audited, and that Windows is experimental. That is fine for a pre-alpha, but keep the distinction in mind: “zero unsafe” in `.blood` does not mean that the compiler already guarantees memory safety. Library Guard works offline, but malformed media still reaches its parsers. The application tests cannot establish general memory safety.

### 9. `std.crypto.md5` is not in `std.hash`

It is a small but telling detail. MD5, which we needed for the synthetic `MusicBrainz Album Id`, lives in `std.crypto` (marked “unaudited”), while `std.hash` contains only BLAKE3, xxHash, CRC32, and FNV. For a non-security hash, that is confusing. We had to search the sources and verify `std.enc.hex_str(std.crypto.md5("abc"))`.

### 10. Other observations

- The first cold `scan` of the real library took 96.66 seconds. All subsequent warm scans took 1.32–3.77 seconds. The code reads only headers and metadata, not 57 GB of audio, so disk caching is one plausible explanation. We did not isolate the cause. It could still be painful in a GUI where scanning runs on the UI thread.
- PowerShell 5.1 wraps stderr from native commands in `NativeCommandError` when `$ErrorActionPreference='Stop'`. This is not a Blood bug, but it is a Windows-development trap that appears in every report.

---

## The AI development experience

The project was written by parallel AI agents (OpenCode and `@general`), which made it a useful test of the language's “agent suitability”:

- **What helped:** `skills/blood/SKILL.md` and its “Write this / Not” table, `blood guide`, `blood map --sig`, `blood show --docs`, many working examples in `pkg/ui/examples` and `std`, understandable diagnostics, and fast `blood check`. The agents installed the toolchain themselves, read the `pkg/ui` and `std` sources, wrote ID3/FLAC codecs and the GUI, ran tests, and completed E2E runs with real mouse clicks.
- **What got in the way:** We had to read sources instead of relying on the docs to learn about service wiring for `ui.run`, `text_trim`, `BLOOD_CACHE_DIR`, and `Fs.write` behavior for read-only files. Agents argued with the compiler over syntax details (`let mut`, `as`, literal types) several times, but each issue took only one or two iterations to resolve.
- **Result:** 8,915 lines of `.blood` including tests and the manifest, 75 tests, a review that found real bugs, and E2E runs on file copies, all in about 1.5 wall-clock hours. For a pre-alpha language released on 12 December 2026, that is a very respectable result.

---

## Who should use it, and why

**Worth trying if:**

- you are interested in effects, refinement types, and built-in property/model-checking practices;
- you need a fast CLI or internal tool where safe file operations and rich tests without mocks matter;
- you are willing to read the `std` / `pkg/ui` sources and live with API changes every few days;
- you want to experiment with native GUI development in Blood or help the language find bugs, as with `Fs.write` and the buttons.

**Skip it if:**

- this is production software, involves critical data, or your team has no time for a pre-alpha;
- you need stable APIs and backward compatibility, a mature package ecosystem, or a ready TLS/HTTP stack. The latter has not been audited;
- you need straightforward background concurrency/async and a GUI on every platform out of the box;
- you are developing on Windows and are not prepared to install about 4 GB of LLVM plus the VS Build Tools.

---

## Blood wishlist

1. Show an effectful `ui.run` handler in the guide, including how to supply services at the entry point. Explain how text trimming affects alignment on Windows.
2. Document Windows read-only semantics for `std.sys.Fs.write` and offer a way to reject replacement of a read-only target.
3. Mention the external cache requirement in the setup guide. The 0.0.25 error already suggests an external directory.
4. Show fresh and cached test counts prominently and document how to force a fresh run next to the standard test command.
5. Include a working example of a background task communicating with a UI.
6. Reduce the discrepancies between `docs/guide/ui.md`, `pkg/ui/README.md`, and the actual API. Add a `ui.web` / WASM build example.
7. `std.crypto.md5` can stay in `crypto`, but at least link to it from the `std.hash` documentation.

---

## Overall rating

| Area | Rating | Comment |
|---|---:|---|
| Idea, type system, effects | 8/10 | Effects + `provide` + refinement types form a strong, coherent model. In practice, they save code and tests. |
| Standard library | 7/10 | Broad and functional, with atomic `Fs.write`, JSON, and crypto. It lacks small pieces such as MD5 in `hash` and a proper background-task API. |
| Compiler and diagnostics | 8/10 | Fast, with mostly understandable errors. The cache and test runner are confusing. |
| `pkg/ui` (Windows) | 6/10 | The native window really works and looks good, but it is experimental, with alignment bugs, service-wiring pitfalls, a heavy build, and unfinished WASM support. |
| Documentation and examples | 7/10 | `skills` / `guide` / `map` / `show` are lifesavers. The docs lag behind the code in places. |
| Ecosystem and tooling | 5/10 | `pkg add` involves FFI/capability dances, the project depends on a Git tag of Blood, and there are few ready-made packages. |
| Production readiness | 3/10 | Pre-alpha, no backward compatibility, holes in the ownership checker, and unaudited crypto/TLS. |

**Verdict:** Blood 0.0.23 is one of the most interesting new languages you can use to build something with right now, and an excellent proving ground for ideas such as effects, verification, and native UI. Once the holes in the ownership checker are closed, the `ui` API settles, and backward compatibility exists, this could become a very strong tool. For now, it is worth following and experimenting with, but it is too early for production.
