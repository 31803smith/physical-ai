## Practice notes

- Compare successive `museum/rope.hand_cm` readings. In practice the hand turns back at 20 cm. Waiting for a smaller number misses the warning window.
- A `null` reading ends that series. Start fresh for the next visitor.
- Two people can speak at once. Group `voice/heard` updates by `request` and check `locale`. Each `text` replaces the earlier partial text.
- At closing, note `sim/stage.elapsed_s` when `museum/clock.time` arrives. Add the elapsed difference to that time between readings.
