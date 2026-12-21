"""A simple counter. What happens with half reps and changes of leg?"""
import pai

with pai.connect(), pai.listen("humans/exercise") as moves:
    for move in moves:
        if move.get("phase") == "up":
            pai.say(str(move["rep"]))
