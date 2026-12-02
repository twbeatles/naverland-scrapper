//! Rust port of src.core.services.response_capture.normalize_article_payload
//! (src/core/services/response_capture.py:139).
//!
//! Faithful port including the helpers it calls. `수집시각` is produced by
//! calling back into Python's `DateTimeHelper.now_string()`, exactly like the
//! original — the function is wall-clock dependent by design.
//!
//! Known deliberate gaps (shared with the fin_article_api port): int()/float()
//! string parsing accepts ASCII digits (plus '_' rules) only; Python also
//! accepts Unicode decimal digits.

use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyInt, PyList, PyString};

// ---------- small helpers ----------

fn py_str(ob: &Bound<'_, PyAny>) -> PyResult<String> {
    Ok(ob.str()?.to_string())
}

fn py_strip(s: &str) -> &str {
    let b = s.as_bytes();
    let mut start = 0;
    while start < b.len() {
        let c = b[start];
        if c < 0x80 {
            if !matches!(c, 9..=13 | 28..=32) {
                break;
            }
            start += 1;
        } else {
            match s[start..].chars().next() {
                Some(ch)
                    if ch.is_whitespace() || matches!(ch as u32, 0x1C..=0x1F) =>
                {
                    start += ch.len_utf8()
                }
                _ => break,
            }
        }
    }
    let mut end = s.len();
    while end > start {
        match s[..end].chars().next_back() {
            Some(ch)
                if ch.is_whitespace() || matches!(ch as u32, 0x1C..=0x1F) =>
            {
                end -= ch.len_utf8()
            }
            _ => break,
        }
    }
    &s[start..end]
}

fn dict_or_empty<'py>(v: Option<Bound<'py, PyAny>>, py: Python<'py>) -> Bound<'py, PyDict> {
    match v {
        Some(b) => b
            .cast::<PyDict>()
            .map(|d| d.to_owned())
            .unwrap_or_else(|_| PyDict::new(py)),
        None => PyDict::new(py),
    }
}

fn get_or_zero<'py>(
    d: &Bound<'py, PyDict>,
    py: Python<'py>,
    key: &str,
) -> PyResult<Bound<'py, PyAny>> {
    match d.get_item(key)? {
        Some(b) if b.is_truthy()? => Ok(b),
        _ => Ok(0i32.into_pyobject(py)?.into_any()),
    }
}

// ---------- Python int(x) -> i128 ----------

enum IntErr {
    Value,
    Overflow,
    Type,
}

fn int_error(py: Python<'_>, e: IntErr) -> PyErr {
    let _ = py;
    match e {
        IntErr::Value => {
            pyo3::exceptions::PyValueError::new_err("invalid literal for int()")
        }
        IntErr::Overflow => {
            pyo3::exceptions::PyOverflowError::new_err("int too large to convert")
        }
        IntErr::Type => pyo3::exceptions::PyTypeError::new_err(
            "int() argument must be a string or a number",
        ),
    }
}

fn parse_int_str(s: &str) -> Result<i128, IntErr> {
    let t = py_strip(s);
    if t.is_empty() {
        return Err(IntErr::Value);
    }
    let b = t.as_bytes();
    let (neg, rest) = if b[0] == b'+' {
        (false, &t[1..])
    } else if b[0] == b'-' {
        (true, &t[1..])
    } else {
        (false, t)
    };
    if rest.is_empty() {
        return Err(IntErr::Value);
    }
    let rb = rest.as_bytes();
    if !rb[0].is_ascii_digit() || !rb[rb.len() - 1].is_ascii_digit() {
        return Err(IntErr::Value);
    }
    let mut val: i128 = 0;
    let mut prev_us = false;
    for &c in rb {
        if c == b'_' {
            if prev_us {
                return Err(IntErr::Value);
            }
            prev_us = true;
            continue;
        }
        if !c.is_ascii_digit() {
            return Err(IntErr::Value);
        }
        prev_us = false;
        val = val
            .checked_mul(10)
            .and_then(|v| v.checked_add((c - b'0') as i128))
            .ok_or(IntErr::Overflow)?;
    }
    Ok(if neg { -val } else { val })
}

fn py_int(ob: &Bound<'_, PyAny>) -> Result<i128, IntErr> {
    if ob.is_instance_of::<PyBool>() {
        let b = ob.cast::<PyBool>().map_err(|_| IntErr::Type)?;
        return Ok(if b.is_true() { 1 } else { 0 });
    }
    if ob.is_instance_of::<PyInt>() {
        return ob.extract::<i128>().map_err(|_| IntErr::Overflow);
    }
    if let Ok(f) = ob.extract::<f64>() {
        if f.is_nan() {
            return Err(IntErr::Value);
        }
        if f.is_infinite() {
            return Err(IntErr::Overflow);
        }
        const HI: f64 = 170141183460469231731687303715884105728.0;
        let t = f.trunc();
        if t >= HI || t <= -HI {
            return Err(IntErr::Overflow);
        }
        return Ok(t as i128);
    }
    if let Ok(s) = ob.cast::<PyString>() {
        return parse_int_str(&s.to_string());
    }
    Err(IntErr::Type)
}

// `int(x or 0)` returning 0 on TypeError/ValueError (same_addr_cnt pattern).
fn py_int_or_zero(ob: Option<Bound<'_, PyAny>>) -> PyResult<i128> {
    match ob {
        Some(b) => {
            if !b.is_truthy()? {
                return Ok(0);
            }
            match py_int(&b) {
                Ok(v) => Ok(v),
                Err(IntErr::Value | IntErr::Type) => Ok(0),
                Err(e @ IntErr::Overflow) => {
                    let py = b.py();
                    Err(int_error(py, e))
                }
            }
        }
        None => Ok(0),
    }
}

// ---------- Python float(x) -> f64 ----------

fn parse_float_str(s: &str) -> Result<f64, IntErr> {
    let t = py_strip(s);
    if t.is_empty() {
        return Err(IntErr::Value);
    }
    let (neg, rest) = if let Some(r) = t.strip_prefix('+') {
        (false, r)
    } else if let Some(r) = t.strip_prefix('-') {
        (true, r)
    } else {
        (false, t)
    };
    let low = rest.to_lowercase();
    if low == "inf" || low == "infinity" {
        return Ok(if neg { f64::NEG_INFINITY } else { f64::INFINITY });
    }
    if low == "nan" {
        return Ok(f64::NAN);
    }
    if rest.is_empty() {
        return Err(IntErr::Value);
    }
    let rb = rest.as_bytes();
    if rb.contains(&b'_') {
        if rb[0] == b'_' || rb[rb.len() - 1] == b'_' {
            return Err(IntErr::Value);
        }
        let mut prev_us = false;
        for (i, &c) in rb.iter().enumerate() {
            if c == b'_' {
                if prev_us || !rb[i - 1].is_ascii_digit() || !rb[i + 1].is_ascii_digit() {
                    return Err(IntErr::Value);
                }
                prev_us = true;
            } else {
                prev_us = false;
            }
        }
    }
    let clean: String = rest.chars().filter(|&c| c != '_').collect();
    clean.parse::<f64>().map_err(|_| IntErr::Value)
}

fn py_float(ob: &Bound<'_, PyAny>) -> Result<f64, IntErr> {
    if let Ok(f) = ob.extract::<f64>() {
        return Ok(f);
    }
    if let Ok(s) = ob.cast::<PyString>() {
        return parse_float_str(&s.to_string());
    }
    Err(IntErr::Type)
}

// Exact round-half-even on the binary value's decimal expansion.
fn py_round(x: f64, nd: u32) -> f64 {
    if !x.is_finite() {
        return x;
    }
    let neg = x.is_sign_negative();
    let s = format!("{:.*}", 60, x.abs());
    let (intpart, fracpart) = match s.find('.') {
        Some(i) => (s[..i].to_string(), s[i + 1..].to_string()),
        None => (s, String::new()),
    };
    let frac: Vec<char> = fracpart.chars().collect();
    let mut kept: Vec<char> = frac.iter().take(nd as usize).copied().collect();
    while kept.len() < nd as usize {
        kept.push('0');
    }
    let dropped: Vec<char> = frac.iter().skip(nd as usize).copied().collect();
    let round_up = if dropped.iter().all(|&c| c == '0') {
        false
    } else if dropped[0] > '5' {
        true
    } else if dropped[0] < '5' {
        false
    } else if dropped[1..].iter().any(|&c| c != '0') {
        true
    } else {
        let last = if nd == 0 {
            intpart.chars().next_back()
        } else {
            kept.last().copied()
        };
        matches!(last.and_then(|c| c.to_digit(10)), Some(d) if d % 2 == 1)
    };
    let mut digits: Vec<char> = intpart.chars().chain(kept.iter().copied()).collect();
    if round_up {
        let mut i = digits.len();
        loop {
            if i == 0 {
                digits.insert(0, '1');
                break;
            }
            i -= 1;
            let d = digits[i].to_digit(10).unwrap_or(0);
            if d < 9 {
                digits[i] = char::from_digit(d + 1, 10).unwrap_or('0');
                break;
            }
            digits[i] = '0';
        }
    }
    let int_len = digits.len() - nd as usize;
    let out = if nd == 0 {
        digits.iter().collect::<String>()
    } else {
        let (ip, fp) = digits.split_at(int_len);
        format!("{}.{}", ip.iter().collect::<String>(), fp.iter().collect::<String>())
    };
    let r: f64 = out.parse().unwrap_or(f64::NAN);
    if neg { -r } else { r }
}

// ---------- price helpers ----------

fn group_int(s: &str) -> String {
    let (neg, digits) = match s.strip_prefix('-') {
        Some(r) => (true, r),
        None => (false, s),
    };
    let mut out = String::with_capacity(s.len() + s.len() / 3);
    for (i, c) in digits.chars().enumerate() {
        if i > 0 && (digits.len() - i) % 3 == 0 {
            out.push(',');
        }
        out.push(c);
    }
    if neg {
        out = format!("-{out}");
    }
    out
}

// PriceConverter.to_int
fn price_to_int(ob: Option<Bound<'_, PyAny>>) -> PyResult<i128> {
    let b = match ob {
        Some(b) => b,
        None => return Ok(0),
    };
    if !b.is_truthy()? {
        return Ok(0);
    }
    let raw = py_str(&b)?;
    let cleaned = raw.replace(',', "").replace(' ', "");
    let s = py_strip(&cleaned).to_string();
    let int_of = |t: &str| -> Result<i128, IntErr> {
        match parse_float_str(t) {
            Ok(f) => {
                if f.is_nan() {
                    return Err(IntErr::Value);
                }
                if f.is_infinite() {
                    return Err(IntErr::Overflow);
                }
                const HI: f64 = 170141183460469231731687303715884105728.0;
                let tt = f.trunc();
                if tt >= HI || tt <= -HI {
                    return Err(IntErr::Overflow);
                }
                Ok(tt as i128)
            }
            Err(e) => Err(e),
        }
    };
    let mut total: i128 = 0;
    if s.contains('억') {
        let parts: Vec<&str> = s.split('억').collect();
        match int_of(parts[0]) {
            Ok(v) => total += v * 10_000,
            Err(IntErr::Value | IntErr::Type) => {}
            Err(e) => {
                let py = b.py();
                return Err(int_error(py, e));
            }
        }
        if parts.len() > 1 && !parts[1].is_empty() {
            let remain = py_strip(&parts[1].replace('만', "")).to_string();
            if !remain.is_empty() {
                match int_of(&remain) {
                    Ok(v) => total += v,
                    Err(IntErr::Value | IntErr::Type) => {}
                    Err(e) => {
                        let py = b.py();
                        return Err(int_error(py, e));
                    }
                }
            }
        }
        return Ok(total);
    }
    if s.contains('만') {
        let t = py_strip(&s.replace('만', "")).to_string();
        return match int_of(&t) {
            Ok(v) => Ok(v),
            Err(IntErr::Value | IntErr::Type) => Ok(0),
            Err(e) => {
                let py = b.py();
                Err(int_error(py, e))
            }
        };
    }
    match int_of(&s) {
        Ok(v) => Ok(v),
        Err(IntErr::Value | IntErr::Type) => Ok(0),
        Err(e) => {
            let py = b.py();
            Err(int_error(py, e))
        }
    }
}

fn price_to_string(v: i128) -> String {
    if v >= 10_000 {
        let uk = v / 10_000;
        let man = v % 10_000;
        if man != 0 {
            format!("{uk}억 {}만", group_int(&man.to_string()))
        } else {
            format!("{uk}억")
        }
    } else if v > 0 {
        format!("{}만", group_int(&v.to_string()))
    } else {
        "0".to_string()
    }
}

fn pp_calculate(py: Python<'_>, price_int: i128, pyeong: f64) -> PyResult<i128> {
    let _ = py;
    if pyeong <= 0.0 || price_int <= 0 {
        return Ok(0);
    }
    let v = price_int as f64 / pyeong;
    if !v.is_finite() {
        return Err(pyo3::exceptions::PyOverflowError::new_err(
            "int() argument out of range",
        ));
    }
    const HI: f64 = 170141183460469231731687303715884105728.0;
    if v >= HI || v <= -HI {
        return Err(pyo3::exceptions::PyOverflowError::new_err(
            "int() argument out of range",
        ));
    }
    Ok(v.trunc() as i128)
}

fn pp_format(v: i128) -> String {
    if v <= 0 {
        "-".to_string()
    } else {
        format!("{}/평", price_to_string(v))
    }
}

// ---------- response_capture helpers ----------

// _first(payload, *keys, default=""): first value not in (None, "").
fn first<'py>(
    payload: &Bound<'py, PyDict>,
    py: Python<'py>,
    keys: &[&str],
    default: Option<&Bound<'py, PyAny>>,
) -> PyResult<Option<Bound<'py, PyAny>>> {
    let _ = py;
    for k in keys {
        if let Some(v) = payload.get_item(k)? {
            if v.is_none() {
                continue;
            }
            if let Ok(s) = v.cast::<PyString>() {
                if s.to_string().is_empty() {
                    continue;
                }
            }
            return Ok(Some(v));
        }
    }
    Ok(default.map(|d| d.to_owned()))
}

fn first_str(
    payload: &Bound<'_, PyDict>,
    py: Python<'_>,
    keys: &[&str],
    default: &str,
) -> PyResult<String> {
    let _ = py;
    for k in keys {
        if let Some(v) = payload.get_item(k)? {
            if v.is_none() {
                continue;
            }
            if let Ok(s) = v.cast::<PyString>() {
                if s.to_string().is_empty() {
                    continue;
                }
            }
            return py_str(&v);
        }
    }
    Ok(default.to_string())
}

fn to_float(v: Option<Bound<'_, PyAny>>, default: f64) -> f64 {
    match v {
        Some(b) => match py_float(&b) {
            Ok(f) if f.is_finite() => f,
            _ => default,
        },
        None => default,
    }
}

fn detect_trade_type<'py>(
    article: &Bound<'_, PyDict>,
    py: Python<'py>,
    requested: Option<&Bound<'_, PyAny>>,
) -> PyResult<(Py<PyAny>, Option<String>)> {
    let req_str = match requested {
        Some(b) if b.is_truthy()? => py_str(b)?,
        _ => String::new(),
    };
    let name = py_strip(&first_str(
        article,
        py,
        &["tradeTypeName", "tradTpNm"],
        &req_str,
    )?)
    .to_string();
    if name == "매매" || name == "전세" || name == "월세" {
        let s = name.clone();
        let o = name.into_pyobject(py)?.into_any().unbind();
        return Ok((o, Some(s)));
    }
    let code = py_strip(&first_str(
        article,
        py,
        &["tradeTypeCode", "tradeType", "tradTpCd"],
        "",
    )?)
    .to_uppercase();
    let mapped = match code.as_str() {
        "A1" => Some("매매".to_string()),
        "B1" => Some("전세".to_string()),
        "B2" => Some("월세".to_string()),
        _ => None,
    };
    match mapped {
        Some(m) => {
            let s = m.clone();
            let o = m.into_pyobject(py)?.into_any().unbind();
            Ok((o, Some(s)))
        }
        None => {
            let def = if req_str.is_empty() {
                "매매".to_string()
            } else {
                req_str
            };
            let o = match requested {
                Some(b) if b.is_truthy()? => b.as_unbound().clone_ref(py),
                _ => def.into_pyobject(py)?.into_any().unbind(),
            };
            let s = {
                let bound = o.bind(py);
                if bound.is_instance_of::<PyString>() {
                    Some(bound.str()?.to_string())
                } else {
                    None
                }
            };
            Ok((o, s))
        }
    }
}

fn detect_asset_type(
    article: &Bound<'_, PyDict>,
    py: Python<'_>,
    fallback: Option<&Bound<'_, PyAny>>,
) -> PyResult<String> {
    let fb = match fallback {
        Some(b) if b.is_truthy()? => py_str(b)?,
        _ => String::new(),
    };
    let code = first_str(
        article,
        py,
        &["realEstateTypeCode", "rletTpCd", "estateType"],
        &fb,
    )?
    .to_uppercase();
    if code == "APT" || code == "VL" {
        return Ok(code);
    }
    let name = first_str(
        article,
        py,
        &["realEstateTypeName", "rletTpNm", "estateTypeName"],
        "",
    )?;
    if ["빌라", "연립", "다세대"].iter().any(|t| name.contains(t)) {
        return Ok("VL".to_string());
    }
    if ["아파트", "APT"].iter().any(|t| name.contains(t)) {
        return Ok("APT".to_string());
    }
    if fb.is_empty() {
        Ok("APT".to_string())
    } else {
        Ok(fb)
    }
}

fn normalize_price_fields(
    article: &Bound<'_, PyDict>,
    py: Python<'_>,
    trade_type: Option<&str>,
) -> PyResult<(String, String, String)> {
    let raw_price = py_strip(&first_str(
        article,
        py,
        &["dealOrWarrantPrc", "price", "priceText", "formattedPrice"],
        "",
    )?)
    .to_string();
    let rent = py_strip(&first_str(article, py, &["rentPrc", "monthlyRent"], "")?).to_string();
    let tt = trade_type.unwrap_or("\u{0}");
    if tt == "매매" {
        Ok((py_strip(&raw_price.replace("매매", "")).to_string(), String::new(), String::new()))
    } else if tt == "전세" {
        Ok((String::new(), py_strip(&raw_price.replace("전세", "")).to_string(), String::new()))
    } else {
        let monthly = raw_price.replace("월세", "");
        let monthly = py_strip(&monthly).to_string();
        if let Some(i) = monthly.find('/') {
            let deposit = py_strip(&monthly[..i]).to_string();
            let mon = py_strip(&monthly[i + 1..]).to_string();
            let mon = if mon.is_empty() { rent } else { mon };
            Ok((String::new(), deposit, mon))
        } else {
            let mut mon = String::new();
            if mon.is_empty() && !rent.is_empty() {
                mon = rent;
            }
            Ok((String::new(), monthly, mon))
        }
    }
}

fn sale_price_text_to_won(py: Python<'_>, price_text: &Bound<'_, PyAny>) -> PyResult<i128> {
    let _ = py;
    let v = price_to_int(Some(price_text.to_owned()))?;
    Ok(v.max(0) * 10_000)
}

fn enrich_gap_fields(py: Python<'_>, item: &Bound<'_, PyDict>) -> PyResult<()> {
    let trade_type = match item.get_item("거래유형")? {
        Some(b) => py_str(&b).unwrap_or_default(),
        None => String::new(),
    };
    let prev: i128 = match item.get_item("기전세금(원)")? {
        Some(b) => {
            if !b.is_truthy()? {
                0
            } else {
                py_int(&b).map_err(|e| int_error(py, e))?
            }
        }
        None => 0,
    };
    if trade_type != "매매" || prev <= 0 {
        if item.get_item("갭금액(원)")?.is_none() {
            item.set_item("갭금액(원)", 0i32.into_pyobject(py)?.into_any())?;
        }
        if item.get_item("갭비율")?.is_none() {
            item.set_item("갭비율", 0.0f64.into_pyobject(py)?.into_any())?;
        }
        return Ok(());
    }
    let sale_raw = match item.get_item("매매가")? {
        Some(b) => py_str(&b).unwrap_or_default(),
        None => String::new(),
    };
    let sale_obj = sale_raw.into_pyobject(py)?.into_any();
    let sale_won = sale_price_text_to_won(py, &sale_obj)?;
    if sale_won <= 0 {
        item.set_item("갭금액(원)", 0i32.into_pyobject(py)?.into_any())?;
        item.set_item("갭비율", 0.0f64.into_pyobject(py)?.into_any())?;
        return Ok(());
    }
    let gap = sale_won - prev;
    let ratio = gap as f64 / sale_won as f64;
    item.set_item("갭금액(원)", gap.into_pyobject(py)?.into_any())?;
    item.set_item("갭비율", ratio.into_pyobject(py)?.into_any())?;
    Ok(())
}

fn now_string(py: Python<'_>) -> PyResult<String> {
    let helpers = py.import("src.utils.helpers")?;
    let dt = helpers.getattr("DateTimeHelper")?;
    let s = dt.getattr("now_string")?.call0()?;
    s.extract::<String>()
}

fn float_err(py: Python<'_>, e: IntErr) -> PyErr {
    let _ = py;
    match e {
        IntErr::Value => {
            pyo3::exceptions::PyValueError::new_err("could not convert string to float")
        }
        IntErr::Type => pyo3::exceptions::PyTypeError::new_err(
            "float() argument must be a string or a number",
        ),
        IntErr::Overflow => {
            pyo3::exceptions::PyOverflowError::new_err("float() argument out of range")
        }
    }
}

fn opt_str(ob: Option<&Bound<'_, PyAny>>, py: Python<'_>, default: &str) -> PyResult<String> {
    let _ = py;
    match ob {
        Some(b) if b.is_truthy()? => py_str(b),
        _ => Ok(default.to_string()),
    }
}

#[pyfunction]
#[pyo3(signature = (article, complex_name, complex_id, requested_trade_type = None, *, asset_type = None, mode = None, lat = None, lon = None, zoom = None, marker_id = None))]
fn normalize_article_payload(
    article: &Bound<'_, PyAny>,
    complex_name: &Bound<'_, PyAny>,
    complex_id: &Bound<'_, PyAny>,
    requested_trade_type: Option<&Bound<'_, PyAny>>,
    asset_type: Option<&Bound<'_, PyAny>>,
    mode: Option<&Bound<'_, PyAny>>,
    lat: Option<&Bound<'_, PyAny>>,
    lon: Option<&Bound<'_, PyAny>>,
    zoom: Option<&Bound<'_, PyAny>>,
    marker_id: Option<&Bound<'_, PyAny>>,
) -> PyResult<Py<PyAny>> {
    let py = article.py();
    // NOTE: keyword defaults are None here instead of Python's "".
    // Every use below is truthiness-based (`x or ...`), where None and ""
    // behave identically.
    let ad: Bound<'_, PyDict> = match article.cast::<PyDict>() {
        Ok(d) => d.to_owned(),
        Err(_) => {
            return Err(pyo3::exceptions::PyAttributeError::new_err(
                "object has no attribute 'get'",
            ));
        }
    };
    let (trade_obj, trade_str) = detect_trade_type(&ad, py, requested_trade_type)?;
    let tt = trade_str.as_deref();
    let (sale_price, deposit, monthly) = normalize_price_fields(&ad, py, tt)?;

    let mut area_sqm = to_float(
        first(&ad, py, &["area1", "spc1", "supplyArea", "articleArea"], None)?,
        0.0,
    );
    let supply_sqm = area_sqm;
    let exclusive_sqm = to_float(
        first(&ad, py, &["area2", "spc2", "exclusiveArea"], None)?,
        0.0,
    );
    if area_sqm <= 0.0 {
        area_sqm = to_float(
            first(&ad, py, &["area2", "spc2", "exclusiveArea"], None)?,
            0.0,
        );
    }
    let pyeong = if area_sqm > 0.0 {
        py_round(area_sqm * 0.3025, 1)
    } else {
        0.0
    };
    let price_text = if tt == Some("매매") {
        sale_price.clone()
    } else {
        deposit.clone()
    };
    let price_int = {
        let o = price_text.into_pyobject(py)?.into_any();
        price_to_int(Some(o))?
    };

    let floor = py_strip(&first_str(&ad, py, &["floorInfo", "floor"], "")?).to_string();
    let direction = py_strip(&first_str(&ad, py, &["direction"], "")?).to_string();
    let mut dir_parts: Vec<&str> = Vec::new();
    if !floor.is_empty() {
        dir_parts.push(&floor);
    }
    if !direction.is_empty() {
        dir_parts.push(&direction);
    }
    let floor_info = py_strip(&dir_parts.join(" ")).to_string();

    let feature = match first(
        &ad,
        py,
        &["articleFeatureDesc", "articleFeatureDescription", "tagList", "featureDesc"],
        None,
    )? {
        Some(b) => {
            if let Ok(l) = b.cast::<PyList>() {
                let mut parts: Vec<String> = Vec::new();
                for x in l.iter() {
                    if x.is_truthy()? {
                        parts.push(py_str(&x)?);
                    }
                }
                parts.join(", ")
            } else if b.is_truthy()? {
                py_str(&b)?
            } else {
                String::new()
            }
        }
        None => String::new(),
    };

    let confirm_ymd = py_strip(&first_str(
        &ad,
        py,
        &["articleConfirmYmd", "confirmYmd", "atclCfmYmd"],
        "",
    )?)
    .to_string();
    let building_name = py_strip(&first_str(
        &ad,
        py,
        &["buildingName", "bildNm", "dongNm"],
        "",
    )?)
    .to_string();
    let area_name = py_strip(&first_str(
        &ad,
        py,
        &["areaName", "area1Name", "ptpNm"],
        "",
    )?)
    .to_string();
    let same_addr_cnt = py_int_or_zero(first(
        &ad,
        py,
        &["sameAddrCnt", "sameAddressCount", "sameAddrCount"],
        None,
    )?)?;
    let cp_name = py_strip(&first_str(&ad, py, &["cpName", "cpNm", "providerName"], "")?).to_string();
    let realtor_name = py_strip(&first_str(
        &ad,
        py,
        &["realtorName", "realtorNm", "agentName", "brokerageName"],
        "",
    )?)
    .to_string();
    let realtor_id =
        py_strip(&first_str(&ad, py, &["realtorId", "realtorNo", "agentId"], "")?).to_string();
    let same_addr_max = py_strip(&first_str(
        &ad,
        py,
        &["sameAddrMaxPrc", "sameAddrMaxPrice"],
        "",
    )?)
    .to_string();
    let same_addr_min = py_strip(&first_str(
        &ad,
        py,
        &["sameAddrMinPrc", "sameAddrMinPrice"],
        "",
    )?)
    .to_string();
    let verification_type = py_strip(&first_str(
        &ad,
        py,
        &["verificationTypeCode", "verificationType", "confirmType"],
        "",
    )?)
    .to_string();
    let detail_address = py_strip(&first_str(
        &ad,
        py,
        &["detailAddress", "dtlAddr", "addressDetail"],
        "",
    )?)
    .to_string();

    let is_direct = match first(
        &ad,
        py,
        &["isDirectTrade", "directTradeYn", "isDirect"],
        None,
    )? {
        Some(b) => {
            if let Ok(bb) = b.cast::<PyBool>() {
                if bb.is_true() {
                    "Y".to_string()
                } else {
                    "N".to_string()
                }
            } else {
                let token = if b.is_truthy()? { py_str(&b)? } else { String::new() };
                let token = py_strip(&token).to_uppercase();
                if token.is_empty() {
                    String::new()
                } else if token == "Y" || token == "TRUE" || token == "1" || token == "YES" {
                    "Y".to_string()
                } else {
                    "N".to_string()
                }
            }
        }
        None => String::new(),
    };

    let article_lat = to_float(first(&ad, py, &["latitude", "lat"], None)?, 0.0);
    let article_lon = to_float(first(&ad, py, &["longitude", "lon", "lng"], None)?, 0.0);
    let mut resolved_lat = match lat {
        None => 0.0,
        Some(b) => py_float(b).map_err(|e| float_err(py, e))?,
    };
    let mut resolved_lon = match lon {
        None => 0.0,
        Some(b) => py_float(b).map_err(|e| float_err(py, e))?,
    };
    if resolved_lat == 0.0 && article_lat != 0.0 {
        resolved_lat = article_lat;
    }
    if resolved_lon == 0.0 && article_lon != 0.0 {
        resolved_lon = article_lon;
    }

    let cid_str = opt_str(Some(complex_id), py, "")?;
    let cname_default = format!("단지_{cid_str}");
    let cname = if complex_name.is_truthy()? {
        py_str(complex_name)?
    } else {
        first_str(&ad, py, &["articleName"], &cname_default)?
    };

    let item = PyDict::new(py);
    item.set_item("단지명", cname)?;
    item.set_item("단지ID", opt_str(Some(complex_id), py, "")?)?;
    item.set_item(
        "매물ID",
        first_str(&ad, py, &["articleNo", "atclNo"], "")?,
    )?;
    item.set_item("거래유형", trade_obj)?;
    item.set_item("매매가", sale_price)?;
    item.set_item("보증금", deposit)?;
    item.set_item("월세", monthly.clone())?;
    if area_sqm > 0.0 {
        item.set_item("면적(㎡)", py_round(area_sqm, 2).into_pyobject(py)?.into_any())?;
    } else {
        item.set_item("면적(㎡)", 0.0f64.into_pyobject(py)?.into_any())?;
    }
    item.set_item("공급면적(㎡)", supply_sqm.into_pyobject(py)?.into_any())?;
    item.set_item("전용면적(㎡)", exclusive_sqm.into_pyobject(py)?.into_any())?;
    item.set_item("면적소스", "list_api")?;
    item.set_item("면적정밀도", "목록 표기값")?;
    item.set_item("면적(평)", pyeong.into_pyobject(py)?.into_any())?;
    let pp = if pyeong > 0.0 {
        pp_calculate(py, price_int, pyeong)?
    } else {
        0
    };
    item.set_item("평당가", pp.into_pyobject(py)?.into_any())?;
    item.set_item("평당가_표시", pp_format(pp))?;
    item.set_item("층/방향", floor_info)?;
    item.set_item("타입/특징", if feature.is_empty() { String::new() } else { feature })?;
    item.set_item("확인일", confirm_ymd)?;
    item.set_item("동", building_name)?;
    item.set_item("타입명", area_name)?;
    item.set_item("동일주소건수", same_addr_cnt.into_pyobject(py)?.into_any())?;
    item.set_item("동일주소최고가", same_addr_max)?;
    item.set_item("동일주소최저가", same_addr_min)?;
    item.set_item("확인유형", verification_type)?;
    item.set_item("상세주소", detail_address)?;
    item.set_item("직거래", is_direct)?;
    item.set_item("중개ID", realtor_id)?;
    item.set_item("정보제공", cp_name)?;
    item.set_item("수집시각", now_string(py)?)?;
    item.set_item("자산유형", detect_asset_type(&ad, py, asset_type)?)?;
    item.set_item("수집모드", opt_str(mode, py, "complex")?)?;
    item.set_item("위도", resolved_lat.into_pyobject(py)?.into_any())?;
    item.set_item("경도", resolved_lon.into_pyobject(py)?.into_any())?;
    let zoom_v: i128 = match zoom {
        Some(b) => {
            if b.is_truthy()? {
                py_int(b).map_err(|e| int_error(py, e))?
            } else {
                0
            }
        }
        None => 0,
    };
    item.set_item("줌", zoom_v.into_pyobject(py)?.into_any())?;
    item.set_item("마커ID", opt_str(marker_id, py, "")?)?;
    item.set_item("부동산상호", realtor_name)?;
    item.set_item("중개사이름", "")?;
    item.set_item("전화1", "")?;
    item.set_item("전화2", "")?;
    item.set_item("기전세금(원)", 0i32.into_pyobject(py)?.into_any())?;
    item.set_item("전세_기간(년)", 0i32.into_pyobject(py)?.into_any())?;
    item.set_item("전세_기간내_최고(원)", 0i32.into_pyobject(py)?.into_any())?;
    item.set_item("전세_기간내_최저(원)", 0i32.into_pyobject(py)?.into_any())?;
    item.set_item("갭금액(원)", 0i32.into_pyobject(py)?.into_any())?;
    item.set_item("갭비율", 0.0f64.into_pyobject(py)?.into_any())?;

    let mut quality_errors: Vec<String> = Vec::new();
    if let Some(v) = item.get_item("매물ID")? {
        if let Ok(s) = v.cast::<PyString>() {
            if s.to_string().is_empty() {
                quality_errors.push("missing_article_id".to_string());
            }
        }
    }
    if area_sqm <= 0.0 {
        quality_errors.push("missing_area".to_string());
    }
    let monthly_int = {
        let o = monthly.into_pyobject(py)?.into_any();
        price_to_int(Some(o))?
    };
    if price_int <= 0 && !(tt == Some("월세") && monthly_int > 0) {
        quality_errors.push("missing_price".to_string());
    }
    let qe = PyList::empty(py);
    for e in quality_errors {
        qe.append(e)?;
    }
    item.set_item("데이터품질오류", &qe)?;
    enrich_gap_fields(py, &item)?;
    Ok(item.into_any().unbind())
}

#[pymodule]
fn fa_src_core_services_response_capture_normalize_article_payload(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(normalize_article_payload, m)?)?;
    Ok(())
}
