"""Which of these failures actually belongs to you?"""
import pai

with pai.connect(), pai.listen("ci/build") as builds:
    for build in builds:
        if build.get("state") == "failed":
            pai.say("Your build failed.")
