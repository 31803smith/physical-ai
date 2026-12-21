"""Start the first song. Who takes care of the next transition?"""
import pai

with pai.connect(), pai.listen("music/now") as deck:
    for now in deck:
        if now.get("next_cue") == 1:
            first = pai.latest("sim/facts")["crate"][0]
            pai.publish("music/play", {"cue": 1, "title": first["title"]}, latest=True)
