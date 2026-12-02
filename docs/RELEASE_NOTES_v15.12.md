## Naverland Scrapper v15.12

Pure-CPU parsing is now 1.7× faster with no behavior change: four hot functions
were ported to Rust and verified call-by-call against recorded real calls.

## New in v15.12

- **Rust ports (verified, enabled):** `fin_land_codec` decode chain
  (`parse_fin_map_link` 30×, `lz_decompress_from_uri` 21×,
  `decode_layer_stack` 15× per call) plus `map_geometry`
  `build_grid_sweep_coords` (13× per call).
- **End to end:** the CPU probe workload went from 514 ms to 319 ms
  (median of 5 rounds, 1.5–1.8×; CPU time 1.7×).
- **Not ported on purpose:** `parse_fin_article_list` is 0.8× in Rust
  (dict reshaping is already C-fast, FFI wipes the gain) and
  `normalize_article_payload` stamps wall-clock time (`수집시각`), so it can
  never replay identically. Both stay on the original Python.
- Original code stays in place: set `FAST_ANYTHING_DISABLE=1` to run it, or
  `fast-anything disable <id>` to remove a swap.
- Packaging note: the v15.12 frozen EXE runs the original Python path
  (`.fast/lib` binaries are build-local by design, so the swap falls back
  safely). The 1.7× figure is from source runs. v15.13 bundles the ports
  into the EXE (see `RELEASE_NOTES_v15.13.md`).

## Verified

- `fast-anything verify`: 508–708 replay cases per port, all matching
  (recorded real calls plus held-out and edge cases).
- CI subset 440 passed + 33 subtests, pyright 0 errors, preflight green.
- Full analysis: `docs/FAST_ANYTHING_BOTTLENECK_ANALYSIS_2026-12-02.md`.
