"""Play a named request as soon as you hear it. What else needs attention?"""
import pai

with pai.connect(), pai.listen("voice/heard") as heard:
    playlist = pai.latest("sim/facts")["playlist"]
    for line in heard:
        if line.get("finished"):
            for song in playlist:
                if song["title"].lower() in line["text"].lower():
                    pai.publish("music/play", {"title": song["title"]}, latest=True)
                    break
