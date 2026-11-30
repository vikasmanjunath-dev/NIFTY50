#!/bin/zsh
# live_check.sh '"data_date":"YYYY-MM-DD"': wait until the live site serves that date. A new deploy takes a while to appear.
want=$1
for attempt in {1..${LIVE_TRIES:-12}}; do
  got=$(curl -fsS "https://nifty-tremor.vercel.app/data/overview.json" | grep -o '"data_date":"[^"]*"' | head -1)
  [[ -n $want && $want == $got ]] && { echo "live check ok: $got"; exit 0; }
  sleep ${LIVE_WAIT:-10}
done
echo "live check failed: want $want, got $got"
exit 1
