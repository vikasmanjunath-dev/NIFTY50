# 500-track forward record and K-5 recheck (T-306)

Rule: [FORWARD500_RULE.md](../FORWARD500_RULE.md), committed before this report was first produced.
Made by `python3 scripts/study/report_forward500.py` from prices up to 2026-12-24. Hash chain intact: yes.

## Record

- Data dates recorded: 6 (2026-12-16 to 2026-12-24)
- Matured and saved in time: 1 (2026-12-17)
- Matured but saved after the next session opened, excluded (D-015): 1 (2026-12-16)
- Not yet matured (or with no usable price): 4

## Per segment (5-day, forward only)

| Segment | Data dates | Graded forecasts | From | To | AUC | 95% interval | Verdict |
|---|---|---|---|---|---|---|---|
| large | 1 | 45 | 2026-12-17 | 2026-12-17 | - | - | not yet |
| mid | 1 | 145 | 2026-12-17 | 2026-12-17 | - | - | not yet |
| small | 1 | 248 | 2026-12-17 | 2026-12-17 | - | - | not yet |

An AUC is shown from 20 matured data dates and judged from 60. Forecasts on nearby dates share outcome days, so many stocks on few dates are not much evidence.

## K-5

**Not judged on forward data: 1 matured in-time data date(s), 60 needed.** The last verdict stands (history, `reports/vol_unseen.json`, T-137 and T-154): no segment removed.

| Segment | History AUC on unseen stocks, 2022 to 2025 | 95% interval |
|---|---|---|
| large | 0.674 | 0.650 to 0.695 |
| mid | 0.662 | 0.638 to 0.680 |
| small | 0.657 | 0.635 to 0.673 |
