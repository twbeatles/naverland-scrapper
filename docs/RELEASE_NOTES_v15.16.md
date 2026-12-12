## Naverland Scrapper v15.16

Python 3.15 is now the single supported runtime, the lint gates are fully
green, and every item of the December 12 feature audit is implemented. No
collection-logic or pricing changes.

## New in v15.16

- **Python 3.15 baseline:** `pyright` targets 3.15, `ruff` pins
  `target-version = "py315"`, and README/setup docs say 3.15. The old
  `sys.version_info` guard in dataclass options is gone.
- **Fully green lint:** the 12 remaining `ruff` findings in untouched
  `fin_land_codec.py`/`map_geometry.py` (one-line multi-imports) are fixed;
  generated `fast-anything` loader shims stay untouched via documented
  per-file ignores.
- **Visible-list export is row-accurate:** rows without article IDs are now
  matched by an on-screen fingerprint (complex/trade/asset/floor/feature/
  collected-at) instead of positional order, so sorted or hidden views export
  exactly what is shown.
- **Run history tells the truth:** executions that write nothing no longer
  report "stats updated"; run rows link back to their per-complex history
  (double-click a run to see the linked count); truncated map scopes are kept
  in the run diagnostics JSON.
- **Schedule UX:** failed saves restore the screen to the stored values
  (no save is triggered by the restore); invalid explicit conditions record
  the slot as `invalid_filter` without popups.
- **Bulk export runs in the background:** saves over 1,000 items move to a
  worker thread with progress, cancel, and completion notice; the tab waits
  for a running export on shutdown instead of aborting Qt.
- **Stable URL-batch test:** the browser fallback lookup is now mocked, so
  unverified rows deterministically default to unchecked.

## Verified

- New suites for export identity keys, worker (success/cancel/error/routing),
  run-history linking and backup round-trip, invalid-filter slots, and
  save-failure restore, plus neighbors.
- `npx pyright` 0 errors; `ruff check src tests` clean; `compileall` clean.
- Full suite: 673 passed, 1 skipped, 1 pre-existing unstable test
  (`test_url_batch_dialog_unverified_defaults_unchecked`) now fixed and
  green across repeats.
