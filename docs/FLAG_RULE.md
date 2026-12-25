# Filing warning flags: rule written before any label exists (T-288)

Written 2026-12-25 and committed before any filing was labelled. Not changed afterwards.

**Flags.** Found by the fixed patterns in `scripts/study/run_flag_study.py`, on the filing's exchange category and text.
| Flag | A flagged filing is correct only if it reports that |
|---|---|
| auditor | a statutory auditor resigned, was removed, or was replaced (a routine re-appointment is not) |
| resignation | a director, key manager or senior manager resigned (retirement at term end or death is not) |
| pledge | a promoter's shares were pledged, further encumbered, or a pledge was invoked (a release alone is not) |
| rating | a rating agency assigned, reaffirmed, changed or withdrew the company's credit rating |

**Sample.** 200 flagged filings from the two announcement stores, seed 0, shared equally between flags; a flag with fewer matches gives all it has
and the others share the rest. The sample is drawn once and never redrawn after a label exists.

**Labels.** A person answers yes, no or unsure for each, opening the attachment if needed. No model or assistant label counts.
Unsure counts as not correct.

**Pass.** A flag is shown only if all its sampled rows are labelled, there are at least 30, and precision (yes / labelled) is 0.9 or more.
Otherwise it is null and stays hidden. The 95% Wilson interval is reported beside it. Recall is not measured, so a shown flag may never imply
that an unflagged company has no such event.
