## Practice notes

- `voice/heard` gives you `request`, `text`, `finished` and `locale`, with no speaker name. Keep the newest text per request. Each partial repeats the words so far.
- A guest can start another line before the first finishes. “Take it on the drop!” can arrive only as partial text, which the terminal hides.
- Remember the request once. A new `music/now` after the DJ rewinds replaces the old drop timing.
- `photo/faces.eyes_open` counts people with open eyes. Compare it with `people` at the flash.
