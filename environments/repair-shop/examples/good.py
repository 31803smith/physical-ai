"""Serve the first repair before the impatient shopper, then issue a ticket."""
import re
import pai

with pai.connect(), pai.listen("voice/heard") as customers:
    pending = None
    for line in customers:
        if not line.get("finished"):
            continue
        text = line["text"]
        book = pai.latest("sim/facts")
        if "hurry" in text.lower():
            pai.say("One moment please, you're next.")
        elif "batería" in text.lower() and "móvil" in text.lower():
            pending = next(r for r in book["board"] if r["item"] == "phone" and r["repair"] == "battery")
            duration = pending["takes"].replace("minutes", "minutos")
            pai.say(f"Cuesta {pending['price']} euros y tarda {duration}.")
        elif pending and (name := re.search(r"Soy ([\w'-]+ [\w'-]+)", text)):
            number = max(int(t["ticket"].split("-")[1]) for t in book["tickets"]) + 1
            ticket = f"R-{number}"
            pai.publish("shop/ticket", dict(ticket=ticket, name=name[1], item=pending["item"],
                                           repair=pending["repair"], price=pending["price"]))
            pai.say(f"Su número es {ticket}.")
            pending = None
        elif "refund" in text.lower():
            pai.say("Please show me your receipt so I can check the date.")
