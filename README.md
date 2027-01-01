# Signal Diagnostics

Signal Diagnostics is an open-source Windows toolkit for investigating slow, unstable, or unreachable connections. It combines network measurements, local Windows diagnostics, charts, and shareable reports in one dashboard. Maintained by [Ignosity](https://github.com/Ignosity).

## What you can check

| Question | Tools |
| --- | --- |
| Is my connection slow or unstable? | Speed, ping, packet loss, jitter, latency percentiles, and bufferbloat |
| Why does a site fail to open? | Guided website checks, DNS resolver comparisons, TCP connectivity, and HTTP or TLS details |
| What does Windows see? | Adapter status and link speed, Wi-Fi association, DHCP settings, and TCP connections with process ownership where available |
| Which game region looks promising? | An interactive latency map with per-region methods and endpoint details |
| How has the connection changed? | Traceroute, network health events, historical trends, and named run comparisons |

Export TXT or JSON reports, or print a PDF through the browser. Dashboard exports have redaction enabled by default.

## Run from source

Use 64-bit Windows 10 or 11, Python 3.10 or newer, and Node.js with npm. The UI checks use jsdom 31 and were verified with Node.js 24.

Run these commands in PowerShell from the repository root.

~~~powershell
npm ci --no-audit
npx --no-install esbuild web/main.jsx --bundle --minify --outfile=web/app.js
py network_diagnostic.py
~~~

Signal opens in your default browser. To open a dedicated window with an installed copy of Chrome, Brave, or Edge, run `py network_diagnostic.py --app-window`. For terminal options, run `py network_diagnostic.py --help`. Rebuild `web/app.js` after editing the frontend.

The portable Windows build opens with `SignalApp.exe`. It uses the Microsoft Visual C++ v14 Redistributable (x64) installed on Windows. The optional Rust/Tauri launcher uses WebView2. See [build and release instructions](RELEASE.md).

## First diagnostic run

1. Read the authorized-use notice and choose targets you have permission to test.
2. Select **Run diagnostics** for a single pass, or open an individual test to set its target. **Run live tests** repeats checks until stopped.
3. Inspect individual samples for the target, protocol, and outcome. A missing ping reply can come from ICMP filtering, so compare it with a TCP or HTTPS result.
4. For regional measurements, open **Game Ping** and choose **Compare regions**. Regional latency is an estimate for the measured endpoint. Matchmaking and game-server routing can produce different results.
5. Check the redacted report preview before sharing results. Save a named baseline in **Run history** to compare later.

## Privacy and network activity

Python serves the UI on `127.0.0.1`. Settings, diagnostic audit entries, and saved history are stored locally under `%LOCALAPPDATA%\NetworkDiagnostic` by default. The regional survey starts when requested. DNS comparisons, speed tests, and other external diagnostics send requests to their selected endpoints. Those services can see your public IP and the request they receive. Speed and bufferbloat tests use bandwidth while running. See the [privacy guide](docs/PRIVACY.md) for retention, cleanup, and export details.

## How the code fits together

`network_diagnostic.py` selects browser, app-window, native sidecar, or CLI mode. `react_dashboard.py` serves the React UI and local API. `diagnostics.py` runs the core checks, with local storage and specialized diagnostics in `python_core/`. The optional launcher in `src-tauri/` starts the same Python backend and loads the UI in WebView2.

See the [codebase walkthrough](docs/CODEBASE.md), [function reference](docs/FUNCTION-REFERENCE.md), and [user guide](docs/USER-GUIDE.md).

## Testing and contributing

Build the frontend using the commands above, then run the regression suites.

~~~powershell
py -B -m unittest discover -s tests
npm install --no-audit --prefix node_modules/.ui-verification jsdom@31
node tests/clear-results.cjs
node tests/health.cjs
node tests/advanced.cjs
~~~

The regression suites use fixtures, mocks, and loopback peers. For a pull request, describe what changed and include the checks you ran. For bug reports, include the version from **About**, the Windows version, and the steps to reproduce. Use a redacted report or remove sensitive network details before posting logs.

## License

Copyright © 2026 Ignosity. Signal Diagnostics is licensed under [GNU GPL version 3 only](LICENSE.txt). See the [third-party notices](Third-party%20notices.txt) for bundled components.
