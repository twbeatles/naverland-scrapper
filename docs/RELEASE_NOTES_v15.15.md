## Naverland Scrapper v15.15

Two audit-driven fix rounds: scheduled-run policy, data-path safety, and a
second pass over performance, portability, and small robustness gaps. No
collection-logic or pricing changes.

## New in v15.15

- **Scheduled runs stop retry-spamming a failed slot:** persistent failures
  (empty group, missing housing/asset-type selection, no trade type) now
  record the slot, so the 10-minute catch-up window no longer retries every
  minute. Transient "another crawl is running" keeps retrying with a
  120-second backoff. A trade-type pre-check prevents modal popups during
  unattended runs, and the schedule tab shows a skip summary until the next
  successful start.
- **Data path is validated fail-fast:** a bad `NAVERLAND_DATA_DIR` (file
  path, uncreatable directory) aborts startup with exit code 2 and a clear
  message instead of scattering data. `--preflight` additionally probes
  directory writability, and boot cleans up stale `*.tmp` left by crashed
  exports/updates.
- **Installable on Windows ARM64:** `cryptography` pins are split by
  platform marker (`>=50.0.2` elsewhere, `>=46` on Win-ARM64 where 50.x
  ships no wheel), and the pin test evaluates markers.
- **Cheaper settings writes:** rapid `settings.update()` calls (e.g.
  dragging schedule spinboxes, measured ~2.7 ms each with fsync) are
  coalesced over 250 ms and flushed on shutdown; `get()` semantics unchanged.
- **Portability fix:** `winreg` import is guarded, so non-Windows interpreters
  can import `helpers` (registry lookups simply yield nothing there).
- **Small robustness:** `logs/` probe JSONs (`live-smoke-*`, `perf_*`,
  `smoke_*`) are now covered by the 30-day cleanup; complex IDs are
  digit-validated on every entry path; browser links with missing IDs no
  longer open blank tabs.

## Verified

- Focused suites for every fix (schedule slot policy, paths, entry, pins,
  complex-id validation, settings coalescing, winreg-less import, log
  cleanup, browser guards) plus neighbors: 144 passed + 45 subtests in one
  run, UI wiring schedule/restore subset 25 passed, geo wiring 10 passed.
- `npx pyright` 0 errors; `ruff` clean on all touched files
  (12 pre-existing findings in untouched `fin_land_codec.py`/`map_geometry.py`
  left alone); `compileall` + `git diff --check` clean.
- Full app test suite was last run green on v15.14-era code per
  `docs/AUDIT_FIXES_2026-10-18.md`; this release re-ran the affected and
  adjacent suites listed above rather than the whole ~5-minute suite.
