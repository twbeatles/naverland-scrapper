# Port `src.core.services.fin_land_codec.parse_fin_map_link` to Rust

You're in a Rust crate fast-anything generated for this: `D:\twbeatles-repos\naverland-scrapper\.fast\ports\src.core.services.fin_land_codec.parse_fin_map_link`.
Write `parse_fin_map_link` in `src/lib.rs` so it behaves **exactly** like the Python below, and runs fast.
Only edit files in this folder. Don't touch the Python project.

## The original (src/core/services/fin_land_codec.py:194)

```python
def parse_fin_map_link(url: str) -> dict[str, Any]:
    """Extract complex/article IDs from a fin ``map?layer=`` link.

    The top-most matching layer wins (the stack is ordered bottom -> top).
    """
    result: dict[str, Any] = {
        "complex_id": "",
        "article_id": "",
        "asset_type": "",
        "layers": [],
    }
    try:
        query = parse_qs(urlparse(str(url or "")).query)
    except ValueError:
        return result
    layers = decode_layer_stack((query.get("layer") or [""])[0])
    result["layers"] = layers
    for layer in reversed(layers):
        layer_id = str(layer.get("id", "") or "")
        raw_params = layer.get("params")
        raw_search = layer.get("searchParams")
        params: dict = raw_params if isinstance(raw_params, dict) else {}
        search: dict = raw_search if isinstance(raw_search, dict) else {}
        if layer_id == "article_detail" and not result["article_id"]:
            result["article_id"] = str(params.get("articleId", "") or "").strip()
        if layer_id == "complex_detail" and not result["complex_id"]:
            result["complex_id"] = str(params.get("complexId", "") or "").strip()
            is_villa = str(search.get("isVilla", "") or "").lower() == "true"
            result["asset_type"] = "VL" if is_villa else "APT"
    return result
```

## Helpers it calls

Port these as private Rust functions in the same crate (they stay in Python for everyone else).

```python
def decode_layer_stack(layer_param: str) -> list[dict]:
    text = lz_decompress_from_uri(unquote(str(layer_param or "")))
    if not text:
        return []
    try:
        payload = json.loads(text)
    except (TypeError, ValueError):
        return []
    if isinstance(payload, dict):
        payload = [payload]
    if not isinstance(payload, list):
        return []
    return [layer for layer in payload if isinstance(layer, dict)]
```

## Real calls

fast-anything recorded 240 real calls (out of 300 while the app ran). A few:

```
parse_fin_map_link("https://fin.land.naver.com/map?layer=NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5…  ->  {"complex_id": "111515", "article_id": "", "asset_type": "A…
parse_fin_map_link("https://fin.land.naver.com/map?layer=NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5…  ->  {"complex_id": "111515", "article_id": "", "asset_type": "A…
parse_fin_map_link("https://fin.land.naver.com/map?layer=NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5…  ->  {"complex_id": "111515", "article_id": "", "asset_type": "A…
parse_fin_map_link("https://fin.land.naver.com/map?layer=NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5…  ->  {"complex_id": "111515", "article_id": "", "asset_type": "A…
parse_fin_map_link("https://fin.land.naver.com/map?layer=NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5…  ->  {"complex_id": "111515", "article_id": "", "asset_type": "A…
parse_fin_map_link("https://fin.land.naver.com/map?layer=NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5…  ->  {"complex_id": "111515", "article_id": "", "asset_type": "A…
parse_fin_map_link("https://fin.land.naver.com/map?layer=NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5…  ->  {"complex_id": "111515", "article_id": "", "asset_type": "A…
parse_fin_map_link("https://fin.land.naver.com/map?layer=NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5…  ->  {"complex_id": "111515", "article_id": "", "asset_type": "A…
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
- Note: calls decode_layer_stack, they get ported together with it.

## Check

Run `cargo check` here. Then fast-anything builds the crate in release mode and replays all 300 recorded calls against it
(`fast-anything verify src.core.services.fin_land_codec.parse_fin_map_link`).
