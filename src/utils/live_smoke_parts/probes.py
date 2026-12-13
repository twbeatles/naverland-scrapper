from __future__ import annotations

import asyncio
import threading

from src.core.services.article_api import (
    article_api_has_more_pages,
    article_api_list_count,
    build_article_api_url,
)
from src.core.services.detail_fetcher import fetch_mobile_article_detail

try:
    from playwright.async_api import async_playwright

    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    async_playwright = None
    PLAYWRIGHT_AVAILABLE = False
from src.utils.live_smoke_parts.helpers import (
    _append_reason,
    _build_smoke_line,
    _capture_response_status,
    _detail_field_presence,
    _navigate_probe,
    _new_smoke_page,
)


async def _run_home_probes(
    page, urls: list[str], timeout_ms: int
) -> tuple[bool, list[str]]:
    overall_ok = True
    messages: list[str] = []
    for url in urls:
        try:
            result = await _navigate_probe(page, url, timeout_ms)
            final_url = str(result["final_url"] or "")
            # new.land must be healthy; fin/m may 404 (2026-08) — report but don't fail overall smoke.
            is_new = "new.land.naver.com" in (url or "")
            is_fin_family = "fin.land.naver.com" in (
                url or ""
            ) or "m.land.naver.com" in (url or "")
            dead = "financial.pstatic.net/404" in final_url.lower()
            ok = bool(result["ok"]) and not (is_new and dead)
            if is_fin_family and dead:
                messages.append(
                    _build_smoke_line(
                        ok=True,
                        kind="host-health",
                        target=url,
                        final_url=final_url,
                        status=result["status"],
                        title=str(result["title"] or ""),
                        reason="fin_html_dead_degraded",
                        extra="severity=ok",
                    )
                )
                continue
            messages.append(
                _build_smoke_line(
                    ok=ok,
                    kind="home",
                    target=url,
                    final_url=final_url,
                    status=result["status"],
                    title=str(result["title"] or ""),
                    reason=str(result["reason"] or "")
                    + (";fin_html_dead" if dead else ""),
                )
            )
            overall_ok = overall_ok and ok
        except Exception as exc:
            messages.append(f"[fail] [home] {url} -> exception={exc}")
            overall_ok = False
    return overall_ok, messages


async def _run_article_api_probe(
    context, complex_id: str, timeout_ms: int
) -> tuple[bool, str, str, int | None]:
    cid = str(complex_id or "").strip()
    if not cid:
        return False, "[fail] [article-api] missing complex id", "", None

    trade_type = "매매"
    target_url = build_article_api_url("complexes", cid, trade_type, "APT", page=1)
    final_url = target_url
    status = None
    article_count = None
    pages_fetched = 0
    sample_article_id = ""
    reason = ""
    headers = {
        "accept": "application/json, text/plain, */*",
        "accept-language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        "referer": f"https://new.land.naver.com/complexes/{cid}",
    }

    if hasattr(context, "new_page"):
        page = None
        captured = {}
        captured_event = asyncio.Event()

        def _handle_request(request):
            try:
                url = str(getattr(request, "url", "") or "")
                if f"/api/articles/complex/{cid}" not in url or captured_event.is_set():
                    return
                captured["url"] = url
                captured["headers"] = dict(getattr(request, "headers", {}) or {})
                captured_event.set()
            except Exception:
                return None

        try:
            page = await _new_smoke_page(context)
            page.on("request", _handle_request)
            await page.goto(
                f"https://new.land.naver.com/complexes/{cid}",
                wait_until="domcontentloaded",
                timeout=max(1000, int(timeout_ms)),
            )
            try:
                await asyncio.wait_for(
                    captured_event.wait(), timeout=max(0.5, float(timeout_ms) / 1000.0)
                )
            except Exception:
                pass
            captured_url = str(captured.get("url", "") or "")
            captured_headers = dict(captured.get("headers", {}) or {})
            auth_header = str(
                captured_headers.get("authorization", "")
                or captured_headers.get("Authorization", "")
                or ""
            )
            if captured_url:
                target_url = captured_url
                final_url = captured_url
            if auth_header:
                headers["authorization"] = auth_header
            if captured_headers.get("referer"):
                headers["referer"] = str(captured_headers.get("referer") or "")
        except Exception as exc:
            reason = _append_reason(
                reason, f"article_api_auth_capture:{type(exc).__name__}"
            )
        finally:
            if page is not None:
                try:
                    await page.close()
                except Exception:
                    pass

    sample_realtor = ""
    try:
        response = await context.request.get(
            target_url,
            headers=headers,
            timeout=max(1000, int(timeout_ms)),
        )
        raw_status = getattr(response, "status", None)
        status = int(raw_status) if raw_status is not None else None
        if status is not None and status >= 400:
            reason = _append_reason(reason, f"article_api_http_{status}")
        payload = await response.json()
        article_list = payload.get("articleList") or payload.get("articles") or []
        if not isinstance(article_list, list):
            reason = _append_reason(reason, "article_list_not_list")
        else:
            pages_fetched = 1
            article_count = len(article_list)
            for article in article_list:
                if not isinstance(article, dict):
                    continue
                aid = str(
                    article.get("articleNo") or article.get("atclNo") or ""
                ).strip()
                if aid and not sample_article_id:
                    sample_article_id = aid
                if not sample_realtor:
                    sample_realtor = str(article.get("realtorName") or "").strip()
                if sample_article_id and sample_realtor:
                    break
            if article_count <= 0:
                reason = _append_reason(reason, "articles_empty")
            elif isinstance(payload, dict) and article_api_has_more_pages(
                payload, article_api_list_count(payload)
            ):
                page2_url = build_article_api_url(
                    "complexes", cid, trade_type, "APT", page=2
                )
                try:
                    response2 = await context.request.get(
                        page2_url,
                        headers=headers,
                        timeout=max(1000, int(timeout_ms)),
                    )
                    status2 = int(getattr(response2, "status", 0) or 0)
                    if status2 < 400:
                        payload2 = await response2.json()
                        list2 = (
                            payload2.get("articleList")
                            or payload2.get("articles")
                            or []
                        )
                        if isinstance(list2, list):
                            pages_fetched = 2
                            article_count = int(article_count or 0) + len(list2)
                            final_url = page2_url
                            for article in list2:
                                if not isinstance(article, dict):
                                    continue
                                aid = str(
                                    article.get("articleNo")
                                    or article.get("atclNo")
                                    or ""
                                ).strip()
                                if aid and not sample_article_id:
                                    sample_article_id = aid
                                if not sample_realtor:
                                    sample_realtor = str(
                                        article.get("realtorName") or ""
                                    ).strip()
                    else:
                        reason = _append_reason(
                            reason, f"article_api_page2_http_{status2}"
                        )
                except Exception as exc:
                    reason = _append_reason(
                        reason, f"article_api_page2:{type(exc).__name__}"
                    )
            if article_count and int(article_count) > 0 and not sample_realtor:
                reason = _append_reason(reason, "realtorName_missing")
    except Exception as exc:
        reason = _append_reason(
            reason, f"article_api_exception:{type(exc).__name__}:{exc}"
        )

    ok = (
        bool(status is None or status < 400)
        and article_count is not None
        and int(article_count) > 0
    )
    extra = (
        f"api_articles={status if status is not None else '-'} "
        f"tradeType=A1 "
        f"pages_fetched={pages_fetched} "
        f"article_count={article_count if article_count is not None else '-'} "
        f"sample_article={sample_article_id or '-'} "
        f"realtorName={'yes' if sample_realtor else 'no'}"
    )
    return (
        ok,
        _build_smoke_line(
            ok=ok,
            kind="article-api",
            target=target_url,
            final_url=final_url,
            status=status,
            title="",
            reason=reason,
            extra=extra,
        ),
        sample_article_id,
        int(article_count) if article_count is not None else None,
    )


async def _capture_complex_articles(page, complex_id: str, timeout_ms: int) -> dict:
    cid = str(complex_id or "").strip()
    expected = f"/api/articles/complex/{cid}"
    state = {
        "seen": False,
        "status": None,
        "article_count": None,
        "sample_article_id": "",
        "json_error": "",
    }
    matched_event = asyncio.Event()
    pending_tasks: set[asyncio.Task] = set()

    async def _consume(response):
        try:
            url = str(getattr(response, "url", "") or "")
            if expected not in url:
                return
            state["seen"] = True
            raw_status = getattr(response, "status", None)
            state["status"] = int(raw_status) if raw_status is not None else None
            try:
                payload = await response.json()
                article_list = (
                    payload.get("articleList") or payload.get("articles") or []
                )
                if isinstance(article_list, list):
                    state["article_count"] = len(article_list)
                    for article in article_list:
                        if not isinstance(article, dict):
                            continue
                        aid = str(
                            article.get("articleNo") or article.get("atclNo") or ""
                        ).strip()
                        if aid:
                            state["sample_article_id"] = aid
                            break
                else:
                    state["json_error"] = "article_list_not_list"
            except Exception as exc:
                state["json_error"] = f"{type(exc).__name__}:{exc}"
            finally:
                matched_event.set()
        except Exception as exc:
            state["json_error"] = f"{type(exc).__name__}:{exc}"
            matched_event.set()

    def _handle(response):
        try:
            url = str(getattr(response, "url", "") or "")
            if expected not in url:
                return
            task = asyncio.create_task(_consume(response))
            pending_tasks.add(task)
            task.add_done_callback(pending_tasks.discard)
        except Exception:
            return None

    can_listen = bool(cid) and hasattr(page, "on") and hasattr(page, "remove_listener")
    if can_listen:
        try:
            page.on("response", _handle)
        except Exception:
            can_listen = False
    try:
        try:
            await asyncio.wait_for(
                matched_event.wait(), timeout=max(0.1, float(timeout_ms) / 1000.0)
            )
        except Exception:
            pass
        if pending_tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*list(pending_tasks), return_exceptions=True),
                    timeout=0.5,
                )
            except Exception:
                pass
        return state
    finally:
        if can_listen:
            try:
                page.remove_listener("response", _handle)
            except Exception:
                pass


async def _run_complex_probe_detail(
    page, complex_id: str, timeout_ms: int
) -> tuple[bool, str, str, int | None]:
    cid = str(complex_id or "").strip()
    if not cid:
        return False, "[fail] [complex] missing complex id", "", None

    target_url = f"https://new.land.naver.com/complexes/{cid}"
    capture_task = asyncio.create_task(_capture_complex_articles(page, cid, timeout_ms))
    await asyncio.sleep(0)
    result = await _navigate_probe(page, target_url, timeout_ms)
    article_capture = await capture_task
    articles_seen = bool(article_capture.get("seen", False))
    articles_status = article_capture.get("status")
    article_count = article_capture.get("article_count")
    sample_article_id = str(article_capture.get("sample_article_id", "") or "")
    reason = str(result["reason"] or "")
    if not articles_seen:
        reason = _append_reason(reason, "articles_capture_missing")
    elif articles_status is not None and int(articles_status) >= 400:
        reason = _append_reason(reason, f"articles_http_{int(articles_status)}")
    json_error = str(article_capture.get("json_error", "") or "")
    if json_error:
        reason = _append_reason(reason, f"articles_json_error:{json_error}")
    if article_count is None and articles_seen:
        reason = _append_reason(reason, "articles_count_missing")
    elif article_count is not None and int(article_count) <= 0:
        reason = _append_reason(reason, "articles_empty")
    ok = (
        bool(result["ok"])
        and articles_seen
        and (articles_status is None or int(articles_status) < 400)
        and article_count is not None
        and int(article_count) > 0
    )
    extra = (
        f"api_articles={articles_status if articles_status is not None else '-'} "
        f"article_count={article_count if article_count is not None else '-'} "
        f"sample_article={sample_article_id or '-'}"
    )
    return (
        ok,
        _build_smoke_line(
            ok=ok,
            kind="complex",
            target=target_url,
            final_url=str(result["final_url"] or ""),
            status=result["status"],
            title=str(result["title"] or ""),
            reason=reason,
            extra=extra,
        ),
        sample_article_id,
        int(article_count) if article_count is not None else None,
    )


async def _run_complex_probe(
    page, complex_id: str, timeout_ms: int
) -> tuple[bool, str]:
    ok, line, _sample_article_id, _article_count = await _run_complex_probe_detail(
        page, complex_id, timeout_ms
    )
    return ok, line


async def _run_detail_probe(page, article_id: str, timeout_ms: int) -> tuple[bool, str]:
    aid = str(article_id or "").strip()
    if not aid:
        return False, "[fail] [detail] missing article id"

    target_url = f"https://fin.land.naver.com/articles/{aid}"
    expected_agent = f"/front-api/v1/article/agent?articleNumber={aid}"
    capture_task = asyncio.create_task(
        _capture_response_status(
            page, lambda url: expected_agent in str(url or ""), timeout_ms
        )
    )
    result = await _navigate_probe(page, target_url, timeout_ms)
    reason = str(result["reason"] or "")
    final_url = str(result["final_url"] or "")
    lower_final_url = final_url.lower()
    agent_seen, agent_status = await capture_task
    agent_source = "passive"
    if not agent_seen and "fin.land.naver.com" in lower_final_url:
        # The fin map SPA renders the article layer without calling agent on load
        # (2026-10-22); the app fetches it in-page, so the probe does the same.
        try:
            probe = await page.evaluate(
                "(url) => fetch(url, {headers: {accept: 'application/json'}})"
                ".then(r => r.status).catch(() => 0)",
                expected_agent,
            )
            agent_status = int(probe or 0) or None
            agent_seen = agent_status is not None
            agent_source = "in_page"
        except Exception:
            agent_seen = False
    if not agent_seen:
        reason = _append_reason(reason, "agent_capture_missing")
        if "/map" in lower_final_url:
            reason = _append_reason(reason, "generic_map_only")
    elif agent_status is not None and int(agent_status) >= 400:
        reason = _append_reason(reason, f"agent_http_{int(agent_status)}")
    ok = (
        bool(result["ok"])
        and agent_seen
        and (agent_status is None or int(agent_status) < 400)
    )
    return ok, _build_smoke_line(
        ok=ok,
        kind="detail",
        target=target_url,
        final_url=final_url,
        status=result["status"],
        title=str(result["title"] or ""),
        reason=reason,
        extra=f"agent_api={agent_status if agent_status is not None else '-'} agent_source={agent_source}",
    )


async def _run_detail_field_probe(
    page, article_id: str, timeout_ms: int
) -> tuple[bool, str]:
    aid = str(article_id or "").strip()
    if not aid:
        return False, "[fail] [detail-fields] missing article id"

    try:
        if hasattr(page, "set_default_timeout"):
            page.set_default_timeout(max(1000, int(timeout_ms or 12000)))
        detail = await fetch_mobile_article_detail(page, aid)
        title = await page.title()
    except Exception as exc:
        return False, (
            f"[fail] [detail-fields] https://fin.land.naver.com/articles/{aid} -> "
            f"{getattr(page, 'url', '') or '-'} status=- reason=detail_exception:{type(exc).__name__}: {exc}"
        )

    presence = _detail_field_presence(detail if isinstance(detail, dict) else {})
    parse_state = str(presence["parse_state"] or "")
    core_field_count = int(presence["core_field_count"] or 0)
    ok = parse_state in {"partial", "success"} and core_field_count > 0
    reason = (
        "" if ok else f"parse_state={parse_state},core_field_count={core_field_count}"
    )
    extra = (
        f"parse_state={parse_state} "
        f"source={presence['source']} "
        f"core_field_count={core_field_count} "
        f"missing_field_count={presence['missing_field_count']} "
        f"network_response_count={presence['network_response_count']} "
        f"hydration_hit={presence['hydration_hit']}"
    )
    return ok, _build_smoke_line(
        ok=ok,
        kind="detail-fields",
        target=f"https://fin.land.naver.com/articles/{aid}",
        final_url=str(getattr(page, "url", "") or ""),
        status=None,
        title=str(title or ""),
        reason=reason,
        extra=extra,
    )


async def _run_fin_contract_probe(
    page, complex_id: str, timeout_ms: int
) -> tuple[bool, str, str, int]:
    """fin.land front-api contract (primary source since 2026-10-22).

    In-page fetch from the light fin origin page: keyword autocomplete and the
    first complex article list page must parse.
    """
    import json as _json

    from src.core.services.fin_article_api import (
        parse_fin_article_list,
        parse_fin_bounded_complexes,
    )
    from src.core.services.map_geometry import viewport_bounds
    from src.core.services.site_contract import (
        FIN_API_ORIGIN_PAGE,
        FRONT_API_BOUNDED_COMPLEXES,
        FRONT_API_COMPLEX_ARTICLE_LIST,
        build_fin_article_list_body,
        build_fin_autocomplete_url,
        build_fin_bounded_complexes_body,
    )

    fetch_js = """async ([url, method, body]) => {
        const opt = {method, headers: {accept: 'application/json'}};
        if (body !== null) { opt.body = JSON.stringify(body); opt.headers['content-type'] = 'application/json'; }
        try { const r = await fetch(url, opt); return {status: r.status, body: await r.text()}; }
        catch (e) { return {status: 0, body: ''}; }
    }"""
    reason = ""
    sample_article_id = ""
    article_count = 0
    geo_count = 0
    status: int | None = None
    try:
        await page.goto(
            FIN_API_ORIGIN_PAGE, wait_until="domcontentloaded", timeout=timeout_ms
        )
        search = await page.evaluate(
            fetch_js,
            [build_fin_autocomplete_url("complexes", "헬리오시티"), "GET", None],
        )
        search_payload = (
            _json.loads(str(search.get("body") or "{}"))
            if int(search.get("status") or 0) == 200
            else {}
        )
        search_hits = (
            len(((search_payload.get("result") or {}).get("list") or []))
            if isinstance(search_payload, dict)
            else 0
        )
        if search_hits <= 0:
            reason = _append_reason(reason, f"fin_search_empty:{search.get('status')}")
        await page.wait_for_timeout(800)
        listing = await page.evaluate(
            fetch_js,
            [
                FRONT_API_COMPLEX_ARTICLE_LIST,
                "POST",
                build_fin_article_list_body(complex_id, "매매", size=10),
            ],
        )
        status = int(listing.get("status") or 0) or None
        parsed = (
            parse_fin_article_list(_json.loads(str(listing.get("body") or "null")))
            if status == 200
            else None
        )
        if parsed is None:
            reason = _append_reason(reason, f"fin_article_list_invalid:{status}")
        else:
            article_count = len(parsed["articles"])
            if parsed["articles"]:
                sample_article_id = str(
                    parsed["articles"][0].get("articleNo", "") or ""
                )
        # Geo discovery contract: one bbox of the map list panel (default smoke area).
        await page.wait_for_timeout(800)
        bounded = await page.evaluate(
            fetch_js,
            [
                FRONT_API_BOUNDED_COMPLEXES,
                "POST",
                build_fin_bounded_complexes_body(
                    asset_type="APT",
                    trade_type="매매",
                    bounds=viewport_bounds(37.5608, 126.9888, 16),
                    zoom=16,
                ),
            ],
        )
        geo = (
            parse_fin_bounded_complexes(
                _json.loads(str(bounded.get("body") or "null")), trade_code="A1"
            )
            if int(bounded.get("status") or 0) == 200
            else None
        )
        if geo is None:
            reason = _append_reason(
                reason, f"fin_bounded_invalid:{bounded.get('status')}"
            )
        else:
            geo_count = len(geo["markers"])
            if geo_count <= 0:
                reason = _append_reason(reason, "fin_bounded_empty")
    except Exception as exc:
        reason = _append_reason(reason, f"exception:{type(exc).__name__}")
    ok = not reason
    return (
        ok,
        _build_smoke_line(
            ok=ok,
            kind="fin-contract",
            target=FRONT_API_COMPLEX_ARTICLE_LIST,
            final_url=str(getattr(page, "url", "") or ""),
            status=status,
            title="",
            reason=reason,
            extra=f"complex={complex_id} articles={article_count} geo_complexes={geo_count}",
        ),
        sample_article_id,
        article_count,
    )


async def _run_geo_contract_probe(page, timeout_ms: int) -> tuple[bool, str]:
    """Verify map URL keeps trade filter key ``b=`` (site drops tradeTypes)."""
    from urllib.parse import parse_qs, urlparse

    from src.core.services.site_contract import build_geo_map_url

    target = build_geo_map_url(
        base_kind="complexes",
        lat=37.5485,
        lon=126.9780,
        zoom=15,
        asset_type="APT",
        trade_type="매매",
    )
    result = await _navigate_probe(page, target, timeout_ms)
    final_url = str(result.get("final_url") or "")
    qs = parse_qs(urlparse(final_url).query)
    has_b = bool(qs.get("b"))
    has_trade_types = bool(qs.get("tradeTypes"))
    reason = str(result.get("reason") or "")
    if not has_b:
        reason = _append_reason(reason, "geo_b_missing")
    if has_trade_types:
        reason = _append_reason(reason, "geo_tradeTypes_still_present")
    ok = bool(result.get("ok")) and has_b and not has_trade_types
    return ok, _build_smoke_line(
        ok=ok,
        kind="geo-contract",
        target=target,
        final_url=final_url,
        status=result.get("status"),
        title=str(result.get("title") or ""),
        reason=reason,
        extra=f"b={qs.get('b')} tradeTypes={qs.get('tradeTypes')}",
    )


async def _run_geo_marker_probe(
    page, complex_id: str, timeout_ms: int
) -> tuple[bool, str]:
    cid = str(complex_id or "").strip()
    if not cid:
        return False, "[fail] [geo-marker] missing complex id"
    from src.core.services.site_contract import build_complex_page_url

    target_url = build_complex_page_url(
        cid,
        base_kind="complexes",
        path_asset="APT",
        trade_type="매매",
        lat=37.5608,
        lon=126.9888,
        zoom=15,
    )
    capture_task = asyncio.create_task(
        _capture_response_status(
            page,
            lambda url: (
                "complexes/single-markers" in str(url or "")
                or "houses/single-markers" in str(url or "")
            ),
            timeout_ms,
        )
    )
    result = await _navigate_probe(page, target_url, timeout_ms)
    clicked = False
    for selector in [
        "text=상세매물검색",
        "text=매물",
        'button[aria-label*="매물"]',
        '[role="button"][aria-label*="매물"]',
        'button:has-text("매물")',
    ]:
        try:
            await page.locator(selector).first.click(timeout=1000)
            clicked = True
            await page.wait_for_timeout(500)
            break
        except Exception:
            continue
    marker_seen, marker_status = await capture_task
    reason = str(result["reason"] or "")
    if not clicked:
        reason = _append_reason(reason, "marker_switch_click_missing")
    if not marker_seen:
        reason = _append_reason(reason, "marker_api_capture_missing")
    elif marker_status is not None and int(marker_status) >= 400:
        reason = _append_reason(reason, f"marker_api_http_{int(marker_status)}")
    # Marker API capture alone can pass when DOM switch UI changed (2026-08 audit).
    ok = (
        bool(result["ok"])
        and marker_seen
        and (marker_status is None or int(marker_status) < 400)
    )
    if ok and not clicked:
        reason = _append_reason(reason, "dom_switch_skipped_api_ok")
    return ok, _build_smoke_line(
        ok=ok,
        kind="geo-marker",
        target=target_url,
        final_url=str(result["final_url"] or ""),
        status=result["status"],
        title=str(result["title"] or ""),
        reason=reason,
        extra=f"marker_api={marker_status if marker_status is not None else '-'} clicked={1 if clicked else 0}",
    )


def _resolve_article_lookup_bounded(parser_cls, aid: str, timeout_s: float | None):
    """Run the sync lookup on a daemon thread so a stuck browser fallback
    cannot hang the smoke probe forever (R2: CI hung 6h here)."""
    box: dict = {}

    def _target() -> None:
        try:
            box["result"] = parser_cls.resolve_article_complex(aid)
        except Exception as exc:  # noqa: BLE001 - reported as a fail line
            box["error"] = exc

    worker = threading.Thread(
        target=_target, name="article-lookup-probe", daemon=True
    )
    worker.start()
    if timeout_s is None:
        worker.join()
    else:
        worker.join(timeout=max(float(timeout_s), 0.0))
        if worker.is_alive():
            raise TimeoutError(f"article lookup exceeded {timeout_s:g}s")
    if "error" in box:
        raise box["error"]
    return box.get("result", {})


def _run_article_lookup_probe(
    article_id: str, *, timeout_s: float | None = 120.0
) -> tuple[bool, str]:
    aid = str(article_id or "").strip()
    if not aid:
        return False, "[fail] [article-lookup] missing article id"
    try:
        from src.core.parser import NaverURLParser

        resolved = _resolve_article_lookup_bounded(
            NaverURLParser, aid, timeout_s
        )
    except TimeoutError as exc:
        return False, f"[fail] [article-lookup] {aid} -> timeout={exc}"
    except Exception as exc:
        return False, f"[fail] [article-lookup] {aid} -> exception={exc}"
    cid = (
        str(resolved.get("complex_id", "") or "") if isinstance(resolved, dict) else ""
    )
    asset_type = (
        str(resolved.get("asset_type", "") or "") if isinstance(resolved, dict) else ""
    )
    source = str(resolved.get("source", "") or "") if isinstance(resolved, dict) else ""
    ok = bool(cid)
    return ok, (
        f"{'[ok]' if ok else '[fail]'} [article-lookup] {aid} -> "
        f"complex_id={cid or '-'} asset_type={asset_type or '-'} source={source or '-'}"
    )
