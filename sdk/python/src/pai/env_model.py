"""In-memory model response for a loopback viewer. Never stage geometry on disk."""


def response(headers, port, kind):
    host = f"127.0.0.1:{port}"
    reply = {"Cache-Control": "private, no-store", "Cross-Origin-Resource-Policy": "same-origin",
             "X-Content-Type-Options": "nosniff", "Content-Type": "text/plain; charset=utf-8"}
    if (kind != "reachy-mini" or headers.get("Host") != host
            or headers.get("Origin", "http://" + host) != "http://" + host
            or headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"):
        return 404, reply, b"Not found"
    try:
        from .reachy_viewer import payload
        body = payload()
    except (OSError, ImportError, ValueError):
        return 404, reply, b"Reachy Mini needs Python 3.11 to 3.13. The lamp works on Python 3.10 to 3.13. Python 3.14 supports the lamp without physics. Install 'physical-ai-sdk[reachy]' and reopen the environment."
    return 200, {**reply, "Content-Type": "application/octet-stream"}, body
