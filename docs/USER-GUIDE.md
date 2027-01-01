# Signal Diagnostics 1.0.0 user guide

Signal Diagnostics by Ignosity helps diagnose slow or intermittent connections on 64-bit Windows 10 and 11. It provides local network snapshots, direct connectivity tests, a regional latency map, and reports you can save or share.

## Quick start

Signal Diagnostics is open source under GPLv3. The Windows ZIP includes the matching source archive. The executable requires the [Microsoft Visual C++ v14 Redistributable (x64)](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) and uses the copy available on the system.

**App-window edition.** Extract the ZIP and open **SignalApp.exe**. Signal uses an installed Chrome, Brave, or Edge browser in a window without browser tabs. If a supported browser cannot be started, the default browser opens instead. The window uses its own browser profile under the local Signal data folder.

**Single-file build.** Open **SignalPortable.exe**. It contains the Python backend and does not need another EXE beside it. Microsoft Edge WebView2 is required, and Windows must allow the app to write and run its temporary backend files. The launcher's normal shutdown cleans up its session directory.

**Two-file build.** Follow the steps below for the regular Windows ZIP.

1. Extract the entire Windows ZIP into a folder you control. Launch **signal-desktop.exe** and keep **SignalDiagnostics.exe** in the same folder.
2. If the desktop window cannot open, run **SignalDiagnostics.exe** to use the same dashboard in your default browser. Desktop mode uses Microsoft Edge WebView2. The package includes the Python runtime and the interface.
3. Read the authorized-use notice before running active tests. Use tests only on targets you are authorized to check. To measure regional latency, open **Game Ping** and choose **Compare regions**.
4. On the **Dashboard**, select **Run diagnostics** for one pass, or **Run live tests** for continuous checks. Use **Pause** or **Stop live tests** when you are done.
5. Open **Preferences → About** to find the version, publisher, source repository, license, and third-party notices. **Copy version information** helps when reporting a problem.

The Windows package is unsigned. Compare its SHA-256 checksum against a trusted value from the person distributing the package when one is provided.

## Choose the right test

| I want to check | Use |
| --- | --- |
| Whether Windows negotiated my Ethernet link at the expected rate | **Network health** for the reported rate, prior observations, optional monitoring, and health findings |
| Why a particular site fails | **Website check** for gateway, DNS, TCP, and web checks. Use **Monitor changes** for intermittent failures |
| Whether packets can reach a host | **Ping** for ICMP, **TCP** for one host and port, or **Web** for HTTP status and TLS |
| Which DNS resolver is answering | **DNS** for the Windows system lookup and comparisons against configured and selected public resolvers |
| Which game region looks promising | **Game Ping** for regional estimates, protocol filtering, per-region details, and direct ICMP publisher targets |
| Whether ping spikes or drops over time | **Stability** for latency percentiles, jitter, and ICMP loss |
| Whether downloads or uploads increase latency | **Bufferbloat**, after reviewing and authorizing the download and upload endpoints |
| How much throughput a particular server provides | **Speed** for automatic nearby server selection or a custom download and upload endpoint |
| Whether performance changed recently | **Trends** for local numeric history or **Run history** for named snapshots and comparisons |
| Which local processes have TCP connections | **Connections** for socket ownership and direction information when available. Optional bandwidth sampling reads existing counters on established external IPv4 TCP sockets |
| Which adapters, Wi-Fi network, or DHCP lease Windows sees | **Interfaces**, **Wi-Fi**, or **DHCP** |
| Where along a route delay appears | **Traceroute** for hop replies and changes among comparable replies. **Subnet** calculates address ranges offline |

## Read the results

**PASS** means the test met its own condition. **FAIL** means it observed a failure. **INCONCLUSIVE** means the available evidence could not establish an answer. Look at the sample details for the target, protocol, and exact outcome.

- Some hosts and routers ignore ICMP. Check TCP or HTTPS before interpreting unanswered pings as an outage. Intermediate traceroute hops can reply slowly while forwarding traffic normally.
- Regional markers can use GameLift UDP, ICMP, TCP, or HTTPS. Open a region to see the endpoint and method. The location is approximate, and measurements can differ from a particular game match.
- Speed results depend on the endpoint, path, transfer duration, and other traffic. The Windows Ethernet link rate and measured internet throughput describe different parts of the connection. Live speed checks transfer data continuously until stopped.
- Bufferbloat compares idle and loaded TCP timings. A direction needs enough overlapping samples for a grade, and the overall grade needs both directions. Allow up to 48 MiB download and 24 MiB upload per run.
- A bar shows the peak observed sample for its time bucket. Select or hover over the chart to inspect measurements. Mixed-unit charts show each series relative to its own peak.

## Settings, reports, and cleanup

Edit targets and timeouts in **Settings**, or restore detected targets after changing networks. You can also change the theme, rearrange dashboard panels, and use **Ctrl + K** to find a tool.

Use **Export TXT**, **Export JSON**, or **Print / save PDF** from the dashboard. Redaction is enabled by default for dashboard exports. Check the preview or output before sharing, especially if you turn redaction off. Save a named baseline in **Run history** when you want to compare it later.

**Clear results** clears session measurements and stops active measurements. Saved runs, trend history, preferences, audit records, and files you exported remain available. Use **Trends → Erase trends & route baselines** to clear those aggregates. For local files and retention, see [Privacy and local data](PRIVACY.md).

To remove the portable app, close the desktop window or browser tab, stop any tray widget, and remove the extracted application folder. Local data is stored separately. Back it up before removing it.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Desktop window fails to open | Extract the ZIP first. Check that both EXEs are in the same folder and WebView2 is available. Try the browser launcher |
| Browser says the local service disconnected | Close the old dashboard tab and relaunch **SignalDiagnostics.exe** |
| Tests time out through a VPN or work network | Review which endpoints and protocols are permitted. Try one authorized target from its test page |
| Upload or a Bufferbloat grade is missing | In Speed, check that the upload URL accepts POST requests. In Bufferbloat, review each direction's sample counts and errors |
| Monitoring omitted part of an outage | Monitoring runs while Signal is open and relies on periodic observations. Windows sleep and browser throttling can cause gaps |
| Bandwidth counters are blank | Windows may deny the counters or require elevation. IPv6, UDP, and short-lived sockets are outside that view |

When asking for support, include the version from **About**, the Windows version, the affected test, and a redacted report or the exact error. Avoid including internal addresses, device names, or raw logs unless you intend to share them.
