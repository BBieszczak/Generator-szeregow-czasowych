import os
import subprocess
import sys
from pathlib import Path


def katalog_bazowy() -> Path:
    """Zwraca katalog główny programu (obok pliku .exe lub katalog projektu)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def uruchom_w_venv_jesli_dostepne(argumenty: list[str]) -> None:
    """Przekierowuje uruchomienie do lokalnego .venv, jeśli program wystartował z globalnego Pythona."""
    if getattr(sys, "frozen", False) or sys.prefix != sys.base_prefix or os.environ.get("_GENERATOR_W_VENV"):
        return

    kandydat = katalog_bazowy() / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if not kandydat.is_file():
        return

    env = os.environ.copy()
    env["_GENERATOR_W_VENV"] = "1"
    raise SystemExit(subprocess.call([str(kandydat), *argumenty], env=env))
