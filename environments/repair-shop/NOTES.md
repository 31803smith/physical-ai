## Practice notes

- Keep arrival order separate from speaking order. `camera/caption.text` can tell you who speaks next even when someone jumps the queue.
- `voice/heard` sends `request`, `text`, `finished` and `locale`. Group partial text by request. The number identifies a line, not a customer.
- Keep the order open until the customer settles on the items. A correction can replace the whole order.
- `shop/clock.time` uses HH:MM:SS. The clock can jump from morning to late afternoon and send more readings near closing.
