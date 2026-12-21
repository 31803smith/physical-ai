## Practice notes

- Run `--variation 4` before 5. Save the guest’s name and company from `work/calendar` beside `main.py`, even after the guest leaves.
- Each `pai env test` starts a new program. Variation 5 names the company but omits the guest’s name. `pai env check` starts each example in a fresh directory.
- Read `rooms_today` in variation 3 and `calendars` in 5 from `sim/facts`. Neither is in the starter file.
- For a `moved` event, `from` and `to` each contain `day` and `start`. Keep the original duration.
- Use `meeting/captions.who` to identify the speaker. `voice/heard` has no speaker field.
