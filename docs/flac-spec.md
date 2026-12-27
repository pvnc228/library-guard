# library-guard — спецификация поддержки FLAC (Vorbis Comment)

Статус: подготовительное исследование + фикстуры + спека для реализации.
Дата обмера: 2026-12-27. Python 3.13.3, mutagen 1.48.1. Библиотека
`Q:\music\library` читалась **только на чтение**; никаких записей в неё не было.
Эксперименты с записью — только на копиях в `Q:\music\library-guard\scratch\flac_copy\`.

Связанные документы: `docs\mvp-spec.md` (MP3-правила, формула `mb_album_id`,
стиль), `docs\blood-api.md` (API Blood). Код ядра (`*.blood`) этой спекой не
меняется — её реализует следующий агент.

---

## 0. Краткий итог

| Показатель | Значение |
|---|---|
| FLAC-файлов в библиотеке | **1754** (все `.flac`, у всех `fLaC` в байте 0, без ID3v2-префикса) |
| Читаемых FLAC | **1754** (0 `unreadable`, 0 `unsupported`) |
| `ok` (FLAC) | **1736** |
| `fixable` (FLAC) | **18** — ровно файлы альбома «Король» в корне `library\` (`01 Жучий флекс.flac` … `18 На войне как на войне.flac`) |
| Причины правок этих 18 | у всех: `mb_id_mismatch` (`a53a9fa8-c667-4e43-bbf2-5c06ba773475` → `4329dac5-22c0-f683-c3c7-299521175a42`) и `date_non_year` (`2026-12-25` → `2026`); других issue нет |
| Warnings по FLAC (рекомендуемые коды) | **0** у всех 1754 (в т.ч. 0 `missing_year`, 0 `spam_url`, 0 `tpe2_collab`, 0 `track_total_present`) |
| Изменений в 18 файлах | по 2 значения: `DATE` −6 байт, `MUSICBRAINZ_ALBUMID` 36→36 байт; VC-блок каждого файла худеет на 6 байт, PADDING растёт на 6 байт, смещение аудио и весь аудио-хвост не меняются |
| M4A (97 файлов) | **не трогаем**, только счётчик `m4a` (см. §8) |

После включения FLAC в общий отчёт (предложение §7), на реальной библиотеке:
`tracks.len() = 5594`, `ok = 5495` (3759 MP3 + 1736 FLAC),
`fixable = 95` (77 MP3 + 18 FLAC), `unreadable = 4` (все MP3),
`unsupported = 0`, `readable_mp3 = 3836`, `readable_flac = 1754`,
`with_warnings = 2224` (не меняется), `warnings_summary` не меняется.

---

## 1. Факты о 1754 FLAC (read-only обмер)

Скрипты: `scratch\flac_probe\probe_structure.py` → `structure.json`,
`scratch\flac_probe\sim_rules.py` → `simulation.json`, `sim_rules.out.txt`.

### 1.1 Файлы и размеры

- 1754 файла, суммарный размер **32 497 382 955 байт** (~30.27 GiB), min 1 897 081,
  max 101 551 047 байт.
- 18 файлов лежат в корне `library\` (альбом «Король», `2026-12-25`), остальные
  1736 — в подпапках. Все 18 корневых — единственные `.flac` вне папок.
- Суммарный размер метаданных (смещение начала аудио): **1 472 081 358 байт**
  (сумма `audio_offset`), min 38 761, max 10 853 012, среднее 839 271.
- Аудио-хвост (`file_size − audio_offset`): min 1 077 138, max 100 608 362
  байт; пустых хвостов нет.
- У всех 1754 файл начинается с `fLaC` в байте 0. **ID3v2-префикса нет ни у
  одного** (0 файлов). Все 4 байта `fLaC` + блоки валидны, ошибок парсинга 0.

### 1.2 Metadata-блоки

Формат блока: 1 байт `(last_flag << 7) | type`, 3 байта big-endian длина тела,
тело. Типы: 0 STREAMINFO, 1 PADDING, 2 APPLICATION, 3 SEEKTABLE, 4 VORBIS_COMMENT,
5 CUESHEET, 6 PICTURE, 7–126 reserved, 127 invalid.

| Тип | Всего блоков | Файлов | Примечания |
|---|---:|---:|---|
| STREAMINFO | 1754 | 1754 | всегда первый блок, всегда длина **34**, `last=0`, содержимое не трогаем |
| VORBIS_COMMENT | 1754 | 1754 | ровно 1 на файл, `last=0` всегда; длина 206 … 154 176 байт (сумма 2 416 610, среднее 1377.8) |
| PICTURE | 1754 | 1754 | ровно 1 на файл, `last=0`; размеры 22 521 … 10 821 779 байт, сумма 1 443 705 620 |
| PADDING | 1754 | 1754 | ровно 1 на файл, **всегда последний блок (`last=1`)**, все байты нулевые, длина 1608 … 486 154 (сумма 25 451 756) |
| SEEKTABLE | 1228 | 1228 | `last=0`, размеры 198 … 3870 байт (чаще 234…360) |
| APPLICATION | 256 | 64 | по 4 блока на файл, `last=0`, app id `riff`, размеры 16/28/226/12 |
| CUESHEET | 0 | 0 | не встречается |

Всего блоков: 8500. Нулевых по длине блоков нет.

Порядок блоков различается (7 вариантов); VORBIS_COMMENT может стоять до или
после PICTURE/SEEKTABLE/APPLICATION, но **никогда после PADDING** (`vc_after_padding = 0`):

| Последовательность блоков | Файлов |
|---|---:|
| STREAMINFO, SEEKTABLE, VORBIS_COMMENT, PICTURE, PADDING | 1026 |
| STREAMINFO, VORBIS_COMMENT, PICTURE, PADDING | 304 |
| STREAMINFO, PICTURE, VORBIS_COMMENT, PADDING | 222 (в т.ч. все 18 «Король») |
| STREAMINFO, VORBIS_COMMENT, SEEKTABLE, PICTURE, PADDING | 101 |
| STREAMINFO, SEEKTABLE, APPLICATION×4, VORBIS_COMMENT, PICTURE, PADDING | 64 |
| STREAMINFO, VORBIS_COMMENT, PICTURE, SEEKTABLE, PADDING | 36 |
| STREAMINFO, SEEKTABLE, PICTURE, VORBIS_COMMENT, PADDING | 1 |

После VORBIS_COMMENT: 1 блок — 223 файла, 2 блока — 1394, 3 блока — 137.
Флаг `last=1` стоит только на последнем блоке (в библиотеке — всегда PADDING).

Детали PICTURE (не разбирать и не менять): тип 3 (front cover) — 1260, тип 0
(other) — 494; MIME `image/jpeg` 1605, `image/png` 124, `image/jpg` 24, пустой
MIME 1; непустое описание у 579; блоки 22 КБ … 10.8 МБ (13 файлов с
10 821 779 байт, 18 файлов с 7 372 754 байт — как раз «Король»).

### 1.3 VORBIS_COMMENT: vendor, количество, имена ключей

- **Vendor string не один**: 25 различных значений, в т.ч. **пустая строка у 86
  файлов**. Топ: `Mutagen 1.47.0` (309), `reference libFLAC 1.3.1 20141125` (273),
  `Mutagen 1.45.1` (188), `Lavf58.45.100` (176), `Lavf59.27.100` (124),
  `reference libFLAC 1.3.0 20130526` (121), `reference libFLAC 1.5.0 20250211`
  (100), `""` (86), `Lavf58.76.100` (70), `flacvorbis 0.1.0` (37), `Lavf63.1.102`
  (18 — все 18 корневых), и ещё 14 значений по 2–39 файлов.
  **Vendor сохранять байт-в-байт, не перезаписывать.**
- Число комментариев на файл: 9 (472 файла), 10 (836), 11 (35), 12 (164),
  13 (112), 14 (12), 16 (35), 19 (69), 25 (1), 80 (13), 84 (5).
  Итого 1736 обычных файлов (9–25 комментариев) и 18 «Король»-файлов (80 или
  84 комментария: 13×80 + 5×84 = 18).
- Хвостовых байтов после комментариев внутри VC-блока нет (`trailing = 0` у всех).

**Целевые ключи** (поиск регистронезависимый, точное имя без пробелов/подчёркиваний):

| Цель (lower) | Присутствует | Написание в файлах (кол-во) | Дубликаты | Пустые значения |
|---|---:|---|---:|---:|
| `artist` | 1754 | `ARTIST` 1392, `artist` 362 | 0 | 0 |
| `albumartist` | 1754 | `ALBUMARTIST` 1342, `albumartist` 412 | 0 | 0 |
| `album` | 1754 | `ALBUM` 1574, `album` 180 | 0 | 0 |
| `title` | 1754 | `TITLE` 1754 | 0 | 0 |
| `tracknumber` | 1754 | `TRACKNUMBER` 1754 | 0 | 0 |
| `discnumber` | 1754 | `DISCNUMBER` 1754 | 0 | 0 |
| `date` | 1754 | `date` 1723, `DATE` 31 | 0 | 0 |
| `musicbrainz_albumid` | 1754 | `musicbrainz_albumid` 1736, `MUSICBRAINZ_ALBUMID` 18 | 0 | 0 |

Важно: у 18 файлов «Король» встречаются **дополнительные** ключи `ALBUM ARTIST`
(с пробелом) и `ALBUM_ARTIST` (с подчёркиванием) — это НЕ `albumartist`, их не
надо использовать для формулы и нельзя трогать. `ALBUMARTIST` у этих файлов
тоже есть (обычный, `Платина`).

**Нецелевые ключи (не трогать):**

- `LYRICS` — 1728 комментариев (1728 файлов), у 1180 значение пустое, у 179
  есть ведущие/хвостовые пробелы; ключ всегда uppercase.
- `GENRE` — 2886 комментариев в 1287 файлах: мультизначения (дубли ключа) в 428
  файлах (обычно 3 значения), пустые значения у 141 комментария.
- `ARTISTS`, `ARTISTS_CREDIT`, `ARTISTS_SORT`, `MUSICBRAINZ_ARTISTID` — по 23
  комментария (18 файлов + у 5 из них значения продублированы).
- `UNSYNCEDLYRICS` — 15 комментариев (у файлов без `LYRICS`, вероятно).
- У 18 файлов «Король» — 80/84 комментария, т.е. 70–74 доп. поля на файл:
  `major_brand` (значение `"M4A "` с хвостовым пробелом!), `minor_version`,
  `compatible_brands`, `UPC`, `copyright`, `sort_*`, `PERFORMER`, `RELEASETIME`,
  `ACOUSTID_FINGERPRINT`, `ACOUSTID_ID`, `MUSICBRAINZ_*`, `REPLAYGAIN`-подобных
  нет, зато `rating`, `ASIN`, `BARCODE`, `BPM`, `CATALOGNUMBER`, `COMMENT`,
  `COMPILATION`, `COMPOSER`, `ENCODER`, `ENCODEDBY`, `GROUPING`, `ISRC`, `LABEL`,
  `LANGUAGE`, `MEDIA`, `ORIGINALDATE`, `SCRIPT`, `SUBTITLE`, `TRACK`, `TRACKTOTAL`,
  `TOTALTRACKS`, `DISCTOTAL`, `TOTALDISCS`, `YEAR`, `DISC` и др. — всего ~70–74
  уникальных имени; часть значений пустая. Всё сохранять как есть.
- Валидность значений: NUL-байтов в значениях нет (0), не-ASCII ключей и
  «странных» символов в ключах нет (0). Ведущие/хвостовые пробелы в значениях
  встречаются только у `LYRICS` (179) и `major_brand` (18); в целевых ключах
  пробелов по краям нет.
- Значения целевых полей: все 1754 непустые; `discnumber` всегда `"1"`;
  `tracknumber` — только число 1…34 (без `n/total`); `date` — 4-значный год у
  1736, `2026-12-25` у 18; `musicbrainz_albumid` — 226 уникальных значений,
  все формы UUID-строки.

### 1.4 18 fixable FLAC (файлы «Король» в корне)

Все 18 — `Платина — Король` (`ARTIST=Платина`, `ALBUMARTIST=Платина`,
`ALBUM=Король`, `DATE=2026-12-25`, `MUSICBRAINZ_ALBUMID=a53a9fa8-c667-4e43-bbf2-5c06ba773475`,
vendor `Lavf63.1.102`, блоки `STREAMINFO, PICTURE, VORBIS_COMMENT, PADDING`,
VC 2072…2512 байт, PADDING 6551…6769 байт, 80 или 84 комментария, PICTURE
7 372 754 байта). Суммарный размер 18 файлов **463 108 951 байт** (~441.7 MiB).

Ожидаемая правка каждого: `DATE` `"2026-12-25"` → `"2026"` (−6 байт значения),
`MUSICBRAINZ_ALBUMID` `"a53a9fa8-c667-4e43-bbf2-5c06ba773475"` →
`"4329dac5-22c0-f683-c3c7-299521175a42"` (36→36 байт; формула
`md5("платина---король")`). Написания ключей сохраняются (`DATE`,
`MUSICBRAINZ_ALBUMID` остаются uppercase). VC худеет на 6 байт, PADDING растёт
на 6 байт → размер файла, смещение аудио и аудио-хвост не меняются.

---

## 2. Формат VORBIS_COMMENT (для реализации байтового парсера)

Тело блока (все целые — **little-endian uint32**, строки — UTF-8, без NUL-терминаторов):

```
u32 vendor_length
bytes[vendor_length] vendor_string          # UTF-8; может быть пустой (86 файлов)
u32 comment_count
repeat comment_count:
    u32 length
    bytes[length] "FIELDNAME=value"         # UTF-8, ровно один '=' — разделитель
```

- Имя поля (до первого `=`): ASCII 0x20…0x7D, кроме `=` (0x3D); сравнение имён
  регистронезависимое (ASCII). Регистр исходного имени сохраняется.
- Значение: UTF-8; может содержать переводы строк, пробелы, кириллицу, быть
  пустым, повторяться у разных записей. В библиотеке NUL в значениях нет; для
  целевых полей `clean_meta` вычищает NUL.
- В блоке не должно быть байтов после `comment_count` записей (в библиотеке 0).
- Пример (hex): vendor `"v"`, один комментарий `ARTIST=A`:
  `01 00 00 00 76 01 00 00 00 08 00 00 00 41 52 54 49 53 54 3D 41`.
  Пустой блок: vendor `""`, 0 комментариев → `00 00 00 00 00 00 00 00` (8 байт).
- Максимальная длина блока в FLAC-заголовке — 24 бита (`0xFFFFFF`); в библиотеке
  максимум 154 176 байт. При пересборке, если новое тело ≥ 16 MiB — ошибка
  сборки, файл не пишется.

---

## 3. Правила нормализации FLAC

Правила применяются к **декодированным значениям** целевых ключей (поиск ключа
регистронезависимый; если ключа нет — значение `""`). Функции `clean_meta`,
`normalize_artist`, `parse_leading_title`, `recover_title_from_filename`,
`extract_year`, `mb_album_id`, `has_spam_url` **переиспользовать из `norm.blood`**
как есть — семантика 1-в-1 с MP3 (`id3.blood`). Отличия только в носителе
(Vorbis comments вместо ID3) и в правилах записи (ключи/блоки).

Порядок правил и порядок `changes`/`issues` — как в `id3.blood`:

### 3.1 `ARTIST` (`artist`) — нормализация как `TPE1`
`normalize_artist(artist)` (см. `norm.blood`): `clean_meta` (убрать NUL и
`SpotubeDL.com` с прилегающим `-`/пробелами, trim) → split по `/` (кроме
`AC/DC`), `;`, и ` feat./feat/ft./ft./featuring` с пробелами вокруг
(регистронезависимо; после ключевого слова обязателен пробел) → trim частей →
дедуп без учёта регистра → склейка `" / "`. Не делить `,`, `&`, ` x `. Без
canonical-словаря и транслита. `ALBUMARTIST` **не менять**.
Если результат ≠ исходному значению: issue `artist_needs_norm`; если при этом
`clean_meta(artist) != artist` — дополнительно `spam_meta`; change с `before` =
исходное значение, `after` = итог. Если ключа `ARTIST` нет/пуст — остаётся пустым
(только warning `missing_artist`), не выдумывать.

### 3.2 `DATE` (`date`)
- Нет ключа или пустое значение → warning `missing_year`, **не добавлять**.
- Иначе первый матч `(19|20)\d{2}` (`extract_year`):
  - найден и не равен всему значению → issue `date_non_year`, change
    `before=исходное`, `after=YYYY` (напр. `2026-12-25` → `2026`);
  - найден и равен значению → ничего;
  - не найден → warning `date_non_year` (не issue), значение не трогать.

### 3.3 `ALBUM` (`album`)
`clean_meta(album)`; если пусто → итог `"Singles"` (issue `album_empty`; если
исходное непустое — ещё `spam_meta`), change `before=исходное` (`""` если ключа
нет), `after="Singles"`. Если `clean_meta` изменил непустое значение — issue
`spam_meta`, change. Иначе не трогать.

### 3.4 `TITLE` (`title`) + `TRACKNUMBER` (`tracknumber`)
- `clean_meta(title)`; если пусто → восстановить из имени файла
  `recover_title_from_filename(name)` (stem без расширения; срезать `^\d+\.\s*`;
  если есть `" - "` — взять часть после первого `" - "`; trim).
  - восстановили → issue `title_empty` (и `spam_meta`, если исходное значение
    было непустым, напр. только пробелы/NUL/SpotubeDL), change `TITLE`;
  - не восстановили → warning `missing_title`, значение не трогать.
- Если `clean_meta` изменил непустое значение — issue `spam_meta`, change.
- Ведущий номер `^(\d+)\.\s+(.+)$` (`parse_leading_title`): убрать номер из
  title (issue `title_leading_number`, change `TITLE` `before→after`); если
  `trim(tracknumber) == ""` — `TRACKNUMBER = digits` (change `TRACKNUMBER`,
  `before` = исходное значение или `""`, `after` = цифры). Если `TRACKNUMBER`
  уже непустой (в т.ч. `n/total`) — не трогать. Применяется и к title,
  восстановленному из имени файла (как в `id3.blood`).
- Изменение `title` и `tracknumber` добавляются в `changes` рядом (title, затем
  tracknumber).

### 3.5 `DISCNUMBER` (`discnumber`)
Если ключа нет, либо `trim(значение) == ""`, либо `trim(значение) == "0"` →
issue `disc_empty`, change `before` ("" если ключа нет) → `"1/1"`. Значение
`"1"` и `"n/total"` не трогать.

### 3.6 `MUSICBRAINZ_ALBUMID` (`musicbrainz_albumid`)
- `aa = trim(albumartist)`, если непусто, иначе `trim(final_artist)` (уже
  нормализованный ARTIST); `al = trim(final_album)` (уже очищенный/`Singles`).
- Если `aa == ""` (оба пусты) → warning **`missing_album_artist`**; правило mb id
  **пропускается полностью**: issue не ставится, ключ не добавляется, существующее
  значение не меняется. («не выдумывать».)
- Иначе `expected = mb_album_id(aa, al)` (формула из `mvp-spec.md` §1,
  `md5(trim.lower(aa) + "---" + trim.lower(al))`, lower, `8-4-4-4-12`):
  - ключа нет → issue `mb_id_missing`, change `before=""`, `after=expected`
    (будет добавлен ключ `MUSICBRAINZ_ALBUMID`);
  - значение ≠ `expected` (сравнение точное, побайтово; uppercase UUID — тоже
    mismatch) → issue `mb_id_mismatch`, change `before=исходное`, `after=expected`.

### 3.7 Что НЕ трогаем никогда
`ALBUMARTIST` (только читаем), `LYRICS`, `GENRE` (в т.ч. дубли и пустые),
`UNSYNCEDLYRICS`, `ACOUSTID_*`, `MUSICBRAINZ_*` (кроме `musicbrainz_albumid`),
`REPLAYGAIN_*`, `ALBUM ARTIST`, `ALBUM_ARTIST`, `TRACKNUMBER`/`DISCNUMBER` вне
правил, любые неизвестные комментарии, vendor string, все metadata-блоки кроме
VORBIS_COMMENT/PADDING, порядок блоков/комментариев, аудио-хвост, имена файлов
и папок.

### 3.8 Warnings (без правки)
В порядке добавления:
1. `year_warn`: `missing_year` (DATE отсутствует/пусто) ИЛИ `date_non_year`
   (DATE непустой, но года нет);
2. `spam_url` — `vk.com`/`vk.ru` (case-insensitive) в `artist`, `albumartist`,
   `album`, `title`, `tracknumber`, `discnumber`, `date`, `musicbrainz_albumid`;
3. `tpe2_collab` — `albumartist` содержит `" / "` или `" & "`;
4. `track_total_present` — `tracknumber` содержит `/`;
5. `missing_artist` — итоговый `ARTIST` пуст;
6. `missing_title` — title пуст и не восстановлен;
7. `missing_album_artist` — оба (ALBUMARTIST и ARTIST) пусты.

На реальной библиотеке все 7 кодов дают **0** срабатываний. Осознанно **не**
делаем warnings: `missing_genre` (нет `GENRE` у 467 файлов — 27% библиотеки,
шум), `missing_lyrics` (нет `LYRICS` у 26 файлов — контент, а не метаданные),
мультизначность `GENRE` (428 файлов — норма). Эти числа можно упоминать только в
аналитике, не в `warnings`.

### 3.9 Issues и `status`
Коды issues (совпадают с MP3): `mb_id_missing`, `mb_id_mismatch`,
`date_non_year` (только когда значение изменено), `artist_needs_norm`,
`spam_meta`, `album_empty`, `title_empty`, `title_leading_number`,
`disc_empty`. Без дублей, порядок появления = порядок правил
(ARTIST → DATE → ALBUM → TITLE → TRACKNUMBER → DISCNUMBER → MB).
`changes` — в том же порядке. `status = "fixable"`, если `changes` непусто,
иначе `"ok"`.

### 3.10 Запись ключей (правило регистра)
- Существующий ключ: **менять только значение, сохраняя исходное написание
  ключа байт-в-байт** (`albumartist` остаётся `albumartist`, `date` — `date`,
  `AlbumArtist` — `AlbumArtist`; у 18 «Король» `DATE`/`MUSICBRAINZ_ALBUMID`
  остаются uppercase).
- Отсутствующий ключ добавляется **в конец списка комментариев** в каноническом
  **UPPERCASE** виде и строго в порядке: `ALBUM`, `TITLE`, `TRACKNUMBER`,
  `DISCNUMBER`, `MUSICBRAINZ_ALBUMID` (добавляются только те, для которых
  правило дало change). `ARTIST`, `ALBUMARTIST`, `DATE` никогда не добавляются.
- Все остальные записи (в т.ч. неизменённые целевые и все нецелевые) переносятся
  **исходными сырыми байтами** `KEY=value` в исходном порядке; vendor — сырыми
  байтами; `comment_count` = исходное + число добавленных.

### 3.11 Симуляция на библиотеке: итог
- `fixable = 18`, `ok = 1736`, `unreadable = 0`, `unsupported = 0`.
- Issues: `mb_id_mismatch` 18, `date_non_year` 18; комбинации:
  `(date_non_year, mb_id_mismatch)` — 18, `()` — 1736.
- Changes: `date` 18 (2026-12-25→2026), `musicbrainz_albumid` 18
  (a53a9fa8-…→4329dac5-…). Других изменений нет: `artist_needs_norm` = 0,
  `title_leading_number` = 0, `title_empty` = 0, `album_empty` = 0,
  `disc_empty` = 0, `mb_id_missing` = 0, `spam_meta` = 0.
- Warnings: 0 всех кодов.
- 18 файлов: `01 Жучий флекс.flac` … `18 На войне как на войне.flac` (корень
  `library\`), все с `issues = [date_non_year, mb_id_mismatch]` (в порядке правил:
  `date_non_year` раньше `mb_id_mismatch`), `changes`:
  `DATE` `"2026-12-25"`→`"2026"`, `MUSICBRAINZ_ALBUMID`
  `"a53a9fa8-c667-4e43-bbf2-5c06ba773475"`→`"4329dac5-22c0-f683-c3c7-299521175a42"`.

---

## 4. Алгоритм разбора, пересборки и верификации FLAC

### 4.1 Разбор (строгий, с проверкой границ; всё в `u64`)
`inspect_flac` для `scan` **не должен читать файл целиком** (32.5 GB!): открыть
`fd` (`OpenHow.Read`), `size(fd)`, читать через `read_exact_at`:
1. `size == 0` → `unreadable`, error `"empty file"`.
2. Прочитать 4 байта с offset 0:
   - `!= "fLaC"`:
     - если первые 3 байта `"ID3"` → `unsupported`, error
       `"ID3v2 prefix before FLAC is not supported"` (в библиотеке 0 файлов);
     - иначе → `unreadable`, error `"not a FLAC file (missing fLaC magic)"`.
3. `pos = 4`; цикл по блокам:
   - `pos + 4 > size` → `unreadable` `"truncated metadata block header"`;
   - читать 4 байта заголовка: `h`, `last = h & 0x80`, `type = h & 0x7F`,
     `len = (h1 << 16) | (h2 << 8) | h3`;
   - `type == 127` → `unreadable` `"invalid metadata block type 127"`;
   - `len > size - (pos + 4)` → `unreadable` `"metadata block overruns file"`
     (сравнение через вычитание, без переполнения);
   - первый блок обязан быть `type == 0` и `len == 34` и `last == false`:
     - `len != 34` → `unreadable` `"STREAMINFO must be 34 bytes"`;
     - `last == true` у STREAMINFO → `unreadable` `"STREAMINFO marked last"`;
     - после цикла, если `blocks[0].type != 0` → `unreadable`
       `"STREAMINFO must be the first block"`;
   - если `type == 4` — запомнить/прочитать тело блока (`len` байт, `len` может
     быть до 16 MiB; в библиотеке ≤ 154 КБ) для разбора VC; иначе тело не читать
     (только `pos += 4 + len` — PICTURE до 10.8 МБ не тянем в память при scan);
   - `pos += 4 + len`; если `last` — конец метаданных, `audio_offset = pos`.
   - Если цикл закончился по `pos + 4 > size`, не встретив `last` → ошибка
     `"truncated metadata block header"`.
4. VC-блоки: 0 штук → `unsupported` `"missing VORBIS_COMMENT block"`;
   >1 → `unsupported` `"multiple VORBIS_COMMENT blocks"`.
5. Разбор тела VORBIS_COMMENT (строгий):
   - `n < 8` → `unreadable` `"VORBIS_COMMENT block too short"`;
   - `vlen = u32le(body,0)`; `vlen > n - 8` → `unreadable`
     `"vendor length overruns VORBIS_COMMENT block"`;
   - vendor bytes: валидный UTF-8, иначе `unreadable`
     `"vendor is not valid UTF-8"`;
   - `p = 4 + vlen`; `count = u32le(body,p)`; `p += 4`;
   - для `i in 0..count`:
     - `p + 4 > n` → `unreadable` `"Vorbis comment {i} length missing"`;
     - `clen = u32le(body,p)`; `p += 4`;
     - `clen > n - p` → `unreadable`
       `"Vorbis comment {i} overruns VORBIS_COMMENT block"`;
     - `raw = body[p..p+clen]`; `p += clen`; искать первый `0x3D` (`=`):
       нет или `eq == 0` → `unreadable` `"Vorbis comment {i} missing key or '='"`;
     - `key_raw = raw[0..eq]`: ASCII 0x20…0x7D, не `=`; иначе `unreadable`
       `"Vorbis comment {i} invalid key"`;
     - `val_raw = raw[eq+1..]`: валидный UTF-8, иначе `unreadable`
       `"Vorbis comment {i} invalid UTF-8"`;
     - сохранить `(key_raw, val_raw, key_lower_ascii)`.
   - `p != n` → `unreadable` `"trailing bytes in VORBIS_COMMENT block"`.
6. Целевые ключи: пройти записи; для каждой, чей `key_lower` ∈ {`artist`,
   `albumartist`, `album`, `title`, `tracknumber`, `discnumber`, `date`,
   `musicbrainz_albumid`}: если уже встречался — `unsupported`,
   error `"duplicate VORBIS_COMMENT key: <исходное имя>"`. Иначе запомнить
   индекс, исходное имя, декодированное значение. Отсутствующие = `""`,
   `idx = -1`. Нецелевые дубли и мультизначения разрешены.
7. Применить правила §3 → `issues`, `warnings`, `changes`, `status`.
8. Ошибки чтения ФС (`IoError`) ловятся в `scan_root` → `unreadable`, error
   `"io: <message>: <path>"` (как для MP3).

Для `fix`/верификации используется та же логика над полным `Vec<u8>` файла
(`analyze_flac_bytes(bytes, name)`), т.к. `apply_one` и так читает файл целиком.

### 4.2 Пересборка (без in-place, без mutagen)
Вход: `original: Vec<u8>`, разобранная структура (`blocks`: `type`, `last`,
`body` сырыми байтами; `orig_audio_offset`; для VC — `vendor_raw`, список
`(key_raw, val_raw)`; индексы/имена целевых ключей; итоговые значения; список
добавляемых ключей).
1. Сформировать новые записи VC:
   - для каждой исходной записи: если это целевой ключ и итоговое значение
     отличается от исходного (сравнение декодированных строк) → `key_raw + "=" +
     utf8(новое значение)`; иначе — **исходные сырые байты записи** (или
     `key_raw + "=" + val_raw` без изменений);
   - затем для каждого отсутствовавшего целевого ключа, получившего значение по
     правилу (в порядке `ALBUM`, `TITLE`, `TRACKNUMBER`, `DISCNUMBER`,
     `MUSICBRAINZ_ALBUMID`): `CANONICAL_UPPER + "=" + utf8(значение)`.
2. Собрать новое тело VC: `u32le(len(vendor_raw)) + vendor_raw +
   u32le(entries.len()) + Σ(u32le(len(raw)) + raw)`. Если длина > `0xFFFFFF` →
   `BuildResult { ok:false, error:"VORBIS_COMMENT block exceeds 16 MiB" }`.
3. `delta = new_vc_len − old_vc_len` (может быть отрицательным).
4. PADDING (в библиотеке ровно один блок, всегда последний, все байты нулевые):
   - если PADDING-блок есть: взять **последний** PADDING-блок; если `delta <=
     pad_len` → новая длина `pad_len − delta` (при `delta < 0` padding растёт),
     тело — нули; иначе → новая длина `0`, тело пустое (метаданные вырастут на
     `delta − pad_len`). Блок не удаляется, даже если стал длины 0; новый
     PADDING не добавляется.
   - если PADDING-блока нет: ничего не добавлять; смещение аудио сдвинется на
     `delta`.
5. Все прочие блоки (STREAMINFO, PICTURE, SEEKTABLE, APPLICATION, CUESHEET,
   reserved 7…126) — **исходные тела байт-в-байт**, порядок блоков и флаги
   `last` сохраняются; флаг `last=1` остаётся ровно у последнего блока (в
   библиотеке — PADDING; в фикстуре `06_no_padding` — VORBIS_COMMENT).
6. Сериализация: `"fLaC"` + для каждого блока `[ (last?0x80:0)|type, be24(len) ]`
   + тело; затем `original[orig_audio_offset..]` (аудио-хвост побайтово).
7. Верификация `verify_new_flac(original, new, name)` — до и после записи:
   - повторный `analyze_flac_bytes(new)`: `status == "ok"`, `changes == []`;
   - число блоков, их типы, порядок и `last` совпадают с оригиналом;
   - тела всех блоков кроме VC и PADDING побайтово равны оригиналу (STREAMINFO,
     PICTURE, SEEKTABLE, APPLICATION, CUESHEET, reserved);
   - PADDING (если был) — все нули; длина = по правилу §4.2.4;
   - `vendor_raw` побайтово равен оригиналу; число записей = исходное + число
     добавленных; все нецелевые записи и неизменённые целевые записи побайтово
     равны исходным на тех же позициях; изменённые/добавленные — соответствуют
     итоговым значениям; ключи сохранили написание (новые — uppercase);
   - `new_audio_offset >= orig_audio_offset` или меньше — по ситуации; длина и
     SHA-256 `new[new_audio_offset..]` равны `original[orig_audio_offset..]`;
     если padding поглотил delta, `new_audio_offset == orig_audio_offset`.
8. Запись/атомарность/бэкап — существующий `apply_one` (`cli.blood`):
   полный исходный файл в `backup_dir` вне библиотеки (для 18 FLAC это ~463 MB),
   `std.sys.Fs.write` (durable atomic replace: temp рядом → fsync → rename),
   readback + `verify_new_flac`, при ошибке — восстановление оригинала и
   `FixResult.status = "failed"`. Никаких temp/backup файлов внутри `library`.
   `mutagen.FLAC.save()` не использовать (пишет in-place; в тестах — только на
   копиях для сверки чтения).

### 4.3 Проверено на копиях реальных FLAC (`scratch\flac_copy\`)
`scratch\flac_probe\probe_copy_rewrite.py` скопировал 4 реальных FLAC
(`root_fixable` = `01 Жучий флекс.flac`; `app_seek` — файл с 4 APPLICATION
`riff` + SEEKTABLE; `vc_after_pic` — VC после PICTURE/SEEKTABLE; `lowercase_multi`
— lowercase-ключи + пустой LYRICS + 3×GENRE), пересобрал VC с правкой и
проверил:
- ручная пересборка (как §4.2): `audio_offset` не изменился, SHA-256
  аудио-хвоста идентичен, PICTURE/SEEKTABLE/APPLICATION/STREAMINFO и все
  нецелевые комментарии байт-в-байт, vendor сохранён;
- `mutagen.flac.FLAC` читает результат: теги, `info` (sample_rate/channels/bits/
  total_samples/md5_signature совпадают), `pictures` (sha256 данных картинки
  совпадает), vendor;
- `ffprobe` exit 0, теги видны; `ffmpeg -v error -i copy -f null -` (полное
  декодирование) exit 0 без ошибок;
- для `root_fixable`: VC 2467→2461 (−6), PADDING 6570→6576, размер файла
  22 666 872 не изменился, `DATE` и `MUSICBRAINZ_ALBUMID` обновлены, ключи
  остались uppercase;
- `mutagen.save()` на отдельной копии: тоже сохраняет размер/смещение аудио,
  порядок и длины блоков, аудио-хвост; но пишет in-place — только как справка.

Отчёт: `scratch\flac_copy\rewrite_report.json`.

---

## 5. Модель и отчёт: конкретная схема

### 5.1 `model.blood`
В `TrackReport` добавить одно поле (в начало после `path`):
```
pub format: str,   // "mp3" | "flac"; для error-отчётов — по расширению файла
```
`id3_version`: для MP3 — как сейчас (`"2.3"`/`"2.4"`/`""`), для FLAC — всегда
`""`. Остальные поля `TrackReport` без изменений; для FLAC они заполняются
сырыми значениями целевых ключей (до правки): `artist=ARTIST`,
`album_artist=ALBUMARTIST`, `album=ALBUM`, `title=TITLE`, `track=TRACKNUMBER`,
`disc=DISCNUMBER`, `year=DATE`, `mb_album_id=MUSICBRAINZ_ALBUMID`.

`ScanReport` — существующие поля не переименовывать; добавить счётчики:
```
pub readable_flac: u64,
pub ok_mp3: u64,
pub fixable_mp3: u64,
pub ok_flac: u64,
pub fixable_flac: u64,
```
Семантика и инварианты:
- `mp3`, `flac`, `m4a`, `other_audio`, `audio`, `files_scanned` — как раньше
  (счётчики файлов по расширению).
- `tracks` = все MP3 + все FLAC (отсортированы по `path`), включая `unreadable`/
  `unsupported`/`no_id3`. **M4A в `tracks` не попадает.** Инвариант:
  `tracks.len() == mp3 + flac`.
- `readable_mp3` — по-прежнему только MP3 со статусом `ok`/`fixable`
  (`readable_mp3 == ok_mp3 + fixable_mp3`); `readable_flac == ok_flac +
  fixable_flac`.
- `ok`, `fixable`, `unreadable`, `unsupported` — **агрегаты по всем `tracks`**
  (MP3 + FLAC): `ok == ok_mp3 + ok_flac`, `fixable == fixable_mp3 +
  fixable_flac`, `unreadable`/`unsupported` — сумма по обоим форматам.
  (MP3-статус `no_id3` вне этих четырёх, как и раньше.)
- `with_warnings` и `warnings_summary` — агрегаты по всем `tracks` (MP3 + FLAC);
  на реальной библиотеке не меняются, т.к. FLAC warnings = 0.
- `FixReport` не меняется по полям (`changed` содержит `TrackReport` с
  `format`); `FixResult` не меняется. `fix_root` выбирает все `fixable` треки
  (MP3+FLAC) и вызывает `apply_one`, который диспетчеризует сборку/верификацию по
  `tr.format`:
  ```
  if tr.format == "flac" { build_new_flac_file / verify_new_flac }
  else { build_new_file / verify_new_file }
  ```
- `Change.frame` для FLAC = имя Vorbis-ключа: для существующего ключа — в
  исходном написании файла (`date`, `DATE`, `artist`, `musicbrainz_albumid`),
  для добавляемого — канонический uppercase (`ALBUM`, `TITLE`, `TRACKNUMBER`,
  `DISCNUMBER`, `MUSICBRAINZ_ALBUMID`). `before` = исходное значение (`""` если
  ключа не было), `after` = новое. Это сохраняет текущую JSON-схему `Change`.

### 5.2 Что меняется в `cli.blood` / где размещать FLAC-код
- `scan_root`: ветка `ext == "flac"` → `flac += 1`, `inspect_flac(full, rel,
  name)` (через fd, без чтения всего файла), ошибки `IoError` → `error_report(rel,
  "flac", "unreadable", ...)`; `tracks.push(rep)`.
- Подсчёт итогов: по `tracks[i].format` и `status` заполнять `ok_mp3/fixable_mp3/
  ok_flac/fixable_flac/readable_*` и агрегаты.
- `error_report`/`error_report_version`/`report_from_analysis` — добавить
  параметр `format: str` (или отдельную функцию для FLAC-анализа).
- `apply_one`: для `tr.format == "flac"` использовать FLAC-функции сборки и
  верификации; остальной путь (backup → запись → readback → verify → restore)
  общий.
- Логику FLAC рекомендуется вынести в новый `flac.blood` (импорта нет — общий
  namespace `library_guard`), тесты — в `flac_tests.blood`; `norm.blood` и
  `model.blood` — минимальные правки. Имена функций на усмотрение реализатора.
- `--only <rel>` уже сравнивает путь регистронезависимо и работает для FLAC.
- `scan` остаётся read-only; `fix` без `--apply` — dry-run, ничего не пишет.

### 5.3 Существующие тесты, которые изменятся
- `cli_tests.blood`, тест `"scan Root on MemFs counts statuses paths and sorting"`:
  в фикстуре есть `/lib/Singles/06_not_mp3.flac` (4 байта `"fLaC"`). Теперь это
  FLAC-track: `format="flac"`, `status="unreadable"`, `error="truncated
  metadata block header"`. Ожидания теста: `tracks.len()` 10→**11**,
  `unreadable` 2→**3**; добавить проверки `rep.readable_flac == 0`, `ok_flac ==
  0`, `fixable_flac == 0`, `format` у элементов. `ok == 2`, `fixable == 3`,
  `readable_mp3 == 5`, `mp3 == 10`, `flac == 1` не меняются.
- Остальные тесты (`fix dry-run apply...`, `--only`, backup, SimFs, JSON CLI) не
  содержат FLAC — их ожидания не меняются (новые поля `format`/счётчики
  добавляются в JSON автоматически).
- После реализации обновить `scratch\scan-real.json` прогоном `scratch\real_scan.py`
  (ожидаемые числа §6).

### 5.4 Ожидаемые числа на реальной библиотеке
| Поле | До (MP3-ядро) | После (MP3+FLAC) |
|---|---:|---:|
| files_scanned | 7952 | 7952 |
| audio / mp3 / flac / m4a | 5691 / 3840 / 1754 / 97 | без изменений |
| tracks.len() | 3840 | **5594** |
| readable_mp3 / ok_mp3 / fixable_mp3 | 3836 / 3759 / 77 | 3836 / 3759 / 77 |
| readable_flac / ok_flac / fixable_flac | — | **1754 / 1736 / 18** |
| ok / fixable | 3759 / 77 | **5495 / 95** |
| unreadable / unsupported | 4 / 0 | 4 / 0 |
| with_warnings | 2224 | 2224 |
| warnings_summary | missing_year 1328, spam_url 19, tpe2_collab 47, track_total_present 1441 | без изменений |
| `fix` dry-run `changed_count` / `results.len()` | 77 / 3840 | **95 / 5594** |
| `fix --apply` changed_count | 77 | **95** |
| backup объём (полные копии) | 77 MP3 | +463 108 951 байт (18 FLAC) |

---

## 6. Тест-векторы

### 6.1 Формула `mb_album_id` (из `mvp-spec.md`, `norm_tests.blood`)
| albumartist | album | результат |
|---|---|---|
| `Bladee` | `GLUEE` | `9f64390d-51e0-316b-018d-8a09ff14ce3a` |
| `  Bladee ` | ` GLUEE ` | `9f64390d-51e0-316b-018d-8a09ff14ce3a` |
| `Платина` | `Король` | `4329dac5-22c0-f683-c3c7-299521175a42` |
| `$uicideboy$` | `Singles` | `dc66ac99-a1a5-4730-2e8c-67edd27a4ab1` |
| `Tyler, The Creator` | `CHROMAKOPIA` | `e474c590-245d-3dd4-70e9-9e78958d7aef` |
| `KURT92` | `ПЯТЬ ЦИФР НА ДВОИХ` | `d529ef50-a17e-a88d-94a9-e02b74662075` |
| `og buda` | `FREERIO 3` | `725f4fd0-5695-a1bd-c491-379ace67d531` |
| `AC/DC` | `Singles` | `3c611d9e-d9c3-cd4e-a4a9-9bd040efe77e` |
| `A` | `Singles` | `1902f6c3-0a6a-3b18-a0dd-a85b4da366e4` |

### 6.2 Строки/нормализация (переиспользуются из `norm.blood`/`norm_tests.blood`)
- `normalize_artist("i61/tuborosho") == "i61 / tuborosho"`,
  `"AC/DC" → "AC/DC"`, `"OG Buda feat. X" → "OG Buda / X"`,
  `"Tyler, The Creator"` не меняется, `"A x B"` не меняется,
  `"A;B" → "A / B"`, `"A / a / B" → "A / B"`, `"A - SpotubeDL.com" → "A"`.
- `recover_title_from_filename("8. Artist - Title.flac") == "Title"`,
  `"02. Сайфер.mp3" == "Сайфер"`, `"Artist - Title.mp3" == "Title"`,
  `"8. .mp3" == ""`.
- `extract_year("2026-12-25") == "2026"`, `"2024" == "2024"`,
  `"xx1999yy" == "1999"`, `"no year" == ""`.
- `parse_leading_title("7. 404Error")` → `matched, digits="7", rest="404Error"`;
  `"7."`/`"7. "` → не matched.

### 6.3 VORBIS_COMMENT (hex)
- vendor `"v"`, `[("ARTIST","A")]` → `01 00 00 00 76 01 00 00 00 08 00 00 00`
  `41 52 54 49 53 54 3D 41` (23 байта).
- vendor `""`, `[]` → `00 00 00 00 00 00 00 00` (8 байт).
- Кириллица: `"TITLE=Король"` — длина `len(raw)` считается в **байтах UTF-8**
  (`6+1+12 = 19`), не в символах.

### 6.4 Фикстуры `fixtures\flac_library\`
Генератор: `fixtures\make_flac_fixtures.py` (stdlib, детерминированный;
STREAMINFO 44100/2ch/16bit/441000 samples + `md5=0`, аудио — псевдослучайные
256 байт; PICTURE — валидная структура с заглушкой JPEG/PNG). Манифест
ожиданий: `fixtures\flac_library\manifest.json` (статус, error, issues,
warnings, changes, раскладка блоков, `audio_offset`, SHA-256 аудио-хвоста).

| Файл | Ожидание |
|---|---|
| `Artist — Album/01_clean.flac` | `ok`, 0 issues/warnings/changes; блоки STREAMINFO, SEEKTABLE, VC, PICTURE, PADDING(128); все теги канонические (`ARTIST=OG Buda`, `ALBUMARTIST=OG Buda`, `ALBUM=FREERIO 3`, `TITLE=404Error`, `TRACKNUMBER=7`, `DISCNUMBER=1/1`, `DATE=2024`, `MUSICBRAINZ_ALBUMID=725f4fd0-…`). `fix` ничего не пишет (mtime/байты не меняются) |
| `Artist — Album/02_fix.flac` | `fixable`; issues `[artist_needs_norm, date_non_year, title_leading_number, disc_empty, mb_id_mismatch]`; 6 changes: `artist` `i61/tuborosho`→`i61 / tuborosho`, `date` `2026-12-25`→`2026`, `title` `7. 404Error`→`404Error`, `TRACKNUMBER` `""`→`7` (ключ отсутствовал — добавляется uppercase в конец), `discnumber` `""`→`1/1` (ключ был пустой — написание сохраняется), `musicbrainz_albumid` `00000000-…`→`725f4fd0-…`. Нецелевые `lyrics` (многострочный, кириллица, хвостовые пробелы), `genre` ×2, `replaygain_track_gain`, `acoustid_id`, `MY_CUSTOM_KEY` (значение с пробелами по краям) — байт-в-байт. Блоки STREAMINFO, SEEKTABLE, APPLICATION(`LGT1`), VC, PICTURE, PADDING(512): после фикса PADDING 512→499, `audio_offset=1126` не меняется, аудио-хвост тот же. Повторный скан → `ok` |
| `Artist — Album/03_lowercase.flac` | `fixable`; issues `[date_non_year, mb_id_mismatch]`; changes: `date` `2019-03-04`→`2019`, `musicbrainz_albumid` `1111…`→`725f4fd0-…`. Ключи `artist`, `AlbumArtist`, `album`, `title`, `tracknumber`, `discnumber`, `date`, `musicbrainz_albumid` сохраняют написание; дублей ключей не появляется |
| `Artist — Album/06_no_padding.flac` | `fixable`; issues `[artist_needs_norm, disc_empty]`; changes `ARTIST` `A;B`→`A / B`, `DISCNUMBER` `0`→`1/1`; PADDING нет, VC — последний блок (`last=1`); VC +4 байта, `audio_offset` 254→258, аудио-хвост байт-в-байт; PADDING не добавляется |
| `Singles/8. Artist - Title.flac` | `fixable`; issues `[album_empty, title_empty, disc_empty, mb_id_missing]`; warnings `[missing_year]`; changes `ALBUM` `""`→`Singles`, `TITLE` `""`→`Title` (имя файла), `DISCNUMBER` `""`→`1/1`, `MUSICBRAINZ_ALBUMID` `""`→`3c611d9e-…` (fallback на ARTIST `AC/DC`); `ARTIST=AC/DC` не меняется; `DATE` и `ALBUMARTIST` не добавляются; PADDING(128) поглощает +100 → остаток 28, `audio_offset=330` не меняется |
| `Singles/07_empty_artist.flac` | `ok`, changes `[]`; warnings `[missing_artist, missing_album_artist]` (порядок); `MUSICBRAINZ_ALBUMID` не добавляется |
| `Singles/05_broken_magic.flac` | `unreadable`, error `not a FLAC file (missing fLaC magic)` |
| `Singles/05_broken_truncated.flac` | `unreadable`, error `metadata block overruns file` |
| `Singles/05_broken_no_vc.flac` | `unsupported`, error `missing VORBIS_COMMENT block` |
| `Singles/05_broken_vc_len.flac` | `unreadable`, error `Vorbis comment 0 overruns VORBIS_COMMENT block` |
| `Singles/05_broken_dup_artist.flac` | `unsupported`, error `duplicate VORBIS_COMMENT key: ARTIST` |

Все читаемые фикстуры проверены `mutagen.flac.FLAC` (info 44100/2/16/441000,
pictures, vendor `library-guard-flac-fixtures 0.1`); после симуляции фикса
mutagen читает результат, статус повторного анализа `ok`, аудио-хвост совпадает
(SHA-256), STREAMINFO/PICTURE/SEEKTABLE/APPLICATION не изменились. Скрипт
проверки: `scratch\flac_probe\verify_fixtures.py` (0 problems).

Примечание: `mutagen` при чтении терпит некоторые битые длины VC (его
`_distrust_size`), наш парсер строже — это осознанно для безопасности записи;
в реальной библиотеке битых VC нет.

---

## 7. Критерии приёмки

### 7.1 На реальной библиотеке (`scan` read-only)
1. `scan Q:\music\library` не меняет ни один файл (размер+mtime до/после, как в
   `scratch\real_scan.py`).
2. Числа: `files_scanned 7952`, `audio 5691`, `mp3 3840`, `flac 1754`,
   `m4a 97`, `other_audio 0`, `tracks.len() 5594` (3840 mp3 + 1754 flac;
   `format` только `"mp3"`/`"flac"`), `readable_mp3 3836`, `ok_mp3 3759`,
   `fixable_mp3 77`, `readable_flac 1754`, `ok_flac 1736`, `fixable_flac 18`,
   `ok 5495`, `fixable 95`, `unreadable 4`, `unsupported 0`, `with_warnings 2224`,
   `warnings_summary`: missing_year 1328, spam_url 19, tpe2_collab 47,
   track_total_present 1441.
3. FLAC-tracks: ровно 18 `fixable` — корневые `01 Жучий флекс.flac` …
   `18 На войне как на войне.flac`; у каждого `issues = [date_non_year,
   mb_id_mismatch]`, `changes` = `DATE` 2026-12-25→2026 и
   `MUSICBRAINZ_ALBUMID` a53a9fa8-…→4329dac5-…, `warnings=[]`; остальные 1736
   FLAC — `ok`, `changes=[]`, `warnings=[]`, `id3_version=""`.
4. Повторный `scan` даёт побайтово тот же JSON (детерминизм, сортировка по
   `path`).

### 7.2 `fix` на реальной библиотеке
1. `fix` (dry-run): `changed_count 95`, `results.len() 5594`, `backup_dir ""`,
   ни один hash/mtime не изменился.
2. `fix --apply`: `changed_count 95` (77 MP3 + 18 FLAC), `failed_count 0`;
   изменены ровно 95 файлов; backup вне библиотеки содержит 95 исходных файлов
   (включая 463 108 951 байт FLAC), временных/`.bak` файлов в `library` нет.
3. У каждого из 18 FLAC после apply:
   - `audio_offset` не изменился (VC −6 байт, PADDING +6, размер файла тот же);
   - SHA-256 аудио-хвоста совпадает с оригиналом;
   - STREAMINFO, PICTURE (7 372 754 байта), все остальные блоки — байт-в-байт;
     порядок блоков и `last`-флаги прежние;
   - vendor `Lavf63.1.102` и все 72–76 нецелевых комментариев на файл (включая
     дубли `ARTISTS` у 5 файлов) байт-в-байт;
   - значения `DATE=2026`, `MUSICBRAINZ_ALBUMID=4329dac5-…`, ключи остались
     `DATE`/`MUSICBRAINZ_ALBUMID` (uppercase);
   - `mutagen.flac.FLAC` читает файл: все теги, `info`, `pictures`; ffprobe/ffmpeg
     (на выборке) без ошибок.
4. Повторный `scan`: `fixable_mp3 0`, `fixable_flac 0`, `ok 5590` (5495 бывших
   `ok` + 95 бывших `fixable`), `unreadable 4`, `tracks.len() 5594`;
   FLAC: `ok_flac 1754`, `fixable_flac 0`.
5. Повторный `fix --apply`: `changed_count 0`, `failed_count 0`, новые backup не
   создаются, ни один файл не изменён (hash/mtime).

### 7.3 На фикстурах
1. Все 11 ожиданий `fixtures\flac_library\manifest.json` совпадают
   (`status`, `error`, `issues`, `warnings`, `changes`, `blocks`,
   `audio_offset`, `audio_tail_sha256`).
2. `02_fix`: после fix PADDING 512→499, `audio_offset` 1126, аудио-хвост
   идентичен; `lyrics`/`genre`×2/`replaygain_track_gain`/`acoustid_id`/
   `MY_CUSTOM_KEY` и PICTURE/SEEKTABLE/APPLICATION байт-в-байт; `TRACKNUMBER`
   добавлен uppercase в конец; `artist`/`date`/`title`/`discnumber`/
   `musicbrainz_albumid` сохранили lowercase-написание ключей.
3. `03_lowercase`: ключи не переименованы, дублей нет; меняются только 2
   значения.
4. `06_no_padding`: после fix VC вырос на 4, `audio_offset` 254→258, PADDING не
   появился, VC остался последним с `last=1`, аудио-хвост идентичен.
5. `8. Artist - Title`: 4 changes, PADDING 128→28, `audio_offset` 330,
   `ARTIST=AC/DC` цел, `missing_year` warning, `DATE`/`ALBUMARTIST` не добавлены.
6. `07_empty_artist`: `ok` + 2 warning, `MUSICBRAINZ_ALBUMID` не добавлен.
7. Битые/неподдерживаемые файлы дают `unreadable`/`unsupported` с error из
   манифеста, процесс не падает; `fix` их пропускает (`skipped`), файлы не
   меняются.
8. Идемпотентность: после fix любого fixable-фикстура повторный `scan` → `ok`,
   повторный `fix --apply` → 0 изменений (mtime/байты не меняются).
9. Атомарность/бэкап/SimFs-сбои: существующие тесты `cli_tests.blood` проходят
   для FLAC-пути (сбой на backup/write → оригинал цел, temp убран; backup внутри
   `library` отклоняется до записи).
10. `scan` не трогает `library`, ничего не пишет; `mutagen` и наш парсер видят
    одинаковые целевые значения на всех фикстурах.

---

## 8. Вне области / M4A

- **M4A (97 файлов) не трогаем**: только счётчик `m4a`; в `tracks` не входит, в
  `ok/fixable/unreadable/unsupported/with_warnings` не участвует, `format` для
  него не появляется. Запись/чтение M4A — отдельная задача.
- OGG/OPUS (0 файлов) — по-прежнему `other_audio`, без изменений.
- Сеть, Navidrome API, `data/*.json`, `.lrc`, обложки-файлы, переименование
  файлов/папок, изменение `ALBUMARTIST`, нормализация `n/total`, canonical-словарь
  артистов — не трогаем.

---

## 9. Риски и меры

| Риск | Мера |
|---|---|
| `scan` читает 32.5 GB FLAC целиком | `inspect_flac` читает через fd только заголовки блоков и тело VC (≤154 КБ реально); тела PICTURE/SEEKTABLE/APPLICATION пропускаются по offset |
| `fix` теряет PICTURE/SEEKTABLE/APPLICATION/CUESHEET/reserved-блоки или меняет их | Блоки не декодируются: тела копируются сырыми байтами; `verify_new_flac` сверяет байты каждого нецелевого блока и порядок/`last`-флаги |
| Портится аудио-хвост или сдвиг аудио | Аудио-хвост копируется `original[orig_audio_offset..]`; до/после записи сверяются длина и SHA-256; при PADDING разумного размера смещение сохраняется |
| Потеря/перезапись vendor, нецелевых комментариев, мультизначных `GENRE`, дублей `ARTISTS` | Vendor и неизменённые записи переносятся сырыми байтами `KEY=value`; в `verify` — побайтовое сравнение; тесты на `genre`×2 и `lowercase` |
| Смена написания ключей ломает консистентность | Существующие ключи не переименовываются; новые — только канонические uppercase в конец; в отчёте `Change.frame` = фактическое имя ключа |
| Переполнение/битые длины VC | Все длины/границы проверяются в `u64` через вычитание; строгий разбор VC; `unreadable` вместо частичного разбора; max блок 16 MiB проверяется при сборке |
| Битый/чужой FLAC роняет процесс | Пофайловый перехват ошибок, статусы `unreadable`/`unsupported`; 0 таких в библиотеке; фикстуры на 4 вида битых + duplicate key |
| `mutagen.save()` in-place | В production не используется; пишем своим writer'ом через существующий атомарный путь `apply_one` (temp рядом + fsync + rename + readback verify + restore) |
| Большой backup (18 FLAC ≈ 463 MB) + временная копия ~25 MB | `apply_one` уже пишет полный backup в `backup_dir` вне библиотеки; перед apply убедиться в месте на диске; при сбое оригинал не тронут |
| PADDING отсутствует или мал | Правило §4.2.4: поглотить delta в PADDING; остаток — сдвиг метаданных/аудио при неизменном аудио-хвосте (фикстура `06_no_padding`, `8. Artist - Title` — поглощение частичное) |
| Нестандартный PADDING (не нули) | Содержимое PADDING по FLAC-спеке не имеет смысла; в библиотеке все 1754 — нулевые; при изменении длины пишем нули. Реальные файлы не пострадают |
| STREAMINFO не валидируется по содержимому | Проверяем только тип/позицию/длину 34; битый STREAMINFO не лечим (вне задачи), но и не трогаем |
| Гонка с Navidrome/другим процессом | Тот же атомарный rename и обработка ошибок, что и для MP3; при неудаче — `failed`, оригинал цел |
| Расхождение с mutagen на битых VC | Наш парсер строже (mutagen местами терпит битые длины) — осознанный выбор для безопасности записи; в библиотеке 0 расхождений |

---

## 10. Что проверено и что нет

**Проверено фактически:**
- Read-only обмер всех 1754 FLAC (структура, блоки, VC, ключи, регистр, пустые
  значения, дубли, PADDING, PICTURE, vendor, даты, mb id, предупреждения) —
  `scratch\flac_probe\probe_structure.py`, `sim_rules.py` (вывод в
  `structure.json`, `simulation.json`, `sim_rules.out.txt`).
- Симуляция правил §3 на всех 1754: 18 fixable, 1736 ok, 0 warnings.
- Генерация 11 фикстур и их проверка своим парсером + `mutagen.flac.FLAC` +
  симуляция фикса в памяти (`scratch\flac_probe\verify_fixtures.py`, 0 problems).
- Ручная пересборка 4 реальных FLAC на копиях в `scratch\flac_copy\`:
  `mutagen` читает результат, `ffprobe`/`ffmpeg` (полное декодирование) exit 0,
  аудио-хвост и нецелевые блоки/теги идентичны.
- `mutagen.FLAC.save()` на копии — для сравнения (in-place, не для production).

**Не проверено (остаётся на реализацию/эксплуатацию):**
- Реализация на Blood (парсер/сборщик/verify/новые поля отчёта) — предмет
  следующего агента; эта спека и фикстуры — вход для неё.
- Реальный `fix --apply` на `Q:\music\library` (не запускался и запрещён в этой
  задаче; проверка только read-only).
- Поведение Navidrome после переписывания 18 файлов (Rescan вручную) и
  параллельное чтение файла во время замены.
- Декодирование аудио синтетических фикстур (аудио-байты произвольные; mutagen
  читает метаданные/STREAMINFO — этого достаточно для тестов ядра).
- FLAC с ID3v2-префиксом и CUESHEET — в библиотеке отсутствуют (0); правила для
  них описаны, фикстур нет.
- M4A — сознательно не исследовался и не меняется.
