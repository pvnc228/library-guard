# Независимое ревью ядра `library-guard` (Blood 0.0.23)

Дата: 2026-12-27. Область: только `Q:\music\library-guard\` (корневые `*.blood`, `scratch\review\`, этот отчёт).
Реальная `Q:\music\library` использовалась **только на чтение** (`scan`); `fix --apply` на ней не запускался.
`package.blood`, `fixtures\`, `scratch\gui_lab\`, `docs\gui\`, `.tooling\`, `.ref\` не изменялись; на `G:\` ничего не писалось.

## 1. Итог

- Найдено и исправлено **4 дефекта** (все с регрессионными тестами или проверкой до/после):
  1. дубликат `TXXX:MusicBrainz Album Id` частично переписывался и оставлял второй устаревший кадр;
  2. read-only файл (Windows `FILE_ATTRIBUTE_READONLY`) перезаписывался с потерей атрибута;
  3. `fix --only ""` / `--only ./` / `--only .\` молча отключал фильтр и выбирал **всю** библиотеку;
  4. не-ASCII байты в ID-кадра давали ложный `fixable` в `scan` (apply затем падал на in-memory verify, не портя файл).
- Финальные Blood-проверки: `blood check` exit 0, `blood lint` exit 0 (одно старое advice), `BLOOD_NO_VERDICT_CACHE=1 blood test` — **35 picked / 35 executed / 35 passed / 0 failed**, `blood build` exit 0.
- `scan Q:\music\library` (exit 0, 2.03 s, stderr 0) **байт-в-байт** совпал с `scratch\scan-real.json` (1 992 047 байт, sha256 `7f842ba4f131c2b8…`); метаданные всех 7952 файлов и 301 каталога до/после не изменились.
- Подтверждённые числа: `files_scanned=7952`, `audio=5691` (`mp3=3840`, `flac=1754`, `m4a=97`, `other_audio=0`), `readable_mp3=3836`, `unreadable=4`, `unsupported=0`, `ok=3759`, `fixable=77`, `with_warnings=2224`; warnings: `missing_year=1328`, `spam_url=19`, `tpe2_collab=47`, `track_total_present=1441`.

## 2. Найденные дефекты и исправления

### D1. Дубликат `TXXX:MusicBrainz Album Id` (исправлено)
- Где: `id3.blood`, `analyze_tag`, ветка `TXXX`.
- Условие: два и более `TXXX` с точным `desc == "MusicBrainz Album Id"`.
- Последствия до фикса: выбирался только первый; `fix --apply` переписывал первый, второй оставался байт-в-байт. `scan` после этого показывал `ok`, но mutagen на таком файле читал `канонический-id\0second-stale` (склеенные значения), т.е. «исправленный» файл для читателя оставался противоречивым.
- Исправление: второй и последующий целевой `TXXX` → `unsupported` (`duplicate target frame TXXX:MusicBrainz Album Id`), файл не изменяется — как уже было для дублей `TPE1/TPE2/TALB/TIT2/TRCK/TPOS/TDRC/TYER`.
- Тест: `id3_tests.blood` — `"duplicate MB TXXX frames are rejected as unsupported"` (бывший тест, закреплявший частичное обновление, переписан). Внешний синтетический фикстур `18. v24_dup_txxx_mb.mp3`: до фикса apply менял файл и mutagen видел `…\0second-stale`; после — статус `unsupported`, файл не тронут, бэкап не создан.
- На реальной библиотеке дублей нет (подтверждено: `scan` byte-identical).

### D2. Read-only файл перезаписывался, атрибут readonly терялся (исправлено)
- Где: `cli.blood`, `apply_one`.
- Условие: целевой MP3 с `FILE_ATTRIBUTE_READONLY` (Windows) / без права записи (POSIX), при этом `fix --apply` выбрал файл.
- Последствия до фикса (реальный Windows-прогон): `Fs.write` (`std.os.save_atomic`) снимает `FILE_ATTRIBUTE_READONLY` и заменяет файл; было `exit 0`, `changed_count=1`, `status="changed"`, содержимое изменено, readonly снят. Спецификация §5.4 требует «readonly снимать нельзя — пропуск».
- Исправление: перед backup/записью в `apply_one` целевой файл открывается `std.sys.Fs.open(full, OpenHow.WriteOnly)` и сразу закрывается; ошибка → `status="failed"`, `error="target not writable: …"`, `failed_count++`, `exit 1`, оригинал не тронут, бэкап не создаётся (замены не было). Заодно так же рано отсекается файл, занятый другим процессом без share-write.
- Тест: `cli_tests.blood` — `"read-only target fails without touching file or creating backup"` (native: `TempDir` + `SystemFs` + `set_file_mode(fd, 0o444)`). Внешняя проверка: до фикса `exit 0 changed=1`; после — `exit 1 failed_count=1`, байты оригинала совпадают, `IsReadOnly=True`, `mode 0o100444`, бэкапа и temp-файлов нет.

### D3. `--only` с пустым/сводящимся к пустому путём отключал фильтр (исправлено)
- Где: `cli.blood`, `parse_args` (ветки `--only`, `--backup`).
- Условие: `fix <dir> --only ""`, `--only ./`, `--only .\` (после `normalize_rel_arg` значение становилось `""`).
- Последствия до фикса (проверено на копии `scratch\review\cli\only3`): `fix ... --only ./` возвращал `exit 0`, `changed_count=2`, `results=7` — фильтр фактически означал «вся библиотека». Для `--apply` это могло привести к массовой правке вместо точечной.
- Исправление: пустое значение `--only` (включая сводящееся к пустому после нормализации `\`→`/` и снятия ведущего `./`) и пустое значение `--backup` теперь дают usage-ошибку `exit 2` до любого скана/записи.
- Тест: `cli_tests.blood` (`parse_args` дополнен 4 кейсами); внешний `cli_probe.py` — 4 usage-кейса в общем цикле, плюс прежние проверки traversal/отсутствующего пути.

### D4. Не-ASCII байты в ID кадра: ложный `fixable` (исправлено)
- Где: `id3.blood`, `parse_body`.
- Условие: 4-байтовый ID кадра содержит байт ≥ `0x80` (например `FF 41 42 43`).
- Последствия до фикса: `parse_body` декодировал ID через `from_utf8_lossy`, заменяя невалидный байт на 3-байтовый U+FFFD; `scan` показывал `fixable`; `build_new_file` при сериализации писал уже 6 байт ID и ломал раскладку, но `verify_new_file` это ловил: `fix --apply` возвращал `failed_count=1` (`new ID3 still needs fixes (unreadable): frame … overruns ID3 tag`), оригинал не тронут, exit 1. Т.е. порчи не было, но scan обещал невыполнимую правку.
- Исправление: в `parse_body` любой байт ID ≥ `0x80` → `unreadable` (`non-ASCII frame id bytes`) до любых планов. ASCII-ID (включая нестандартные) по-прежнему сохраняются без изменений.
- Тест: `id3_tests.blood` — `"non-ASCII frame id is unreadable and never built"`; внешний bad-набор `invalid_frame_id.mp3` ожидает `unreadable` и отсутствие изменений при `fix --apply`.

## 3. Что проверено (независимые прогоны)

Все артефакты — в `scratch\review\`. Скрипты независимы от кода guard: свой парсер/сериализатор ID3 (`id3lib.py`), фикстуры собираются вручную, оракул — Python 3.13.3 + mutagen 1.48.1 и реальный `library-guard.exe`.

### 3.1 Blood
- `blood --version` → `blood 0.0.23 (#5451f8f8, store vintage #ce5d0f30)`, exit 0.
- `blood check` → `ok: check`, exit 0.
- `blood lint` → exit 0; единственное `advice lint[swappable_str_params]` на `library_guard.error_report_version` (существовало до правок).
- `blood test` (кэш) и `BLOOD_NO_VERDICT_CACHE=1 blood test` → 35/35 executed/passed, exit 0. Отдельно проверено, что `--seeds 0:8` выбирает только 2 seeded property-теста и пропускает 33 не-seeded (`skipped=33`), поэтому для честного полного прогона использовался `BLOOD_NO_VERDICT_CACHE=1` (общий кэш Blood не удалялся).
- `blood build library_guard.main -o library-guard.exe` → `ok: built`, exit 0; итоговый exe 594 944 байт.
- `blood test --engine vm`/native отдельно не гонялись: auto-режим уже исполняет VM tape-тесты и native host-тесты; все 35 прошли.

### 3.2 Синтетика (`scratch\review\synth_test.py`, `id3lib.py`)
- 20 «хороших» MP3: v2.3/v2.4, UTF-8/UTF-16LE/UTF-16BE/Latin-1 (в т.ч. байты 0x80–0xFF), эмодзи surrogate pairs, `TXXX` с BOM у desc и value и без BOM у value, `APIC` > 64 КБ (до ~72 КБ), `USLT`/`COMM`/`TCON`/`WOAR`/`TLEN`/`PRIV`/неизвестные кадры и намеренно «грязный» чужой `USLT` с невалидным UTF-8, ID3v1-хвост (`TAG`, 128 байт), тег ровно в EOF без аудио, padding 100 000 байт, нулевой padding с ростом до `frames+4096`, пустой тег `tag_size=0`, пустой `TIT2` → `Sitkom`, пустой `TALB` → `Singles`, missing TPE2 → fallback TPE1, TXXX с другим регистром desc, дубль MB TXXX.
- Результат после фиксов: `scan` exit 0, read-only (sha256+size+mtime до/после), dry-run не пишет и не создаёт backup; apply: `changed=16 failed=0`; все 16 изменённых проверены по байтам: версия сохранена, хвост включая ID3v1 идентичен, чужие кадры (payload+flags+порядок) байт-в-байт, неизменённые целевые кадры raw байт-в-байт, изменённые v2.4 пишутся UTF-8, v2.3 — UTF-16BE BOM; mutagen читает все значения; второй scan — `ok` (дубль TXXX остался `unsupported`), второй apply — 0 изменений, mtime/байты не менялись, backup2 не создан, temp-файлов нет.
- 38 «плохих»/краевых файлов: 0-байтный, LRC-текст, 8-байтный `ID3`, обрезанный тег, `tag_size=0x0FFFFFFF` при малом файле, невалидный synchsafe заголовок, ненулевой padding (оба вида), обрыв кадра v2.4/v2.3, `0xFFFFFFFF` размер кадра, невалидный synchsafe кадра, overlong/surrogate/continuation UTF-8, odd UTF-16, несбалансированные surrogate, отсутствие BOM, пустой payload текстового кадра, неизвестная кодировка, malformed `TXXX` (в т.ч. чужой), v2.2, flags заголовка `0x80/0x40/0x20/0x10`, ненулевые flags целевых `TPE1`/`TXXX`, дубли `TPE1/TPE2/TALB/TIT2/TPOS/TDRC/TRCK`, `no_id3`, чужой кадр с ненулевыми flags, не-ASCII frame id. Все статусы соответствуют ожиданиям, процесс не падал, `fix --apply` на bad-наборе вернул exit 0, `changed=0 failed=0`, ни один файл не изменён.
- Отдельный `edge_probe.py`: подтверждены invalid UTF-8 → `unreadable`, все допустимые `TXXX`-кодировки декодируются, пустые целевые кадры, `tag_size=64` из одних нулей, uppercase MB id переписывается, `TXXX` с пустым value, no TPE2 fallback, `U+0130`/греческий финал/ NBSP (см. §4).

### 3.3 CLI/безопасность/реальный NTFS (`scratch\review\cli_probe.py`, 95 PASS / 0 FAIL)
- Коды выхода: без аргументов/неизвестные флаги/пустые значения → 2, stdout пуст, usage в stderr; `--help`/`-h`/`--version` → 0; отсутствующий каталог/файл вместо каталога → 1, stderr `library-guard:`; ошибки `--only`/guard → 1.
- `scan`: read-only (все байты+mtime не меняются), детерминированный байт-в-байт вывод, UTF-8 JSON, относительный корень, корень с `/`, корень с `\`, `scan .` из каталога, uppercase `.MP3`, кириллица и пробелы, пустой каталог; `scan` файла-корня → 1.
- `fix` dry-run: exit 0, `apply=false`, `backup_dir=""`, ни байт/mtime, ни backup-каталога; `--backup` в dry-run игнорируется.
- `fix --apply --backup <снаружи>`: 3/3 изменённых, бэкап содержит полные исходные файлы только изменённых, хвост/чужие кадры сохранены; неизменённые файлы байт-в-байт; temp/лишних файлов нет; повторный `scan` fixable=0; повторный `apply` — 0 изменений, backup2 не создаётся, mtime не меняются.
- `--only`: `Sub Dir\a.mp3`, `.\Sub Dir\B.MP3` (ASCII-регистр), кириллица+пробелы; missing/traversal `..\..`/`Sub Dir\..\..`/`/` /абсолютный/`Sub Dir\.\a.mp3`/`Sub Dir//a.mp3`/каталог → exit 1, ничего не пишется; внешний decoy `..\decoy\outside.mp3` не тронут; `--only` на `ok` → 0 изменений без backup; на unreadable → skipped с error, exit 0; dry-run на fixable → changed_count=1 без записи. Кириллица в другом регистре не матчится (`--only` регистронезависим только для ASCII) — см. §4.
- Backup guard: `--backup` внутри (подкаталог, сам корень, `.\..\`, смена регистра, относительный путь, symlink внутрь библиотеки) → exit 1 `outside the library`, файлы не тронуты, каталог не создан; путь с несуществующим компонентом перед `..` → exit 1; backup-путь существующим файлом → `failed_count=1`, оригинал цел, temp нет; дефолтный backup создаётся как `<parent>/library-guard-backups/<stamp>/…` вне библиотеки (проверено на `scratch\review\cli\default\library`) и содержит оригинал; относительный корень + относительный `--backup` работают.
- Сбои: настоящий read-only файл и файл, удерживаемый чужим `CreateFileW` (share read only) → exit 1, `failed_count=1 changed=0`, оригинал цел, backup не создан, temp нет; backup-путь занят файлом → failed, оригинал цел.
- Симлинки: файловый symlink `.mp3` → `unreadable: not a regular file`, не разыменовывается; symlink-каталог не обходится (`files_scanned` не включает содержимое); `fix --apply` не меняет ни ссылки, ни цели; `--backup` через symlink внутрь библиотеки отклонён. (Blood-загрузчик отказывается видеть symlink-объекты внутри дерева пакета, поэтому `cli_probe.py` удаляет тестовые ссылки сразу после проверки; сейчас reparse-point под `scratch\review` нет.)
- Замечено, но не менялось: `fix -x` (один дефис без корня) трактуется как путь-корень и даёт exit 1 `io NotFound`, а не usage 2 (`scan -x` даёт 2). Не реализованы предложенные в §5.1 спецификации `--library`, `--json`, `--backup-dir`, `--limit`, `--full-backup`, `--strict` (см. §4).

### 3.4 Реальная библиотека (read-only)
- `scratch\review\real_scan_review.py`: снимок метаданных (size+mtime_ns) 7952 файлов и 301 каталога до и после; `library-guard.exe scan Q:\music\library` exit 0, stderr 0, 2.03 s, 1 992 047 байт.
- Снимок после: `changed=0 added=0 removed=0 dirs_changed=False`.
- Вывод **побайтно равен** `scratch\scan-real.json` (sha256 `7f842ba4f131c2b8…`); все числа и warnings совпали (см. §1). `readable_mp3 + unreadable + unsupported = 3836+4+0 = 3840 = mp3`; `audio = 5691`.
- Отдельно: в отчёте `date_non_year` стоит у **1** файла (`12 No Cameraman Around.mp3`, `TDRC=2024-07-10`), а `missing_year` у 1328; независимый перебор `scan-real.json` подтверждает только одно не-`YYYY` значение года среди читаемых MP3 (в тексте `mvp-spec.md` §3.2 упомянуто 39 — это расхождение исходного описания, не кода guard; свежий scan воспроизводит 1/1328).

### 3.5 Копия реальных файлов (`scratch\review\realcopy_review.py`, 113 PASS / 0 FAIL)
- 14 файлов в `scratch\review\realcopy\library`: 13 разных реальных MP3 (v2.4 и v2.3; с `APIC` 120–990 КБ, `USLT`, `COMM`, `WOAR/WOAF/WOAS`, `TLEN`, `TCON`, `TYER/TDAT` в v2.3; `12 No Cameraman Around.mp3`; пустой `TIT2` у `Boulevard Depo`; пустой `TALB` у `SEMATARY & Ghost Mountain`; `i61/tuborosho`; `TVETH, BATO`; `LIL KRYSTALLL`; 0-байтный `Yeat`; LRC-как-mp3 `Ken Carson`) + копия `Bladee — Lordship` с расширением `.MP3`.
- `scan`: 14/scanned, 12 readable, 9 fixable, 3 ok, 2 unreadable; отчёты по каждому файлу совпали с `scratch\scan-real.json` (кроме пути у `.MP3`-копии); scan не изменил копию (sha256+mtime).
- dry-run не изменил файлы; `fix --apply --backup`: `changed=9 failed=0`, exit 0; backup содержит полные оригиналы ровно 9 изменённых; temp-файлов нет.
- Для каждого изменённого: версия сохранена, аудио+ID3v1-хвост байт-в-байт, чужие кадры (включая `APIC/USLT/COMM/WOAR/WOAF/WOAS/TLEN/TCON/TPE2`) payload+flags+порядок байт-в-байт, неизменённые целевые кадры raw байт-в-байт; mutagen читает новые значения, все заявленные `changes[].after` видны в mutagen; `mb_album_id` = `md5(TPE2.lower().strip() + "---" + TALB.lower().strip())`; `TPOS=1/1`; `TPE2` не изменён; `TDRC=2024` у `12 No Cameraman`; `TIT2=Sitkom` и отсутствие выдуманного `TDRC` у `Boulevard Depo`; `TPE1` у `i61` = `i61 / tuborosho`, у `TVETH` = `TVETH / BATO`; `TALB=Singles` у `GLOOMROOM`.
- Повторный scan: fixable=0, ok=12, unreadable=2, `issues=[]` у всех читаемых; повторный apply: 0 изменений, backup2 не создан, mtime/байты не менялись.

## 4. Наблюдения и отклонения от `mvp-spec.md` (не исправлялись)

1. **CLI-интерфейс** реализован как `scan <dir>` и `fix <dir> [--apply] [--only REL] [--backup DIR]`, JSON всегда в stdout. Предложенные в §5.1 `--library`, `--json`, `--backup-dir`, `--limit`, `--full-backup`, `--strict` отсутствуют; `--backup` вместо `--backup-dir`. Это осознанный/фактический интерфейс сборки, не баг кода; спецификация §5 названа «предлагаемый объём».
2. **Backup/атомарность**: по умолчанию бэкап пишется в `<parent of resolved root>\library-guard-backups\<Clock.now()>` (не в `library-guard\backups\<utc>`), в формате полного исходного файла (не «ID3-блок + manifest»), проверяется только длина бэкапа. Lock-файла от параллельного запуска и ретраев rename нет; при занятом файле — `failed`, exit 1, оригинал цел. Реализована атомарная замена через `std.sys.Fs.write` (temp в той же папке + fsync + rename). Спецификация §5.4 описана иначе — при необходимости это отдельная задача, не меняющая корректность одиночного запуска.
3. **Unicode-семантика формулы**: `std.text.trim` — только ASCII-пробелы, `std.text.lower` — простой Unicode-lower (не контекстный Python `str.lower()`). На экзотике md5 расходится с Python-формулой:
   - `TPE2="ΟΣ", TALB="Σ"`: guard `8fc0e709-feef-a0cd-8e65-7fd4c249e872`, Python `5967c599-c4db-c557-c1bf-26211348f554` (финальная сигма);
   - `TPE2="İSTANBUL", TALB="İ"`: guard `7381c9fa-cd5e-9e0a-ecd0-523b149c0e1d`, Python `68836828-7e4c-c4b3-1850-ac0b29aff445` (U+0130);
   - NBSP вокруг `A`/`Singles`: guard `fc9985fd-56fe-7c46-3750-632fa45caa88`, Python после `strip()` — `1902f6c3-0a6a-3b18-a0dd-a85b4da366e4`.
   На реальной библиотеке расхождений нет (scan и 14 реальных копий совпали с формулой); риск только для будущих тегов с греческим/турецким/Unicode-пробелами. Для полного соответствия Python потребовалась бы таблица SpecialCasing/Unicode whitespace — вне объёма MVP.
4. **`TXXX:MusicBrainz Album Id` с пустым TPE2**: fallback идёт на **нормализованный** итоговый `TPE1` (например `i61/tuborosho` → `i61 / tuborosho`, проверено синтетикой: `37d23aa8-59d6-5c6c-670b-7209bc3bbb6a`). Спецификация не уточняет raw или итоговый TPE1; в библиотеке TPE2 есть у всех 3836 читаемых MP3, так что на реальных данных не проявляется.
5. **Malformed чужой `TXXX`**: если у `TXXX` с flags=0 не декодируется desc/value (например payload `[0x03]` без NUL), весь файл помечается `unreadable` (`malformed TXXX frame: …`), хотя mutagen такой кадр просто игнорирует. Это консервативный отказ без записи; безопасно, но строже спецификации.
6. **`no_id3` не учитывается в счётчиках summary**: MP3 без ID3v2 (начинается с MPEG-синхро) получает `tracks[].status="no_id3"` и `error="missing ID3v2 tag"`, но в `ScanReport` нет поля `no_id3`; поэтому `mp3` может быть больше `readable_mp3 + unreadable + unsupported` (на тесте: 7 против 6). В реальной библиотеке таких файлов нет (все 3840 MP3 имеют ID3v2 либо unreadable). Поле не добавлялось, чтобы не менять JSON-схему/GUI-контракт.
7. **`--only`**: регистронезависимость только ASCII (`eq_ignore_ascii_case`); `--only "кириллица папка/ФАЙЛ…"` при реальном `Кириллица папка/файл…` даёт exit 1 `not found`. Внутренние `.`/`..`/двойные слэши не нормализуются (нет совпадения → exit 1). Это безопасно (сопоставление только с путями, полученными обходом root; traversal наружу невозможен), но не полноценный path-normalize.
8. **Канонический словарь `canonical_artists.json`/транслит** не подключён: `normalize_artist` делает clean/split/dedup без лукапа (поэтому `suicideboys` не превращается в `$`, но и не канонизируется). По спецификации §2.1 в текущей библиотеке 0 попаданий; изменение поведения — отдельная задача.
9. **Заголовок ID3**: байт revision не проверяется и при записи сбрасывается в 0; флаги заголовка ≠0 → `unsupported` (unsync/extended/footer). Спецификация MVP это допускает (rev=0, flags=0).
10. **Атрибуты файла**: кроме readonly-проверки, при атомарной замене не сохраняются прочие атрибуты Windows (hidden/system/ACL/creation time) и POSIX ACL; `Fs.write` создаёт новый файл. В библиотеке таких файлов не проверялось; остаточный риск.
11. **Производительность/память**: `inspect_one` читает тело тега целиком (до 256 МиБ по synchsafe-заголовку и размеру файла); гигантский валидный тег может потребовать много памяти. На реальной библиотеке максимальный тег ~410 КБ (по спеке); проверялся только отказ при `tag_size > file_size-10`, не реальный 200-МиБ файл.

## 5. Качество тестов автора

- 35 тестов (`norm_tests.blood` 8, `id3_tests.blood` 15, `cli_tests.blood` 12) — все реально исполняются fresh-прогоном (`BLOOD_NO_VERDICT_CACHE=1`) и проходят; слабых/тавтологических, проходящих при сломанном поведении, в проверенных путях не обнаружено: тесты парсера проверяют точные ошибки/статусы, порядок и payload чужих кадров, аудио-хвост, размеры тега/padding, v2.3/v2.4-версии, kw-фреймы, `TXXX`; CLI-тесты проверяют MemFs dry-run/apply/only/backup guard/SimFs-фолты; property-тесты гоняют 8 seed-кейсов.
- Однако до ревью: тест `"duplicate MB TXXX frames are updated in place…"` закреплял дефектное поведение D1; не было тестов на read-only, на не-ASCII frame id, на пустой `--only`; не было теста на post-write rollback (ветка `verify`-ошибки в `apply_one` проверена только чтением кода; SimFs-тесты покрывают только сбой backup-write и target-write). Наши регрессионные тесты добавлены в `id3_tests.blood` и `cli_tests.blood`.
- Настоящие FS-эффекты (read-only, чужие блокировки, симлинки, реальные `Fs.write` failure) в Blood-тестах не покрыты — проверялись внешним `scratch\review\cli_probe.py`.

## 6. Не проверено / остаточные риски

- **Post-write rollback** (`verify_new_file` после записи → восстановление оригинала через `Fs.write`) не удалось принудительно вызвать на реальной ФС; путь проверен только чтением кода и косвенно через `verify_new_file`/SimFs-фолты до записи. Риск: при сбое чтения после успешной замены остаётся попытка восстановления исходных байт из памяти; если и она упадёт, в отчёте будет `restore failed`, файл может остаться новым/повреждённым (крайний случай двойного сбоя).
- Не проверялись: настоящие 200+ МиБ ID3-теги, больше 1 млн файлов/глубина >2 (на библиотеке глубина 2), нечитаемые подкаталоги (walk_dir их молча пропускает, отдельного отчёта нет), Windows 8.3/короткие имена и UNC-пути в backup guard, сетевые ФС, конкурирующие запуски `fix` без lock-файла, антивирус/открытые дескрипторы Navidrome во время rename, поведение Navidrome/Feishin после правки (проверено только mutagen + собственный парсер).
- Межплатформенность (POSIX): тесты и реальные прогоны только Windows x64; POSIX-ветки `std` не запускались. Read-only на POSIX покрыт только логикой `open(O_WRONLY)`.
- Остаточные риски по данным: Unicode-формула на экзотике (§4.3), отсутствие канонизации артиста (§4.8), потеря не-readonly атрибутов/ACL при замене (§4.10), строгий отказ на malformed чужом `TXXX` (§4.5), неполный CLI относительно §5.1 (§4.1–4.2), отсутствие счётчика `no_id3` (§4.6).

## 7. Изменённые файлы

- `id3.blood` — `parse_body` (не-ASCII frame id → unreadable), `analyze_tag` (дубль целевого `TXXX` → unsupported).
- `cli.blood` — `apply_one` (проверка записи `open(WriteOnly)` до backup/замены), `parse_args` (пустые/сводящиеся к пустым `--only`, пустой `--backup` → usage).
- `id3_tests.blood` — обновлён тест дубля `TXXX`, добавлен тест не-ASCII frame id.
- `cli_tests.blood` — добавлен native-тест read-only; расширен тест `parse_args`.
- `scratch\review\*` — независимые проверки/фикстуры (`id3lib.py`, `synth_test.py`, `edge_probe.py`, `cli_probe.py`, `real_scan_review.py`, `realcopy_review.py`, `summarize_scan.py`, `statprobe\`), выводы прогонов.
- `docs\review-core.md` — этот отчёт.
- `library-guard.exe` пересобран из финального кода.
