"""Read the Windows WLAN BSSID cache and normalize available English netsh fields."""
import re


def parse_bssids(text):
    """Extract SSID, BSSID and associated measurements from Windows WLAN scan text.

    Returns one dictionary per observed access point when Windows supplies the relevant fields.
    """
    rows = []
    ssid = security = ""
    current = None
    for line in text.splitlines():
        match = re.match(r"\s*(SSID|BSSID)\s+\d+\s*:\s*(.*)$",line)
        if match:
            if match[1] == "SSID":
                ssid,security,current=match[2],"",None
            else:
                current={"ssid":ssid,"security":security,"bssid":match[2]}
                rows.append(current)
            continue
        if ":" not in line:
            continue
        key,value=(s.strip() for s in line.split(":",1))
        if key=="Authentication":
            security=value
        elif current is not None and key in ("Signal","Band","Channel","Channel width"):
            current[key.lower()]=value
    return rows
