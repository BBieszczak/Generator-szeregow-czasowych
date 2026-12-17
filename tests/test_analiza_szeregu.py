import numpy as np
import pandas as pd

from pliki_operacje.analiza_szeregu import (
    analizuj_dodatkowe_mierniki,
    analizuj_szereg,
    analizuj_trend,
    analizuj_zmiennosc_i_cyklicznosc,
    okres_sezonowy,
    sprawdz_autokorelacje,
    sprawdz_stacjonarnosc,
    zapisz_analize_txt,
)


def test_okres_sezonowy():
    assert okres_sezonowy("M") == 12
    assert okres_sezonowy("K") == 4
    assert okres_sezonowy("R") == 1


def test_stacjonarnosc_szereg_stacjonarny():
    rng = np.random.default_rng(42)
    seria = pd.Series(rng.normal(0.0, 1.0, size=80))

    wynik = sprawdz_stacjonarnosc(seria)
    assert "blad" not in wynik
    assert wynik["adf_stacjonarny"] is True
    assert wynik["kpss_stacjonarny"] is True
    assert wynik["werdykt"] == "stacjonarny"


def test_stacjonarnosc_szereg_niestacjonarny():
    rng = np.random.default_rng(42)
    seria = pd.Series(np.cumsum(rng.normal(0.5, 1.0, size=80)))

    wynik = sprawdz_stacjonarnosc(seria)
    assert "blad" not in wynik
    assert wynik["adf_stacjonarny"] is False
    assert wynik["kpss_stacjonarny"] is False
    assert wynik["werdykt"] == "niestacjonarny"


def test_stacjonarnosc_przypadki_brzegowe():
    assert "Za mało obserwacji" in sprawdz_stacjonarnosc(pd.Series([1.0, 2.0, 3.0]))["blad"]
    assert "stałą wartość" in sprawdz_stacjonarnosc(pd.Series([5.0] * 10))["blad"]


def test_autokorelacja_szereg_zalezny_i_bialy_szum():
    rng = np.random.default_rng(42)
    szum = pd.Series(rng.normal(0.0, 1.0, size=100))
    wynik_szum = sprawdz_autokorelacje(szum, okres=12)
    assert "blad" not in wynik_szum
    assert wynik_szum["jest_autokorelacja"] is False

    # Silny proces AR(1): y_t = 0.85 * y_{t-1} + eps_t
    ar = [0.0]
    for eps in rng.normal(0.0, 1.0, size=100):
        ar.append(0.85 * ar[-1] + eps)
    wynik_ar = sprawdz_autokorelacje(pd.Series(ar), okres=12)
    assert "blad" not in wynik_ar
    assert wynik_ar["jest_autokorelacja"] is True
    assert 1 in wynik_ar["istotne_acf"]
    assert 1 in wynik_ar["istotne_pacf"]


def test_autokorelacja_przypadki_brzegowe():
    assert "Za mało obserwacji" in sprawdz_autokorelacje(pd.Series([1.0, 2.0, 3.0]))["blad"]
    assert "stałą wartość" in sprawdz_autokorelacje(pd.Series([4.0] * 10))["blad"]


def test_trend_liniowy_i_kwadratowy():
    t = np.arange(30, dtype=float)
    wynik_lin = analizuj_trend(pd.Series(10.0 + 2.5 * t))
    assert "blad" not in wynik_lin
    assert wynik_lin["kierunek"] == "rosnący"
    assert wynik_lin["najlepszy_stopien"] == 1
    assert wynik_lin["r2"][1] > 0.999

    wynik_kw = analizuj_trend(pd.Series((t - 15.0) ** 2))
    assert "blad" not in wynik_kw
    assert wynik_kw["r2"][2] > 0.999
    assert wynik_kw["r2"][2] > wynik_kw["r2"][1] + 0.5
    assert wynik_kw["najlepszy_stopien"] == 2


def test_trend_przypadki_brzegowe():
    assert "Za mało obserwacji" in analizuj_trend(pd.Series([1.0]))["blad"]
    assert "stałą wartość" in analizuj_trend(pd.Series([7.0] * 10))["blad"]


def test_zmiennosc_i_cyklicznosc_sezonowa():
    t = np.arange(60, dtype=float)
    seria = pd.Series(100.0 + 0.5 * t + 20.0 * np.sin(2 * np.pi * t / 12.0))

    wynik = analizuj_zmiennosc_i_cyklicznosc(seria, okres=12)
    assert "blad" not in wynik
    assert wynik["okno"] == 12
    assert wynik["ma_ostatnia"] > wynik["ma_pierwsza"]
    assert wynik["odch_std"] > 0
    assert abs(wynik["sredni_cykl"] - 12.0) <= 0.5
    assert abs(wynik["dominujacy_okres_fft"] - 12.0) <= 0.5


def test_zmiennosc_i_cyklicznosc_przypadki_brzegowe():
    assert "Za mało obserwacji" in analizuj_zmiennosc_i_cyklicznosc(pd.Series([1.0, 2.0]))["blad"]
    wynik_lin = analizuj_zmiennosc_i_cyklicznosc(pd.Series(np.linspace(10.0, 50.0, 20)), okres=4)
    assert wynik_lin["sredni_cykl"] is None


def test_dodatkowe_mierniki_sezonowosc_i_odstajace():
    t = np.arange(48, dtype=float)
    dane = 100.0 + 25.0 * np.sin(2 * np.pi * t / 12.0)
    dane[10] = 400.0  # wyraźna wartość odstająca

    wynik = analizuj_dodatkowe_mierniki(pd.Series(dane), okres=12)
    assert "blad" not in wynik
    assert wynik["cv"] is not None and wynik["cv"] > 0
    assert wynik["liczba_odstajacych"] >= 1
    assert wynik["sila_sezonowosci"] is not None and wynik["sila_sezonowosci"] > 0.3

    assert "Za mało obserwacji" in analizuj_dodatkowe_mierniki(pd.Series([1.0, 2.0]))["blad"]


def test_rekomendacja_croston_dla_zer():
    daty = pd.date_range("2024-01-01", periods=24, freq="MS")
    wartosci = [0.0 if i % 2 == 0 else float(10 + i) for i in range(24)]
    df = pd.DataFrame({"Popyt": wartosci}, index=daty)

    raport = analizuj_szereg(df, "M")
    assert "CROSTON" in raport
    assert "Udział zer: 50.0%" in raport

    # Szereg z zerami i wartościami ujemnymi nie powinien dostawać CROSTON
    df_uj = pd.DataFrame({"Saldo": [0.0 if i % 2 == 0 else float(i - 10) for i in range(24)]}, index=daty)
    assert "CROSTON" not in analizuj_szereg(df_uj, "M")


def test_rekomendacja_sezonowosc_i_trend_nieliniowy():
    daty = pd.date_range("2020-01-01", periods=72, freq="MS")
    t = np.arange(72, dtype=float)
    df_sez = pd.DataFrame({"Sprzedaz": 100.0 + 0.5 * t + 30.0 * np.sin(2 * np.pi * t / 12.0)}, index=daty)
    raport_sez = analizuj_szereg(df_sez, "M")
    linia_sug = next(l for l in raport_sez.splitlines() if "Sugerowane modele:" in l)
    sug_modele = [m.strip() for m in linia_sug.split(":", 1)[1].split(",")]
    assert "SARIMA" in sug_modele and "DHR" in sug_modele and "ARIMA" not in sug_modele
    assert "Opcja ML (n >= 60):" in raport_sez and "TFT" in raport_sez and "NNAR" in raport_sez

    df_nielin = pd.DataFrame({"Wzrost": 10.0 + (t - 30.0) ** 2}, index=daty)
    raport_nl = analizuj_szereg(df_nielin, "R")
    linia_nl = next(l for l in raport_nl.splitlines() if "Sugerowane modele:" in l)
    assert "GAM" in linia_nl and "ARDL" in raport_nl


def test_analizuj_szereg_przed_prognoza():
    daty = pd.date_range("2024-01-01", periods=24, freq="MS")
    df = pd.DataFrame({"Sprzedaz": np.linspace(100.0, 200.0, 24)}, index=daty)

    raport = analizuj_szereg(df, "M")
    assert "Sprzedaz" in raport
    assert "Liczba obserwacji:  24" in raport
    assert "okres sezonowy s = 12" in raport
    assert "Test ADF:" in raport
    assert "Test KPSS:" in raport
    assert "Test Ljunga-Boxa" in raport
    assert "ACF (pierwsze opóźnienia):" in raport
    assert "PACF (pierwsze opóźnienia):" in raport
    assert "Dekompozycja trendu" in raport
    assert "liniowy (st. 1)" in raport
    assert "kwadratowy (st. 2)" in raport
    assert "sześcienny (st. 3)" in raport
    assert "4. stopnia (st. 4)" in raport
    assert "Średnia krocząca" in raport
    assert "Odchylenie standardowe:" in raport
    assert "Średnia cykliczność:" in raport
    assert "Współczynnik zmienności (CV):" in raport
    assert "Skośność:" in raport
    assert "Siła sezonowości (F_s):" in raport
    assert "Sugerowane modele:" in raport
    assert "Wniosek:" in raport
    assert "Analiza po prognozie" not in raport


def test_analizuj_szereg_po_prognozie():
    rng = np.random.default_rng(7)
    daty = pd.date_range("2024-01-01", periods=24, freq="MS")
    y = np.linspace(100.0, 150.0, 24) + rng.normal(0, 1.0, 24)
    df = pd.DataFrame({"Sprzedaz": y}, index=daty)

    daty_pelne = pd.date_range("2024-01-01", periods=26, freq="MS")
    prognoza = pd.Series(np.concatenate([np.linspace(100.0, 150.0, 24), [152.0, 154.0]]), index=daty_pelne)

    raport = analizuj_szereg(df, "M", wynik_prognozy=("ARIMA", prognoza))
    assert "Analiza po prognozie — reszty modelu ARIMA" in raport
    assert "Liczba reszt:             24" in raport
    assert "Stacjonarność reszt (ADF i KPSS):" in raport
    assert "Autokorelacja reszt (ACF, PACF i Ljung-Box):" in raport
    assert "MAE" in raport
    assert "RMSE" in raport


def test_zapisz_analize_txt(tmp_path):
    cel = tmp_path / "podfolder" / "raport.txt"
    tresc = "Analiza szeregu — gęstość i skośność: 0.42"
    wynik = zapisz_analize_txt(tresc, cel)

    assert wynik == cel
    assert cel.is_file()
    assert cel.read_text(encoding="utf-8") == tresc
