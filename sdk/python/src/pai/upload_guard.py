"""Shared with pai's upload commands. Never include matching content in diagnostics."""

import math
import os
import re
from collections import Counter

_TOKEN = re.compile(
    rb"(?<![A-Za-z0-9_])sk[-_][A-Za-z0-9_-]{16,}|(?:AKIA|ASIA)[A-Z0-9]{16}|AIza[\w-]{35}"
    rb"|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[\w]{40,}|ya29\.[\w.-]{24,}"
    rb"|-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"
    rb"|(?i:xi-api-key)[\"']?\s*[:=,]\s*[\"']?[\w+/=-]{12,}"
)
_ASSIGNMENT = re.compile(
    rb"(?i:key|token|secret)[\"']?\s*[:=]\s*[\"']?([\w+/.=-]{20,256})"
)


def _likely_secret(value):
    counts = Counter(value)
    return sum(n * math.log2(len(value) / n) for n in counts.values()) >= 3.5 * len(value)


def credential_error(path, data):
    """Return the first suspicious location, or None. Scan bytes, including binary assets."""
    name = path.encode("utf-8", "replace")
    voice_key = os.environ.get("ELEVENLABS_API_KEY", "").strip().encode()
    if _TOKEN.search(name) or (voice_key and voice_key in name):
        return "***: possible credential in filename. Rename the file before uploading."
    token = _TOKEN.search(data)
    pos = token.start() if token else len(data)
    if voice_key and (offset := data.find(voice_key)) >= 0:
        pos = min(pos, offset)
    for match in _ASSIGNMENT.finditer(data, 0, pos):
        if data[max(0, match.start() - 6):match.start()].lower() == b"cache_" and re.fullmatch(rb"[a-fA-F0-9]{64}", match[1]):
            continue
        if _likely_secret(match[1]):
            pos = match.start()
            break
    if pos == len(data):
        return None
    line = data.count(b"\n", 0, pos) + 1
    safe = "***" if _ASSIGNMENT.search(name) else path
    return f"{safe}:{line}: possible credential (***), read it from an environment variable instead."
