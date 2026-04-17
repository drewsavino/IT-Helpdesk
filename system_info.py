"""System Info Collector.

Gathers OS, CPU, RAM, disk, and network information via psutil.
Returns a structured dict; formatting/export is handled by cli.py.
"""

from __future__ import annotations

import datetime
import platform
import socket
from typing import Any

import psutil


def collect() -> dict[str, Any]:
    """Return a snapshot of key system metrics."""
    return {
        "collected_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "os": _os_info(),
        "cpu": _cpu_info(),
        "memory": _memory_info(),
        "disks": _disk_info(),
        "network": _network_info(),
    }


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _os_info() -> dict[str, Any]:
    boot_ts = psutil.boot_time()
    boot_dt = datetime.datetime.fromtimestamp(boot_ts)
    uptime_secs = (datetime.datetime.now() - boot_dt).total_seconds()

    hours, remainder = divmod(int(uptime_secs), 3600)
    minutes = remainder // 60

    return {
        "hostname": socket.gethostname(),
        "os": platform.system(),
        "version": platform.version(),
        "release": platform.release(),
        "architecture": platform.machine(),
        "uptime": f"{hours}h {minutes}m",
        "boot_time": boot_dt.isoformat(timespec="seconds"),
    }


def _cpu_info() -> dict[str, Any]:
    freq = psutil.cpu_freq()
    return {
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "usage_percent": psutil.cpu_percent(interval=1),
        "frequency_mhz": round(freq.current, 1) if freq else None,
        "processor": platform.processor() or "unknown",
    }


def _memory_info() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    return {
        "total_gb": _to_gb(vm.total),
        "available_gb": _to_gb(vm.available),
        "used_gb": _to_gb(vm.used),
        "usage_percent": vm.percent,
        "swap_total_gb": _to_gb(sw.total),
        "swap_used_gb": _to_gb(sw.used),
    }


def _disk_info() -> list[dict[str, Any]]:
    partitions = []
    for part in psutil.disk_partitions(all=False):
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except PermissionError:
            continue
        partitions.append(
            {
                "device": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total_gb": _to_gb(usage.total),
                "used_gb": _to_gb(usage.used),
                "free_gb": _to_gb(usage.free),
                "usage_percent": usage.percent,
            }
        )
    return partitions


def _network_info() -> list[dict[str, Any]]:
    interfaces = []
    addrs = psutil.net_if_addrs()
    stats = psutil.net_if_stats()

    for iface_name, addr_list in addrs.items():
        iface_stat = stats.get(iface_name)
        ipv4 = next(
            (a.address for a in addr_list if a.family.name == "AF_INET"), None
        )
        ipv6 = next(
            (a.address for a in addr_list if a.family.name == "AF_INET6"), None
        )
        interfaces.append(
            {
                "name": iface_name,
                "ipv4": ipv4,
                "ipv6": ipv6,
                "is_up": iface_stat.isup if iface_stat else None,
                "speed_mbps": iface_stat.speed if iface_stat else None,
            }
        )
    return interfaces


def _to_gb(bytes_value: int) -> float:
    return round(bytes_value / (1024**3), 2)
