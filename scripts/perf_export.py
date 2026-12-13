"""E6: 대량 내보내기 응답성 계측(합성 1천·1만·5만 건, Excel/CSV/JSON).

판정 기준(계획): 합성 1만 건 저장에서 Qt 이벤트 지연이 반복적으로 500ms를
넘으면 백그라운드 이전을 진행한다. 이 스크립트는 같은 조건에서 동기 저장의
벽시계·파일 크기를 반복 측정해 그 판단 근거를 남긴다.
"""

import os
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.core.export import DataExporter  # noqa: E402


def _synthetic_items(n: int) -> list[dict]:
    items = []
    for i in range(n):
        items.append(
            {
                "단지명": f"테스트단지{i % 997}",
                "단지ID": str(10000 + (i % 997)),
                "매물ID": f"M{i}",
                "자산유형": "APT" if i % 7 else "VL",
                "거래유형": ("매매", "전세", "월세")[i % 3],
                "매매가": "10억 2,000",
                "보증금": "2억",
                "월세": "50",
                "면적(㎡)": 84.95,
                "면적(평)": 25.7,
                "층/방향": "10/20층 남향",
                "타입/특징": "올수리 역세권",
                "중개사무소": "테스트공인중개사",
                "확인일자": "2026-12-06",
                "price_int": 102000,
            }
        )
    return items


def _measure(kind: str, items: list, tmp: Path) -> dict:
    exporter = DataExporter(list(items))
    path = tmp / f"bench_{len(items)}_{kind}"
    start = time.perf_counter()
    if kind == "xlsx":
        result = exporter.export_excel(path.with_suffix(".xlsx"))
    elif kind == "csv":
        result = exporter.export_csv(path.with_suffix(".csv"))
    else:
        result = exporter.export_json(path.with_suffix(".json"))
    elapsed = time.perf_counter() - start
    ok = bool(getattr(result, "ok", result))
    size = 0
    out = getattr(result, "path", None) or str(path.with_suffix(f".{kind}"))
    try:
        size = Path(str(out)).stat().st_size
    except OSError:
        size = 0
    return {"ok": ok, "elapsed_sec": round(elapsed, 3), "bytes": size}


def main() -> int:
    # R6: 시간과 메모리 측정을 분리한다. tracemalloc을 켠 채로 재면 벽시계가
    # 5~8배 부풀려지므로(10k json 1.003s → 실제 0.135s), 판정은 순수 벽시계로
    # 하고 최대 할당은 별도 실행에서 잰다.
    timings: dict[tuple[int, str], tuple[float, float]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for count in (1000, 10000, 50000):
            items = _synthetic_items(count)
            for kind in ("csv", "json", "xlsx"):
                samples = []
                for _ in range(2):
                    samples.append(_measure(kind, items, tmp_path)["elapsed_sec"])
                timings[(count, kind)] = (min(samples), max(samples))
                print(
                    f"items={count} kind={kind} "
                    f"min={min(samples):.3f}s max={max(samples):.3f}s",
                    flush=True,
                )
    peaks: dict[tuple[int, str], int] = {}
    tracemalloc.start()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for count in (1000, 10000, 50000):
                items = _synthetic_items(count)
                for kind in ("csv", "json", "xlsx"):
                    _measure(kind, items, tmp_path)
                    _current, peak = tracemalloc.get_traced_memory()
                    peaks[(count, kind)] = peak
                    print(
                        f"items={count} kind={kind} "
                        f"peak_alloc={peak / 1e6:.1f}MB",
                        flush=True,
                    )
                    tracemalloc.reset_peak()
    finally:
        tracemalloc.stop()
    threshold_hits = [
        kind
        for (count, kind), (lo, _hi) in timings.items()
        if count == 10000 and lo > 0.5
    ]
    print(f"10k>500ms kinds (real wall clock): {threshold_hits or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
