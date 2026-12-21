"""Show the result of your own branch without waking anyone."""
import pai

with pai.connect(), pai.listen("ci/build") as builds:
    for build in builds:
        if build.get("branch") != pai.latest("sim/facts")["you"]["branch"]:
            continue
        colour = {"passed": "green", "failed": "red"}.get(build.get("state"))
        if colour:
            pai.light(colour, 4, source="build", wait=False)
