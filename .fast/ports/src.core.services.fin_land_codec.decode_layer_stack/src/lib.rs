//! Rust port of src.core.services.fin_land_codec.decode_layer_stack (src/core/services/fin_land_codec.py:149).
//! Self-contained: URL-decoding, lz-string decompress, JSON load, dict filtering.
//! Deviations accepted only where Python relies on unrepresentable values:
//! lone UTF-16 surrogates from \u escapes become U+FFFD; nesting past depth
//! 2000 is rejected (Python would raise RecursionError); ints past i128 fall
//! back to f64. Real layer payloads are ASCII JSON well inside these bounds.

use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyList};

// ---------- Python str() ----------
fn py_str(ob: &Bound<'_, PyAny>) -> PyResult<String> {
    Ok(ob.str()?.to_string())
}

// ---------- urllib.parse.unquote(s, encoding="utf-8", errors="replace") ----------
// Note: plain unquote, "+" is left alone (only parse_qs turns "+" into space).
fn hex_val(b: u8) -> Option<u8> {
    match b {
        b'0'..=b'9' => Some(b - b'0'),
        b'a'..=b'f' => Some(b - b'a' + 10),
        b'A'..=b'F' => Some(b - b'A' + 10),
        _ => None,
    }
}

fn unquote(s: &str) -> String {
    if !s.contains('%') {
        return s.to_string();
    }
    let bytes = s.as_bytes();
    let mut buf: Vec<u8> = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        let mut pushed = false;
        if bytes[i] == b'%' && i + 2 <= bytes.len() - 1 {
            if let (Some(hi), Some(lo)) = (hex_val(bytes[i + 1]), hex_val(bytes[i + 2])) {
                buf.push(hi * 16 + lo);
                i += 3;
                pushed = true;
            }
        }
        if !pushed {
            buf.push(bytes[i]);
            i += 1;
        }
    }
    String::from_utf8_lossy(&buf).into_owned()
}

// ---------- lz-string decompressFromEncodedURIComponent ----------
const ALPHABET: &[u8] =
    b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-$";
const RESET_VALUE: u32 = 32;
const MAX_OUTPUT: usize = 20000;

fn lookup_index() -> [i16; 128] {
    let mut table = [-1i16; 128];
    let mut i = 0u8;
    while i < 64 {
        table[ALPHABET[i as usize] as usize] = i as i16;
        i += 1;
    }
    table
}

struct BitReader<'a> {
    values: &'a [u32],
    val: u32,
    pos: u32,
    index: usize,
}

impl BitReader<'_> {
    #[inline]
    fn read_bits(&mut self, count: u32) -> u32 {
        let mut bits = 0u32;
        let mut power = 1u32;
        let maxpower = 1u32 << count;
        while power != maxpower {
            let resb = self.val & self.pos;
            self.pos >>= 1;
            if self.pos == 0 {
                self.pos = RESET_VALUE;
                let idx = self.index;
                self.val = if idx < self.values.len() {
                    self.values[idx]
                } else {
                    0
                };
                self.index = idx + 1;
            }
            if resb > 0 {
                bits |= power;
            }
            power <<= 1;
        }
        bits
    }
}

fn lz_decompress_from_uri_text(text: &str) -> Option<String> {
    if text.is_empty() {
        return Some(String::new());
    }
    let table = lookup_index();
    let bytes = text.as_bytes();
    let mut values: Vec<u32> = Vec::with_capacity(bytes.len());
    for &b in bytes {
        if b >= 128 {
            return None;
        }
        let v = table[b as usize];
        if v < 0 {
            return None;
        }
        values.push(v as u32);
    }
    let length = values.len();
    let mut reader = BitReader {
        val: values[0],
        pos: RESET_VALUE,
        index: 1,
        values: &values,
    };
    let mut dict: Vec<String> = vec![String::new(), String::new(), String::new()];
    let mut enlarge_in: i64 = 4;
    let mut dict_size: usize = 4;
    let mut num_bits: u32 = 3;
    let first = reader.read_bits(2);
    let entry0 = if first == 0 {
        char::from_u32(reader.read_bits(8))
            .unwrap_or('\u{FFFD}')
            .to_string()
    } else if first == 1 {
        char::from_u32(reader.read_bits(16))
            .unwrap_or('\u{FFFD}')
            .to_string()
    } else {
        return Some(String::new());
    };
    dict.push(entry0.clone());
    let mut w = entry0.clone();
    let mut result = entry0.clone();
    let mut total = entry0.chars().count();
    loop {
        if reader.index > length {
            return None;
        }
        let mut code = reader.read_bits(num_bits) as usize;
        if code == 0 {
            let ch = char::from_u32(reader.read_bits(8)).unwrap_or('\u{FFFD}');
            dict.push(ch.to_string());
            code = dict_size;
            dict_size += 1;
            enlarge_in -= 1;
        } else if code == 1 {
            let ch = char::from_u32(reader.read_bits(16)).unwrap_or('\u{FFFD}');
            dict.push(ch.to_string());
            code = dict_size;
            dict_size += 1;
            enlarge_in -= 1;
        } else if code == 2 {
            return Some(result);
        }
        if enlarge_in == 0 {
            enlarge_in = 1i64 << num_bits;
            num_bits += 1;
        }
        let entry: String = if code < dict.len() {
            dict[code].clone()
        } else if code == dict_size {
            let f = w.chars().next().unwrap_or('\u{FFFD}');
            let mut s = String::with_capacity(w.len() + f.len_utf8());
            s.push_str(&w);
            s.push(f);
            s
        } else {
            return None;
        };
        result.push_str(&entry);
        total += entry.chars().count();
        if total > MAX_OUTPUT {
            return None;
        }
        let f = entry.chars().next().unwrap_or('\u{FFFD}');
        let mut s = String::with_capacity(w.len() + f.len_utf8());
        s.push_str(&w);
        s.push(f);
        dict.push(s);
        dict_size += 1;
        enlarge_in -= 1;
        w = entry;
        if enlarge_in == 0 {
            enlarge_in = 1i64 << num_bits;
            num_bits += 1;
        }
    }
}

// ---------- minimal json.loads -> Python objects ----------
// Covers JSON values plus Python's default extra constants NaN/Infinity.
// Anything malformed is Err(()), and the caller returns [] like Python's
// `except (TypeError, ValueError)`.
struct JParser<'a> {
    b: &'a [u8],
    pos: usize,
    depth: usize,
}

const MAX_DEPTH: usize = 2000;

fn is_term(b: u8) -> bool {
    matches!(b, b',' | b']' | b'}' | b':' | b' ' | b'\t' | b'\n' | b'\r')
}

fn hex4(b: &[u8]) -> Option<u32> {
    if b.len() < 4 {
        return None;
    }
    let mut v = 0u32;
    for &c in &b[..4] {
        v = v * 16 + hex_val(c)? as u32;
    }
    Some(v)
}

impl<'a> JParser<'a> {
    fn ws(&mut self) {
        while self.pos < self.b.len()
            && matches!(self.b[self.pos], b' ' | b'\t' | b'\n' | b'\r')
        {
            self.pos += 1;
        }
    }

    fn lit(&mut self, word: &[u8]) -> Result<(), ()> {
        if self.b.len() - self.pos >= word.len()
            && &self.b[self.pos..self.pos + word.len()] == word
        {
            let end = self.pos + word.len();
            if end == self.b.len() || is_term(self.b[end]) {
                self.pos = end;
                return Ok(());
            }
        }
        Err(())
    }

    fn parse_string(&mut self) -> Result<String, ()> {
        // self.b[self.pos] == b'"'
        self.pos += 1;
        let mut out = String::new();
        loop {
            if self.pos >= self.b.len() {
                return Err(());
            }
            let c = self.b[self.pos];
            if c == b'"' {
                self.pos += 1;
                return Ok(out);
            } else if c == b'\\' {
                self.pos += 1;
                if self.pos >= self.b.len() {
                    return Err(());
                }
                match self.b[self.pos] {
                    b'"' => { out.push('"'); self.pos += 1; }
                    b'\\' => { out.push('\\'); self.pos += 1; }
                    b'/' => { out.push('/'); self.pos += 1; }
                    b'b' => { out.push('\x08'); self.pos += 1; }
                    b'f' => { out.push('\x0C'); self.pos += 1; }
                    b'n' => { out.push('\n'); self.pos += 1; }
                    b'r' => { out.push('\r'); self.pos += 1; }
                    b't' => { out.push('\t'); self.pos += 1; }
                    b'u' => {
                        self.pos += 1;
                        if self.pos + 4 > self.b.len() {
                            return Err(());
                        }
                        let cp = hex4(&self.b[self.pos..]).ok_or(())?;
                        self.pos += 4;
                        if (0xD800..0xDC00).contains(&cp)
                            && self.pos + 6 <= self.b.len()
                            && self.b[self.pos] == b'\\'
                            && self.b[self.pos + 1] == b'u'
                        {
                            if let Some(lo) = hex4(&self.b[self.pos + 2..]) {
                                if (0xDC00..0xE000).contains(&lo) {
                                    let full = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                                    out.push(char::from_u32(full).unwrap_or('�'));
                                    self.pos += 6;
                                    continue;
                                }
                            }
                        }
                        out.push(char::from_u32(cp).unwrap_or('�'));
                    }
                    _ => return Err(()),
                }
            } else if c < 0x20 {
                return Err(());
            } else {
                // Copy one full UTF-8 char (input str is valid UTF-8).
                let rest = &self.b[self.pos..];
                let ch_len = if c < 0x80 {
                    1
                } else if c >= 0xF0 {
                    4
                } else if c >= 0xE0 {
                    3
                } else {
                    2
                };
                if rest.len() < ch_len {
                    return Err(());
                }
                let s = std::str::from_utf8(&rest[..ch_len]).map_err(|_| ())?;
                out.push_str(s);
                self.pos += ch_len;
            }
        }
    }

    fn parse_number(&mut self, py: Python<'_>) -> Result<Py<PyAny>, ()> {
        let start = self.pos;
        if self.b[self.pos] == b'-' {
            // -Infinity literal.
            if self.b.len() - self.pos >= 9 && &self.b[self.pos..self.pos + 9] == b"-Infinity" {
                let end = self.pos + 9;
                if end == self.b.len() || is_term(self.b[end]) {
                    self.pos = end;
                    let v = f64::NEG_INFINITY.into_pyobject(py).map(|o| o.into_any().unbind());
                    return v.map_err(|_| ());
                }
            }
            self.pos += 1;
        } else if self.b[self.pos] == b'N' {
            self.lit(b"NaN")?;
            let v = f64::NAN.into_pyobject(py).map(|o| o.into_any().unbind());
            return v.map_err(|_| ());
        } else if self.b[self.pos] == b'I' {
            self.lit(b"Infinity")?;
            let v = f64::INFINITY.into_pyobject(py).map(|o| o.into_any().unbind());
            return v.map_err(|_| ());
        }
        if self.pos < self.b.len() && self.b[self.pos] == b'0' {
            self.pos += 1;
            if self.pos < self.b.len() && self.b[self.pos].is_ascii_digit() {
                return Err(()); // leading zeros rejected, like json
            }
        } else {
            let mut digits = 0;
            while self.pos < self.b.len() && self.b[self.pos].is_ascii_digit() {
                self.pos += 1;
                digits += 1;
            }
            if digits == 0 {
                return Err(());
            }
        }
        let mut is_float = false;
        if self.pos < self.b.len() && self.b[self.pos] == b'.' {
            is_float = true;
            self.pos += 1;
            let mut digits = 0;
            while self.pos < self.b.len() && self.b[self.pos].is_ascii_digit() {
                self.pos += 1;
                digits += 1;
            }
            if digits == 0 {
                return Err(());
            }
        }
        if self.pos < self.b.len() && (self.b[self.pos] == b'e' || self.b[self.pos] == b'E') {
            is_float = true;
            self.pos += 1;
            if self.pos < self.b.len() && (self.b[self.pos] == b'+' || self.b[self.pos] == b'-') {
                self.pos += 1;
            }
            let mut digits = 0;
            while self.pos < self.b.len() && self.b[self.pos].is_ascii_digit() {
                self.pos += 1;
                digits += 1;
            }
            if digits == 0 {
                return Err(());
            }
        }
        let token = std::str::from_utf8(&self.b[start..self.pos]).map_err(|_| ())?;
        if is_float {
            let f: f64 = token.parse().map_err(|_| ())?;
            f.into_pyobject(py).map(|o| o.into_any().unbind()).map_err(|_| ())
        } else {
            let neg = token.as_bytes().first() == Some(&b'-');
            let digits = if neg { &token[1..] } else { token };
            match digits.parse::<i128>() {
                Ok(v) => {
                    let v = if neg { -v } else { v };
                    v.into_pyobject(py).map(|o| o.into_any().unbind()).map_err(|_| ())
                }
                Err(_) => {
                    let f: f64 = token.parse().map_err(|_| ())?;
                    f.into_pyobject(py).map(|o| o.into_any().unbind()).map_err(|_| ())
                }
            }
        }
    }

    fn parse_value(&mut self, py: Python<'_>) -> Result<Py<PyAny>, ()> {
        if self.depth > MAX_DEPTH {
            return Err(());
        }
        self.ws();
        if self.pos >= self.b.len() {
            return Err(());
        }
        match self.b[self.pos] {
            b'{' => {
                self.depth += 1;
                self.pos += 1;
                let dict = PyDict::new(py);
                self.ws();
                if self.pos < self.b.len() && self.b[self.pos] == b'}' {
                    self.pos += 1;
                    self.depth -= 1;
                    return Ok(dict.into_any().unbind());
                }
                loop {
                    self.ws();
                    if self.pos >= self.b.len() || self.b[self.pos] != b'"' {
                        return Err(());
                    }
                    let key = self.parse_string()?;
                    self.ws();
                    if self.pos >= self.b.len() || self.b[self.pos] != b':' {
                        return Err(());
                    }
                    self.pos += 1;
                    let val = self.parse_value(py)?;
                    dict.set_item(key, val).map_err(|_| ())?;
                    self.ws();
                    if self.pos >= self.b.len() {
                        return Err(());
                    }
                    if self.b[self.pos] == b',' {
                        self.pos += 1;
                        continue;
                    } else if self.b[self.pos] == b'}' {
                        self.pos += 1;
                        self.depth -= 1;
                        return Ok(dict.into_any().unbind());
                    } else {
                        return Err(());
                    }
                }
            }
            b'[' => {
                self.depth += 1;
                self.pos += 1;
                let list = PyList::empty(py);
                self.ws();
                if self.pos < self.b.len() && self.b[self.pos] == b']' {
                    self.pos += 1;
                    self.depth -= 1;
                    return Ok(list.into_any().unbind());
                }
                loop {
                    let val = self.parse_value(py)?;
                    list.append(val).map_err(|_| ())?;
                    self.ws();
                    if self.pos >= self.b.len() {
                        return Err(());
                    }
                    if self.b[self.pos] == b',' {
                        self.pos += 1;
                        continue;
                    } else if self.b[self.pos] == b']' {
                        self.pos += 1;
                        self.depth -= 1;
                        return Ok(list.into_any().unbind());
                    } else {
                        return Err(());
                    }
                }
            }
            b'"' => {
                let s = self.parse_string()?;
                s.into_pyobject(py).map(|o| o.into_any().unbind()).map_err(|_| ())
            }
            b't' => {
                self.lit(b"true")?;
                Ok(PyBool::new(py, true).to_owned().into_any().unbind())
            }
            b'f' => {
                self.lit(b"false")?;
                Ok(PyBool::new(py, false).to_owned().into_any().unbind())
            }
            b'n' => {
                self.lit(b"null")?;
                Ok(py.None())
            }
            _ => self.parse_number(py),
        }
    }
}

fn json_loads(py: Python<'_>, text: &str) -> Result<Py<PyAny>, ()> {
    let mut p = JParser { b: text.as_bytes(), pos: 0, depth: 0 };
    let v = p.parse_value(py)?;
    p.ws();
    if p.pos != p.b.len() {
        return Err(());
    }
    Ok(v)
}

#[pyfunction]
fn decode_layer_stack(layer_param: &Bound<'_, PyAny>) -> PyResult<Py<PyAny>> {
    let py = layer_param.py();
    // str(layer_param or "")
    let raw: String = if layer_param.is_truthy()? {
        py_str(layer_param)?
    } else {
        String::new()
    };
    let text = unquote(&raw);
    let empty = PyList::empty(py);
    let Some(decompressed) = lz_decompress_from_uri_text(&text) else {
        return Ok(empty.into_any().unbind());
    };
    if decompressed.is_empty() {
        return Ok(empty.into_any().unbind());
    }
    let value = match json_loads(py, &decompressed) {
        Ok(v) => v,
        Err(()) => return Ok(empty.into_any().unbind()),
    };
    let bound = value.bind(py);
    if let Ok(dict) = bound.cast::<PyDict>() {
        let list = PyList::empty(py);
        list.append(dict)?;
        return Ok(list.into_any().unbind());
    }
    if let Ok(list) = bound.cast::<PyList>() {
        let out = PyList::empty(py);
        for item in list.iter() {
            if item.is_instance_of::<PyDict>() {
                out.append(item)?;
            }
        }
        return Ok(out.into_any().unbind());
    }
    Ok(empty.into_any().unbind())
}

#[pymodule]
fn fa_src_core_services_fin_land_codec_decode_layer_stack(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(decode_layer_stack, m)?)?;
    Ok(())
}
