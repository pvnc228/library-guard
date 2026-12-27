# Blood v0.0.23 — проверенная шпаргалка для CLI на stdlib

Источники и как проверено:

- Репозиторий: `Q:\music\library-guard\.ref\blood` (git `5e11782fa23cbb42e7aa2c9231b1ef63ef774d2f`, 26 Dec 2026, ветка `dev`; sparse checkout `skills docs std examples pkg/verify`). Пути ниже — относительно этого репо.
- Компилятор: `Q:\music\library-guard\.tooling\blood\bin\blood.exe` → `blood 0.0.23 (#5451f8f8, store vintage #ce5d0f30)`.
- Probe-проект (создан `blood new hello`): `Q:\music\library-guard\.ref\probe\hello\` — `probe_tests.blood`, `cli_probe.blood`, `skeleton.blood`, `tool2.blood`. На нём прогнаны `blood check`, `blood test` (native + VM), `blood lint`, `blood run`, `blood build`, собранные `.exe`.
- Метки: **[V]** — проверено запуском компилятора 0.0.23 на probe; **[S]** — взято из исходников репо/`blood guide`/сайта, запуском не проверялось (если [S] без [V] — не выдумка, но и не прогон).
- Символы `std.sys.*`/`std.fs_ops.*`/`std.json.*` — из ветки `dev` (снимок v0.0.23, см. `skills/blood/SKILL.md`: «The `v0.0.23` snapshot matches the syntax below»). Установленный `blood.exe` собран с коммита `#5451f8f8`, репо — `5e11782`; расхождений в проверенных API не встречено.

---

## 1. Структура проекта Blood

**[V]** `blood new hello` создал:

```text
hello/
├── package.blood     # манифест пакета
├── main.blood        # namespace hello + pub fn main
├── AGENTS.md
├── .gitattributes    # * text=auto eol=lf
└── .gitignore
```

Сгенерированный `package.blood`:

```blood
Package {
    name: "hello"
    version: "0.1.0"
    entry: "hello.main"
}
```

Манифест (`docs/guide/packages.md:5-34`, `blood guide packages`):

- `Package { name: "app", entry: "app.main", version: "0.1.0", deps: [...], test_deps: [...], grants: [...] }`.
- Обязательно только `name`: до 128 ASCII `[A-Za-z0-9_.-]`, каждая часть после точки начинается с буквы/`_`.
- `entry: "ns.main"` — программа по умолчанию для `blood run` / `blood build` без `ENTRY`.
- Программой является **любая** `pub fn main()` в пакете: `blood run app.tools.main`. Входная функция обязана называться `main` (см. грабли в §11: `args_main` дал `[solve] unsupported generics` [V]).
- `caps: [.Fs, .Net, .Process, .Env, .Stdio, .Tty, .Clock, .Random, .Db, .Scheduler]` или `[]`; если `caps` не указан — разрешено всё [V: probe без `caps` использует `.Env/.Fs/.Stdio`]. `caps` ограничивает `provide` в `main` и `needs`; `test_caps` — для тестов.
- `deps`/`test_deps`: `Dep { name: "verify", source: .Blood }`, `.Path { path: "../shared" }`, `.Git { url, tag|branch|rev, path? }`; `grants: [Grant { via: ["http", "schedule"], caps: [.Clock] }]`.
- C/`std.os.Libc`: `ffi: Ffi {}` (или `ffi: Ffi { symbols: [...] }`) в `package.blood` (`docs/guide/ffi.md`). Для `std.sys.Fs/Env/Stdio` и `std.crypto.md5` `ffi` **не нужен** [V].
- Прочие поля: `trust`, `version`, `src`, `batches`, `unloaded`, `toolchain` (standalone), `windows: Windows { icon, product, description, company, copyright }`.
- Workspace: `Workspace { members: ["app", "pkg/*"] }` (`docs/guide/packages.md:36-42`).

Исходники и namespace:

- Каждый `.blood` принадлежит пакету; вверху `namespace hello` — действует до следующего `namespace` или конца файла. Импортов нет: `std.xxx.yyy()` или bare `@prelude`-имена (`Vec`, `Option`, `Result`, `Map`, `Set`, `Ordering`, `NotFound`, `Eq`, `Copy`, `Storable`, `Shared`, `Mutex`, `Atomic`). (`skills/blood/references/language.md:7-13`, `docs/guide/language.md:3`).
- Документация: `///` над определением; комментарии только `//`; `/* */` запрещён.

Тесты:

- Кладём в **соседний файл** `foo_tests.blood` (варианты `*_spec.blood`, `tests.blood`, inline `test` тоже работают; `docs/guide/packages.md:44`, `docs/guide/testing.md:10`). Без `batches` тестовые файлы идут отдельной сборкой и не попадают в бинарь.
- В `*_tests.blood` разрешены `provide` и `?`; в `test "..." { ... }` без `fails`-строки `?` при ошибке просто валит тест [V].
- В probe тесты лежали в `probe_tests.blood` рядом с `main.blood` с тем же `namespace hello` — работают [V].

Команды (`blood <verb> -h`, вывод 0.0.23):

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

**[V]** На probe:
- `blood check` → `ok: check` (без Clang).
- `blood test` (без флага движка) сам разложил Tape-тест в VM, а host-тесты в native: `14 executed, 14 passed`.
- `blood build hello.main -o .\hello.exe` → `ok: built hello.main -> .\hello.exe`; `.\hello.exe` печатает приветствие, exit 0.
- `blood build` без `ENTRY` берёт `entry` из манифеста (`ok: built hello.main -> .\default_build.exe`).
- `blood run hello.args_main -- ...` — **не** работает как программа, если функция не называется `main` (см. §11); `blood run tool2.main -- alpha "b c"` передаёт аргументы и возвращает exit code 3 из `main`.
- `blood test -k zzznomatch` → exit 2, `refused ... no matching tests`.

---

## 2. CLI args, exit code, stdout/stderr

### Аргументы

`std/os.blood:483-537`:

```blood
pub fn std.os.args() -> Vec<str> needs { std.sys.Env }
pub fn std.os.argv0_bytes() -> Option<std.bytes.Bytes> needs { std.sys.Env }
pub fn std.os.arg_bytes(index: u64) -> Option<std.bytes.Bytes> needs { std.sys.Env }
pub fn std.os.args_bytes() -> Vec<std.bytes.Bytes> needs { std.sys.Env }
```

- `std.os.args()` возвращает аргументы **после имени программы**: `./args_test.exe alpha "b c"` → `len == 2`, `a[0] == "alpha"`, `a[1] == "b c"` [V]. То же для `blood run tool2.main -- alpha "b c"` [V].
- `args()` идёт через сервис `std.sys.Env` (нужен `needs { std.sys.Env }` или `provide`), **без** `Ffi`; невалидный UTF-8 на POSIX декодируется с `U+FFFD`; `args_bytes()` даёт сырые байты (на Windows — UTF-8 из UTF-16 `GetCommandLineW()`) (`std/os.blood:483-537`).
- Точечно: `std.sys.Env.arg(i: u64) -> Option<str>` (`std/sys/host.blood:9-32`); `std.sys.Env.var(name: str) -> Option<str>`; `std.os.env(name: str) -> str needs { std.sys.Env } fails { NotFound }` (`std/os.blood:578`).
- В тестах аргументы подставляет `std.sys.Env.Test.push_arg(a: str)` под `provide { std.sys.Env.Test }` [V].
- SKILL.md: «`std.os.args()[0]`: the first argument, not the program's name».

### main и exit code

```blood
pub fn main() -> u8 needs { std.sys.Env, std.sys.Fs, std.sys.Stdio } { ... }
```

`docs/guide/effects.md:40-49`:
- `main` возвращает `()` или `u8` (статус выхода). `return 2` внутри `try` работает [V: `skeleton.blood`].
- Необработанный failure печатает `blood failure: ...` и выходит с кодом 1; native trap — 101 (`docs/guide/effects.md:49`, `docs/guide/traps.md:18`).
- `std.os.exit(1)` не использовать (требует `std.os.Libc`/FFI); возвращайте статус из `main` (SKILL.md).
- В `main` сервисы из `needs { std.sys.* }` подключаются автоматически default-слоями (`SystemFs`, `SystemEnv`, `SystemStdio`): в probe `pub fn main() -> u8 needs { std.sys.Env, std.sys.Fs, std.sys.Stdio }` без `provide` собрался и отработал [V]. В тестах и helper-функциях — только `provide`/`needs` без авто-wiring (`docs/guide/traps.md:56`).

### stdout / stderr / stdin

`std/sys/host.blood:169-230` (сервис `std.sys.Stdio`, `default std.sys.SystemStdio`):

```blood
fn read_in(mut into: std.bytes.Bytes) -> u64 fails { std.sys.IoError }   // 0 = EOF
fn write_out(bytes: [u8]) fails { std.sys.IoError }                     // str автобраузится в [u8]
fn write_err_bytes(bytes: [u8]) fails { std.sys.IoError }
fn eprintln(s: str)                                                     // + '\n' в stderr, ошибки глотает
fn is_tty(fd: i32) -> bool
fn read_in_max(mut into: std.bytes.Bytes, max_bytes: u64) -> u64 fails { std.sys.IoError }
fn write_out_no_sigpipe(bytes: [u8]) fails { std.sys.IoError }
fn write_err_bytes_no_sigpipe(bytes: [u8]) fails { std.sys.IoError }
// free:
pub fn std.sys.Stdio.read_all_bytes(cap: u64) -> std.bytes.Bytes needs { std.sys.Stdio } fails { std.sys.IoError }
```

- `std.sys.Stdio.write_out("text\n")?` [V]; `std.sys.Stdio.eprintln("...")` [V].
- `std.os.print/eprint` требуют `std.os.Libc` (FFI) — не использовать; `dbg(expr)` печатает в stderr в dev, но запрещён во внешних зависимостях и вырезается в release (`skills/blood/references/language.md:93`).
- Чтение stdin как строки: `let b = std.bytes.Bytes.new(); while std.sys.Stdio.read_in(mut b)? > 0 {}; b.to_str()?` (`skills/blood/examples/io.blood`, [S] как программа, API [V] в probe через Bytes.to_str).

### Опционально: типизированный CLI через `std/cli`

Пакет `std/cli` (namespace `cli`) в 0.0.23 [V на probe `cli_probe.blood`]:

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

Сигнатуры (`std/cli/parse.blood:20,87,175`): `cli.parse<T: cli.Command>(args: Vec<str>) -> T fails { cli.Usage }`, `cli.try_parse_env_as<T: cli.Command>(name: str, version: str) -> T needs { std.sys.Env } fails { cli.Usage }`, `cli.report(move u: cli.Usage) -> u8 needs { std.sys.Stdio }`. На probe: `--db Q:/m a.txt` → `db=[Q:/m] n=1`; неизвестный `--nope` → usage в stderr и exit 2. Также см. `skills/blood/examples/cli/main.blood`, сайт `blood-lang.org/orbit.blood.txt` [S].

---

## 3. `std.sys.Fs`

Сервис (`std/sys/fs.blood:126-333`, `pub shareable service std.sys.Fs default std.sys.SystemFs`). Все операции ниже — методы `std.sys.Fs.*`:

```blood
// Чтение/запись целиком
fn read(path: str) -> std.Vec<u8> fails { std.sys.IoError };
fn read_into(path: str, mut into: std.bytes.Bytes) fails { std.sys.IoError };   // дописывает в конец
fn read_text(path: str) -> str fails { std.sys.IoError, std.Malformed };
fn write(path: str, bytes: std.Vec<u8>) fails { std.sys.IoError };
// Каталоги/метаданные
fn list(dir: str) -> std.Vec<std.sys.DirEntry> fails { std.sys.IoError };
fn list_lossless(dir: str) -> std.os.DirListing fails { std.sys.IoError };
fn stat(path: str) -> std.sys.Stat fails { std.sys.IoError };                    // lstat: ссылка = Symlink
fn stat_fd(fd: std.os.Fd) -> std.sys.Stat fails { std.sys.IoError };
fn exists(path: str) -> bool fails { std.sys.IoError };                         // lstat; missing parent => false
fn make_dir_all(path: str) fails { std.sys.IoError };                           // mkdir -p
fn create_dir_mode(path: str, mode: u32) fails { std.sys.IoError };
fn read_link(path: str) -> str fails { std.sys.IoError };
fn resolve(path: str) -> str fails { std.sys.IoError };
// Мутации (ЕСТЬ!)
fn remove(path: str) fails { std.sys.IoError };
fn rename(from: str, to: str) fails { std.sys.IoError };                        // атомарный rename поверх to
fn remove_tree(path: str) fails { std.sys.IoError };                            // rm -r; отсутствие — не ошибка
// Дескрипторы (linear std.os.Fd)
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
// *_os(OsPath) и mmap_ro_os/mmap_ro_fd/mmap_shm_ro_fd, exchange (ENOTSUP на Windows), set_times*
```

Сервис также содержит `read_some_max`, `native_fd`, `allow_native_child_mutations` и `priv`-опции (`read_prealloc_fd`, `native_watch_token`) — полный контракт: `std/sys/fs.blood:126-333` или `blood show --docs std.sys.Fs` / `blood map --sig 'std.sys.Fs.*'` [[V] вывод CLI].

Свободные функции (там же, `std/sys/fs.blood`):

```blood
pub fn std.sys.write_text(path: str, text: str) needs { std.sys.Fs } fails { std.sys.IoError }           // :1905 — НЕ Fs.write_text!
pub fn std.sys.Fs.write_atomic(path: str, bytes: [u8]) needs { std.sys.Fs } fails { std.sys.IoError }    // :1440 — temp+rename без fsync
pub fn std.sys.Fs.write_durable(path: str, bytes: [u8], mode: std.os.SyncMode) needs { std.sys.Fs } fails { std.sys.IoError } // :1456
pub fn std.sys.Fs.lstat(path: str) -> std.sys.Stat needs { std.sys.Fs } fails { std.sys.IoError }        // :1094
pub fn std.sys.Fs.create_dir(path: str) needs { std.sys.Fs } fails { std.sys.IoError }                   // :1120
pub fn std.sys.Fs.copy_file(from: str, to: str) -> u64 needs { std.sys.Fs } fails { std.sys.IoError }    // :1901
pub fn std.sys.Fs.close_quiet(move fd: std.os.Fd) needs { std.sys.Fs }                                   // :1949 — для defer
pub fn std.sys.Fs.read_exact_at(fd: std.os.Fd, at: u64, len: u64) -> Vec<u8> needs { std.sys.Fs } fails { std.sys.IoError } // :1474
pub fn std.sys.Fs.with_lock<R>(path: str, mode: std.os.FlockMode, f: || -> R from { f } fails E) ...
pub fn std.sys.Fs.read_regular_bounded(path: str, max_bytes: u64) -> std.bytes.Bytes                     // :2061
pub fn std.sys.io(kind: std.sys.IoKind, path: str) -> std.sys.IoError
pub fn std.sys.io_of(code: i32, path: str) -> std.sys.IoError
```

Важное про запись/атомарность (`std/sys/fs.blood:133-144`, `:1440-1472`):
- `Fs.write(path, bytes)` на `SystemFs` — это **durable atomic replace**: sibling temp → `fsync` → atomic rename → sync каталога (`std.os.save_atomic`). На MemFs/SimFs пишет напрямую по контракту. **[V]**
- `std.sys.Fs.write_atomic(path, bytes)` — sibling temp (`CreateNew`/`O_EXCL`) + `write_all` + close + `rename`, **без `fsync`** (быстрее, атомарность без гарантии power-loss). **[V]** на MemFs.
- `std.sys.Fs.write_durable(path, bytes, mode)` — как `write` с явным `std.os.SyncMode`.
- `std.fs_ops.write_atomic` и `std.fs_ops.ensure_parent` требуют `std.os.Libc` (raw C → нужен `ffi: Ffi {}`) — для обычного CLI берите `std.sys.Fs.write` / `std.sys.Fs.write_atomic` (`std/fs_ops.blood:15,39`).

`DirEntry` (`std/sys/fs.blood:73-80`) — полей `is_dir` **нет**:

```blood
@derive(std.Eq, std.Show)
pub struct std.sys.DirEntry {
    name: str,
    kind: std.sys.FileKind,     // File | Dir | Symlink | Other
    hidden: bool = false,       // FILE_ATTRIBUTE_HIDDEN на Windows, false на POSIX/virtual
}
```

Проверка каталога: `e.kind is std.sys.FileKind.Dir` [V]. `list` на `SystemFs` сортирует по имени, исключает `.`, `..` и не-UTF-8 имена (`fs.blood:145-147`); для lossless имён — `list_lossless`/`OsPath`.

`Stat` (`fs.blood:43-64`): поля `kind: FileKind`, `len: u64`, `modified: std.time.Timestamp`, `inode: u64`, `inode_hi: u64`, `mode: u16`, `dev: u64`, `changed: Timestamp`, `pub nlink: u64`; `Stat.file_id(st) -> Option<FileId>`. Длина — поле `st.len` без скобок [V; `docs/guide/traps.md:54-55`].

`OpenHow` (`fs.blood:395-411`): `Read`, `ReadNonBlock`, `ReadNonBlockNoFollow`, `WriteOnly`, `WriteOnlyNoFollow`, `ReadWrite`, `ReadWriteCreate`, `ReadWriteCreateNoFollow`, `ReadCreate`, `Truncate`, `Append`, `CreateNew`, `ReadWriteNoFollow`, `ReadWriteCreateNew`, `ReadWriteCreateTrunc`.

Рекурсивный обход — в `std.fs_ops` (не в `std.sys`), `std/fs_ops.blood:44-58,167-180` **[V]**:

```blood
pub struct std.fs_ops.WalkEntry { path: str, is_dir: bool, depth: u32 }
pub struct std.fs_ops.WalkReport { entries: Vec<std.fs_ops.WalkEntry>, skipped: Vec<str> }
pub fn std.fs_ops.walk_dir(root: str) -> Vec<std.fs_ops.WalkEntry> needs { std.sys.Fs } fails { std.sys.IoError }
pub fn std.fs_ops.walk_dir_report(root: str) -> std.fs_ops.WalkReport needs { std.sys.Fs } fails { std.sys.IoError }
```

- DFS, дети в порядке имён, `root` в выдачу не входит, дети `depth = 1`, symlink — запись, не каталог (не разыменовывается); нечитаемые подкаталоги попадают в `skipped` (кроме `root`).
- Пути в `WalkEntry.path` строятся в **host-flavor**: на Windows это `\`, даже если `root` был с `/` — в probe `walk_dir("/a/b")` вернул `"/a/b\\raw.bin"` [V]. Склеивайте пути через `std.path.join_in(std.path.host_flavor(), dir, name)` (§11).
- Удобный пример: `for e in std.fs_ops.walk_dir(root)? { if e.is_dir { ... } else { std.sys.Fs.read(e.path)? ... } }`.
- `std.path.join(base, child)` — **всегда POSIX `/`** на любом хосте (`std/path/posix.blood:40-56`); `std.path.join_in(flavor, base, child)` учитывает flavor (`std/path.blood:1087`); `std.path.host_flavor() -> PathFlavor` (`.Posix`|`.Windows`, `std/path.blood:37`); также `std.path.normalize`, `std.path.relative`, `std.path.parent` (POSIX-only), `std.path.parent_in`, `std.path.file_name_in`, `std.path.OsPath.from_str` [S, кроме join_in/host_flavor — V].

---

## 4. Байты и строки

Чтение файла: `let data: Vec<u8> = std.sys.Fs.read(path)?;` [V].

`Vec<u8>` / срезы (`docs/guide/bytes.md`, `skills/blood/references/language.md:396-433`):
- `data[i]` (индекс `u64`, трапает `bounds_check`), `data[a..b]`, `data[..n]`, `data[a..]`, `data.len()`, `data.is_empty()`, `data.view_of() -> [u8]`.
- `[u8; N]` (`b"ID3\x04\x00"`, `const MAGIC: [u8; 4] = b"BLD2"`) auto-borrows в `[u8]`-параметры, заполняет `Vec<u8>`. В probe `let v: Vec<u8> = b"ID3\x04\x00"` [V].
- `for i in 0..data.len() { ... data[i] ... }`, `for b in data.view_of() { ... }` (b: u8).

Endian (`std/bytes.blood`; **[V]** загрузки/записи в probe):

```blood
// Чтение (at — байтовое смещение; без выравнивания)
std.bytes.load_u16_le(bytes: [u8], at: u64) -> u16
std.bytes.load_u16_be(bytes: [u8], at: u64) -> u16
std.bytes.load_u24_le / load_u24_be(...) -> u32
std.bytes.load_u32_le / load_u32_be(...) -> u32
std.bytes.load_u64_le / load_u64_be(...) -> u64
std.bytes.load_i16/i24/i32/i64_le|be(...) -> i16/i32/i32/i64
// Запись в std.bytes.Bytes (и те же методы у Vec<u8>):
b.push_u16_le(v) / push_u24_le / push_u32_le / push_u64_le
b.push_u16_be(v) / push_u24_be / push_u32_be / push_u64_be
b.put_u16_be(at, v) / put_u24_* / put_u32_* / put_u64_*  (at в пределах 0..len)
std.bytes.store_u16/u32/u64_{le,be}(mut b: buf<u8>, at, v)
```

`std.bytes.Bytes` — растущий буфер (`std/bytes.blood`, `docs/guide/bytes.md`) **[V, кроме отмеченного]**:

```blood
Bytes.new() -> Bytes;  Bytes.with_capacity(cap: u64) -> Bytes;  Bytes.zeroed(len: u64) -> Bytes
Bytes.from_vec(move v: Vec<u8>) -> Bytes;  b.into_vec(move b) -> Vec<u8>     // без копии
.len() -> u64; .is_empty() -> bool; .cap() -> u64; .byte(i: u64) -> u8; .view_of() -> [u8]
.view_range(from: u64, to: u64) -> [u8]; .slice_mut(from: u64, to: u64) -> [u8]
mut: .clear() .truncate(len) .resize(new_len, fill: u8) .reserve(spare) .consume(count)
mut: .push_byte(u8) .push_bytes([u8]) .push_str(str) .push_str_range(str, from, count)
mut: .push_u64(u64) .push_i64(i64)            // десятичный текст
mut: .push_u{16,24,32,64}_{le,be}(v) .put_u{16,24,32,64}_{le,be}(at, v)
mut: .push_hex(x: u64, width: u64, case: std.enc.Case)             // Case.Lower | Case.Upper [V]
mut: .push_hex_decoded(s: str) -> u64 fails { std.Malformed }      // hex-текст -> байты
.to_str() -> str fails { std.Malformed }        // валидация UTF-8, owned str
.to_str_range(from, to) -> str fails { std.Malformed }; .to_str_ascii()
.into_str(move b) -> str fails { std.Malformed } // без копии
mut: .push_scalar(cp: u32) -> u64
```

`Vec<u8>` имеет те же методы байтовой записи (`std/bytes.blood:2848-2988`: `push_byte`, `push_u16_le`, ..., `push_u32_be`, `put_*`, `push_str`, `push_u64`, `push_hex`, `to_str`, `into_str`), а также `Vec.push(x)`, `Vec.with_capacity<u8>(n)` [V: `Vec.push`; push_u16_le и т.п. — через bytes.blood; `Vec.resize_u8` есть [S]].

Байты ↔ строки (**[V]** кроме отмеченного):

```blood
std.bytes.to_str(bytes: [u8]) -> str fails { std.Malformed }          // std/bytes.blood:2252, копирует
std.text.from_utf8(bs: Vec<u8>) -> str fails { std.Malformed }        // std/text/bytes.blood:33, копирует
std.text.from_utf8_slice(bytes: [u8]) -> str fails { std.Malformed }  // std/text.blood
std.text.from_utf8_lossy(bytes: [u8]) -> str                          // bad bytes -> U+FFFD
std.bytes.validate_utf8(bytes: [u8]) fails { std.Malformed }          // std/bytes.blood:2007
std.bytes.is_valid_utf8(bytes: [u8]) -> bool                          // :2197
std.bytes.eq(a: [u8], b: [u8]) -> bool; starts_with; ends_with
std.bytes.find_byte(buf: [u8], from: u64, to: u64, needle: u8) -> u64   // std/bytes/ops.blood:576; не найдено => to
std.bytes.find(buf, from, to, needle: [u8]) -> u64                     // :924
std.bytes.rfind_byte(d, c) -> Option<u64>; rfind(d, needle) -> Option<u64>
std.bytes.each_line(src: [u8], mut out: Bytes, line: |[u8], mut Bytes| -> ())
std.bytes.next_line(src: [u8], mut at: u64) -> u64                     // срез [at..end] без LF/CR
std.bytes.filter_str(input: str, body: |[u8], mut Bytes| -> ()) -> str fails { std.Malformed }
```

`str` (`std/text.blood`, `std/text/ops.blood`, `std/text/split.blood`, `std/text/fmt.blood`; **[V]** кроме отмеченного):

```blood
s.len() -> u64          // БАЙТЫ UTF-8, не символы
s.is_empty() -> bool; s.byte(i: u64) -> u8
s.trim() -> str; .trim_start() / .trim_end(); .trim_view() -> view str
s.split(sep: str) -> Vec<str>; .splitn(sep, n) -> Vec<str>; .split_once(sep) -> std.text.Pair fails { NotFound }
s.lines() -> Vec<str>; .starts_with(str); .ends_with(str); .contains(str)
s.find(needle) -> u64 fails { NotFound }; .find_from(needle, from); .replace(from, to) -> str
s.chars() -> std.text.Chars           // for c in s.chars() { c: u32 } — скаляры Unicode [V]
s[a..b] -> view str / str             // трапает utf8_boundary, если режет символ
s.is_char_boundary(i) -> bool; s.floor_char_boundary(i) -> u64
mut: s.push(t: str); s.push_byte(u8) requires < 128; s.push_char(Char); s.push_scalar(u32)
mut: s.push_u64(u64); .push_i64(i64); .push_hex_u64(x, width); .push_hex_u64_upper(x, width)
std.text.join(Vec<str>, sep: str) -> str [V]
std.text.with_capacity(cap: u64) -> str; std.text.concat(a: str, b: str) -> str
std.text.show<T: std.Show + ?Discard>(x: T) -> str; std.text.push_u64(mut s: str, x: u64); std.text.push_i64(mut s: str, x: i64)
std.text.to_hex(bs: Vec<u8>) -> str; std.text.from_hex(s: str) -> Vec<u8> fails { Malformed }   // std/text/bytes.blood:39,45 [V]
std.text.fmt_hex_u64(x: u64, width: u64) -> str
```

Hex-кодирование дайджестов (**[V]**):

```blood
std.enc.hex_str(bs: [u8]) -> str                                  // lower, one alloc; std/enc/hex.blood:240
std.enc.hex_str_in(bs: [u8], case: std.enc.Case) -> str           // .Lower | .Upper (:227)
std.enc.hex_32(bytes: [u8; 32]) -> str                            // 32-байтный дайджест (:245)
std.enc.hex_decode_vec(s: str) -> Vec<u8> fails { std.Malformed } // (std/enc/hex.blood:413)
```

Форматирование:
- Интерполяция: `"hi $name (${u.age + 1})"` (тип обязан иметь `Show`; `$$` — литерал `$`; `"$user.name"` = переменная `user` + `.name`; `r"..."`/`r#"..."#` без экранов/интерполяции). `"${a}"` — любое выражение (`skills/blood/references/language.md:398-412`). [V]
- Отдельного `format!`/printf нет: `std.text.show(x)`, `std.text.push_u64`, `std.text.push_f64(s, x, decimals)`, `push_i64`, `push_quoted(s, x)`.

Числа и преобразования:
- Нет `as`. Методы на всех числовых типах (`std/num.blood`, `std/text/bytes.blood`): `x.to_u8()`, `to_u16()`, `to_u32()`, `to_u64()`, `to_i8()`…`to_i64()`, `to_f32()`, `to_f64()`. Целочисленные `to_*` **не трапают**: сужение срезает старшие биты, расширение по знаковости источника; `(-4i64).to_u64() == 18446744073709551612` (`skills/blood/references/language.md:446-460`, `docs/guide/traps.md:20`). Для границ: `std.num.clamp(x, 0, 255).to_u8()`, `std.num.min/max<T: Ord>`, `std.num.parse_u64(str) -> u64 fails { std.Malformed, std.Overflow }`, `parse_i64`, `parse_f64(str) -> f64 fails { Malformed }`, `parse_u64_radix(s, radix) requires 2<=radix<=36` (`std/parse.blood:329,458,617`, `std/float.blood:694`). [V: parse_u64, to_u16, to_u8]
- Арифметика `+ - *` и сдвиги проверяются на переполнение в dev и release; `@overflow(wrap)` на функции/блоке включает wrapping; `checked_add`/`wrapping_add` (`skills/blood/references/language.md:435-444`, `skills/blood/examples/ints.blood`).
- Логика `&&`/`||`, `%` — знак левого операнда, `>>` арифметический для signed.

---

## 5. Хэши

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

**MD5 в `std.hash` НЕТ.** Но он **есть в `std.crypto`** (`std/crypto/md5.blood:16,126,155`, RFC 1321, pure Blood, zero alloc, пометка «EARLY PRE-ALPHA and UNAUDITED»):

```blood
pub const std.crypto.MD5_LEN: u64 = 16
pub fn std.crypto.md5(data: [u8]) -> [u8; 16]
pub fn std.crypto.md5_into(data: [u8], mut out: [u8]) requires out.len == MD5_LEN
```

- **[V]** `std.enc.hex_str(std.crypto.md5("abc")) == "900150983cd24fb0d6963f7d28e17f72"` — проверено в probe, без `deps`/`ffi`/`caps`.
- Для синтетического `MusicBrainz Album Id` (`AGENTS.md` репо музыки: `md5(artist.lower() + "---" + album.lower())`): `let h = std.crypto.md5("$a---$b"); std.enc.hex_str(h)` — готовый 32-символьный hex. **[V]** для примитивов; саму формулу собирать через `std.text.lower`/`ascii_lower_str` + интерполяцию [S].
- SHA-2 тоже в `std.crypto` (`std/crypto/sha256.blood:173,195`): `std.crypto.sha256(data: [u8]) -> [u8; 32]`, `sha256_into(data, mut out: [u8]) requires out.len == 32`, потоковый `Sha256.new()/update/finish/wipe`; ещё есть `sha1`, `sha512`, `hmac`, `blake2b/s`, `sha3`, `siphash` в `std/crypto/`. **[V]** sha256("abc").
- BLAKE3: `std.enc.hex_str(std.hash.blake3("abc")) == "6437b3ac38465133ffb63b75273a8db548c558465d79db03fd359c6cd5bd9d85"` [V].

---

## 6. JSON

Определения: `std/json.blood` (`Attrs:198`, `trait std.Json:257`, `Bad`, `encode:1144`, `decode_bytes:1210`, `decode:1219`), `std/json/emit.blood` (`PrettyOptions:909`, `encode_pretty_into:1288`, `encode_pretty_with:1316`, `encode_pretty:1338`), `std/json/cursor.blood`, `std/json/dom.blood`.

```blood
@derive(std.Json)
pub struct Rec {
    pub name: str,
    @std.Json(rename: "n")
    pub count: u64,
    @std.Json(omit_empty: true)
    pub note: Option<str>,
}

std.json.encode<T: std.Json>(x: T) -> str                                  // компактно, без fails
std.json.decode<T: std.Json>(text: str) -> T fails { std.json.Bad }
std.json.decode_bytes<T: std.Json>(bytes: [u8]) -> T fails { std.json.Bad }
std.json.encode_pretty<T: std.Json>(x: T) -> str                           // indent=2
std.json.encode_pretty_with<T: std.Json>(x: T, options: std.json.PrettyOptions) -> str
std.json.encode_pretty_into<T: std.Json>(x: T, options: std.json.PrettyOptions, mut out: std.bytes.Bytes)
std.json.format_pretty(raw: str) -> str fails { std.json.Bad }
// PrettyOptions { pub indent: u64 = 2, pub max_output: u64 = 0, pub escape_non_ascii: bool = false }
```

Атрибуты `@std.Json(...)` (`std/json.blood:198-215`, поля `Attrs`): `omit_empty: bool` (пропустить пустое: `Option.None`, `""`, пустые `Vec`/`Map<str,T>`), `rename: str` (wire-имя поля/варианта), `alias: str`, `rename_all: str` (`snake_case`, `camelCase`, `kebab-case`, `lowercase`, `UPPERCASE`, `PascalCase`, `SCREAMING_SNAKE_CASE`), `rename_all_fields`, `default: bool` (через `std.Default`), `flatten: bool`, `raw: bool` (поле-`str` с сырым JSON-значением), `transparent: bool` (одно-полевой struct без обёртки), `tag: str` (внутренний тег enum: `@std.Json(tag: "type")`), `deny_unknown_fields: bool`.

Правила derive (`std/json.blood:225-256`):
- Отсутствующее поле получает объявленный default; `Option<..>` без default → `.None`; иначе ошибка `std.json.Bad` (`expected`, `found`, `field`, `at`).
- Неизвестные ключи пропускаются (если нет `deny_unknown_fields`); неверный тип — ошибка даже при default; дубль поля — ошибка; поле типа `()` не пишется и не требуется.
- Struct → JSON-объект; enum-вариант → `{"Variant":{..}}` / `"Variant"`; позиционные поля → ключи `"0"`,`"1"`.

Ошибка: `std.json.Bad { pub at: u64, pub field: Option<str>, pub expected: str, pub found: std.json.Token }`; методы `b.format()`, `b.format_in(src)`, `b.location(src)` (`std/json.blood:84-160`).

Полный рабочий пример (сайт `https://blood-lang.org/derive-json.blood.txt` + проверено в probe [V]):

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

В probe также проверено [V]: `std.json.decode<Rec>(...)`, `std.json.encode_pretty(rep)` даёт многострочный вывод (`{\n  "ok": true,\n  "scanned": 17,\n  "errors": []\n}`), исключение `std.json.Bad` ловится `catch { std.json.Bad { .. } => ... }`.

Чтение без типа:
- `std.json.Cursor` (zero-alloc, строгий RFC 8259, first-key-wins) (`std/json/cursor.blood:59,550,795,907`): `Cursor.new(src: [u8]) -> Cursor`, `c.field(key: str) -> Cursor fails { std.json.Bad }`, `c.as_u64() -> u64 fails Bad`, `as_str()/as_str_raw()/as_bool()/as_null()`, `next_elem()`, `next_doc()`, `skip_value()`, `at_end()`, `c.decode<T>() -> T fails Bad`.
- `std.json.Value` (`std/json/dom.blood:126`): `decode<Value>(...)`, `Value.parse`, `Value.get/v.at` (клонируют) / `get_view`/`at_view` (`traps.md:149`).
- `std.json.Cursor.new(bytes)` + `.field(k)?` — рекомендованный способ из `skills/blood/references/language.md:102` [S, методы по исходнику].

Вывод отчёта: `std.sys.Stdio.write_out("${std.json.encode_pretty(report)}\n")?` [V, `skeleton.blood`]. При печати компактного JSON из `encode()` не забывайте `\n`; `write_out` сам не добавляет перевод строки.

---

## 7. Effects / ошибки

Сигнатура (`docs/guide/effects.md:3-8`, `skills/blood/references/language.md:44,224-239`):

```blood
fn f(path: str) -> str needs { std.sys.Fs } fails { std.sys.IoError } { ... }
// порядок: -> T, затем needs { ... }, затем fails { ... }
```

- `needs { S }` — сервисы/бандлы, которые использует тело (не слой и не значение; иначе `effect_kind_mismatch`). `fails { E }` — типы ошибок (struct/enum, удовлетворяющие `Discard`; иначе `invalid_error_type`). `fail` типа, не названного в `fails`, — `undeclared_failure`; необработанный `?` — `unhandled_failure`.
- `?` — проброс ошибки (на `Result<T,E>` возвращает `.Err(e)`, если функция возвращает `Result`; иначе поднимает в `fails`/`try`/тест). `??` — значение по умолчанию для любого failure или `.None` (правоассоциативно). `try f()` / `try { ... }` без `catch` превращает один тип ошибки в `Result<T,E>` (`docs/guide/effects.md:26-50`).
- В `main` `needs { std.sys.* }` автоматически подключается default-слоями [V]. Явно: `provide { std.sys.Host } { ... }` (бандл из 13 сервисов, `std/sys/host.blood:1136`) или узко `provide { std.sys.SystemFs, std.sys.SystemEnv, std.sys.SystemStdio } { ... }` (как в `orbit.blood.txt` [S]); в тестах — `provide { std.sys.MemFs } { ... }` и т.п.
- `main`: `try { ...; 0 } catch { ... }`. **Catch обязан покрывать все типы ошибок тела** [V: `read_text` требует и `IoError`, и `Malformed`]. Последний `e => ...` ловит остаток; если остался один тип ошибки — `"$e"` работает (через `Show`), если несколько — `e` можно только переподнять (`fail e`), пишите отдельную ветку на тип (`docs/guide/effects.md:46-50`, [V: ошибка компилятора «a catch-all arm that covers several error types can only ignore the error or raise it again»]).
- `std.sys.IoError` (`std/sys.blood:222-234`): поля `kind: std.sys.IoKind`, `path: str`; `Show` печатает `"path: message"` (если `path` непустой). `std.sys.IoKind` (`:172-193`): `NotFound`, `Denied`, `Exists`, `NotDir`, `IsDir`, `Invalid`, `Other { code: i32 }`, `NotEmpty`, `TimedOut`, `BrokenPipe`, `UnexpectedEof`, `WouldBlock`, `NotPermitted`; `kind.message() -> str` (`:195`). Конструкторы: `std.sys.io(kind, path)`, `std.sys.io_of(code, path)` (`std/sys.blood:477,484`).

Пример (проверено в probe [V], сообщения совпали буквально):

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
    e => "io: $e"          // остался один тип ошибки (IoError)
}
// shown == "io: /missing: No such file or directory"
```

`defer` / `errdefer` (`docs/guide/effects.md:52-64`, `skills/blood/examples/defer.blood`):
- `defer action` выполняется LIFO на normal fallthrough, `return`, `?`, `fail`, `break`, `continue`; **traps пропускают defer**. `errdefer action` / `errdefer { ... }` — только при ошибке и не может падать. Прыжок из defer (в т.ч. `?`) — `jump_out_of_defer`.
- `defer std.sys.Fs.close_quiet(move fd)` — идиома закрытия `std.os.Fd` (`skills/blood/examples/defer.blood`, `docs/guide/effects.md:55-59`).
- Линейные значения: `linear struct` обязан быть потреблён ровно один раз (`linear_not_consumed`).

---

## 8. Тесты

Синтаксис (`docs/guide/testing.md:5-20`, проверено [V]):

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

- `assert expr` — встроенная проверка в тесте; при провале печатает конкретные значения (`"/a/b\\raw.bin" != ...`) и останавливает тест сразу, **не выполняя defer** (`std/asserts.blood:11-17`, [V]).
- Атрибуты: `@tag("slow")`, `@skip("why")`, `@timeout(ms: 500)`, `@target(os: "windows")` (`linux`, `macos`, `windows`, `wasm`).
- `(seed: u64)` — прогон seed 0..7; `(seed: u64, mut t: std.Tape)` — вход из `std.Tape`, только VM, при падении `assert` печатает `--replay TOKEN` и шринкает (`docs/guide/testing.md:13-15`; [V]: `cases=8`, на `--engine native` отказ `tape, search and trace require VM execution`).
- `std.Tape` (`std/tape.blood:156,294,310,376`, `std/draw.blood:150-173`): `pick(n) requires n >= 1`, `draw<T: std.Draw>() -> T`, `bool()`, `uint_span(lo, hi) requires lo <= hi`, `int_span(lo, hi)`, `bytes(max) -> Vec<u8>`, `ascii(max) -> str`, `utf8(max) -> str`, `vec<T>(max, elem)`, `assume(cond)`, `reject()`.
- `verify.property(seed: 494, trials: 200) { mut t => ... }` — из `docs/guide/testing.md:51-62` и `pkg/verify/pbt.blood:70` (`TrialOptions`, `verify.check`); требует `test_deps: [Dep { name: "verify", source: .Blood }]` и `t.uint_span/draw`; **[S], в probe не запускалось** (пример для `zigzag` — `docs/guide/examples.blood:102-107`).

### Слои и фикстуры

- **`provide { std.sys.MemFs }`** — `std.sys.Fs` в памяти (`std/test/memfs.blood:133`). Каждый `provide` — свежее состояние; относительные пути от `.`, абсолютные от `/`; поддерживает `open`/`read_at`/`read_some`/`stat_fd`/`size`/`close`, `rename`/`remove`/`write_atomic` [V]. Пример (`skills/blood/examples/memfs.blood`):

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

- **`std.r#test.MemFs.new()`** (owned, без слоя; `std/test/memfs.blood:8-78`) — в исходнике namespace `std.r#test`; компилятор принимает и `std.test.MemFs`, и `std.r#test.MemFs` (оба варианта прошли `blood check` + `blood test` в probe) [V]:
  `m: MemFs`; `m.write(path, bytes: Vec<u8>) fails IoError`, `m.read(path) -> Vec<u8>`, `m.read_text(path) -> str fails {IoError, Malformed}`, `m.list(dir) -> Vec<DirEntry>`, `m.stat(path) -> Stat`, `m.exists(path) -> bool`, `m.make_dir_all(path)`, `m.remove(path)`, `m.rename(from, to)`, `m.exchange`, `m.create_dir`, `m.remove_tree(path)`, `m.read_link`, `m.resolve` — все `mut fs` и `fails { std.sys.IoError }` [V: new/write/read_text/list/remove_tree/exists].

- **`std.sys.SimFs` + `std.sim.SimDisk` + инъекция ошибок** (`std/sim/fs.blood:16-27,2584-2620,2792`):
  `std.sys.SimFs` — слой `std.sys.Fs`, требует `std.sim.Disk`; `std.sim.SimDisk` — слой `std.sim.Disk` (свежий `SimFs` под mutex на каждый `provide`; crash переживает пересоздание `std.sys.SimFs`). `SimFs` моделирует live/durable состояние: `sync` файла фиксирует байты, `sync` каталога — имена, `crash(seed)` откатывает к durable.
  Точный синтаксис, проверенный в probe [V]:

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

  `std.sim.SimFsFaults` (`std/sim/fs.blood:16-27`): `eio_at: u64` (`eio_at`-й write/sync/truncate падает `EIO`, `0` — никогда), `space: u64` (`ENOSPC` при росте больше `space`, `0` — без лимита), `eintr_mask: u64 = 0`, `read_eio_at`, `meta_eio_at`, `short_write_at`, `drop_dirty_on_sync_eio`, `ordered_volatile`, `subsector_tear`. `std.sim.Disk` (`:2584-2591`): `run(op: SimOp) -> SimOut fails IoError`, `crash(seed: u64)`, `crash_from(mut t: std.Tape)`, `faults(f: SimFsFaults)`, `faults_from(mut t, max_eio_op, max_space)`. Для краш-тестов: наполнить/записать под `provide { std.sys.SimFs }`, затем `std.sim.Disk.crash(seed)` вне блока и перечитать под новым `provide { std.sys.SimFs }` (`std/sim/fs_tests.blood:21-35`) [S по тесту; faults — V].

- **`Stdio.Capture`** (`std/test/layers.blood:271-364`): `provide { std.sys.Stdio.Capture }` + `std.sys.Stdio.Capture.feed_text("...")`, `stdout_text()? -> str fails Malformed`, `stderr_text()?`, `stdin_left() -> u64`, `clear_stdout()` [V — в probe через `Env.Test`+`MemFs`; `Capture` по `examples/io.blood`/`top3.blood` и исходнику].
- **`Env.Test`** (`layers.blood:570-645`): `provide { std.sys.Env.Test }` + `set(name, value)`, `unset(name)`, `push_arg(a: str)`, `push_arg_bytes([u8])`, `clear_args()`, `set_hostname(h)`, `var_count()` [V: args()].
- **`Clock.Fixed` / `Clock.Test`** (`layers.blood:732,765`): `provide { std.sys.Clock.Fixed }` (`now() == 0`); `Clock.Test` + `advance(Duration)`, `reading()`, `reset()` (`examples/memfs.blood`) [S].
- **`std.sys.Fs.Empty`** (`std/test.blood:6`): пустой read-only `Fs` (только `/` и `.`); **`Stdio.Null/BrokenPipe/Full`**, `Random.Fixed` (`docs/guide/testing.md:28-30`) [S].
- **`std.r#test.TempDir`** (linear, реальная ФС; `std/test/temp_dir.blood:164-289`): `TempDir.new()`, `TempDir.with_prefix(prefix)`, `TempDir.new_in(base, prefix)` — `needs { std.sys.Env, std.sys.Fs } fails { std.sys.IoError }`; `t.path() -> str`, `t.join(rel) -> str fails IoError`, `close(move t) needs { std.sys.Fs } fails IoError`, `close_quiet(move t) needs { std.sys.Fs }`, `keep(move t) -> str`; `with_temp_dir(prefix, body) -> T needs { std.sys.Env, std.sys.Fs } fails { std.sys.IoError, E }`. Идиома: `let t = std.r#test.TempDir.with_prefix("t")?; defer std.r#test.TempDir.close_quiet(move t)` (`skills/blood/references/language.md:101`) [S].
- Хелперы (`std/asserts.blood:49,103,112,123`): `std.r#test.assert_eq(label, got, want)` (T: Eq), `assert_eq_str(label, got, want)`, `assert_msg(ok, label)`, `fail_msg(label)`, `expect(got, content)`. В `test`-блоке `std.r#test.assert_eq("numbers", 1u64 + 1, 2)` работает без явного `provide` [V]; `assert_eq` с нетипизированным `1 + 1` даёт `untyped_literal` [V].

Маршрутизация движков [V]:
- `blood test` (без `--engine`) автоматически гоняет Tape-тесты в VM, остальные native.
- `--engine vm` отказывает тестам с host-эффектами (`std.sys.MemFs`, `Env.Test`, `SimDisk`): `host effects require native execution`.
- `--engine native` отказывает Tape-тестам: `tape, search and trace require VM execution`. Native требует Clang (см. §12).

---

## 9. Refinement types

`docs/guide/language.md:21`, `skills/blood/references/language.md:176-186`, `blood-lang.org/refinements.blood.txt`; проверено [V] в `probe_tests.blood`:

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

- `type Name = Base where cond` (`cond` использует `self`, булев, чистый и тотальный).
- `Name(v)` — конструктор, **трапает** при нарушении; `Name.check(v) -> Option<Name>` — безопасная проверка.
- Над unsigned базой чекер доказывает правило для литерала или значения, суженного guard'ом по пути (`if n <= 100 { ... }`), иначе `type_mismatch` с подсказкой (`Percent(n)` / `Percent.check(n)`). В `match` по `Month` литеральные паттерны 1..12 покрывают тип экзотически без `_` (range-паттернов нет) [V].
- Ограничения: `where`/`requires`/`ensures` не могут вызывать рекурсию/замыкания/падающие/мутирующие функции и циклы кроме `for x in xs` / `for i in a..b` — иначе `totality_violation`; заведомо ложный unsigned-диапазон — `contract_violation_static` (`skills/blood/references/errors.md:49-50`). `requires cond`, `ensures { r => cond }` — runtime-контракты только на свободных функциях (не на trait/impl/service/layer/intrinsic); провал — trap `requires_violation`/`ensures_violation` (`skills/blood/references/language.md:180-186`, `docs/guide/traps.md:71-74`).
- Бонус из `refinements.blood.txt`: `Option<Month>` для `u8`-базы занимает 1 байт против 2 у `Option<u8>` (niche-оптимизация) [S].

---

## 10. Полезные паттерны (всё проверено в probe, если не помечено)

```blood
// Vec / Map / Option / Result
let xs: Vec<u64> = [3, 1, 2]
xs.sort()                                   // T: Ord [V]
assert xs[0] == 1 && xs.get_cloned(0) == .Some(1)
assert (xs.get(9) ?? 99) == 99              // Vec.get -> T fails { NotFound }, клонирует
assert xs.get_view(2) is .Some(v) && v == 3 // Option<view T>, без клона
let rows = Vec.with_capacity<ScoreRow>(4)   // [V] через idioms.blood/check-examples
rows.sort_by { a, b => b.score.cmp(a.score) } // [S: skills/blood/examples/idioms.blood]
for x in xs { }            // borrow; for x in mut xs { } — менять; for x in move xs { } — consume
let m = Map.new()
m.insert("a", 1u64)
assert m.lookup("a") == .Some(1) && m.contains("b") == false
assert m.get("a") ?? 0 == 1                 // get клонирует V: Clone и fails NotFound
// m.get_view("a") -> Option<view V>; m.keys_view() -> [K]; m.for_each { k, v => ... }

// Циклы и паттерны
for i in 0..xs.len() { }
while k < 3 { k += 1 }
let opt: Option<u64> = .None
let .Some(val) = opt else { return }        // else обязан расходиться (return/break/continue/fail)
if opt is .Some(v) { } else { }
let pair: Option<(u64, u64)> = .Some((1, 2))
match pair { .Some(p) => p.0 + p.1, .None => 0 }
match s { .Circle(r) if r > 10 => "big", .Rect { w, h } if w == h => "sq", _ => "other" }
for i in 0..n { } else { }                  // for ... else — если не было break
// `loop (i: u64 = 0, acc: u64 = 0) { if ... { break acc }; continue(i + 1, ...) }`

// Option / Result
let v = o ?? 0
let r: Result<u64, NotFound> = .Ok(1)
if r.is_ok() { } ; let x = r.ok() ?? 0
// ? на Option работает в функции, возвращающей Option; ?? — для Option и любых failures

// Билдеры строк/байт
let s = ""
s.push("hello ")
s.push_u64(42)
s.push_hex_u64(0x1a, 4)                     // "001a" [S: fmt ops]
let b = std.bytes.Bytes.with_capacity(64)
b.push_str("ID3"); b.push_byte(4); b.push_u16_be(7); b.push_hex(0xdead, 4, std.enc.Case.Upper)
let out: Vec<u8> = b.into_vec()             // move
let back: std.bytes.Bytes = std.bytes.Bytes.from_vec(move out)
// или Vec<u8> напрямую:
let vb: Vec<u8> = []
vb.push_byte(1); vb.push_u32_be(2); vb.push_str("x")

// Файл через дескриптор (streaming)
let fd = std.sys.Fs.open(path, std.sys.OpenHow.Truncate)?   // std.sys.OpenHow.Append/Read/...
defer std.sys.Fs.close_quiet(move fd)
std.sys.Fs.write_all(fd, "line\n")?

// defer / errdefer
fn deferred_log(mut log: Vec<u64>, should_fail: bool) fails { std.NotFound } {
    defer log.push(1)
    defer log.push(2)            // выполнится раньше первого defer
    errdefer log.push(3)         // только при fail/? ниже
    if should_fail { fail std.NotFound {} }
}
// [V по skills/blood/examples/defer.blood, файл проверяется check-examples]
```

- `let` уже мутабельная; `let mut` запрещён (`skills/blood/references/language.md:88`).
- Параметры по умолчанию — read-borrow; `mut` / `move` — на параметре и на вызове: `fn bump(mut n: u64)`, `bump(mut n)`; у dot-вызова `mut` получателя автоматический (`v.push(x)`).
- `str` не конкатенируется через `+`: `s.push(t)`, `std.text.concat(a, b)`, интерполяция. Нет `String`/`Substring` (`docs/guide/traps.md:45`).
- `if let` в форме `let PAT = expr else { ... }`; `is` связывает payload для true-ветки (`if x is .Some(v) && v > 0`); `is` связывает крепче `??` — пишите `(a ?? .None) is .Some(_)`.
- `for x in map.entries()` клонирует; для чтения без клона — `keys_view()`/`get_view`; `for_each` (`skills/blood/examples/io.blood`, `docs/guide/traps.md:117-143`).
- `Vec.remove(i)`/`swap_remove(i)`/`pop()`/`insert(i, x)`/`set(i, x)`/`retain(pred)`/`truncate(n)` — `std/vec.blood`; `Vec.replace(mut v, i, move x)`, `Vec.take(mut v, i)` — для owned/линейных.
- `std.Vec.slice` клонирует; срез без аллокации — `v.view_of()[a..b]` или `v.slice_mut(a, b)` (`docs/guide/traps.md:28-37`).

---

## 11. Грабли компилятора

Из `skills/blood/references/errors.md`, `traps.md`, `docs/guide/traps.md` + **[V] замечено на probe**:

| Грабля | Что происходит | Как писать |
|---|---|---|
| `let mut x = ...` | `OldSyntax` (parse) | `let x = ...` — `let` уже мутабельна |
| Нет `as` | `old_syntax`/`unbound` | `x.to_u64()`, `x.to_u8()`; целочисленные `to_*` не трапают — клампите заранее |
| `needs`/`fails` перед `->` | `syntax_error` | `fn f() -> T needs { S } fails { E }` |
| Bare `fn` | сегодня публична; линт ругается `unwired_export` | пишите `pub`/`priv` явно; `priv fn Type.m` виден только в своём файле |
| `@derive(Copy)` со `str`/`Vec`/`buf` | **[V]** `invalid_copy: field ... holds text, which never copies` | убрать `Copy`; копирование — `.clone()` |
| `Fs.write_text(...)` | **[V]** `dot_call: no method write_text on std.sys.Fs` | свободная `std.sys.write_text(path, text)` |
| Непокрытые ошибки в `catch` | **[V]** `non_exhaustive_match` / `unhandled_failure`: `read_text` даёт `IoError` + `Malformed` | ветка на каждый тип (или `_ => ?`) |
| `catch { e => "..." }` при нескольких типах | **[V]** `type_mismatch` | отдельные ветки на типы; `e => ...` только если остался один тип |
| Entry не `main` | **[V]** `[solve] unsupported generics (hello:hello.args_main)` | программа = `pub fn main()` в namespace; несколько программ — в разных namespace/файлах |
| `let x = 1 + 1` в `assert_eq` | **[V]** `untyped_literal` | аннотировать/суффикс: `1u64 + 1`, `let n: u64 = 1` |
| `std.path.join` на Windows | **[V]** всегда `/`, а `walk_dir` даёт `\` | `std.path.join_in(std.path.host_flavor(), dir, name)` или `std.path.OsPath` |
| `st.len()` у `Stat` | `dot_call`/нет метода | `st.len` — поле; у `str`/`Vec`/`Map`/срезов — `.len()` (`docs/guide/traps.md:54-55`) |
| `exists(path)` как bool | `unhandled_failure` | `exists` тоже `fails { IoError }` → `exists(p)?` / `?? false` |
| Индексация `v[i]`, срезы `s[a..b]` | trap `bounds_check` / `utf8_boundary` | `v.get_view(i)`, `v.get(i)?`, `is_char_boundary`; текст снаружи — через `Bytes` + `to_str()?` |
| Арифметика `+ - *` | trap `integer_overflow` даже в release | `checked_*`/`wrapping_*`/`saturating_*`, `@overflow(wrap)` локально |
| `.clone()` у `Bytes.to_str()` / аргумента-заимствования | линт `needless_clone` [V]; лишняя аллокация | `to_str()` уже owned; параметры по умолчанию borrow — `v.clone()` не нужен |
| `Vec.get(i)?` когда отсутствие нормально | клон + `NotFound` | `get_view(i)` → `Option<view T>`, `??` |
| `match` по `Option`/enum с owned payload | копирует/не даёт move | `match move x { ... }` (`skills/blood/references/traps.md:179-184`) |
| `for x in vec` и мутация `vec` в теле/`defer` | `aliased_loop_source` | индексный цикл `for i in 0..v.len()` или `while (try v.pop()).ok() is .Some(x)` |
| Замыкания в `if`/`while`/`for`/`match` заголовках | `syntax_error` | `if (xs.any { x => x > 0 }) { ... }` или `if xs.any({ x => x > 0 })` |
| Stored closure с захватом | `second_class_closure`/`unsupported:closure` | `T -> R` только inline-параметр; stored — `fn(T) -> R` без захвата, `needs`, `fails` |
| Путь `std.test.*` vs `std.r#test.*` | оба варианта компилируются [V]; в исходниках/доках пишут `std.r#test.*`, диагностика печатает `std.test.*` | `std.sys.MemFs` (слой) или `std.r#test.MemFs` / `std.test.MemFs` (owned); хелперы `assert_eq`, `fail_msg` — `std.r#test.*` |
| `std.sys.MemFs`/`SimDisk` в `--engine vm` | **[V]** `host effects require native execution` | native-движок (нужен Clang) |
| `std.Tape` в `--engine native` | **[V]** `tape, search and trace require VM execution` | `--engine vm` или дефолтный авто-выбор |
| `?` в тесте | ok, без `fails`-строки; ошибка = провал теста [V] | helper-функции без `fails` не могут `?` |
| `/* */` | `syntax_error` | только `//` и `///` |
| `Map`/`Set`/`OrderedMap` | не seeded (HashDoS) | `std.SecureMap<K,V>` для недоверенных ключей (`docs/guide/traps.md:24,117-121`) |
| `dbg(expr)` | stderr в dev, вырезается в release, запрещён во внешних зависимостях (`dbg_in_external`) | для вывода CLI — `Stdio.write_out/eprintln` |
| `s.push_byte(b)` > 127 | `requires_violation` | `push_scalar(cp: u32)` или `Bytes.push_byte` для сырых байт |
| `println`/`print`/`format!` | их нет | интерполяция `"${...}"`, `std.text.show`, `Stdio.*` |
| `std.os.print/eprint` | требуют `std.os.Libc` → `ffi: Ffi {}` | `std.sys.Stdio` |
| `?` внутри `defer`/прыжок из defer | `jump_out_of_defer` | обработать ошибку внутри defer |
| `@derive(Clone)` / `impl std.Clone` | `derive_attr`/`unsupported_type` | `.clone()` встроен, не деривится |

Прочее: одна инструкция на строку (`;` не нужен); пустой блок `{}`; `region`/`recur` — зарезервированные ключевые слова (идентификаторы — `r#region`); `std.dbg`/`dbg` в внешних зависимостях запрещён; `assert` вне теста — trap (`assertion_failed`); `main` может объявить `fails`, тогда необработанный failure печатает `blood failure: ...` и exit 1 (`skills/blood/references/language.md:509-511`, `skills/blood/references/traps.md`).

---

## 12. Сборка, линт, Windows

**[V]** Проверено на этой машине (Windows 10/11 x64, `blood.exe` 0.0.23):

```powershell
$b = 'Q:\music\library-guard\.tooling\blood\bin\blood.exe'
& $b --version                       # blood 0.0.23 (#5451f8f8, store vintage #ce5d0f30)
& $b check                           # ok: check   (Clang не нужен)
& $b lint                            # advice-предупреждения, exit 0; --fix/--dead доступны
& $b test                            # авто-выбор движков; 14 passed
& $b test --engine native            # host-тесты (MemFs/SimFs/Env.Test/...)
& $b test --engine vm -k property    # Tape-тесты
& $b build hello.main -o .\hello.exe # ok: built hello.main -> .\hello.exe
& $b run tool2.main -- alpha "b c"   # alpha, b c; exit code из main
& $b run -- ARGS                     # берёт entry из package.blood
```

Особенности Windows (`docs/windows-bootstrap.md`, `skills/blood/SKILL.md`):
- Статус: Windows x86-64 experimental в 0.x; компилятор и std нативные, без MinGW/POSIX-прослойки.
- Для **native** (`blood test` host-тестов, `blood run`, `blood build`) нужны **Clang 16+** (`clang.exe`), `lld-link.exe` и MSVC C++ Build Tools + Windows SDK на `PATH` (или `BLOOD_CC=C:\...\clang.exe`). В этой сессии помогло:
  `$env:BLOOD_CC='Q:\music\library-guard\.tooling\llvm-21.1.8\bin\clang.exe'` и `$env:PATH='Q:\music\library-guard\.tooling\llvm-21.1.8\bin;' + $env:PATH`.
  Без Clang `blood test` падает с `could not start clang.exe; ... Blood requires Clang 16+ ... set BLOOD_CC`; `blood test --engine vm` может запускать только чистые/VM-тесты (без host-эффектов и сборки C).
- `blood check` работает без Clang и без `ffi: Ffi {}` для `std.sys.*`.
- Запуск вне проекта (`package.blood`/`workspace.blood`): `no Blood workspace or package found ... pass --db DIR` (exit 2); `blood check --json` → `{ ok, diagnostics }` (`skills/blood/references/errors.md:5-16`).
- `blood test` без совпадений (`-k ...`) → exit 2; `blood test` не меняет исходники (кроме `--update`); `check`/`test`/`build` сохраняют файлы байт-в-байт (SKILL.md).
- Вызовы без `--engine`: Tape → VM, host-effect → native (проверено mixed-прогоном 14/14).
- **Проверено [V]:** из папки проекта работают `blood guide std|testing|packages`, `blood map --sig 'std.sys.Fs.*'` (печатает сигнатуры `std/sys/fs.blood`), `blood show --docs std.sys.Fs.write_atomic` (сигнатура + doc); вне проекта (`Q:\music`) те же команды падают с `no Blood workspace or package found ... pass --db DIR`.

---

## 13. Минимальный каркас CLI, проверенный целиком (`skeleton.blood`)

**[V]** Собран `blood build skel.main -o .\skel.exe`, прогнаны три сценария (без аргументов → usage в stderr, exit 2; каталог → pretty JSON в stdout, exit 0; несуществующий каталог → `io: <path>: No such file or directory`, exit 1).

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

Тот же пакет с манифестом `Package { name: "hello", version: "0.1.0", entry: "hello.main" }` и тестами в `*_tests.blood` — рабочий минимум для MVP.

---

### Что осталось непроверенным запуском ([S] в тексте)

- `verify.property(...)` из `pkg/verify` (нет `test_deps` в probe) — синтаксис из `docs/guide/testing.md:51-62`, `pkg/verify/pbt.blood:70`, `docs/guide/examples.blood:102-107`.
- `std.r#test.TempDir` и `with_temp_dir` — сигнатуры из `std/test/temp_dir.blood`, запуском не проверялись.
- `std.sys.Stdio.Capture`/`Clock.Test`/`Fs.Empty` — по исходнику `std/test/layers.blood` и примерам репо; в probe запускались `MemFs`, `Env.Test`, `SimFs/SimDisk`, `Stdio.write_out/eprintln`.
- `blood new --lib` / `--workspace`, `blood pkg add`, `blood toolchain`, `blood show/map` — по `blood guide packages`/`SKILL.md`, не запускались; `blood check/test/lint/build/run/new/guide` — запускались.
- `[S]`-помеченные сигнатуры `std.json.Cursor`/`Value`, `std.fs_ops.TempFile`, `std.path`-хелперы — прочитаны в исходниках, отдельные вызовы не компилировались (кроме перечисленных как [V]).
