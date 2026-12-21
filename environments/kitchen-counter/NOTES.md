## Practice notes

- `air/state.smoke` can turn true before the camera shows what is burning. Warn about smoke immediately, then check the next `camera/caption.text` for the source.
- Keep listening after the air clears. A second incident can have a different cause.
- Use `sim/clock.s` for elapsed cooking time. The clock speeds up and slows down while both timers run.
- The starter treats “done” as a question. Sam can also be telling you a step is complete.
