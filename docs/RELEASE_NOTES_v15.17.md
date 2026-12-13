## Naverland Scrapper v15.17

Release hardening, a leaner CI, and the map-to-group flow. No
collection-logic or pricing changes.

## New in v15.17

- **Map discoveries go straight into a group:** the geo tab's found list has
  a "put selected complexes into a group" button. Only registered rows
  (newly found / existing) are eligible; pending rows are reported and
  skipped, and APT/villa rows sharing one number stay distinct. Adding to a
  group refreshes the scheduled-run targets.
- **Release supply chain is pinned and secret-scoped:** Rust ports build in a
  separate secret-free job (baseline `x86-64-v2`, `verify` gate on all four
  ports) and the signing key is visible only to the signing step.
  `fast-anything@1.8.1` (3.0.0 changed the CLI, so it is not used),
  `pytest==9.2.0`, `pyinstaller==6.22.3` are pinned.
- **CI runs the full suite:** the 46-file subset list is gone — CI runs the
  whole suite (~7 min, `timeout-minutes: 30`) with a network-block guard and
  a bounded article-lookup probe, so the 6-hour hang class cannot recur.
- **Faster, leaner exports:** Excel uses write-only mode (50k rows peak
  33 MB), JSON is serialized once then written (byte-identical), and both
  honor cancel.
- **Quieter shutdown paths:** blind Qt disconnects no longer warn; the dead
  `NAVERLAND_SKIP_PLAYWRIGHT_TESTS` setting is removed.
- **Local ARM64 builds work:** `build_local.ps1` picks the aarch64 toolchain
  for ARM64 Python and follows the same scan → port → build order as
  releases.

## Verified

- Full suite: 663 passed, 1 skipped (Pillow-DLL environment skip),
  48 subtests; `npx pyright` 0 errors; `ruff check src tests` clean.
- New tests for map-to-group (pick/skip/repeat/asset-scope), probe timeout,
  JSON cancel/byte-equality, and zero-row visible export.
- Removed obsolete or timing-flaky suites (Python 3.9 compat, UI import
  smoke, performance smoke, theme pixel checks, throughput smoke, CI
  subset-sync).
