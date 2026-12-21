"""Wait for one uninterrupted minute of crying on the bedroom clock."""
import queue
import pai

events = queue.Queue()
with pai.connect():
    monitor = pai.subscribe("baby/monitor", lambda m: events.put(("sound", m["sound"])))
    clock = pai.subscribe("sim/clock", lambda m: events.put(("time", m["s"])))
    tracker = pai.subscribe("sleep/tracker", lambda m: events.put(("bed", m)))
    crying = False
    since = side = None
    while True:
        kind, value = events.get()
        if kind == "sound":
            crying = value == "cry"
            if not crying:
                since = None
        elif kind == "bed":
            if side and value["side"] == side and value["state"] == "asleep":
                pai.publish("home/lights", {"where": "hall", "level": 0}, latest=True)
                side = None
        elif crying:
            if since is None:
                since = value
            if (value - since) % 86400 >= 60:
                facts = pai.latest("sim/facts")
                parent = "jo" if "jo" in facts["turn"].lower() else "you"
                left = "jo" if "jo" in facts["beds"].lower().split("left")[0] else "you"
                side = "left" if parent == left else "right"
                pai.publish("home/lights", {"where": "hall", "level": 1}, latest=True)
                pai.publish("bed/buzz", {"side": side}, latest=True)
                crying = False
                since = None
