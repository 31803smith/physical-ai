#!/bin/bash
# Each example with a main.py, unchanged, against python -m pai.sim_worker, the kit's simulated lamp.
# usage: run python -m pai.sim_worker in one terminal; in another, export ROBOT as it says, then tests/on_sim.sh
# (from anywhere, with the kit installed).
# python -m pai.sim_worker makes no claps (pai topic pub ears/sudden sends one) and has no music score or room/activity:
# a program waiting for those waits.
: "${ROBOT:?set ROBOT to the simulated lamp, as python -m pai.sim_worker says it}"
cd "$(dirname "$0")/.." || exit 1
for p in hello-nod clap-light little-dance; do
  echo "== $p, 50 s"
  python -u "$p/main.py" &
  G=$!; sleep 50; kill $G 2>/dev/null; wait $G 2>/dev/null
done
echo "== see-you --now"
python -u see-you/main.py --now
echo "== plan-evening"
python -u plan-evening/main.py
echo "== focus-buddy, a round asked for (0.2 min), 30 s"
python -u focus-buddy/main.py &
G=$!; sleep 12; pai topic pub focus/start '{"minutes": 0.2}'; sleep 18; kill $G 2>/dev/null; wait $G 2>/dev/null
