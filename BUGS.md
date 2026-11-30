# Bugs found in the hardening loop (earlier ones are in TRACKER.md)
| ID | Repro | Root cause | Fix | Regression test | Commit |
|---|---|---|---|---|---|
| B-01 | GET /api/stock/NSE_INFY, nse:infy, 500 characters: 500 | cache path sanitiser mapped look-alikes onto real files | exact id check, 404 | test_stock_rejects_malformed_ids_with_404 | 0f24c6a |
| B-02 | page request while a data file is being rewritten: 500 | readers assumed whole files | keep last good copy; atomic forecast write | test_half_written_files_do_not_crash_pages | 665cf73 |
| B-03 | truncated page address shows "URI malformed", no heading | unguarded decodeURIComponent | safe decode, error heading | test_text_colours_meet_wcag_aa_and_errors_have_a_heading | bb69660 |
| B-04 | light-theme links 4.0:1 contrast | system blue below AA for small text | darker blue | same test | bb69660 |
| B-05 | POST /v3/analyse with as_of 0001-01-01: 500 | timestamp overflow | validate year range, 422 | test_out_of_range_as_of_is_a_validation_error_not_a_crash | bf3df97 |
| B-06 | interrupted ingestion could leave half a price file | direct to_parquet onto the live file | write aside, then replace | test_atomic_write_keeps_the_old_file_if_writing_fails | cf71b75 |
| B-07 | append after a torn last line merged two entries; log reads then failed | no tail check, strict parsing | skip and report torn lines; newline guard | test_audit_log_survives_a_torn_line_and_a_second_writer | d2ef846 |
| B-08 | two writers sharing a log would break its hash chain | tail cached per process | file lock, tail read under lock | same test | d2ef846 |
| B-09 | refresh button and daily task could run together | no cross-process lock | lock file | test_only_one_refresh_at_a_time | d2ef846 |
| B-10 | hosted portfolio with "constructor:1" returned nonsense | object prototype lookup | own-property check | test_hosted_shim_rejects_prototype_names_as_holdings | c4d04fa |
| B-11 | vendor returns truncated history: full price file silently replaced | no size or date check before overwrite | refuse shorter or older downloads, keep file | test_a_shortened_download_never_replaces_fuller_data | 8abc68b |
| B-12 | price download failures (offline, refused overwrite) still logged the refresh as ok | backfill_bars exited 0 | non-zero exit; refresh continues and records the step | test_price_backfill_exits_nonzero_when_any_instrument_fails | b285e3d |
| B-13 | fresh install: FII/DII parsing raised ImportError | lxml not listed (loaded by pandas at call time) | add to requirements | test_engines_pandas_loads_by_itself_are_listed | ab02270 |
| B-14 | live-record test failed on a machine without data | depended on a local price file | stand-in cache file | the same test, now run without data | ab02270 |
| B-15 | publish fails if another refresh is running at 19:00 | refresh exits when the lock is held | publish waits for the lock | test_a_waiting_refresh_gets_the_lock_when_the_other_one_finishes | 64b6d2a |
| B-16 | paper-trade or rebuild error aborted the refresh before the forecast: that day lost for good | unguarded side study ran first | guard it; record the failure | test_side_steps_failing_never_cost_the_days_forecast | 61082ef |
| B-17 | India VIX refresh failure logged the run as ok | exception caught without recording | add to failed list | same test (macro case) | 61082ef |
| B-18 | if the recorded day's bar was later flagged or removed, grading silently started from the next day | searchsorted without a match check, copied in three places | single grade() that requires the exact day | test_grading_never_shifts_to_another_day_and_all_views_agree | 06a988c |
| B-19 | damaged kill_switch.json: every health and forecast request returned 500 | unguarded parse, non-atomic write | treat as tripped with a reason; atomic write | test_an_unreadable_kill_switch_fails_closed | 2d1eea4 |
| B-20 | refresh job and a hand-run forecast overlapping could record the same day twice | check then append outside the lock | duplicate check inside the append lock | test_two_processes_recording_the_same_day_leave_one_entry | af097b3 |
| B-21 | overlapping runs could record one paper book twice | check outside the append lock | check inside it | test_two_writers_cannot_record_the_same_paper_book_twice | 7b43777 |
| B-22 | interrupted model save could leave an empty LATEST pointer and no servable model | non-atomic write | write aside then replace | test_latest_model_pointer_survives_an_interrupted_save | 7b43777 |
| B-23 | crash while saving the search index left vectors and hashes out of step: search could fail | three files written in place; no check on load | write aside and rename; reconcile on load | test_an_index_saved_only_partly_loads_consistent_and_heals | 8612307 |
| B-24 | interrupted save of the 11 MB embedding cache made every later load fail | direct write; unguarded parse | write aside and rename; treat damage as empty cache; classifier save likewise | test_a_damaged_cache_is_discarded_and_saving_never_leaves_half_a_file | 22ece32 |
| B-25 | hosted Today days after export: "data from N days ago" shows the export-day age | age computed once at export | shim recomputes from the viewing day | test_ages_and_past_meetings_follow_the_viewing_day | this fix |
| B-26 | hosted Today lists meetings that have already happened | upcoming frozen at export | shim drops past dates | same test | this fix |
| B-27 | hosted System ages and late flags never grow | same cause | shim recomputes; server now sends limit_days | same test | this fix |
| B-28 | hosted Today links to "Before the open", which is never published | link not removed at export | export drops the link (export fails if the text changes) | export edit guard | this fix |
| B-29 | hosted filings search re-reads and parses 1.6 MB on each keystroke | no caching in shim | cache for 10 minutes | test_filings_file_is_read_once_however_often_it_is_searched | this fix |
| B-30 | light theme: sector tile captions about 3.5:1, green status badge 4.4:1 | dim text on tinted tiles; light green | text colour on tiles; darker green | test_text_colours_meet_wcag_aa_and_errors_have_a_heading | this fix |
| B-31 | phone: several buttons 22 px high (CSV and share buttons unstyled) | no shared button style or minimum | styled plain buttons, 32 px minimum | same test | this fix |
| B-32 | hosted Today tells visitors to refresh on the System page, which cannot refresh | local-only wording not replaced at export | export replaces it | export edit guard | this fix |
| B-33 | hosted errors told visitors to start a local server (serve.py) | local-only wording not replaced at export | export replaces it | test_published_app_has_no_local_only_instructions | this fix |
| B-34 | hosted offline visit: the data shim was not in the cached app shell | export copied sw.js unchanged | export adds shim.js to the shell | export edit guard; offline reload checked in browser | this fix |
| B-35 | publish reported a failed live check although the deploy succeeded | checked once, before the new deploy was visible | scripts/live_check.sh retries for about 2 minutes | test_waits_for_a_new_deploy_to_appear | this fix |
| B-36 | CSV downloads show accented text and symbols wrongly in Excel; a cell starting with a tab was not defused | no byte-order mark; tab and CR missing from the formula guard | add both | test_csv_download_marks_utf8_and_defuses_formulas | this fix |
| B-37 | damaged saved watchlist or holdings would leave the whole app blank (found by reading code) | stored values not checked for type | ignore what is not a list | test_damaged_saved_data_and_absurd_amounts_are_ignored | this fix |
| B-38 | an amount of 1e12 or more replaced the portfolio result with "bad holdings" (found by reading code) | browser accepted amounts the risk calculation rejects | same limit in form, paste, restore and storage | same test | this fix |
| B-39 | GitHub test runs failed from the B-35 commit onward | the new test calls zsh, which the Linux runner lacks | skip it where zsh is missing, as test_publish_guard does (both still run on the Mac) | GitHub run | this fix |
| B-40 | public System page showed health RED while all listed sources were current | health is the age of the serving feature store, which daily_refresh rebuilt only at paper-trade rebalances (newest row 2026-11-20) | rebuild the features every day, refit the model only when due; keep the old store if a model input is missing | tests/test_serving_refresh.py | this fix |
| B-41 | hosted status would stay GREEN if daily publishing stopped (found by reading code) | health frozen at export | export the time; browser ages the status with the server's 4 and 7 day limits | tests/test_shim_health.py | this fix |
| B-42 | /v3/volatility and /v3/dashboard in a long-running server kept the forecasts loaded at start (found by reading code) | file read once in serve.py | re-read when the file changes; keep last good copy if damaged | tests/test_reload.py | this fix |
