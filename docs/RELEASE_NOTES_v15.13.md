## Naverland Scrapper v15.13 (never published — superseded by v15.14)

The frozen EXE now ships the Rust ports: the v15.12 speedup (1.7× on the
CPU probe) applies to the installed app, not just source runs.

## New in v15.13

- **Rust ports bundled in the EXE:** the 4 verified ports
  (`parse_fin_map_link`, `lz_decompress_from_uri`, `decode_layer_stack`,
  `build_grid_sweep_coords`) are built by `fast-anything build` in CI and
  bundled at `.fast/lib`; the frozen app resolves and loads them.
  Only ports with an enabled swap block are bundled (verified-but-off and
  mismatched ports stay out). Missing binaries still fall back to pure
  Python by design.
- **`--preflight` reports port status:** prints
  `rust_ports: 4/4 active (...)` or `(pure Python fallback)`, so any
  install can be checked with
  `naverland-scrapper-v15.13.exe --preflight` (exit code unchanged).
- **Build script fix:** local builds validate the newest EXE instead of the
  first `naverland*.exe` found, so a stale `dist/` can no longer mask
  a broken build as "Build OK".

## Verified

- Bundle contents inspected in the built archive (4 `.pyd` at `.fast/lib`);
  frozen `__file__` resolution probed with an isolated throwaway build.
- Same-interpreter import check of the bundled binaries; frozen
  `--preflight` exit 0 on onefile and onedir layouts.
- `npx pyright` 0 errors; `test_preflight` 18 passed (new status test
  included); full CI subset green on the underlying code.
