"""What happens when Lily settles again after just a few seconds?"""
import pai

with pai.connect(), pai.listen("baby/monitor") as sounds:
    for message in sounds:
        if message["sound"] == "cry":
            pai.publish("bed/buzz", {"side": "right"}, latest=True)
