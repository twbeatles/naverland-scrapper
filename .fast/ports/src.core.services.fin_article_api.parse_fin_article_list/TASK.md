# Port `src.core.services.fin_article_api.parse_fin_article_list` to Rust

You're in a Rust crate fast-anything generated for this: `D:\twbeatles-repos\naverland-scrapper\.fast\ports\src.core.services.fin_article_api.parse_fin_article_list`.
Write `parse_fin_article_list` in `src/lib.rs` so it behaves **exactly** like the Python below, and runs fast.
Only edit files in this folder. Don't touch the Python project.

## The original (src/core/services/fin_article_api.py:153)

```python
def parse_fin_article_list(payload: Any) -> dict | None:
    """Validate the envelope and expand groups.

    Returns ``None`` for error envelopes / missing keys (caller falls back);
    an explicit empty ``list`` is a valid, complete page.
    """
    if not isinstance(payload, dict):
        return None
    if payload.get("isSuccess") is False:
        return None
    code = str(payload.get("detailCode", "") or "").strip().lower()
    if code and code != "success":
        return None
    result = payload.get("result")
    if not isinstance(result, dict):
        return None
    groups = result.get("list")
    if not isinstance(groups, list):
        return None
    articles: list[Any] = []
    for group in groups:
        if not isinstance(group, dict):
            articles.append(group)
            continue
        dup = _dict(group.get("duplicatedArticleInfo"))
        ads = dup.get("articleInfoList")
        if not isinstance(ads, list) or not ads:
            ads = [group.get("representativeArticleInfo")]
        for ad in ads:
            articles.append(
                fin_article_to_legacy(ad, group=group) if isinstance(ad, dict) else ad
            )
    last_info = result.get("lastInfo")
    return {
        "articles": articles,
        "group_count": len(groups),
        "has_next": bool(result.get("hasNextPage")),
        "last_info": list(last_info) if isinstance(last_info, list) else [],
        "seed": str(result.get("seed", "") or ""),
        "total_count": int(result.get("totalCount", 0) or 0),
    }
```

## Helpers it calls

Port these as private Rust functions in the same crate (they stay in Python for everyone else).

```python
def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}
```

```python
def fin_article_to_legacy(article: dict, *, group: dict | None = None) -> dict:
    """Reshape one fin ad into new.land Article API field names."""
    article = _dict(article)
    group = _dict(group)
    trade_code = str(article.get("tradeType", "") or "").strip().upper()
    price = _dict(article.get("priceInfo"))
    space = _dict(article.get("spaceInfo"))
    detail = _dict(article.get("articleDetail"))
    verification = _dict(article.get("verificationInfo"))
    broker = _dict(article.get("brokerInfo"))
    coords = _dict(_dict(article.get("address")).get("coordinates"))

    if trade_code == "A1":
        price_text = format_man_price(won_to_man(price.get("dealPrice")))
    else:
        price_text = format_man_price(won_to_man(price.get("warrantyPrice")))
    rent_text = ""
    if trade_code == "B2":
        rent_text = format_man_price(won_to_man(price.get("rentPrice")))
        if price_text and rent_text:
            price_text = f"{price_text}/{rent_text}"
        elif rent_text:
            price_text = f"0/{rent_text}"

    group_info = _dict(group.get("duplicatedArticleInfo"))
    group_ads = group_info.get("articleInfoList")
    same_count = len(group_ads) if isinstance(group_ads, list) else 0
    same_max, same_min = _group_price_range(
        _dict(group_info.get("representativePriceInfo")), trade_code
    )
    confirm = str(verification.get("articleConfirmDate", "") or "").replace("-", "")
    real_estate = str(article.get("realEstateType", "") or "").strip().upper()

    return {
        "articleNo": str(article.get("articleNumber", "") or "").strip(),
        "articleName": str(article.get("articleName", "") or ""),
        "tradeTypeCode": trade_code,
        "tradeTypeName": FIN_TRADE_CODE_MAP.get(trade_code, ""),
        "realEstateTypeCode": _ASSET_BY_REAL_ESTATE_TYPE.get(real_estate, ""),
        "dealOrWarrantPrc": price_text,
        "rentPrc": rent_text,
        "area1": space.get("supplySpace") or 0,
        "area2": space.get("exclusiveSpace") or 0,
        "areaName": str(space.get("supplySpaceName", "") or ""),
        "floorInfo": str(detail.get("floorInfo", "") or ""),
        "direction": direction_label(detail.get("direction")),
        "articleFeatureDesc": str(detail.get("articleFeatureDescription", "") or ""),
        "articleConfirmYmd": confirm,
        "buildingName": str(article.get("dongName", "") or ""),
        "sameAddrCnt": same_count,
        "sameAddrMaxPrc": same_max,
        "sameAddrMinPrc": same_min,
        "verificationTypeCode": str(verification.get("verificationType", "") or ""),
        "isDirectTrade": bool(detail.get("directTrade", False)),
        "realtorName": str(broker.get("brokerageName", "") or ""),
        "cpName": str(broker.get("brokerName", "") or broker.get("cpId", "") or ""),
        "latitude": coords.get("yCoordinate") or 0,
        "longitude": coords.get("xCoordinate") or 0,
        "managementFeeAmount": price.get("managementFeeAmount"),
    }
```

## Real calls

fast-anything recorded 240 real calls (out of 300 while the app ran). A few:

```
parse_fin_article_list({"isSuccess": True, "detailCode": "success", "result": {"seed": "s", "lastInfo": [], "…  ->  {"articles": [{"articleNo": "0", "articleName": "헬리오시티", "t…
parse_fin_article_list({"isSuccess": True, "detailCode": "success", "result": {"seed": "s", "lastInfo": [], "…  ->  {"articles": [{"articleNo": "0", "articleName": "헬리오시티", "t…
parse_fin_article_list({"isSuccess": True, "detailCode": "success", "result": {"seed": "s", "lastInfo": [], "…  ->  {"articles": [{"articleNo": "0", "articleName": "헬리오시티", "t…
parse_fin_article_list({"isSuccess": True, "detailCode": "success", "result": {"seed": "s", "lastInfo": [], "…  ->  {"articles": [{"articleNo": "0", "articleName": "헬리오시티", "t…
parse_fin_article_list({"isSuccess": True, "detailCode": "success", "result": {"seed": "s", "lastInfo": [], "…  ->  {"articles": [{"articleNo": "0", "articleName": "헬리오시티", "t…
parse_fin_article_list({"isSuccess": True, "detailCode": "success", "result": {"seed": "s", "lastInfo": [], "…  ->  {"articles": [{"articleNo": "0", "articleName": "헬리오시티", "t…
parse_fin_article_list({"isSuccess": True, "detailCode": "success", "result": {"seed": "s", "lastInfo": [], "…  ->  {"articles": [{"articleNo": "0", "articleName": "헬리오시티", "t…
parse_fin_article_list({"isSuccess": True, "detailCode": "success", "result": {"seed": "s", "lastInfo": [], "…  ->  {"articles": [{"articleNo": "0", "articleName": "헬리오시티", "t…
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
- Note: calls _dict, fin_article_to_legacy, they get ported together with it.

## Check

Run `cargo check` here. Then fast-anything builds the crate in release mode and replays all 300 recorded calls against it
(`fast-anything verify src.core.services.fin_article_api.parse_fin_article_list`).
