## Practice notes

- Run `--variation 0` before 5. Save the visitors you actually badged beside `main.py`. The appointments list alone cannot tell you who came.
- Each `pai env test` starts a new program. `pai env check` runs each example in a fresh directory without earlier admissions.
- In 5, include the new arrival and remove names from `lobby/gates` when `event` is `out`. Staff badges do not count.
- The fire drill sends `building/alarm` with `kind` set to `drill`.
- The starter matches names alone. Compare each booking’s `day` with `today` before printing a badge.
