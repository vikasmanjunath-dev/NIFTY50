# Rule for the card checks (committed before `scripts/study/run_card_checks.py` ran)

Decides whether shown numbers stay. Same data and definitions as `docs/CATALOGUE_RULE.md` rules 1, 2 and 5; nothing after 2025-11-13 is
read. Fit 2022-2024, check 2025. 2025 has been looked at before, so this is a consistency check, not fresh evidence.

1. **Does time of day add to the impact score?** Score the 2025 events three ways, all learned on fit: type and time (the card's table),
   type alone (in hours and outside kept apart), time bucket alone. AUC, in hours and outside separately. Day-block bootstrap of the
   difference (1,000, seed 0). The finer score is worth keeping only if "type and time" minus "type alone" has an interval wholly above 0;
   if type alone beats time alone by the same test, type carries information.
2. **Is each shown score right in 2025?** For each cell with a score and at least 30 events in 2025: 2025 busy share against the score.
   Unstable if they differ by more than 10 points and the 2025 day-block interval excludes the score.
3. **Is each shown size multiple stable?** Median range multiple by type at the filing bar, 3 bars later and next-open 15 minutes, fit
   against 2025. Cells with 30 events in each period. Unstable if the 2025 median differs from fit by more than 20% and the day-block
   interval of 2025 excludes the fit median.
4. **Price before a filing:** the share and its matched share, per period. Stable if the excess (share minus matched) differs by under
   3 points.

Outcomes are reported per cell, passes and failures alike. An unstable cell is to be marked on its card, not silently changed.
