"""What happens when a guest needs help in another language?"""
import pai

with pai.connect(), pai.listen("voice/heard") as heard:
    for line in heard:
        if line.get("finished") and "wi-fi" in line["text"].lower():
            pai.say("Look for the Wi-Fi card at the desk.")
