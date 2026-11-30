#!/bin/zsh
# Refresh data, export the static snapshot, deploy it. Run daily by the desktop app scheduled task "nifty-tremor-daily-publish".
set -eo pipefail
cd "${0:A:h}/.."
echo "== $(date)"
# The site is built from this folder: never publish work that is not committed, or code whose tests fail.
dirty=$(git status --porcelain)
[[ -z $dirty ]] || { echo "not publishing: uncommitted changes:"; echo "$dirty" | head -10; exit 1; }
python3 -m pytest -q -p no:warnings || { echo "not publishing: tests fail"; exit 1; }
python3 scripts/daily_refresh.py --wait
# The replayed-year figures take about 4 minutes: redo them weekly, and never let them stop the publish.
[[ -n $(find data/processed/replay_recent.json -mtime -7 2>/dev/null) ]] || python3 scripts/replay_recent.py || echo "replay failed; keeping the previous figures"
python3 scripts/export_static.py
vercel deploy dist/nifty-tremor --prod --yes >/dev/null
echo "published $(date)"
# Fail loudly if the live site is not serving the data just exported.
want=$(grep -o '"data_date":"[^"]*"' dist/nifty-tremor/data/overview.json | head -1)
scripts/live_check.sh "$want"
