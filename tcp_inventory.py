"""Read Windows TCP endpoint ownership and SYN direction through IP Helper."""
import ctypes as c
import os
import socket


DWORD = c.c_uint32
IP4 = [("local", c.c_ubyte * 4), ("local_port", DWORD),
       ("remote", c.c_ubyte * 4), ("remote_port", DWORD)]
IP6 = [("local", c.c_ubyte * 16), ("local_scope", DWORD), ("local_port", DWORD),
       ("remote", c.c_ubyte * 16), ("remote_scope", DWORD), ("remote_port", DWORD)]
STATE = [("state", DWORD)]
PID = [("pid", DWORD)]
MODULE = [("created", c.c_int64), ("module", c.c_uint64 * 16)]
STATES = ("UNKNOWN", "CLOSED", "LISTEN", "SYN_SENT", "SYN_RECEIVED", "ESTABLISHED",
          "FIN_WAIT_1", "FIN_WAIT_2", "CLOSE_WAIT", "CLOSING", "LAST_ACK", "TIME_WAIT", "DELETE_TCB")


def structure(fields):
    """Create a ctypes Structure class for a Windows table row layout."""
    class Row(c.Structure):
        """Represent a native Windows row using the supplied ctypes fields."""
        _fields_ = fields
    return Row


def read_table(api, family, with_module):
    """Read a Windows extended TCP table, resizing its buffer if the socket table grows.

    Returns copied rows using the selected address family and owner detail level.
    """
    fields = STATE + IP4 if family == socket.AF_INET else IP6 + STATE
    row_type = structure(fields + PID + (MODULE if with_module else []))
    table = structure([("count", DWORD), ("first", row_type)])
    size = DWORD()
    buf = None
    for _ in range(5):
        code = api.GetExtendedTcpTable(buf, c.byref(size), False, family, 7 if with_module else 4, 0)
        if code == 0:
            count = DWORD.from_buffer(buf).value
            if not count:
                return []
            return list((row_type * count).from_buffer_copy(buf, table.first.offset))
        if code != 122:
            raise c.WinError(code)
        buf = c.create_string_buffer(size.value)
    raise OSError("TCP table changed during collection. Refresh to retry.")


def process_name(pid):
    """Look up the executable basename for a PID through a limited Windows process handle."""
    kernel = c.windll.kernel32
    kernel.OpenProcess.restype = c.c_void_p
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return "System" if pid == 4 else "Unavailable"
    try:
        size = DWORD(32768)
        path = c.create_unicode_buffer(size.value)
        if kernel.QueryFullProcessImageNameW(c.c_void_p(handle), 0, path, c.byref(size)):
            return os.path.basename(path.value)
        return "Unavailable"
    finally:
        kernel.CloseHandle(c.c_void_p(handle))


def windows_connections():
    """Read IPv4 and IPv6 TCP connections and report endpoints, owners and direction.

    Direction comes from available SYN state or Windows statistics, with an unavailable fallback.
    """
    api = c.WinDLL("iphlpapi")
    processes = {}
    records = []
    syn_info = structure([("active", c.c_ubyte), ("received", DWORD), ("sent", DWORD)])
    module_info = structure([("name", c.c_wchar_p), ("path", c.c_wchar_p)])
    for family in (socket.AF_INET, socket.AF_INET6):
        ipv6 = family == socket.AF_INET6
        syn = api.GetPerTcp6ConnectionEStats if ipv6 else api.GetPerTcpConnectionEStats
        lookup = api.GetOwnerModuleFromTcp6Entry if ipv6 else api.GetOwnerModuleFromTcpEntry
        try:
            rows = read_table(api, family, True)
        except OSError:
            rows = read_table(api, family, False)
        syn_fields = STATE + (IP6 if ipv6 else IP4)
        syn_row = structure(syn_fields)
        for row in rows:
            key = syn_row(*(getattr(row, name) for name, _ in syn_fields))
            info = syn_info()
            direction = {3: "Outbound", 4: "Inbound"}.get(row.state, "Unavailable")
            if row.state >= 5 and syn(c.byref(key), 0, None, 0, 0, c.byref(info), 0, c.sizeof(info), None, 0, 0) == 0:
                direction = "Outbound" if info.active else "Inbound"
            owner = ""
            size = DWORD()
            if hasattr(row, "module") and lookup(c.byref(row), 0, None, c.byref(size)) == 122:
                buf = c.create_string_buffer(size.value)
                if lookup(c.byref(row), 0, buf, c.byref(size)) == 0:
                    owner = module_info.from_buffer(buf).name or ""
            def endpoint(side):
                """Format the row's local or remote endpoint, preserving IPv6 scope when present."""
                ip = socket.inet_ntop(family, bytes(getattr(row, side)))
                if ipv6:
                    scope = getattr(row, side + "_scope")
                    ip = "[" + ip + (f"%{socket.ntohl(scope)}" if scope else "") + "]"
                return f"{ip}:{socket.ntohs(getattr(row, side + '_port'))}"
            if row.pid not in processes:
                processes[row.pid] = process_name(row.pid)
            port_field = {"Inbound": "local_port", "Outbound": "remote_port"}.get(direction)
            service = "Unassigned"
            if port_field:
                try:
                    service = socket.getservbyport(socket.ntohs(getattr(row, port_field)), "tcp")
                except OSError:
                    pass
            else:
                service = "Unavailable"
            records.append(dict(local=endpoint("local"), remote=endpoint("remote"), direction=direction,
                                port_service=service, state=STATES[row.state] if row.state < len(STATES) else "UNKNOWN",
                                pid=row.pid, process=processes[row.pid],
                                owner=owner or "Unavailable"))
    return records

def bandwidth_sample():
    """Compare Windows byte counters for established external IPv4 TCP connections.

    Aggregates measured payload rates by PID using counters already enabled by Windows.
    """
    import time
    api = c.WinDLL("iphlpapi")
    fields = STATE + IP4
    entry = structure(fields)
    get = api.GetPerTcpConnectionEStats
    def snapshot():
        """Read established IPv4 rows keyed by process, endpoints and creation time.

        Excludes loopback and creates native entries for counter calls.
        """
        return {(r.pid,bytes(r.local),r.local_port,bytes(r.remote),r.remote_port,r.created):
                entry(*(getattr(r,k) for k,_ in fields))
                for r in read_table(api,socket.AF_INET,True)
                if r.state==5 and r.remote[0]!=127}
    def read(row):
        """Read the selected row's receive and send counters and its enabled state.

        Return a byte-count pair if enabled and readable, or None otherwise.
        """
        enabled = c.c_ubyte()
        data = (c.c_uint64*12)()
        err = get(c.byref(row),1,c.byref(enabled),0,1,None,0,0,c.byref(data),0,c.sizeof(data))
        return (data[2], data[0]) if not err and enabled.value else None
    before = snapshot()
    initial = {}
    totals = {}
    measured = 0
    for key, row in list(before.items())[:256]:
        value = read(row)
        if value is not None:
            initial[key] = (time.monotonic(), value)
    if initial:
        time.sleep(1.2)
        after = snapshot()
        for key, (stamp, (rx, tx)) in initial.items():
            if key not in after:
                continue
            value = read(after[key])
            elapsed = time.monotonic() - stamp
            if value is None or value[0] < rx or value[1] < tx:
                continue
            pid = key[0]
            if pid not in totals:
                totals[pid] = dict(pid=pid, process=process_name(pid), down=0, up=0, sockets=0)
            total = totals[pid]
            total["down"] += (value[0] - rx) * 8 / elapsed / 1e6
            total["up"] += (value[1] - tx) * 8 / elapsed / 1e6
            total["sockets"] += 1
            measured += 1
    return dict(total=len(before),measured=measured,
                apps=sorted(totals.values(),key=lambda r:r["down"]+r["up"],reverse=True))
