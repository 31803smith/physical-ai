"""Announce calendar updates, but ignore the clock, captions and meeting lights."""
import threading

import pai


def announce(update):
    if update.get("event") == "started":
        pai.say("The meeting has started.")


with pai.connect():
    pai.subscribe("work/calendar", announce)
    threading.Event().wait()
