import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from telemetry import _walk_sensors, fetch_telemetry


def _empty_result() -> dict:
    return {
        "cpu_load": None,
        "cpu_temp": None,
        "ram_used_gb": None,
        "ram_total_gb": None,
        "gpu_load": None,
        "gpu_temp": None,
        "disk_c_pct": None,
    }


def test_walk_sensors_parses_intel_nvidia_and_comma_decimals():
    tree = {
        "Text": "PC",
        "Children": [
            {
                "Text": "Intel Core i7",
                "Children": [
                    {"Text": "CPU Total", "Value": "24,5 %", "SensorId": "/intelcpu/0/load/0"},
                    {"Text": "CPU Package", "Value": "48,0 °C", "SensorId": "/intelcpu/0/temperature/0"},
                ],
            },
            {
                "Text": "Generic Memory",
                "Children": [
                    {"Text": "Memory Used", "Value": "11,2 GB", "SensorId": "/ram/data/0"},
                    {"Text": "Memory Available", "Value": "20,8 GB", "SensorId": "/ram/data/1"},
                ],
            },
            {
                "Text": "NVIDIA RTX",
                "Children": [
                    {"Text": "GPU Core", "Value": "15,0 %", "SensorId": "/gpu-nvidia/0/load/0"},
                    {"Text": "GPU Core", "Value": "44,0 °C", "SensorId": "/gpu-nvidia/0/temperature/0"},
                ],
            },
            {
                "Text": "Local Disk (C:)",
                "Children": [
                    {"Text": "Used Space", "Value": "62,0 %", "SensorId": "/nvme/0/load/0"},
                ],
            },
        ],
    }

    result = _empty_result()
    _walk_sensors(tree, result)

    assert result["cpu_load"] == 24.5
    assert result["cpu_temp"] == 48.0
    assert result["ram_used_gb"] == 11.2
    assert result["ram_available_gb"] == 20.8
    assert result["gpu_load"] == 15.0
    assert result["gpu_temp"] == 44.0
    assert result["disk_c_pct"] == 62.0


def test_walk_sensors_ignores_virtual_memory_after_physical_ram():
    tree = {
        "Text": "PC",
        "Children": [
            {
                "Text": "Generic Memory",
                "Children": [
                    {"Text": "Memory Used", "Value": "10.0 GB", "SensorId": "/ram/data/0"},
                    {"Text": "Memory Available", "Value": "22.0 GB", "SensorId": "/ram/data/1"},
                    {"Text": "Virtual Memory Used", "Value": "18.5 GB", "SensorId": "/ram/data/2"},
                    {"Text": "Virtual Memory Available", "Value": "21.5 GB", "SensorId": "/ram/data/3"},
                ],
            }
        ],
    }

    result = _empty_result()
    _walk_sensors(tree, result)

    assert result["ram_used_gb"] == 10.0
    assert result["ram_available_gb"] == 22.0


def test_walk_sensors_ignores_virtual_memory_hardware_subtree():
    tree = {
        "Text": "PC",
        "Children": [
            {
                "Text": "Virtual Memory",
                "Children": [
                    {
                        "Text": "Data",
                        "Children": [
                            {"Text": "Memory Used", "Value": "16,9 GB", "SensorId": "/vram/data/2"},
                            {"Text": "Memory Available", "Value": "17,1 GB", "SensorId": "/vram/data/3"},
                        ],
                    }
                ],
            },
            {
                "Text": "Total Memory",
                "Children": [
                    {
                        "Text": "Data",
                        "Children": [
                            {"Text": "Memory Used", "Value": "14,1 GB", "SensorId": "/ram/data/0"},
                            {"Text": "Memory Available", "Value": "17,9 GB", "SensorId": "/ram/data/1"},
                        ],
                    }
                ],
            },
        ],
    }

    result = _empty_result()
    _walk_sensors(tree, result)

    assert result["ram_used_gb"] == 14.1
    assert result["ram_available_gb"] == 17.9


def test_walk_sensors_supports_amd_tctl_and_disk_fallback():
    tree = {
        "Text": "PC",
        "Children": [
            {
                "Text": "AMD Ryzen",
                "Children": [
                    {"Text": "CPU Total", "Value": "33.0 %", "SensorId": "/amdcpu/0/load/0"},
                    {"Text": "Core (Tctl/Tdie)", "Value": "55.5 °C", "SensorId": "/amdcpu/0/temperature/2"},
                ],
            },
            {
                "Text": "Samsung SSD 980",
                "Children": [
                    {"Text": "Used Space", "Value": "41.2 %", "SensorId": "/nvme/0/load/0"},
                ],
            },
        ],
    }

    result = _empty_result()
    _walk_sensors(tree, result)

    assert result["cpu_load"] == 33.0
    assert result["cpu_temp"] == 55.5
    assert result["disk_c_pct"] == 41.2


@pytest.mark.asyncio
async def test_fetch_telemetry_returns_null_fields_when_lhm_offline(monkeypatch):
    class FailingClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url):
            raise httpx.ConnectError("LHM offline")

    monkeypatch.setattr(httpx, "AsyncClient", FailingClient)

    data = await fetch_telemetry("http://localhost:8085/data.json")
    assert data == _empty_result()
