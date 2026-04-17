"""Network Diagnostics — ping, DNS resolution, TCP port check.

All operations have explicit timeouts and return structured result objects
rather than raising so the CLI can display clean pass/fail output.
"""

from __future__ import annotations

import socket
import subprocess
import time
from dataclasses import dataclass

from it_helpdesk import config

logger = config.logger

DEFAULT_TIMEOUT = 5  # seconds


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class PingResult:
    host: str
    success: bool
    latency_ms: float | None
    packets_sent: int
    packets_received: int
    error: str | None


@dataclass
class DnsResult:
    hostname: str
    success: bool
    addresses: list[str]
    error: str | None


@dataclass
class PortResult:
    host: str
    port: int
    success: bool
    latency_ms: float | None
    error: str | None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def ping_host(host: str, count: int = 4) -> PingResult:
    """Ping a host using the OS ping command.

    Uses the system binary so ICMP works without raw-socket privileges.
    """
    if not host.strip():
        raise ValueError("Host cannot be empty.")

    # Windows ping flags: -n count, -w timeout_ms
    cmd = ["ping", "-n", str(count), "-w", "1000", host]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=count * 2 + 5,
        )
        output = proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        logger.warning("Ping timed out for host: %s", host)
        return PingResult(
            host=host,
            success=False,
            latency_ms=None,
            packets_sent=count,
            packets_received=0,
            error="Command timed out",
        )
    except FileNotFoundError:
        return PingResult(
            host=host,
            success=False,
            latency_ms=None,
            packets_sent=count,
            packets_received=0,
            error="ping command not found on this system",
        )

    received = _parse_ping_received(output)
    latency = _parse_ping_latency(output)
    success = proc.returncode == 0 and received > 0

    logger.info("Ping %s: success=%s received=%d/%d", host, success, received, count)
    return PingResult(
        host=host,
        success=success,
        latency_ms=latency,
        packets_sent=count,
        packets_received=received,
        error=None if success else "Host unreachable or all packets lost",
    )


def resolve_dns(hostname: str, timeout: int = DEFAULT_TIMEOUT) -> DnsResult:
    """Resolve a hostname to all its IP addresses."""
    if not hostname.strip():
        raise ValueError("Hostname cannot be empty.")

    old_timeout = socket.getdefaulttimeout()
    socket.setdefaulttimeout(timeout)
    try:
        info = socket.getaddrinfo(hostname, None)
        addresses = list({entry[4][0] for entry in info})
        logger.info("DNS resolved %s → %s", hostname, addresses)
        return DnsResult(hostname=hostname, success=True, addresses=addresses, error=None)
    except socket.gaierror as exc:
        logger.warning("DNS failed for %s: %s", hostname, exc)
        return DnsResult(hostname=hostname, success=False, addresses=[], error=str(exc))
    finally:
        socket.setdefaulttimeout(old_timeout)


def check_port(host: str, port: int, timeout: int = DEFAULT_TIMEOUT) -> PortResult:
    """Attempt a TCP connection to host:port and measure latency."""
    if not host.strip():
        raise ValueError("Host cannot be empty.")
    if not (1 <= port <= 65535):
        raise ValueError(f"Port must be between 1 and 65535, got {port}.")

    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            latency_ms = (time.perf_counter() - start) * 1000
        logger.info("Port check %s:%d open (%.1f ms)", host, port, latency_ms)
        return PortResult(
            host=host, port=port, success=True,
            latency_ms=round(latency_ms, 1), error=None,
        )
    except (socket.timeout, TimeoutError):
        logger.warning("Port check %s:%d timed out", host, port)
        return PortResult(
            host=host, port=port, success=False,
            latency_ms=None, error="Connection timed out",
        )
    except OSError as exc:
        logger.warning("Port check %s:%d failed: %s", host, port, exc)
        return PortResult(
            host=host, port=port, success=False,
            latency_ms=None, error=str(exc),
        )


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _parse_ping_received(output: str) -> int:
    """Extract packets received from Windows ping output."""
    import re
    # Windows: "Packets: Sent = 4, Received = 3, Lost = 1"
    m = re.search(r"Received\s*=\s*(\d+)", output, re.IGNORECASE)
    return int(m.group(1)) if m else 0


def _parse_ping_latency(output: str) -> float | None:
    """Extract average RTT from Windows ping output."""
    import re
    # Windows: "Average = 14ms"
    m = re.search(r"Average\s*=\s*(\d+)ms", output, re.IGNORECASE)
    return float(m.group(1)) if m else None
