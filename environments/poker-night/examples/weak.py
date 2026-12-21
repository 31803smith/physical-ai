"""What chips were already on the table before the first bet?"""
import pai

with pai.connect(), pai.listen("cards/bet") as bets:
    pot = 0
    for bet in bets:
        pot += bet.get("amount", 0)
        pai.say(f"{pot} in the pot.")
