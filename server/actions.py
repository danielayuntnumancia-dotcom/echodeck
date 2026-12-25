import os
import subprocess
from pathlib import Path
from typing import Dict, Any, Tuple

try:
    import pyautogui
except ImportError:
    pyautogui = None


def find_action_by_id(config: Dict[str, Any], action_id: str) -> Dict[str, Any] | None:
    """Look up a configured button action dict by its id."""
    if not isinstance(action_id, str) or not action_id.strip():
        return None
    for page in config.get("pages", []):
        for btn in page.get("buttons", []):
            if btn.get("id") == action_id:
                return btn.get("action")
    return None


def execute_action(config: Dict[str, Any], action_id: str) -> Tuple[bool, str]:
    """Validate and execute a configured Stream Deck action by id."""
    action = find_action_by_id(config, action_id)
    if not action:
        return False, f"Accion no encontrada: {action_id}"

    action_type = action.get("type")
    value = action.get("value")

    try:
        if action_type == "command":
            if not isinstance(value, str) or not value.strip():
                return False, f"Comando vacio o invalido: {action_id}"
            subprocess.Popen(value, shell=True)
            return True, f"Comando lanzado: {action_id}"
        if action_type == "hotkey":
            if not isinstance(value, list) or not value or not all(
                isinstance(key, str) and key.strip() for key in value
            ):
                return False, f"Hotkey invalida: {action_id}"
            if pyautogui is None:
                return False, "pyautogui no instalado"
            pyautogui.hotkey(*value)
            return True, f"Hotkey ejecutada: {action_id}"
        if action_type == "open_file":
            if not isinstance(value, str) or not value.strip():
                return False, f"Ruta vacia o invalida: {action_id}"
            expanded = os.path.expandvars(os.path.expanduser(value.strip()))
            target = Path(expanded)
            if not target.exists():
                return False, f"Archivo no encontrado: {target}"
            startfile = getattr(os, "startfile", None)
            if startfile is None:
                return False, "open_file solo esta soportado en Windows"
            startfile(str(target))
            return True, f"Archivo abierto: {action_id}"
        return False, f"Tipo de accion no soportado: {action_type}"
    except Exception as exc:
        return False, str(exc)
