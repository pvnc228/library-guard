# Building on Windows x64

The current application uses [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25). The [upgrade report](upgrade.md) records the package changes and test results. Older notes describe the 0.0.23 experiments.

## Prerequisites

- Extract the Windows x64 compiler archive as a unit. Keep `bin` and `share/blood/std-store` together. Add the extracted `bin` directory to PATH in your shell. Printing the version alone does not test the standard library.
- Install the Visual Studio C++ build tools and Windows SDK. The verified setup used Visual Studio 2022 and SDK 10.0.26100.
- Put Clang and lld-link on PATH. The tested [LLVM 21.1.8 Windows archive](https://github.com/llvm/llvm-project/releases/tag/llvmorg-21.1.8) expanded to about 3.84 GiB. See the [tagged Windows build guide](https://github.com/anomalyco/blood/blob/v0.0.25/docs/windows-bootstrap.md).
- Use a writable cache outside the checkout. The default works if the user cache is external. For an isolated build, set the following in PowerShell before fetching packages.

```powershell
$env:BLOOD_CACHE_DIR = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
Get-Command blood, clang, lld-link
```

Follow the [build commands](../README.md#build-on-windows) from the repository root. Keep the root lockfile. Running package update can move dependency revisions. The first fetch requires network access. The compiled application works offline.

## Troubleshooting

| Symptom | Check |
|---|---|
| Compiler found but standard library missing | Restore the compiler archive layout. |
| Cannot start clang.exe | Check which Clang PowerShell resolves. The original bootstrap also worked with BLOOD_CC set to the absolute path of clang.exe and the linker beside it. |
| Cache inside checkout | Choose an external folder before running any package or build commands. |
| No Blood workspace or package found | Start in the directory containing the application manifest. |
| Fewer tests executed than passed | Cached verdicts count as passes. Set `$env:BLOOD_NO_VERDICT_CACHE = '1'` for a fresh run. |

On Windows PowerShell 5.1, redirecting a native command's stderr can turn diagnostic output into NativeCommandError. Check `$LASTEXITCODE` immediately after each native command.

## Original 0.0.23 bootstrap record

The original run used Windows PowerShell 5.1 without a developer prompt or permanent PATH changes. The compiler reported `#5451f8f8` and store vintage `#ce5d0f30`. A fresh package created with `blood new hello` passed check and one test. Both the native executable and `blood run hello.main` printed `hello from hello`. The [UI counter](examples/ui-counter/) was a separate experiment.

| Artifact | Recorded SHA-256 |
|---|---|
| [Blood 0.0.23 Windows x64 ZIP](https://github.com/anomalyco/blood/releases/download/v0.0.23/blood-0.0.23-windows-x86_64.zip) | `5db3eb5c56217271f373b0000e5e6f8943a2eb22bf043af9d9da8aa95a2869dc` |
| [0.0.23 checksum file](https://github.com/anomalyco/blood/releases/download/v0.0.23/SHA256SUMS.txt) | `94ebc7de3960f5c4b0279d58216e9520788a4a682a566a12838d08e8ea55ffbb` |
| [LLVM 21.1.8 x64 MSVC archive](https://github.com/llvm/llvm-project/releases/download/llvmorg-21.1.8/clang%2Bllvm-21.1.8-x86_64-pc-windows-msvc.tar.xz) | `749d22f565fcd5718dbed06512572d0e5353b502c03fe1f7f17ee8b8aca21a47` |

The Blood ZIP matched the release checksum. The LLVM digest identifies the downloaded file only. The original run did not verify its signature or test cross-compilation, sanitizers or the installer.
