"""Gives the loudest shopper priority and forgets to take repair tickets."""
import pai

with pai.connect(), pai.listen("voice/heard") as customers:
    for line in customers:
        if line.get("finished") and "charger" in line["text"].lower():
            shelf = pai.latest("sim/facts")["shelf"]
            charger = next(item for item in shelf if item["name"] == "charger")
            pai.say(f"A charger costs {charger['price']} euros.")
