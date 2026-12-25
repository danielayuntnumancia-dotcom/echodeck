import httpx
from typing import Dict, Any, Optional


def _parse_float(value_str: Optional[str]) -> Optional[float]:
    if not value_str:
        return None
    cleaned = (
        value_str.replace("°C", "")
        .replace("%", "")
        .replace("GB", "")
        .replace(",", ".")
        .strip()
    )
    try:
        return float(cleaned)
    except ValueError:
        return None


def _walk_sensors(
    node: Dict[str, Any], result: Dict[str, Any], parent_text: str = ""
) -> None:
    """Recursively extract CPU, GPU, RAM, and primary disk metrics from an LHM node tree."""
    text = node.get("Text", "")
    value = node.get("Value", "")
    sensor_id = node.get("SensorId", "")

    if "CPU Total" in text and "%" in value and result.get("cpu_load") is None:
        result["cpu_load"] = _parse_float(value)
    elif (
        ("CPU Package" in text or "Core (Tctl/Tdie)" in text)
        and "°C" in value
        and result.get("cpu_temp") is None
    ):
        result["cpu_temp"] = _parse_float(value)
    elif "GPU Core" in text and "%" in value and result.get("gpu_load") is None:
        result["gpu_load"] = _parse_float(value)
    elif "GPU Core" in text and "°C" in value and result.get("gpu_temp") is None:
        result["gpu_temp"] = _parse_float(value)
    elif (
        "Memory Used" in text
        and "Virtual" not in text
        and "Virtual" not in parent_text
        and "GB" in value
        and result.get("ram_used_gb") is None
    ):
        result["ram_used_gb"] = _parse_float(value)
    elif (
        "Memory Available" in text
        and "Virtual" not in text
        and "Virtual" not in parent_text
        and "GB" in value
        and result.get("ram_available_gb") is None
    ):
        result["ram_available_gb"] = _parse_float(value)
    elif "Used Space" in text and "%" in value:
        is_c_drive = (
            "c:" in parent_text.lower()
            or "c:" in text.lower()
            or "/c/" in sensor_id.lower()
        )
        if is_c_drive or result.get("disk_c_pct") is None:
            result["disk_c_pct"] = _parse_float(value)

    for child in node.get("Children", []):
        _walk_sensors(child, result, text)


async def fetch_telemetry(lhm_url: str = "http://localhost:8085/data.json") -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "cpu_load": None,
        "cpu_temp": None,
        "ram_used_gb": None,
        "ram_total_gb": None,
        "gpu_load": None,
        "gpu_temp": None,
        "disk_c_pct": None,
    }
    try:
        async with httpx.AsyncClient(timeout=1.0) as client:
            resp = await client.get(lhm_url)
            resp.raise_for_status()
            raw = resp.json()
        _walk_sensors(raw, data)
        if data["ram_used_gb"] is not None and data.get("ram_available_gb") is not None:
            data["ram_total_gb"] = round(data["ram_used_gb"] + data["ram_available_gb"], 1)
        data.pop("ram_available_gb", None)
    except Exception:
        pass
    return data
