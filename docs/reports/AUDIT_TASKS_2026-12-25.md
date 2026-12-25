# Audit tasks, 2026-12-25

Audit of existing code; separate from the run queue. Status: blank = open, ok = checked and holds, fixed, or finding.

## Intraday data (fetch, clean, store)

| ID | Check | Result |
|---|---|---|
| AT-01 | fetch: a symbol missing from a reply is counted and reported | |
| AT-02 | save: month merge is atomic and leaves no .tmp on failure | |
| AT-03 | save: a re-fetched bar with volume 0 never replaces a stored non-zero volume (B-94 family) | |
| AT-04 | clean: NaN price or negative volume rejected | |
| AT-05 | complete_only: forming bar dropped at the exact boundary | |
| AT-06 | backfill and intraday fetch share one normalise | |
| AT-07 | quality check flags missing slots and duplicates | |
| AT-08 | tags: special sessions and half days handled | |

## Features

| ID | Check | Result |
|---|---|---|
| AT-09 | patterns: no look-ahead on real bars for every detector | |
| AT-10 | state: no look-ahead on real bars | |
| AT-11 | trend: no look-ahead on real bars | |
| AT-12 | vwap: zero-volume session gives blank, not division error | |
| AT-13 | volume profile: NaN/zero history handled | |
| AT-14 | spikes: zero median volume handled | |
| AT-15 | opening range: missing 09:15 bar handled | |
| AT-16 | breadth: empty table handled | |
| AT-17 | play: unknown symbol and empty day handled | |
| AT-18 | costs: negative, zero and NaN inputs refused | |
| AT-19 | context flags: blank inputs stay blank | |

## Forward ledger

| ID | Check | Result |
|---|---|---|
| AT-20 | record refuses a snapshot recorded after outcomes are knowable | |
| AT-21 | record refuses a future or non-trading day | |
| AT-22 | grade is idempotent | |
| AT-23 | tampered line is detected by verify | |
| AT-24 | half-written last line does not crash readers | |
| AT-25 | concurrent writers cannot fork the chain | |
| AT-26 | scorecard with no grades returns no NaN | |
| AT-27 | shakedown log is bounded in size | |
| AT-28 | close catches up every ungraded day | |

## Web client

| ID | Check | Result |
|---|---|---|
| AT-29 | every dynamic string goes to textContent, never innerHTML | |
| AT-30 | every fetch handles non-200, timeout and bad JSON | |
| AT-31 | service worker shell list matches files on disk | |
| AT-32 | each route: desktop render, no console error | |
| AT-33 | each route: 375px, no horizontal overflow | |
| AT-34 | each route: one h1, labelled inputs, named buttons | |
| AT-35 | keyboard: all controls reachable, focus visible | |
| AT-36 | dark and light contrast at least 4.5:1 for text | |
| AT-37 | reduced motion honoured | |
| AT-38 | unknown route and unknown symbol show a message | |
| AT-39 | offline or API down shows a message, not a blank page | |
| AT-40 | stale data is labelled with its date | |

## Server surface (files I may test, not edit)

| ID | Check | Result |
|---|---|---|
| AT-41 | foreign Host refused | |
| AT-42 | path traversal refused | |
| AT-43 | security headers on every response type | |
| AT-44 | oversized and malformed query strings give 4xx, never 5xx | |
| AT-45 | CSV exports neutralise formula cells | |
| AT-46 | loopback binding only | |
| AT-47 | p95 latency per endpoint | |

## Publish and privacy

| ID | Check | Result |
|---|---|---|
| AT-48 | static export contains no intraday data (D-014) | |
| AT-49 | static export contains no holdings, ledger, tokens or home paths | |
| AT-50 | static shim covers every route the client calls | |
| AT-51 | live_check verifies data date, not just HTTP 200 | |
| AT-52 | git history and tree hold no secrets | |
| AT-53 | ignored files really are ignored | |

## Data layer (daily)

| ID | Check | Result |
|---|---|---|
| AT-54 | adjust: split and bonus factors applied once | |
| AT-55 | universe500: duplicate or blank symbol rejected | |
| AT-56 | bhav500: partial or HTML download rejected | |
| AT-57 | store: interrupted write keeps the old file | |
| AT-58 | ingest: future-dated and duplicate rows rejected | |
| AT-59 | temporal: as-of reads never return later knowledge | |

## Tests and hygiene

| ID | Check | Result |
|---|---|---|
| AT-60 | full suite run twice in random order passes | |
| AT-61 | no test writes inside data/ | |
| AT-62 | no test reaches the network | |
| AT-63 | unused functions and dead files listed | |
| AT-64 | slowest 10 tests listed, any over 10s cut | |
| AT-65 | python warnings from own code removed | |
| AT-66 | scripts that need arguments print usage on --help | |
