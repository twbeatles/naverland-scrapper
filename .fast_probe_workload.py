"""fast-anything scan workload: pure-CPU paths at realistic volume (no network/GUI)."""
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


def _ad(number, *, trade="A1", deal=3100000000, warranty=0, rent=0, direction="WS"):
    return {
        "complexName": "헬리오시티",
        "complexNumber": 111515,
        "articleNumber": number,
        "articleName": "헬리오시티",
        "dongName": "106",
        "tradeType": trade,
        "realEstateType": "A01",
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


LAYER = (
    "NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zj"
    "LrY4CSMsAjAICsfQQF9qTLPQQALAAr1GLWOFIAjOGHpEICbGFGiAukA"
)
LINK = "https://fin.land.naver.com/map?layer=" + LAYER
CENTER = "https://fin.land.naver.com/map?center=3zhF48-2AM354"


def main():
    groups = [_group([_ad(str(i)), _ad(str(i) + "b")]) for i in range(25)]
    payload = {
        "isSuccess": True,
        "detailCode": "success",
        "result": {"seed": "s", "lastInfo": [], "hasNextPage": False,
                   "totalCount": len(groups), "list": groups},
    }
    n = 300
    for _ in range(n):
        lz_decompress_from_uri(LAYER)
        decode_layer_stack(LAYER)
        parse_fin_map_link(LINK)
        parse_map_center(CENTER)
        decode_base62_coord("2AM354")
        encode_base62_coord(126.9779692)
        parsed = parse_fin_article_list(payload)
        for art in parsed["articles"][:4]:
            legacy = fin_article_to_legacy(art)
            normalize_article_payload(legacy, "헬리오시티", "111515", "매매")
        won_to_man(3100000000)
        format_man_price(310000)
        PriceConverter.to_int("31억 5,000")
        PriceConverter.to_string(310000)
        AreaConverter.sqm_to_pyeong(84.95)
        sale_price_text_to_won("31억 5,000")
        enrich_gap_fields({"거래유형": "매매", "매매가": "31억", "기전세금(원)": 2500000000})
        viewport_bounds(37.4976, 127.1072, 15)
        build_grid_sweep_coords(37.4976, 127.1072, 15, rings=1)
    print(f"done iterations={n}")


if __name__ == "__main__":
    main()
