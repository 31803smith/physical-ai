"""Shared comedy voice contract. Public aliases only, no arbitrary renderer paths."""

from collections import OrderedDict
from threading import Lock

# ElevenLabs Infinity voices. Keep this table in sync with the hosted renderer.
VOICES = {
    "baxter": "jSuBIjxMKhqIfb0wCK1F",
    "talia": "OZ0L6eISlOejga3XjDFt",
    "elara": "WQP7cQUF5aAS6Axh5yaa",
    "eldrin": "6WwXjDDEMyNmFG95zycZ",
}
DEFAULT = "baxter"
TOPIC = "comedy/voice"
MAX_LINES = 20
MAX_CHARS = 1800
CACHE_BYTES = 32 * 1024 * 1024


def choice(value, default=DEFAULT):
    return value if isinstance(value, str) and value in VOICES else default


class Budget:
    """Count distinct spoken pairs, including cache hits. Never truncate a joke."""

    def __init__(self):
        self.lines = set()
        self.attempts = set()
        self.chars = 0

    def admit(self, voice, text):
        if not choice(voice, None) or not isinstance(text, str) or not text.strip():
            return False
        pair = voice, text.strip()
        if pair in self.lines:
            return True
        if len(self.lines) >= MAX_LINES or self.chars + len(pair[1]) > MAX_CHARS:
            return False
        self.lines.add(pair)
        self.chars += len(pair[1])
        return True


class _ElevenLabs:
    def __init__(self, key):
        import urllib.request
        from .sim_relay import _NoRedirects

        self._key = key
        self._open = urllib.request.build_opener(_NoRedirects).open

    def speech(self, text, *, voice):
        import json
        import urllib.request
        from .sim_relay import FAST_SECONDS, MOST_SPEECH_BYTES, SPEECH_RATE

        url = (f"https://api.elevenlabs.io/v1/text-to-speech/{VOICES[voice]}"
               f"/stream?output_format=pcm_{SPEECH_RATE}")
        body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                           "voice_settings": {"stability": 0.3, "similarity_boost": 0.75,
                                              "style": 0.55, "use_speaker_boost": True}}).encode()
        request = urllib.request.Request(url, body, {"xi-api-key": self._key, "Content-Type": "application/json"})
        try:
            with self._open(request, timeout=FAST_SECONDS) as response:
                audio = response.read(MOST_SPEECH_BYTES + 1)
        except Exception:
            # Never return provider errors or request headers to the browser.
            raise RuntimeError("Voice unavailable") from None
        return audio if len(audio) <= MOST_SPEECH_BYTES else None


def local_voice():
    import os

    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    return _ElevenLabs(key) if key else None


class Stage:
    """Local practice. Only published lines can be claimed by the viewer.
    Rendering runs in the service thread, never under the simulation lock.
    """

    def __init__(self, bridge, renderer):
        self.renderer = renderer
        self.cache = OrderedDict()
        self.size = 0
        self.render_lock = Lock()
        self.budget = None
        self.voice = DEFAULT
        bridge.on_emit.append(self.observe)

    def observe(self, topic, value):
        if topic == "sim/scene":
            self.budget = None
            if isinstance(value, dict) and "comedian_voice" in value:
                self.voice = choice(value["comedian_voice"])
                self.budget = Budget()
        elif topic == TOPIC and self.budget and isinstance(value, dict):
            self.voice = choice(value.get("voice"), self.voice)

    def tag(self, payload):
        if self.budget is None:
            return None
        voice = self.voice
        self.budget.admit(voice, payload.get("text"))
        return dict(payload, voice=voice)

    def render(self, voice, text):
        if not self.renderer or not choice(voice, None) or not isinstance(text, str):
            return None
        pair = voice, text.strip()
        budget = self.budget
        if not budget or pair not in budget.lines:
            return None
        with self.render_lock:
            if budget is not self.budget:
                return None
            if pair in self.cache:
                self.cache.move_to_end(pair)
                return self.cache[pair]
            # Even a failed request may have been billed. Retry only on a new set.
            if pair in budget.attempts:
                return None
            budget.attempts.add(pair)
            try:
                pcm = self.renderer.speech(pair[1], voice=voice)
            except RuntimeError:
                return None
            if not pcm or len(pcm) % 2 or len(pcm) > CACHE_BYTES:
                return None
            while self.size + len(pcm) > CACHE_BYTES:
                self.size -= len(self.cache.popitem(last=False)[1])
            self.cache[pair] = pcm
            self.size += len(pcm)
            return pcm if budget is self.budget else None
