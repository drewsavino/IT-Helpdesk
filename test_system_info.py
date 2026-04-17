"""Tests for system_info.py — validates structure, not exact values."""

from it_helpdesk import system_info


def test_collect_returns_all_keys():
    data = system_info.collect()
    assert set(data.keys()) == {"collected_at", "os", "cpu", "memory", "disks", "network"}


def test_os_info_has_required_fields():
    data = system_info.collect()
    os_d = data["os"]
    for field in ("hostname", "os", "version", "release", "architecture", "uptime", "boot_time"):
        assert field in os_d, f"Missing OS field: {field}"


def test_cpu_info_has_required_fields():
    data = system_info.collect()
    cpu = data["cpu"]
    for field in ("physical_cores", "logical_cores", "usage_percent"):
        assert field in cpu


def test_cpu_usage_is_percentage():
    data = system_info.collect()
    pct = data["cpu"]["usage_percent"]
    assert 0.0 <= pct <= 100.0


def test_memory_values_are_positive():
    data = system_info.collect()
    mem = data["memory"]
    assert mem["total_gb"] > 0
    assert 0.0 <= mem["usage_percent"] <= 100.0


def test_disks_is_list():
    data = system_info.collect()
    assert isinstance(data["disks"], list)


def test_disk_entries_have_required_fields():
    data = system_info.collect()
    for disk in data["disks"]:
        for field in ("device", "mountpoint", "total_gb", "used_gb", "free_gb", "usage_percent"):
            assert field in disk


def test_network_is_list():
    data = system_info.collect()
    assert isinstance(data["network"], list)


def test_collected_at_is_iso_string():
    import datetime
    data = system_info.collect()
    # Should parse without raising
    datetime.datetime.fromisoformat(data["collected_at"])
