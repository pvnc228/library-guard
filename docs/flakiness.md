# Flakiness & determinism audit — library-guard (Blood 0.0.23)

Дата: 2026-12-27 (сессия 02:11–02:20 UTC+3). Отдельный агент-стресс-тестер, исходники `*.blood`, `fixtures/`, `package.blood`, `docs/*` (кроме этого файла) не изменялись.
Окружение: Windows, Windows PowerShell 5.1, Blood 0.0.23 (`#5451f8f8, store vintage #ce5d0f30`), LLVM/Clang 21.1.8 из `.tooling`, Python 3.13.3.
Артефакты стресс-теста: `scratch/flaky/` (логи `*.log`, `determinism-summary.json`, `verify_determinism.py`, финальная копия `run1/library`).

Проверяемый бинарник: `library-guard.exe` SHA-256 `919715981992ea2dd1f3a7f5b70d4b832c1fb1ec2178b33df7ffda14f7fe0820`.
SHA-256 корневых исходников на старте и в конце аудита совпали (параллельных правок в ходе прогонов не зафиксировано):

| Файл | SHA-256 |
|---|---|
| `cli.blood` | `eefd5815c59a683091fc3d3411b1c6b69f017bb08ac0dcd4c25b52e1c150bd6c` |
| `cli_tests.blood` | `e8dbf6b89b6dfde2256822973301ae3f13a1547f6e64df39ba73faacadab9545` |
| `id3.blood` | `e4443c32dbc376baccdaf24e6c833d4dfaf8b32f0f8851fd6ec01016e0041d05` |
| `id3_tests.blood` | `664ee2e1d139b4d7cce103dd8555d21d5648b183ce8c64757067e2f248c1b6cf` |
| `model.blood` | `c34885662ab4b500622a26159546b29f8df8b7c0ff9ae2d4446077c17c0c720b` |
| `norm.blood` | `7f32a3a0d94ba417c621e8b8c95c7b11f8af9affced5ddad3d021fa782f28d69` |
| `norm_tests.blood` | `e405cf6e8a04031c15110c415d165f2cac15c3d2d85d2c4a6b77e91f6f1346b8` |
| `library-guard.exe` | `919715981992ea2dd1f3a7f5b70d4b832c1fb1ec2178b33df7ffda14f7fe0820` |

---

## 1. Статический разбор тестов и ядра

Просмотрены `norm_tests.blood`, `id3_tests.blood`, `cli_tests.blood`, `norm.blood`, `id3.blood`, `cli.blood`, `model.blood`.

| Источник нестабильности | Факт в коде | Вывод |
|---|---|---|
| Время (`Clock.now`) | Единственное использование — `cli.blood:454`: `stamp = "${std.sys.Clock.now()}"` для имени бэкап-папки только при `apply && --backup` не задан. `scan_root` Clock не требует. Все тесты, вызывающие `fix_root` (включая дефолтный backup), обёрнуты в `provide { std.sys.Clock.Fixed }` (`cli_tests.blood:286,360,387,414,429,445,463,502`). | В тестах зависимости от реального времени нет. В реальном CLI без `--backup` поле `backup_dir` в JSON намеренно содержит timestamp и меняется от запуска к запуску; с `--backup <dir>` вывод детерминирован. |
| Random / Tape | `std.sys.Random` и случайности в исходниках нет. Два Tape-теста в `norm_tests.blood`: `normalize_artist idempotent property` (строки 81–91: `t.uint_span(0, 24)` + `t.utf8(...)`) и `mb id shape property` (строки 93–102: дважды `t.utf8(t.uint_span(0, 30))`). | Оба — pure VM-тесты. Дефолтный `blood test` гоняет `cases=8` (seeds 0..7) на тест. Сидирование: `--seed N` (1 seed), `--seeds START:COUNT` (`COUNT` seed'ов `START..START+COUNT-1`), `--replay TOKEN`; `--seeds`/`--seed` пропускают тесты без `seed`-параметра (`not a seeded test`), поэтому для native-тестов они не подходят. `--engine native` для Tape отказывает. |
| Кэш вердиктов | Дефолтный `blood test`: `executed=10 cached=23 passed=33` — 23 pure-теста берутся из кэша, 10 host-effectful/`RunDependent` исполняются каждый раз. В `--json` у Tape-тестов на дефолтных seed'ах `cached=true`. Повторный `--seeds 0:5` без env-переменной всё равно дал `executed=2 cached=0` (`cached=false`), т.е. seeded-прогоны исполняются заново. `BLOOD_NO_VERDICT_CACHE=1` (из `blood test -h`) сбрасывает кэш вердиктов и исполняет все 33. | Кэш может маскировать исполнение pure-тестов; для стресса использованы `BLOOD_NO_VERDICT_CACHE=1` и seed-флаги. Ложных «pass» после правок не выявлено (head-хэш в `--json` меняется вместе с источником). |
| Порядок обхода | `scan_root`: `walk_dir` → `tracks.sort_by(path)` (`cli.blood:270`), `warnings_summary.sort_by(code)` (`cli.blood:298`). `Map`/`Set`/`HashMap` в `cli.blood`, `id3.blood`, `norm.blood`, `model.blood` не используются. | Порядок вывода не зависит от порядка `walk_dir`. |
| Temp-файлы / общее состояние | Тесты работают только с `std.sys.MemFs` / `std.sys.SimFs` / `Env.Test` / `Stdio.Capture`; каждый `provide` создаёт свежий слой. Реальной ФС тесты не касаются. SimFs-fault тесты опираются на детерминированный счётчик операций (`eio_at: 2` и `3`). | Общих temp-файлов нет; гонок между тестами через ФС нет. |
| CWD / окружение | `relative_path and host joins` помечен Blood как `RunDependent` (использует `std.path.host_flavor()`), но проверки host-агностичны (`starts_with("/base")`). Тесты не читают реальное окружение (используют `Env.Test`). | На Windows стабильно; кросс-платформенность не проверялась. |
| Таймауты | Лимит по умолчанию 30 000 мс на тест (`limit_ms: 30000` в `--json`). Самый долгий свежий прогон: 1000 seed'ов ≈ 2.05 с; полный VM-прогон `norm_tests + id3_tests` ≈ 2.76 с. | Запас >10×; ассертов на время нет. `BLOOD_TEST_COHORT=0` замедляет полный прогон до 5.9–31.7 с (планировщик harness), но все тесты зелёные. |

---

## 2. Команды и результаты прогонов

Общий префикс для shell:

```powershell
$tooling = 'Q:\music\library-guard\.tooling'
$env:PATH = "$tooling\llvm-21.1.8\bin;$tooling\blood\bin;$env:PATH"
Set-Location 'Q:\music\library-guard'
```

### 2.1 `blood check` / `blood lint`

| Команда | Exit | Время | Вывод |
|---|---|---|---|
| `blood check` | 0 | 86 мс | `ok: check` |
| `blood lint` | 0 | 24 мс | 1 advice: `library_guard.error_report_version: advice lint[swappable_str_params] ...` (не ошибка, exit 0) |

### 2.2 `blood test` — дефолтные и свежие прогоны

| Серия | Команд | Exit | Сводка (все прогоны) | Время, мс |
|---|---|---|---|---|
| Дефолтный `blood test` (кэш включён) | 10 | 0 ×10 | `ok listed=0 picked=33 executed=10 passed=33 failed=0 skipped=0 refused=0 cached=23` | 880–957 |
| Свежий `BLOOD_NO_VERDICT_CACHE=1 blood test` | 5 | 0 ×5 | `ok listed=0 picked=33 executed=33 passed=33 failed=0 skipped=0 refused=0` | 1193–1323 |
| `BLOOD_NO_VERDICT_CACHE=1 blood test cli_tests.blood` | 5 | 0 ×5 | `picked=11 executed=11 passed=11 failed=0` | 952–1225 |
| `BLOOD_NO_VERDICT_CACHE=1 blood test id3_tests.blood` | 5 | 0 ×5 | `picked=14 executed=14 passed=14 failed=0` | 962–986 |
| `BLOOD_NO_VERDICT_CACHE=1 blood test id3_tests.blood cli_tests.blood` (обратный порядок) | 5 | 0 ×5 | `picked=25 executed=25 passed=25 failed=0` | 1004–1085 |
| `BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_COHORT=1 blood test` | 3 | 0 ×3 | `picked=33 executed=33 passed=33 failed=0` | 1181–1368 |
| `BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_COHORT=0 blood test` | 3 | 0 ×3 | `picked=33 executed=33 passed=33 failed=0` | 5922–31659 |
| `BLOOD_NO_VERDICT_CACHE=1 blood test --engine vm norm_tests.blood id3_tests.blood` | 1 | 0 | `picked=22 executed=22 passed=22 failed=0` (8 norm + 14 id3, Tape `cases=8` ×2) | 2759 |

Итого: 33 теста (31 native + 2 Tape VM). Ни одного `failed`/`refused`/`skipped` в полном прогоне.

### 2.3 Tape-тесты на seed'ах

Синтаксис проверен по `blood test -h`: `--seeds START:COUNT` (не `START:END`). Каждый seed — один case каждого из двух property-тестов; оба теста всегда в VM.

| Запуск | Seed'ы | Cases на тест | Результат | Время, мс |
|---|---|---|---|---|
| `blood test norm_tests.blood --seeds 0:100` | 0..99 | 100 | pass ×2, exit 0 | 903 |
| `... --seeds 0:5 --json` | 0..4 | 5 | `pass cases=5`, `ran=5`, `cached=false` | 822 |
| `BLOOD_NO_VERDICT_CACHE=1 ... --seeds 0:500` | 0..499 | 500 | pass ×2, exit 0 | 1404 |
| `BLOOD_NO_VERDICT_CACHE=1 ... --seeds 0:1000` | 0..999 | 1000 | pass ×2, exit 0 | 2020 |
| `... --seeds 1000:1000` | 1000..1999 | 1000 | pass ×2, exit 0 | 2038 |
| `... --seeds 2000:1000` | 2000..2999 | 1000 | pass ×2, exit 0 | 2093 |
| `... --seeds 3000:1000` | 3000..3999 | 1000 | pass ×2, exit 0 | 2044 |
| `... --seeds 4000:1000` | 4000..4999 | 1000 | pass ×2, exit 0 | 1986 |
| `... --engine vm --seeds 0:1000` | 0..999 (явно VM) | 1000 | pass ×2, exit 0 | 2028 |
| `... --seed 0` / `--seed 42` / `--seed 18446744073709551615` | по 1 | 1 | pass ×2, exit 0 (каждый) | — |
| Параллельные прогоны (см. 2.4) | 10000..12999 + 13000..15999 | 6000 | pass ×2, exit 0 | ~2–6 с/процесс |
| `BLOOD_NO_VERDICT_CACHE=1 ... --fuzz 5s` | fuzz | 3609 + 5342 | `pass`, exit 0, 0 падений | 10648 |

Сводно по seed-стрессу:
- Уникальных seed'ов на каждый property-тест: **11 001** (`0..4999`, `10000..15999`, плюс `2^64-1`; seed 0/42 входят в диапазон) → **22 002** уникальных property-case.
- Всего исполнено seed-case с учётом повторов: **12 608** на каждый из 2 тестов = **25 216** property-case, все `passed`, `failed=0`.
- Плюс fuzz: **8 951** case (mb id — 3 609, normalize_artist — 5 342), `failed=0`.
- Падений нет → replay-токены не потребовались.

### 2.4 Параллельные процессы

Три параллельных процесса `blood.exe` (Start-Process, разные seed-диапазоны/режимы; exit code снят после фикса PS-квирка с `$p.Handle`):

| Группа | Процессы | Exit | Сводка каждого |
|---|---|---|---|
| A2: `--seeds {13000,14000,15000}:1000` c `BLOOD_NO_VERDICT_CACHE=1` | 3 | 0, 0, 0 | `picked=2 passed=2 failed=0`, `pass cases=1000` ×2 |
| B2: полный `blood test` c `BLOOD_NO_VERDICT_CACHE=1` | 3 | 0, 0, 0 | `picked=33 executed=33 passed=33 failed=0` |
| C2: дефолтный `blood test` (общий кэш) | 3 | 0, 0, 0 | `picked=33 executed=10 passed=33 failed=0 cached=23` |

Гонок кэша/сборки/файлов не проявилось; время под конкуренцией росло (до ~6 с на процесс в A2/B2), но все прогоны зелёные. (Первичные группы A/B/C дали те же сводки, но их exit code не был снят из-за особенности PowerShell 5.1 `Start-Process`; группы A2/B2/C2 — повтор с корректным снятием exit code.)

---

## 3. Детерминизм CLI (`library-guard.exe`)

### 3.1 `scan` реальной библиотеки (read-only) — 5 раз

Команда: `library-guard.exe scan Q:\music\library` (5 последовательных запусков, stdout в файлы байт-в-байт).

| # | Exit | Время, мс | Байт | SHA-256 stdout |
|---|---|---|---|---|
| 1 | 0 | 1790 | 1 992 047 | `7f842ba4f131c2b8ba71987b09402650547d23b68d431a0eab2996e4bbd64c30` |
| 2 | 0 | 1559 | 1 992 047 | `7f842ba4f131c2b8ba71987b09402650547d23b68d431a0eab2996e4bbd64c30` |
| 3 | 0 | 1265 | 1 992 047 | `7f842ba4f131c2b8ba71987b09402650547d23b68d431a0eab2996e4bbd64c30` |
| 4 | 0 | 1797 | 1 992 047 | `7f842ba4f131c2b8ba71987b09402650547d23b68d431a0eab2996e4bbd64c30` |
| 5 | 0 | 1552 | 1 992 047 | `7f842ba4f131c2b8ba71987b09402650547d23b68d431a0eab2996e4bbd64c30` |

- stderr пуст (0 байт) во всех 5 прогонах; все SHA-256 совпали.
- Тот же хэш `7f842ba4...` у ранее созданных `scratch/scan-real.json` и `scratch/scan-real-first.json` — вывод совпал и с прошлыми прогонами.
- Счётчики отчёта: `files_scanned=7952, audio=5691, mp3=3840, flac=1754, m4a=97, other_audio=0, readable_mp3=3836, unreadable=4, unsupported=0, ok=3759, fixable=77, with_warnings=2224, tracks=3840`.
- Библиотека не изменялась: самые свежие `LastWriteTime` файлов — 25.12.2026; запускался только `scan`.

### 3.2 `scan` копии `fixtures\library` — 5 раз

Копия: `scratch/flaky/fixture-scan/library`; команда `library-guard.exe scan <копия>` ×5.

- Все 5 выводов: exit 0, **3 858 байт**, SHA-256 `a17a6112cb793495c5c3f31115d6e550637ada0714db3ce3f6d9494dd04bbad7` (идентичны байт-в-байт), время 7–12 мс.
- Сводка: `files_scanned=6, audio=6, mp3=5, ok=0, fixable=4, unreadable=0, with_warnings=1`.
- Треки: `Artist — Album/01. Track One.mp3` fixable `[title_leading_number, disc_empty, mb_id_mismatch]` (3 changes); `Artist — Album/02. Сайфер.mp3` fixable `[title_leading_number, disc_empty, mb_id_missing]` (3); `No Tags.mp3` `no_id3`; `Singles/03_no_year.mp3` fixable `[disc_empty, mb_id_missing]` + warning `missing_year` (2); `Singles/04_clean.mp3` fixable `[disc_empty]` (1).

### 3.3 `fix` dry-run — 3 раза на одной копии

Копия: `scratch/flaky/dryrun/library`; команда `library-guard.exe fix <копия>` ×3 без `--apply`.

- Все 3 прогона: exit 0, `apply=false`, `changed_count=4`, `failed_count=0`, `backup_dir=""`; stdout всех 3 побайтно идентичен (SHA-256 `052fac6d67861785472772c243395029dbd7fce7f7b20c2d8c2c6ec1ca398b6e`).
- Снимок всех 6 файлов до/после (SHA-256, размер, `mtime_ns`): изменений нет (`all_unchanged=true`, mtime совпал по всем файлам).
- Папки `library-guard-backups` не создавались.

### 3.4 `fix --apply` — 5 свежих копий `fixtures\library`

Для каждого `N=1..5`: `scratch/flaky/runN/library` ← копия `fixtures/library`; запуск
`library-guard.exe fix <runN/library> --apply --backup <runN/backup>`, затем повторный `--apply --backup <runN/backup2>`.
Скрипт и машинная сводка: `scratch/flaky/verify_determinism.py`, `scratch/flaky/determinism-summary.json`.

| Проверка | Результат (все 5 прогонов) |
|---|---|
| Первый apply | exit 0, `changed_count=4`, `failed_count=0`, stderr пуст; изменены `Artist — Album/01. Track One.mp3`, `Artist — Album/02. Сайфер.mp3`, `Singles/03_no_year.mp3`, `Singles/04_clean.mp3`; `No Tags.mp3` — `skipped` |
| Бэкап | 4 файла в `backup/` побайтно равны исходным; неизменённые файлы в бэкап не попали |
| Нетронутые файлы | SHA-256 совпадает с исходными (`untouched_unchanged=true`) |
| Повторный apply | exit 0, `changed_count=0`, `failed_count=0`, все `unchanged` кроме `No Tags.mp3` (`skipped`); `backup2` не создан; файлы не изменились |
| Итоговые файлы между run1..run5 | SHA-256/размер всех 6 файлов идентичны (`final_snapshots_identical=true`) |
| `fixtures/id3_dump.py` по итоговым mp3 | Нормализованный вывод (путь `<LIB>`) идентичен во всех 5 прогонах, SHA-256 `c4d5eeb77418eaba8bc5ef7fc682f065d6d33254bc4e3eaa83264401c86fa936` |
| Отчёты apply (без `root`/`backup_dir`) | Идентичны во всех 5 прогонах, SHA-256 `a04d9e487818797df3ed7d7d2c0b7611507e469e52063cb3c8242fb3d3e009ef` |
| `changed_counts` / `second_changed_counts` | `[4,4,4,4,4]` / `[0,0,0,0,0]` |

Итоговые SHA-256 файлов (одинаковые во всех 5 прогонах):

```
Artist — Album/01. Track One.mp3   5284caefc9b07561b643e82ce7b9e2615fcb5f24acb1933a980ee5b76f6e6d1e
Artist — Album/02. Сайфер.mp3      531592f407cfd1a669ad0119048247aec58b60b74292665c2f80fe09e830dbb0
No Tags.mp3                        c718b82769722df13babf9fa89905d94f0410bd1bb2678801b82d7f1e2ead367
Singles/03_no_year.mp3             b714091cec6d3b1b9e5a54e809bb7fc6913577e7d0dcccf3488108c7f5691f9b
Singles/04_clean.mp3               e9ffe6bb3068fa0ead8b44378dfcfe5ee552c728609090e24569fbd4bb6a2b16
Singles/06_not_mp3.flac            d844a1b78501822aea150b780dedf2d0e9bec2fb44cdc5b14e34c42444326b4e
```

Наблюдение (не флаки): `Singles/04_clean.mp3` в фикстуре не содержит кадра `TPOS`, поэтому `disc_empty → TPOS=1/1` даёт 4-й changed-файл, хотя комментарий в `fixtures/make_fixtures.py:123` называет его «byte-for-byte no-op». Поведение детерминированное; фикстуры не правились.

---

## 4. Выводы

- **Флаки не найдены.** 0 падений на всех сериях: 10 дефолтных прогонов, 5 полных свежих, 15 целевых native-прогонов (включая обратный порядок), 6 прогонов с cohort-режимами, 25 216 seed-case на 2 Tape-тестах (11 001 уникальный seed на тест), 8 951 fuzz-case, 9 параллельных процессов с зафиксированным exit code (A2/B2/C2; первичный раунд A/B/C дал те же pass-сводки), VM-прогон `norm+id3` (22/22).
- **Детерминизм `scan`/`fix` подтверждён:** 5/5 идентичных SHA-256 на реальной библиотеке (1 992 047 байт) и на фикстуре (3 858 байт); dry-run 3× не меняет байты/размеры/mtime; 5/5 `fix --apply` на свежих копиях дают побайтно одинаковые итоговые файлы, одинаковый `changed_count=4`, повторный apply — `0`, бэкапы равны оригиналам.
- **Намеренная недетерминированность:** только `backup_dir` при `--apply` без `--backup` — в путь подставляется `Clock.now()` (`cli.blood:454`). С `--backup` и в тестах (`Clock.Fixed`) вывод детерминирован.
- **Кэш:** дефолтный `blood test` переиспользует 23 pure-вердикта (`executed=10 cached=23`); для честного стресса использовались `BLOOD_NO_VERDICT_CACHE=1` и `--seeds` (seeded-прогоны кэш не подменяет: `cached=false`, `executed=2`).

## 5. Что осталось непроверенным / остаточные риски

- `fix --apply` на реальной `Q:\music\library` не запускался (запрещено условием); реальная библиотека проверена только через read-only `scan` ×5.
- Не проверялись Linux/macOS (тест `relative_path and host joins` помечен `RunDependent` из-за `std.path.host_flavor()`; на Windows стабилен), `--release`, санитайзеры `--asan/--tsan/--ubsan`, длинный fuzz (>5 с на цель), seed'ы вне `0..15999` и `2^64-1`.
- Дефолтный timestamp-бэкап реального CLI без `--backup` не сравнивался между запусками (по замыслу разный путь; юнит-тест покрывает его с `Clock.Fixed`).
- Поведение `std.Tape` (генерация входов из seed) не аудировалось отдельно — проверена зафиксированная версия Blood 0.0.23; при обновлении тулчейна распределение входов может измениться.
- В `scratch/flaky/` оставлены логи, `determinism-summary.json`, скрипт и одна финальная копия `run1/library` (17 файлов); промежуточные копии run2..run5, dryrun и fixture-scan удалены.
