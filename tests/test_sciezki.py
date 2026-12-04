import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from pliki_operacje.sciezki import katalog_bazowy, uruchom_w_venv_jesli_dostepne


def test_katalog_bazowy_skrypt():
    with patch.object(sys, "frozen", False, create=True):
        wynik = katalog_bazowy()
        assert wynik == Path(__file__).resolve().parent.parent


def test_katalog_bazowy_exe(tmp_path):
    fake_exe = tmp_path / "Generator.exe"
    with patch.object(sys, "frozen", True, create=True):
        with patch.object(sys, "executable", str(fake_exe)):
            wynik = katalog_bazowy()
            assert wynik == tmp_path.resolve()


def test_uruchom_w_venv_jesli_dostepne_przekierowuje(tmp_path):
    venv_py = tmp_path / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    venv_py.parent.mkdir(parents=True)
    venv_py.touch()

    with (
        patch("pliki_operacje.sciezki.katalog_bazowy", return_value=tmp_path),
        patch.object(sys, "prefix", "C:\\Python313"),
        patch.object(sys, "base_prefix", "C:\\Python313"),
        patch.dict(os.environ, {}, clear=False),
        patch("pliki_operacje.sciezki.subprocess.call", return_value=0) as mock_call,
    ):
        os.environ.pop("_GENERATOR_W_VENV", None)
        with pytest.raises(SystemExit) as exc:
            uruchom_w_venv_jesli_dostepne(["main.py"])
        assert exc.value.code == 0
        mock_call.assert_called_once()
        assert mock_call.call_args[0][0] == [str(venv_py), "main.py"]


def test_uruchom_w_venv_pomija_gdy_juz_w_venv():
    with (
        patch.object(sys, "prefix", "C:\\proj\\.venv"),
        patch.object(sys, "base_prefix", "C:\\Python313"),
        patch("pliki_operacje.sciezki.subprocess.call") as mock_call,
    ):
        uruchom_w_venv_jesli_dostepne(["main.py"])
        mock_call.assert_not_called()
