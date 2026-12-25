# Scheduled jobs

Install one with `cp scripts/launchd/<name>.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/<name>.plist`.

| Job | Runs |
|---|---|
| `com.stm.daily-refresh` | weekdays 19:00: the daily refresh |
| `com.stm.catch-up` | at login: the refresh, only if the last weekday has no forecast and the next open has not passed |
| `com.stm.preopen` | the pre-open list |
| `com.stm.intraday-shakedown` | the intraday shakedown |

## Wake the Mac for the evening run

launchd cannot wake a sleeping Mac. The owner sets the wake once (needs an administrator password; on a laptop it applies on power):

```bash
sudo pmset repeat wakeorpoweron MTWRF 18:55:00
```

`python3 scripts/health.py` reports whether it is set.
