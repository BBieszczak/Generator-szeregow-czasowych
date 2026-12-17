from unittest.mock import patch

import numpy as np
import pandas as pd

from modele.ARIMA import prognozuj_arima
from modele.DHR import prognozuj_dhr
from modele.SARIMA import prognozuj_sarima
from modele.STS import prognozuj_sts
from pliki_operacje.przedzial_ufnosci import oblicz_przedzial_ufnosci


def test_natywny_przedzial_arima_krotki_szereg():
    rng = np.random.default_rng(1)
    daty = pd.date_range("2024-01-01", periods=24, freq="MS")
    df = pd.DataFrame({"Y": 1000.0 + np.arange(24) * 5.0 + rng.normal(0.0, 10.0, 24)}, index=daty)

    prog = prognozuj_arima(df, None, horyzont=3)
    assert "przedzial_ufnosci" in prog.attrs

    dolna, gorna = oblicz_przedzial_ufnosci(df, prog, horyzont=3)
    margines_h1 = (gorna.iloc[0] - dolna.iloc[0]) / 2.0
    # Bez błędu pierwszej obserwacji (prog[0]==0) margines powinien być rzędu kilkunastu, nie ~400
    assert 5.0 < margines_h1 < 60.0
    assert (gorna - dolna).is_monotonic_increasing


def test_natywne_przedzialy_sarima_sts_dhr():
    rng = np.random.default_rng(7)
    daty = pd.date_range("2022-01-01", periods=30, freq="MS")
    df = pd.DataFrame({"Y": 100.0 + np.arange(30) * 2.0 + rng.normal(0.0, 3.0, 30)}, index=daty)

    for fn in (prognozuj_sarima, prognozuj_sts, prognozuj_dhr):
        prog = fn(df, None, horyzont=3)
        assert "przedzial_ufnosci" in prog.attrs
        dolna, gorna = oblicz_przedzial_ufnosci(df, prog, horyzont=3)
        assert len(dolna) == 3 and len(gorna) == 3
        assert (dolna < gorna).all()


def test_odfiltrowanie_artefaktu_startowego_i_nan():
    daty = pd.date_range("2024-01-01", periods=20, freq="MS")
    y = np.full(20, 1000.0)
    df = pd.DataFrame({"Y": y}, index=daty)
    daty_pelne = pd.date_range("2024-01-01", periods=22, freq="MS")

    # Pierwsza predykcja = 0.0 (jak przy d=1), reszta z błędem ±2.0, jedno NaN
    prog_hist = np.array([0.0] + [1000.0 + (2.0 if i % 2 else -2.0) for i in range(1, 20)])
    prog_hist[5] = np.nan
    prog = pd.Series(np.concatenate([prog_hist, [1000.0, 1000.0]]), index=daty_pelne)

    dolna, gorna = oblicz_przedzial_ufnosci(df, prog, horyzont=2)
    margines_h1 = (gorna.iloc[0] - dolna.iloc[0]) / 2.0
    assert 2.0 < margines_h1 < 15.0


def test_odfiltrowanie_zer_okna_i_adaptacja_zmiennosci():
    daty = pd.date_range("2024-01-01", periods=24, freq="MS")
    df = pd.DataFrame({"Y": np.full(24, 100.0)}, index=daty)
    daty_pelne = pd.date_range("2024-01-01", periods=26, freq="MS")

    # Pierwsze 3 punkty skopiowane 1:1 (reszta = 0), potem rosnący błąd w drugiej połowie
    bledy = [0.0, 0.0, 0.0] + [1.0] * 10 + [10.0] * 11
    prog = pd.Series(np.concatenate([100.0 - np.array(bledy), [100.0, 100.0]]), index=daty_pelne)

    dolna, gorna = oblicz_przedzial_ufnosci(df, prog, horyzont=2)
    margines_h1 = (gorna.iloc[0] - dolna.iloc[0]) / 2.0
    # Dzięki EWMA przedział reaguje na większą zmienność w drugiej połowie (margines > 15)
    assert margines_h1 > 15.0


def test_t_studenta_szerszy_dla_malej_proby_i_fallback_bez_scipy():
    daty = pd.date_range("2024-01-01", periods=6, freq="YS")
    df = pd.DataFrame({"Y": [10.0, 12.0, 14.0, 16.0, 18.0, 20.0]}, index=daty)
    daty_pelne = pd.date_range("2024-01-01", periods=8, freq="YS")
    prog = pd.Series([9.0, 13.0, 13.0, 17.0, 17.0, 21.0, 22.0, 24.0], index=daty_pelne)

    d_scipy, g_scipy = oblicz_przedzial_ufnosci(df, prog, horyzont=2)
    with patch("pliki_operacje.przedzial_ufnosci.stats", None):
        d_fall, g_fall = oblicz_przedzial_ufnosci(df, prog, horyzont=2)

    # Dla n=6 (df=5) kwantyl t_{0.975, 5} ≈ 2.57 > 1.96, a fallback Cornish-Fisher jest bardzo bliski scipy
    szer_scipy = g_scipy.iloc[0] - d_scipy.iloc[0]
    szer_fall = g_fall.iloc[0] - d_fall.iloc[0]
    assert abs(szer_scipy - szer_fall) / szer_scipy < 0.05
