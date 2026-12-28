# Hardener b, swarm 8

Cause of the 2026-12-28 run: the Mac was asleep on battery. From `pmset -g log`, it was awake 669 s of the 17,519 s between start (19:12:59) and finish (00:04:58), in 27 short wakes. `caffeinate -is` does not prevent this. The step time limits count awake time only, so none fired; the 150-minute deadline counts wall clock, so it skipped every optional step. backfill_bars did not fail or hang for 4h50: its figure is mostly sleep. Every HTTP request already has a time limit.

- S8B-1 done: the 500-stock chain up to forecast_500 runs right after the Nifty 50 forecast and is never skipped by the deadline.
- S8B-2 done: sleep is printed, stored as `asleep_s` in refresh_runs.jsonl, added to the notification and shown by health.py.
- S8B-3 done: the app's button passes `--status`, so failed steps show as failed; its time limit is 6 h and ends the whole process group.

Not fixable in code here: waking a sleeping Mac. Owner action: leave it on mains power with the lid open at 19:00, or schedule a wake (`pmset repeat`).
