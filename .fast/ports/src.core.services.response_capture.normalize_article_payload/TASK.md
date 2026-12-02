# Port `src.core.services.response_capture.normalize_article_payload` to Rust

You're in a Rust crate fast-anything generated for this: `D:\twbeatles-repos\naverland-scrapper\.fast\ports\src.core.services.response_capture.normalize_article_payload`.
Write `normalize_article_payload` in `src/lib.rs` so it behaves **exactly** like the Python below, and runs fast.
Only edit files in this folder. Don't touch the Python project.

## The original (src/core/services/response_capture.py:139)

```python
def normalize_article_payload(
    article: dict[str, Any],
    complex_name: str,
    complex_id: str,
    requested_trade_type: str = "",
    *,
    asset_type: str = "",
    mode: str = "complex",
    lat: float | None = None,
    lon: float | None = None,
    zoom: int | None = None,
    marker_id: str = "",
) -> dict[str, Any]:
    trade_type = detect_trade_type(article, requested_trade_type=requested_trade_type)
    sale_price, deposit, monthly = normalize_price_fields(article, trade_type)

    area_sqm = _to_float(
        _first(article, "area1", "spc1", "supplyArea", "articleArea", default=0.0)
    )
    supply_sqm = area_sqm
    exclusive_sqm = _to_float(
        _first(article, "area2", "spc2", "exclusiveArea", default=0.0)
    )
    if area_sqm <= 0:
        area_sqm = _to_float(
            _first(article, "area2", "spc2", "exclusiveArea", default=0.0)
        )
    pyeong = AreaConverter.sqm_to_pyeong(area_sqm) if area_sqm > 0 else 0.0
    price_text = sale_price if trade_type == "매매" else deposit
    price_int = PriceConverter.to_int(price_text)
    floor = str(_first(article, "floorInfo", "floor", default="")).strip()
    direction = str(_first(article, "direction", default="")).strip()
    floor_info = " ".join(part for part in [floor, direction] if part).strip()
    feature = _first(
        article,
        "articleFeatureDesc",
        "articleFeatureDescription",
        "tagList",
        "featureDesc",
        default="",
    )
    if isinstance(feature, list):
        feature = ", ".join(str(x) for x in feature if x)

    confirm_ymd = str(
        _first(article, "articleConfirmYmd", "confirmYmd", "atclCfmYmd", default="")
    ).strip()
    building_name = str(
        _first(article, "buildingName", "bildNm", "dongNm", default="")
    ).strip()
    area_name = str(
        _first(article, "areaName", "area1Name", "ptpNm", default="")
    ).strip()
    same_addr_cnt_raw = _first(
        article, "sameAddrCnt", "sameAddressCount", "sameAddrCount", default=""
    )
    try:
        same_addr_cnt = int(same_addr_cnt_raw or 0)
    except (TypeError, ValueError):
        same_addr_cnt = 0
    cp_name = str(_first(article, "cpName", "cpNm", "providerName", default="")).strip()
    # List API often includes realtorName — fill 부동산상호 without detail fetch (2026-08-12).
    realtor_name = str(
        _first(
            article,
            "realtorName",
            "realtorNm",
            "agentName",
            "brokerageName",
            default="",
        )
    ).strip()
    realtor_id = str(
        _first(article, "realtorId", "realtorNo", "agentId", default="")
    ).strip()
    same_addr_max = str(
        _first(article, "sameAddrMaxPrc", "sameAddrMaxPrice", default="")
    ).strip()
    same_addr_min = str(
        _first(article, "sameAddrMinPrc", "sameAddrMinPrice", default="")
    ).strip()
    verification_type = str(
        _first(
            article,
            "verificationTypeCode",
            "verificationType",
            "confirmType",
            default="",
        )
    ).strip()
    detail_address = str(
        _first(article, "detailAddress", "dtlAddr", "addressDetail", default="")
    ).strip()
    direct_raw = _first(
        article, "isDirectTrade", "directTradeYn", "isDirect", default=""
    )
    if isinstance(direct_raw, bool):
        is_direct = "Y" if direct_raw else "N"
    else:
        token = str(direct_raw or "").strip().upper()
        if not token:
            is_direct = ""
        elif token in {"Y", "TRUE", "1", "YES"}:
            is_direct = "Y"
        else:
            is_direct = "N"

    article_lat = _to_float(_first(article, "latitude", "lat", default=0.0))
    article_lon = _to_float(_first(article, "longitude", "lon", "lng", default=0.0))
    resolved_lat = float(lat) if lat is not None else 0.0
    resolved_lon = float(lon) if lon is not None else 0.0
    if resolved_lat == 0.0 and article_lat:
        resolved_lat = article_lat
    if resolved_lon == 0.0 and article_lon:
        resolved_lon = article_lon

    item = {
        "단지명": str(
            complex_name or _first(article, "articleName", default=f"단지_{complex_id}")
        ),
        "단지ID": str(complex_id or ""),
        "매물ID": str(_first(article, "articleNo", "atclNo", default="")),
        "거래유형": trade_type,
        "매매가": sale_price,
        "보증금": deposit,
        "월세": monthly,
        "면적(㎡)": round(area_sqm, 2) if area_sqm > 0 else 0.0,
        "공급면적(㎡)": supply_sqm,
        "전용면적(㎡)": exclusive_sqm,
        "면적소스": "list_api",
        "면적정밀도": "목록 표기값",
        "면적(평)": pyeong,
        "평당가": PricePerPyeongCalculator.calculate(price_int, pyeong)
        if pyeong > 0
        else 0,
        "평당가_표시": PricePerPyeongCalculator.format(
            PricePerPyeongCalculator.calculate(price_int, pyeong) if pyeong > 0 else 0
        ),
        "층/방향": floor_info,
        "타입/특징": str(feature or ""),
        "확인일": confirm_ymd,
        "동": building_name,
        "타입명": area_name,
        "동일주소건수": same_addr_cnt,
        "동일주소최고가": same_addr_max,
        "동일주소최저가": same_addr_min,
        "확인유형": verification_type,
        "상세주소": detail_address,
        "직거래": is_direct,
        "중개ID": realtor_id,
        "정보제공": cp_name,
        "수집시각": DateTimeHelper.now_string(),
        "자산유형": detect_asset_type(article, fallback=asset_type),
        "수집모드": str(mode or "complex"),
        "위도": resolved_lat,
        "경도": resolved_lon,
        "줌": int(zoom or 0),
        "마커ID": str(marker_id or ""),
        "부동산상호": realtor_name,
        "중개사이름": "",
        "전화1": "",
        "전화2": "",
        "기전세금(원)": 0,
        "전세_기간(년)": 0,
        "전세_기간내_최고(원)": 0,
        "전세_기간내_최저(원)": 0,
        "갭금액(원)": 0,
        "갭비율": 0.0,
    }
    quality_errors = []
    if not item["매물ID"]:
        quality_errors.append("missing_article_id")
    if area_sqm <= 0:
        quality_errors.append("missing_area")
    if price_int <= 0 and not (
        trade_type == "월세" and PriceConverter.to_int(monthly) > 0
    ):
        quality_errors.append("missing_price")
    item["데이터품질오류"] = quality_errors
    return enrich_gap_fields(item)
```

## Helpers it calls

Port these as private Rust functions in the same crate (they stay in Python for everyone else).

```python
def _first(payload: dict[str, Any], *keys: str, default: Any = "") -> Any:
    for key in keys:
        value = payload.get(key)
        if value not in (None, ""):
            return value
    return default
```

```python
def _to_float(value: Any, default: float = 0.0) -> float:
    import math

    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else float(default)
    except (TypeError, ValueError):
        return float(default)
```

```python
def detect_asset_type(article: dict[str, Any], fallback: str = "") -> str:
    code = str(
        _first(
            article,
            "realEstateTypeCode",
            "rletTpCd",
            "estateType",
            default=fallback or "",
        )
    ).upper()
    if code in {"APT", "VL"}:
        return code
    name = str(
        _first(article, "realEstateTypeName", "rletTpNm", "estateTypeName", default="")
    )
    if any(token in name for token in ("빌라", "연립", "다세대")):
        return "VL"
    if any(token in name for token in ("아파트", "APT")):
        return "APT"
    return fallback or "APT"
```

```python
def detect_trade_type(article: dict[str, Any], requested_trade_type: str = "") -> str:
    trade_name = str(
        _first(article, "tradeTypeName", "tradTpNm", default=requested_trade_type or "")
    ).strip()
    if trade_name in ("매매", "전세", "월세"):
        return trade_name

    trade_code = str(
        _first(article, "tradeTypeCode", "tradeType", "tradTpCd", default="")
    ).upper()
    return TRADE_CODE_MAP.get(trade_code, requested_trade_type or "매매")
```

```python
def normalize_price_fields(
    article: dict[str, Any], trade_type: str
) -> tuple[str, str, str]:
    raw_price = str(
        _first(
            article,
            "dealOrWarrantPrc",
            "price",
            "priceText",
            "formattedPrice",
            default="",
        )
    ).strip()
    rent = str(_first(article, "rentPrc", "monthlyRent", default="")).strip()
    sale_price = ""
    deposit = ""
    monthly = ""

    if trade_type == "매매":
        sale_price = raw_price.replace("매매", "").strip()
    elif trade_type == "전세":
        deposit = raw_price.replace("전세", "").strip()
    else:
        raw_monthly = raw_price.replace("월세", "").strip()
        if "/" in raw_monthly:
            left, _, right = raw_monthly.partition("/")
            deposit = left.strip()
            monthly = right.strip()
        else:
            deposit = raw_monthly
        if not monthly and rent:
            monthly = rent

    return sale_price, deposit, monthly
```

## Real calls

fast-anything recorded 400 real calls (out of 1,200 while the app ran). A few:

```
normalize_article_payload({"articleNo": "", "articleName": "헬리오시티", "tradeTypeCode": "", "tradeTypeName": "",…  ->  {"단지명": "헬리오시티", "단지ID": "111515", "매물ID": "", "거래유형": "매매"…
normalize_article_payload({"articleNo": "", "articleName": "헬리오시티", "tradeTypeCode": "", "tradeTypeName": "",…  ->  {"단지명": "헬리오시티", "단지ID": "111515", "매물ID": "", "거래유형": "매매"…
normalize_article_payload({"articleNo": "", "articleName": "헬리오시티", "tradeTypeCode": "", "tradeTypeName": "",…  ->  {"단지명": "헬리오시티", "단지ID": "111515", "매물ID": "", "거래유형": "매매"…
normalize_article_payload({"articleNo": "", "articleName": "헬리오시티", "tradeTypeCode": "", "tradeTypeName": "",…  ->  {"단지명": "헬리오시티", "단지ID": "111515", "매물ID": "", "거래유형": "매매"…
normalize_article_payload({"articleNo": "", "articleName": "헬리오시티", "tradeTypeCode": "", "tradeTypeName": "",…  ->  {"단지명": "헬리오시티", "단지ID": "111515", "매물ID": "", "거래유형": "매매"…
normalize_article_payload({"articleNo": "", "articleName": "헬리오시티", "tradeTypeCode": "", "tradeTypeName": "",…  ->  {"단지명": "헬리오시티", "단지ID": "111515", "매물ID": "", "거래유형": "매매"…
normalize_article_payload({"articleNo": "", "articleName": "헬리오시티", "tradeTypeCode": "", "tradeTypeName": "",…  ->  {"단지명": "헬리오시티", "단지ID": "111515", "매물ID": "", "거래유형": "매매"…
normalize_article_payload({"articleNo": "", "articleName": "헬리오시티", "tradeTypeCode": "", "tradeTypeName": "",…  ->  {"단지명": "헬리오시티", "단지ID": "111515", "매물ID": "", "거래유형": "매매"…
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
- Note: calls _first, _to_float, detect_asset_type, they get ported together with it.

## Check

Run `cargo check` here. Then fast-anything builds the crate in release mode and replays all 500 recorded calls against it
(`fast-anything verify src.core.services.response_capture.normalize_article_payload`).
