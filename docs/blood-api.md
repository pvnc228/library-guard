# Blood v0.0.23 - a field-tested CLI cheat sheet for the standard library

Sources and verification:

- Source snapshot: [Blood at 5e11782](https://github.com/anomalyco/blood/tree/5e11782fa23cbb42e7aa2c9231b1ef63ef774d2f), December 26, 2026. Paths in this document refer to that upstream tree unless otherwise noted.
- Compiler used for these historical checks: `blood 0.0.23 (#5451f8f8, store vintage #ce5d0f30)`. See [the upgrade report](upgrade.md) for the subset retested on 0.0.25.
- The original experiments used a separate package created with `blood new hello`. Sample module names below belong to that experiment. To build Library Guard, use the [project commands](../README.md#build-on-windows).
- Tags: **[V]** means checked by running compiler 0.0.23 on the probe. **[S]** means taken from the repository sources, `blood guide`, or the website without running it. An [S] item without [V] is documented evidence, not a local execution result.
- Symbols `std.sys.*`/`std.fs_ops.*`/`std.json.*` come from the `dev` branch (v0.0.23 snapshot, see `skills/blood/SKILL.md`: “The `v0.0.23` snapshot matches the syntax below”). The installed `blood.exe` was built from commit `#5451f8f8`, while the repository is at `5e11782`; no discrepancies were found in the tested APIs.

---

## 1. Blood project structure

**[V]** `blood new hello` created:

```text
hello/
├── package.blood     # package manifest
├── main.blood        # namespace hello + pub fn main
├── AGENTS.md
├── .gitattributes    # * text=auto eol=lf
└── .gitignore
```

Generated `package.blood`:

```blood
Package {
    name: "hello"
    version: "0.1.0"
    entry: "hello.main"
}
```

Manifest (`docs/guide/packages.md:5-34`, `blood guide packages`):

- `Package { name: "app", entry: "app.main", version: "0.1.0", deps: [...], test_deps: [...], grants: [...] }`.
- Only `name` is required. It may contain up to 128 ASCII characters from `[A-Za-z0-9_.-]`, and each part after a dot must begin with a letter or `_`.
- `entry: "ns.main"` is the default program for `blood run` / `blood build` without `ENTRY`.
- The program can be **any** `pub fn main()` in the package: `blood run app.tools.main`. The entry function must be named `main` (see the pitfall in §11: `args_main` produced `[solve] unsupported generics` [V]).
- `caps: [.Fs, .Net, .Process, .Env, .Stdio, .Tty, .Clock, .Random, .Db, .Scheduler]` or `[]`. If `caps` is omitted, everything is allowed [V: the probe without `caps` uses `.Env/.Fs/.Stdio`]. `caps` limits `provide` in `main` and `needs`; `test_caps` applies to tests.
- `deps`/`test_deps`: `Dep { name: "verify", source: .Blood }`, `.Path { path: "../shared" }`, `.Git { url, tag|branch|rev, path? }`; `grants: [Grant { via: ["http", "schedule"], caps: [.Clock] }]`.
- For C/`std.os.Libc`, add `ffi: Ffi {}` (or `ffi: Ffi { symbols: [...] }`) to `package.blood` (`docs/guide/ffi.md`). `ffi` is **not needed** for `std.sys.Fs/Env/Stdio` or `std.crypto.md5` [V].
- Other fields: `trust`, `version`, `src`, `batches`, `unloaded`, `toolchain` (standalone), `windows: Windows { icon, product, description, company, copyright }`.
- Workspace: `Workspace { members: ["app", "pkg/*"] }` (`docs/guide/packages.md:36-42`).

Sources and namespace:

- Each `.blood` file belongs to a package. A top-level `namespace hello` remains in effect until the next `namespace` or the end of the file. There are no imports. Use `std.xxx.yyy()` or bare `@prelude` names (`Vec`, `Option`, `Result`, `Map`, `Set`, `Ordering`, `NotFound`, `Eq`, `Copy`, `Storable`, `Shared`, `Mutex`, `Atomic`). (`skills/blood/references/language.md:7-13`, `docs/guide/language.md:3`).
- Documentation: `///` above definition; comments only `//`; `/* */` is prohibited.

Tests:

- Put `foo_tests.blood` in an **adjacent file**. The `*_spec.blood` and `tests.blood` naming patterns and inline `test` blocks also work (`docs/guide/packages.md:44`, `docs/guide/testing.md:10`). Without `batches`, test files are compiled separately and are not included in the binary.
- `provide` and `?` are allowed in `*_tests.blood`. In `test "..." { ... }`, omitting a `fails` clause makes an error fail the test directly [V].
- In the probe, tests in `probe_tests.blood` next to `main.blood` with the same `namespace hello` worked [V].

Commands (`blood <verb> -h`, output 0.0.23):

```powershell
blood new [PATH] [--name PKG] [--lib | --workspace]
blood check [PATH|SYM...]
blood test [TARGET...] [-k TEXT] [--list] [--engine vm|native] [--seed N | --seeds START:COUNT] [--replay TOKEN] [--tag T] [--skip-tag T] [--show-output] [--trace TEST|TOKEN]
blood lint [--fix [--dry-run]] [--dead [--entry NAME]...] [NAME|FILE...]
blood build [ENTRY] [-o OUT] [--dev | --release] [--emit exe|dylib|cdylib|staticlib|ir] [--target TRIPLE]
blood run [--dev | --release] [ENTRY | FILE.blood] [-- ARGS...]
blood map [PATH|GLOB...] [--sig] [--docs] [--kind fn|type|trait|impl|test]
blood show [--sig | --docs | --expanded] SYM...
blood guide [topic|list]        # overview std language ownership effects bytes packages concurrency testing traps ffi style naming perf ui upgrading
```

**[V]** On probe:
- `blood check` → `ok: check` (without Clang).
- `blood test` (without an engine flag) automatically ran the Tape test in the VM and host tests natively: `14 executed, 14 passed`.
- `blood build hello.main -o .\hello.exe` → `ok: built hello.main -> .\hello.exe`; `.\hello.exe` prints a greeting, exit 0.
- `blood build` without `ENTRY` takes `entry` from the manifest (`ok: built hello.main -> .\default_build.exe`).
- `blood run hello.args_main -- ...` - **doesn't** work as a program if the function is not called `main` (see §11); `blood run tool2.main -- alpha "b c"` passes arguments and returns exit code 3 from `main`.
- `blood test -k zzznomatch` → exit 2, `refused ... no matching tests`.

---

## 2. CLI args, exit code, stdout/stderr

### Arguments

`std/os.blood:483-537`:

```blood
pub fn std.os.args() -> Vec<str> needs { std.sys.Env }
pub fn std.os.argv0_bytes() -> Option<std.bytes.Bytes> needs { std.sys.Env }
pub fn std.os.arg_bytes(index: u64) -> Option<std.bytes.Bytes> needs { std.sys.Env }
pub fn std.os.args_bytes() -> Vec<std.bytes.Bytes> needs { std.sys.Env }
```

- `std.os.args()` returns arguments **after the program name**: `./args_test.exe alpha "b c"` → `len == 2`, `a[0] == "alpha"`, `a[1] == "b c"` [V]. The same for `blood run tool2.main -- alpha "b c"` [V].
- `args()` goes through the `std.sys.Env` service, so it needs `needs { std.sys.Env }` or a surrounding `provide`, and **does not** require `Ffi`. Invalid UTF-8 on POSIX is decoded as `U+FFFD`. `args_bytes()` returns raw bytes (on Windows, UTF-8 converted from UTF-16 `GetCommandLineW()`) (`std/os.blood:483-537`).
- For individual values, use `std.sys.Env.arg(i: u64) -> Option<str>` (`std/sys/host.blood:9-32`) or `std.sys.Env.var(name: str) -> Option<str>`. `std.os.env(name: str) -> str needs { std.sys.Env } fails { NotFound }` is also available (`std/os.blood:578`).
- Tests can provide arguments with `std.sys.Env.Test.push_arg(a: str)` inside `provide { std.sys.Env.Test }` [V].
- SKILL.md: «`std.os.args()[0]`: the first argument, not the program's name».

### main and exit code

```blood
pub fn main() -> u8 needs { std.sys.Env, std.sys.Fs, std.sys.Stdio } { ... }
```

`docs/guide/effects.md:40-49`:
- `main` returns `()` or `u8` as its exit status. `return 2` inside `try` works [V: `skeleton.blood`].
- An unhandled failure prints `blood failure: ...` and exits with code 1. A native trap exits with code 101 (`docs/guide/effects.md:49`, `docs/guide/traps.md:18`).
- Do not use `std.os.exit(1)`, which requires `std.os.Libc`/FFI. Return the status from `main` instead (SKILL.md).
- In `main`, services listed in `needs { std.sys.* }` are connected automatically through the default layers (`SystemFs`, `SystemEnv`, `SystemStdio`). In the probe, `pub fn main() -> u8 needs { std.sys.Env, std.sys.Fs, std.sys.Stdio }` compiled and ran without `provide` [V]. Tests and helper functions require explicit `provide`/`needs` and do not get this auto-wiring (`docs/guide/traps.md:56`).

### stdout / stderr / stdin

`std/sys/host.blood:169-230` (service `std.sys.Stdio`, `default std.sys.SystemStdio`):

```blood
fn read_in(mut into: std.bytes.Bytes) -> u64 fails { std.sys.IoError }   // 0 = EOF
fn write_out(bytes: [u8]) fails { std.sys.IoError }                     // str auto-borrows as [u8]
fn write_err_bytes(bytes: [u8]) fails { std.sys.IoError }
fn eprintln(s: str)                                                     // appends '\n' to stderr; swallows errors
fn is_tty(fd: i32) -> bool
fn read_in_max(mut into: std.bytes.Bytes, max_bytes: u64) -> u64 fails { std.sys.IoError }
fn write_out_no_sigpipe(bytes: [u8]) fails { std.sys.IoError }
fn write_err_bytes_no_sigpipe(bytes: [u8]) fails { std.sys.IoError }
// free:
pub fn std.sys.Stdio.read_all_bytes(cap: u64) -> std.bytes.Bytes needs { std.sys.Stdio } fails { std.sys.IoError }
```

- `std.sys.Stdio.write_out("text\n")?` [V]; `std.sys.Stdio.eprintln("...")` [V].
- `std.os.print/eprint` require `std.os.Libc` (FFI) - do not use; `dbg(expr)` prints to stderr in dev, but is disabled in external dependencies and is cut out in release (`skills/blood/references/language.md:93`).
- Read stdin as string: `let b = std.bytes.Bytes.new(); while std.sys.Stdio.read_in(mut b)? > 0 {}; b.to_str()?` (`skills/blood/examples/io.blood`, [S] as program, API [V] in probe via Bytes.to_str).

### Optional: typed CLI via `std/cli`

Package `std/cli` (namespace `cli`) in 0.0.23 [V: `cli_probe.blood`]:

```blood
@derive(cli.Command)
pub struct Opts {
    @cli.Command(short: "d", help: "Database directory", default: "")
    db: str,
    @cli.Command(positional: true, help: "Paths")
    paths: Vec<str>,
}

pub fn main() -> u8 needs { std.sys.Env, std.sys.Stdio } {
    try {
        let o = cli.parse<Opts>(std.os.args())?
        std.sys.Stdio.write_out("db=[${o.db}] n=${o.paths.len()}\n")?
        0
    } catch {
        std.sys.IoError { .. } => 1,
        u => cli.report(u),
    }
}
```

Signatures (`std/cli/parse.blood:20,87,175`) are `cli.parse<T: cli.Command>(args: Vec<str>) -> T fails { cli.Usage }`, `cli.try_parse_env_as<T: cli.Command>(name: str, version: str) -> T needs { std.sys.Env } fails { cli.Usage }`, and `cli.report(move u: cli.Usage) -> u8 needs { std.sys.Stdio }`. On the probe, `--db music a.txt` produced `db=[music] n=1`; unknown `--nope` printed usage to stderr and exited 2. See also `skills/blood/examples/cli/main.blood` and `blood-lang.org/orbit.blood.txt` [S].

---

## 3. `std.sys.Fs`

Service (`std/sys/fs.blood:126-333`, `pub shareable service std.sys.Fs default std.sys.SystemFs`). All operations below are `std.sys.Fs.*` methods:

```blood
// Whole-file reads and writes
fn read(path: str) -> std.Vec<u8> fails { std.sys.IoError };
fn read_into(path: str, mut into: std.bytes.Bytes) fails { std.sys.IoError };   // appends to the buffer
fn read_text(path: str) -> str fails { std.sys.IoError, std.Malformed };
fn write(path: str, bytes: std.Vec<u8>) fails { std.sys.IoError };
// Directories and metadata
fn list(dir: str) -> std.Vec<std.sys.DirEntry> fails { std.sys.IoError };
fn list_lossless(dir: str) -> std.os.DirListing fails { std.sys.IoError };
fn stat(path: str) -> std.sys.Stat fails { std.sys.IoError };                    // lstat: a link is Symlink
fn stat_fd(fd: std.os.Fd) -> std.sys.Stat fails { std.sys.IoError };
fn exists(path: str) -> bool fails { std.sys.IoError };                         // lstat; missing parent => false
fn make_dir_all(path: str) fails { std.sys.IoError };                           // mkdir -p
fn create_dir_mode(path: str, mode: u32) fails { std.sys.IoError };
fn read_link(path: str) -> str fails { std.sys.IoError };
fn resolve(path: str) -> str fails { std.sys.IoError };
// Mutations (these exist)
fn remove(path: str) fails { std.sys.IoError };
fn rename(from: str, to: str) fails { std.sys.IoError };                        // atomic rename over to
fn remove_tree(path: str) fails { std.sys.IoError };                            // rm -r; missing is not an error
// Descriptors (`std.os.Fd` is linear)
fn open(path: str, how: std.sys.OpenHow) -> std.os.Fd from {} fails { std.sys.IoError };
fn close(move fd: std.os.Fd) fails { std.sys.IoError };
fn read_some(fd: std.os.Fd, mut into: std.bytes.Bytes) -> u64 fails { std.sys.IoError };
fn write_all(fd: std.os.Fd, bytes: [u8]) fails { std.sys.IoError };
fn sync(fd: std.os.Fd, how: std.os.SyncMode) fails { std.sys.IoError };
fn lock(fd: std.os.Fd, how: std.os.FlockMode) fails { std.sys.IoError };
fn size(fd: std.os.Fd) -> u64 fails { std.sys.IoError };
fn read_at(fd: std.os.Fd, at: u64, len: u64, mut into: std.bytes.Bytes) -> u64 fails { std.sys.IoError };
fn write_at(fd: std.os.Fd, at: u64, bytes: [u8]) -> u64 fails { std.sys.IoError };
fn truncate(fd: std.os.Fd, len: u64) fails { std.sys.IoError };
fn temp_seed(leaf: str) -> (i32, u64);
fn copy_file_with(from: str, to: str, opts: std.sys.CopyOptions) -> u64 fails { std.sys.IoError };
// *_os(OsPath), mmap_ro_os/mmap_ro_fd/mmap_shm_ro_fd, exchange (ENOTSUP on Windows), set_times*
```

The service also contains `read_some_max`, `native_fd`, `allow_native_child_mutations` and `priv` options (`read_prealloc_fd`, `native_watch_token`) - full contract: `std/sys/fs.blood:126-333` or `blood show --docs std.sys.Fs` / `blood map --sig 'std.sys.Fs.*'` [[V] CLI output].

Free functions (ibid., `std/sys/fs.blood`):

```blood
pub fn std.sys.write_text(path: str, text: str) needs { std.sys.Fs } fails { std.sys.IoError }           // :1905 - NOT Fs.write_text
pub fn std.sys.Fs.write_atomic(path: str, bytes: [u8]) needs { std.sys.Fs } fails { std.sys.IoError }    // :1440 - temp + rename without fsync
pub fn std.sys.Fs.write_durable(path: str, bytes: [u8], mode: std.os.SyncMode) needs { std.sys.Fs } fails { std.sys.IoError } // :1456
pub fn std.sys.Fs.lstat(path: str) -> std.sys.Stat needs { std.sys.Fs } fails { std.sys.IoError }        // :1094
pub fn std.sys.Fs.create_dir(path: str) needs { std.sys.Fs } fails { std.sys.IoError }                   // :1120
pub fn std.sys.Fs.copy_file(from: str, to: str) -> u64 needs { std.sys.Fs } fails { std.sys.IoError }    // :1901
pub fn std.sys.Fs.close_quiet(move fd: std.os.Fd) needs { std.sys.Fs }                                   // :1949 - for defer
pub fn std.sys.Fs.read_exact_at(fd: std.os.Fd, at: u64, len: u64) -> Vec<u8> needs { std.sys.Fs } fails { std.sys.IoError } // :1474
pub fn std.sys.Fs.with_lock<R>(path: str, mode: std.os.FlockMode, f: || -> R from { f } fails E) ...
pub fn std.sys.Fs.read_regular_bounded(path: str, max_bytes: u64) -> std.bytes.Bytes                     // :2061
pub fn std.sys.io(kind: std.sys.IoKind, path: str) -> std.sys.IoError
pub fn std.sys.io_of(code: i32, path: str) -> std.sys.IoError
```

Important details about writes and atomicity (`std/sys/fs.blood:133-144`, `:1440-1472`):
- `Fs.write(path, bytes)` on `SystemFs` performs a **durable atomic replacement**: sibling temp file → `fsync` → atomic rename → directory sync (`std.os.save_atomic`). `MemFs` and `SimFs` write directly according to their contracts. **[V]**
- `std.sys.Fs.write_atomic(path, bytes)` — sibling temp (`CreateNew`/`O_EXCL`) + `write_all` + close + `rename`, **without `fsync`** (faster, atomicity without power-loss guarantee). **[V]** on MemFs.
- `std.sys.Fs.write_durable(path, bytes, mode)` - like `write` with explicit `std.os.SyncMode`.
- `std.fs_ops.write_atomic` and `std.fs_ops.ensure_parent` require `std.os.Libc` (raw C, so add `ffi: Ffi {}`). For a regular CLI, use `std.sys.Fs.write` or `std.sys.Fs.write_atomic` (`std/fs_ops.blood:15,39`).

`DirEntry` (`std/sys/fs.blood:73-80`) has **no** `is_dir` field:

```blood
@derive(std.Eq, std.Show)
pub struct std.sys.DirEntry {
    name: str,
    kind: std.sys.FileKind,     // File | Dir | Symlink | Other
    hidden: bool = false,       // FILE_ATTRIBUTE_HIDDEN on Windows; false on POSIX/virtual
}
```

Check for a directory with `e.kind is std.sys.FileKind.Dir` [V]. On `SystemFs`, `list` sorts by name and excludes `.`, `..`, and non-UTF-8 names (`fs.blood:145-147`). Use `list_lossless`/`OsPath` when names must remain lossless.

`Stat` (`fs.blood:43-64`) has fields `kind: FileKind`, `len: u64`, `modified: std.time.Timestamp`, `inode: u64`, `inode_hi: u64`, `mode: u16`, `dev: u64`, `changed: Timestamp`, and `pub nlink: u64`. Use `Stat.file_id(st) -> Option<FileId>`. Length is the `st.len` field, without parentheses [V; `docs/guide/traps.md:54-55`].

`OpenHow` (`fs.blood:395-411`): `Read`, `ReadNonBlock`, `ReadNonBlockNoFollow`, `WriteOnly`, `WriteOnlyNoFollow`, `ReadWrite`, `ReadWriteCreate`, `ReadWriteCreateNoFollow`, `ReadCreate`, `Truncate`, `Append`, `CreateNew`, `ReadWriteNoFollow`, `ReadWriteCreateNew`, `ReadWriteCreateTrunc`.

Recursive traversal lives in `std.fs_ops` rather than `std.sys`, `std/fs_ops.blood:44-58,167-180` **[V]**:

```blood
pub struct std.fs_ops.WalkEntry { path: str, is_dir: bool, depth: u32 }
pub struct std.fs_ops.WalkReport { entries: Vec<std.fs_ops.WalkEntry>, skipped: Vec<str> }
pub fn std.fs_ops.walk_dir(root: str) -> Vec<std.fs_ops.WalkEntry> needs { std.sys.Fs } fails { std.sys.IoError }
pub fn std.fs_ops.walk_dir_report(root: str) -> std.fs_ops.WalkReport needs { std.sys.Fs } fails { std.sys.IoError }
```

- Traversal is depth-first. Children are ordered by name, `root` is omitted from the output, children have `depth = 1`, and a symlink is recorded as a link rather than dereferenced as a directory. Unreadable subdirectories are added to `skipped` (except `root`).
- `WalkEntry.path` uses the **host flavor**. On Windows this means `\`, even when `root` uses `/`; in the probe, `walk_dir("/a/b")` returned `"/a/b\\raw.bin"` [V]. Join paths with `std.path.join_in(std.path.host_flavor(), dir, name)` (§11).
- A convenient pattern is `for e in std.fs_ops.walk_dir(root)? { if e.is_dir { ... } else { std.sys.Fs.read(e.path)? ... } }`.
- `std.path.join(base, child)` always uses POSIX `/` on every host (`std/path/posix.blood:40-56`). `std.path.join_in(flavor, base, child)` honors the selected flavor (`std/path.blood:1087`). `std.path.host_flavor() -> PathFlavor` returns `.Posix` or `.Windows` (`std/path.blood:37`). Other helpers include `std.path.normalize`, `std.path.relative`, `std.path.parent` (POSIX-only), `std.path.parent_in`, `std.path.file_name_in`, and `std.path.OsPath.from_str` [S, except `join_in`/`host_flavor`, which are [V]].

---

## 4. Bytes and strings

Read a file with `let data: Vec<u8> = std.sys.Fs.read(path)?;` [V].

`Vec<u8>` / slices (`docs/guide/bytes.md`, `skills/blood/references/language.md:396-433`):
- `data[i]` (a `u64` index, with a `bounds_check` trap), `data[a..b]`, `data[..n]`, `data[a..]`, `data.len()`, `data.is_empty()`, and `data.view_of() -> [u8]`.
- `[u8; N]` (`b"ID3\x04\x00"`, `const MAGIC: [u8; 4] = b"BLD2"`) auto-borrows in `[u8]` parameters, fills in `Vec<u8>`. In probe `let v: Vec<u8> = b"ID3\x04\x00"` [V].
- `for i in 0..data.len() { ... data[i] ... }`, `for b in data.view_of() { ... }` (b: u8).

Endian (`std/bytes.blood`; **[V]** load/write to probe):

```blood
// Reads (`at` is a byte offset; no alignment is required)
std.bytes.load_u16_le(bytes: [u8], at: u64) -> u16
std.bytes.load_u16_be(bytes: [u8], at: u64) -> u16
std.bytes.load_u24_le / load_u24_be(...) -> u32
std.bytes.load_u32_le / load_u32_be(...) -> u32
std.bytes.load_u64_le / load_u64_be(...) -> u64
std.bytes.load_i16/i24/i32/i64_le|be(...) -> i16/i32/i32/i64
// Writes to std.bytes.Bytes (the same methods exist on Vec<u8>):
b.push_u16_le(v) / push_u24_le / push_u32_le / push_u64_le
b.push_u16_be(v) / push_u24_be / push_u32_be / push_u64_be
b.put_u16_be(at, v) / put_u24_* / put_u32_* / put_u64_*  (`at` must be within 0..len)
std.bytes.store_u16/u32/u64_{le,be}(mut b: buf<u8>, at, v)
```

`std.bytes.Bytes` - growing buffer (`std/bytes.blood`, `docs/guide/bytes.md`) **[V, except as noted]**:

```blood
Bytes.new() -> Bytes;  Bytes.with_capacity(cap: u64) -> Bytes;  Bytes.zeroed(len: u64) -> Bytes
Bytes.from_vec(move v: Vec<u8>) -> Bytes;  b.into_vec(move b) -> Vec<u8>     // without a copy
.len() -> u64; .is_empty() -> bool; .cap() -> u64; .byte(i: u64) -> u8; .view_of() -> [u8]
.view_range(from: u64, to: u64) -> [u8]; .slice_mut(from: u64, to: u64) -> [u8]
mut: .clear() .truncate(len) .resize(new_len, fill: u8) .reserve(spare) .consume(count)
mut: .push_byte(u8) .push_bytes([u8]) .push_str(str) .push_str_range(str, from, count)
mut: .push_u64(u64) .push_i64(i64)            // decimal text
mut: .push_u{16,24,32,64}_{le,be}(v) .put_u{16,24,32,64}_{le,be}(at, v)
mut: .push_hex(x: u64, width: u64, case: std.enc.Case)             // Case.Lower | Case.Upper [V]
mut: .push_hex_decoded(s: str) -> u64 fails { std.Malformed }      // hex text -> bytes
.to_str() -> str fails { std.Malformed }        // validates UTF-8 and returns an owned str
.to_str_range(from, to) -> str fails { std.Malformed }; .to_str_ascii()
.into_str(move b) -> str fails { std.Malformed } // without a copy
mut: .push_scalar(cp: u32) -> u64
```

`Vec<u8>` has the same byte writing methods (`std/bytes.blood:2848-2988`: `push_byte`, `push_u16_le`, ..., `push_u32_be`, `put_*`, `push_str`, `push_u64`, `push_hex`, `to_str`, `into_str`), as well as `Vec.push(x)`, `Vec.with_capacity<u8>(n)` [V: `Vec.push`; push_u16_le etc. - via bytes.blood; `Vec.resize_u8` is [S]].

Bytes ↔ strings (**[V]** except as noted):

```blood
std.bytes.to_str(bytes: [u8]) -> str fails { std.Malformed }          // std/bytes.blood:2252, copies
std.text.from_utf8(bs: Vec<u8>) -> str fails { std.Malformed }        // std/text/bytes.blood:33, copies
std.text.from_utf8_slice(bytes: [u8]) -> str fails { std.Malformed }  // std/text.blood
std.text.from_utf8_lossy(bytes: [u8]) -> str                          // bad bytes -> U+FFFD
std.bytes.validate_utf8(bytes: [u8]) fails { std.Malformed }          // std/bytes.blood:2007
std.bytes.is_valid_utf8(bytes: [u8]) -> bool                          // :2197
std.bytes.eq(a: [u8], b: [u8]) -> bool; starts_with; ends_with
std.bytes.find_byte(buf: [u8], from: u64, to: u64, needle: u8) -> u64   // std/bytes/ops.blood:576; returns `to` when not found
std.bytes.find(buf, from, to, needle: [u8]) -> u64                     // :924
std.bytes.rfind_byte(d, c) -> Option<u64>; rfind(d, needle) -> Option<u64>
std.bytes.each_line(src: [u8], mut out: Bytes, line: |[u8], mut Bytes| -> ())
std.bytes.next_line(src: [u8], mut at: u64) -> u64                     // [at..end] slice without LF/CR
std.bytes.filter_str(input: str, body: |[u8], mut Bytes| -> ()) -> str fails { std.Malformed }
```

`str` (`std/text.blood`, `std/text/ops.blood`, `std/text/split.blood`, `std/text/fmt.blood`; **[V]** except as noted):

```blood
s.len() -> u64          // UTF-8 bytes, not characters
s.is_empty() -> bool; s.byte(i: u64) -> u8
s.trim() -> str; .trim_start() / .trim_end(); .trim_view() -> view str
s.split(sep: str) -> Vec<str>; .splitn(sep, n) -> Vec<str>; .split_once(sep) -> std.text.Pair fails { NotFound }
s.lines() -> Vec<str>; .starts_with(str); .ends_with(str); .contains(str)
s.find(needle) -> u64 fails { NotFound }; .find_from(needle, from); .replace(from, to) -> str
s.chars() -> std.text.Chars           // for c in s.chars() { c: u32 } - Unicode scalars [V]
s[a..b] -> view str / str             // traps with utf8_boundary if a character is split
s.is_char_boundary(i) -> bool; s.floor_char_boundary(i) -> u64
mut: s.push(t: str); s.push_byte(u8) requires < 128; s.push_char(Char); s.push_scalar(u32)
mut: s.push_u64(u64); .push_i64(i64); .push_hex_u64(x, width); .push_hex_u64_upper(x, width)
std.text.join(Vec<str>, sep: str) -> str [V]
std.text.with_capacity(cap: u64) -> str; std.text.concat(a: str, b: str) -> str
std.text.show<T: std.Show + ?Discard>(x: T) -> str; std.text.push_u64(mut s: str, x: u64); std.text.push_i64(mut s: str, x: i64)
std.text.to_hex(bs: Vec<u8>) -> str; std.text.from_hex(s: str) -> Vec<u8> fails { Malformed }   // std/text/bytes.blood:39,45 [V]
std.text.fmt_hex_u64(x: u64, width: u64) -> str
```

Hex encoding of digests (**[V]**):

```blood
std.enc.hex_str(bs: [u8]) -> str                                  // lower, one alloc; std/enc/hex.blood:240
std.enc.hex_str_in(bs: [u8], case: std.enc.Case) -> str           // .Lower | .Upper (:227)
std.enc.hex_32(bytes: [u8; 32]) -> str                            // 32-byte digest (:245)
std.enc.hex_decode_vec(s: str) -> Vec<u8> fails { std.Malformed } // (std/enc/hex.blood:413)
```

Formatting:
- Interpolation: `"hi $name (${u.age + 1})"` (the type must implement `Show`; `$$` is a literal `$`; `"$user.name"` means variable `user` followed by `.name`; `r"..."`/`r#"..."#` disable escapes and interpolation). `"${a}"` accepts any expression (`skills/blood/references/language.md:398-412`). [V]
- There is no separate `format!`/printf: `std.text.show(x)`, `std.text.push_u64`, `std.text.push_f64(s, x, decimals)`, `push_i64`, `push_quoted(s, x)`.

Numbers and conversions:
- There is no `as` cast. Numeric types provide methods (`std/num.blood`, `std/text/bytes.blood`) such as `x.to_u8()`, `to_u16()`, `to_u32()`, `to_u64()`, `to_i8()`...`to_i64()`, `to_f32()`, and `to_f64()`. Integer `to_*` conversions **do not trap**. Narrowing drops the most significant bits, while widening follows the source sign. For example, `(-4i64).to_u64() == 18446744073709551612` (`skills/blood/references/language.md:446-460`, `docs/guide/traps.md:20`). For bounds, use `std.num.clamp(x, 0, 255).to_u8()`, `std.num.min/max<T: Ord>`, `std.num.parse_u64(str) -> u64 fails { std.Malformed, std.Overflow }`, `parse_i64`, `parse_f64(str) -> f64 fails { Malformed }`, and `parse_u64_radix(s, radix)`, which requires `2 <= radix <= 36` (`std/parse.blood:329,458,617`, `std/float.blood:694`). [V: `parse_u64`, `to_u16`, `to_u8`]
- `+ - *` arithmetic and shifts are checked for overflow in dev and release; `@overflow(wrap)` on function/block enables wrapping; `checked_add`/`wrapping_add` (`skills/blood/references/language.md:435-444`, `skills/blood/examples/ints.blood`).
- Logic `&&`/`||`, `%` is the sign of the left operand, `>>` is arithmetic for signed.

---

## 5. Hashes

`std.hash` (`std/hash.blood`, `std/hash_fast.blood`) — **[V]**:

```blood
std.hash.blake3(bytes: [u8]) -> [u8; 32]                                   // :1983
std.hash.blake3_keyed(key: [u8; 32], bytes: [u8]) -> [u8; 32]             // :2080
std.hash.blake3_derive_key(context: str, material: [u8]) -> [u8; 32]      // :2106
std.hash.Blake3.new() -> Blake3; .keyed(key); .derive_key(context: str)   // :1079,1084,1124
std.hash.Blake3.update(mut h: Blake3, bytes: [u8]); .finish(h) -> [u8; 32] // :1419,1603
std.hash.xxh64(data: [u8], seed: u64) -> u64                               // :2284
std.hash.crc32c(d: [u8]) -> u32; std.hash.crc32(d: [u8]) -> u32            // :2440
std.hash.fnv1a(d: [u8]) -> u64; std.hash.mix64(x: u64) -> u64              // hash_fast.blood:11
```

**MD5 is NOT in `std.hash`.** But it **is in `std.crypto`** (`std/crypto/md5.blood:16,126,155`, RFC 1321, pure Blood, zero alloc, marked “EARLY PRE-ALPHA and UNAUDITED”):

```blood
pub const std.crypto.MD5_LEN: u64 = 16
pub fn std.crypto.md5(data: [u8]) -> [u8; 16]
pub fn std.crypto.md5_into(data: [u8], mut out: [u8]) requires out.len == MD5_LEN
```

- **[V]** `std.enc.hex_str(std.crypto.md5("abc")) == "900150983cd24fb0d6963f7d28e17f72"` - tested in probe, without `deps`/`ffi`/`caps`.
- For a synthetic `MusicBrainz Album Id` (`AGENTS.md` music repo: `md5(artist.lower() + "---" + album.lower())`), `let h = std.crypto.md5("$a---$b"); std.enc.hex_str(h)` produces the 32-character hexadecimal value. The primitives are **[V]**; the complete formula using `std.text.lower`/`ascii_lower_str` plus interpolation is [S].
- SHA-2 also in `std.crypto` (`std/crypto/sha256.blood:173,195`): `std.crypto.sha256(data: [u8]) -> [u8; 32]`, `sha256_into(data, mut out: [u8]) requires out.len == 32`, streaming `Sha256.new()/update/finish/wipe`; there are also `sha1`, `sha512`, `hmac`, `blake2b/s`, `sha3`, `siphash` in `std/crypto/`. **[V]** sha256("abc").
- BLAKE3: `std.enc.hex_str(std.hash.blake3("abc")) == "6437b3ac38465133ffb63b75273a8db548c558465d79db03fd359c6cd5bd9d85"` [V].

---

## 6. JSON

Definitions: `std/json.blood` (`Attrs:198`, `trait std.Json:257`, `Bad`, `encode:1144`, `decode_bytes:1210`, `decode:1219`), `std/json/emit.blood` (`PrettyOptions:909`, `encode_pretty_into:1288`, `encode_pretty_with:1316`, `encode_pretty:1338`), `std/json/cursor.blood`, `std/json/dom.blood`.

```blood
@derive(std.Json)
pub struct Rec {
    pub name: str,
    @std.Json(rename: "n")
    pub count: u64,
    @std.Json(omit_empty: true)
    pub note: Option<str>,
}

std.json.encode<T: std.Json>(x: T) -> str                                  // compact; no fails
std.json.decode<T: std.Json>(text: str) -> T fails { std.json.Bad }
std.json.decode_bytes<T: std.Json>(bytes: [u8]) -> T fails { std.json.Bad }
std.json.encode_pretty<T: std.Json>(x: T) -> str                           // indent=2
std.json.encode_pretty_with<T: std.Json>(x: T, options: std.json.PrettyOptions) -> str
std.json.encode_pretty_into<T: std.Json>(x: T, options: std.json.PrettyOptions, mut out: std.bytes.Bytes)
std.json.format_pretty(raw: str) -> str fails { std.json.Bad }
// PrettyOptions { pub indent: u64 = 2, pub max_output: u64 = 0, pub escape_non_ascii: bool = false }
```

Attributes `@std.Json(...)` (`std/json.blood:198-215`, fields `Attrs`): `omit_empty: bool` (skip empty: `Option.None`, `""`, empty `Vec`/`Map<str,T>`), `rename: str` (wire name fields/variant), `alias: str`, `rename_all: str` (`snake_case`, `camelCase`, `kebab-case`, `lowercase`, `UPPERCASE`, `PascalCase`, `SCREAMING_SNAKE_CASE`), `rename_all_fields`, `default: bool` (via `std.Default`), `flatten: bool`, `raw: bool` (field-`str` with raw JSON value), `transparent: bool` (single-field struct without wrapper), `tag: str` (internal enum tag: `@std.Json(tag: "type")`), `deny_unknown_fields: bool`.

Derivation rules (`std/json.blood:225-256`):
- A missing field receives its declared default. An `Option<..>` without a default becomes `.None`; otherwise decoding returns `std.json.Bad` (`expected`, `found`, `field`, `at`).
- Unknown keys are skipped unless `deny_unknown_fields` is set. An invalid type is an error even when a default exists, and a duplicate field is an error. A field such as `()` is neither written nor required.
- A struct becomes a JSON object. An enum variant becomes `{"Variant":{..}}` or `"Variant"`; positional fields use keys `"0"`, `"1"`.

Error: `std.json.Bad { pub at: u64, pub field: Option<str>, pub expected: str, pub found: std.json.Token }`; methods `b.format()`, `b.format_in(src)`, `b.location(src)` (`std/json.blood:84-160`).

Full working example (site `https://blood-lang.org/derive-json.blood.txt` + tested in probe [V]):

```blood
@derive(std.Json)
struct Observation {
    @std.Json(rename: "target")
    name: str,
    @std.Json(omit_empty: true)
    crater: Option<str>,
}

fn record(o: Observation) -> str {
    std.json.encode(o)
}

test "a missing crater is absent from the encoded observation" {
    let o = Observation { name: "Mimas", crater: .None }
    assert record(o) == r#"{"target":"Mimas"}"#
    let tagged = Observation { name: "Mimas", crater: .Some("Herschel") }
    assert record(tagged) == r#"{"target":"Mimas","crater":"Herschel"}"#
    let again = std.json.decode<Observation>(record(tagged))?
    assert again.crater == .Some("Herschel")
}
```

The probe also checked [V]: `std.json.decode<Rec>(...)`, `std.json.encode_pretty(rep)` gives multi-line output (`{\n  "ok": true,\n  "scanned": 17,\n  "errors": []\n}`), exception `std.json.Bad` is caught by `catch { std.json.Bad { .. } => ... }`.

Reading without type:
- `std.json.Cursor` (zero-alloc, strict RFC 8259, first-key-wins) (`std/json/cursor.blood:59,550,795,907`): `Cursor.new(src: [u8]) -> Cursor`, `c.field(key: str) -> Cursor fails { std.json.Bad }`, `c.as_u64() -> u64 fails Bad`, `as_str()/as_str_raw()/as_bool()/as_null()`, `next_elem()`, `next_doc()`, `skip_value()`, `at_end()`, `c.decode<T>() -> T fails Bad`.
- `std.json.Value` (`std/json/dom.blood:126`): `decode<Value>(...)`, `Value.parse`, `Value.get/v.at` (clone) / `get_view`/`at_view` (`traps.md:149`).
- `std.json.Cursor.new(bytes)` followed by `.field(k)?` is the recommended method in `skills/blood/references/language.md:102` [S; method names verified against the source].

Report output: `std.sys.Stdio.write_out("${std.json.encode_pretty(report)}\n")?` [V, `skeleton.blood`]. When printing compact JSON from `encode()`, don't forget `\n`; `write_out` does not add a newline itself.

---

## 7. Effects / errors

Signature (`docs/guide/effects.md:3-8`, `skills/blood/references/language.md:44,224-239`):

```blood
fn f(path: str) -> str needs { std.sys.Fs } fails { std.sys.IoError } { ... }
// order: -> T, then needs { ... }, then fails { ... }
```

- `needs { S }` lists the services or bundles used by the body, not a layer or a value. Otherwise the compiler reports `effect_kind_mismatch`. `fails { E }` lists error types (structs or enums that satisfy `Discard`); otherwise it reports `invalid_error_type`. A `fail` type omitted from `fails` produces `undeclared_failure`; a raw `?` produces `unhandled_failure`.
- `?` forwards an error. For `Result<T,E>`, it returns `.Err(e)` when the function returns `Result`; otherwise it propagates to `fails`, `try`, or the test. `??` supplies a default for any failure or `.None` and is right-associative. `try f()` or `try { ... }` without `catch` turns one error type into `Result<T,E>` (`docs/guide/effects.md:26-50`).
- In `main`, `needs { std.sys.* }` is connected automatically through the default layers [V]. You can request the complete bundle with `provide { std.sys.Host } { ... }` (13 services, `std/sys/host.blood:1136`) or select specific layers with `provide { std.sys.SystemFs, std.sys.SystemEnv, std.sys.SystemStdio } { ... }` (as in `orbit.blood.txt` [S]). Tests generally use `provide { std.sys.MemFs } { ... }`, and so on.
- A typical `main` is `try { ...; 0 } catch { ... }`. **The catch must cover every error type produced by the body** [V: `read_text` requires both `IoError` and `Malformed`]. The final `e => ...` catches the remainder. If only one error type remains, `"$e"` works through `Show`; if several remain, `e` can only be re-raised with `fail e`. Handle each type in a separate branch (`docs/guide/effects.md:46-50`, [V: compiler error “a catch-all arm that covers several error types can only ignore the error or raise it again”]).
- `std.sys.IoError` (`std/sys.blood:222-234`): fields `kind: std.sys.IoKind`, `path: str`; `Show` prints `"path: message"` (if `path` is non-empty). `std.sys.IoKind` (`:172-193`): `NotFound`, `Denied`, `Exists`, `NotDir`, `IsDir`, `Invalid`, `Other { code: i32 }`, `NotEmpty`, `TimedOut`, `BrokenPipe`, `UnexpectedEof`, `WouldBlock`, `NotPermitted`; `kind.message() -> str` (`:195`). Designers: `std.sys.io(kind, path)`, `std.sys.io_of(code, path)` (`std/sys.blood:477,484`).

Example (checked in probe [V], the messages matched literally):

```blood
let msg = try {
    let _ = std.sys.Fs.read_text("/missing")?
    ""
} catch {
    std.sys.IoError { kind, path } => "${kind.message()}: $path",
    std.Malformed { .. } => "malformed",
}
// msg == "No such file or directory: /missing"
let shown = try {
    let _ = std.sys.Fs.read_text("/missing")?
    ""
} catch {
    std.Malformed { .. } => "malformed",
    e => "io: $e"          // only one error type remains (IoError)
}
// shown == "io: /missing: No such file or directory"
```

`defer` / `errdefer` (`docs/guide/effects.md:52-64`, `skills/blood/examples/defer.blood`):
- `defer action` is executed LIFO on normal fallthrough, `return`, `?`, `fail`, `break`, `continue`; **traps skip defer**. `errdefer action` / `errdefer { ... }` - only on error and cannot crash. Jump from defer (including `?`) - `jump_out_of_defer`.
- `defer std.sys.Fs.close_quiet(move fd)` - idiom for closing `std.os.Fd` (`skills/blood/examples/defer.blood`, `docs/guide/effects.md:55-59`).
- Linear values: `linear struct` must be consumed exactly once (`linear_not_consumed`).

---

## 8. Tests

Syntax (`docs/guide/testing.md:5-20`, tested [V]):

```blood
test "greets" { assert greet("blood") == "hello, blood" }
test "rt" (seed: u64) { provide { std.sys.MemFs } { assert round_trip()? == "hi" } }
test "property tape" (seed: u64, mut t: std.Tape) {
    let n = t.pick(10)          // requires n >= 1
    let v = t.draw<u64>()
    let flag = t.bool()
    let span = t.uint_span(3, 7)
    assert n < 10 && span >= 3 && span <= 7
}
```

- `assert expr` is a built-in test check. On failure it prints the concrete values (`"/a/b\\raw.bin" != ...`) and stops the test immediately, **without executing `defer`** (`std/asserts.blood:11-17`, [V]).
- Attributes: `@tag("slow")`, `@skip("why")`, `@timeout(ms: 500)`, `@target(os: "windows")` (`linux`, `macos`, `windows`, `wasm`).
- `(seed: u64)` runs seeds 0..7. `(seed: u64, mut t: std.Tape)` receives input from `std.Tape` and is VM-only. When an `assert` fails, the runner prints `--replay TOKEN` and shrinks the case (`docs/guide/testing.md:13-15`; [V]: `cases=8`, `--engine native` fails with `tape, search and trace require VM execution`).
- `std.Tape` (`std/tape.blood:156,294,310,376`, `std/draw.blood:150-173`): `pick(n) requires n >= 1`, `draw<T: std.Draw>() -> T`, `bool()`, `uint_span(lo, hi) requires lo <= hi`, `int_span(lo, hi)`, `bytes(max) -> Vec<u8>`, `ascii(max) -> str`, `utf8(max) -> str`, `vec<T>(max, elem)`, `assume(cond)`, `reject()`.
- `verify.property(seed: 494, trials: 200) { mut t => ... }` comes from `docs/guide/testing.md:51-62` and `pkg/verify/pbt.blood:70` (`TrialOptions`, `verify.check`). It requires `test_deps: [Dep { name: "verify", source: .Blood }]` and `t.uint_span`/`draw`. **[S], not run in the probe** (the `zigzag` example is in `docs/guide/examples.blood:102-107`).

### Layers and fixtures

- **`provide { std.sys.MemFs }`** supplies an in-memory `std.sys.Fs` (`std/test/memfs.blood:133`). Each `provide` starts with a fresh state. Relative paths start at `.`, absolute paths at `/`. It supports `open`/`read_at`/`read_some`/`stat_fd`/`size`/`close`, plus `rename`/`remove`/`write_atomic` [V]. Example (`skills/blood/examples/memfs.blood`):

```blood
test "files in memory" {
    provide { std.sys.MemFs } {
        std.sys.write_text("/a.txt", "hi")?
        assert std.sys.Fs.read_text("/a.txt")? == "hi"
        let fd = std.sys.Fs.open("/a.txt", std.sys.OpenHow.Append)?
        defer std.sys.Fs.close_quiet(move fd)
        std.sys.Fs.write_all(fd, "!")?
        assert std.sys.Fs.read_text("/a.txt")? == "hi!"
    }
}
```

- **`std.r#test.MemFs.new()`** creates an owned filesystem without a layer (`std/test/memfs.blood:8-78`). The source namespace is `std.r#test`; the compiler accepts both `std.test.MemFs` and `std.r#test.MemFs` (both passed `blood check` and `blood test` in the probe) [V]. It provides `m: MemFs` with `m.write(path, bytes: Vec<u8>) fails IoError`, `m.read(path) -> Vec<u8>`, `m.read_text(path) -> str fails {IoError, Malformed}`, `m.list(dir) -> Vec<DirEntry>`, `m.stat(path) -> Stat`, `m.exists(path) -> bool`, `m.make_dir_all(path)`, `m.remove(path)`, `m.rename(from, to)`, `m.exchange`, `m.create_dir`, `m.remove_tree(path)`, `m.read_link`, and `m.resolve`. All methods take `mut fs` and fail with `std.sys.IoError` [V: new/write/read_text/list/remove_tree/exists].

- **`std.sys.SimFs` + `std.sim.SimDisk` + error injection** (`std/sim/fs.blood:16-27,2584-2620,2792`):
`std.sys.SimFs` is a `std.sys.Fs` layer and requires `std.sim.Disk`. `std.sim.SimDisk` is the `std.sim.Disk` layer, with a fresh `SimFs` under a mutex for each `provide`; a crash recreates `std.sys.SimFs`. `SimFs` models live and durable state: syncing a file commits its bytes, syncing a directory commits its names, and `crash(seed)` rolls back to the durable state.
The probe tested this exact syntax [V]:

```blood
test "simfs fault injection" {
    provide { std.sim.SimDisk, std.sys.SimFs } {
        std.sim.Disk.faults(std.sim.SimFsFaults { eio_at: 1, space: 0 })
        let failed = try {
            let _ = std.sys.Fs.write("/y", b"b")?
            false
        } catch {
            std.sys.IoError { .. } => true,
        }
        assert failed
    }
}
```

`std.sim.SimFsFaults` (`std/sim/fs.blood:16-27`) includes `eio_at: u64` (`eio_at` makes a write/sync/truncate return `EIO`, `0` disables it), `space: u64` (`ENOSPC` when growth exceeds `space`, `0` means unlimited), `eintr_mask: u64 = 0`, `read_eio_at`, `meta_eio_at`, `short_write_at`, `drop_dirty_on_sync_eio`, `ordered_volatile`, and `subsector_tear`. `std.sim.Disk` (`:2584-2591`) provides `run(op: SimOp) -> SimOut fails IoError`, `crash(seed: u64)`, `crash_from(mut t: std.Tape)`, `faults(f: SimFsFaults)`, and `faults_from(mut t, max_eio_op, max_space)`. For crash tests, fill or write under `provide { std.sys.SimFs }`, call `std.sim.Disk.crash(seed)` outside the block, then read again under a new `provide { std.sys.SimFs }` (`std/sim/fs_tests.blood:21-35`) [S for the test behavior; faults are [V]].

- **`Stdio.Capture`** (`std/test/layers.blood:271-364`): use `provide { std.sys.Stdio.Capture }` with `std.sys.Stdio.Capture.feed_text("...")`, `stdout_text()? -> str fails Malformed`, `stderr_text()?`, `stdin_left() -> u64`, and `clear_stdout()` [V - in the probe through `Env.Test` + `MemFs`; `Capture` through `examples/io.blood`/`top3.blood` and the source].
- **`Env.Test`** (`layers.blood:570-645`): `provide { std.sys.Env.Test }` with `set(name, value)`, `unset(name)`, `push_arg(a: str)`, `push_arg_bytes([u8])`, `clear_args()`, `set_hostname(h)`, and `var_count()` [V: `args()`].
- **`Clock.Fixed` / `Clock.Test`** (`layers.blood:732,765`): `provide { std.sys.Clock.Fixed }` gives `now() == 0`. `Clock.Test` adds `advance(Duration)`, `reading()`, and `reset()` (`examples/memfs.blood`) [S].
- **`std.sys.Fs.Empty`** (`std/test.blood:6`) is an empty read-only `Fs` with only `/` and `.`. **`Stdio.Null/BrokenPipe/Full`** and `Random.Fixed` are also documented (`docs/guide/testing.md:28-30`) [S].
- **`std.r#test.TempDir`** is a linear temporary directory on the real filesystem (`std/test/temp_dir.blood:164-289`). It provides `TempDir.new()`, `TempDir.with_prefix(prefix)`, and `TempDir.new_in(base, prefix)` with `needs { std.sys.Env, std.sys.Fs } fails { std.sys.IoError }`; `t.path() -> str`, `t.join(rel) -> str fails IoError`, `close(move t) needs { std.sys.Fs } fails IoError`, `close_quiet(move t) needs { std.sys.Fs }`, `keep(move t) -> str`, and `with_temp_dir(prefix, body) -> T needs { std.sys.Env, std.sys.Fs } fails { std.sys.IoError, E }`. Idiom: `let t = std.r#test.TempDir.with_prefix("t")?; defer std.r#test.TempDir.close_quiet(move t)` (`skills/blood/references/language.md:101`) [S].
- Helpers (`std/asserts.blood:49,103,112,123`) include `std.r#test.assert_eq(label, got, want)` (T: Eq), `assert_eq_str(label, got, want)`, `assert_msg(ok, label)`, `fail_msg(label)`, and `expect(got, content)`. In a `test` block, `std.r#test.assert_eq("numbers", 1u64 + 1, 2)` works without explicit `provide` [V]. Using untyped `1 + 1` with `assert_eq` produces `untyped_literal` [V].

Engine routing [V]:
- `blood test` (without `--engine`) automatically runs Tape tests in the VM, the rest are native.
- `--engine vm` rejects tests with host effects (`std.sys.MemFs`, `Env.Test`, `SimDisk`): `host effects require native execution`.
- `--engine native` refuses Tape tests: `tape, search and trace require VM execution`. Native requires Clang (see §12).

---

## 9. Refinement types

`docs/guide/language.md:21`, `skills/blood/references/language.md:176-186`, `blood-lang.org/refinements.blood.txt`; checked [V] in `probe_tests.blood`:

```blood
type Month = u8 where self >= 1 && self <= 12

fn quarter(m: Month) -> str {
    match m {
        1 | 2 | 3 => "Q1",
        4 | 5 | 6 => "Q2",
        7 | 8 | 9 => "Q3",
        10 | 11 | 12 => "Q4",
    }
}

test "refinement type" {
    assert Month.check(0) is .None
    assert Month.check(1) is .Some(_)
    assert quarter(1) == "Q1"
}
```

- `type Name = Base where cond` defines a refined type. `cond` can use `self` and must be boolean, pure, and total.
- `Name(v)` is a constructor that **traps** when the condition is violated. `Name.check(v) -> Option<Name>` performs a safe check.
- For an unsigned base, the checker proves the condition for a literal or for a value narrowed by a guard along the current path (`if n <= 100 { ... }`). Otherwise it reports `type_mismatch` with a hint such as `Percent(n)` or `Percent.check(n)`. In a `match` over `Month`, literal patterns 1..12 cover the refined type without `_` (range patterns do not exist) [V].
- Limitations: `where`/`requires`/`ensures` cannot call recursive, closure-based, fallible, or mutating functions. Loops are also forbidden except `for x in xs` and `for i in a..b`; violations report `totality_violation`. A deliberately false unsigned range reports `contract_violation_static` (`skills/blood/references/errors.md:49-50`). `requires cond` and `ensures { r => cond }` are runtime contracts only for free functions, not traits, impls, services, layers, or intrinsics. Violations trap with `requires_violation` or `ensures_violation` (`skills/blood/references/language.md:180-186`, `docs/guide/traps.md:71-74`).
- A note from `refinements.blood.txt`: `Option<Month>` for a `u8` database takes 1 byte, compared with 2 bytes for `Option<u8>` (niche optimization) [S].

---

## 10. Useful patterns (everything is checked in probe, if not marked)

```blood
// Vec / Map / Option / Result
let xs: Vec<u64> = [3, 1, 2]
xs.sort()                                   // T: Ord [V]
assert xs[0] == 1 && xs.get_cloned(0) == .Some(1)
assert (xs.get(9) ?? 99) == 99              // Vec.get -> T fails { NotFound }, clones
assert xs.get_view(2) is .Some(v) && v == 3 // Option<view T>, no clone
let rows = Vec.with_capacity<ScoreRow>(4)   // [V] via idioms.blood/check-examples
rows.sort_by { a, b => b.score.cmp(a.score) } // [S: skills/blood/examples/idioms.blood]
for x in xs { }            // borrow; for x in mut xs { } - mutate; for x in move xs { } - consume
let m = Map.new()
m.insert("a", 1u64)
assert m.lookup("a") == .Some(1) && m.contains("b") == false
assert m.get("a") ?? 0 == 1                 // get clones V: Clone and fails NotFound
// m.get_view("a") -> Option<view V>; m.keys_view() -> [K]; m.for_each { k, v => ... }

// Loops and patterns
for i in 0..xs.len() { }
while k < 3 { k += 1 }
let opt: Option<u64> = .None
let .Some(val) = opt else { return }        // else must diverge (return/break/continue/fail)
if opt is .Some(v) { } else { }
let pair: Option<(u64, u64)> = .Some((1, 2))
match pair { .Some(p) => p.0 + p.1, .None => 0 }
match s { .Circle(r) if r > 10 => "big", .Rect { w, h } if w == h => "sq", _ => "other" }
for i in 0..n { } else { }                  // for ... else - when no break occurred
// `loop (i: u64 = 0, acc: u64 = 0) { if ... { break acc }; continue(i + 1, ...) }`

// Option / Result
let v = o ?? 0
let r: Result<u64, NotFound> = .Ok(1)
if r.is_ok() { } ; let x = r.ok() ?? 0
// ? on Option works in a function returning Option; ?? works for Option and any failure

// String and byte builders
let s = ""
s.push("hello ")
s.push_u64(42)
s.push_hex_u64(0x1a, 4)                     // "001a" [S: fmt ops]
let b = std.bytes.Bytes.with_capacity(64)
b.push_str("ID3"); b.push_byte(4); b.push_u16_be(7); b.push_hex(0xdead, 4, std.enc.Case.Upper)
let out: Vec<u8> = b.into_vec()             // move
let back: std.bytes.Bytes = std.bytes.Bytes.from_vec(move out)
// Or use Vec<u8> directly:
let vb: Vec<u8> = []
vb.push_byte(1); vb.push_u32_be(2); vb.push_str("x")

// File through a descriptor (streaming)
let fd = std.sys.Fs.open(path, std.sys.OpenHow.Truncate)?   // std.sys.OpenHow.Append/Read/...
defer std.sys.Fs.close_quiet(move fd)
std.sys.Fs.write_all(fd, "line\n")?

// defer / errdefer
fn deferred_log(mut log: Vec<u64>, should_fail: bool) fails { std.NotFound } {
    defer log.push(1)
    defer log.push(2)            // runs before the first defer
    errdefer log.push(3)         // only on the fail/? below
    if should_fail { fail std.NotFound {} }
}
// [V from skills/blood/examples/defer.blood; the file passes check-examples]
```

- `let` is already mutable; `let mut` is prohibited (`skills/blood/references/language.md:88`).
- Parameters are borrowed by default. `mut` and `move` appear on both the parameter and the call: `fn bump(mut n: u64)`, `bump(mut n)`. A dot call supplies the mutable receiver automatically (`v.push(x)`).
- `str` is not concatenated via `+`: `s.push(t)`, `std.text.concat(a, b)`, interpolation. No `String`/`Substring` (`docs/guide/traps.md:45`).
- Conditional binding uses `let PAT = expr else { ... }`. `is` binds a payload in the true branch (`if x is .Some(v) && v > 0`); it binds more tightly than `??`, so write `(a ?? .None) is .Some(_)`.
- `for x in map.entries()` clones. To read without cloning, use `keys_view()`/`get_view` or `for_each` (`skills/blood/examples/io.blood`, `docs/guide/traps.md:117-143`).
- `Vec.remove(i)`/`swap_remove(i)`/`pop()`/`insert(i, x)`/`set(i, x)`/`retain(pred)`/`truncate(n)` — `std/vec.blood`; `Vec.replace(mut v, i, move x)`, `Vec.take(mut v, i)` - for owned/linear.
- `std.Vec.slice` clones; slice without allocation - `v.view_of()[a..b]` or `v.slice_mut(a, b)` (`docs/guide/traps.md:28-37`).

---

## 11. Compiler pitfalls

From `skills/blood/references/errors.md`, `traps.md`, `docs/guide/traps.md` and **[V] observations from the probe**:

| Pitfall | What happens | Suggested fix |
|---|---|---|
| `let mut x = ...` | `OldSyntax` (parse) | `let x = ...` - `let` is already mutable |
| No `as` | `old_syntax`/`unbound` | `x.to_u64()`, `x.to_u8()`; integer `to_*` does not trap - clamp in advance |
| `needs`/`fails` before `->` | `syntax_error` | `fn f() -> T needs { S } fails { E }` |
| Bare `fn` | public today; lint reports `unwired_export` | write `pub`/`priv` explicitly; `priv fn Type.m` is visible only in its own file |
| `@derive(Copy)` with `str`/`Vec`/`buf` | **[V]** `invalid_copy: field ... holds text, which never copies` | remove `Copy`; copying - `.clone()` |
| `Fs.write_text(...)` | **[V]** `dot_call: no method write_text on std.sys.Fs` | free `std.sys.write_text(path, text)` |
| Uncovered bugs in `catch` | **[V]** `non_exhaustive_match` / `unhandled_failure`: `read_text` gives `IoError` + `Malformed` | branch for each type (or `_ => ?`) |
| `catch { e => "..." }` with several types | **[V]** `type_mismatch` | separate branches for types; `e => ...` only if there is one type left |
| Entry not `main` | **[V]** `[solve] unsupported generics (hello:hello.args_main)` | program = `pub fn main()` in namespace; several programs - in different namespaces/files |
| `let x = 1 + 1` to `assert_eq` | **[V]** `untyped_literal` | annotate/suffix: `1u64 + 1`, `let n: u64 = 1` |
| `std.path.join` on Windows | **[V]** always uses `/`, while `walk_dir` returns `\` | `std.path.join_in(std.path.host_flavor(), dir, name)` or `std.path.OsPath` |
| `st.len()` on `Stat` | `dot_call`/no method | `st.len` is a field; use `.len()` on `str`/`Vec`/`Map`/slices (`docs/guide/traps.md:54-55`) |
| `exists(path)` as bool | `unhandled_failure` | `exists` also `fails { IoError }` → `exists(p)?` / `?? false` |
| Indexing `v[i]`, slices `s[a..b]` | trap `bounds_check` / `utf8_boundary` | `v.get_view(i)`, `v.get(i)?`, `is_char_boundary`; text outside - via `Bytes` + `to_str()?` |
| Arithmetic `+ - *` | trap `integer_overflow` even in release | `checked_*`/`wrapping_*`/`saturating_*`, `@overflow(wrap)` locally |
| `.clone()` from `Bytes.to_str()` / borrow-argument | lint `needless_clone` [V]; extra allocation | `to_str()` already owned; default parameters borrow - `v.clone()` not needed |
| `Vec.get(i)?` when absence is normal | clone + `NotFound` | `get_view(i)` → `Option<view T>`, `??` |
| `match` by `Option`/enum with owned payload | copies/does not allow move | `match move x { ... }` (`skills/blood/references/traps.md:179-184`) |
| `for x in vec` with `vec` mutated in the body/`defer` | `aliased_loop_source` | index loop `for i in 0..v.len()` or `while (try v.pop()).ok() is .Some(x)` |
| Closures in `if`/`while`/`for`/`match` headers | `syntax_error` | `if (xs.any { x => x > 0 }) { ... }` or `if xs.any({ x => x > 0 })` |
| Stored closure with captures | `second_class_closure`/`unsupported:closure` | `T -> R` works only as an inline parameter; a stored function must be `fn(T) -> R` without captures, `needs`, or `fails` |
| Path `std.test.*` vs `std.r#test.*` | both forms compile [V]; sources/docs use `std.r#test.*`, diagnostics print `std.test.*` | `std.sys.MemFs` is the layer; use `std.r#test.MemFs` or `std.test.MemFs` for the owned type; helpers such as `assert_eq` and `fail_msg` are under `std.r#test.*` |
| `std.sys.MemFs`/`SimDisk` to `--engine vm` | **[V]** `host effects require native execution` | native engine (requires Clang) |
| `std.Tape` to `--engine native` | **[V]** `tape, search and trace require VM execution` | `--engine vm` or default auto-selection |
| `?` in a test | allowed without a `fails` clause; an error fails the test [V] | helper functions without `fails` cannot use `?` |
| `/* */` | `syntax_error` | only `//` and `///` |
| `Map`/`Set`/`OrderedMap` | not seeded (HashDoS) | `std.SecureMap<K,V>` for untrusted keys (`docs/guide/traps.md:24,117-121`) |
| `dbg(expr)` | writes to stderr in dev, is removed in release, and is prohibited in external dependencies (`dbg_in_external`) | use `Stdio.write_out/eprintln` for CLI output |
| `s.push_byte(b)` > 127 | `requires_violation` | `push_scalar(cp: u32)` or `Bytes.push_byte` for raw bytes |
| `println`/`print`/`format!` | there are none | interpolation `"${...}"`, `std.text.show`, `Stdio.*` |
| `std.os.print/eprint` | require `std.os.Libc` → `ffi: Ffi {}` | `std.sys.Stdio` |
| `?` inside `defer`/jump from defer | `jump_out_of_defer` | handle error inside defer |
| `@derive(Clone)` / `impl std.Clone` | `derive_attr`/`unsupported_type` | `.clone()` is built in and requires no derive attribute |

Other: one instruction per line (`;` is not needed); empty block `{}`; `region`/`recur` - reserved keywords (identifiers - `r#region`); `std.dbg`/`dbg` is prohibited in external dependencies; `assert` outside the test - trap (`assertion_failed`); `main` can declare `fails`, then the unhandled failure prints `blood failure: ...` and exits with status 1 (`skills/blood/references/language.md:509-511`, `skills/blood/references/traps.md`).

---

## 12. Building, linting, and Windows

**[V]** Tested on this machine (Windows 10/11 x64, `blood.exe` 0.0.23):

```powershell
$b = 'blood'
& $b --version                       # blood 0.0.23 (#5451f8f8, store vintage #ce5d0f30)
& $b check                           # ok: check   (Clang not required)
& $b lint                            # advice warnings, exit 0; --fix/--dead are available
& $b test                            # automatic engine selection; 14 passed
& $b test --engine native            # host tests (MemFs/SimFs/Env.Test/...)
& $b test --engine vm -k property    # Tape tests
& $b build hello.main -o .\hello.exe # ok: built hello.main -> .\hello.exe
& $b run tool2.main -- alpha "b c"   # alpha, b c; exit code from main
& $b run -- ARGS                     # uses entry from package.blood
```

Windows support (`docs/windows-bootstrap.md`, `skills/blood/SKILL.md`):
- Windows x86-64 is experimental in the 0.x series. The compiler and standard library are native and do not use a MinGW/POSIX compatibility layer.
- For native tests and builds, put the compiler and linker on PATH. See the [toolchain guide](toolchain.md).
- Without Clang, `blood test` reports `could not start clang.exe; ... Blood requires Clang 16+ ... set BLOOD_CC`. `blood test --engine vm` can run only pure/VM tests, with no host effects or C build.
- `blood check` works without Clang and without `ffi: Ffi {}` for `std.sys.*`.
- Running outside a project (`package.blood`/`workspace.blood`) reports `no Blood workspace or package found ... pass --db DIR` and exits 2. `blood check --json` returns `{ ok, diagnostics }` (`skills/blood/references/errors.md:5-16`).
- `blood test` with no matching tests (`-k ...`) exits 2. `blood test` does not change source files unless `--update` is used. `check`, `test`, and `build` preserve file contents byte-for-byte (SKILL.md).
- Without `--engine`, Tape tests run in the VM and host-effect tests run natively (verified by the mixed 14/14 run).
- **Checked [V]:** `blood guide std|testing|packages`, `blood map --sig 'std.sys.Fs.*'` (prints signatures from `std/sys/fs.blood`), and `blood show --docs std.sys.Fs.write_atomic` (signature plus documentation) work inside the project. Outside the checkout, the same commands fail with `no Blood workspace or package found ... pass --db DIR`.

---

## 13. Minimal CLI framework, fully tested (`skeleton.blood`)

**[V]** Compiled `blood build skel.main -o .\skel.exe`, ran three scripts (no arguments → usage in stderr, exit 2; directory → pretty JSON in stdout, exit 0; non-existent directory → `io: <path>: No such file or directory`, exit 1).

```blood
namespace skel

@derive(std.Json, std.Show)
pub struct Report {
    pub ok: bool,
    pub scanned: u64,
    pub errors: Vec<str>,
}

pub fn main() -> u8 needs { std.sys.Env, std.sys.Fs, std.sys.Stdio } {
    try {
        let args = std.os.args()
        if args.len() == 0 {
            std.sys.Stdio.eprintln("usage: tool <dir>")
            return 2
        }
        let dir = args[0]
        let entries = std.sys.Fs.list(dir)?
        let rep = Report { ok: true, scanned: entries.len(), errors: [] }
        std.sys.Stdio.write_out("${std.json.encode_pretty(rep)}\n")?
        0
    } catch {
        std.sys.IoError { kind, path } => {
            std.sys.Stdio.eprintln("io: $path: ${kind.message()}")
            1
        },
    }
}
```

The same package, with manifest `Package { name: "hello", version: "0.1.0", entry: "hello.main" }` and tests in `*_tests.blood`, is the smallest working MVP.

---

### What remains untested by the probe ([S] in the text)

- `verify.property(...)` from `pkg/verify` (the probe had no `test_deps`) - syntax from `docs/guide/testing.md:51-62`, `pkg/verify/pbt.blood:70`, `docs/guide/examples.blood:102-107`.
- `std.r#test.TempDir` and `with_temp_dir` - signatures were read from `std/test/temp_dir.blood`, but not compiled.
- `std.sys.Stdio.Capture`/`Clock.Test`/`Fs.Empty` - based on `std/test/layers.blood` and repository examples. `MemFs`, `Env.Test`, `SimFs/SimDisk`, and `Stdio.write_out/eprintln` did run in the probe.
- The probe did not exercise `blood new --lib`, `blood new --workspace`, `blood pkg add` or `blood toolchain`. See section 12 for the exact `show` and `map` commands it did cover.
- [S]-tagged signatures `std.json.Cursor`/`Value`, `std.fs_ops.TempFile`, and `std.path` helpers - read from the sources, but individual calls were not compiled except where marked [V].
