"""fast-anything scan workload: pure-CPU paths at realistic volume (no network/GUI).

R5: inputs cycle through 20+ distinct variants (layer strings, trades,
assets, zooms, rings, Korea coords) so recordings cover more than one
fixed sample. Wall time stays comparable to the single-input version.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.core.services.fin_article_api import (
    fin_article_to_legacy,
    format_man_price,
    parse_fin_article_list,
    won_to_man,
)
from src.core.services.fin_land_codec import (
    decode_base62_coord,
    decode_layer_stack,
    encode_base62_coord,
    lz_decompress_from_uri,
    parse_fin_map_link,
    parse_map_center,
)
from src.core.services.gap_analysis import enrich_gap_fields, sale_price_text_to_won
from src.core.services.map_geometry import build_grid_sweep_coords, viewport_bounds
from src.core.services.response_capture import normalize_article_payload
from src.utils.helpers import AreaConverter, PriceConverter


def _ad(number, *, trade="A1", deal=3100000000, warranty=0, rent=0,
        direction="WS", asset="A01", dong="106", damaged=False):
    if damaged:
        return {"articleNumber": number}
    return {
        "complexName": "헬리오시티",
        "complexNumber": 111515,
        "articleNumber": number,
        "articleName": "헬리오시티" if asset != "A05" else "망원동빌라",
        "dongName": dong,
        "tradeType": trade,
        "realEstateType": asset,
        "spaceInfo": {"supplySpace": 110.17, "exclusiveSpace": 84.95},
        "verificationInfo": {"verificationType": "OWNER", "articleConfirmDate": "2026-10-22"},
        "brokerInfo": {"brokerageName": "송파로얄공인중개사사무소"},
        "articleDetail": {"direction": direction, "floorInfo": "33/35"},
        "address": {"coordinates": {"xCoordinate": 127.103534, "yCoordinate": 37.496765}},
        "priceInfo": {"dealPrice": deal, "warrantyPrice": warranty, "rentPrice": rent},
    }


def _group(ads):
    return {
        "representativeArticleInfo": ads[0],
        "duplicatedArticleInfo": {
            "representativePriceInfo": {
                "dealPrice": {"minPrice": 3000000000, "maxPrice": 3100000000},
            },
            "realtorCount": len(ads),
            "articleInfoList": ads,
        },
    }


# R5: distinct layer inputs — live complex layer, home layer, malformed,
# whitespace-padded, truncated.
LAYER_COMPLEX = (
    "NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zj"
    "LrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWOFIAjOGHpEICbGFGiAukA"
)
LAYER_HOME = "NobwRAlgJmBcYAsD2BbApmANGAzmghgE4DGCACkfijnCAL50C6QA"
LAYERS = [
    LAYER_COMPLEX,
    LAYER_HOME,
    "zzzz",
    "not*valid",
    f"  {LAYER_COMPLEX}  ",
    LAYER_COMPLEX[:40],
]
LINKS = [f"https://fin.land.naver.com/map?layer={layer}" for layer in LAYERS]
CENTERS = [
    "https://fin.land.naver.com/map?center=3zhF48-2AM354",
    "https://fin.land.naver.com/map?center=3zhF48-2AM354&zoom=12",
]
COORDS = [
    (37.496765, 127.103534),  # 송파 헬리오시티
    (37.5608, 126.9888),  # 서울 중부
    (35.1796, 129.0756),  # 부산
    (33.3893, 126.5340),  # 제주
    (38.6155, 127.3000),  # 북부 경계付近
]
BASE62 = ["2AM354", "3zhF48"]
ZOOMS = list(range(10, 20))  # 10..19
RINGS = [0, 1, 2, 3]

# R5: distinct article inputs — 매매/전세/월세 × APT/빌라 × 손상/공백.
_AD_VARIANTS = [
    dict(trade="A1", deal=3100000000, asset="A01"),
    dict(trade="B1", warranty=2500000000, asset="A01"),
    dict(trade="B2", warranty=100000000, rent=800000, asset="A01"),
    dict(trade="A1", deal=450000000, asset="A05", dong="망원동"),
    dict(trade="B1", warranty=200000000, asset="A06", dong="연남동"),
    dict(trade="B2", warranty=50000000, rent=500000, asset="C02", dong="합정동"),
    dict(damaged=True),
    dict(trade="A1", deal=1250000000, asset="A04", direction=" SE "),
]
_GAP_VARIANTS = [
    {"거래유형": "매매", "매매가": "31억", "기전세금(원)": 2500000000},
    {"거래유형": "전세", "보증금": "25억", "기전세금(원)": 2400000000},
    {"거래유형": "월세", "보증금": "1억", "월세": "80", "기전세금(원)": 0},
    {"거래유형": "매매", "매매가": "4억 5,000", "기전세금(원)": 300000000},
    {"거래유형": "매매", "매매가": "", "기전세금(원)": 0},
]
_PRICE_TEXTS = ["31억 5,000", "4억 5,000", "25억", "1억/80", "9,500"]


def _payload_for(i: int) -> dict:
    variant = _AD_VARIANTS[i % len(_AD_VARIANTS)]
    groups = [
        _group([_ad(f"{i}-{j}", **variant), _ad(f"{i}-{j}b", **variant)])
        for j in range(3)
    ]
    return {
        "isSuccess": True,
        "detailCode": "success",
        "result": {"seed": f"s-{i}", "lastInfo": [], "hasNextPage": False,
                   "totalCount": len(groups), "list": groups},
    }


def main():
    n = 300
    for i in range(n):
        layer = LAYERS[i % len(LAYERS)]
        lz_decompress_from_uri(layer)
        decode_layer_stack(layer)
        parse_fin_map_link(LINKS[i % len(LINKS)])
        parse_map_center(CENTERS[i % len(CENTERS)])
        decode_base62_coord(BASE62[i % len(BASE62)])
        encode_base62_coord(126.9779692 + (i % 7) * 0.01)
        parsed = parse_fin_article_list(_payload_for(i))
        lat, lon = COORDS[i % len(COORDS)]
        for art in parsed["articles"][:4]:
            legacy = fin_article_to_legacy(art)
            normalize_article_payload(legacy, "헬리오시티", "111515", "매매")
        won_to_man(3100000000 - i * 1000)
        format_man_price(310000 - i)
        PriceConverter.to_int(_PRICE_TEXTS[i % len(_PRICE_TEXTS)])
        PriceConverter.to_string(310000 - i)
        AreaConverter.sqm_to_pyeong(84.95 + (i % 5))
        sale_price_text_to_won(_PRICE_TEXTS[i % len(_PRICE_TEXTS)])
        enrich_gap_fields(dict(_GAP_VARIANTS[i % len(_GAP_VARIANTS)]))
        viewport_bounds(lat, lon, ZOOMS[i % len(ZOOMS)])
        build_grid_sweep_coords(lat, lon, ZOOMS[i % len(ZOOMS)], rings=RINGS[i % len(RINGS)])
    distinct = (
        len(LAYERS) + len(CENTERS) + len(COORDS) + len(BASE62)
        + len(ZOOMS) + len(RINGS) + len(_AD_VARIANTS)
        + len(_GAP_VARIANTS) + len(_PRICE_TEXTS)
    )
    print(f"done iterations={n} distinct_input_kinds={distinct}")


if __name__ == "__main__":
    main()
