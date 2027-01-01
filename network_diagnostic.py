"""Desktop and terminal entry points for the network diagnostic utility."""

import argparse
import sys
from pathlib import Path

from diagnostics import (
    INCONCLUSIVE,
    PASS,
    Options,
    export_report,
    format_results,
    run_diagnostics,
    setup_logging,
)


def parse_servers(value):
    """Split an interactive resolver entry into a tuple of IP strings for validation."""
    return tuple(address for address in value.replace(",", " ").split() if address)


def port_number(value):
    """Convert a supplied TCP port to an integer or return None for an empty field."""
    if value:
        try:
            return int(value)
        except ValueError as exc:
            raise ValueError("TCP port must be a whole number from 1 to 65535.") from exc
    return None


def prompt_options(timeout, show_interfaces):
    """Read selected diagnostic targets from terminal prompts and build Options."""
    print("Network Diagnostic Utility")
    print("Press Enter to skip a field. Web and speed URLs use HTTPS by default.")
    domain = input("DNS domain: ").strip()
    servers = parse_servers(input("Comparison DNS server IPs: ")) if domain else ()
    ping = input("Ping host: ").strip()
    tcp_host = input("TCP host: ").strip()
    port = port_number(input("TCP port: ").strip()) if tcp_host else None
    website = input("Website URL: ").strip()
    speed = input("Direct download URL for speed test: ").strip()
    return Options(show_interfaces, domain, servers, ping, tcp_host, port, website, speed, timeout)


def terminal(argv):
    """Parse CLI arguments, check authorized-use state, then format or export a report.

    Returns the documented process status and handles interruption or user input errors.
    """
    parser = argparse.ArgumentParser(description="Run single-target network diagnostics.")
    parser.add_argument("--interactive", action="store_true", help="Prompt for test targets in the terminal.")
    parser.add_argument("--no-interfaces", action="store_true", help="Skip local adapter information.")
    parser.add_argument("--dns", metavar="DOMAIN", default="", help="Resolve the domain with the system resolver.")
    parser.add_argument("--dns-server", metavar="IP", action="append", default=[],
                        help="Compare a DNS resolver on port 53. Repeat for multiple resolvers.")
    parser.add_argument("--ping", metavar="HOST", default="", help="Send up to four ICMP echo requests.")
    parser.add_argument("--tcp", metavar=("HOST", "PORT"), nargs=2, help="Open a connection to one TCP endpoint.")
    parser.add_argument("--web", metavar="URL", default="", help="Check an HTTP or HTTPS URL.")
    parser.add_argument("--speed", metavar="URL", default="", help="Measure a download from this URL.")
    parser.add_argument("--timeout", metavar="SECONDS", type=float, default=15, help="Time limit per check (2 to 60).")
    parser.add_argument("--export", metavar="FILE", help="Write a TXT or JSON report.")
    parser.add_argument("--log-file", metavar="FILE", help="Write a rotating log to this path.")
    args = parser.parse_args(argv)
    try:
        if args.interactive:
            if any((args.dns, args.dns_server, args.ping, args.tcp, args.web, args.speed)):
                parser.error("--interactive prompts for targets. Omit the target flags in this mode.")
            options = prompt_options(args.timeout, not args.no_interfaces)
        else:
            host, port = args.tcp or ("", "")
            options = Options(
                not args.no_interfaces, args.dns, tuple(args.dns_server), args.ping,
                host, port_number(port), args.web, args.speed, args.timeout,
            )
        options.validate()
        log = setup_logging(args.log_file)
        if any((options.dns, options.ping, options.tcp_host, options.website, options.speed_url)):
            from python_core.policy import Policy, VERSION, NOTICE, SAMPLE_FIELDS
            from dataclasses import asdict
            policy = Policy(log.parent)
            if not policy.state()["accepted"]:
                print(NOTICE)
                if input("Type ACCEPT to accept the terms: ").strip() != "ACCEPT":
                    raise ValueError("Terms acceptance required.")
                policy.accept(VERSION)
            config = asdict(options)
            for name, fields in SAMPLE_FIELDS.items():
                if fields and config[fields[0]]:
                    policy.check("/sample", {"name": name, "options": config})
        report = run_diagnostics(options)
        print(format_results(report), end="")
        if args.export:
            print(f"Report saved to {export_report(report, args.export)}")
        statuses = {result.status for result in report.results}
        if statuses == {PASS}:
            return 0
        return 2 if statuses <= {PASS, INCONCLUSIVE} else 1
    except (ValueError, OSError) as exc:
        parser.exit(3, f"Error: {exc}\n")
    except (KeyboardInterrupt, EOFError):
        parser.exit(130, "\nDiagnostics cancelled.\n")


def desktop(*, app_window=False):
    """Start the local dashboard in a regular browser or a dedicated app window."""
    from react_dashboard import desktop as launch_dashboard

    return launch_dashboard(app_window=app_window)


def main():
    """Choose the desktop, sidecar, or terminal entry point from the process arguments."""
    arguments = sys.argv[1:]
    if len(arguments) == 2 and arguments[0] == "--desktop-sidecar":
        from react_dashboard import desktop as sidecar
        return sidecar(arguments[1])
    if arguments == ["--app-window"]:
        return desktop(app_window=True)
    if arguments == ["--gui"]:
        return desktop()
    if not arguments:
        app_window = bool(getattr(sys, "frozen", False)) and Path(sys.executable).stem.casefold() == "signalapp"
        return desktop(app_window=app_window)
    return terminal(arguments)


if __name__ == "__main__":
    raise SystemExit(main())
