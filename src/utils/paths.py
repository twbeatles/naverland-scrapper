from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import time
from pathlib import Path

from src.utils.logger import get_logger

logger = get_logger("Paths")

FROZEN_APP_DIR_NAME = "NaverlandScrapperProPlus"
RUNTIME_DATA_FILENAMES = (
    "complexes.db",
    "settings.json",
    "presets.json",
    "crawl_cache.json",
    "search_history.json",
    "recently_viewed.json",
)


def is_frozen_runtime() -> bool:
    return bool(getattr(sys, "frozen", False))


def _local_appdata_root() -> Path:
    raw = os.environ.get("LOCALAPPDATA")
    if raw:
        return Path(raw)
    return Path.home() / "AppData" / "Local"


def _frozen_runtime_data_root() -> Path:
    if sys.platform == "win32":
        return _local_appdata_root() / FROZEN_APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / FROZEN_APP_DIR_NAME
    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    if xdg_data_home:
        return Path(xdg_data_home) / FROZEN_APP_DIR_NAME
    return Path.home() / ".local" / "share" / FROZEN_APP_DIR_NAME


_configured_base_dir: Path | None = None


def get_base_dir():
    """실행 파일 기준의 기본 디렉토리를 반환"""
    if _configured_base_dir is not None:
        return _configured_base_dir
    if is_frozen_runtime():
        return _frozen_runtime_data_root()
    return Path(__file__).resolve().parent.parent.parent


def get_data_dir() -> Path:
    return get_base_dir() / "data"


def get_log_dir() -> Path:
    return get_base_dir() / "logs"


def get_db_path() -> Path:
    return get_data_dir() / "complexes.db"


def get_settings_path() -> Path:
    return get_data_dir() / "settings.json"


def get_presets_path() -> Path:
    return get_data_dir() / "presets.json"


def get_cache_path() -> Path:
    return get_data_dir() / "crawl_cache.json"


def get_history_path() -> Path:
    return get_data_dir() / "search_history.json"


def _refresh_path_constants() -> None:
    global \
        BASE_DIR, \
        DATA_DIR, \
        LOG_DIR, \
        DB_PATH, \
        SETTINGS_PATH, \
        PRESETS_PATH, \
        CACHE_PATH, \
        HISTORY_PATH
    base = get_base_dir()
    BASE_DIR = base
    DATA_DIR = get_data_dir()
    LOG_DIR = get_log_dir()
    DB_PATH = get_db_path()
    SETTINGS_PATH = get_settings_path()
    PRESETS_PATH = get_presets_path()
    CACHE_PATH = get_cache_path()
    HISTORY_PATH = get_history_path()


def configure_paths(base_dir: Path | str) -> Path:
    """Inject a runtime base directory for sandbox/worktree isolation.

    ISSUE-002: 경로를 정규화하고 디렉터리 여부를 검증한다. 파일 경로이거나
    디렉토리를 만들 수 없으면 즉시 ValueError로 실패한다.
    """
    global _configured_base_dir
    try:
        # abspath까지만 정규화하고 resolve()는 쓰지 않는다. CI 러너의 8.3
        # 짧은 경로(RUNNER~1)를 풀어버리면 호출자가 준 경로와 달라진다.
        resolved = Path(os.path.abspath(os.fspath(Path(base_dir).expanduser())))
    except OSError as exc:
        raise ValueError(
            f"데이터 경로를 확인할 수 없습니다: {base_dir} ({exc})"
        ) from exc
    if resolved.exists() and not resolved.is_dir():
        raise ValueError(f"데이터 경로는 디렉토리여야 합니다: {resolved}")
    try:
        resolved.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValueError(
            f"데이터 디렉토리를 만들 수 없습니다: {resolved} ({exc})"
        ) from exc
    _configured_base_dir = resolved
    _refresh_path_constants()
    return BASE_DIR


def reset_configured_paths() -> None:
    """Clear injected base directory and restore default resolution."""
    global _configured_base_dir
    _configured_base_dir = None
    _refresh_path_constants()


def apply_runtime_path_overrides_from_env() -> Path | None:
    """Apply NAVERLAND_DATA_DIR when set (preflight, live-smoke, GUI entry).

    값이 잘못되면 configure_paths가 ValueError를 발생시켜 부팅을 중단한다.
    """
    raw = os.environ.get("NAVERLAND_DATA_DIR", "").strip()
    if not raw:
        return None
    return configure_paths(raw)


def bootstrap_runtime_paths() -> Path:
    """Apply env overrides, ensure runtime directories, and return BASE_DIR."""
    apply_runtime_path_overrides_from_env()
    ensure_directories()
    cleanup_stale_temp_files()
    return get_base_dir()


def cleanup_stale_temp_files(max_age_seconds: float = 86400) -> int:
    """ISSUE-005: 비정상 종료로 남은 원자 교체용 임시 파일을 정리한다.

    정상 종료 시에는 이미 정리되므로, 오래된 *.tmp만 지운다. 실행 중인
    다른 인스턴스의 쓰기와 겹치지 않도록 age 기준을 둔다.
    """
    try:
        cutoff = time.time() - max(0.0, float(max_age_seconds))
    except (TypeError, ValueError):
        cutoff = time.time() - 86400
    cleaned = 0
    roots = {get_data_dir(), get_log_dir(), get_base_dir() / "updates"}
    for root in roots:
        try:
            if not root.is_dir():
                continue
            children = list(root.iterdir())
        except OSError:
            continue
        for child in children:
            try:
                if not child.is_file():
                    continue
                name = child.name
                if not (name.endswith(".tmp") or name.startswith(".export-")):
                    continue
                if child.stat().st_mtime > cutoff:
                    continue
                child.unlink(missing_ok=True)
                cleaned += 1
            except OSError:
                continue
    if cleaned:
        logger.debug(f"오래된 임시 파일 정리: {cleaned}건")
    return cleaned


def get_resource_path(relative_path):
    """번들/일반 실행 환경에서 리소스 경로를 반환"""
    if is_frozen_runtime():
        if hasattr(sys, "_MEIPASS"):
            base_path = Path(getattr(sys, "_MEIPASS"))  # noqa: B009  # sys._MEIPASS unknown to pyright; hasattr-guarded above (do not simplify)
        else:
            base_path = Path(sys.executable).parent
    else:
        base_path = Path(__file__).resolve().parent.parent.parent
    return base_path / relative_path


BASE_DIR: Path
DATA_DIR: Path
LOG_DIR: Path
DB_PATH: Path
SETTINGS_PATH: Path
PRESETS_PATH: Path
CACHE_PATH: Path
HISTORY_PATH: Path

_refresh_path_constants()


def _can_migrate_sqlite_file(path: Path) -> bool:
    conn = None
    try:
        conn = sqlite3.connect(str(path), timeout=5)
        conn.execute("SELECT name FROM sqlite_master LIMIT 1").fetchall()
        conn.execute("PRAGMA quick_check").fetchone()
        return True
    except Exception as e:
        logger.warning(f"레거시 DB 마이그레이션 건너뜀 ({path}): {e}")
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _migrate_sqlite_file(source: Path, target: Path):
    source_conn = None
    target_conn = None
    try:
        source_conn = sqlite3.connect(str(source), timeout=15)
        target_conn = sqlite3.connect(str(target), timeout=15)
        source_conn.backup(target_conn)
        target_conn.commit()
    finally:
        if target_conn is not None:
            try:
                target_conn.close()
            except Exception:
                pass
        if source_conn is not None:
            try:
                source_conn.close()
            except Exception:
                pass


def _migrate_legacy_frozen_runtime_data():
    if not is_frozen_runtime():
        return

    legacy_data_dir = Path(sys.executable).parent / "data"
    if not legacy_data_dir.exists():
        return
    try:
        if legacy_data_dir.resolve() == DATA_DIR.resolve():
            return
    except Exception:
        pass

    for filename in RUNTIME_DATA_FILENAMES:
        source = legacy_data_dir / filename
        target = DATA_DIR / filename
        if not source.exists() or target.exists():
            continue
        try:
            if source.suffix.lower() == ".db":
                if not _can_migrate_sqlite_file(source):
                    continue
                _migrate_sqlite_file(source, target)
            else:
                shutil.copy2(source, target)
            logger.info(
                f"레거시 실행 폴더 데이터 마이그레이션 완료: {source} -> {target}"
            )
        except Exception as e:
            logger.warning(f"레거시 실행 폴더 데이터 마이그레이션 실패 ({source}): {e}")


def ensure_directories():
    """필수 디렉토리 생성"""
    for directory in [DATA_DIR, LOG_DIR]:
        try:
            directory.mkdir(parents=True, exist_ok=True)
            logger.debug(f"디렉토리 확인: {directory}")
        except Exception as e:
            logger.error(f"디렉토리 생성 실패: {directory} - {e}")
    _migrate_legacy_frozen_runtime_data()
