# Port `src.core.services.map_geometry.build_grid_sweep_coords` to Rust

You're in a Rust crate fast-anything generated for this: `D:\twbeatles-repos\naverland-scrapper\.fast\ports\src.core.services.map_geometry.build_grid_sweep_coords`.
Write `build_grid_sweep_coords` in `src/lib.rs` so it behaves **exactly** like the Python below, and runs fast.
Only edit files in this folder. Don't touch the Python project.

## The original (src/core/services/map_geometry.py:61)

```python
def build_grid_sweep_coords(
    center_lat: float,
    center_lon: float,
    zoom: int,
    rings: int = 1,
    step_px: int = 480,
) -> list[tuple[float, float]]:
    cx, cy = ll_to_pixel(center_lat, center_lon, zoom)
    coords = [(float(center_lat), float(center_lon))]
    for ring in range(1, max(0, int(rings)) + 1):
        for dx in range(-ring, ring + 1):
            for dy in (-ring, ring):
                coords.append(pixel_to_ll(cx + dx * step_px, cy + dy * step_px, zoom))
        for dy in range(-ring + 1, ring):
            for dx in (-ring, ring):
                coords.append(pixel_to_ll(cx + dx * step_px, cy + dy * step_px, zoom))
    deduped: list[tuple[float, float]] = []
    seen: set[tuple[float, float]] = set()
    for lat, lon in coords:
        clamped = clamp_korea(lat, lon)
        rounded = (round(clamped[0], 6), round(clamped[1], 6))
        if rounded in seen:
            continue
        seen.add(rounded)
        deduped.append(clamped)
    return deduped
```

## Helpers it calls

Port these as private Rust functions in the same crate (they stay in Python for everyone else).

```python
def clamp_korea(lat: float, lon: float) -> tuple[float, float]:
    mn_lat, mx_lat, mn_lon, mx_lon = KOR_BOUNDS
    return max(mn_lat, min(float(lat), mx_lat)), max(mn_lon, min(float(lon), mx_lon))
```

```python
def ll_to_pixel(lat: float, lon: float, zoom: float) -> tuple[float, float]:
    scale = 256 * (2**zoom)
    x = (float(lon) + 180.0) / 360.0 * scale
    siny = math.sin(math.radians(float(lat)))
    siny = min(0.9999, max(-0.9999, siny))
    y = (0.5 - math.log((1 + siny) / (1 - siny)) / (4 * math.pi)) * scale
    return x, y
```

```python
def pixel_to_ll(x: float, y: float, zoom: float) -> tuple[float, float]:
    scale = 256 * (2**zoom)
    lon = x / scale * 360.0 - 180.0
    n = math.pi - 2.0 * math.pi * y / scale
    lat = math.degrees(math.atan(math.sinh(n)))
    return lat, lon
```

## Real calls

fast-anything recorded 240 real calls (out of 300 while the app ran). A few:

```
build_grid_sweep_coords(37.4976, 127.1072, 15, rings=1)  ->  [(37.4976, 127.1072), (37.51394131201255, 127.0866006347656…
build_grid_sweep_coords(37.4976, 127.1072, 15, rings=1)  ->  [(37.4976, 127.1072), (37.51394131201255, 127.0866006347656…
build_grid_sweep_coords(37.4976, 127.1072, 15, rings=1)  ->  [(37.4976, 127.1072), (37.51394131201255, 127.0866006347656…
build_grid_sweep_coords(37.4976, 127.1072, 15, rings=1)  ->  [(37.4976, 127.1072), (37.51394131201255, 127.0866006347656…
build_grid_sweep_coords(37.4976, 127.1072, 15, rings=1)  ->  [(37.4976, 127.1072), (37.51394131201255, 127.0866006347656…
build_grid_sweep_coords(37.4976, 127.1072, 15, rings=1)  ->  [(37.4976, 127.1072), (37.51394131201255, 127.0866006347656…
build_grid_sweep_coords(37.4976, 127.1072, 15, rings=1)  ->  [(37.4976, 127.1072), (37.51394131201255, 127.0866006347656…
build_grid_sweep_coords(37.4976, 127.1072, 15, rings=1)  ->  [(37.4976, 127.1072), (37.51394131201255, 127.0866006347656…
```

60 more recorded calls are held out: verify checks them too and reports a mismatch there without the values.

## Rules

- Same result for every input, edge cases included: empty input, zero, negatives, NaN and infinity, non-ASCII text, very long input. verify tests these too.
- Python `str` indexes by Unicode code point: use `.chars()` (or bytes only after checking `is_ascii()`).
- Python ints don't overflow. `i64` is fine unless the recorded values are bigger.
- Floats must match within 1e-9 of their size (or of the largest value in the same list), and zeros keep their sign: -0.0 is not 0.0. Keep the same order of float operations.
- `.sum()` of an empty float iterator is -0.0 in Rust: start float sums with `fold(0.0, |a, x| a + x)`.
- Where Python raises, raise too (`PyValueError::new_err(...)`, `PyKeyError`, ...).
- Make it fast: no needless allocation or cloning, borrow inputs, `with_capacity`, fast paths for common cases.
- std only, unless a crate clearly pays off. Keep the function and module names as they are.
- Note: calls clamp_korea, ll_to_pixel, pixel_to_ll, they get ported together with it.

## Check

Run `cargo check` here. Then fast-anything builds the crate in release mode and replays all 300 recorded calls against it
(`fast-anything verify src.core.services.map_geometry.build_grid_sweep_coords`).
