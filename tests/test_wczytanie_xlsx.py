import pytest
import pandas as pd
from unittest.mock import patch
from pliki_operacje.wczytanie_xlsx import (
    buduj_szereg_historyczny,
    wprowadz_przyszle_regresory,
    wybor_kolumn,
)


@pytest.fixture
def mock_excel(tmp_path):
    sciezka = tmp_path / "test.xlsx"
    pd.DataFrame({
        "Data": ["2020M01", "2020M02", "2020M03"],
        "Y": ["1 000,50", "1 200,00", "1 150,75"],
        "X": [1.0, 2.0, 3.0],
    }).to_excel(sciezka, index=False)
    return sciezka


def test_buduj_szereg_historyczny(mock_excel):
    df = buduj_szereg_historyczny(mock_excel, "A", "B", ["C"], "M")
    assert isinstance(df.index, pd.DatetimeIndex)
    assert len(df) == 3
    assert df["Y"].iloc[0] == 1000.50
    assert df.index.freqstr == "MS"


def test_buduj_szereg_historyczny_odwrocona_kolejnosc_kolumn(tmp_path):
    sciezka = tmp_path / "kolejnosc.xlsx"
    pd.DataFrame({
        "X": [10.0, 20.0],
        "Y": [100.0, 200.0],
        "Data": ["2020M01", "2020M02"],
    }).to_excel(sciezka, index=False)

    df = buduj_szereg_historyczny(sciezka, "C", "B", ["A"], "M")
    assert list(df.columns) == ["Y", "X"]
    assert df["Y"].tolist() == [100.0, 200.0]
    assert df["X"].tolist() == [10.0, 20.0]


def test_wprowadz_przyszle_regresory():
    daty = pd.date_range("2020-01-01", periods=3, freq="MS")
    df = pd.DataFrame({"Y": [1, 2, 3], "X": [10, 20, 30]}, index=daty)

    assert wprowadz_przyszle_regresory(df, horyzont=2, liczba_regresorow=0) is None

    with patch("builtins.input", side_effect=["40.5", "50.5"]):
        przyszle = wprowadz_przyszle_regresory(df, horyzont=2, liczba_regresorow=1)
        assert isinstance(przyszle, pd.DataFrame)
        assert len(przyszle) == 2
        assert przyszle["X"].tolist() == [40.5, 50.5]


def test_wybor_kolumn_blad():
    with patch("builtins.input", side_effect=["brak.xlsx"]):
        df, przyszle, horyzont = wybor_kolumn()
        assert df is None and przyszle is None and horyzont == 0


def test_wybor_kolumn_sukces(mock_excel):
    odpowiedzi = [mock_excel.name, "A", "B", "0", "M", "3"]
    with patch("builtins.input", side_effect=odpowiedzi):
        with patch("pliki_operacje.wyjatki.FOLDER_Z_PLIKAMI", mock_excel.parent):
            df, przyszle, horyzont = wybor_kolumn()
            assert isinstance(df, pd.DataFrame)
            assert przyszle is None
            assert horyzont == 3


def test_parsuj_lata_liczbowe_i_duplikaty(tmp_path):
    plik_lata = tmp_path / "roczne.xlsx"
    pd.DataFrame({"Rok": [2020, 2021, 2022, None], "Y": [10.0, 20.0, 30.0, None]}).to_excel(plik_lata, index=False)
    df = buduj_szereg_historyczny(plik_lata, "A", "B", [], "R")
    assert list(df.index.year) == [2020, 2021, 2022]
    assert len(df) == 3

    plik_dup = tmp_path / "duplikaty.xlsx"
    pd.DataFrame({"Data": ["2024-01-01", "2024-01-01"], "Y": [10.0, 20.0]}).to_excel(plik_dup, index=False)
    with pytest.raises(ValueError, match="zduplikowane daty"):
        buduj_szereg_historyczny(plik_dup, "A", "B", [], "M")
