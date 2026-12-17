from __future__ import annotations

from pathlib import Path
import warnings

import numpy as np
import pandas as pd

from .sciezki import katalog_bazowy

FOLDER_ZAPISU = katalog_bazowy() / "analizy"

_OKRESY_SEZONOWE: dict[str, tuple[str, int]] = {
    "M": ("Miesięczna", 12),
    "K": ("Kwartalna", 4),
    "R": ("Roczna", 1),
}

_MIN_OBS_STACJONARNOSC = 6
_NAZWY_STOPNI_TRENDU: dict[int, str] = {
    1: "liniowy (st. 1)",
    2: "kwadratowy (st. 2)",
    3: "sześcienny (st. 3)",
    4: "4. stopnia (st. 4)",
}


def okres_sezonowy(jednostka: str) -> int:
    """Zwraca domyślny okres sezonowy dla częstotliwości M/K/R."""
    return _OKRESY_SEZONOWE.get(jednostka.upper(), ("Miesięczna", 12))[1]


def sprawdz_stacjonarnosc(seria: pd.Series, alfa: float = 0.05) -> dict[str, object]:
    """Przeprowadza testy ADF i KPSS oraz zwraca wyniki wraz ze słownym omówieniem."""
    wartosci = pd.Series(seria, dtype=float).dropna()
    if len(wartosci) < _MIN_OBS_STACJONARNOSC:
        return {"blad": f"Za mało obserwacji do testów ADF/KPSS (wymagane min. {_MIN_OBS_STACJONARNOSC})."}
    if wartosci.nunique() <= 1:
        return {"blad": "Szereg ma stałą wartość (zerowa wariancja) — nie można policzyć testów ADF/KPSS."}

    from statsmodels.tsa.stattools import adfuller, kpss

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        adf_stat, adf_p, adf_lags, *_ = adfuller(wartosci, autolag="AIC")
        kpss_stat, kpss_p, kpss_lags, _ = kpss(wartosci, regression="c", nlags="auto")

    adf_stacj = bool(adf_p < alfa)
    kpss_stacj = bool(kpss_p >= alfa)

    if adf_stacj and kpss_stacj:
        werdykt = "stacjonarny"
        omowienie = "Oba testy (ADF i KPSS) wskazują na stacjonarność — średnia i zmienność są stabilne w czasie."
    elif not adf_stacj and not kpss_stacj:
        werdykt = "niestacjonarny"
        omowienie = "Oba testy wskazują na niestacjonarność — występuje trend lub zmienna średnia (warto różnicować)."
    elif adf_stacj and not kpss_stacj:
        werdykt = "stacjonarny wokół trendu"
        omowienie = "ADF wskazuje stacjonarność, a KPSS ją odrzuca — prawdopodobna stacjonarność wokół trendu."
    else:
        werdykt = "niejednoznaczny"
        omowienie = "KPSS nie odrzuca stacjonarności, ale ADF jej nie potwierdza — możliwa słaba stacjonarność lub mała próba."

    return {
        "adf_stat": float(adf_stat),
        "adf_p": float(adf_p),
        "adf_lags": int(adf_lags),
        "adf_stacjonarny": adf_stacj,
        "kpss_stat": float(kpss_stat),
        "kpss_p": float(kpss_p),
        "kpss_lags": int(kpss_lags),
        "kpss_stacjonarny": kpss_stacj,
        "werdykt": werdykt,
        "omowienie": omowienie,
    }


def _formatuj_stacjonarnosc(wynik: dict[str, object], wciecie: str = "   ") -> list[str]:
    if "blad" in wynik:
        return [f"{wciecie}• {wynik['blad']}"]

    adf_opis = "stacjonarny (p < 0.05)" if wynik["adf_stacjonarny"] else "niestacjonarny (p >= 0.05)"
    kpss_opis = "stacjonarny (p >= 0.05)" if wynik["kpss_stacjonarny"] else "niestacjonarny (p < 0.05)"
    return [
        f"{wciecie}• Test ADF:  statystyka = {wynik['adf_stat']:.4f}, p = {wynik['adf_p']:.4f} (lags={wynik['adf_lags']}) → {adf_opis}",
        f"{wciecie}• Test KPSS: statystyka = {wynik['kpss_stat']:.4f}, p = {wynik['kpss_p']:.4f} (lags={wynik['kpss_lags']}) → {kpss_opis}",
        f"{wciecie}• Wniosek:   szereg {wynik['werdykt']}. {wynik['omowienie']}",
    ]


def sprawdz_autokorelacje(seria: pd.Series, okres: int = 12, alfa: float = 0.05) -> dict[str, object]:
    """Oblicza ACF, PACF oraz test Ljunga-Boxa wraz ze słownym omówieniem."""
    wartosci = pd.Series(seria, dtype=float).dropna()
    n = len(wartosci)
    if n < 4:
        return {"blad": "Za mało obserwacji do analizy autokorelacji (wymagane min. 4)."}
    if wartosci.nunique() <= 1:
        return {"blad": "Szereg ma stałą wartość — nie można policzyć ACF, PACF ani testu Ljunga-Boxa."}

    from statsmodels.stats.diagnostic import acorr_ljungbox
    from statsmodels.tsa.stattools import acf, pacf

    max_lag = max(1, min(max(okres, 6), n // 2 - 1))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        acf_vals = acf(wartosci, nlags=max_lag, fft=False)
        pacf_vals = pacf(wartosci, nlags=max_lag, method="ywm")
        lb = acorr_ljungbox(wartosci, lags=[max_lag], return_df=True)

    prog = float(1.96 / np.sqrt(n))
    acf_lags = {lag: float(acf_vals[lag]) for lag in range(1, max_lag + 1)}
    pacf_lags = {lag: float(pacf_vals[lag]) for lag in range(1, max_lag + 1)}
    istotne_acf = [lag for lag, val in acf_lags.items() if abs(val) > prog]
    istotne_pacf = [lag for lag, val in pacf_lags.items() if abs(val) > prog]

    lb_stat = float(lb["lb_stat"].iloc[0])
    lb_p = float(lb["lb_pvalue"].iloc[0])
    jest_autokorelacja = bool(lb_p < alfa)

    return {
        "max_lag": max_lag,
        "prog_istotnosci": prog,
        "acf": acf_lags,
        "pacf": pacf_lags,
        "istotne_acf": istotne_acf,
        "istotne_pacf": istotne_pacf,
        "lb_stat": lb_stat,
        "lb_p": lb_p,
        "jest_autokorelacja": jest_autokorelacja,
    }


def _formatuj_lagi(wartosci_lagow: dict[int, float], limit: int = 6) -> str:
    wybrane = list(wartosci_lagow.items())[:limit]
    return ", ".join(f"lag {lag}: {val:+.3f}" for lag, val in wybrane)


def _formatuj_autokorelacje(
    wynik: dict[str, object],
    dla_reszt: bool = False,
    wciecie: str = "   ",
) -> list[str]:
    if "blad" in wynik:
        return [f"{wciecie}• {wynik['blad']}"]

    acf_dict: dict[int, float] = wynik["acf"]  # type: ignore[assignment]
    pacf_dict: dict[int, float] = wynik["pacf"]  # type: ignore[assignment]
    ist_acf = wynik["istotne_acf"] or "brak"
    ist_pacf = wynik["istotne_pacf"] or "brak"
    lb_status = "istotna autokorelacja (p < 0.05)" if wynik["jest_autokorelacja"] else "brak istotnej autokorelacji (p >= 0.05)"

    if dla_reszt:
        omowienie = (
            "W resztach pozostała istotna autokorelacja — model nie wychwycił całej struktury danych."
            if wynik["jest_autokorelacja"]
            else "Reszty nie wykazują istotnej autokorelacji (zbliżone do białego szumu — dobre dopasowanie)."
        )
    else:
        omowienie = (
            "Występuje istotna zależność czasowa (dane dobrze nadają się do modeli autoregresyjnych, np. ARIMA/SARIMA)."
            if wynik["jest_autokorelacja"]
            else "Brak wyraźnej autokorelacji — szereg przypomina biały szum, prognozowanie może być trudne."
        )

    return [
        f"{wciecie}• Autokorelacja (lag 1): ACF(1) = {acf_dict[1]:+.4f}, PACF(1) = {pacf_dict[1]:+.4f} (próg ±{wynik['prog_istotnosci']:.3f})",
        f"{wciecie}• ACF (pierwsze opóźnienia):  {_formatuj_lagi(acf_dict)}",
        f"{wciecie}• PACF (pierwsze opóźnienia): {_formatuj_lagi(pacf_dict)}",
        f"{wciecie}• Istotne opóźnienia: ACF={ist_acf}, PACF={ist_pacf}",
        f"{wciecie}• Test Ljunga-Boxa (lag={wynik['max_lag']}): statystyka = {wynik['lb_stat']:.4f}, p = {wynik['lb_p']:.4f} → {lb_status}",
        f"{wciecie}• Wniosek: {omowienie}",
    ]


def analizuj_trend(seria: pd.Series) -> dict[str, object]:
    """Dopasowuje trendy wielomianowe stopnia 1–4 i wyznacza R² oraz omówienie."""
    wartosci = pd.Series(seria, dtype=float).dropna().to_numpy()
    n = len(wartosci)
    if n < 2:
        return {"blad": "Za mało obserwacji do wyznaczenia trendu (wymagane min. 2)."}

    ss_tot = float(np.sum((wartosci - wartosci.mean()) ** 2))
    if ss_tot == 0.0:
        return {"blad": "Szereg ma stałą wartość — nie można wyznaczyć trendu ani R²."}

    t = np.arange(n, dtype=float)
    t_norm = (t - t.mean()) / (t.std() or 1.0)
    nachylenie = float(np.polyfit(t, wartosci, 1)[0])

    r2_stopnie: dict[int, float] = {}
    for stopien in (1, 2, 3, 4):
        if n <= stopien:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            wsp = np.polyfit(t_norm, wartosci, stopien)
        pred = np.polyval(wsp, t_norm)
        ss_res = float(np.sum((wartosci - pred) ** 2))
        r2_stopnie[stopien] = max(0.0, min(1.0, 1.0 - ss_res / ss_tot))

    najlepszy = 1
    for stopien in (2, 3, 4):
        if stopien in r2_stopnie and r2_stopnie[stopien] - r2_stopnie[najlepszy] >= 0.02:
            najlepszy = stopien

    naj_r2 = r2_stopnie[najlepszy]
    kierunek = "rosnący" if nachylenie > 0 else ("malejący" if nachylenie < 0 else "płaski")
    if naj_r2 >= 0.75:
        sila = "silny"
    elif naj_r2 >= 0.40:
        sila = "umiarkowany"
    elif naj_r2 >= 0.15:
        sila = "słaby"
    else:
        sila = "brak wyraźnego"

    if sila == "brak wyraźnego":
        omowienie = "Brak wyraźnego trendu wielomianowego (R² < 0.15) — dominują wahania krótkookresowe lub szum."
    else:
        omowienie = (
            f"Wykryto {sila} trend {kierunek} (najlepiej i najprościej opisuje go trend "
            f"{_NAZWY_STOPNI_TRENDU[najlepszy]}, R² = {naj_r2:.4f})."
        )

    return {
        "nachylenie": nachylenie,
        "kierunek": kierunek,
        "r2": r2_stopnie,
        "najlepszy_stopien": najlepszy,
        "sila": sila,
        "omowienie": omowienie,
    }


def _formatuj_trend(wynik: dict[str, object], wciecie: str = "   ") -> list[str]:
    if "blad" in wynik:
        return [f"{wciecie}• {wynik['blad']}"]

    r2_dict: dict[int, float] = wynik["r2"]  # type: ignore[assignment]
    linie = [f"{wciecie}• Kierunek liniowy: {wynik['kierunek']} (nachylenie: {wynik['nachylenie']:+.4f} / okres)"]
    for stopien in (1, 2, 3, 4):
        if stopien in r2_dict:
            linie.append(f"{wciecie}• Trend {_NAZWY_STOPNI_TRENDU[stopien]:<20} R² = {r2_dict[stopien]:.4f}")
        else:
            linie.append(f"{wciecie}• Trend {_NAZWY_STOPNI_TRENDU[stopien]:<20} za mało obserwacji")
    linie.append(f"{wciecie}• Wniosek: {wynik['omowienie']}")
    return linie


def analizuj_zmiennosc_i_cyklicznosc(seria: pd.Series, okres: int = 12) -> dict[str, object]:
    """Oblicza średnią kroczącą, odchylenie standardowe (całościowe i kroczące) oraz średnią cykliczność."""
    wartosci = pd.Series(seria, dtype=float).dropna()
    n = len(wartosci)
    if n < 3:
        return {"blad": "Za mało obserwacji do analizy zmienności i cykliczności (wymagane min. 3)."}

    okno = max(2, min(max(okres, 3), n // 2))
    ma = wartosci.rolling(window=okno).mean().dropna()
    odch_std = float(wartosci.std(ddof=1))
    roll_std = wartosci.rolling(window=okno).std(ddof=1).dropna()

    # Usunięcie trendu liniowego przed analizą cykliczności
    y_arr = wartosci.to_numpy()
    t = np.arange(n, dtype=float)
    wsp_lin = np.polyfit(t, y_arr, 1)
    detrend = y_arr - np.polyval(wsp_lin, t)
    std_detrend = float(detrend.std(ddof=1))

    sredni_cykl: float | None = None
    dominujacy_okres_fft: float | None = None

    if std_detrend > 1e-12:
        szczyty = np.where((detrend[1:-1] > detrend[:-2]) & (detrend[1:-1] >= detrend[2:]))[0] + 1
        if len(szczyty) >= 2:
            sredni_cykl = float(np.mean(np.diff(szczyty)))

        moc = np.abs(np.fft.rfft(detrend)) ** 2
        czest = np.fft.rfftfreq(n, d=1.0)
        maska = (czest > 0) & (czest >= 2.0 / n)
        if np.any(maska):
            idx_max = int(np.argmax(moc[maska]))
            f_dom = float(czest[maska][idx_max])
            if f_dom > 0:
                dominujacy_okres_fft = float(1.0 / f_dom)

    if sredni_cykl is None and dominujacy_okres_fft is not None:
        sredni_cykl = dominujacy_okres_fft

    zmiana_std = (
        "rosnąca"
        if len(roll_std) >= 2 and roll_std.iloc[-1] > roll_std.iloc[0] * 1.2
        else (
            "malejąca"
            if len(roll_std) >= 2 and roll_std.iloc[-1] < roll_std.iloc[0] * 0.8
            else "stabilna"
        )
    )

    if sredni_cykl is None:
        opis_cyklu = "Brak wykrywalnych wahań cyklicznych (dane niemal dokładnie liniowe lub stałe)."
    elif okres > 1 and abs(sredni_cykl - okres) <= max(1.5, okres * 0.2):
        opis_cyklu = f"Średnia cykliczność (~{sredni_cykl:.1f} okr.) jest zbliżona do sezonu (s={okres}) — wyraźny cykl sezonowy."
    else:
        opis_cyklu = f"Średnia długość cyklu wynosi ~{sredni_cykl:.1f} okresów (dominujący okres FFT: {dominujacy_okres_fft:.1f})." if dominujacy_okres_fft else f"Średnia długość cyklu wynosi ~{sredni_cykl:.1f} okresów."

    return {
        "okno": okno,
        "ma_pierwsza": float(ma.iloc[0]),
        "ma_ostatnia": float(ma.iloc[-1]),
        "ma_min": float(ma.min()),
        "ma_max": float(ma.max()),
        "odch_std": odch_std,
        "roll_std_srednie": float(roll_std.mean()) if not roll_std.empty else 0.0,
        "zmiennosc_trend": zmiana_std,
        "sredni_cykl": sredni_cykl,
        "dominujacy_okres_fft": dominujacy_okres_fft,
        "omowienie": f"Zmienność w czasie jest {zmiana_std}. {opis_cyklu}",
    }


def _fmt(wartosc: float) -> str:
    return f"{wartosc:,.2f}".replace(",", " ")


def _formatuj_zmiennosc_i_cyklicznosc(wynik: dict[str, object], wciecie: str = "   ") -> list[str]:
    if "blad" in wynik:
        return [f"{wciecie}• {wynik['blad']}"]

    cykl_str = f"{wynik['sredni_cykl']:.2f} okresów" if wynik["sredni_cykl"] is not None else "brak wyraźnego cyklu"
    fft_str = f" (FFT: {wynik['dominujacy_okres_fft']:.2f})" if wynik["dominujacy_okres_fft"] is not None else ""
    return [
        f"{wciecie}• Średnia krocząca (okno={wynik['okno']}): start = {_fmt(wynik['ma_pierwsza'])}, koniec = {_fmt(wynik['ma_ostatnia'])} (min {_fmt(wynik['ma_min'])}, max {_fmt(wynik['ma_max'])})",
        f"{wciecie}• Odchylenie standardowe: całościowe = {_fmt(wynik['odch_std'])}, śr. kroczące = {_fmt(wynik['roll_std_srednie'])} (zmienność {wynik['zmiennosc_trend']})",
        f"{wciecie}• Średnia cykliczność:    {cykl_str}{fft_str}",
        f"{wciecie}• Wniosek: {wynik['omowienie']}",
    ]


def analizuj_dodatkowe_mierniki(seria: pd.Series, okres: int = 12) -> dict[str, object]:
    """Oblicza dodatkowe mierniki rozkładu, wartości odstające (IQR) i siłę sezonowości."""
    wartosci = pd.Series(seria, dtype=float).dropna()
    n = len(wartosci)
    if n < 3:
        return {"blad": "Za mało obserwacji do dodatkowych mierników (wymagane min. 3)."}

    srednia = float(wartosci.mean())
    std = float(wartosci.std(ddof=1))
    cv = float(abs(std / srednia) * 100.0) if abs(srednia) > 1e-12 else None
    skosnosc = float(wartosci.skew()) if std > 0 else 0.0
    kurtoza = float(wartosci.kurt()) if (n >= 4 and std > 0) else 0.0

    q1, q3 = np.percentile(wartosci.to_numpy(), [25, 75])
    iqr = float(q3 - q1)
    dolny_prog, gorny_prog = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    odstajace = int(((wartosci < dolny_prog) | (wartosci > gorny_prog)).sum())
    procent_odst = float(odstajace / n * 100.0)
    procent_zer = float((wartosci == 0.0).mean() * 100.0)

    sila_sezonowosci: float | None = None
    if okres > 1 and n >= 2 * okres and std > 0:
        from statsmodels.tsa.seasonal import seasonal_decompose

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            dek = seasonal_decompose(wartosci.to_numpy(), model="additive", period=okres)
        reszty = dek.resid[~np.isnan(dek.resid)]
        sez_res = (dek.seasonal + dek.resid)[~np.isnan(dek.resid)]
        var_sr = float(np.var(sez_res))
        sila_sezonowosci = max(0.0, min(1.0, 1.0 - float(np.var(reszty)) / var_sr)) if var_sr > 1e-12 else 0.0

    return {
        "cv": cv,
        "skosnosc": skosnosc,
        "kurtoza": kurtoza,
        "iqr": iqr,
        "liczba_odstajacych": odstajace,
        "procent_odstajacych": procent_odst,
        "procent_zer": procent_zer,
        "sila_sezonowosci": sila_sezonowosci,
    }


def _formatuj_dodatkowe_mierniki(wynik: dict[str, object], wciecie: str = "   ") -> list[str]:
    if "blad" in wynik:
        return [f"{wciecie}• {wynik['blad']}"]

    cv = wynik["cv"]
    cv_str = f"{cv:.1f}%" if cv is not None else "nieokreślony (średnia ≈ 0)"
    skosnosc = float(wynik["skosnosc"])  # type: ignore[arg-type]
    opis_skos = "symetryczny" if abs(skosnosc) < 0.5 else ("prawostronnie skośny" if skosnosc > 0 else "lewostronnie skośny")

    kurtoza = float(wynik["kurtoza"])  # type: ignore[arg-type]
    opis_kurt = "ciężkie ogony (skrajne wyskoki)" if kurtoza > 1.0 else ("spłaszczony" if kurtoza < -1.0 else "zbliżony do normalnego")

    sila_sez = wynik["sila_sezonowosci"]
    if sila_sez is None:
        sez_str = "nieobliczona (za krótki szereg lub brak okresu sezonowego)"
    else:
        opis_sez = "silna" if sila_sez >= 0.60 else ("umiarkowana" if sila_sez >= 0.30 else "słaba / brak")
        sez_str = f"{sila_sez:.3f} ({opis_sez})"

    return [
        f"{wciecie}• Współczynnik zmienności (CV): {cv_str} | IQR = {wynik['iqr']:,.2f}".replace(",", " "),
        f"{wciecie}• Skośność: {skosnosc:+.3f} ({opis_skos}) | Kurtoza: {kurtoza:+.3f} ({opis_kurt})",
        f"{wciecie}• Wartości odstające (IQR): {wynik['liczba_odstajacych']} ({wynik['procent_odstajacych']:.1f}%) | Udział zer: {wynik['procent_zer']:.1f}%",
        f"{wciecie}• Siła sezonowości (F_s):   {sez_str}",
    ]


def _zbuduj_rekomendacje(
    n: int,
    stacj: dict[str, object],
    autokor: dict[str, object],
    trend: dict[str, object],
    dodatkowe: dict[str, object],
) -> list[str]:
    modele: list[str] = []
    uwagi: list[str] = []

    if float(dodatkowe.get("procent_zer", 0.0) or 0.0) >= 20.0:
        modele.append("CROSTON")
        uwagi.append("duży udział zer (szereg przerywany)")

    sila_sez = dodatkowe.get("sila_sezonowosci")
    if isinstance(sila_sez, float) and sila_sez >= 0.35:
        modele.extend(["SARIMA", "PROPHET", "STLS", "BTST"])
        uwagi.append("wyraźna sezonowość")

    if trend.get("sila") in ("silny", "umiarkowany") or stacj.get("werdykt") == "niestacjonarny":
        modele.extend(["ARIMA", "ETS", "THETA"])
        uwagi.append("trend / niestacjonarność")

    if n >= 60 and autokor.get("jest_autokorelacja"):
        modele.extend(["XG_BOOST", "LSTM", "GRU"])

    if not modele:
        modele = ["ETS", "THETA", "ARIMA"]
        uwagi.append("brak silnego trendu i sezonowości — zalecane proste modele")

    unikalne = list(dict.fromkeys(modele))
    linie = [
        f"   • Główne cechy:        {', '.join(uwagi)}.",
        f"   • Sugerowane modele:   {', '.join(unikalne[:5])}",
    ]
    if float(dodatkowe.get("procent_odstajacych", 0.0) or 0.0) >= 5.0:
        linie.append("   • Uwaga na odstające:  w danych występują wartości odstające — warto rozważyć PROPHET, XG_BOOST lub GAMLSS.")
    return linie


def analizuj_szereg(
    df: pd.DataFrame,
    jednostka: str,
    wynik_prognozy: tuple[str, pd.Series] | None = None,
) -> str:
    """Generuje tekstowy raport opisujący szereg historyczny oraz opcjonalnie reszty po prognozie."""
    y = df.iloc[:, 0].astype(float)
    nazwa_y = str(df.columns[0])
    nazwa_czest, okres = _OKRESY_SEZONOWE.get(jednostka.upper(), ("Miesięczna", 12))

    stacj = sprawdz_stacjonarnosc(y)
    autokor = sprawdz_autokorelacje(y, okres=okres)
    trend = analizuj_trend(y)
    zmiennosc = analizuj_zmiennosc_i_cyklicznosc(y, okres=okres)
    dodatkowe = analizuj_dodatkowe_mierniki(y, okres=okres)

    linie = [
        f"=== ANALIZA SZEREGU CZASOWEGO: {nazwa_y} ===",
        "",
        "1. Podstawowe informacje o danych",
        f"   • Liczba obserwacji:  {len(y)}",
        f"   • Zakres dat:         {df.index[0].date()} – {df.index[-1].date()}",
        f"   • Częstotliwość:      {nazwa_czest} (okres sezonowy s = {okres})",
        f"   • Minimum / Maksimum: {y.min():,.2f} / {y.max():,.2f}".replace(",", " "),
        f"   • Średnia / Mediana:  {y.mean():,.2f} / {y.median():,.2f}".replace(",", " "),
        "",
        "2. Stacjonarność (ADF i KPSS, α = 0.05)",
        *_formatuj_stacjonarnosc(stacj),
        "",
        "3. Autokorelacja (ACF, PACF i Test Ljunga-Boxa, α = 0.05)",
        *_formatuj_autokorelacje(autokor),
        "",
        "4. Dekompozycja trendu (wielomiany stopnia 1–4 i R²)",
        *_formatuj_trend(trend),
        "",
        "5. Średnia krocząca, odchylenie standardowe i cykliczność",
        *_formatuj_zmiennosc_i_cyklicznosc(zmiennosc),
        "",
        "6. Dodatkowe mierniki (rozkład, sezonowość, odstające)",
        *_formatuj_dodatkowe_mierniki(dodatkowe),
        "",
        "7. Podsumowanie i podpowiedź wyboru modelu",
        *_zbuduj_rekomendacje(len(y), stacj, autokor, trend, dodatkowe),
    ]

    if wynik_prognozy is not None:
        nazwa_modelu, prognoza = wynik_prognozy
        reszty = (y - prognoza.reindex(df.index)).dropna()
        linie.extend(["", f"8. Analiza po prognozie — reszty modelu {nazwa_modelu}"])
        if reszty.empty:
            linie.append("   • Brak wspólnych obserwacji do wyznaczenia reszt modelu.")
        else:
            odch = float(reszty.std(ddof=1)) if len(reszty) > 1 else 0.0
            mae = float(reszty.abs().mean())
            rmse = float(np.sqrt((reszty ** 2).mean()))
            linie.extend([
                f"   • Liczba reszt:             {len(reszty)}",
                f"   • Średnia reszt:            {reszty.mean():.4f}",
                f"   • Odchylenie std. reszt:    {odch:.4f}",
                f"   • MAE (średni błąd bezwz.): {mae:.4f}",
                f"   • RMSE (pierwiastek MSE):   {rmse:.4f}",
                "   Stacjonarność reszt (ADF i KPSS):",
                *_formatuj_stacjonarnosc(sprawdz_stacjonarnosc(reszty), wciecie="     "),
                "   Autokorelacja reszt (ACF, PACF i Ljung-Box):",
                *_formatuj_autokorelacje(sprawdz_autokorelacje(reszty, okres=okres), dla_reszt=True, wciecie="     "),
            ])
    else:
        linie.extend([
            "",
            "Wskazówka: po wygenerowaniu prognozy kliknij ponownie „Testuj i omów”,",
            "aby dołączyć analizę reszt dopasowanego modelu.",
        ])

    return "\n".join(linie)


def zapisz_analize_txt(raport: str, sciezka: Path) -> Path:
    """Zapisuje tekstowy raport analizy do pliku .txt w kodowaniu UTF-8."""
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    sciezka.write_text(raport, encoding="utf-8")
    return sciezka
