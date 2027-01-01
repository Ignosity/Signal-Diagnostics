"""One bounded DNS record query over a user-selected transport."""
import http.client
import ipaddress
import secrets
import socket
import ssl
import struct
import time
from urllib.parse import urlsplit
from diagnostics import dns_name, dns_header, receive_exact

TYPES = {"A":1,"AAAA":28,"MX":15,"TXT":16,"SRV":33,"CNAME":5,"PTR":12}


def records(data):
    """Send one selected DNS record query using UDP, TCP, DoH or DoT.

    Returns parsed owners, values, TTLs, latency and resolver flags. The AD flag reports resolver state.
    """
    kind,transport = data["type"], data["transport"]
    domain = data["host"].strip().rstrip(".")
    if kind == "PTR":
        try:
            domain = ipaddress.ip_address(domain).reverse_pointer
        except ValueError:
            pass
    labels = [label.encode("idna") for label in domain.split(".")]
    if any(not label or len(label)>63 for label in labels) or sum(map(len,labels))+len(labels)>254:
        raise ValueError("Invalid DNS record name.")
    question = b"".join(bytes([len(label)])+label for label in labels)+b"\0"+struct.pack("!HH",TYPES[kind],1)
    packet = struct.pack("!6H",secrets.randbits(16),256,1,0,0,1)+question
    packet += b"\0"+struct.pack("!HHIH",41,1232,32768,0)
    start = time.monotonic()
    resolver = data["resolver"].strip()
    if transport == "DoH":
        url = urlsplit(resolver)
        if url.scheme!="https" or not url.hostname or url.username is not None or url.password is not None:
            raise ValueError("Enter an HTTPS resolver URL without credentials.")
        connection = http.client.HTTPSConnection(url.hostname,url.port or 443,timeout=5)
        try:
            connection.request("POST",(url.path or "/dns-query")+("?"+url.query if url.query else ""),body=packet,
                               headers={"Content-Type":"application/dns-message","Accept":"application/dns-message"})
            response=connection.getresponse()
            if response.status!=200:
                raise ValueError(f"Resolver returned HTTP {response.status}.")
            reply=response.read(65536)
        finally:
            connection.close()
    else:
        if transport not in ("UDP","TCP","DoT"):
            raise ValueError("Select UDP, TCP, DoH or DoT.")
        port = 853 if transport=="DoT" else 53
        if transport=="UDP":
            ip=ipaddress.ip_address(resolver)
            with socket.socket(socket.AF_INET6 if ip.version==6 else socket.AF_INET,socket.SOCK_DGRAM) as channel:
                channel.settimeout(5)
                channel.connect((resolver,port))
                channel.send(packet)
                reply=channel.recv(65535)
            if dns_header(reply,packet)[0]&0x0200:
                transport="TCP"
        if transport!="UDP":
            with socket.create_connection((resolver,port),timeout=5) as raw:
                channel=ssl.create_default_context().wrap_socket(raw,server_hostname=resolver) if transport=="DoT" else raw
                with channel:
                    channel.sendall(struct.pack("!H",len(packet))+packet)
                    deadline=time.monotonic()+5
                    size=struct.unpack("!H",receive_exact(channel,2,deadline))[0]
                    reply=receive_exact(channel,size,deadline)
    flags,count,_,cursor=dns_header(reply,packet)
    answers=[]
    for _ in range(count):
        name,cursor=dns_name(reply,cursor)
        typ,_,ttl,size=struct.unpack_from("!HHIH",reply,cursor)
        cursor+=10
        end=cursor+size
        if end>len(reply):
            raise ValueError("Incomplete DNS response.")
        raw=reply[cursor:end]
        if typ in (1,28):
            value=str(ipaddress.ip_address(raw))
        elif typ in (5,12):
            value=dns_name(reply,cursor)[0].decode("ascii","replace")
        elif typ in (15,33):
            skip=2 if typ==15 else 6
            value=[*struct.unpack("!"+"H"*(skip//2),raw[:skip]),dns_name(reply,cursor+skip)[0].decode("ascii","replace")]
        elif typ==16:
            value=[]
            i=0
            while i<len(raw):
                length=raw[i]
                if i+1+length>len(raw):
                    raise ValueError("Incomplete TXT record.")
                value.append(raw[i+1:i+1+length].decode("utf8","replace"))
                i+=length+1
        else:
            value=raw.hex()
        answers.append({"owner":name.decode("ascii","replace"),"type":next((k for k,n in TYPES.items() if n==typ),typ),"ttl":ttl,"value":value})
        cursor=end
    return {"resolver":resolver,"transport":transport,"response_code":flags&15,"answers":answers,
            "resolver_authenticated_data":bool(flags&32),"elapsed_ms":round((time.monotonic()-start)*1000,2)}
