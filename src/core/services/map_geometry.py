from __future__ import annotations

import math

KOR_BOUNDS = (33.0, 39.5, 124.0, 132.1)


def clamp_korea(lat: float, lon: float) -> tuple[float, float]:
    mn_lat, mx_lat, mn_lon, mx_lon = KOR_BOUNDS
    return max(mn_lat, min(float(lat), mx_lat)), max(mn_lon, min(float(lon), mx_lon))


def ll_to_pixel(lat: float, lon: float, zoom: float) -> tuple[float, float]:
    scale = 256 * (2**zoom)
    x = (float(lon) + 180.0) / 360.0 * scale
    siny = math.sin(math.radians(float(lat)))
    siny = min(0.9999, max(-0.9999, siny))
    y = (0.5 - math.log((1 + siny) / (1 - siny)) / (4 * math.pi)) * scale
    return x, y


def pixel_to_ll(x: float, y: float, zoom: float) -> tuple[float, float]:
    scale = 256 * (2**zoom)
    lon = x / scale * 360.0 - 180.0
    n = math.pi - 2.0 * math.pi * y / scale
    lat = math.degrees(math.atan(math.sinh(n)))
    return lat, lon


def viewport_bounds(
    lat: float,
    lon: float,
    zoom: int,
    *,
    width_px: int = 1600,
    height_px: int = 900,
) -> dict[str, float]:
    """Approximate map viewport WGS84 bounds for single-markers API."""
    cx, cy = ll_to_pixel(lat, lon, zoom)
    half_w = max(100, int(width_px or 1600)) / 2.0
    half_h = max(100, int(height_px or 900)) / 2.0
    top_lat, left_lon = pixel_to_ll(cx - half_w, cy - half_h, zoom)
    bottom_lat, right_lon = pixel_to_ll(cx + half_w, cy + half_h, zoom)
    # pixel_to_ll returns (lat, lon); y increases southward so top_lat >= bottom_lat typically
    north = max(top_lat, bottom_lat)
    south = min(top_lat, bottom_lat)
    west = min(left_lon, right_lon)
    east = max(left_lon, right_lon)
    north, _ = clamp_korea(north, (west + east) / 2.0)
    south, _ = clamp_korea(south, (west + east) / 2.0)
    _, west = clamp_korea((north + south) / 2.0, west)
    _, east = clamp_korea((north + south) / 2.0, east)
    return {
        "leftLon": float(west),
        "rightLon": float(east),
        "topLat": float(north),
        "bottomLat": float(south),
    }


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

# >>> fast-anything: src.core.services.map_geometry.build_grid_sweep_coords >>>
# Uses the verified Rust port. FAST_ANYTHING_DISABLE=1 runs the Python above instead.
# Undo with:  fast-anything disable src.core.services.map_geometry.build_grid_sweep_coords
def _fast_anything_load():
    import os
    import sys
    if os.environ.get("FAST_ANYTHING_DISABLE"):
        return None
    lib = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../.fast/lib"))
    if lib not in sys.path:
        sys.path.append(lib)
    try:
        from fa_src_core_services_map_geometry_build_grid_sweep_coords import build_grid_sweep_coords  # pyright: ignore[reportMissingImports]
    except ImportError:
        return None
    return build_grid_sweep_coords
build_grid_sweep_coords = _fast_anything_load() or build_grid_sweep_coords
del _fast_anything_load
# <<< fast-anything: src.core.services.map_geometry.build_grid_sweep_coords <<<
