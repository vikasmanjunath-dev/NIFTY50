# Packaging spike: a second user, local only (T-332, 2026-12-25)

## Verdict: NO-GO now
Engineering is small. What blocks it is permission, not packaging.

| Blocker | Why | Who |
|---|---|---|
| source terms | a second user would run the same automated Yahoo and NSE downloads, which both sets of terms forbid on their text ([SECURITY.md](../SECURITY.md)) | owner |
| no written legal position | KR14.3 and R-40 require it before anyone else uses the app (T-327, not done) | owner and adviser |
| no measured fresh install | KR14.2 (≤30 min) has never been timed (T-328, not done) | dev, then a second person |

The tracker asks for T-327 and T-328 before this spike. Neither is done, so the figures below come from reading the repository on the owner's Mac. Nothing was installed on a second machine or account.

## What a second user gets today
| Item | State |
|---|---|
| start | `Nifty Analyser.command` starts the server if the packages are present; no installer |
| Python and packages | 19 pinned requirements, developed on Python 3.12; installed by hand with `pip` |
| data and models | `data/` is not in the repository (about 780 MB on the owner's Mac, including research files): everything must be downloaded or built |
| first-run setup | seven ordered commands in [OPERATIONS.md](../OPERATIONS.md); no `scripts/first_run.py`; time unmeasured |
| scheduled jobs | the four `scripts/launchd/*.plist` files contain the owner's home path and would have to be rewritten |
| Ask page | needs Ollama and a local model; the rest works without it |
| personal data | holdings stay in the browser; do not copy the owner's `data/processed/` (ledgers, usage count) to the other machine |

## Effort if the blockers clear (estimates, not measured)
| Work | Hours |
|---|---|
| `scripts/first_run.py` with resume and clear errors, and its test (T-328) | 8 |
| job files generated for the user's own paths | 2 |
| install page for a non-developer | 2 |
| timed run on a clean account, then fixes | 4 |
| **Total** | **about 16** |

A signed app bundle or installer is not included: it is not needed for one known person, and was not examined.

## Re-open when
Written permission or an adviser's written view covers a second user (T-327), and a clean-account install has been timed (T-328).
