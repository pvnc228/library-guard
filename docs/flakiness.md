# Flakiness and determinism audit · Blood 0.0.23

December 27, 2026, 02:11–02:20 UTC+3. This independent run covered the **33-test MP3 build** on Windows 11 x86-64, PowerShell 5.1, Python 3.13.3 and LLVM/Clang 21.1.8. The GUI and FLAC implementation came later. The tester left the sources, fixtures, manifest and other documents untouched. The hashes below matched at the start and end.

| File | SHA-256 |
|---|---|
| `cli.blood` | `eefd5815c59a683091fc3d3411b1c6b69f017bb08ac0dcd4c25b52e1c150bd6c` |
| `cli_tests.blood` | `e8dbf6b89b6dfde2256822973301ae3f13a1547f6e64df39ba73faacadab9545` |
| `id3.blood` | `e4443c32dbc376baccdaf24e6c833d4dfaf8b32f0f8851fd6ec01016e0041d05` |
| `id3_tests.blood` | `664ee2e1d139b4d7cce103dd8555d21d5648b183ce8c64757067e2f248c1b6cf` |
| `model.blood` | `c34885662ab4b500622a26159546b29f8df8b7c0ff9ae2d4446077c17c0c720b` |
| `norm.blood` | `7f32a3a0d94ba417c621e8b8c95c7b11f8af9affced5ddad3d021fa782f28d69` |
| `norm_tests.blood` | `e405cf6e8a04031c15110c415d165f2cac15c3d2d85d2c4a6b77e91f6f1346b8` |
| `library-guard.exe` | `919715981992ea2dd1f3a7f5b70d4b832c1fb1ec2178b33df7ffda14f7fe0820` |

## 1. Potential sources of variation

- Only the default backup location depends on the clock (cli.blood:454). Unit tests supplied Clock.Fixed at cli_tests.blood lines 286, 360, 387, 414, 429, 445, 463 and 502. An explicit backup path removes this variation. Scans require no clock.
- No production code used std.sys.Random. The artist idempotence property (norm_tests.blood:81–91) draws UTF-8 of length 0–24. The album ID shape property (93–102) draws two UTF-8 strings of length 0–30. Both run in the VM with eight default cases (0–7). The native engine refuses Tape. Seed flags skip tests without a seed parameter.
- Default runs cached 23 pure tests and executed 10 host-dependent tests. JSON showed cached default Tape verdicts, a new head hash after edits and no reuse for explicit seeds, even on a repeated 0:5 run. Setting BLOOD_NO_VERDICT_CACHE=1 forced all 33 to run.
- scan_root sorts tracks by path and warning counts by code (cli.blood:270,298). No unordered map or set controls output. Each test supplies fresh MemFs, SimFs, Env.Test or Stdio.Capture layers. SimFs faults occur at operation 2 or 3. Tests share no temporary files.
- The host path join test uses host_flavor and is classified as RunDependent, though the assertion only checks the /base prefix. Tests read no real environment variables.
- The per-test limit was 30,000 ms. No timing assertions. A 1,000-seed batch took about 2.05 seconds and the full norm + ID3 VM run took 2.76 seconds. With cohorts disabled the entire suite could take 31.7 seconds.

## 2. Commands and results

These commands used Blood 0.0.23 on PATH and the working directory of the early MP3 build. The current [build instructions](../README.md#build-on-windows) use a later version.

### 2.1 Static checks

Both commands exited 0. Check took 86 ms and lint 24 ms. Lint reported one advisory, `swappable_str_params` for `library_guard.error_report_version`.

### 2.2 Default and fresh runs

The environment assignments below are shorthand. In PowerShell, set the corresponding `$env:` variables before calling Blood.

| Command | Runs | Exit | Result | Time (ms) |
|---|---|---|---|---|
| Default `blood test` (cache on) | 10 | 0 ×10 | `ok listed=0 picked=33 executed=10 passed=33 failed=0 skipped=0 refused=0 cached=23` | 880–957 |
| Fresh `BLOOD_NO_VERDICT_CACHE=1 blood test` | 5 | 0 ×5 | `ok listed=0 picked=33 executed=33 passed=33 failed=0 skipped=0 refused=0` | 1193–1323 |
| `BLOOD_NO_VERDICT_CACHE=1 blood test cli_tests.blood` | 5 | 0 ×5 | `picked=11 executed=11 passed=11 failed=0` | 952–1225 |
| `BLOOD_NO_VERDICT_CACHE=1 blood test id3_tests.blood` | 5 | 0 ×5 | `picked=14 executed=14 passed=14 failed=0` | 962–986 |
| `BLOOD_NO_VERDICT_CACHE=1 blood test id3_tests.blood cli_tests.blood` (reverse order) | 5 | 0 ×5 | `picked=25 executed=25 passed=25 failed=0` | 1004–1085 |
| `BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_COHORT=1 blood test` | 3 | 0 ×3 | `picked=33 executed=33 passed=33 failed=0` | 1181–1368 |
| `BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_COHORT=0 blood test` | 3 | 0 ×3 | `picked=33 executed=33 passed=33 failed=0` | 5922–31659 |
| `BLOOD_NO_VERDICT_CACHE=1 blood test --engine vm norm_tests.blood id3_tests.blood` | 1 | 0 | `picked=22 executed=22 passed=22 failed=0` (8 norm + 14 id3, Tape `cases=8` ×2) | 2759 |

All 31 native tests and both VM properties passed. No skips or refusals in the full runs.

### 2.3 Tape properties

Use `--seeds START:COUNT`, `--seed N` or `--replay TOKEN`. Each seed produces one case per property.

| Command | Range | Cases per test | Result | Time (ms) |
|---|---|---|---|---|
| `blood test norm_tests.blood --seeds 0:100` | 0..99 | 100 | pass ×2, exit 0 | 903 |
| `... --seeds 0:5 --json` | 0..4 | 5 | `pass cases=5`, `ran=5`, `cached=false` | 822 |
| `BLOOD_NO_VERDICT_CACHE=1 ... --seeds 0:500` | 0..499 | 500 | pass ×2, exit 0 | 1404 |
| `BLOOD_NO_VERDICT_CACHE=1 ... --seeds 0:1000` | 0..999 | 1000 | pass ×2, exit 0 | 2020 |
| `... --seeds 1000:1000` | 1000..1999 | 1000 | pass ×2, exit 0 | 2038 |
| `... --seeds 2000:1000` | 2000..2999 | 1000 | pass ×2, exit 0 | 2093 |
| `... --seeds 3000:1000` | 3000..3999 | 1000 | pass ×2, exit 0 | 2044 |
| `... --seeds 4000:1000` | 4000..4999 | 1000 | pass ×2, exit 0 | 1986 |
| `... --engine vm --seeds 0:1000` | 0..999 (explicit VM) | 1000 | pass ×2, exit 0 | 2028 |
| `... --seed 0` / `--seed 42` / `--seed 18446744073709551615` | one each | 1 | pass ×2, exit 0 (each) | — |
| Concurrent runs (2.4) | 10000..12999 + 13000..15999 | 6000 | pass ×2, exit 0 | ~2–6 s/process |
| `BLOOD_NO_VERDICT_CACHE=1 ... --fuzz 5s` | fuzz | 3609 + 5342 | `pass`, exit 0, 0 failures | 10648 |

Each property saw 11,001 distinct seeds (0–4999, 10000–15999 and 2^64−1). Including repeats, both passed 12,608 cases each, or 25,216 total. The separate five-second runs added 3,609 album ID and 5,342 artist cases. No failures or replay tokens.

### 2.4 Concurrent runs

Each group ran three processes. The initial A/B/C summaries matched the repeats, but PowerShell 5.1 did not capture their exit codes. Reading the process Handle before waiting fixed collection. All nine A2/B2/C2 exits were 0.

- A2 used fresh 1,000-seed batches starting at 13000, 14000 and 15000. Both properties passed in each process.
- B2 executed all 33 tests per process with caching disabled.
- C2 shared the default cache. Each process executed 10 tests and reused 23.

A2/B2 took up to six seconds per process under contention. No cache, build or file races were observed.

## 3. CLI determinism

### 3.1 Real library, read only

Five sequential runs of `library-guard.exe scan <library>` exited 0 with empty stderr. Times in ms were 1790, 1559, 1265, 1797 and 1552. Each stdout contained 1,992,047 bytes with SHA-256 `7f842ba4f131c2b8ba71987b09402650547d23b68d431a0eab2996e4bbd64c30`, matching both previous reports.

`files_scanned=7952, audio=5691, mp3=3840, flac=1754, m4a=97, other_audio=0, readable_mp3=3836, unreadable=4, unsupported=0, ok=3759, fixable=77, with_warnings=2224, tracks=3840`. The newest file modification date remained December 25.

### 3.2 Fixture scans

Five scans of a fresh copy of the MP3 fixtures exited 0 in 7–12 ms. All 3,858 bytes matched, SHA-256 `a17a6112cb793495c5c3f31115d6e550637ada0714db3ce3f6d9494dd04bbad7`. Six audio files, five MP3s, four fixable, no unreadable files, one warning.

The first two tracks had leading numbers, empty discs and mismatched or absent album IDs respectively. No Tags had no ID3. Track 03 lacked a disc and album ID and warned about its missing year. Track 04 lacked a disc.

### 3.3 Dry run

Three runs of fix on a separate fixture copy exited 0. Each reported `apply=false, changed_count=4, failed_count=0, backup_dir=""`. Stdout SHA-256 was `052fac6d67861785472772c243395029dbd7fce7f7b20c2d8c2c6ec1ca398b6e`. All six hashes, sizes and nanosecond modification times stayed unchanged. No backup directory appeared.

### 3.4 Applying twice to five fresh fixture copies

For each copy the verification script ran `library-guard.exe fix <library> --apply --backup <backup>` and repeated with backup2.

- First passes exited 0 with four changes, no failures and empty stderr. Only the four changed files were backed up, byte for byte. Other files retained their hashes.
- Second passes exited 0 with zero changes or failures. No Tags was skipped both times. No backup2 directory was created.
- All five final snapshots matched in size and SHA-256. After replacing the path with `<LIB>`, fixtures/id3_dump.py output hashed to `c4d5eeb77418eaba8bc5ef7fc682f065d6d33254bc4e3eaa83264401c86fa936`. Apply reports excluding root and backup_dir hashed to `a04d9e487818797df3ed7d7d2c0b7611507e469e52063cb3c8242fb3d3e009ef`.

```
Artist — Album/01. Track One.mp3   5284caefc9b07561b643e82ce7b9e2615fcb5f24acb1933a980ee5b76f6e6d1e
Artist — Album/02. Сайфер.mp3      531592f407cfd1a669ad0119048247aec58b60b74292665c2f80fe09e830dbb0
No Tags.mp3                        c718b82769722df13babf9fa89905d94f0410bd1bb2678801b82d7f1e2ead367
Singles/03_no_year.mp3             b714091cec6d3b1b9e5a54e809bb7fc6913577e7d0dcccf3488108c7f5691f9b
Singles/04_clean.mp3               e9ffe6bb3068fa0ead8b44378dfcfe5ee552c728609090e24569fbd4bb6a2b16
Singles/06_not_mp3.flac            d844a1b78501822aea150b780dedf2d0e9bec2fb44cdc5b14e34c42444326b4e
```

Despite the no-op comment in make_fixtures.py:123, 04_clean.mp3 lacks TPOS. Setting it to 1/1 consistently accounts for the fourth changed file. Fixtures were left alone.

## 4. Conclusions and limits

No intermittent failures surfaced. Scans were repeatable, dry runs preserved file metadata and applying twice was idempotent on these copies. No writes were attempted on the real library. The audit did not cover Linux/macOS, release or sanitizer builds, longer runs, other seeds, comparison of timestamp-based backup directories or the Tape generator itself. Input distributions can change across toolchains.

The supporting logs and local fixture copies were temporary test artifacts. Paths and timing vary by machine, so compare repeated runs against each other rather than expecting these historical hashes on another checkout.
