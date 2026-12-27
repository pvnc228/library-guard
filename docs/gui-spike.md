# Native UI feasibility on Windows x86-64 · Blood 0.0.23

December 27, 2026. All experiments stayed in the project and a temporary screenshot folder. The live music collection, scripts, data and Navidrome were outside the experiment.

**Recommendation for the MVP:** use native `pkg/ui` in a separate executable sharing the CLI core. A real window rendered text, controls and a dark theme. The headless test passed. The first build took 12.4 seconds and produced a 1.22 MB executable with no extra DLLs to ship.

The [counter example](examples/ui-counter/) contains the source, manifest and original lock. The spike predates the full application. See [the upgrade report](upgrade.md) for later checks.

## Environment

The original counter used Blood 0.0.23 (compiler `#5451f8f8`). See [Windows prerequisites](toolchain.md).

The original native build needed Clang 16+, lld-link, VS C++ Build Tools and a Windows SDK. This host had LLVM 21.1.8, VS 2022 Community and SDKs 10.0.26100.0 and 10.0.22621.0. No developer prompt was necessary. The first package download required GitHub access.

## 1. Adding pkg/ui

`blood pkg add ui --allow-ffi --allow-callback blood_ui_live_relayout_cb` exited 0.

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

The [example lock](examples/ui-counter/package.lock) points to the 0.0.23 tag. The application has a separate [current lock](../package.lock).

For one window, the pkg/ui README's `ui.run` is enough. The guide describes `ui.app.run`, which adds a dependency for multi-window apps. A dry run of `blood pkg add ui.app --allow-ffi --dry-run` exited 3 because transitive UI access needs an explicit grant. The direct UI dependency needs both FFI and the relayout callback.

The window host supplies the capability. The draw callback receives state and a mutable view. The event handler receives mutable state, a message and commands, and returns commands. Compose keyed columns, rows, stacks, scroll areas, lists and grids using ui.Box. Text, labels, buttons, toggles, fields, editors, images and canvas primitives are available. Scene.open, FakeShell and OutlineText allow headless interaction tests.

## 2. Native counter

```blood
Package {
    name: "ui_spike"
    version: "0.1.0"
    entry: "ui_spike.main"
    deps: [Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }]
}
```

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

### Build and launch

```powershell
Set-Location .\docs\examples\ui-counter
blood pkg fetch

blood check                              # exit 0, "ok: check"
blood test                               # exit 0, "ok listed=0 picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0"
blood build ui_spike.main -o ui_spike.exe  # exit 0, "ok: built ui_spike.main -> ui_spike.exe", 12.4 s, 1,220,096 bytes
```

```text
pid=6096 alive_after_5s=True
MainWindowHandle=93653198 MainWindowTitle=Counter Responding=True
rect=312,312 336x199
screenshot=ui-spike-native.png
stopped exitcode=-1   # Stop-Process -Force, expected forced termination
```

![Native counter window](ui-spike-native.png)

The 336 × 199 capture includes the title bar. The counter shows zero with Add one and Reset buttons. An unexplained first capture showed seven. A repeat showed zero, and the headless test verified the transition from zero to one on activation. No manual click was verified in this experiment. Forced termination explains exit −1. Normal title-bar close was not tested.

### Repeat the smoke test

```powershell
$exe = (Resolve-Path .\ui_spike.exe).Path
$p = Start-Process -FilePath $exe -PassThru
Start-Sleep -Seconds 5
$p.Refresh()
"alive=$(-not $p.HasExited) handle=$($p.MainWindowHandle) title=$($p.MainWindowTitle) responding=$($p.Responding)"
if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force; $p.WaitForExit(5000) | Out-Null; "stopped exit=$($p.ExitCode)" }
```

## 3. Application design proposed at the time

Keep ID3 parsing, auditing and normalization independent of UI. Leave the CLI as the package entry and give the GUI its own public main. Build it with `blood build library_guard.gui.main -o library-guard-gui.exe`. The prototype suggested scroll/list for tracks, fields for paths and filters, and ui.kit buttons, cards, progress indicators and dialogs. See the [actual GUI design](gui/gui-design.md) for the eventual window loop.

The main risks were experimental Windows support, API changes, compiler prerequisites on other machines and the need for an interactive desktop for live tests. Keep the lock pinned. The spike did not exercise long scans on the UI thread, long-term stability or file dialogs. The separate ui.desktop package offered Windows dialogs and links, without notifications or credential storage.

## 4. Alternatives tested

### 4.1 WebAssembly and ui.web

A basic module with add and main built successfully using `blood build wasm_probe.main --target wasm32-wasip1 -o wasm_probe.wasm` (112 bytes). LLVM supplied wasm-ld. Building ui_spike.main for the same target failed after 24.4 seconds with exit 1. The native Windows FFI host caused `wasm-ld: error: symbol type mismatch: blood_ui_live_relayout_cb` (data versus function).

On the dev branch, ui.web.Surface is a separate adapter for ui.App. The JavaScript modules include abi, window, host, render, editor and trap. Host startup expects #surface, #access, #back and #labels, loads surface.wasm without imports and initializes WebGPU. The repository had window_render_test.js but no complete surface.wasm application build example.

On 0.0.23, `blood pkg add ui.web --dry-run` exited 3 requesting a transitive FFI and callback grant via ui.web → ui. A custom entry exporting the required ABI, JavaScript bundle and WebGPU-capable browser would need a separate investigation.

### 4.2 Minimal HTTP server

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

After adding the port-zero return to give the loop an exit, check and `blood build http_probe.main -o http_probe.exe` succeeded. Invoke-WebRequest to http://127.0.0.1:8099/ received status 200 and length 249. The hidden process remained alive until stopped (−1).

This prototype handles one request per connection. Routing, MIME selection, keep-alive, concurrency, request bodies and graceful shutdown would require more work. A browser version could serve HTML, CSS and JavaScript with /api/scan and /api/apply. The separate http package required extra permissions in a dry run (exit 3). The prototype did not use it.

### 4.3 Static report

A self-contained HTML file with inline CSS, scripts, issues and tag diffs could be written using Fs or Stdio and opened with `cmd /c start "" report.html`. This was a fallback proposal only. It needs no server, native window or listening port.

## 5. Decision

Use native UI for direct interaction, consider the tested HTTP transport for a browser client and keep static HTML as a possible report format. Defer the custom web host.

## 6. Reproduction notes

In PowerShell 5.1, redirected native errors with Stop can become NativeCommandError. Inspect LASTEXITCODE and capture diagnostics with `2>&1 | Out-String`. A successful package dry run alone does not prove a native build will link.

## 7. Running the counter

Use the [build steps above](#build-and-launch) from the repository root with the original 0.0.23 compiler. Launch `.\ui_spike.exe` in an interactive Windows session from the example directory. This standalone package has its own entry point and lock.
