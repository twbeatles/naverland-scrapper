# Port `src.core.services.fin_land_codec.decode_layer_stack` to Rust

You're in a Rust crate fast-anything generated for this: `D:\twbeatles-repos\naverland-scrapper\.fast\ports\src.core.services.fin_land_codec.decode_layer_stack`.
Write `decode_layer_stack` in `src/lib.rs` so it behaves **exactly** like the Python below, and runs fast.
Only edit files in this folder. Don't touch the Python project.

## The original (src/core/services/fin_land_codec.py:149)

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

## Helpers it calls

Port these as private Rust functions in the same crate (they stay in Python for everyone else).

```python
def lz_decompress_from_uri(encoded: str) -> str | None:
    """Port of lz-string ``decompressFromEncodedURIComponent``.

    Returns ``None`` for malformed input instead of raising.
    """
    if encoded is None:
        return None
    text = str(encoded).replace(" ", "+")
    if not text:
        return ""
    try:
        values = [_LZ_URI_INDEX[ch] for ch in text]
    except KeyError:
        return None
    length = len(values)
    reset_value = 32
    state = {"val": values[0], "pos": reset_value, "index": 1}

    def read_bits(count: int) -> int:
        bits = 0
        power = 1
        maxpower = 1 << count
        while power != maxpower:
            resb = state["val"] & state["pos"]
            state["pos"] >>= 1
            if state["pos"] == 0:
                state["pos"] = reset_value
                idx = state["index"]
                state["val"] = values[idx] if idx < length else 0
                state["index"] = idx + 1
            if resb > 0:
                bits |= power
            power <<= 1
        return bits

    dictionary: dict[int, str] = {0: "", 1: "", 2: ""}
    enlarge_in = 4
    dict_size = 4
    num_bits = 3
    first = read_bits(2)
    if first == 0:
        entry = chr(read_bits(8))
    elif first == 1:
        entry = chr(read_bits(16))
    else:
        return ""
    dictionary[3] = entry
    w = entry
    result = [entry]
    total = len(entry)
    while True:
        if state["index"] > length:
            return None
        code = read_bits(num_bits)
        if code == 0:
            dictionary[dict_size] = chr(read_bits(8))
            code = dict_size
            dict_size += 1
            enlarge_in -= 1
        elif code == 1:
            dictionary[dict_size] = chr(read_bits(16))
            code = dict_size
            dict_size += 1
            enlarge_in -= 1
        elif code == 2:
            return "".join(result)
        if enlarge_in == 0:
            enlarge_in = 1 << num_bits
            num_bits += 1
        if code in dictionary:
            entry = dictionary[code]
        elif code == dict_size:
            entry = w + w[0]
        else:
            return None
        result.append(entry)
        total += len(entry)
        if total > _LZ_MAX_OUTPUT:
            return None
        dictionary[dict_size] = w + entry[0]
        dict_size += 1
        enlarge_in -= 1
        w = entry
        if enlarge_in == 0:
            enlarge_in = 1 << num_bits
            num_bits += 1
```

## Real calls

fast-anything recorded 400 real calls (out of 600 while the app ran). A few:

```
decode_layer_stack("NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zjLrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWO…  ->  [{"id": "complex_detail", "params": {"complexId": 111515}, …
decode_layer_stack("NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zjLrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWO…  ->  [{"id": "complex_detail", "params": {"complexId": 111515}, …
decode_layer_stack("NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zjLrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWO…  ->  [{"id": "complex_detail", "params": {"complexId": 111515}, …
decode_layer_stack("NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zjLrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWO…  ->  [{"id": "complex_detail", "params": {"complexId": 111515}, …
decode_layer_stack("NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zjLrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWO…  ->  [{"id": "complex_detail", "params": {"complexId": 111515}, …
decode_layer_stack("NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zjLrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWO…  ->  [{"id": "complex_detail", "params": {"complexId": 111515}, …
decode_layer_stack("NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zjLrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWO…  ->  [{"id": "complex_detail", "params": {"complexId": 111515}, …
decode_layer_stack("NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zjLrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWO…  ->  [{"id": "complex_detail", "params": {"complexId": 111515}, …
```

100 more recorded calls are held out: verify checks them too and reports a mismatch there without the values.

## Rules

- Same result for every input, edge cases included: empty input, zero, negatives, NaN and infinity, non-ASCII text, very long input. verify tests these too.
- Python `str` indexes by Unicode code point: use `.chars()` (or bytes only after checking `is_ascii()`).
- Python ints don't overflow. `i64` is fine unless the recorded values are bigger.
- Floats must match within 1e-9 of their size (or of the largest value in the same list), and zeros keep their sign: -0.0 is not 0.0. Keep the same order of float operations.
- `.sum()` of an empty float iterator is -0.0 in Rust: start float sums with `fold(0.0, |a, x| a + x)`.
- Where Python raises, raise too (`PyValueError::new_err(...)`, `PyKeyError`, ...).
- Make it fast: no needless allocation or cloning, borrow inputs, `with_capacity`, fast paths for common cases.
- std only, unless a crate clearly pays off. Keep the function and module names as they are.
- Note: calls lz_decompress_from_uri, they get ported together with it.

## Check

Run `cargo check` here. Then fast-anything builds the crate in release mode and replays all 500 recorded calls against it
(`fast-anything verify src.core.services.fin_land_codec.decode_layer_stack`).
