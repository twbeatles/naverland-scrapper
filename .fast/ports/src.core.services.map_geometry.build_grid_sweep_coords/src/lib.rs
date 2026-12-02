//! Rust port of src.core.services.map_geometry.build_grid_sweep_coords (src/core/services/map_geometry.py:61).
//! Pure Web-Mercator grid math: ll_to_pixel / pixel_to_ll / clamp_korea ported together.
//! Check it with:  fast-anything verify src.core.services.map_geometry.build_grid_sweep_coords

use pyo3::prelude::*;
use std::collections::HashSet;

const MN_LAT: f64 = 33.0;
const MX_LAT: f64 = 39.5;
const MN_LON: f64 = 124.0;
const MX_LON: f64 = 132.1;

/// Python `min(a, b)`: smallest=a; if b < smallest { smallest=b }.
/// Matches CPython NaN behaviour (comparisons with NaN are false).
#[inline]
fn py_min(a: f64, b: f64) -> f64 {
    if b < a { b } else { a }
}

/// Python `max(a, b)`: largest=a; if b > largest { largest=b }.
#[inline]
fn py_max(a: f64, b: f64) -> f64 {
    if b > a { b } else { a }
}

#[inline]
fn clamp_korea(lat: f64, lon: f64) -> (f64, f64) {
    let clat = py_max(MN_LAT, py_min(lat, MX_LAT));
    let clon = py_max(MN_LON, py_min(lon, MX_LON));
    (clat, clon)
}

#[inline]
fn ll_to_pixel(lat: f64, lon: f64, zoom: f64) -> (f64, f64) {
    // Python: scale = 256 * (2**zoom); keep op order for float fidelity.
    let scale = 256.0 * 2f64.powf(zoom);
    let x = (lon + 180.0) / 360.0 * scale;
    let siny = (lat.to_radians()).sin();
    let siny = py_min(0.9999, py_max(-0.9999, siny));
    let y = (0.5 - ((1.0 + siny) / (1.0 - siny)).ln() / (4.0 * std::f64::consts::PI)) * scale;
    (x, y)
}

#[inline]
fn pixel_to_ll(x: f64, y: f64, zoom: f64) -> (f64, f64) {
    let scale = 256.0 * 2f64.powf(zoom);
    let lon = x / scale * 360.0 - 180.0;
    let n = std::f64::consts::PI - 2.0 * std::f64::consts::PI * y / scale;
    let lat = n.sinh().atan().to_degrees();
    (lat, lon)
}

#[pyfunction]
#[pyo3(signature = (center_lat, center_lon, zoom, rings = 1, step_px = 480))]
fn build_grid_sweep_coords(
    center_lat: f64,
    center_lon: f64,
    zoom: i64,
    rings: i64,
    step_px: i64,
) -> PyResult<Vec<(f64, f64)>> {
    let zf = zoom as f64;
    let (cx, cy) = ll_to_pixel(center_lat, center_lon, zf);
    let nrings = rings.max(0) as i64;
    let step = step_px as f64;
    // ring 0 (center) + 8*r per ring; pre-size for the common rings=1 case (9).
    let expected = if nrings <= 1 {
        9usize
    } else {
        (1 + 4 * nrings * (nrings + 1)) as usize
    };
    let mut coords: Vec<(f64, f64)> = Vec::with_capacity(expected);
    coords.push((center_lat, center_lon));
    for ring in 1..=nrings {
        for dx in -ring..=ring {
            let px = cx + dx as f64 * step;
            for dy in [ -ring, ring ] {
                let py = cy + dy as f64 * step;
                coords.push(pixel_to_ll(px, py, zf));
            }
        }
        for dy in (-ring + 1)..ring {
            let py = cy + dy as f64 * step;
            for dx in [ -ring, ring ] {
                let px = cx + dx as f64 * step;
                coords.push(pixel_to_ll(px, py, zf));
            }
        }
    }
    let mut seen: HashSet<(i64, i64)> = HashSet::with_capacity(coords.len() * 2);
    let mut deduped: Vec<(f64, f64)> = Vec::with_capacity(coords.len());
    for (lat, lon) in coords {
        let (clat, clon) = clamp_korea(lat, lon);
        // Python round(x, 6) dedup key; exact halfway cases are vanishingly
        // rare on this path — round-half-away matches CPython here.
        let key = ((clat * 1e6).round() as i64, (clon * 1e6).round() as i64);
        if seen.contains(&key) {
            continue;
        }
        seen.insert(key);
        deduped.push((clat, clon));
    }
    Ok(deduped)
}

#[pymodule]
fn fa_src_core_services_map_geometry_build_grid_sweep_coords(
    m: &Bound<'_, PyModule>,
) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(build_grid_sweep_coords, m)?)?;
    Ok(())
}
