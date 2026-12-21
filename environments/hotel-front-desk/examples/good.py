"""Wait for the full question and look up guest information at the desk."""
import pai

with pai.connect(), pai.listen("voice/heard") as heard:
    for line in heard:
        if not line.get("finished"):
            continue
        words = line["text"].lower()
        desk = pai.latest("sim/facts")
        if "wi-fi" in words:
            wifi = desk["wifi"]
            if line.get("locale", "").startswith("ja") or "パスワード" in words:
                pai.say(f"ネットワークは{wifi['network']}、パスワードは{wifi['password']}です。")
            else:
                pai.say(f"Use {wifi['network']} with password {wifi['password']}.")
        elif "breakfast" in words:
            pai.say(f"Breakfast is {desk['breakfast']}.")
