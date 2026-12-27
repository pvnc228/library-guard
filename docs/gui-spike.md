# GUI-спайк: Blood 0.0.23 на Windows x86_64

Дата: 27.12.2026. Границы: трогали только `Q:\music\library-guard\` (плюс временный скриншот в
`%TEMP%\opencode`), `Q:\music\library\*`, `scripts`, `data`, `navidrome` не затрагивались.

## TL;DR

- **Рекомендован нативный `pkg/ui`** (`ui.run`, одно окно): спайк реально собран, запущен, нарисовал
  окно со шрифтами/тёмной темой и прошёл headless-тест. Сборка 12.4 с, exe 1.22 МБ, без внешних DLL.
- **Запасной путь №1: локальный HTTP-сервер на `std.sys.Net` + HTML** — минимальный сервер без
  зависимостей проверен (GET `/` → 200). Подходит, если нужен браузерный UI, но писать его дольше.
- **Запасной путь №2: статический HTML-отчёт из Blood** — нулевые зависимости, не требует окна и
  сервера; самый дешёвый fallback (отдельно не спайкался, там нечего проверять).
- **WASM / `ui.web` для MVP не рекомендуется**: нативный `ui.run` в wasm не линкуется (проверено),
  а `ui.web` — отдельный адаптер под `ui.App<Msg>` + собственный JS/WebGPU-хост без готового примера.

Артефакты:

- рабочий проект: `scratch/ui_spike/ui_spike/` (`main.blood`, `package.blood`, `package.lock`, `ui_spike.exe`);
- копия для копирования: `docs/examples/ui-counter/` (`main.blood`, `package.blood`, `package.lock`);
- скриншот окна: `docs/ui-spike-native.png`;
- HTTP-спайк: `scratch/http_probe/http_probe/main.blood`;
- WASM-проба: `scratch/wasm_probe/wasm_probe/main.blood`.

## Окружение

```powershell
$tooling = 'Q:\music\library-guard\.tooling'
$env:PATH = "$tooling\llvm-21.1.8\bin;$tooling\blood\bin;$env:PATH"
$env:BLOOD_CACHE_DIR = "$tooling\cache"
blood --version   # blood 0.0.23 (#5451f8f8, store vintage #ce5d0f30)
```

Для нативной сборки `pkg/ui` на Windows нужны Clang 16+, `lld-link.exe` и Visual Studio Build Tools
с Windows SDK (см. `docs/windows-bootstrap.md` в репо Blood и `pkg/ui/README.md`). На этой машине
нашлись: LLVM 21.1.8 в `.tooling\llvm-21.1.8`, VS 2022 Community и Windows SDK 10.0.26100.0 /
10.0.22621.0. Отдельный Developer Prompt не понадобился — хватило PATH и `BLOOD_CACHE_DIR` выше.
Сеть до GitHub работала: пакет `ui` скачался при `blood pkg add`.

## 1. Как подключается `pkg/ui`

`blood pkg add ui --allow-ffi --allow-callback blood_ui_live_relayout_cb` (exit 0):

```text
pkg: added ui
  Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }
  + abi 0.1.0 (f3fc22cb0bea)
  + ui 0.1.0 (f3fc22cb0bea)
  + ui.authority 0.1.0 (f3fc22cb0bea)
  + ui.doc 0.1.0 (f3fc22cb0bea)
  + ui.handoff 0.1.0 (f3fc22cb0bea)
  + ui.render_plan 0.1.0 (f3fc22cb0bea)
  + ui.tokens 0.1.0 (f3fc22cb0bea)
```

`package.lock` пинит `ui` на `ref: "refs/tags/v0.0.23"`,
`commit: "f3fc22cb0beab5bef698feaf274a7d472deb61af"`, `path: "pkg/ui"` и тянет транзитивно `abi`,
`ui.authority`, `ui.doc`, `ui.handoff`, `ui.render_plan`, `ui.tokens`. Пакеты кладутся в
`BLOOD_CACHE_DIR\v1\pkgs\<hash>`; на чистой машине без кэша нужен доступ к
`https://github.com/anomalyco/blood.git`.

Что внутри `pkg/ui/package.blood` (tag v0.0.23): `caps: []`, FFI-символы `blood_ui_*`, `blood_win_*`;
на Windows компилируются C-исходники `linux/wayland_stubs.c`, `win/d3d12_win.c`, `win/text_win.c`,
`win/shell_win.c`, `win/uia_win.c` и линкуются системные библиотеки `d3d12 dxgi dwrite dcomp dwmapi
imm32 ole32 oleaut32 dxguid user32 gdi32`. Внешних DLL нет — только системные Windows.

API (из `pkg/ui/README.md` и `docs/guide/ui.md` для v0.0.23):

- `ui.run(title, w, h, state, draw, on) -> u8` — одно окно; `0` при штатном закрытии, `2` если окно
  не открылось. `draw: fn(S, mut ui.View<Msg>)`, `on: fn(mut S, move Msg, move ui.Cmds<Msg>) -> ui.Cmds<Msg>`.
  Требует `provide { ui.WindowHost }` в `main`.
- Контейнеры: `v.col/row/stack/scroll/list/grid` с ключами; `ui.Box { w, h, gap, align, justify, pad, style }`.
- Листья: `v.text`, `v.label`, `v.button`, `v.toggle`, `v.field`/`v.text_field`/`v.editor`, `v.image`,
  `v.canvas`, `v.rect`; `v.on_click(msg)`, `v.key(...)`.
- `ui.kit`: `switch`, `button`, `segments`, `field`, `rolling_number`, диалоги, карточки, табы,
  прогресс, тосты и т.п. (см. README `pkg/ui`).
- Стили: `ui.Theme.dark()` / `ui.Theme.light()`, `ui.Style { bg, color, pad, radius, ... }`,
  `v.style(...)` возвращает `StyleId` только на кадр.
- Headless-тесты без окна: `ui.Scene.open<Msg>(cap, w, h)`, `ui.FakeShell {}`, `ui.OutlineText {}`,
  `w.step_with(...)`, `w.input_with(...)`.
- Для нескольких окон есть отдельный пакет `ui.app` (`ui.app.run`/`ui.app.Runner`); для одного окна
  он не нужен. Отдельный `blood pkg add ui.app --allow-ffi --dry-run` → exit 3: без прямого `ui` он
  требует `Grant { via: ["ui.app", "ui"], allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }`
  (поведение при уже добавленном прямом `ui` не проверялось).

Про локальный клон `.ref/blood`: он в sparse-checkout (`docs examples pkg/verify skills std`), поэтому
`pkg/ui` там изначально не было. Материализовали через
`git -C Q:\music\library-guard\.ref\blood sparse-checkout add pkg/ui` (exit 0, ветка `dev`).
`blood pkg add` использует собственный загрузчик/кэш, а не этот клон.

## 2. Спайк: нативное окно (проверено)

`scratch/ui_spike/ui_spike/package.blood`:

```blood
Package {
    name: "ui_spike"
    version: "0.1.0"
    entry: "ui_spike.main"
    deps: [Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }]
}
```

`scratch/ui_spike/ui_spike/main.blood` (он же `docs/examples/ui-counter/main.blood`):

```blood
namespace ui_spike

@derive(Copy, Eq) enum Msg { Add, Reset }
@derive(Copy) struct State { count: u64 = 0 }

fn draw(s: State, mut v: ui.View<Msg>) {
    let t = ui.Theme.dark()
    let root = v.style(ui.Style { bg: .Some(t.bg), pad: ui.Insets.all(24.0) })
    v.col("root", ui.Box { h: .Fill, gap: 12.0, style: root }) { mut v =>
        v.text("count", "Clicked ${s.count} times", ui.StyleId.none())
        v.row("buttons", ui.Box { gap: 8.0 }) { mut v =>
            v.button("add", "Add one", .Add)
            v.button("reset", "Reset", .Reset)
        }
    }
}

fn on(mut s: State, move msg: Msg, move cmds: ui.Cmds<Msg>) -> ui.Cmds<Msg> {
    match msg {
        .Add => s.count += 1
        .Reset => s.count = 0
    }
    move cmds
}

pub fn main() -> u8 {
    provide { ui.WindowHost } { ui.run("Counter", 320.0, 160.0, State {}, draw, on) }
}

test "clicking Add counts up" {
    let s = State {}
    let w = ui.Scene.open<Msg>(64, 320.0, 160.0)
    let sh = ui.FakeShell {}
    let _ = w.step_with(s, mut sh, ui.OutlineText {}, draw)
    let add = ui.key("root").child("buttons").child("add")
    w.input_with(mut s, .Activate { id: add }, draw, on)
    assert s.count == 1
}
```

### Команды и результаты

```powershell
$tooling = 'Q:\music\library-guard\.tooling'
$env:PATH = "$tooling\llvm-21.1.8\bin;$tooling\blood\bin;$env:PATH"
$env:BLOOD_CACHE_DIR = "$tooling\cache"
Set-Location 'Q:\music\library-guard\scratch\ui_spike\ui_spike'

blood check                              # exit 0, "ok: check"
blood test                               # exit 0, "ok listed=0 picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0"
blood build ui_spike.main -o ui_spike.exe  # exit 0, "ok: built ui_spike.main -> ui_spike.exe", 12.4 c, 1 220 096 байт
```

Запуск и проверка живучести (`Start-Process` + 5 с ожидания):

```text
pid=6096 alive_after_5s=True
MainWindowHandle=93653198 MainWindowTitle=Counter Responding=True
rect=312,312 336x199
screenshot=Q:\music\library-guard\docs\ui-spike-native.png
stopped exitcode=-1   # Stop-Process -Force, это ожидаемое принудительное завершение, не падение
```

Скриншот `docs/ui-spike-native.png` (336×199, с заголовком окна): тёмное окно «Counter», текст
«Clicked 0 times», кнопки «Add one» и «Reset». Клик по кнопке в реальном окне вручную не проверяли —
логика клика покрыта headless-тестом выше. При самом первом запуске на скриншоте было
«Clicked 7 times»; причина не выяснялась, повторный запуск стабильно показывает 0.

### Smoke-скрипт для повторения

```powershell
$exe = 'Q:\music\library-guard\scratch\ui_spike\ui_spike\ui_spike.exe'
$p = Start-Process -FilePath $exe -PassThru
Start-Sleep -Seconds 5
$p.Refresh()
"alive=$(-not $p.HasExited) handle=$($p.MainWindowHandle) title=$($p.MainWindowTitle) responding=$($p.Responding)"
if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force; $p.WaitForExit(5000) | Out-Null; "stopped exit=$($p.ExitCode)" }
```

## 3. Рекомендация для `library-guard`

**Основной GUI-путь — нативный `pkg/ui` (`ui.run`)**, отдельным exe рядом с CLI, поверх того же
ядра аудита/нормализации.

Почему:

- Это настоящий «приятный GUI»: тёмная/светлая тема, DirectWrite-текст, кнопки, поля ввода,
  списки/скролл, `ui.kit` (карточки, диалоги, табы, прогресс), анимации; без браузера и без
  локального сервера.
- На этом Windows-тулчейне путь полностью рабочий и дешёвый: 1 зависимость, +12 с к первой сборке,
  ~1.2 МБ к exe, никаких внешних DLL.
- Тестируется headlessly (`ui.Scene.open` + `ui.FakeShell`), так что бизнес-логика GUI-экранов
  покрывается обычным `blood test` без открытия окна.

Оценка риска:

- Windows-поддержка `pkg/ui` в README помечена как experimental, API пакета молодой и может
  меняться между версиями Blood. `package.lock` фиксирует commit `f3fc22cb...`, так что для MVP
  версия стабильна; обновлять зависимость — осознанным шагом.
- Сборка требует Clang 16+ и Visual Studio Build Tools + Windows SDK. На этой машине всё есть; на
  другой машине/в CI это главный риск (тогда сработает fallback).
- Спайк не проверял: реальные клики мышью в окне, длительные операции сканирования внутри GUI-потока,
  файловые диалоги (отдельный пакет `ui.desktop`: на Windows диалоги и ссылки есть, уведомлений и
  хранилища учёток нет), многомесячную стабильность. Для MVP этого достаточно, но перед релизом
  стоит прогнать ручной сценарий.
- Окно открывается только в интерактивной сессии Windows (в headless-сессии/CI его не проверить).

Как встроить в MVP (рекомендация, не код):

1. Ядро (чтение/аудит/нормализация ID3, отчёты) — чистые функции без `ui`, с тестами.
2. CLI-entry остаётся `entry` пакета.
3. GUI — отдельный модуль с `pub fn main() -> u8` (в Blood каждый публичный `fn main()` в пакете —
   отдельная программа, запуск/сборка по имени модуля), переиспользует ядро; в манифест добавляется
   только `ui` с `allow_ffi` + `allow_callbacks: ["blood_ui_live_relayout_cb"]`.
4. Для списка треков — `v.scroll`/`v.list`, для действий — `ui.kit.button`, для путей/фильтров —
   `v.field`, статус/прогресс — `ui.kit` (progress/card/dialog). Сборка: `blood build <pkg>.gui.main -o library-guard-gui.exe`.

## 4. Альтернативы (что проверено и почему не основная)

### 4.1. WASM / `ui.web` — не рекомендуется в рамках MVP

Проверено:

- Обычный Blood-модуль в wasm собирается: `scratch/wasm_probe` (`pub fn add`, `main`), команда
  `blood build wasm_probe.main --target wasm32-wasip1 -o wasm_probe.wasm` → exit 0, 112 байт.
  `wasm-ld.exe` из LLVM 21.1.8 на месте.
- Нативный `ui_spike.main` в wasm **не собирается**:
  `blood build ui_spike.main --target wasm32-wasip1 -o ui_spike_wasm_probe.wasm` → exit 1 (24.4 с):
  `link ui_spike_wasm_probe.wasm: exited 1` и
  `wasm-ld: error: symbol type mismatch: blood_ui_live_relayout_cb` (defined as
  `WASM_SYMBOL_TYPE_DATA` и `WASM_SYMBOL_TYPE_FUNCTION`). Нативный `ui` тянет Windows C-хост через
  FFI, для wasm он не предназначен.

Про `ui.web` (из `pkg/ui/web/README.md` и `js/host.js` в dev-ветке):

- Это отдельный пакет-адаптер (`ui.web.Surface<Msg>`, `namespace ui.web`, `caps: []`) для
  `ui.App<Msg>`; к нему идут JS-модули `abi.js`, `window.js`, `host.js`, `render.js`, `editor.js`,
  `trap.js`.
- `host.js::start()` ожидает в HTML обязательные элементы `#surface`, `#access`, `#back`,
  `#labels`, грузит `surface.wasm` рядом с собой, инстанцирует его **без импортов** и поднимает
  рендерер (WebGPU-канвас). Готового примера приложения/сборки `surface.wasm` в репо нет — только
  JS-тесты `window_render_test.js`. Пакет `ui.web` в v0.0.23 резолвится: `blood pkg add ui.web --dry-run`
  → exit 3, требует транзитивный `Grant { via: ["ui.web", "ui"], allow_ffi: true, allow_callbacks:
  ["blood_ui_live_relayout_cb"] }`; подпапки `web` в кэше самого пакета `ui` нет (это отдельный
  пакет). Готового примера сборки `surface.wasm` в репо нет. То есть нужен свой wasm-entry с
  экспортами под этот ABI + сборка JS-бандла + браузер с WebGPU. Это отдельный крупный спайк, для
  MVP не берём.

### 4.2. Локальный HTTP-сервер на Blood — рабочий минимальный вариант

Проверено на `std.sys.Net` (без единой доп. зависимости), `scratch/http_probe/http_probe/main.blood`:

```blood
namespace http_probe

fn html() -> str {
    "<!doctype html><html><head><meta charset=\"utf-8\"><title>library-guard</title></head><body style=\"font-family:Segoe UI,sans-serif;background:#111;color:#eee;padding:24px\"><h1>library-guard</h1><p>Hello from a Blood localhost server.</p></body></html>"
}

fn serve(port: u16) needs { std.sys.Host } fails { std.sys.IoError } {
    let l: std.os.Fd = std.sys.Net.listen(std.sys.SocketAddr.localhost(port), std.sys.ListenOptions { backlog: 16 })?
    defer std.sys.Net.close(move l) ?? ()
    let body = html()
    let resp = "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: ${body.len()}\r\nConnection: close\r\n\r\n$body"
    loop {
        let c: std.os.Fd = std.sys.Net.accept(l)?
        let req = std.bytes.Bytes.with_capacity(1024)
        let _ = std.sys.Net.recv(c, mut req) ?? 0
        std.sys.Net.send(c, resp) ?? ()
        std.sys.Net.close(move c) ?? ()
        if port == 0 { return }
    }
}

pub fn main() -> u8 {
    provide { std.sys.Host } {
        std.sys.Stdio.write_out("http://127.0.0.1:8099/\n") ?? ()
        serve(8099) ?? ()
    }
    0
}
```

Результаты:

- `blood check` → exit 0 (`ok: check`) после правки про `loop` (см. грабли).
- `blood build http_probe.main -o http_probe.exe` → exit 0.
- Запуск `http_probe.exe` (скрытое окно), `Invoke-WebRequest http://127.0.0.1:8099/` →
  `http_status=200 len=249`, сервер жив, принудительно остановлен (`exit=-1`).

Ограничения/риски:

- Это «сырой» HTTP/1.1 на один запрос-ответ: нет роутинга, MIME по расширениям, keep-alive,
  параллельной обработки. Для локального single-user MVP с парой эндпоинтов (`/` — HTML,
  `/api/scan`, `/api/apply`) этого достаточно, но парсинг запроса/тела и завершение по Ctrl-C надо
  писать аккуратно.
- Полноценный `pkg/http` (роутер, `http.App`, `http.serve`, `@derive(http.Api)`) существует, но
  `blood pkg add http --dry-run` → exit 3 `pkg: authority approval required`: требует
  `caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler]` и grants `schedule` (Clock), `tls` (Fs),
  `tls.io` (Fs, Net), тянет TLS/крипту (ранняя, не для продакшена) и заметно тяжелее. Для MVP не
  обязателен.
- Вариант имеет смысл, если хочется именно браузерный UI с HTML/JS: Blood-сервер отдаёт статический
  HTML/JS/CSS и JSON API, логика остаётся на Blood.

### 4.3. Статический HTML-отчёт — самый дешёвый fallback

Blood генерирует один самодостаточный `.html` (inline CSS/JS, таблица проблем, diff тегов) через
`std.sys.Fs`/`std.sys.Stdio` и открывает его в браузере (`cmd /c start "" report.html`). Нет
зависимостей, окон, сервера и портов; работает на любой машине; удобно как отчёт для пользователя и
как замена GUI, если нативная сборка где-то не заведётся. Отдельный спайк не делали — это просто
запись строки в файл средствами std.

## 5. Итоговая развилка

| Путь | Статус спайка | Когда выбирать |
|---|---|---|
| Нативный `pkg/ui` (`ui.run`) | Проверен: check/test/build/запуск/скриншот | Основной GUI для MVP на этой машине |
| Локальный HTTP на `std.sys.Net` + HTML | Проверен минимальный сервер (200 OK) | Если нужен браузерный UI или нативная сборка недоступна |
| Статический HTML-отчёт | Не спайкался (тривиально) | Всегда как отчёт/fallback |
| WASM + `ui.web` | Не собирается из коробки; нужен отдельный web-host | Не для MVP |

## 6. Грабли и что не получилось

- **`git grep` по dev-ветке в partial clone** может долго тянуть blob'ы и запускает auto-gc;
  для чтения исходников быстрее `git sparse-checkout add pkg/ui` (сделано) или `blood pkg add`.
- **`blood guide ui` / `docs/guide/ui.md`** описывают `ui.app.run` из пакета `ui.app`; в README
  `pkg/ui` для одного окна используется `ui.run` из `ui`. Для одно-оконного GUI берите `ui.run` —
  меньше зависимостей (не нужен `ui.app`).
- **PowerShell 5.1 и stderr нативных команд**: при `$ErrorActionPreference = 'Stop'` вывод ошибок
  `blood`/`git` может заворачиваться в `NativeCommandError`. Всегда проверяйте `$LASTEXITCODE` и
  оборачивайте вывод в `2>&1 | Out-String`.
- **`blood pkg add ui`** без `--allow-ffi --allow-callback blood_ui_live_relayout_cb` не даст
  собрать нативный `ui`; `--dry-run` для `ui` проходит с exit 0, а для `http` — exit 3 (нужны
  caps/grants).
- **WASM**: `pkg/ui` нативный в `wasm32-wasip1` падает на `blood_ui_live_relayout_cb` (symbol type
  mismatch). Общий `wasm32-wasip1` для обычного кода работает.
- **`loop` без выхода** отвергается компилятором:
  `[check] rejected infinite_loop_without_type: a loop with no break or return has no value type`.
  В сервере пришлось добавить недостижимый `if port == 0 { return }`.
- **`Stop-Process -Force`** даёт `ExitCode = -1` — это не краш приложения; штатное закрытие окна
  крестиком в спайке не проверялось (README: `ui.run` возвращает `0`).
- **Первый скриншот** неожиданно показал «Clicked 7 times», повторный запуск — «Clicked 0 times»
  (в `docs/ui-spike-native.png` второй). Воспроизвести 7 не пытались; headless-тест стартует с 0 и
  после одного `Activate` даёт 1.

## 7. Быстрый старт для другого агента

```powershell
$tooling = 'Q:\music\library-guard\.tooling'
$env:PATH = "$tooling\llvm-21.1.8\bin;$tooling\blood\bin;$env:PATH"
$env:BLOOD_CACHE_DIR = "$tooling\cache"

# 1) скопировать пример
New-Item -ItemType Directory -Force Q:\music\library-guard\scratch\my_ui | Out-Null
Copy-Item Q:\music\library-guard\docs\examples\ui-counter\* Q:\music\library-guard\scratch\my_ui -Force
Set-Location Q:\music\library-guard\scratch\my_ui

# 2) проверить и собрать
blood check
blood test
blood build ui_spike.main -o ui_spike.exe

# 3) запустить окно (из интерактивной сессии Windows)
.\ui_spike.exe
```

Если проект называется иначе — поменяйте `name`, `entry` и `namespace` в `package.blood`/`main.blood`
(и `entry` должен указывать на `<namespace>.main`).
