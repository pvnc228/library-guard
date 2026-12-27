# library-guard GUI — дизайн, интеграция с ядром и E2E (Blood 0.0.23, `pkg/ui`)

Дата: 27.12.2026. GUI встроен в корневой пакет `Q:\music\library-guard\` и работает с реальным
ядром (`scan_root` / `fix_root`), включая FLAC. Прототип в `scratch\gui_lab\` не изменялся.

## 1. TL;DR

- Два исполняемых файла из одного пакета `library-guard`: CLI `library-guard.exe`
  (`library_guard.main`) и GUI `library-guard-gui.exe` (`library_guard.gui.main`, 1 913 344 байт).
- GUI не содержит мок-данных: отчёт, счётчики, правки и бэкап приходят из `scan_root` /
  `fix_root`; типы ядра (`ScanReport`, `TrackReport`, `Change`, `FixReport`, `Count`)
  используются напрямую.
- `update` — чистая функция: `.Scan` / `.ConfirmApply` только выставляют `App.pending`
  (`Effect.Scan` / `Effect.Apply`). Собственный цикл окна в `gui_main.blood` после показа кадра
  «Сканирую…» / «Применяю…» выполняет блокирующий вызов ядра, ловит `IoError` / `GuardError`,
  применяет результат и перерисовывает окно.
- FLAC поддержан в UI: карточки «Треков проверено» (5 594 = 3 836 MP3 · 1 754 FLAC), «В порядке»
  (5 495), «Можно исправить» (95, «177 правок в 95 файлах»), «Предупреждения» (2 224, топ из
  `warnings_summary`), «Битые» (4); вкладки «Все / Можно исправить / Предупреждения / Битые»;
  чипы формата `MP3 · ID3v2.4` / `MP3 · ID3v2.3` / `FLAC · Vorbis` / `… · не читается` /
  `… · не поддерживается` / `MP3 · нет ID3`; подсказки к `Change.frame` без учёта регистра
  (`DATE`/`date`, `MUSICBRAINZ_ALBUMID`/`musicbrainz_albumid` и др.); заметка о сохранности для
  MP3 (APIC/USLT) и FLAC (PICTURE, seek-таблица, остальные комментарии).
- Проверено: `blood check` (0), `blood lint` (0), `BLOOD_NO_VERDICT_CACHE=1 blood test` (75/75 =
  48 core + 27 GUI), обе сборки (0). Live E2E на копии фикстур (17 файлов: 5 MP3 + 12 FLAC):
  реальные клики «Сканировать» → выбор FLAC → «Применить 23 правки…» → диалог → «Применить» →
  тост «Готово: 8 файлов исправлено, 0 ошибок»; независимая проверка Python/mutagen подтвердила
  ровно 8 изменённых файлов, бэкап из 8 оригиналов, сохранность аудио и прочих блоков.
  Live на реальной библиотеке: только «Сканировать» (2.31 с, окно Responding), «Применить» не
  нажималось; снимок 7 952 файлов (размер + mtime) до/после совпадает.

## 2. Файлы и границы

| Файл | Роль |
| :--- | :--- |
| `package.blood` | добавлен `Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }` |
| `package.lock` | новый в корне; пинит `ui` (и транзитивные `abi`, `ui.*`) на `v0.0.23`, commit `f3fc22cb…` (тот же lock, что у прототипа) |
| `cli.blood` | единственное изменение ядра: выделен `pub fn default_backup_dir(root) -> str needs { Fs, Clock } fails { IoError }`, `fix_root` использует его вместо inline-кода (поведение и путь бэкапа те же) |
| `gui_model.blood` (`library_guard.gui`) | `Tab`, `GuiCounts`, `Launch`/`parse_launch`, `count_tracks`, `visible_tracks` (вкладки + поиск по названию/исполнителю/альбому/album artist/пути), русские подписи (`track_chip`, `status_label`, `format_chip`, `issue_label`, `warning_label`, `warning_short`, `frame_hint`, `error_label`), плюрализация/форматирование, `display_title` |
| `gui_state.blood` (`library_guard.gui`) | `Mode`, `Dialog`, `ToastTone`, `Effect`, `Toast`, `App`, `Msg`, `update`, `recompute`, `scan_done`, `scan_failed`, `apply_finished`, `apply_failed`, `apply_enabled`, `apply_button_label`, `confirm_label`, `clamped_scroll`, `selected_index`, `selected_visible_pos`, `selection_is_flac` |
| `gui_view.blood` (`library_guard.gui`) | палитра, раскладка, кастомные контролы и `draw` (без `ui.kit`) |
| `gui_main.blood` (`library_guard.gui`) | `main` (аргументы, `provide { ui.WindowHost }`), цикл окна, `run_scan`, `run_apply`, `try_scan`/`try_fix`/`try_backup_preview` |
| `gui_tests.blood` (`library_guard.gui`) | 27 тестов: модель/подписи, переходы `update`, headless-сценарии `ui.Scene`/`FakeShell`, реальный скан фикстур |
| `library-guard.exe`, `library-guard-gui.exe` | пересобраны |

Команды сборки/проверки (PowerShell 5.1):

```powershell
$tooling = 'Q:\music\library-guard\.tooling'
$env:PATH = "$tooling\llvm-21.1.8\bin;$tooling\blood\bin;$env:PATH"
Set-Location 'Q:\music\library-guard'
blood check
blood lint
$env:BLOOD_NO_VERDICT_CACHE='1'; blood test
blood build library_guard.main -o library-guard.exe
blood build library_guard.gui.main -o library-guard-gui.exe
```

## 3. Интеграция с ядром

### 3.1 Типы и данные

- `App.tracks: Vec<library_guard.TrackReport>`, `App.warnings_summary: Vec<library_guard.Count>` —
  заполняются из `ScanReport` в `scan_done` / `apply_finished` (поля `tracks` и
  `warnings_summary` переносятся move-семантикой).
- `GuiCounts` считается из `tracks` (`count_tracks`): `total`, `ok`, `fixable`,
  `fixable_changes = Σ changes.len()` по fixable, `warnings` (треки с непустыми `warnings`),
  `broken = unreadable + unsupported + no_id3`, `readable_mp3/flac`, `ok_mp3/flac`,
  `fixable_mp3/flac` и топ `warnings_summary`. Никаких захардкоженных чисел: на реальной
  библиотеке карточка показывает «177 правок в 95 файлах» и «Применить 177 правок…», на фикстурах —
  «23 правки в 8 файлах».
- Выбранный трек — индекс в `tracks` (отчёт ядра отсортирован по `path`, индексы стабильны в
  рамках отчёта). После применения выполняется повторный `scan_root`, и `apply_finished`
  устанавливает свежий отчёт.

### 3.2 Цикл окна и эффекты (без блокировки без индикации)

`ui.run` / `Window.run_with` вызывают `draw`/`on` без прав эффектов, а `ui.engine.RunDriver` и
`ui.dispatch_enqueue` недоступны из внешнего пакета. Поэтому `gui_main.blood` использует
публичные части `pkg/ui`:

```text
Window.open(1180×760, min 1140×680) + Scene.new<Msg>
первый кадр:  Scene.step_host_with → Window.present
цикл:
  Window.poll_inputs_with(16ms, …, draw, update)   # события, on, промежуточные перерисовки
  step_and_present                                  # показать кадр, нарисованный при маршрутизации
  если App.pending != None:
      показан кадр-индикатор («Сканирую…» или диалог «Применяю…»)
      run_scan(mut state) / run_apply(mut state)    # блокирующий вызов ядра в scope main
      Scene.invalidate + step_and_present           # сразу показать реальный результат
```

- `update` остаётся чистой функцией: `Msg.Scan` → `Mode.Scanning`, `Effect.Scan`, сброс
  фильтров/выделения/тоста; `Msg.ConfirmApply` → `Dialog.Applying`, `Effect.Apply`. Повторный
  `ConfirmApply`/`CancelDialog` в `Applying` игнорируются, `Scan` при открытом диалоге
  игнорируется.
- `run_scan`: `scan_root(path)`; при успехе — `default_backup_dir(path)` как реальный preview
  бэкапа для диалога, `scan_done` (свежий скан выбирает первый fixable трек и прокручивает к нему
  список; при отсутствии fixable — первую строку); при `IoError` — `scan_failed` с текстом
  «Папка недоступна: …» и `Mode.Error` (без падения).
- `run_apply`: `fix_root(path, true, "", preview_backup_dir)` (путь из диалога передаётся как
  `backup_arg`, поэтому «preview = fact»), затем повторный `scan_root`. Тост строится из
  `FixReport`: при `failed_count == 0` — «Готово: N файлов исправлено, 0 ошибок» и
  «Правок: Σ changes · резервная копия: <backup_dir>»; при ошибках — danger-тост «Готово: N
  файлов исправлено, M ошибок» и первая ошибка `results[status == "failed"]` + путь бэкапа,
  оставшиеся fixable треки видны в списке (вкладка `Fixable` не сбрасывается, пока fixable > 0).
  При успешном применении из вкладки `Fixable` она переключается на `Все`, выделение остаётся на
  том же треке (он уже `ok`). Если `fix_root` бросил `GuardError`/`IoError` — `apply_failed`
  (danger-тост, отчёт не тронут, кнопка снова активна). Если сам `fix_root` прошёл, а повторный
  скан упал — тост результата остаётся, состояние становится `Error` со старым отчётом,
  очищенным (без устаревших строк).
- `App.Msg.FocusPath` (кнопка «Изменить путь» на экране ошибки) и `ClearQuery` используют
  `cmds.focus(...)`; `F5`/`Enter` → `Msg.Scan` (объявлены только при закрытом диалоге).
- Закрытие окна (крестик / `EV_QUIT` / `w.quit`) завершает цикл, `defer sh.close()`.
- `--library <dir>` / `--library=<dir>` задают стартовый путь (по умолчанию `Q:\music\library`);
  `--help` печатает справку; неизвестный флаг — сообщение и код 2. Мок-флаги прототипа удалены.

**Честное ограничение:** сам вызов `scan_root`/`fix_root` выполняется в UI-потоке между кадрами,
поэтому на время вызова окно не обрабатывает ввод (кадр-индикатор при этом уже на экране).
Измерено: скан реальной библиотеки (7 952 файла, 5 594 трека) — **2.31 с** от клика до
готовности, процесс всё время оставался `Responding=True`; скан 17 фикстур и применение 8 файлов
— доли секунды. Применение на реальной библиотеке (95 файлов, бэкап ~0.5+ ГБ) не запускалось;
если оно окажется дольше ~5 с, Windows может временно пометить окно «Not Responding». Следующий
шаг для продакшна — вынести `scan_root`/`fix_root` в `std.sys.Thread.spawn` + `std.sync.Channel`
и опрашивать его через `cmds.after` (проверено по исходникам `std/sys/thread.blood` и
`std/sync/channel.blood`, в этой итерации не реализовано).

### 3.3 UI под FLAC и новые числа

- Карточки: «Треков проверено» = `tracks.len()` (5 594), подпись `3 836 MP3 · 1 754 FLAC`;
  «В порядке» = `ok` (5 495), подпись `2 224 с замечаниями`; «Можно исправить» = `fixable` (95),
  подпись `177 правок в 95 файлах` (акцентная, кликабельна → вкладка `Fixable`, при 0 нейтральная
  зелёная); «Предупреждения» = `warnings` (2 224), подпись «чаще всего — <short> · <count>» по
  максимуму `warnings_summary` (на реальной библиотеке `трек n/total · 1 441`), кликабельна →
  `Warnings`; «Битые» = `unreadable + unsupported + no_id3` (4), подпись «нечитаемые файлы», если
  все битые — unreadable, иначе «битые и проблемные».
- Вкладки: «Все (tracks.len)», «Можно исправить (fixable)», «Предупреждения (треки с
  непустыми warnings, включая fixable)», «Битые (unreadable + unsupported + no_id3)». Поиск без
  учёта регистра по названию, исполнителю, альбому, album artist и пути (кириллица, несколько
  слов), кнопка «×» и `cmds.focus` обратно в поле.
- Строки: название (или имя файла, если `title` пуст), путь, исполнитель, альбом, чип статуса
  («ОК», «N правка/правки/правок», «N предупр.», «битый», «не MP3», «нет ID3»).
- Деталка: статус-чип; карточка пути с чипом формата (`MP3 · ID3v2.4`, `MP3 · ID3v2.3`,
  `FLAC · Vorbis`, `MP3/FLAC · не читается`, `… · не поддерживается`, `MP3 · нет ID3`, для FLAC
  чип слегка акцентный); теги; «Будет исправлено» с `Change.frame` как есть и подсказкой
  `frame_hint` (case-insensitive для `date`, `musicbrainz_albumid`, `artist`, `albumartist`,
  `album`, `title`, `tracknumber`, `discnumber`, MP3-кадров и `TXXX:MusicBrainz Album Id`);
  «было» (`— не задано —` при пустом `before`, как у добавляемых FLAC-ключей) → «станет»;
  блоки состояний «Файл в порядке» (с предупреждениями и без), «Файл не читается»,
  «Формат не поддерживается», «Нет ID3v2-тега» с русскими пояснениями `error_label`;
  «Найденные проблемы» и «Предупреждения» (добавлены `album_empty`, `disc_empty`, `title_empty`,
  `spam_meta`, `missing_artist`, `missing_artist`/`missing_album_artist`, `date_non_year` как
  issue и как warning); заметка о сохранности в закреплённом футере: MP3 — «аудио, обложка (APIC)
  и тексты (USLT) не меняются», FLAC — «аудио, обложка (PICTURE), seek-таблица и остальные
  комментарии не меняются».
- Диалог: реальные `fixable`, `fixable_changes`, `ok`, реальный путь `default_backup_dir` (при
  недоступности preview — «будет создана автоматически…», тогда `fix_root` выберет сам); общая
  гарантия «Оригиналы сохраняются, аудио не меняется» + пояснение про MP3 (APIC, USLT) и FLAC
  (PICTURE, seek-таблица, остальные комментарии); в `Applying` кнопки disabled, подтверждение —
  «Применяю…». `Escape`, клик по затемнению — отмена; клик по фону панели — нет.
- Тост: зелёный/красный, заголовок + mono-детали, «×». Авто-скрытие по таймеру убрано (тост
  живёт до «×» или до следующего `Scan`/применения).
- Шапка: «Не просканировано» / «Сканирование…» / «Ошибка» / «Готово» / «Применено».
- Empty/Scanning/Error: приглашение без демо-пометок; на сканировании — скелетоны и статический
  индикатор «Читаю ID3-теги, Vorbis-комментарии и считаю правки…»; на ошибке — читаемый баннер
  с текстом ошибки, «Повторить сканирование» и «Изменить путь» (фокус в поле пути).

Палитра, типографика и размеры окна не менялись относительно одобренного прототипа (тёмная
«архивная студия», `#14120F/#1E1B17/#26221D`, акцент `#E8A33D`, success `#86D9A0`, warn
`#E8C468`, danger `#F07A6A`; Segoe UI Variable + Cascadia Mono, кириллица проверена скриншотами).

## 4. Скриншоты (`docs\gui\`)

| Файл | Что на нём |
| :--- | :--- |
| `01-main-real-library.png` | Реальная библиотека после «Сканировать»: 5 594 / 5 495 / 95 («177 правок в 95 файлах») / 2 224 («чаще всего — трек n/total · 1 441») / 4; вкладки 5 594 / 95 / 2 224 / 4; авто-выбор и прокрутка к первому fixable — FLAC «Жучий флекс» (`FLAC · Vorbis`, DATE 2026-12-25 → 2026, заметка про PICTURE/seek-таблицу, кнопка «Применить 177 правок…»). «Применить» не нажималось. |
| `02-scanning-real.png` | Кадр «Сканирую библиотеку…» на реальной библиотеке (скелетоны, путь `Q:\music\library`, «идёт скан», disabled-кнопка «Сканирую…»). |
| `03-empty.png` | Стартовый экран до сканирования (путь `Q:\music\library` уже в поле, пилюли гарантий). |
| `04-fixture-scanned.png` | Копия фикстур после реального «Сканировать»: 17 треков (4 MP3 · 6 FLAC читаемых), 2 / 8 («23 правки в 8 файлах») / 3 / 7; выбран MP3 «7. 404Error», карточка TIT2. |
| `05-fixture-flac-detail.png` | Вкладка «Можно исправить (8)» + клик по FLAC «Artist — Album/02_fix.flac»: чип `FLAC · Vorbis`, 6 правок, первая карточка `artist` → «Исполнитель», i61/tuborosho → i61 / tuborosho, FLAC-заметка о сохранности. |
| `06-fixture-dialog.png` | Диалог после клика «Применить 23 правки…»: 8 файлов, 23 правки, 2 без изменений, реальный путь бэкапа `scratch\gui_e2e\library-guard-backups\<stamp>`, гарантия для MP3 и FLAC. |
| `07-fixture-applied.png` | После клика «Применить 23 правки»: тост «Готово: 8 файлов исправлено, 0 ошибок» / «Правок: 23 · резервная копия: …», карточки 17 / 10 / 0 / 3 / 7, все строки `ОК` (или `нет ID3`), деталка выбранного FLAC уже с новыми тегами и «Файл в порядке». |
| `08-fixture-rescanned.png` | Повторный клик «Сканировать» после применения: fixable 0, кнопка disabled «Правок нет — всё в порядке». |
| `09-error.png` | Живой клик «Сканировать» с несуществующим путём `Q:\music\nope_gui_e2e_missing`: баннер «Не удалось прочитать библиотеку», «Папка недоступна: No such file or directory: …», кнопки «Повторить сканирование» / «Изменить путь». |

Съёмка: `scratch\gui_e2e\winlib.ps1` (`SetCursorPos` + `mouse_event`, `CopyFromScreen`,
`DwmGetWindowAttribute`), сценарии `e2e_fixture.ps1`, `e2e_real_scan.ps1`; сырые кадры — в
`scratch\gui_e2e\shots\`.

## 5. Проверки и результаты

### 5.1 Команды (exit codes)

| Команда | Результат |
| :--- | :--- |
| `blood check` | **exit 0**, `ok: check` |
| `blood lint` | **exit 0**, 0 warning/error; 3 advice `swappable_str_params` (2 в существующем `cli.blood`, 1 на `gui_view.metric_card`) |
| `BLOOD_NO_VERDICT_CACHE=1 blood test` | **exit 0**, `ok listed=0 picked=75 executed=75 passed=75 failed=0 skipped=0 refused=0` (48 core + 27 GUI) |
| `blood build library_guard.main -o library-guard.exe` | **exit 0**, `ok: built library_guard.main -> library-guard.exe` (875 008 байт) |
| `blood build library_guard.gui.main -o library-guard-gui.exe` | **exit 0**, `ok: built library_guard.gui.main -> library-guard-gui.exe` (1 913 344 байт) |
| `library-guard.exe --version` | **exit 0**, `library-guard 0.1.0` |
| `library-guard.exe scan Q:\music\library` (read-only) | **exit 0**, 3.77 с, stderr пуст; 5 594 tracks, ok 5 495, fixable 95, changes 177, with_warnings 2 224, unreadable 4, unsupported 0, readable_mp3 3 836 / readable_flac 1 754, ok_mp3 3 759 / fixable_mp3 77, ok_flac 1 736 / fixable_flac 18, m4a 97, files_scanned 7 952; `warnings_summary`: missing_year 1328, spam_url 19, tpe2_collab 47, track_total_present 1441 |

### 5.2 Что покрывают 27 GUI-тестов

- `parse_launch` (`--library`, `--library=`, ошибки, `--help`, неизвестный флаг).
- Подписи: форматы/чипы, статусы, `display_title` (fallback на имя файла), `frame_hint` для
  MP3-кадров и Vorbis-ключей в любом регистре, issue/warning/error-подписи, плюрализация.
- `count_tracks` на синтетическом отчёте (11 треков: 4 fixable — 2 MP3 + 2 FLAC, 7 правок, 3
  предупреждения, 4 битых = 2 unreadable + 1 unsupported + 1 no_id3) и выбор топ-предупреждения
  (1441 > 1328); вкладки и поиск (регистр, кириллица, несколько слов, пустой результат).
- `update`: свежий скан выбирает первый fixable и скроллит к нему; вкладки/поиск/выделение/
  `ResetFilters`/`ClearQuery`/скролл; `Scan` сбрасывает состояние и ставит `Effect.Scan`,
  игнорируется при открытом диалоге; `scan_failed`; полный цикл `OpenConfirm → Cancel →
  Confirm → Applying + Effect.Apply` (отмена/повтор игнорируются) → `apply_finished` с
  `FixReport` + новым `ScanReport` (4 файла / 7 правок / 0 ошибок, `ok 3→7`, `fixable 4→0`,
  тексты тоста, `applied_once`, возврат из `Fixable` на `Все`); частичная ошибка (1 исправлен,
  3 ошибки → danger-тост с первой ошибкой, вкладка `Fixable` и 3 fixable остаются,
  «Применить 6 правок…»); `apply_failed` (GuardError); сбой повторного скана после применения.
- Headless UI (`ui.Scene` + `FakeShell` + `OutlineText`): тексты карточек/вкладок/деталки
  читаются из `decl` и сверяются с ожидаемыми; виртуальный список (объявлены первые строки,
  далёкие — нет, < 380 узлов); клик по FLAC-строке → `FLAC · Vorbis`, `DATE`→«Год»,
  `MUSICBRAINZ_ALBUMID`→«ID альбома», FLAC-заметка; lowercase-ключи `date`/`musicbrainz_albumid`
  показываются как есть с теми же подсказками; error-треки (`битый`/`не MP3`/`нет ID3`, чипы
  формата, русские пояснения); ok-трек с предупреждениями; переключение вкладок и кликабельные
  карточки; ввод поиска через `.Focus` + `.Commit`, «×», `cmds.focus`, пустой результат и
  «Сбросить фильтры»; полный UI-цикл применения (диалог, отмена, `Применяю…`, тост, disabled-
  кнопка, «×»); `Escape`, клик по фону панели/затемнению, указательные клики по «Отмена» и
  «Применить»; empty → Scanning → Ready; Error → «Изменить путь» (фокус) / «Повторить»;
  `F5`/`Enter`; колесо мыши и клампинг; минимальный размер 1140×680; реальный скан
  `fixtures/library` (6 треков) и `fixtures/flac_library` (11 FLAC): `count_tracks` совпадает с
  полями `ScanReport` ядра, все FLAC-чипы корректны, приложение из реального отчёта рисует
  FLAC-деталку и «Применить N правок…».

### 5.3 Live E2E на копии фикстур (`scratch\gui_e2e\`)

Подготовка: `scratch\gui_e2e\library` = `fixtures\library\*` + `fixtures\flac_library\*` (без
`manifest.json`), 17 файлов (5 MP3 + 12 FLAC). CLI до применения: 17 треков, ok 2, fixable 8
(4 MP3 + 4 FLAC), 23 правки, with_warnings 3, unreadable 4, unsupported 2, no_id3 1.

Клики (`e2e_fixture.ps1`, реальная мышь): «Сканировать» (координаты 1038,100) → вкладка «Можно
исправить» (165,272) → 3-я строка FLAC `Artist — Album/02_fix.flac` (220,462) → «Применить 23
правки…» (953,707) → центр янтарной кнопки подтверждения, найденный по скриншоту (719,546) →
повторный «Сканировать». Скриншоты `04`–`08` подтверждают: 17 / 2 / 8 (23 правки в 8 файлах) /
3 / 7 → выбран FLAC с 6 правками → диалог с реальным бэкап-путём → тост «Готово: 8 файлов
исправлено, 0 ошибок», 17 / 10 / 0 / 3 / 7, все строки `ОК` → повторный скан 0 fixable.

Независимая проверка `verify_fixture.py` (Python 3.13.3 + mutagen 1.48.1, собственный разбор
ID3/FLAC-блоков), **exit 0, VERIFY OK**:

- на диске изменены ровно 8 fixable-файлов, остальные 9 байт-в-байт равны фикстурам;
- создан один бэкап `scratch\gui_e2e\library-guard-backups\261456493660700` с 8 файлами,
  каждый байт-в-байт равен оригиналу;
- `library-guard.exe scan <copy>`: ok 10, fixable 0, readable_mp3 4, readable_flac 6,
  unreadable 4, unsupported 2, with_warnings 3; `fix` без `--apply`: `changed_count=0`,
  `failed_count=0`;
- 4 MP3: аудио-хвост после ID3 байт-в-байт совпадает с оригиналом, major-версия ID3 не
  изменилась, теги mutagen равны значениям `after` из отчёта до применения;
- 4 FLAC: аудио-кадры после метаданных байт-в-байт совпадают, блоки кроме `VORBIS_COMMENT` и
  `PADDING` (STREAMINFO и др.) не изменились, Vorbis-комментарии равны `after`.

### 5.4 Live на реальной библиотеке (только чтение)

`e2e_real_scan.ps1`: запуск `library-guard-gui.exe --library Q:\music\library`, один клик
«Сканировать», ожидание готовности. `scan_seconds=2.31`, `saw_not_responding=False`, после скана
`alive=True, responding=True, title=library-guard`; процесс остановлен `Stop-Process -Force`
(exit −1 — принудительное завершение). Скриншоты `01`–`03`. Кнопка «Применить» не нажималась.

Снимок `Q:\music\library` до и после (`scratch\gui_e2e\library_before.json`,
`library_after.json`): 7 952 файла, `changed=0 removed=0` — размеры и `LastWriteTimeUtc.Ticks`
всех файлов совпадают (**LIBRARY UNCHANGED**). После всех прогонов процессов
`library-guard-gui`/`library-guard` не осталось.

## 6. Что не проверено / риски

- **Блокировка UI-потока на время `scan_root`/`fix_root`** (см. §3.2): на реальной библиотеке
  скан занял 2.31 с и окно не успело попасть в «Not responding», но применение 95 файлов с
  бэкапом ~0.5 ГБ может быть дольше; на реальной библиотеке `apply` не запускался (запрещено
  условиями). Для продакшна желательно вынести эффекты в фоновый поток/канал (см. §3.2).
- Live-проверка ошибок применения (частичный `failed_count > 0`, `GuardError`, сбой повторного
  скана) — только headless-тесты; live проверена только ошибка скана несуществующего пути.
- Live не проверялись: ввод текста в поле пути/поиска с клавиатуры (headless — да), hover/pressed
  и анимация `fade_enter`, ресайз окна мышью (минимум 1140×680 — headless), закрытие окна
  крестиком (цикл завершается по `poll_inputs_with == false` / `w.quit`), DPI 125–150%
  (скриншоты при 100%).
- В списке по-прежнему нет видимой полосы прокрутки (колесо мыши + автопрокрутка к выбранному
  треку), клавиатурной навигации стрелками нет.
- Поиск идёт по `title/artist/album/album_artist/path`, без транслитерации и морфологии.
- `pkg/ui` на Windows помечен experimental; `package.lock` пинит `v0.0.23` (`f3fc22cb…`).
  Сборка требует LLVM 21.1.8 + VS Build Tools + Windows SDK. На чистой машине без кэша нужен
  `blood pkg fetch` (сеть до GitHub) — provenance-receipt для `ui` появляется после fetch.
- `empty_catch_swallow` в `gui_main.blood` устранён: preview бэкапа при сбое пишет строку в
  stderr и передаёт `""` (тогда `fix_root` сам выбирает каталог), справка `--help` логирует
  ошибку записи и возвращает 1.
- Расхождение прототипа и финала: убраны демо-данные, `--empty/--scanning/--error/--dialog/
  --applied`, тики скана и авто-скрытие тоста; «Открыть демо-данные» заменено на «Изменить путь»;
  «Применить» всегда вызывает реальный `fix_root` + повторный `scan_root`.
