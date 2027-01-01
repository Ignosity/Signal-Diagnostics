# Learning the Signal Diagnostics codebase

This guide describes the Signal Diagnostics 1.0.0 checkout. Read it with the source open. The examples follow code that ships in the Windows package, with earlier experiments called out separately.

Read the [function and method reference](FUNCTION-REFERENCE.md) for source links, signatures, returned values and side effects. The same explanations live beside the code as docstrings and comments.

## 1. Start with the three layers

| Layer | Where to start | What it owns |
| --- | --- | --- |
| React interface | [web/main.jsx](../web/main.jsx) | Navigation, test controls, session results, and reports |
| Loopback HTTP service | [react_dashboard.py](../react_dashboard.py) | Serves the compiled interface, validates requests, dispatches work, returns JSON |
| Diagnostics and Windows integration | [diagnostics.py](../diagnostics.py), [local_tools.py](../local_tools.py), [tcp_inventory.py](../tcp_inventory.py) | Network measurements, adapter snapshots, and local OS calls |

The Tauri layer is an optional host for the interface. The same React code calls the same backend in desktop and browser modes.

### What happens on startup

1. **Browser mode** starts [network_diagnostic.py](../network_diagnostic.py), which calls the local dashboard launcher. The launcher binds an available loopback port and opens the default browser.
**App-window mode** uses the same Python startup path but launches an installed browser with a dedicated profile and a loopback app URL. [python_core/app_window.py](../python_core/app_window.py) selects Chrome, Brave, or Edge from standard installation folders. The executable name or `--app-window` selects this presentation, and the local profile response tells React which mode launched.

2. **Desktop mode** starts [src-tauri/src/main.rs](../src-tauri/src/main.rs). Rust launches the Python executable as a sidecar and reads its port from a temporary file. For the single-file build, Rust first writes the embedded backend into a newly created session directory. The launcher owns that directory until the backend exits. It opens a WebView2 window at that address and sets the native-mode flag. Navigation in the webview is limited to the application origin. When the desktop app exits, Rust cleans up the sidecar.
3. Python serves [web/index.html](../web/index.html), the generated `web/app.js`, CSS, fonts, and local documents. React mounts in the root element. It reads `/profile` and `/policy`, fills the test defaults, and starts its keepalive. The regional survey starts when the authorized-use state allows it.

## 2. Follow a Ping result through the stack

1. In [web/main.jsx](../web/main.jsx), the test button invokes `run("Ping")`. It reads the current target settings. If Ping is set to use the Speed server, it obtains that server and uses the download URL's hostname.
2. [web/session.js](../web/session.js) sends a JSON POST to `/sample` on the current origin. It uses an AbortSignal supplied by the caller and turns a non-OK response into a meaningful error.
3. [react_dashboard.py](../react_dashboard.py) checks the origin and body, applies the policy checks and concurrency limits, and creates a [diagnostics.py](../diagnostics.py) `Options` instance. A lock prevents overlap between samples of the same core check.
4. `run_diagnostics()` dispatches `ping_host()`. On Windows, Python starts `ping.exe` with a bounded count and wait, parses the replies, and returns a `Result`. `details` carries statistics such as reply counts, RTTs, average latency, and jitter. A missing reply can be inconclusive because ICMP can be filtered.
5. The service records eligible metrics to SQLite and returns the result. React assigns a timestamp, updates the current test row and series, and renders the dashboard or detail chart.

For this path, a response has general fields `test`, `target`, `status`, and `message`, plus a check-specific `details` object. For examples, read the assertions in [tests/test_local_api.py](../tests/test_local_api.py) and [tests/health.cjs](../tests/health.cjs).

### One run versus a live run

`runSuite()` in `main.jsx` schedules selected checks with two frontend workers. A one-pass run processes each selected check once. Live runs reschedule checks and accumulate bounded chart history. Detailed test pages can collect multiple samples for a summary. The Settings ordered suite stops when a step fails to pass. Pause delays scheduling fresh samples. Stop aborts the browser's wait and prevents new work from starting. A dispatched backend check can still finish within its timeout.

The server keeps separate slots for normal diagnostic actions and for map and location requests. Keepalive requests let it remain available while the interface stays open. The browser-mode service exits after its idle interval if the page stops contacting it.

## 3. Backend reference

| File | Read this to understand |
| --- | --- |
| [network_diagnostic.py](../network_diagnostic.py) and [Network Diagnostic.pyw](../Network%20Diagnostic.pyw) | The entry points, source/browser startup, Tauri sidecar argument, and terminal parser |
| [network_defaults.py](../network_defaults.py) | How Windows adapters are inspected and selected, where the gateway, address and resolvers come from, and how default targets are populated |
| [react_dashboard.py](../react_dashboard.py) | Local HTTP handlers, error handling, serialized results, request constraints, and server lifecycle |
| [diagnostics.py](../diagnostics.py) | Shared data classes, host and URL validation, DNS packets and answers, ping, TCP, HTTP/TLS, speed tests, regional probing, and CLI report formatting |
| [local_tools.py](../local_tools.py) | Wrappers around Windows tools, trace parsing, subnet math, and local compatibility functions |
| [tcp_inventory.py](../tcp_inventory.py) | Windows IP Helper TCP table, process and owning module lookup, handshake direction, and optional TCP statistics delta sampling |
| [python_core/policy.py](../python_core/policy.py) | Authorized-use acknowledgment, local audit entries, preferences, and coordination limits |
| [python_core/nearby.py](../python_core/nearby.py) | Benchmark directory lookup and candidate selection by measured HTTPS RTT |
| [python_core/health.py](../python_core/health.py) | Gateway and external reachability, link rate observations, outage estimates, and optional public-IP change checks |
| [python_core/trends.py](../python_core/trends.py) | Bufferbloat phases and grades, hourly aggregates, and hashed route baselines |
| [python_core/history.py](../python_core/history.py) | Named reports stored as JSON in SQLite |
| [python_core/widget.py](../python_core/widget.py) and [widget.ps1](../python_core/widget.ps1) | Tray and overlay process lifecycle, temporary snapshots, and desktop notifications |
| [python_core/dns_records.py](../python_core/dns_records.py) and [adapters/windows/radio.py](../adapters/windows/radio.py) | DNS record and WLAN parsing helpers kept for auxiliary or development workflows |

### Measurements worth reading closely

- **DNS** calls the system resolver and compares direct A and AAAA queries. A comparison may answer while the system lookup fails because different resolvers and caches are involved.
- **Speed** shares the same `Options` and `Result` abstractions as the simpler checks. The download path accounts for time spent receiving the payload. The ordinary upload estimate uses timed POSTs and can decline to report a rate when acknowledgment timing varies too much.
- **Bufferbloat** is a separate Speed mode. [python_core/trends.py](../python_core/trends.py) obtains idle samples for each phase, runs four bounded transfer workers, and grades the increase only when enough TCP probes land during transfers. The overall grade uses the larger of the two graded increases.
- **Game Ping** looks up a known catalog city and checks its available endpoints. Python preserves the result per method and chooses UDP, ICMP, TCP, then HTTPS for the primary reading. React filters, ranks, and maps those same results. A geographic line in the UI represents distance, while Traceroute shows observed hops.
- **Network health** combines a Windows snapshot with optional reachability observations to identify likely issues. The suitability estimates in React consume real Ping, Stability, DNS, Web, and Speed results. Partial data produces an estimate and a list of missing measurements.

### HTTP routes by purpose

| Routes | Payload or response |
| --- | --- |
| GET `/profile`, `/policy`, `/alive` | Detected defaults and adapter context, acceptance/preferences, server keepalive |
| POST `/sample` | Core check name, options and mode, yielding one diagnostic result |
| POST `/origin`, `/beacon`, `/region-ping`, `/nearby-server` | Approximate location, catalog checks and automatic benchmark selection |
| POST `/trace`, `/health`, `/app-rates` | Hop results, active health observations, per-process TCP bandwidth |
| GET `/connections`, `/wifi`, `/lease`, `/subnet?cidr=…` | Local views and subnet math |
| GET/POST `/history`, `/display` | Saved runs and display preferences. History also accepts an ID in the query |
| GET `/trends`, POST `/erase-trends` | Numeric history, confirmed removal of aggregates and route baselines |
| POST `/accept`, `/clear-preference`, `/sidebar` | Acceptance and persisted UI settings |
| POST `/widget`, `/project-link` | Windows tray updates or opening a predefined publisher link |
| GET `/license.txt`, `/third-party-notices.txt` | Local text shown in About |

These are internal routes bound to the current session's local origin. Keep authorization, validation, and concurrency checks in Python when adding an active tool.

## 4. Frontend reference

| Files | Responsibility |
| --- | --- |
| [main.jsx](../web/main.jsx), [session.js](../web/session.js) | Root app, page lists, dashboard, core suite scheduler, reporting, and common request helper |
| [chart.jsx](../web/chart.jsx) | Converts time and values into a responsive SVG plot. Long lines preserve extrema when reduced. Bars keep the peak measurement per time bucket. Full charts use a single pointer layer and keyboard sample selection |
| [regionping.jsx](../web/regionping.jsx), [gameping.jsx](../web/gameping.jsx) | Regional survey and map with fixed-ratio geometry, filtering and ranking, plus direct ICMP target lists |
| [advanced.jsx](../web/advanced.jsx), [health.jsx](../web/health.jsx) | Stability series, Bufferbloat workflow, trends view, health monitoring and connection suitability |
| [workbench.jsx](../web/workbench.jsx), [workspace.jsx](../web/workspace.jsx), [bandwidth.jsx](../web/bandwidth.jsx) | Local snapshots, hop graph, and Windows TCP bandwidth UI |
| [guidance.jsx](../web/guidance.jsx), [result.jsx](../web/result.jsx) | Guided website checks, baseline comparison, redacted sharing, and result rendering |
| [display.jsx](../web/display.jsx), [style.css](../web/style.css) | Display preferences, command palette, responsive layout, and themes |
| [about.jsx](../web/about.jsx), [project-links.json](../web/project-links.json) | Version, publisher, bundled legal documents, and the shared developer link |
| `web/beacons.json`, `web/https-regions.json`, `web/icmp-regions.json` | Regional labels, coordinates and supported target data used by the UI and backend |
| `web/index.html`, `web/app.js`, and bundled WOFF2 fonts | Static entry, generated React bundle, and local fonts. Rebuild the bundle from JSX |

### Frontend state and saved data

`results` holds the six core check summaries for the session. `evidence` holds data emitted by other tools for reports. The chart receives plain series objects with name, unit and points, while the backend remains responsible for the measurement. Clear results resets transient state and stops future session samples. The four SQLite databases preserve user preferences, baselines, link events, and trends across restarts. See [the privacy guide](PRIVACY.md) for their names and location.

## 5. Native shell, builds, and older code

- [src-tauri/src/main.rs](../src-tauri/src/main.rs) starts the shell and owns the backend child process. [caption.rs](../src-tauri/src/caption.rs) applies Windows caption colors and respects the system high-contrast setting. [tauri.conf.json](../src-tauri/tauri.conf.json) supplies product name, version and publisher. Keep the Cargo package version and lockfile entry in sync. `build.rs` invokes Tauri's build setup and `make-icon.ps1` regenerates the Windows icon.
- [build/SignalDiagnostics.spec](../build/SignalDiagnostics.spec) collects the backend, assets and bundled legal files, and applies version metadata to the one-file executable. [RELEASE.md](../RELEASE.md) documents the complete build.
- The browser and Tauri entry points both use React. The synthetic sample under fixtures is an input to a regression test.

## 6. Make your first change

1. Start with a label or test description in `web/main.jsx`, then rebuild `web/app.js` and run in browser mode from source.
2. Follow the Ping walkthrough and add a harmless display field for a measurement that already exists in `details`.
3. For a change to test behavior, start with a mock or loopback test. Add or update the Python result first, then consume it in React and test the UI.
4. Make a bundle and verify it on both launchers before distributing. A working source checkout does not prove the packaged assets were updated.

Use [RELEASE.md](../RELEASE.md) for commands and a map of the test suites.
