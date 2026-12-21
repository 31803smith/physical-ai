"""A quick snapshot. Who was outside the frame?"""
import pai

with pai.connect(), pai.listen("voice/heard") as heard:
    for line in heard:
        if line.get("finished") and "photo" in line["text"].lower():
            pai.publish("photo/take", {"photo": "snap.jpg"}, latest=True)
