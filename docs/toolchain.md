# Blood 0.0.23 — рабочая установка тулчейна на этой машине (Windows x86_64)

Статус: **работает**. Проверено 27.12.2026 в чистых процессах `powershell.exe -NoProfile`:
`blood --version`, `blood new hello`, `blood check`, `blood test`, `blood build hello.main -o hello.exe`,
запуск `hello.exe` — все exit code 0.
Всё установлено локально в `Q:\music\library-guard\.tooling\`, без администратора, без правок системного/пользовательского PATH и реестра.

---

## 1. Откуда скачано (URL, версия, SHA-256)

### LLVM / Clang 21.1.8 (x86_64-pc-windows-msvc)

- Версия выбрана не случайно: CI Blood v0.0.23 (`.github/workflows/windows.yml`, `LLVM_VERSION: "21.1.8"`)
  пиннит именно этот архив.
- Release: https://github.com/llvm/llvm-project/releases/tag/llvmorg-21.1.8
- URL: https://github.com/llvm/llvm-project/releases/download/llvmorg-21.1.8/clang%2Bllvm-21.1.8-x86_64-pc-windows-msvc.tar.xz
- Файл: `Q:\music\library-guard\.tooling\downloads\clang+llvm-21.1.8-x86_64-pc-windows-msvc.tar.xz`
  - размер: `942572476` байт
  - SHA-256 (посчитан локально): `749d22f565fcd5718dbed06512572d0e5353b502c03fe1f7f17ee8b8aca21a47`
  - оговорка: LLVM публикует для архива только GPG-подпись (`.sig`), контрольная сумма SHA-256 на странице релиза
    не опубликована; хеш выше — факт скачанного файла.
- Распаковано: `tar.exe -xf <архив> --strip-components=1 -C Q:\music\library-guard\.tooling\llvm-21.1.8`
  (bsdtar из Windows 11, ~99 c, без 7-Zip). Итог: `4126521452` байт, `~3.84 GiB`.
- Проверка:
  - `clang.exe --version` → `clang version 21.1.8`, `Target: x86_64-pc-windows-msvc`
  - `lld-link.exe --version` → `LLD 21.1.8`
  - в `bin\` есть `clang.exe`, `lld-link.exe`, `llvm-objdump.exe`, `LLVM-C.dll`.

### Blood v0.0.23 (windows-x86_64)

- Release: https://github.com/anomalyco/blood/releases/tag/v0.0.23
  (тег `v0.0.23`, коммит `f3fc22cb0beab5bef698feaf274a7d472deb61af`)
- URL: https://github.com/anomalyco/blood/releases/download/v0.0.23/blood-0.0.23-windows-x86_64.zip
  и https://github.com/anomalyco/blood/releases/download/v0.0.23/SHA256SUMS.txt
- Файлы в `Q:\music\library-guard\.tooling\downloads\`:
  - `blood-0.0.23-windows-x86_64.zip` — `119491657` байт
  - SHA-256: `5db3eb5c56217271f373b0000e5e6f8943a2eb22bf043af9d9da8aa95a2869dc`
  - совпадает с `SHA256SUMS.txt` (строка `5db3eb5c...  blood-0.0.23-windows-x86_64.zip`) и с release notes.
  - `SHA256SUMS.txt` SHA-256: `94ebc7de3960f5c4b0279d58216e9520788a4a682a566a12838d08e8ea55ffbb`
    (совпадает с release notes).
- Распаковано: `Expand-Archive -LiteralPath ... -DestinationPath Q:\music\library-guard\.tooling\blood`
  Итог: `217955329` байт, `~208 MiB`.
- Штатный `install.ps1` не запускался: он ставит в `%LOCALAPPDATA%\Programs\Blood` и добавляет запись в HKCU PATH;
  вместо этого zip распакован напрямую в `.tooling\blood` — структура `bin\blood.exe` + `share\blood\std-store`
  самодостаточна, `blood.exe` находит std-store рядом с собой.

---

## 2. Где лежат бинарники и что нужно в новом шелле

Расположение:

- `Q:\music\library-guard\.tooling\blood\bin\blood.exe` (47 217 152 байт)
- `Q:\music\library-guard\.tooling\blood\bin\bdev.exe` (из архива, не использовался)
- `Q:\music\library-guard\.tooling\blood\share\blood\std-store\` — стандартная библиотека (рядом с `bin\`, указывать вручную не нужно)
- `Q:\music\library-guard\.tooling\llvm-21.1.8\bin\clang.exe`, `lld-link.exe`, `llvm-objdump.exe`, `LLVM-C.dll`

Минимальный набор для **нового** окна PowerShell 5.1 (Windows PowerShell, `pwsh` не нужен):

```powershell
$tooling = 'Q:\music\library-guard\.tooling'
$env:PATH = "$tooling\llvm-21.1.8\bin;$tooling\blood\bin;$env:PATH"
```

И всё. Проверено в чистом процессе `powershell.exe -NoProfile -File ...` с нуля.

Опционально (полезно для MVP-агента, чтобы кэш не уезжал в `%LOCALAPPDATA%`):

```powershell
$env:BLOOD_CACHE_DIR = "$tooling\cache"
```

- По умолчанию Blood 0.0.23 кладёт кэш в `C:\Users\mist8\AppData\Local\blood\cache` (создан при наших прогонах, `447139596` байт, ~426 MiB).
- С `BLOOD_CACHE_DIR=Q:\music\library-guard\.tooling\cache` сборка проверена — кэш (5 элементов, `85683575` байт, ~82 MiB) лёг туда.

Что **не** потребовалось (проверено фактом успешных сборок без них):

- `vcvars64.bat` / `VsDevShell` — не запускались. Blood сам нашёл установленные VS 2022 Community (MSVC 14.4x) и Windows SDK.
- `BLOOD_STD_STORE` — не задаётся, std-store найден автоматически рядом с `blood.exe`.
- `BLOOD_LLVM_DLL` / `BLOOD_LIBLLVM` — не задаются (Windows-путь использует `clang.exe`, а не in-process `LLVM-C.dll`).
- `BLOOD_CC` — не обязателен, если `llvm-21.1.8\bin` в PATH. Как fallback работает: если в PATH только `blood\bin`, но
  `$env:BLOOD_CC = "$tooling\llvm-21.1.8\bin\clang.exe"`, то `blood build` успешно собирает и запускает
  (`lld-link.exe` находится рядом с `clang.exe`). Это проверено отдельным прогоном.
- Права администратора, winget/choco, Docker/WSL — не понадобились.

---

## 3. Точные рабочие команды create / check / test / build / run

В новом окне PowerShell 5.1:

```powershell
$tooling = 'Q:\music\library-guard\.tooling'
$env:PATH = "$tooling\llvm-21.1.8\bin;$tooling\blood\bin;$env:PATH"
$env:BLOOD_CACHE_DIR = "$tooling\cache"   # опционально

cd Q:\music\library-guard\scratch
blood new hello
cd hello
blood check
blood test
blood build hello.main -o hello.exe
.\hello.exe
```

Фактические результаты (сняты с прогонов, exit code = `$LASTEXITCODE`):

| Команда | Вывод | Exit |
|---|---|---|
| `blood --version` | `blood 0.0.23 (#5451f8f8, store vintage #ce5d0f30)` | 0 |
| `blood new hello` | `created Blood package 'hello' in hello` + подсказки `cd hello`, `blood check`, `blood test`, `blood run` | 0 |
| `blood check` | `ok: check` | 0 |
| `blood test` | `ok listed=0 picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0` (повторно из кэша: `executed=0 ... cached=1`) | 0 |
| `blood build hello.main -o hello.exe` | `ok: built hello.main -> hello.exe` | 0 |
| `.\hello.exe` | `hello from hello` | 0 |
| `blood run hello.main` (бонус, проверено) | `hello from hello` | 0 |

Артефакты в `Q:\music\library-guard\scratch\hello\`:
`main.blood`, `package.blood`, `.gitattributes`, `.gitignore`, `AGENTS.md`, `hello.exe` (102 912 байт, PE x64).

Другие полезные факты CLI (из `blood --help` и `blood build --help`):
- `blood build hello.main -o out.exe` — entry-имя из `package.blood` (`entry: "hello.main"`), флаги: `--dev`, `--release`, `--opt`, `--lto`, `--emit`, `--target`, `--symbols`.
- Глобальные флаги: `--db DIR`, `--slot NAME`, `--store-branch NAME`, `--json`, `--no-color`, `--frozen`.
- `blood toolchain` — это менеджер версий (`install <ver> | list | default <ver> | use <ver>`), НЕ диагностика; без подкоманды печатает usage и выходит с кодом 2.

---

## 4. Грабли и как обошёл

1. **Clang/lld-link нет в системе** (`C:\Program Files\LLVM` и VS-bundled LLVM отсутствуют).
   Без LLVM в PATH `blood build` падает:
   `error: [lower] rejected emit: could not start clang.exe; hint: check that the compiler exists and is executable. Blood requires Clang 16+ and Windows SDK / MSVC libraries ... put clang.exe on PATH, or set BLOOD_CC=...`.
   Решение: скачан официальный архив LLVM 21.1.8 (ровно тот, что пиннит CI Blood) в `.tooling\llvm-21.1.8`,
   добавлен его `bin` в PATH; альтернатива `BLOOD_CC` тоже проверена.
2. **Архив LLVM — 942 МБ `.tar.xz`** (7-Zip в PATH нет). Windows-ный `tar.exe` (bsdtar 3.8.9 с liblzma) распаковал
   с `--strip-components=1` за ~99 c. Скачивание заняло ~25 c. Место: ~3.84 GiB на Q:.
3. **Установка в систему нежелательна** (UAC/реестр/чужой PATH). Обошёл без установщиков: Blood zip распакован
   в `.tooling\blood`, LLVM — в `.tooling\llvm-21.1.8`; всё через переменные окружения процесса.
4. **`blood --version` работает и без std-store**, но `blood check/build` требуют std-store; в zip-архиве он лежит
   в `share\blood\std-store` рядом с `bin\`, поэтому ничего доп. настраивать не пришлось (в отличие от сборки из исходников,
   где в docs упоминается `--std-store`/`BLOOD_STD_STORE`).
5. **Кэш по умолчанию пишется вне Q:\** — в `C:\Users\mist8\AppData\Local\blood\cache`. Для изоляции проекта
   задан `BLOOD_CACHE_DIR=Q:\music\library-guard\.tooling\cache` (проверено, что переменная учитывается).
6. **Docker Desktop / WSL не трогал** — нативный путь заработал с первого раза, план Б не понадобился.
7. **PowerShell 5.1 и stderr нативных команд**: при `$ErrorActionPreference='Stop'` и `2>&1` сообщение blood об ошибке
   превращается в NativeCommandError с кодом 1; для успешных команд не проявляется. Для скриптов MVP лучше проверять
   `$LASTEXITCODE` после каждого вызова, а не полагаться на `$ErrorActionPreference`.
8. **`Q:\music\library-guard\.ref\blood`** (git-клон, созданный до нас) не использовался и не изменялся;
   `docs\windows-bootstrap.md` из тега v0.0.23 читался через raw.githubusercontent.

---

## 5. Что честно не проверено / остаточные риски

- Не проверялись: `pkg`-зависимости (`blood pkg ...`, git-пакеты), полный набор тестов std, `pkg/ui` (Direct3D 12),
  `--target`/кросс-сборка под ARM64, `--asan/--tsan/--ubsan`, `bdev.exe`, установка через `install.ps1` и `uninstall.ps1`.
- Контрольная сумма LLVM-архива не сверена с официально опубликованным SHA-256 (его нет на релизной странице LLVM,
  есть только `.sig`); хеш в разделе 1 — это SHA-256 фактически скачанного файла.
- Проверка проводилась только в Windows PowerShell 5.1 (`powershell.exe`), не в `pwsh`.
- В `%LOCALAPPDATA%\blood\cache` и `%USERPROFILE%` остались следы дефолтного кэша Blood от первых прогонов
  (вне `Q:\music`, не в запретных папках); системный PATH и реестр не изменялись.
- Внешние папки `Q:\music\library`, `scripts`, `data`, `navidrome` и `G:\` не затрагивались.
