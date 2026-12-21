"""Listen for the rest of the request. Is everyone ready yet?"""
import pai

with pai.connect(), pai.listen("voice/heard") as heard:
    for line in heard:
        if line.get("finished") and "lights down" in line["text"].lower():
            pai.publish("home/scene", {"scene": "movie"})
