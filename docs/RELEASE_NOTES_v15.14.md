## Naverland Scrapper v15.14

The frozen EXE now ships the Rust ports: the v15.12 speedup (1.7× on the
CPU probe) applies to the installed app, not just source runs.

(v15.13 was tagged but its Release run failed before publishing anything —
`fast-anything build` sees only ports listed in the machine-local
`.fast/state.json`, which fresh clones don't have. v15.14 fixes the
workflow to re-record the enabled ports first. No product code changed
between the tags.)

## New in v15.14

- **Rust ports bundled in the EXE:** the 4 verified ports
  (`parse_fin_map_link`, `lz_decompress_from_uri`, `decode_layer_stack`,
  `build_grid_sweep_coords`) are re-recorded (`scan` + `port`) and built by
  `fast-anything build` in CI, then bundled at `.fast/lib`; the frozen app
  resolves and loads them. Only ports with an enabled swap block are
  bundled (verified-but-off and mismatched ports stay out). Missing
  binaries still fall back to pure Python by design.
- **`--preflight` reports port status:** prints
  `rust_ports: 4/4 active (...)` or `(pure Python fallback)`, so any
  install can be checked with
  `naverland-scrapper-v15.14.exe --preflight` (exit code unchanged).
- **Build script fix:** local builds validate the newest EXE instead of the
  first `naverland*.exe` found, so a stale `dist/` can no longer mask
  a broken build as "Build OK".
- **Workload path fix:** `.fast_probe_workload.py` no longer hardcodes a
  machine path; it anchors `src/` to its own location, so CI scans the
  checkout instead of silently falling back to nothing portable.

## Verified

- CI sequence (`scan` → `port` ×4 → `build`) reproduced in an isolated
  directory: 4 `.pyd` built from the committed sources; `port` verified
  not to touch `src/lib.rs`.
- Bundle contents inspected in the built archive (4 `.pyd` at `.fast/lib`);
  frozen `__file__` resolution probed with an isolated throwaway build.
- Same-interpreter import check of the bundled binaries; frozen
  `--preflight` exit 0 on onefile and onedir layouts.
- `npx pyright` 0 errors; `test_preflight` 18 passed (new status test
  included); full CI subset green on the underlying code.
