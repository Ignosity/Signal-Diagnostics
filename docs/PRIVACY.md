# Privacy and local data

Signal runs its dashboard through a local HTTP service bound to `127.0.0.1`. Both the desktop window and browser mode use this service. The bundled interface, local files, and offline calculations are available without a cloud account. Tests that use external endpoints require a network connection.

## When Signal contacts external services

- Starting a regional survey uses a public lookup for approximate location, then sends bounded latency checks to catalog endpoints. Start or stop the survey in **Game Ping**.
- Automatic Speed server selection uses a public benchmark directory and tests candidate endpoints. Speed and Bufferbloat transfer generated data or download test files. Custom tests target the hosts and URLs you select.
- System DNS uses the resolver configured in Windows. The DNS comparison sends the benchmark domain to the listed resolvers. Editing the domain clears that list. Add resolver IPs only if you want those services to receive the new domain. **Website check** sends requests to the site you choose.
- Network health can run gateway and external connectivity checks periodically if you enable monitoring. The separate public-IP change option uses the benchmark directory. It compares the observed address in memory and records the change event.
- Selecting the developer’s GitHub link opens GitHub in your browser.

External services can observe the public source IP and the connection or query information needed for their request. Network administrators and intermediate services may also observe or log this traffic according to their own policies.

## What stays on this computer

The app-window edition uses an installed browser and stores its dedicated browser profile in the `app-window-profile` subfolder. The browser can make its own requests under its configuration and policies. Close the app window before removing this profile.

The default Windows data folder is `%LOCALAPPDATA%\NetworkDiagnostic`.

| File | What it contains |
| --- | --- |
| `diagnostic-state.sqlite` | Authorized-use acceptance, display and sidebar preferences, clear confirmation settings, and a local audit of the latest 10,000 diagnostic actions and targets |
| `run-history.sqlite` | Named snapshots you save for later comparison |
| `link-events.sqlite` | Adapter observations, highest observed link speed per adapter, and up to 250 link or outage events |
| `trends.sqlite` | Hourly numeric aggregates for up to 90 days and hashed route comparison baselines |
| `diagnostics.log` and rotated backups | Check names, targets and outcome codes that can include network identifiers |

Current results are also held in the running interface. The optional Windows tray helper keeps a temporary status snapshot while it runs. Exported reports are written to a location you choose or your browser’s download folder.

## Control what you keep or share

**Clear results** clears the session. **Trends → Erase trends & route baselines** clears numeric aggregates and route baselines. Neither removes exported files. To remove saved local state, close Signal, keep a backup if needed, and remove the data folder separately.

Review every report before sharing. Dashboard redaction defaults to on and keeps summaries while omitting detailed targets and raw output. Full reports and raw logs can include IP addresses, device and network names, or other information about your network.
