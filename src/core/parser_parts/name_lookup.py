import json
import time
import urllib.request
from urllib.error import HTTPError

from src.core.parser_parts.contracts import runtime_contract
from src.utils.logger import get_logger
from src.utils.retry_handler import RetryCancelledError

logger = get_logger("Parser")


class NaverNameLookupMixin:
    @classmethod
    def _name_cache_key(cls, complex_id, asset_type="APT") -> str:
        return f"{runtime_contract(cls)._normalize_asset_type(asset_type)}:{str(complex_id or '').strip()}"

    @classmethod
    def _fetch_name_impl(cls, complex_id, asset_type="APT"):
        """네이버 API를 호출해 단지명을 조회한다."""
        asset_token = runtime_contract(cls)._normalize_asset_type(asset_type)
        cid = str(complex_id or "").strip()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json, text/plain, */*",
            "Referer": f"https://new.land.naver.com/complexes/{cid}",
        }

        def _name_from_payload(data) -> str:
            if not isinstance(data, dict):
                return ""
            detail = (
                data.get("complexDetail", {})
                if isinstance(data.get("complexDetail"), dict)
                else {}
            )
            name_candidates = (
                data.get("complexName"),
                data.get("name"),
                detail.get("complexName"),
                detail.get("name"),
            )
            for candidate in name_candidates:
                token = str(candidate or "").strip()
                if token:
                    return token
            return ""

        # Prefer overview API for APT (live 2026-08); fall back to entity detail.
        urls: list[str] = []
        try:
            from src.core.services.site_contract import build_complex_overview_url

            urls.append(build_complex_overview_url(cid, asset_type=asset_token))
        except Exception:
            pass
        entity_path = "houses" if asset_token == "VL" else "complexes"
        entity_url = (
            f"https://new.land.naver.com/api/{entity_path}/{cid}?sameAddressGroup=false"
        )
        # VL overview and entity URLs are identical (both /api/houses/...,
        # 404 since the fin.land migration); do not request the same URL twice.
        if entity_url not in urls:
            urls.append(entity_url)

        last_error = None
        for url in urls:
            try:
                req = urllib.request.Request(url)
                for key, value in headers.items():
                    req.add_header(key, value)
                with urllib.request.urlopen(req, timeout=10) as response:
                    data = json.loads(response.read().decode("utf-8"))
                    name = _name_from_payload(data)
                    if name:
                        return name
            except Exception as exc:
                last_error = exc
                continue
        if last_error:
            logger.debug(f"단지명 API 조회 실패({cid}): {last_error}")
        return f"단지_{complex_id}"

    @classmethod
    def _fetch_name_browser_fallback(
        cls, complex_id, asset_type="APT", cancel_checker=None
    ):
        cid = str(complex_id or "").strip()
        if not cid or cls._is_cancelled(cancel_checker):
            return ""
        try:
            from playwright.sync_api import sync_playwright

            from src.utils.helpers import ChromeParamHelper, build_complex_url
        except Exception as e:
            get_logger("NaverURLParser").debug(
                f"단지명 browser fallback 사용 불가: {e}"
            )
            return ""

        asset_token = runtime_contract(cls)._normalize_asset_type(asset_type)
        expected_entity = "houses" if asset_token == "VL" else "complexes"
        expected_detail = f"/api/{expected_entity}/{cid}"
        expected_articles = (
            f"/api/articles/{'house' if asset_token == 'VL' else 'complex'}/{cid}"
        )
        captured_name = ""

        def _extract_name_from_payload(payload) -> str:
            if not isinstance(payload, dict):
                return ""
            detail = (
                payload.get("complexDetail", {}) if isinstance(payload, dict) else {}
            )
            candidates = (
                detail.get("complexName") if isinstance(detail, dict) else "",
                detail.get("name") if isinstance(detail, dict) else "",
                payload.get("complexName"),
                payload.get("name"),
            )
            for candidate in candidates:
                token = str(candidate or "").strip()
                if token:
                    return token
            article_list = payload.get("articleList") or payload.get("articles") or []
            if isinstance(article_list, list):
                for article in article_list:
                    if not isinstance(article, dict):
                        continue
                    token = str(
                        article.get("articleName") or article.get("atclNm") or ""
                    ).strip()
                    if token:
                        return token
            return ""

        try:
            chrome_path = ChromeParamHelper.get_chrome_executable_path()
            with sync_playwright() as playwright:
                if chrome_path:
                    browser = playwright.chromium.launch(
                        executable_path=chrome_path, headless=True
                    )
                else:
                    browser = playwright.chromium.launch(headless=True)
                try:
                    from src.core.services.site_contract import DESKTOP_USER_AGENT

                    page = browser.new_page(
                        locale="ko-KR", user_agent=DESKTOP_USER_AGENT
                    )
                    page.add_init_script(
                        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                    )
                    fin_name = cls._fetch_name_via_fin_page(
                        page, cid, asset_type=asset_token
                    )
                    if fin_name:
                        return fin_name

                    def _handle(response):
                        nonlocal captured_name
                        if captured_name:
                            return
                        url = str(getattr(response, "url", "") or "")
                        if expected_detail not in url and expected_articles not in url:
                            return
                        try:
                            name = _extract_name_from_payload(response.json())
                        except Exception:
                            name = ""
                        if name:
                            captured_name = name

                    page.on("response", _handle)
                    page.goto(
                        build_complex_url(
                            cid, asset_type=asset_token, preferred_family="new"
                        ),
                        wait_until="domcontentloaded",
                        timeout=12000,
                    )
                    try:
                        page.wait_for_load_state("networkidle", timeout=3000)
                    except Exception:
                        pass
                    if not captured_name:
                        page.wait_for_timeout(3000)
                    return str(captured_name or "").strip()
                finally:
                    browser.close()
        except RetryCancelledError:
            raise
        except Exception as e:
            get_logger("NaverURLParser").debug(
                f"단지명 browser fallback 실패 ({asset_token}:{cid}): {e}"
            )
            return ""

    @classmethod
    def _fetch_name_via_fin_page(cls, page, complex_id, asset_type="APT") -> str:
        """fin ``/complex`` in-page fetch (out-of-browser calls get 429, 2026-10-22)."""
        from src.core.services.fin_article_api import parse_fin_complex_info
        from src.core.services.site_contract import (
            FIN_API_ORIGIN_PAGE,
            build_fin_complex_info_url,
        )

        try:
            page.goto(FIN_API_ORIGIN_PAGE, wait_until="domcontentloaded", timeout=12000)
            result = page.evaluate(
                """(url) => fetch(url, {headers: {accept: 'application/json'}})
                    .then(async (r) => ({status: r.status, body: await r.text()}))
                    .catch(() => ({status: 0, body: ''}))""",
                build_fin_complex_info_url(complex_id, asset_type=asset_type),
            )
            if not isinstance(result, dict) or int(result.get("status", 0) or 0) != 200:
                return ""
            return str(
                parse_fin_complex_info(json.loads(result.get("body") or "")).get(
                    "name", ""
                )
                or ""
            )
        except Exception as e:
            get_logger("NaverURLParser").debug(
                f"단지명 fin 조회 실패 ({complex_id}): {e}"
            )
            return ""

    @classmethod
    def fetch_name_via_shared_fin_page(cls, page, complex_id, asset_type="APT") -> str:
        """Complex name through fin ``/complex`` on an existing page.

        new.land direct lookup carries no VL records since the fin.land
        migration, so batch flows share one fallback page instead of
        showing ``단지_<id>``. ``""`` on any failure.
        """
        try:
            return str(
                cls._fetch_name_via_fin_page(page, complex_id, asset_type=asset_type)
                or ""
            )
        except Exception:
            return ""

    @classmethod
    def _fallback_name(cls, complex_id):
        return f"단지_{complex_id}"

    @staticmethod
    def _is_cancelled(cancel_checker) -> bool:
        if not callable(cancel_checker):
            return False
        try:
            return bool(cancel_checker())
        except Exception:
            return False

    @classmethod
    def _activate_name_lookup_cooldown(cls):
        runtime_cls = runtime_contract(cls)
        runtime_cls._name_lookup_cooldown_until = max(
            float(runtime_cls._name_lookup_cooldown_until or 0.0),
            time.monotonic() + float(runtime_cls._NAME_LOOKUP_COOLDOWN_SECONDS),
        )

    @classmethod
    def _consume_http_error_body(cls, error: HTTPError) -> str:
        try:
            return error.read().decode("utf-8", errors="ignore")
        except Exception:
            return ""

    @classmethod
    def _reset_runtime_state_for_tests(cls):
        runtime_cls = runtime_contract(cls)
        runtime_cls._name_cache.clear()
        runtime_cls._name_lookup_cooldown_until = 0.0

    @classmethod
    def fetch_complex_name(cls, complex_id, asset_type="APT", cancel_checker=None):
        """단지 ID로 단지명을 조회한다."""
        runtime_cls = runtime_contract(cls)
        cid = str(complex_id or "").strip()
        asset_token = runtime_cls._normalize_asset_type(asset_type)
        fallback_name = cls._fallback_name(cid)
        if not cid:
            return fallback_name
        if cls._is_cancelled(cancel_checker):
            raise RetryCancelledError("lookup cancelled before attempt")

        cache_key = cls._name_cache_key(cid, asset_token)
        cached = runtime_cls._name_cache.get(cache_key, "")
        if cached:
            return cached

        logger = get_logger("NaverURLParser")
        direct_lookup_cooling_down = time.monotonic() < float(
            runtime_cls._name_lookup_cooldown_until or 0.0
        )
        if direct_lookup_cooling_down:
            logger.debug(
                f"단지명 direct 조회 cooldown 중, browser fallback 시도 ({asset_token}:{cid})"
            )
            browser_name = str(
                cls._fetch_name_browser_fallback(
                    cid,
                    asset_type=asset_token,
                    cancel_checker=cancel_checker,
                )
                or ""
            ).strip()
            if browser_name:
                runtime_cls._name_cache[cache_key] = browser_name
                return browser_name
            return fallback_name

        try:
            name = (
                str(cls._fetch_name_impl(cid, asset_type=asset_token) or "").strip()
                or fallback_name
            )
            if name and not name.startswith("단지_"):
                runtime_cls._name_cache[cache_key] = name
            return name
        except RetryCancelledError:
            raise
        except Exception as e:
            if cls._is_cancelled(cancel_checker):
                raise RetryCancelledError("lookup cancelled after exception") from e
            if isinstance(e, HTTPError):
                response_body = cls._consume_http_error_body(e)
                status = int(getattr(e, "code", 0) or 0)
                if status == 429 or "TOO_MANY_REQUESTS" in response_body:
                    cls._activate_name_lookup_cooldown()
                    logger.warning(
                        f"단지명 조회 rate limit ({asset_token}:{cid}): status={status}"
                    )
                    browser_name = str(
                        cls._fetch_name_browser_fallback(
                            cid,
                            asset_type=asset_token,
                            cancel_checker=cancel_checker,
                        )
                        or ""
                    ).strip()
                    if browser_name:
                        runtime_cls._name_cache[cache_key] = browser_name
                        return browser_name
                else:
                    logger.debug(
                        f"단지명 조회 HTTP 실패 ({asset_token}:{cid}): status={status}, body={response_body[:160]}"
                    )
            else:
                logger.debug(f"단지명 조회 실패 ({asset_token}:{cid}): {e}")
            return fallback_name
