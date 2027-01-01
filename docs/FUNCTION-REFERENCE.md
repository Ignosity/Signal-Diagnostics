# Signal Diagnostics function reference

Use browser or editor search to find a symbol. Each entry links to the file that owns it and includes the signature, return behavior, or side effects from its inline documentation. Start with the [codebase walkthrough](CODEBASE.md) for data flow.

The index includes named production Python, React and Rust functions, local helpers, and Python test fixtures. Inline React event callbacks are explained by the component or hook that owns them. The generated bundle and dependency code are outside the index.

Regenerate this file after changing function documentation or signatures with `python scripts/update_function_reference.py`. Run it with `--check` to verify coverage and freshness.

## Python application

### [diagnostics.py](../diagnostics.py)

- [`class Result`](../diagnostics.py#L36) — One diagnostic outcome with a display message and check-specific details. Status is PASS, FAIL or INCONCLUSIVE. The target is a label suitable for reporting.
- [`class Report`](../diagnostics.py#L49) — Group diagnostic results with UTC start and end timestamps.
- [`class Options`](../diagnostics.py#L57) — Select checks by supplying targets and configure their shared timeout. An empty target skips that check. interfaces selects the local adapter inventory.
- [`Options.validate(self)`](../diagnostics.py#L74) — Validate requested targets, ports, resolver addresses, and timeout. Raises ValueError for unsupported values before a diagnostic runs.
- [`setup_logging(log_file=None)`](../diagnostics.py#L102) — Configure the rotating diagnostics logger and return its resolved log path. Uses the chosen path or the user's local NetworkDiagnostic directory.
- [`normalize_host(host)`](../diagnostics.py#L121) — Return a validated IP literal or IDNA hostname for one target. Raises ValueError for input that cannot be passed to a resolver or diagnostic.
- [`parse_url(url)`](../diagnostics.py#L144) — Return scheme, normalized host, port and request path for an HTTP(S) URL. Defaults a missing scheme to HTTPS and rejects credentials, whitespace and invalid ports. The returned request path includes the query string when present.
- [`endpoint(host, port)`](../diagnostics.py#L169) — Format a host and port for display, surrounding IPv6 literals with brackets.
- [`public_url(url)`](../diagnostics.py#L174) — Return the normalized URL origin, omitting path and query from audit labels.
- [`remaining(deadline)`](../diagnostics.py#L180) — Return seconds until a monotonic deadline or raise TimeoutError if it elapsed.
- [`windows_preferred_interfaces()`](../diagnostics.py#L188) — Return Windows interface indexes ordered by route preference for external destinations. Uses routing lookups through Windows IP Helper without sending test packets.
- [`get_network_interfaces(timeout=15, prefer_default_route=False)`](../diagnostics.py#L209) — Read adapter addresses, link state and related settings from the OS. Windows uses PowerShell. When requested, route preference orders its adapters. The non-Windows development path uses psutil when installed.
- [`get_local_addresses(interfaces=None)`](../diagnostics.py#L279) — Return deduplicated addresses from supplied rows or a fresh adapter inventory.
- [`inspect_interfaces(timeout)`](../diagnostics.py#L286) — Build the Interfaces result from adapter names, states and local addresses.
- [`dns_question(domain, record_type)`](../diagnostics.py#L295) — Encode one domain and numeric record type as an IN-class DNS question.
- [`dns_name(packet, start)`](../diagnostics.py#L308) — Decode a wire-format DNS name and return its bytes and next input offset. Resolves compression pointers and rejects invalid offsets, loops and truncated names.
- [`dns_header(packet, query)`](../diagnostics.py#L336) — Validate the DNS reply and return flags, answer count, query owner bytes and answer offset.
- [`dns_answers(packet, query, record_type)`](../diagnostics.py#L348) — Parse matching address answers and return an outcome label with the addresses.
- [`receive_exact(connection, size, deadline)`](../diagnostics.py#L384) — Read exactly size bytes from a TCP socket before a monotonic deadline. Raises OSError when the peer closes early or TimeoutError when the budget expires.
- [`query_resolver(domain, address, record_type, timeout)`](../diagnostics.py#L399) — Time one A or AAAA question sent to an explicit resolver IP on port 53. Falls back to TCP after a truncated UDP reply. Returns timing, addresses, transport and outcome.
- [`resolve_dns(domain, dns_servers=(), timeout=15)`](../diagnostics.py#L437) — Compare the system lookup with A and AAAA queries to the supplied resolver IPs. Collects worker results within the shared timeout and ranks usable resolver answers. Returns a DNS Result with separate system and comparison rows.
- [`resolve_dns.system_lookup()`](../diagnostics.py#L446) — Resolve the captured domain via the OS and enqueue its outcome and elapsed milliseconds.
- [`resolve_dns.compare(address)`](../diagnostics.py#L462) — Query one resolver for both address families and enqueue the mean successful latency.
- [`jitter(samples)`](../diagnostics.py#L507) — Return the mean absolute difference between successive round trips in milliseconds. Returns None when fewer than two timings are available.
- [`ping_host(host, timeout=15, count=PING_COUNT)`](../diagnostics.py#L516) — Send a bounded ICMP echo sequence and parse packet counts and RTTs. Uses the platform ping command. A missing valid timed reply is inconclusive.
- [`connect_to(host, port, deadline, timings=None)`](../diagnostics.py#L572) — Open and return a TCP socket before the supplied monotonic deadline. Divides the remaining time across candidate addresses and closes failed sockets. The caller owns the returned socket. Optional timings receive successful connect durations.
- [`test_tcp_connection(host, port, timeout=15)`](../diagnostics.py#L596) — Time one TCP connection, close it, and return a Result. host is a name or IP literal, port is a TCP port number, and timeout is in seconds. On success, details holds the peer IP and elapsed_ms. A timeout is inconclusive. Other socket failures produce a failed result.
- [`class DiagnosticHTTPConnection`](../diagnostics.py#L618) — HTTP connection that applies a monotonic deadline and records verified TLS metadata.
- [`DiagnosticHTTPConnection.__init__(self, scheme, host, port, deadline)`](../diagnostics.py#L620) — Initialize the HTTP client with the remaining deadline and scheme-specific default port.
- [`DiagnosticHTTPConnection.connect(self)`](../diagnostics.py#L628) — Open the TCP connection and wrap it with verified TLS for HTTPS. Records peer certificate details, cipher, protocol and TLS handshake timing.
- [`beacon_latency(code)`](../diagnostics.py#L652) — Measure up to three UDP echoes from a catalog GameLift beacon. The beacon code must be allowlisted. Only exact echoed tokens contribute timings.
- [`regional_latency(region, tcp_times=None)`](../diagnostics.py#L692) — Collect timed HTTPS HEAD replies for one catalog region after a warmup request. If tcp_times is supplied, append TCP connect timings for the same probe.
- [`_catalog(filename)`](../diagnostics.py#L728) — Load a JSON endpoint catalog from the bundled web assets.
- [`_map_web(entry)`](../diagnostics.py#L741) — Turn one catalog web endpoint into separate HTTPS and TCP result rows.
- [`_map_icmp(city)`](../diagnostics.py#L752) — Adapt a catalog Epic ICMP result into a regional row with median and jitter.
- [`map_latency(city)`](../diagnostics.py#L762) — Run the available catalog probes for one city and retain results by method. Chooses UDP, ICMP, TCP then HTTPS for the primary measurement when each is available.
- [`test_https_connection(url, timeout=15)`](../diagnostics.py#L797) — Check one HTTP or HTTPS target and return response status, timing and TLS details. Uses HEAD with a bounded GET fallback when HEAD is unsupported. Does not follow redirects.
- [`measure_download(url, timeout, byte_limit, *, timing=None)`](../diagnostics.py#L834) — Read a bounded HTTP response and estimate Mbps from received payload and elapsed time. Can append start, end and byte count to timing for aggregate calculations.
- [`measure_parallel_download(url, timeout, byte_limit, windows_out=None)`](../diagnostics.py#L921) — Split the byte budget across four download streams and measure aggregate Mbps. Uses the shared transfer window. Optionally copies individual active intervals to windows_out.
- [`measure_speed(url, timeout=15, byte_limit=DOWNLOAD_LIMIT, upload_url='', parallel_download=False, *, windows=None)`](../diagnostics.py#L956) — Measure download and optionally bracket a measured upload with reference POSTs. Returns direction-specific results alongside the Speed status. Variable upload response timing can prevent a reliable estimate.
- [`run_diagnostics(options, on_result=None, *, quick=False)`](../diagnostics.py#L1017) — Validate Options, execute selected checks, and return a timestamped Report. options is an Options instance. The optional on_result callback receives a Result as each selected check completes. quick uses a smaller sample budget where supported. Each check reports its own outcome and details. The returned Report preserves check order for CLI and export consumers.
- [`run_diagnostics.execute(name, target, check, args, result_queue)`](../diagnostics.py#L1043) — Call one check and enqueue a Result even when the check fails.
- [`format_result(result)`](../diagnostics.py#L1071) — Render one outcome and relevant details as a human-readable terminal report section.
- [`format_ms(value)`](../diagnostics.py#L1125) — Render a timing in milliseconds or mark the measurement as unavailable.
- [`summarize(report)`](../diagnostics.py#L1130) — Count the report's results by diagnostic status.
- [`format_summary(report)`](../diagnostics.py#L1136) — Render counts for successful, failed and inconclusive checks.
- [`format_results(report)`](../diagnostics.py#L1145) — Render the complete terminal report with details and an outcome summary.
- [`export_report(report, filename)`](../diagnostics.py#L1152) — Write the report to a TXT or JSON file and return the output path.

### [local_tools.py](../local_tools.py)

- [`engineering_check(data)`](../local_tools.py#L12) — Dispatch auxiliary engineering actions by name and return diagnostic text or JSON. These compatibility workflows are outside the shipped React navigation.
- [`wifi_snapshot()`](../local_tools.py#L158) — Read current wireless association information using netsh on Windows or iw on Linux.
- [`wifi_snapshot.iw(*args)`](../local_tools.py#L162) — Run iw with a short timeout and return its standard output for the wireless snapshot.
- [`wake(mac, destination)`](../local_tools.py#L176) — Send one Wake-on-LAN magic packet for a validated MAC address to an IPv4 destination.
- [`windows_tool(name, args, timeout=10)`](../local_tools.py#L188) — Run the named Windows system utility with a timeout and return its decoded output.
- [`connections()`](../local_tools.py#L198) — Return Windows TCP socket ownership and direction rows through the IP Helper adapter.
- [`subnet(value)`](../local_tools.py#L204) — Calculate IPv4 or IPv6 network, mask, host bounds and count from a CIDR value.
- [`trace(host)`](../local_tools.py#L219) — Run a bounded Windows traceroute and return parsed hops alongside the raw output.

### [network_defaults.py](../network_defaults.py)

- [`class NetworkProfile`](../network_defaults.py#L18) — Report the selected adapter and resolved defaults for a new diagnostic session.
- [`usable_ips(values, *, allow_loopback=False)`](../network_defaults.py#L31) — Normalize and deduplicate usable IP addresses while preserving input order. Discards malformed, unspecified and multicast values. Loopback is opt-in.
- [`detect_network()`](../network_defaults.py#L48) — Read the OS adapter configuration and construct a NetworkProfile. Returns a fallback profile flagged detection_failed when inspection fails.
- [`profile_from_interfaces(interfaces, *, detection_failed=False)`](../network_defaults.py#L61) — Select a connected, preferably routed adapter and derive suggested test targets. Accepts existing adapter rows so this logic can be tested without querying Windows.

### [network_diagnostic.py](../network_diagnostic.py)

- [`parse_servers(value)`](../network_diagnostic.py#L18) — Split an interactive resolver entry into a tuple of IP strings for validation.
- [`port_number(value)`](../network_diagnostic.py#L23) — Convert a supplied TCP port to an integer or return None for an empty field.
- [`prompt_options(timeout, show_interfaces)`](../network_diagnostic.py#L33) — Read selected diagnostic targets from terminal prompts and build Options.
- [`terminal(argv)`](../network_diagnostic.py#L47) — Parse CLI arguments, check authorized-use state, then format or export a report. Returns the documented process status and handles interruption or user input errors.
- [`desktop(*, app_window=False)`](../network_diagnostic.py#L106) — Start the local dashboard in a regular browser or a dedicated app window.
- [`main()`](../network_diagnostic.py#L113) — Choose the desktop, sidecar, or terminal entry point from the process arguments.

### [react_dashboard.py](../react_dashboard.py)

- [`class LocalServer`](../react_dashboard.py#L34) — Limit concurrent connections, including idle reads and OS snapshot requests.
- [`LocalServer.__init__(self, address, handler)`](../react_dashboard.py#L36) — Allocate connection slots before opening the loopback listener.
- [`LocalServer.process_request(self, request, client_address)`](../react_dashboard.py#L41) — Reserve capacity before starting a request thread.
- [`LocalServer.process_request_thread(self, request, client_address)`](../react_dashboard.py#L52) — Return the connection slot when the request thread exits.
- [`class Handler`](../react_dashboard.py#L60) — Serve the bundled interface and diagnostic API on the loopback HTTP server.
- [`Handler.log_message(self, *_)`](../react_dashboard.py#L64) — Suppress the default HTTP access log used by BaseHTTPRequestHandler.
- [`Handler.reply(self, value, code=200, mime='application/json')`](../react_dashboard.py#L68) — Write a JSON or byte body with status, content type and local security headers.
- [`Handler.allowed(self)`](../react_dashboard.py#L83) — Return whether the request has the expected loopback Host and same Origin.
- [`Handler.do_GET(self)`](../react_dashboard.py#L93) — Dispatch GET requests through shared HTTP error handling.
- [`Handler.do_POST(self)`](../react_dashboard.py#L97) — Dispatch POST requests through shared HTTP error handling.
- [`Handler.dispatch(self, action)`](../react_dashboard.py#L101) — Run a verb handler and translate expected OS, driver and timeout errors to HTTP responses. Ignores client disconnects and logs unexpected exceptions.
- [`Handler.get(self)`](../react_dashboard.py#L125) — Serve static assets, local profile and preference reads, saved records, and OS snapshots. Unknown paths return an error rather than exposing filesystem paths.
- [`Handler.post(self)`](../react_dashboard.py#L181) — Validate requests, handle state changes, and reserve a bounded slot for diagnostic actions. The publisher link route opens only a predefined URL. Active checks pass through policy.
- [`Handler.execute_test(self, data)`](../react_dashboard.py#L249) — Dispatch one validated active action or construct typed Options for a core sample. Prevents overlapping samples of a core check and records eligible trend data.
- [`desktop(handshake=None, *, app_window=False)`](../react_dashboard.py#L318) — Start a loopback-only threaded server with local stores and shared resources. Writes the sidecar port or opens the dashboard in either browser presentation mode. Closes the tray helper when the idle loop exits and returns 0.

### [tcp_inventory.py](../tcp_inventory.py)

- [`structure(fields)`](../tcp_inventory.py#L19) — Create a ctypes Structure class for a Windows table row layout.
- [`class structure.Row`](../tcp_inventory.py#L21) — Represent a native Windows row using the supplied ctypes fields.
- [`read_table(api, family, with_module)`](../tcp_inventory.py#L27) — Read a Windows extended TCP table, resizing its buffer if the socket table grows. Returns copied rows using the selected address family and owner detail level.
- [`process_name(pid)`](../tcp_inventory.py#L50) — Look up the executable basename for a PID through a limited Windows process handle.
- [`windows_connections()`](../tcp_inventory.py#L67) — Read IPv4 and IPv6 TCP connections and report endpoints, owners and direction. Direction comes from available SYN state or Windows statistics, with an unavailable fallback.
- [`windows_connections.endpoint(side)`](../tcp_inventory.py#L99) — Format the row's local or remote endpoint, preserving IPv6 scope when present.
- [`bandwidth_sample()`](../tcp_inventory.py#L123) — Compare Windows byte counters for established external IPv4 TCP connections. Aggregates measured payload rates by PID using counters already enabled by Windows.
- [`bandwidth_sample.snapshot()`](../tcp_inventory.py#L133) — Read established IPv4 rows keyed by process, endpoints and creation time. Excludes loopback and creates native entries for counter calls.
- [`bandwidth_sample.read(row)`](../tcp_inventory.py#L142) — Read the selected row's receive and send counters and its enabled state. Return a byte-count pair if enabled and readable, or None otherwise.

### [python_core/app_window.py](../python_core/app_window.py)

- [`installed_browsers()`](../python_core/app_window.py#L15) — Yield supported executables from the standard Windows installation folders.
- [`open_app_window(url, profile_dir)`](../python_core/app_window.py#L28) — Open a local app window using its own profile, or report that launch was unavailable.

### [python_core/dns_records.py](../python_core/dns_records.py)

- [`records(data)`](../python_core/dns_records.py#L15) — Send one selected DNS record query using UDP, TCP, DoH or DoT. Returns parsed owners, values, TTLs, latency and resolver flags. The AD flag reports resolver state.

### [python_core/health.py](../python_core/health.py)

- [`measure(profile, gateway)`](../python_core/health.py#L15) — Measure an authorized gateway and the fixed external TCP targets in parallel. Rejects stale gateway input. Returns a gateway RTT and peer timings, or empty values without a routed adapter.
- [`class Health`](../python_core/health.py#L36) — Store Windows link observations and track possible external outage and recovery transitions.
- [`Health.__init__(self, directory)`](../python_core/health.py#L38) — Initialize link and event tables and start a new session's in-memory monitoring state.
- [`Health.public_change(self)`](../python_core/health.py#L54) — Compare public IP observations, throttling directory lookups to five minutes. Retains the address in memory and returns True only for a detected change.
- [`Health.observe(self, profile, measurements=None, watch_ip=False)`](../python_core/health.py#L76) — Record link or connectivity changes, then return current readings and recent events. A lock serializes observations. Measurements are optional for read-only adapter snapshots.
- [`Health.observe.log(message)`](../python_core/health.py#L83) — Add one timestamped transition description using the active observation transaction.

### [python_core/history.py](../python_core/history.py)

- [`class History`](../python_core/history.py#L10) — Store user-named diagnostic snapshots in SQLite.
- [`History.__init__(self, directory)`](../python_core/history.py#L12) — Create the named-run table under the supplied local data directory.
- [`History.save(self, data)`](../python_core/history.py#L18) — Validate a run name and report, store the JSON snapshot, and return its row ID. Refuses oversized reports before writing to SQLite.
- [`History.list(self)`](../python_core/history.py#L33) — List saved run IDs, names and timestamps newest first without opening their report bodies.
- [`History.get(self, ident)`](../python_core/history.py#L38) — Load a saved report by integer ID or raise ValueError if it is unavailable.

### [python_core/nearby.py](../python_core/nearby.py)

- [`fetch(host, port, path, limit, budget)`](../python_core/nearby.py#L14) — Fetch a bounded HTTPS directory response and return its bytes. Requires HTTP 200 and rejects bodies beyond limit.
- [`select_server()`](../python_core/nearby.py#L44) — Find candidate benchmark servers near the detected location and time their HTTPS endpoints. Returns the fastest eligible result with download and upload URLs or raises if none respond.
- [`select_server.distance(entry)`](../python_core/nearby.py#L56) — Estimate candidate distance from the user's public-IP location for test ordering.

### [python_core/policy.py](../python_core/policy.py)

- [`now()`](../python_core/policy.py#L21) — Return the current UTC timestamp in ISO 8601 format.
- [`class Policy`](../python_core/policy.py#L26) — Manage local acceptance, display preferences, audit entries and request slots.
- [`Policy.__init__(self, directory)`](../python_core/policy.py#L28) — Open or initialize the local settings database and create diagnostic semaphores.
- [`Policy.state(self)`](../python_core/policy.py#L39) — Read the current notice acceptance and UI preferences used by the dashboard.
- [`Policy.accept(self, version)`](../python_core/policy.py#L51) — Record acceptance once for the current notice version and return the new state.
- [`Policy.display(self, body=None)`](../python_core/policy.py#L59) — Read display preferences or validate and persist the supplied preference object.
- [`Policy.set_skip_clear(self, enabled)`](../python_core/policy.py#L74) — Persist whether the user skips the clear-results confirmation and return the new state.
- [`Policy.set_sidebar_group(self, group, collapsed)`](../python_core/policy.py#L82) — Save the collapsed state of a known sidebar group.
- [`Policy.check(self, path, body)`](../python_core/policy.py#L89) — Verify notice acceptance and build a minimal audit target for an active request. Rejects invalid actions, then adds a UTC audit row with the validated scope.

### [python_core/trends.py](../python_core/trends.py)

- [`grade(delta)`](../python_core/trends.py#L23) — Map the added median TCP latency in milliseconds to an A+ through F grade.
- [`loaded_summary(idle, probes, windows)`](../python_core/trends.py#L28) — Compare idle timings with probes whose entire duration overlaps a load interval. Requires at least three idle and two loaded samples per direction to calculate its delta. The overall grade uses the worse increase once both directions can be graded.
- [`upload_chunk(url, payload, deadline)`](../python_core/trends.py#L51) — POST generated bytes over one bounded HTTP connection and return timing and payload size. The elapsed interval ends at the accepted HTTP response. The function raises on failed uploads.
- [`run_load_phase(url, direction, timeout)`](../python_core/trends.py#L70) — Measure a baseline and simultaneous bounded transfers for one direction. Probes the selected host while workers run. Returns load timings, grade, bytes, rate and errors.
- [`run_load_phase.probe()`](../python_core/trends.py#L78) — Time a bare TCP handshake to the selected socket address, returning None on failure.
- [`run_load_phase.transfer()`](../python_core/trends.py#L102) — Run one worker's share of the transfer budget and report active intervals and counts.
- [`load_test(opts)`](../python_core/trends.py#L157) — Run download and upload load phases separately and combine them in a Speed Result. Preserves phase errors and reports an overall grade only when both directions can be graded.
- [`class Trends`](../python_core/trends.py#L181) — Persist hourly diagnostic aggregates and prior route fingerprints in SQLite.
- [`Trends.__init__(self, directory)`](../python_core/trends.py#L183) — Create the numeric samples and route baseline tables if they do not exist.
- [`Trends.region(self, city, result)`](../python_core/trends.py#L193) — Record one regional median under a city and protocol series key when available.
- [`Trends.record(self, result)`](../python_core/trends.py#L198) — Extract eligible numeric metrics from a core Result and pass them to store.
- [`Trends.store(self, data)`](../python_core/trends.py#L209) — Update the current UTC hour's count, sum, minimum and maximum by metric. Prunes old aggregates and route baselines during writes.
- [`Trends.route(self, host, hops)`](../python_core/trends.py#L225) — Return changed hop positions compared with the previous observation for a target. Hashes targets and responding addresses before persistence and ignores missing replies.
- [`Trends.read(self)`](../python_core/trends.py#L241) — Return retained hourly metrics with mean, min, max and sample count for charts.
- [`Trends.clear(self)`](../python_core/trends.py#L247) — Delete hourly measurement aggregates and route baselines in one transaction.

### [python_core/widget.py](../python_core/widget.py)

- [`class DesktopWidget`](../python_core/widget.py#L11) — Manage the optional Windows Forms tray and floating overlay process.
- [`DesktopWidget.__init__(self)`](../python_core/widget.py#L13) — Initialize the reentrant lock and empty helper process and directory state.
- [`DesktopWidget.close(self)`](../python_core/widget.py#L18) — Stop the helper when present and dispose of its temporary state directory.
- [`DesktopWidget.update(self, data)`](../python_core/widget.py#L33) — Start, refresh, or stop the widget for a requested settings snapshot. When enabled, atomically publishes display data and waits for the helper to signal startup.

### [adapters/windows/radio.py](../adapters/windows/radio.py)

- [`parse_bssids(text)`](../adapters/windows/radio.py#L5) — Extract SSID, BSSID and associated measurements from Windows WLAN scan text. Returns one dictionary per observed access point when Windows supplies the relevant fields.

### [scripts/update_distribution_notices.py](../scripts/update_distribution_notices.py)

- [`cargo_output(*args)`](../scripts/update_distribution_notices.py#L26) — Run a read-only Cargo inspection against the locked Windows dependencies.
- [`windows_dependencies()`](../scripts/update_distribution_notices.py#L35) — Return exact normal and macro packages, along with the target runtime graph.
- [`notice_files(package)`](../scripts/update_distribution_notices.py#L58) — Locate the package's license and notice files, including pinned upstream fallbacks.
- [`copy_mpl_sources(packages, output)`](../scripts/update_distribution_notices.py#L73) — Copy exact, checksum-verified crate source archives for the MPL entries.
- [`render(packages, runtime)`](../scripts/update_distribution_notices.py#L96) — Render a dependency inventory followed by deduplicated upstream notice text.
- [`main()`](../scripts/update_distribution_notices.py#L152) — Update the consolidated notices and stage Rust source archives and compiler notices.

### [scripts/update_function_reference.py](../scripts/update_function_reference.py)

- [`class Entry`](../scripts/update_function_reference.py#L23) — One documented symbol, including its signature and source location.
- [`python_entries(path)`](../scripts/update_function_reference.py#L31) — Yield Python classes and functions, including methods and nested helpers.
- [`python_entries.visit(node, prefix='')`](../scripts/update_function_reference.py#L35) — Track class and function names recursively for qualified index entries.
- [`js_parameters(text)`](../scripts/update_function_reference.py#L59) — Extract one parameter list from a named declaration or compact arrow helper.
- [`js_entries(path)`](../scripts/update_function_reference.py#L74) — Match documented named functions, local arrows, and returned control methods.
- [`rust_entries(path)`](../scripts/update_function_reference.py#L102) — Pair Rust item signatures with their adjacent rustdoc comments.
- [`render()`](../scripts/update_function_reference.py#L120) — Build a stable Markdown index from checked-in source, excluding generated code.
- [`main()`](../scripts/update_function_reference.py#L164) — Generate the index or exit with an error if the checked-in copy is stale.

## React and JavaScript

### [web/about.jsx](../web/about.jsx)

- [`LegalDocument({title, path})`](../web/about.jsx#L7) — Lazily display a bundled legal text document inside an expandable section.
- [`load(event)`](../web/about.jsx#L11) — Fetch the local text when a section is opened for the first time, displaying a fallback on failure.
- [`About({notice, appWindow})`](../web/about.jsx#L29) — Show version, publisher, open-source license, links and authorized-use text.
- [`openProjectLink(event, link)`](../web/about.jsx#L34) — Let normal browser links navigate directly. Ask the local backend to open an allowlisted link from an app window.
- [`copyVersion()`](../web/about.jsx#L45) — Copy the product, version, publisher and runtime to the clipboard or show a manual-copy fallback.

### [web/advanced.jsx](../web/advanced.jsx)

- [`avg(a)`](../web/advanced.jsx#L6) — Return the mean of an array or null when no measurement exists.
- [`show(v,unit=' ms')`](../web/advanced.jsx#L8) — Format a finite metric with its display unit or show an em dash for unavailable data.
- [`summary(rows)`](../web/advanced.jsx#L13) — Summarize ICMP rows into latency percentiles, jitter and observed loss. Uses nearest-rank percentiles and excludes rows with unknown send outcomes from the loss denominator.
- [`percentile(p)`](../web/advanced.jsx#L17) — Return a nearest-rank value from the sorted timed samples.
- [`Stats({values})`](../web/advanced.jsx#L24) — Render named measurement values as a compact set of cards.
- [`useStability(record)`](../web/advanced.jsx#L28) — Own a single-target ICMP series with bounded active duration and start, pause, stop, and reset controls.
- [`stop(save=true)`](../web/advanced.jsx#L32) — Abort an active stability run and optionally keep its measured samples in the report.
- [`start(target,seconds)`](../web/advanced.jsx#L38) — Sample one authorized ICMP target for the requested active seconds and record the result. Paused time does not consume the requested duration.
- [`reset()`](../web/advanced.jsx#L61) — Abort sampling and discard the transient stability report and error.
- [`pause()`](../web/advanced.jsx#L63) — Toggle scheduling of new ICMP samples without resetting the active run.
- [`Stability({test,defaultHost,enabled,restart})`](../web/advanced.jsx#L67) — Render endpoint and duration controls, summary statistics and the stability chart.
- [`LoadPanel({resolve,enabled,record,onBytes,restart,previous})`](../web/advanced.jsx#L83) — Present Bufferbloat endpoints for review and display available results for each phase.
- [`act()`](../web/advanced.jsx#L88) — Resolve the upload and download endpoints or submit the reviewed load test and record its result.
- [`Trends()`](../web/advanced.jsx#L116) — Compare stored hourly metrics across the selected period and show recurring slowdown evidence.
- [`refresh()`](../web/advanced.jsx#L119) — Read local trend rows from the API and update the chart or error message.

### [web/bandwidth.jsx](../web/bandwidth.jsx)

- [`Bandwidth({enabled})`](../web/bandwidth.jsx#L4) — Show opt-in Windows IPv4 TCP bandwidth sampling, measured coverage and permission errors.
- [`tick()`](../web/bandwidth.jsx#L10) — Request one counter sample, display it, and schedule the next sample while monitoring remains active.

### [web/chart.jsx](../web/chart.jsx)

- [`reduced(points, limit)`](../web/chart.jsx#L12) — Limit SVG samples in a long series by retaining real extrema and the first and last measurements.
- [`roundedCeiling(value)`](../web/chart.jsx#L29) — Return a readable positive axis ceiling for the largest actual value.
- [`makeChart(series, type, zoom, position, rolling, mini, {width,height})`](../web/chart.jsx#L41) — Convert time-ordered series into visible SVG marks, axes, and inspectable measurements. Viewport width and height are pixels. Bars keep one real peak per time bucket and series. Mixed units use per-series peaks while comparable series share one ceiling.
- [`bucket(at)`](../web/chart.jsx#L60) — Map a measurement timestamp to a nearby bar bucket relative to the left edge of the window.
- [`x(at)`](../web/chart.jsx#L62) — Convert a measurement timestamp to a horizontal plot position.
- [`y(value)`](../web/chart.jsx#L75) — Convert a series value to a vertical plot position using the active ceiling.
- [`groupX(bin)`](../web/chart.jsx#L84) — Return the horizontal center of a grouped bar bucket, leaving room at the edges.
- [`Plot({chart, type, clipId, track, mini})`](../web/chart.jsx#L105) — Draw stable chart marks in a clipped SVG layer that can translate during live scrolling.
- [`Graph({series, type='Line', mini=false, live=false})`](../web/chart.jsx#L123) — Render a responsive static or live chart with line, area, or grouped bar presentation. Uses one pointer target to inspect real measurements and keyboard controls for accessible selection.
- [`inspect(event)`](../web/chart.jsx#L164) — Select the closest plotted sample to a pointer location in SVG coordinates.
- [`navigate(event)`](../web/chart.jsx#L179) — Move through plotted samples with the arrow keys or jump to an endpoint with Home or End.

### [web/display.jsx](../web/display.jsx)

- [`useDisplay()`](../web/display.jsx#L6) — Read and persist display preferences and expose controls for switching panel positions.
- [`change(values)`](../web/display.jsx#L16) — Apply preference changes to the current UI and persist the resulting settings through the backend.
- [`swap(from,to)`](../web/display.jsx#L21) — Exchange two known dashboard panel names and save their new order.
- [`Display({display})`](../web/display.jsx#L28) — Render controls for theme, density, redaction and dashboard panel order.
- [`Palette({nav})`](../web/display.jsx#L38) — Show keyboard-driven navigation with a search field and matching pages.
- [`go(name)`](../web/display.jsx#L42) — Navigate to the selected page and close the command palette.
- [`key(e)`](../web/display.jsx#L45) — Handle Ctrl or Command plus K unless another dialog is open.

### [web/gameping.jsx](../web/gameping.jsx)

- [`ms(value)`](../web/gameping.jsx#L21) — Format a finite game latency in milliseconds or show an unavailable marker.
- [`pause(signal)`](../web/gameping.jsx#L24) — Wait between direct ICMP samples or resolve early when the run is aborted.
- [`done()`](../web/gameping.jsx#L27) — Clear the pacing timer and remove its abort listener before resolving the wait.
- [`GamePing({policy,record,origin,locating,restart})`](../web/gameping.jsx#L34) — Render the direct ICMP workflow using game presets or a user-supplied host.
- [`select(name)`](../web/gameping.jsx#L40) — Change the selected game and reset direct probe input, results and sort state.
- [`run(targets,kind)`](../web/gameping.jsx#L42) — Measure direct ICMP latency for the specified targets and record the completed rows.

### [web/guidance.jsx](../web/guidance.jsx)

- [`targetOptions(value, profile)`](../web/guidance.jsx#L14) — Normalize a website URL and form the explicit gateway, DNS, TCP and web options for a guided check.
- [`checks(url,profile,watch,signal,step)`](../web/guidance.jsx#L25) — Run the corresponding guided checks and return each result keyed by display name. Monitoring uses a smaller subset than a one-off check. Aborted requests stop the sequence.
- [`context(profile)`](../web/guidance.jsx#L40) — Capture network context relevant to a guided report.
- [`time(t)`](../web/guidance.jsx#L45) — Format an ISO date for the user's local timezone and locale.
- [`measure(row)`](../web/guidance.jsx#L47) — Extract the available primary timing from a result for comparisons.
- [`download(data)`](../web/guidance.jsx#L52) — Download a JSON report in the browser and release the temporary object URL.
- [`comparison(report)`](../web/guidance.jsx#L57) — Flatten a guided or dashboard report into comparable metric rows.
- [`shareable(report)`](../web/guidance.jsx#L62) — Build a redacted export from outcomes, numeric measurements and a reduced event timeline.
- [`ShareReport({report})`](../web/guidance.jsx#L67) — Preview and export a report, with the redacted option selected by default.
- [`Guided({profile,policy,record,restart})`](../web/guidance.jsx#L75) — Run or monitor website diagnostics and render the captured findings and timeline.
- [`run()`](../web/guidance.jsx#L81) — Execute the guided workflow, record status transitions, and repeat while monitoring stays enabled.
- [`stop()`](../web/guidance.jsx#L102) — Wake the monitoring delay early by clearing its timer and removing the abort listener.
- [`RunHistory({report})`](../web/guidance.jsx#L121) — List, save, and compare named reports using the local history API.
- [`refresh()`](../web/guidance.jsx#L124) — Refresh the list of stored run summaries.
- [`load(id,set)`](../web/guidance.jsx#L127) — Load a report by ID into the chosen comparison slot or clear the slot if no ID is selected.
- [`save()`](../web/guidance.jsx#L129) — Write the current report as a named baseline and refresh the list.

### [web/health.jsx](../web/health.jsx)

- [`ms(n)`](../web/health.jsx#L5) — Render a latency in milliseconds or label the absence of a reply.
- [`stamp(t)`](../web/health.jsx#L7) — Format a saved timestamp using the user's local date and time settings.
- [`assess(link,results)`](../web/health.jsx#L10) — Turn network observations and current checks into evidence-backed findings and a simple pass score.
- [`add(title,reason,action)`](../web/health.jsx#L13) — Append a diagnostic finding with its evidence and suggested next action.
- [`useHealth(profile)`](../web/health.jsx#L45) — Coordinate on-demand or periodic reachability and ethernet observations while the app stays open.
- [`stop()`](../web/health.jsx#L50) — Cancel browser waiting and disable further health sampling.
- [`reset()`](../web/health.jsx#L54) — Stop monitoring and clear the current peer measurements and errors.
- [`check()`](../web/health.jsx#L60) — Read one health observation from the backend and pause monitoring if the gateway changed.
- [`toggle()`](../web/health.jsx#L80) — Stop monitoring, or start it with an immediate check and periodic samples.
- [`suitability(monitor, results, stability, bufferbloat)`](../web/health.jsx#L88) — Estimate gaming, streaming, browsing and call quality from current measurements. Uses an external target when available and identifies metrics missing from a provisional rating.
- [`rating(metrics, {requireLatency=false, requireThroughput=false}={})`](../web/health.jsx#L115) — Select the worst available threshold rating and mark estimates when evidence is incomplete.
- [`HealthPanel({monitor,analysis,enabled,results,stability,bufferbloat})`](../web/health.jsx#L138) — Render connection state, suitability, troubleshooting findings and saved link event summaries.

### [web/main.jsx](../web/main.jsx)

- [`mean(a)`](../web/main.jsx#L26) — Return the arithmetic mean, or null for an empty array.
- [`fmt(n)`](../web/main.jsx#L28) — Format a numeric result for the user's locale or show an em dash for missing data.
- [`sleep(ms)`](../web/main.jsx#L30) — Return a promise that resolves after the requested milliseconds.
- [`metric(r)`](../web/main.jsx#L32) — Extract the graph's primary value from one backend diagnostic result.
- [`rankedResolvers(samples)`](../web/main.jsx#L59) — Rank resolver addresses by the mean elapsed time of answered queries across the supplied samples.
- [`Comparison({samples,profile,compact=false})`](../web/main.jsx#L68) — Show system DNS timing and ranked comparison results, optionally in a compact dashboard panel.
- [`AdapterList({result})`](../web/main.jsx#L74) — Render the interface inventory from the latest adapter result.
- [`Glyph({name})`](../web/main.jsx#L79) — Render the small inline icon for a dashboard workflow or device.
- [`Sidebar({page,nav,profile,policy,onToggle})`](../web/main.jsx#L85) — Render grouped page navigation, its compact selector, and the detected connection details.
- [`toggle(group,collapsed)`](../web/main.jsx#L89) — Optimistically collapse or expand a group until its save callback completes.
- [`App()`](../web/main.jsx#L108) — Own the active page, test settings, live jobs, session results, and reports for one dashboard.
- [`record(name,data)`](../web/main.jsx#L115) — Keep the most recent timestamped evidence from a tool under its report label.
- [`traffic(d)`](../web/main.jsx#L119) — Add measured transfer payload and available upload calibration bytes to the session counter.
- [`widget(name)`](../web/main.jsx#L121) — Return drop handlers for swapping two dashboard panels through display preferences.
- [`handle(name)`](../web/main.jsx#L125) — Return drag handlers that identify the dashboard panel being moved.
- [`sync()`](../web/main.jsx#L137) — Publish the latest monitoring snapshot to the tray helper and schedule the next update while open.
- [`speedServer()`](../web/main.jsx#L160) — Reuse an in-flight or resolved nearby benchmark selection. Drop the cached promise if lookup fails.
- [`detect()`](../web/main.jsx#L170) — Refresh OS defaults, reset the nearby selection, and populate editable test settings.
- [`edit(key,val)`](../web/main.jsx#L173) — Update one test setting and select custom targeting when a host or throughput URL is edited.
- [`editor(keys)`](../web/main.jsx#L175) — Render editable fields for the explicit list of setting keys using the current configuration.
- [`stop(name)`](../web/main.jsx#L177) — Mark one test job as stopping and abort its browser request. Backend work can finish under its timeout.
- [`run(name,{quick=false,live=false,repeat=false}={})`](../web/main.jsx#L194) — Run a named core test and publish each result to session state. Quick or live mode requests one sample at a time. A repeating job adds to bounded history and can pause. Returns the resulting status when the job completes normally.
- [`runSuite(steps,mode='quick')`](../web/main.jsx#L241) — Schedule an ordered, one-pass, or live suite without overlapping an existing suite. Ordered mode stops on a non-pass. Quick and live modes share two workers.
- [`wait(ms)`](../web/main.jsx#L258) — Sleep for a scheduler interval, resolving early if the suite is aborted.
- [`done()`](../web/main.jsx#L261) — Remove the timer and abort listener, then resolve the scheduler's wait.
- [`worker()`](../web/main.jsx#L267) — Wait for eligible tests and reschedule live samples until the suite stops.
- [`stopSuite()`](../web/main.jsx#L286) — Abort the suite scheduler and signal all running core jobs to stop.
- [`skipWarnings(enabled)`](../web/main.jsx#L292) — Persist the clear-results confirmation preference and hold busy state until the request completes.
- [`clearCurrent(action,source)`](../web/main.jsx#L298) — Stop running UI jobs, discard transient results, and optionally resume the requested action.
- [`restart(action,replace=hasCurrent,source='')`](../web/main.jsx#L305) — Run immediately if there is nothing to replace or confirmation is disabled. Otherwise open the clear dialog.
- [`confirmClear()`](../web/main.jsx#L313) — Apply the checkbox preference, close the dialog, and carry out the pending clear or rerun action.
- [`printReport()`](../web/main.jsx#L325) — Render the printable report before opening the browser print dialog, then remove the print view.
- [`save(type)`](../web/main.jsx#L330) — Export the session as TXT or JSON using the current privacy preference and the available save workflow.
- [`button(n)`](../web/main.jsx#L336) — Render a stop or run button for one named core test using its busy state.
- [`toggleCategory(group,collapsed)`](../web/main.jsx#L345) — Save one sidebar group's collapsed state and update the local representation.

### [web/regionping.jsx](../web/regionping.jsx)

- [`cityName(name)`](../web/regionping.jsx#L170) — Normalize a provider-specific city label to its combined map name.
- [`nearest(items,origin)`](../web/regionping.jsx#L178) — Order catalog items by geographic distance from the detected origin when one exists.
- [`distance(item)`](../web/regionping.jsx#L181) — Compute spherical distance for one catalog item or return Infinity for an unknown place.
- [`useSurvey(accepted,record)`](../web/regionping.jsx#L190) — Coordinate a cancellable regional survey shared between the dashboard and Game Ping pages.
- [`run(targets=profiles[all],fresh=false)`](../web/regionping.jsx#L194) — Request allowed regional measurements one city at a time, publishing results while the survey runs.
- [`stop()`](../web/regionping.jsx#L222) — Abort browser requests for the current survey.
- [`clear()`](../web/regionping.jsx#L225) — Abort the survey and remove all transient region results and active labels.
- [`rate(value)`](../web/regionping.jsx#L231) — Format a regional latency in milliseconds or indicate that it is missing.
- [`color(value)`](../web/regionping.jsx#L233) — Choose a marker color from regional latency thresholds, with a neutral color for missing results.
- [`ranking(row)`](../web/regionping.jsx#L236) — Estimate region suitability using median latency, jitter, reply loss, and a protocol allowance.
- [`cluster(cities,scale,width)`](../web/regionping.jsx#L243) — Group nearby map markers according to their screen distance and current zoom.
- [`ProbeMap({cities=profiles[all],rows=[],select,active,compact=false,stop,origin})`](../web/regionping.jsx#L255) — Render the proportional interactive map with ranked markers, optional heat overlay and selection.
- [`change(z,x=0,y=0)`](../web/regionping.jsx#L266) — Set zoom and clamp pan offsets so the map stays within its viewport.
- [`cap(v)`](../web/regionping.jsx#L269) — Clamp one translation component to the amount permitted by the current zoom.
- [`zoom(z)`](../web/regionping.jsx#L273) — Scale the map and pan offsets around the existing view.
- [`wheel(e)`](../web/regionping.jsx#L280) — Use wheel events to zoom the map without scrolling the surrounding page.
- [`RegionPing({policy,initialCity,survey,restart})`](../web/regionping.jsx#L321) — Show game-filtered survey results, method and provider filters, and pinned region comparisons.
- [`compare(targets)`](../web/regionping.jsx#L337) — Start the requested regional scope through the shared confirmation and restart flow.

### [web/result.jsx](../web/result.jsx)

- [`title(key)`](../web/result.jsx#L4) — Turn an internal field name into a readable label by replacing underscores and capitalizing the first letter.
- [`ResultView({value})`](../web/result.jsx#L7) — Render nested diagnostic values as structured detail fields, summaries, or nested results.

### [web/workbench.jsx](../web/workbench.jsx)

- [`Tools({page,api,initialHost,record,restart})`](../web/workbench.jsx#L5) — Render the active local utility and manage user-triggered or periodic snapshots.
- [`read()`](../web/workbench.jsx#L11) — Query the selected tool, publish the latest result, and mark newly observed TCP sockets when applicable.
- [`key(r)`](../web/workbench.jsx#L20) — Identify a connection row by process ID and both endpoints for snapshot comparison.

### [web/workspace.jsx](../web/workspace.jsx)

- [`HopChart({hops})`](../web/workspace.jsx#L5) — Render traceroute RTT measurements using selectable chart types and hop indexes for the x-axis.

### [web/session.js](../web/session.js)

- [`request(path,body,signal)`](../web/session.js#L13) — Read JSON from a local API route or POST a supplied body as JSON. Accepts an AbortSignal. Preserves cancellation and turns unavailable or non-OK responses into readable errors.

## Rust launcher

### [src-tauri/src/caption.rs](../src-tauri/src/caption.rs)

- [`fn DwmSetWindowAttribute(hwnd: *mut c_void, attr: u32, value: *const u32, size: u32) -> i32`](../src-tauri/src/caption.rs#L7) — Set a single Desktop Window Manager attribute with a caller-owned value buffer.
- [`fn SystemParametersInfoW(action: u32, size: u32, data: *mut Contrast, flags: u32) -> i32`](../src-tauri/src/caption.rs#L13) — Read Windows system settings into a caller-owned high-contrast structure.
- [`struct Contrast`](../src-tauri/src/caption.rs#L18) — Match the Windows HIGHCONTRASTW structure for the native appearance check.
- [`fn color(rgb: u32) -> u32`](../src-tauri/src/caption.rs#L26) — Convert a 24-bit RGB theme color into Windows COLORREF byte order.
- [`pub fn apply(window: &WebviewWindow, theme: &str)`](../src-tauri/src/caption.rs#L31) — Apply the selected theme to the native caption while preserving the system high-contrast palette.

### [src-tauri/src/main.rs](../src-tauri/src/main.rs)

- [`struct Backend`](../src-tauri/src/main.rs#L18) — Own the Python child and its session directory until the desktop window exits.
- [`fn drop(&mut self)`](../src-tauri/src/main.rs#L25) — Stop the Windows sidecar process tree before releasing its extracted files.
- [`fn backend_path(session_dir: &Path) -> io::Result<PathBuf>`](../src-tauri/src/main.rs#L43) — Extract the bundled Python executable or locate it beside the two-file launcher.
- [`fn main()`](../src-tauri/src/main.rs#L54) — Launch the Python sidecar, read its loopback port and host the React UI in WebView2.

### [src-tauri/build.rs](../src-tauri/build.rs)

- [`fn prepare_backend() -> Result<(), Box<dyn std::error::Error>>`](../src-tauri/build.rs#L4) — Generate the embedded-backend declaration, or keep the two-file launch mode.
- [`fn main()`](../src-tauri/build.rs#L27) — Generate application resources and configure the optional embedded backend.

## Python tests and fixtures

### [tests/layout_check.py](../tests/layout_check.py)

- [`class Handler`](../tests/layout_check.py#L53) — Serve isolated layout fixtures and collect geometry assertions from the browser.
- [`Handler.log_message(self, *args)`](../tests/layout_check.py#L55) — Suppress routine access logging during the headless layout check.
- [`Handler.do_GET(self)`](../tests/layout_check.py#L58) — Serve the fixture page, bundled JS, CSS or a local font over loopback.
- [`Handler.do_POST(self)`](../tests/layout_check.py#L69) — Store the browser's test payload and signal that rendering checks are complete.

### [tests/test_advanced.py](../tests/test_advanced.py)

- [`class AdvancedTests`](../tests/test_advanced.py#L13) — Exercise load grading, persistence, and Windows counter adapters with isolated data.
- [`AdvancedTests.test_load_overlap_and_insufficient_data(self)`](../tests/test_advanced.py#L15) — Require enough idle and loaded probes while excluding non-overlapping samples.
- [`AdvancedTests.test_loopback_load(self)`](../tests/test_advanced.py#L24) — Run both load directions against a paced local peer and verify usable grades.
- [`AdvancedTests.test_trends(self)`](../tests/test_advanced.py#L41) — Check hourly aggregation, city records, route comparison and clearing saved values.
- [`AdvancedTests.test_trends.route(address)`](../tests/test_advanced.py#L51) — Record one fake responding hop as the route for the test hostname.
- [`AdvancedTests.test_display(self)`](../tests/test_advanced.py#L60) — Verify that display settings round trip through SQLite and malformed positions are rejected.
- [`AdvancedTests.test_counter_window_is_read_only(self)`](../tests/test_advanced.py#L70) — Check payload rates and skip disabled counters without calling an OS setter.
- [`class AdvancedTests.test_counter_window_is_read_only.FakeTable`](../tests/test_advanced.py#L80) — Model the small subset of Windows TCP statistics calls used in this test.
- [`AdvancedTests.test_counter_window_is_read_only.FakeTable.GetPerTcpConnectionEStats(self, key, kind, flag, version, size, a, b, d, record, *args)`](../tests/test_advanced.py#L84) — Write predictable counter samples into the supplied native argument buffers.
- [`AdvancedTests.test_public_ip_change_and_throttle(self)`](../tests/test_advanced.py#L100) — Verify the optional lookup is throttled and only a new IP reports a change.

### [tests/test_app_window.py](../tests/test_app_window.py)

- [`class AppWindowTests`](../tests/test_app_window.py#L12) — Check launch arguments and entry points without opening a browser.
- [`AppWindowTests.test_arguments_use_only_local_url_and_isolated_profile(self)`](../tests/test_app_window.py#L15) — Open the fixed browser path with a loopback URL and a separate profile.
- [`AppWindowTests.test_missing_browser_falls_back(self)`](../tests/test_app_window.py#L30) — Return False when no supported browser exists so the caller can use its default.
- [`AppWindowTests.test_nonlocal_target_is_rejected(self)`](../tests/test_app_window.py#L39) — Reject external addresses before launching or creating a profile.
- [`AppWindowTests.test_entry_points_keep_both_modes(self)`](../tests/test_app_window.py#L49) — Choose app presentation for SignalApp.exe and retain explicit browser mode.

### [tests/test_beacons.py](../tests/test_beacons.py)

- [`class BeaconTests`](../tests/test_beacons.py#L7) — Check published beacon selection and echo parsing with mocked sockets.
- [`BeaconTests.test_catalog(self)`](../tests/test_beacons.py#L9) — Ensure unknown codes are rejected before probing.
- [`BeaconTests.test_echo(self, lookup, factory)`](../tests/test_beacons.py#L17) — Verify only a matching echo is used and an unanswered probe has no latency.
- [`class CombinedMapTests`](../tests/test_beacons.py#L30) — Check selection and preservation of results across available regional protocols.
- [`CombinedMapTests.test_unknown(self)`](../tests/test_beacons.py#L32) — Reject city names outside the regional catalog.
- [`CombinedMapTests.test_bahrain(self, udp, icmp, web)`](../tests/test_beacons.py#L40) — Keep ICMP, TCP or UDP fallback readings distinct and choose by preferred protocol.

### [tests/test_clear_preference.py](../tests/test_clear_preference.py)

- [`class ClearPreferenceTests`](../tests/test_clear_preference.py#L6) — Check that the clear-confirmation toggle is stored in SQLite.
- [`ClearPreferenceTests.test_persistence(self)`](../tests/test_clear_preference.py#L8) — Save and reload both values and reject invalid preference input.

### [tests/test_health.py](../tests/test_health.py)

- [`profile(speed=100, adapter='a')`](../tests/test_health.py#L9) — Build a deterministic Windows-style adapter profile for link monitoring tests.
- [`class HealthTests`](../tests/test_health.py#L16) — Exercise link history and outage recognition using local fixtures.
- [`HealthTests.setUp(self)`](../tests/test_health.py#L18) — Create a fresh SQLite-backed health monitor in a temporary directory.
- [`HealthTests.test_link_persists_and_never_crosses_adapters(self)`](../tests/test_health.py#L25) — Verify recorded speeds survive restarts and adapter baselines stay separate.
- [`HealthTests.test_in_session_drop(self)`](../tests/test_health.py#L36) — Verify a speed decrease after startup is logged as a new observation.
- [`HealthTests.test_no_network_on_changed_gateway(self)`](../tests/test_health.py#L41) — Reject an active check that would probe a different gateway.
- [`HealthTests.test_outage_and_recovery(self)`](../tests/test_health.py#L46) — Use a fake clock to test failed observations, outage inference and recovery.

### [tests/test_local_api.py](../tests/test_local_api.py)

- [`class ApiChecks`](../tests/test_local_api.py#L17) — Exercise the real loopback HTTP handler with isolated local state.
- [`ApiChecks.setUp(self)`](../tests/test_local_api.py#L19) — Start a temporary HTTP server and initialize the policy and measurement stores for each test.
- [`ApiChecks.request(self, path, body=None, headers=None)`](../tests/test_local_api.py#L34) — Send one request and return the status and decoded response body for assertions.
- [`ApiChecks.test_origin_and_host(self)`](../tests/test_local_api.py#L45) — Reject unexpected Host and Origin headers.
- [`ApiChecks.test_browser_isolation(self)`](../tests/test_local_api.py#L51) — Reject cross-site reads and writes lacking an explicit same-origin header.
- [`ApiChecks.test_request_framing(self)`](../tests/test_local_api.py#L60) — Reject chunked JSON and deeply nested input without dispatching a diagnostic.
- [`ApiChecks.test_invalid_request(self)`](../tests/test_local_api.py#L66) — Reject malformed JSON, oversized input and an unexpected request content type.
- [`ApiChecks.test_policy_and_busy(self)`](../tests/test_local_api.py#L72) — Verify that acknowledgment and concurrency restrictions are enforced.
- [`ApiChecks.test_audit_minimization(self)`](../tests/test_local_api.py#L79) — Verify that the audit target excludes sensitive URL path and query data.
- [`ApiChecks.test_health_authorization(self, detect, measure)`](../tests/test_local_api.py#L93) — Require acknowledgment and prevent active health checks for stale gateway settings.
- [`ApiChecks.test_load_requires_authorization(self)`](../tests/test_local_api.py#L104) — Require explicit confirmation before starting a load test.
- [`ApiChecks.test_trend_deletion_requires_confirmation(self)`](../tests/test_local_api.py#L114) — Prevent unconfirmed deletion of locally recorded trend values.

### [tests/test_speed.py](../tests/test_speed.py)

- [`class Peer`](../tests/test_speed.py#L15) — Serve paced HTTP loopback responses for repeatable throughput and acknowledgment tests.
- [`Peer.log_message(self, *args)`](../tests/test_speed.py#L17) — Suppress the HTTP request log for the loopback peer.
- [`Peer.do_GET(self)`](../tests/test_speed.py#L21) — Send chunks at a predictable rate after a deliberate header delay.
- [`Peer.do_POST(self)`](../tests/test_speed.py#L33) — Read paced upload chunks and wait before acknowledging the request.
- [`class SpeedTest`](../tests/test_speed.py#L46) — Check download and upload estimates against controlled transfer timing.
- [`SpeedTest.test_web_inspection_filters_secrets_and_leaves_redirect_unfollowed(self)`](../tests/test_speed.py#L48) — Inspect a loopback response without recording redirect tokens or cookies.
- [`class SpeedTest.test_web_inspection_filters_secrets_and_leaves_redirect_unfollowed.RedirectPeer`](../tests/test_speed.py#L50) — Return a redirect carrying synthetic sensitive headers.
- [`SpeedTest.test_web_inspection_filters_secrets_and_leaves_redirect_unfollowed.RedirectPeer.do_HEAD(self)`](../tests/test_speed.py#L52) — Send a local redirect with credentials in response headers.
- [`SpeedTest.test_tls_has_certificate_validation_and_no_environment_key_log(self)`](../tests/test_speed.py#L69) — Construct a real TLS context without dumping session keys, even with the env variable set.
- [`SpeedTest.test_measured_payload_rates(self)`](../tests/test_speed.py#L90) — Check that deliberate HTTP overhead stays outside the measured throughput window.
- [`SpeedTest.test_variable_acknowledgement_delay_suppresses_upload_estimate(self)`](../tests/test_speed.py#L103) — Reject an upload estimate when acknowledgment variation dominates.
- [`SpeedTest.test_parallel_download_aggregates_bytes_over_wall_clock(self)`](../tests/test_speed.py#L117) — Verify that bytes from four streams use one aggregate time window.

### [tests/test_workspace.py](../tests/test_workspace.py)

- [`class WorkspaceTests`](../tests/test_workspace.py#L16) — Check local policy, offline math and development fixtures without sending packets.
- [`WorkspaceTests.test_terms_and_repeated_diagnostics(self)`](../tests/test_workspace.py#L18) — Verify notice acceptance gates active tests and repeated checks are audited.
- [`WorkspaceTests.test_subnets(self)`](../tests/test_workspace.py#L32) — Verify usable address counts for IPv4 and IPv6 prefix edge cases.
- [`WorkspaceTests.test_magic_packet(self)`](../tests/test_workspace.py#L39) — Assert a single mocked send contains the expected Wake-on-LAN bytes and destination.
- [`WorkspaceTests.test_radio(self)`](../tests/test_workspace.py#L47) — Verify Windows WLAN scan text becomes structured observations.
- [`WorkspaceTests.test_capture_fixture(self)`](../tests/test_workspace.py#L52) — Check that the synthetic packet fixture has the expected structure.

## Script entry points

- [Network Diagnostic.pyw](../Network%20Diagnostic.pyw) calls the Python browser launcher.
- [python_core/widget.ps1](../python_core/widget.ps1) runs the tray and overlay. Its timer reads the local status snapshot and stops when the backend exits.
- [src-tauri/make-icon.ps1](../src-tauri/make-icon.ps1) generates the native multi-resolution icon.
- [build/SignalDiagnostics.spec](../build/SignalDiagnostics.spec) defines which files, resources, and version metadata enter the Python executable.
