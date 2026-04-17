"""Tests for diagnostics.py.

Network tests use localhost/127.0.0.1 so they work fully offline.
We don't test actual internet reachability — that belongs in integration tests.
"""

import socket
import threading
import pytest
from it_helpdesk.diagnostics import ping_host, resolve_dns, check_port, PortResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _start_tcp_server(host: str = "127.0.0.1", port: int = 0) -> tuple[socket.socket, int]:
    """Bind a real TCP socket on an ephemeral port; return (server_socket, port)."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(1)
    return srv, srv.getsockname()[1]


# ---------------------------------------------------------------------------
# DNS tests
# ---------------------------------------------------------------------------

def test_resolve_localhost():
    result = resolve_dns("localhost")
    assert result.success
    assert len(result.addresses) > 0
    assert result.error is None


def test_resolve_invalid_hostname():
    result = resolve_dns("this.hostname.does.not.exist.invalid")
    assert not result.success
    assert result.addresses == []
    assert result.error is not None


def test_resolve_empty_raises():
    with pytest.raises(ValueError):
        resolve_dns("")


# ---------------------------------------------------------------------------
# Port check tests
# ---------------------------------------------------------------------------

def test_port_open():
    srv, port = _start_tcp_server()
    try:
        result = check_port("127.0.0.1", port)
        assert result.success
        assert result.latency_ms is not None
        assert result.latency_ms >= 0
        assert result.error is None
    finally:
        srv.close()


def test_port_closed():
    # Bind then immediately close to free the port
    srv, port = _start_tcp_server()
    srv.close()

    result = check_port("127.0.0.1", port, timeout=1)
    assert not result.success
    assert result.error is not None


def test_port_invalid_port_raises():
    with pytest.raises(ValueError, match="Port"):
        check_port("127.0.0.1", 99999)


def test_port_zero_raises():
    with pytest.raises(ValueError, match="Port"):
        check_port("127.0.0.1", 0)


def test_port_empty_host_raises():
    with pytest.raises(ValueError):
        check_port("", 80)


def test_port_result_fields():
    srv, port = _start_tcp_server()
    try:
        result = check_port("127.0.0.1", port)
        assert result.host == "127.0.0.1"
        assert result.port == port
    finally:
        srv.close()


# ---------------------------------------------------------------------------
# Ping tests (structural only — avoids relying on ICMP being allowed)
# ---------------------------------------------------------------------------

def test_ping_returns_ping_result():
    from it_helpdesk.diagnostics import PingResult
    result = ping_host("127.0.0.1", count=1)
    assert isinstance(result, PingResult)
    assert result.host == "127.0.0.1"
    assert result.packets_sent == 1


def test_ping_empty_host_raises():
    with pytest.raises(ValueError):
        ping_host("")
