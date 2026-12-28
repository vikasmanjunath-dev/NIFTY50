# Hardener b, swarm 8

Cause of the 2026-12-28 run: the Mac was asleep on battery. From `pmset -g log`, it was awake 669 s of the 17,519 s between start (19:12:59) and finish (00:04:58), in 27 short wakes. `caffeinate -is` does not prevent this. The step time limits count awake time only, so none fired; the 150-minute deadline counts wall clock, so it skipped every optional step. backfill_bars did not fail or hang for 4h50: its figure is mostly sleep. Every HTTP request already has a time limit.

