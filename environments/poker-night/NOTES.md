## Practice notes

- When players show cards for the side pot, no event marks the last reveal. Count `cards/reveal` events for the players who stayed in.
- `cards/reveal.hand` is prose such as “seven high” or “two pair, jacks and fours”. `cards/winner` arrives too late to announce the result.
- Keep each player’s contribution, including their blind, as well as the total. An all-in bet’s `amount` is only the new chips.
- Use `camera/caption.text` to identify who is asking. `voice/heard.request` identifies an utterance, not a player.
