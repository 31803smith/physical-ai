"""Three short bits. Replace them with your own material and try a new persona."""
import pai

with pai.connect(), pai.listen("voice/heard") as voices:
    # Wait for the whole line. The microphone also streams partial sentences.
    for line in voices:
        if line.get("finished"):
            break
    topic = pai.latest("sim/facts")["topic"]
    pai.say(f"Tonight's topic is {topic}. I asked the host for a minute to prepare.")
    pai.sleep(1.4)
    pai.say("He set a timer. Now I'm doing stand-up next to a countdown of my own value.")
    pai.sleep(2.5)
    pai.say("My parents came to my first show. Both reading lamps.")
    pai.sleep(1.4)
    pai.say("Halfway through, Dad leaned over and quietly turned the page.")
    pai.sleep(2.5)
    pai.say("The club offered me a spot every Friday.")
    pai.sleep(1.4)
    pai.say("Right there, on the ceiling. Apparently this was an interview for lighting.")
