"""Keep GUI/runtime tests away from the developer's saved application data.

Collection-time imports get a session sandbox; each test then gets its own
sandbox. This also survives path tests that reload/reset the paths module.
"""

import os
import socket
import tempfile
from pathlib import Path

import pytest

_SESSION_ROOT = Path(tempfile.mkdtemp(prefix="naverland-pytest-session-"))
_ORIGINAL_DATA_DIR = os.environ.get("NAVERLAND_DATA_DIR")


def pytest_configure(config):
    from src.utils.paths import bootstrap_runtime_paths, configure_paths

    os.environ["NAVERLAND_DATA_DIR"] = str(_SESSION_ROOT)
    configure_paths(_SESSION_ROOT)
    bootstrap_runtime_paths()


@pytest.fixture(autouse=True)
def isolated_runtime_data(tmp_path, monkeypatch):
    from src.core.managers import SettingsManager
    from src.utils.paths import configure_paths

    monkeypatch.setenv("NAVERLAND_DATA_DIR", str(tmp_path))
    configure_paths(tmp_path)
    SettingsManager.reset_for_tests()
    try:
        yield
    finally:
        SettingsManager.reset_for_tests()
        configure_paths(_SESSION_ROOT)


def pytest_unconfigure(config):
    if _ORIGINAL_DATA_DIR is None:
        os.environ.pop("NAVERLAND_DATA_DIR", None)
    else:
        os.environ["NAVERLAND_DATA_DIR"] = _ORIGINAL_DATA_DIR


# R2: block real TCP connections in tests by default. A secret live-network
# path (urllib + Playwright fallback in the live-smoke error path) hung CI
# for 6h. Tests that genuinely need the network must opt in explicitly with
# @pytest.mark.allow_network; local debugging can set NAVERLAND_ALLOW_NETWORK=1.
_REAL_SOCKET = socket.socket


_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def _is_loopback_target(args) -> bool:
    if not args:
        return False
    target = args[0]
    if isinstance(target, tuple) and target:
        return str(target[0] or "").lower() in _LOOPBACK_HOSTS
    if isinstance(target, str):
        # AF_UNIX path or named pipe: local IPC, not external network.
        return True
    return False


class _NoNetworkSocket(_REAL_SOCKET):
    def connect(self, *args, **kwargs):
        if _is_loopback_target(args):
            return super().connect(*args, **kwargs)
        raise RuntimeError(
            "network disabled in tests: mark the test with "
            "@pytest.mark.allow_network or stub the network call"
        )

    def connect_ex(self, *args, **kwargs):
        if _is_loopback_target(args):
            return super().connect_ex(*args, **kwargs)
        raise RuntimeError(
            "network disabled in tests: mark the test with "
            "@pytest.mark.allow_network or stub the network call"
        )


@pytest.fixture(autouse=True)
def _block_network_sockets(request, monkeypatch):
    if request.node.get_closest_marker("allow_network") is not None:
        return
    if os.environ.get("NAVERLAND_ALLOW_NETWORK") == "1":
        return
    monkeypatch.setattr(socket, "socket", _NoNetworkSocket)
