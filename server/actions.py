import subprocess
from typing import Dict, Any, Tuple

try:
    import pyautogui
except ImportError:
    pyautogui = None


def find_action_by_id(config: Dict[str, Any], action_id: str) -> Dict[str, Any] | None:
    for page in config.get("pages", []):
        for btn in page.get("buttons", []):
            if btn.get("id") == action_id:
                return btn.get("action")
    return None


def execute_action(config: Dict[str, Any], action_id: str) -> Tuple[bool, str]:
    action = find_action_by_id(config, action_id)
    if not action:
        return False, f"Accion no encontrada: {action_id}"

    action_type = action.get("type")
    value = action.get("value")

    try:
        if action_type == "command" and isinstance(value, str):
            subprocess.Popen(value, shell=True)
            return True, f"Comando lanzado: {action_id}"
        elif action_type == "hotkey" and isinstance(value, list):
            if pyautogui is None:
                return False, "pyautogui no instalado"
            pyautogui.hotkey(*value)
            return True, f"Hotkey ejecutada: {action_id}"
        else:
            return False, f"Tipo de accion no soportado: {action_type}"
    except Exception as exc:
        return False, str(exc)
