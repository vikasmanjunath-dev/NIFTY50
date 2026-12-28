# Owner handover (2026-12-26)

What only you can do. Dates are from goals.md and PLAN.md; "none" means no date is written there.

## Read
| What | Where | By |
|---|---|---|
| What may and may not be claimed | [NOT_MEASURED.md](../NOT_MEASURED.md) | before showing anyone |
| Yahoo and NSE terms, as quoted (T-326) | [SECURITY.md](../SECURITY.md), Source terms | none; before the next publish is safest |

| The rewritten guide, with your own numbers (T-293) | the Guide page in the app | none |

## Label
| What | How | By |
|---|---|---|
| 200 filing flags (T-288) | `human_label` column of `reports/flag_sample.csv` (none filled), then `python3 scripts/study/run_flag_study.py` | none |
| Search relevance, at least 120 of 720 (T-290) | `python3 scripts/oneoff/label_cli.py`, then `scripts/oneoff/human_agreement.py` | none |

## Decide
| What | By |
|---|---|
| Public copy: keep, shrink or remove (T-331, depends on T-326) | 2027-10-29 (M37) |
| Make one branch the main one (main is behind `build-loop-2026-12-25`) | none; soon |
| Fetch upcoming board meetings and next year's ex-dates (B-305, B-306): held back because they change forward-test inputs (commit 3a80626) | none; until then not fetched |

## Do
| What | By |
|---|---|
| Answer the six questions unaided, [QUESTION_SHEET.md](../QUESTION_SHEET.md) (T-238). Two failures mean cutting to the panels you used (K-10) | 2027-04-23 |
| Note real questions for two weeks in `data/processed/diary.md` (T-261); read one mix report (T-262): `python3 scripts/oneoff/mix_mock.py INFY:100000 TCS:50000` with your own holdings, then open `data/processed/mix_mock.md` | diary: week of 2027-01-11; report: week of 2027-02-15 |
| Run `python3 scripts/record_index_range.py` after each evening refresh, or ask for it to be added as a refresh step; nothing schedules it, so no rows accrue (F-308) | before each next open |
| Restore the encrypted backup on a second machine (T-218, T-329), then quarterly. Keep the passphrase somewhere other than this Mac | none for the first; four drills by 2027-12-31 |
| Two other people answer the six questions (T-299) | 2027-09-24 |
| Written view from a qualified adviser before others use the risk figures (T-327) | 2027-10-29 |
| Set the wake time for the evening run ([launchd README](../../scripts/launchd/README.md)); check with `python3 scripts/health.py` | now |

## Dates that run by themselves
2027-01-31: at least 30 timely forecast dates, or feature work stops (K-2; `python3 scripts/forward_report.py`). 2027-03-31: verdict on S-1 and K-1.
