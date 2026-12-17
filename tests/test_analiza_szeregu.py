import pandas as pd

from pliki_operacje.analiza_szeregu import analizuj_szereg, okres_sezonowy


def test_okres_sezonowy():
    assert okres_sezonowy("M") == 12
    assert okres_sezonowy("K") == 4
    assert okres_sezonowy("R") == 1


def test_analizuj_szereg_przed_prognoza():
    daty = pd.date_range("2024-01-01", periods=4, freq="MS")
    df = pd.DataFrame({"Sprzedaz": [100.0, 120.0, 110.0, 130.0]}, index=daty)

    raport = analizuj_szereg(df, "M")
    assert "Sprzedaz" in raport
    assert "Liczba obserwacji: 4" in raport
    assert "okres sezonowy s = 12" in raport
    assert "Analiza po prognozie" not in raport


def test_analizuj_szereg_po_prognozie():
    daty = pd.date_range("2024-01-01", periods=4, freq="MS")
    df = pd.DataFrame({"Sprzedaz": [100.0, 120.0, 110.0, 130.0]}, index=daty)
    daty_pelne = pd.date_range("2024-01-01", periods=6, freq="MS")
    prognoza = pd.Series([102.0, 118.0, 112.0, 128.0, 135.0, 140.0], index=daty_pelne)

    raport = analizuj_szereg(df, "M", wynik_prognozy=("ARIMA", prognoza))
    assert "Analiza po prognozie — reszty modelu ARIMA" in raport
    assert "Liczba reszt:            4" in raport
    assert "MAE" in raport
    assert "RMSE" in raport
