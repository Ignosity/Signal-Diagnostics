"""Serve the bundled React client and single-test API on a private loopback port."""
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import threading
import time
import webbrowser
from urllib.request import getproxies
import subprocess
from urllib.parse import urlsplit, parse_qs
from local_tools import connections, subnet, trace, windows_tool, wifi_snapshot
from python_core.policy import Policy, SAMPLE_FIELDS as FIELDS
from python_core.history import History
from python_core.widget import DesktopWidget
from python_core.trends import Trends, load_test
from python_core.health import Health, measure

from diagnostics import Options, run_diagnostics, setup_logging
from network_defaults import detect_network

PUBLIC = {"1.1.1.1": "Cloudflare", "8.8.8.8": "Google", "9.9.9.9": "Quad9",
          "208.67.222.222": "OpenDNS", "94.140.14.14": "AdGuard", "185.228.168.9": "CleanBrowsing"}
ASSETS = Path(__file__).parent / "web"
PROJECT_LINKS = json.loads((ASSETS / "project-links.json").read_text(encoding="utf-8-sig"))
FILES = {"/license.txt": ("../LICENSE.txt", "text/plain"),
         "/third-party-notices.txt": ("../Third-party notices.txt", "text/plain"),
         "/favicon.ico": ("../src-tauri/icons/icon.ico", "image/x-icon"),
         "/inter.woff2": ("inter.woff2", "font/woff2"), "/mono.woff2": ("mono.woff2", "font/woff2"), "/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}


class LocalServer(ThreadingHTTPServer):
    """Limit concurrent connections, including idle reads and OS snapshot requests."""
    def __init__(self, address, handler):
        """Allocate connection slots before opening the loopback listener."""
        self.connections = threading.BoundedSemaphore(16)
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        """Reserve capacity before starting a request thread."""
        if not self.connections.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.connections.release()
            raise

    def process_request_thread(self, request, client_address):
        """Return the connection slot when the request thread exits."""
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.connections.release()


class Handler(BaseHTTPRequestHandler):
    """Serve the bundled interface and diagnostic API on the loopback HTTP server."""
    timeout = 10  # Bound idle reads, including incomplete request headers or bodies.

    def log_message(self, *_):
        """Suppress the default HTTP access log used by BaseHTTPRequestHandler."""
        pass

    def reply(self, value, code=200, mime="application/json"):
        """Write a JSON or byte body with status, content type and local security headers."""
        body = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        """Return whether the request has the expected loopback Host and same Origin."""
        host = f"127.0.0.1:{self.server.server_port}"
        origins = self.headers.get_all("Origin", [])
        return (
            self.headers.get_all("Host") == [host]
            and (origins == ["http://" + host] or (not origins and self.command == "GET"))
            and self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none")
        )

    def do_GET(self):
        """Dispatch GET requests through shared HTTP error handling."""
        self.dispatch(self.get)

    def do_POST(self):
        """Dispatch POST requests through shared HTTP error handling."""
        self.dispatch(self.post)

    def dispatch(self, action):
        """Run a verb handler and translate expected OS, driver and timeout errors to HTTP responses.

        Ignores client disconnects and logs unexpected exceptions.
        """
        try:
            action()
        except (BrokenPipeError, ConnectionResetError):
            return
        except (subprocess.TimeoutExpired, TimeoutError):
            self.reply("The check timed out. Verify the target or peer service and retry.", 504)
        except FileNotFoundError as exc:
            self.reply(f"Required program or file unavailable: {exc.filename}. Check its installation.", 503)
        except subprocess.CalledProcessError as exc:
            detail = (exc.stderr or exc.stdout or "").strip()
            self.reply(detail[:600] or "The system utility failed. Check adapter availability and permissions.", 422)
        except PermissionError:
            self.reply("Authorization or operating-system permission required. Accept the application notice if you have not already.", 403)
        except OSError as exc:
            self.reply(f"The operating system could not complete the check: {exc}", 422)
        except Exception as exc:
            logging.getLogger("network_diagnostics").error("Diagnostic request failed (%s)", type(exc).__name__)
            self.reply("The check could not finish. See the diagnostic log in Settings for details.", 500)

    def get(self):
        """Serve static assets, local profile and preference reads, saved records, and OS snapshots.

        Unknown paths return an error rather than exposing filesystem paths.
        """
        if not self.allowed():
            return self.reply("Forbidden", 403)
        self.server.last_seen = time.monotonic()
        path = urlsplit(self.path)
        if path.path == "/history":
            try:
                ident = parse_qs(path.query).get("id")
                return self.reply(self.server.history.get(int(ident[0])) if ident else self.server.history.list())
            except ValueError as exc:
                return self.reply(str(exc), 400)
        if path.path == "/display":
            return self.reply(self.server.policy.display())
        if path.path == "/trends":
            return self.reply(self.server.trends.read())
        if path.path == "/policy":
            return self.reply(self.server.policy.state())
        if path.path in ("/connections", "/subnet", "/wifi", "/lease"):
            try:
                if path.path == "/connections":
                    return self.reply(connections())
                if path.path == "/subnet":
                    return self.reply(subnet(parse_qs(path.query).get("cidr", [""])[0]))
                if path.path == "/wifi":
                    return self.reply(wifi_snapshot())
                return self.reply(windows_tool("ipconfig.exe", ["/all"]))
            except ValueError as exc:
                return self.reply(str(exc), 400)
        if self.path == "/alive":
            return self.reply(True)
        if self.path == "/profile":
            current = detect_network()
            profile = asdict(current)
            profile.pop("adapter_id", None)
            profile["health"] = self.server.health.observe(current)
            proxies = getproxies()
            profile["windows_context"] = {
                "vpn": "Possible tunnel adapter" if any(word in profile["adapter"].lower()
                        for word in ("vpn", "wireguard", "tunnel", "tailscale")) else "Unknown",
                "proxy": "Configured" if any(k in proxies for k in ("http", "https", "all")) else "Undetected",
            }
            profile["api_version"] = 2
            profile["app_window"] = getattr(self.server, "app_window", False)
            profile["providers"] = PUBLIC
            profile["options"]["dns_servers"] = list(dict.fromkeys([*profile["resolvers"], *PUBLIC]))
            profile["log"] = str(self.server.log_path)
            return self.reply(profile)
        if self.path in FILES:
            body, mime = self.server.assets[self.path]
            return self.reply(body, mime=mime)
        self.reply("Unknown local endpoint. Open Network Diagnostic.pyw to start a matching session.", 404)

    def post(self):
        """Validate requests, handle state changes, and reserve a bounded slot for diagnostic actions.

        The publisher link route opens only a predefined URL. Active checks pass through policy.
        """
        if not self.allowed():
            return self.reply("Forbidden", 403)
        if self.headers.get_content_type() != "application/json":
            return self.reply("Send the diagnostic settings as JSON.", 415)
        if self.path not in ("/sample", "/project-link", "/widget", "/app-rates", "/display", "/erase-trends", "/health", "/trace", "/accept", "/clear-preference", "/history", "/sidebar", "/region-ping", "/nearby-server", "/beacon", "/origin"):
            return self.reply("Unknown diagnostic action. Open Network Diagnostic.pyw to start a matching session.", 404)
        self.server.last_seen = time.monotonic()
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if self.headers.get_all("Transfer-Encoding") or len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit():
                raise ValueError("Invalid request framing.")
            length = int(lengths[0])
            if not 0 < length <= (400000 if self.path == "/history" else 16384):
                raise ValueError("Invalid request size.")
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValueError("Incomplete request.")
            data = json.loads(raw.decode("utf-8"))

            if not isinstance(data, dict):
                raise ValueError("Invalid diagnostic settings.")
            if self.path == "/project-link":
                url = PROJECT_LINKS.get(data["link"])
                if url is None:
                    raise ValueError("Unknown project link.")
                if not webbrowser.open(url, new=2):
                    return self.reply("Could not open the default browser.", 503)
                return self.reply(True)
            if self.path == "/history":
                return self.reply(self.server.history.save(data))
            if self.path == "/widget":
                if not self.server.policy.state()["accepted"]:
                    raise PermissionError()
                return self.reply(self.server.widget.update(data))
            if self.path == "/display":
                return self.reply(self.server.policy.display(data))
            if self.path == "/erase-trends":
                if data.get("confirm") is not True:
                    raise ValueError("Confirm removal first.")
                self.server.trends.clear()
                return self.reply(True)
            if self.path == "/sidebar":
                self.server.policy.set_sidebar_group(data["group"], data["collapsed"])
                return self.reply(True)
            if self.path == "/accept":
                return self.reply(self.server.policy.accept(data["version"]))
            if self.path == "/clear-preference":
                return self.reply(self.server.policy.set_skip_clear(data["enabled"]))
            if not isinstance(data.get("options",data),dict):
                raise ValueError("Invalid diagnostic settings.")
            slots = self.server.policy.beacon_slot if self.path in ("/beacon", "/origin") else self.server.policy.slots
            if not slots.acquire(blocking=False):
                return self.reply("All test slots are busy. Retry after the current tests finish.",429)
            try:
                self.server.policy.check(self.path,data)
                return self.execute_test(data)
            finally:
                slots.release()
        except (UnicodeError, RecursionError):
            return self.reply("Invalid JSON request.", 400)
        except (ValueError, KeyError, TypeError) as exc:
            return self.reply(str(exc), 400)

    def execute_test(self, data):
        """Dispatch one validated active action or construct typed Options for a core sample.

        Prevents overlapping samples of a core check and records eligible trend data.
        """
        try:
            if self.path == "/app-rates":
                from tcp_inventory import bandwidth_sample
                with self.server.rate_lock:
                    return self.reply(bandwidth_sample())
            if self.path == "/health":
                current = detect_network()
                if current.gateway and current.gateway != data.get("gateway"):
                    snapshot = self.server.health.observe(current)
                    snapshot.update(state="Gateway changed", changed=True)
                    return self.reply(snapshot)
                return self.reply(self.server.health.observe(current, measure(current, data.get("gateway")), data.get("watch_ip") is True))
            if self.path == "/origin":
                from python_core.nearby import fetch, ElementTree
                client = ElementTree.fromstring(fetch("www.speedtest.net", 443, "/speedtest-config.php", 262144, 5)).find("client")
                if client is None:
                    raise ValueError("Location unavailable")
                return self.reply([float(client.attrib["lon"]),float(client.attrib["lat"])])
            if self.path == "/beacon":
                from diagnostics import map_latency
                row = map_latency(data["city"])
                self.server.trends.region(data["city"],row)
                return self.reply(row)
            if self.path == "/nearby-server":
                from python_core.nearby import select_server
                return self.reply(select_server())
            if self.path == "/region-ping":
                from diagnostics import regional_latency
                return self.reply(regional_latency(data["region"]))
            if self.path == "/trace":
                route = trace(data["host"])
                route["changed"] = self.server.trends.route(data["host"], route["hops"])
                return self.reply(route)
            name, config = data["name"], data["options"]
            quick = data.get("mode") == "quick"
            timeout = float(config["timeout"])
            if quick and name != "Speed" and timeout > 4:
                timeout = 4
            opts = Options(interfaces=name == "Interfaces", timeout=timeout,
                           parallel_download=name == "Speed" and config.get("parallel_download") is True,
                           upload_url=config.get("upload_url", "") if name == "Speed" else "",
                           **{key: config[key] for key in FIELDS[name]})
            opts.validate()
        except KeyError as exc:
            return self.reply(f"Unknown check or missing setting: {exc.args[0]}. Review the test fields and retry.", 400)
        except (TypeError, ValueError, AttributeError) as exc:
            return self.reply(str(exc), 400)
        lock = self.server.locks[name]
        if not lock.acquire(blocking=False):
            return self.reply("A sample for this check is already running.", 409)
        try:
            if name == "Speed" and data.get("mode") == "load":
                if data.get("confirmed") is not True or not opts.upload_url:
                    return self.reply("Confirm the upload and download targets first.",400)
                result = load_test(opts)
            else:
                result = run_diagnostics(opts, quick=quick).results[0]
            if hasattr(self.server, "trends"):
                self.server.trends.record(result)
            self.reply(asdict(result))
        finally:
            lock.release()


def desktop(handshake=None, *, app_window=False):
    """Start a loopback-only threaded server with local stores and shared resources.

    Writes the sidecar port or opens the dashboard in either browser presentation mode.
    Closes the tray helper when the idle loop exits and returns 0.
    """
    with LocalServer(("127.0.0.1", 0), Handler) as server:
        server.assets = {route: ((ASSETS / file).read_bytes(), mime) for route, (file, mime) in FILES.items()}
        server.log_path = setup_logging()
        server.policy = Policy(Path(server.log_path).parent)
        server.health = Health(Path(server.log_path).parent)
        server.widget = DesktopWidget()
        server.rate_lock = threading.Lock()
        server.trends = Trends(Path(server.log_path).parent)
        server.history = History(Path(server.log_path).parent)
        server.last_seen = time.monotonic()
        server.locks = {name: threading.Lock() for name in FIELDS}
        server.timeout = 2
        server.app_window = False
        if handshake:
            Path(handshake).write_text(str(server.server_port),encoding="ascii")
        else:
            url = f"http://127.0.0.1:{server.server_port}/"
            if app_window:
                from python_core.app_window import open_app_window

                server.app_window = open_app_window(url, Path(server.log_path).parent / "app-window-profile")
            if not server.app_window:
                webbrowser.open(url)
        try:
            while time.monotonic() - server.last_seen < 180:
                server.handle_request()
        finally:
            server.widget.close()
    return 0

