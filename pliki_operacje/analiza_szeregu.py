from __future__ import annotations

from pathlib import Path
from typing import Any
import warnings

import numpy as np
import pandas as pd

from .sciezki import katalog_bazowy

FOLDER_ZAPISU = katalog_bazowy() / "analizy"

_OKRESY_SEZONOWE = {"M": ("Miesięczna", 12), "K": ("Kwartalna", 4), "R": ("Roczna", 1)}
_NAZWY_STOPNI = {1: "liniowy (st. 1)", 2: "kwadratowy (st. 2)", 3: "sześcienny (st. 3)", 4: "4. stopnia (st. 4)"}
_WERDYKTY_STACJ = {
    (True, True): ("stacjonarny", "Oba testy (ADF i KPSS) wskazują na stacjonarność — średnia i zmienność są stabilne w czasie."),
    (False, False): ("niestacjonarny", "Oba testy wskazują na niestacjonarność — występuje trend lub zmienna średnia (warto różnicować)."),
    (True, False): ("stacjonarny wokół trendu", "ADF wskazuje stacjonarność, a KPSS ją odrzuca — prawdopodobna stacjonarność wokół trendu."),
    (False, True): ("niejednoznaczny", "KPSS nie odrzuca stacjonarności, ale ADF jej nie potwierdza — możliwa słaba stacjonarność lub mała próba."),
}


def okres_sezonowy(jednostka: str) -> int:
    """Zwraca domyślny okres sezonowy dla częstotliwości M/K/R."""
    return _OKRESY_SEZONOWE.get(jednostka.upper(), ("Miesięczna", 12))[1]


def _fmt(wartosc: float) -> str:
    return f"{wartosc:,.2f}".replace(",", " ")


def _przygotuj(seria: pd.Series, min_n: int, wymagaj_zmiennosci: bool = True) -> tuple[pd.Series | None, str | None]:
    w = pd.Series(seria, dtype=float).dropna()
    if len(w) < min_n:
        return None, f"Za mało obserwacji (wymagane min. {min_n})."
    if wymagaj_zmiennosci and w.nunique() <= 1:
        return None, "Szereg ma stałą wartość (zerowa wariancja) — nie można obliczyć mierników."
    return w, None


def sprawdz_stacjonarnosc(seria: pd.Series, alfa: float = 0.05) -> dict[str, Any]:
    """Przeprowadza testy ADF i KPSS oraz zwraca wyniki wraz ze słownym omówieniem."""
    w, blad = _przygotuj(seria, min_n=6)
    if blad or w is None:
        return {"blad": blad}

    from statsmodels.tsa.stattools import adfuller, kpss

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        adf_stat, adf_p, adf_lags, *_ = adfuller(w, autolag="AIC")
        kpss_stat, kpss_p, kpss_lags, _ = kpss(w, regression="c", nlags="auto")

    adf_ok, kpss_ok = bool(adf_p < alfa), bool(kpss_p >= alfa)
    werdykt, omowienie = _WERDYKTY_STACJ[(adf_ok, kpss_ok)]
    return {
        "adf_stat": float(adf_stat), "adf_p": float(adf_p), "adf_lags": int(adf_lags), "adf_stacjonarny": adf_ok,
        "kpss_stat": float(kpss_stat), "kpss_p": float(kpss_p), "kpss_lags": int(kpss_lags), "kpss_stacjonarny": kpss_ok,
        "werdykt": werdykt, "omowienie": omowienie,
    }


def sprawdz_autokorelacje(seria: pd.Series, okres: int = 12, alfa: float = 0.05) -> dict[str, Any]:
    """Oblicza ACF, PACF oraz test Ljunga-Boxa wraz ze słownym omówieniem."""
    w, blad = _przygotuj(seria, min_n=4)
    if blad or w is None:
        return {"blad": blad}

    from statsmodels.stats.diagnostic import acorr_ljungbox
    from statsmodels.tsa.stattools import acf, pacf

    n = len(w)
    max_lag = max(1, min(max(okres, 6), n // 2 - 1))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        acf_vals = acf(w, nlags=max_lag, fft=False)
        pacf_vals = pacf(w, nlags=max_lag, method="ywm")
        lb = acorr_ljungbox(w, lags=[max_lag], return_df=True)

    prog = float(1.96 / np.sqrt(n))
    acf_lags = {i: float(acf_vals[i]) for i in range(1, max_lag + 1)}
    pacf_lags = {i: float(pacf_vals[i]) for i in range(1, max_lag + 1)}
    lb_p = float(lb["lb_pvalue"].iloc[0])
    return {
        "max_lag": max_lag, "prog_istotnosci": prog, "acf": acf_lags, "pacf": pacf_lags,
        "istotne_acf": [i for i, v in acf_lags.items() if abs(v) > prog],
        "istotne_pacf": [i for i, v in pacf_lags.items() if abs(v) > prog],
        "lb_stat": float(lb["lb_stat"].iloc[0]), "lb_p": lb_p, "jest_autokorelacja": bool(lb_p < alfa),
    }


def analizuj_trend(seria: pd.Series) -> dict[str, Any]:
    """Dopasowuje trendy wielomianowe stopnia 1–4 i wyznacza R² oraz omówienie."""
    w, blad = _przygotuj(seria, min_n=2)
    if blad or w is None:
        return {"blad": blad}

    y = w.to_numpy()
    n = len(y)
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    t = np.arange(n, dtype=float)
    t_norm = (t - t.mean()) / (t.std() or 1.0)
    nachylenie = float(np.polyfit(t, y, 1)[0])

    r2: dict[int, float] = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for st in (1, 2, 3, 4):
            if n > st:
                pred = np.polyval(np.polyfit(t_norm, y, st), t_norm)
                r2[st] = max(0.0, min(1.0, 1.0 - float(np.sum((y - pred) ** 2)) / ss_tot))

    najlepszy = 1
    for st in (2, 3, 4):
        if st in r2 and r2[st] - r2[najlepszy] >= 0.02:
            najlepszy = st

    naj_r2 = r2[najlepszy]
    kierunek = "rosnący" if nachylenie > 0 else ("malejący" if nachylenie < 0 else "płaski")
    sila = next((e for p, e in ((0.75, "silny"), (0.40, "umiarkowany"), (0.15, "słaby")) if naj_r2 >= p), "brak wyraźnego")
    omowienie = (
        "Brak wyraźnego trendu wielomianowego (R² < 0.15) — dominują wahania krótkookresowe lub szum."
        if sila == "brak wyraźnego"
        else f"Wykryto {sila} trend {kierunek} (najlepiej i najprościej opisuje go trend {_NAZWY_STOPNI[najlepszy]}, R² = {naj_r2:.4f})."
    )
    return {
        "nachylenie": nachylenie, "kierunek": kierunek, "r2": r2,
        "najlepszy_stopien": najlepszy, "sila": sila, "omowienie": omowienie,
    }


def analizuj_zmiennosc_i_cyklicznosc(seria: pd.Series, okres: int = 12) -> dict[str, Any]:
    """Oblicza średnią kroczącą, odchylenie standardowe (całościowe i kroczące) oraz średnią cykliczność."""
    w, blad = _przygotuj(seria, min_n=3, wymagaj_zmiennosci=False)
    if blad or w is None:
        return {"blad": blad}

    n = len(w)
    okno = max(2, min(max(okres, 3), n // 2))
    ma = w.rolling(okno).mean().dropna()
    roll_std = w.rolling(okno).std(ddof=1).dropna()

    y = w.to_numpy()
    t = np.arange(n, dtype=float)
    detrend = y - np.polyval(np.polyfit(t, y, 1), t)

    sredni_cykl: float | None = None
    okres_fft: float | None = None
    if float(detrend.std(ddof=1)) > 1e-12:
        szczyty = np.where((detrend[1:-1] > detrend[:-2]) & (detrend[1:-1] >= detrend[2:]))[0] + 1
        if len(szczyty) >= 2:
            sredni_cykl = float(np.mean(np.diff(szczyty)))
        moc = np.abs(np.fft.rfft(detrend)) ** 2
        czest = np.fft.rfftfreq(n, d=1.0)
        maska = czest >= 2.0 / n
        if np.any(maska):
            f_dom = float(czest[maska][int(np.argmax(moc[maska]))])
            if f_dom > 0:
                okres_fft = 1.0 / f_dom
    sredni_cykl = sredni_cykl or okres_fft

    zmiana = (
        "rosnąca" if len(roll_std) >= 2 and roll_std.iloc[-1] > roll_std.iloc[0] * 1.2
        else ("malejąca" if len(roll_std) >= 2 and roll_std.iloc[-1] < roll_std.iloc[0] * 0.8 else "stabilna")
    )
    if sredni_cykl is None:
        opis_cyklu = "Brak wykrywalnych wahań cyklicznych (dane niemal dokładnie liniowe lub stałe)."
    elif okres > 1 and abs(sredni_cykl - okres) <= max(1.5, okres * 0.2):
        opis_cyklu = f"Średnia cykliczność (~{sredni_cykl:.1f} okr.) jest zbliżona do sezonu (s={okres}) — wyraźny cykl sezonowy."
    else:
        dod_fft = f" (dominujący okres FFT: {okres_fft:.1f})" if okres_fft else ""
        opis_cyklu = f"Średnia długość cyklu wynosi ~{sredni_cykl:.1f} okresów{dod_fft}."

    return {
        "okno": okno, "ma_pierwsza": float(ma.iloc[0]), "ma_ostatnia": float(ma.iloc[-1]),
        "ma_min": float(ma.min()), "ma_max": float(ma.max()), "odch_std": float(w.std(ddof=1)),
        "roll_std_srednie": float(roll_std.mean()) if not roll_std.empty else 0.0,
        "zmiennosc_trend": zmiana, "sredni_cykl": sredni_cykl, "dominujacy_okres_fft": okres_fft,
        "omowienie": f"Zmienność w czasie jest {zmiana}. {opis_cyklu}",
    }


def analizuj_dodatkowe_mierniki(seria: pd.Series, okres: int = 12) -> dict[str, Any]:
    """Oblicza dodatkowe mierniki rozkładu, wartości odstające (IQR) i siłę sezonowości."""
    w, blad = _przygotuj(seria, min_n=3, wymagaj_zmiennosci=False)
    if blad or w is None:
        return {"blad": blad}

    n = len(w)
    sr, std = float(w.mean()), float(w.std(ddof=1))
    q1, q3 = np.percentile(w.to_numpy(), [25, 75])
    iqr = float(q3 - q1)
    odst = int(((w < q1 - 1.5 * iqr) | (w > q3 + 1.5 * iqr)).sum())

    sila_sez: float | None = None
    if okres > 1 and n >= 2 * okres and std > 0:
        from statsmodels.tsa.seasonal import seasonal_decompose

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            dek = seasonal_decompose(w.to_numpy(), model="additive", period=okres)
        ok = ~np.isnan(dek.resid)
        var_sr = float(np.var((dek.seasonal + dek.resid)[ok]))
        sila_sez = max(0.0, min(1.0, 1.0 - float(np.var(dek.resid[ok])) / var_sr)) if var_sr > 1e-12 else 0.0

    return {
        "cv": float(abs(std / sr) * 100.0) if abs(sr) > 1e-12 else None,
        "skosnosc": float(w.skew()) if std > 0 else 0.0,
        "kurtoza": float(w.kurt()) if (n >= 4 and std > 0) else 0.0,
        "iqr": iqr, "liczba_odstajacych": odst, "procent_odstajacych": odst / n * 100.0,
        "procent_zer": float((w == 0.0).mean() * 100.0), "sila_sezonowosci": sila_sez,
    }


def _fmt_stacjonarnosc(w: dict[str, Any], tab: str = "   ") -> list[str]:
    if "blad" in w:
        return [f"{tab}• {w['blad']}"]
    adf_o = "stacjonarny (p < 0.05)" if w["adf_stacjonarny"] else "niestacjonarny (p >= 0.05)"
    kpss_o = "stacjonarny (p >= 0.05)" if w["kpss_stacjonarny"] else "niestacjonarny (p < 0.05)"
    return [
        f"{tab}• Test ADF:  statystyka = {w['adf_stat']:.4f}, p = {w['adf_p']:.4f} (lags={w['adf_lags']}) → {adf_o}",
        f"{tab}• Test KPSS: statystyka = {w['kpss_stat']:.4f}, p = {w['kpss_p']:.4f} (lags={w['kpss_lags']}) → {kpss_o}",
        f"{tab}• Wniosek:   szereg {w['werdykt']}. {w['omowienie']}",
    ]


def _fmt_autokorelacja(w: dict[str, Any], dla_reszt: bool = False, tab: str = "   ") -> list[str]:
    if "blad" in w:
        return [f"{tab}• {w['blad']}"]
    acf_d: dict[int, float] = w["acf"]
    pacf_d: dict[int, float] = w["pacf"]
    lagi = lambda d: ", ".join(f"lag {k}: {v:+.3f}" for k, v in list(d.items())[:6])
    jest = bool(w["jest_autokorelacja"])
    status = "istotna autokorelacja (p < 0.05)" if jest else "brak istotnej autokorelacji (p >= 0.05)"
    if dla_reszt:
        wniosek = (
            "W resztach pozostała istotna autokorelacja — model nie wychwycił całej struktury danych."
            if jest else "Reszty nie wykazują istotnej autokorelacji (zbliżone do białego szumu — dobre dopasowanie)."
        )
    else:
        wniosek = (
            "Występuje istotna zależność czasowa (dane dobrze nadają się do modeli autoregresyjnych, np. ARIMA/SARIMA)."
            if jest else "Brak wyraźnej autokorelacji — szereg przypomina biały szum, prognozowanie może być trudne."
        )
    return [
        f"{tab}• Autokorelacja (lag 1): ACF(1) = {acf_d[1]:+.4f}, PACF(1) = {pacf_d[1]:+.4f} (próg ±{w['prog_istotnosci']:.3f})",
        f"{tab}• ACF (pierwsze opóźnienia):  {lagi(acf_d)}",
        f"{tab}• PACF (pierwsze opóźnienia): {lagi(pacf_d)}",
        f"{tab}• Istotne opóźnienia: ACF={w['istotne_acf'] or 'brak'}, PACF={w['istotne_pacf'] or 'brak'}",
        f"{tab}• Test Ljunga-Boxa (lag={w['max_lag']}): statystyka = {w['lb_stat']:.4f}, p = {w['lb_p']:.4f} → {status}",
        f"{tab}• Wniosek: {wniosek}",
    ]


def _fmt_trend(w: dict[str, Any], tab: str = "   ") -> list[str]:
    if "blad" in w:
        return [f"{tab}• {w['blad']}"]
    r2: dict[int, float] = w["r2"]
    return [
        f"{tab}• Kierunek liniowy: {w['kierunek']} (nachylenie: {w['nachylenie']:+.4f} / okres)",
        *(f"{tab}• Trend {_NAZWY_STOPNI[s]:<20} {f'R² = {r2[s]:.4f}' if s in r2 else 'za mało obserwacji'}" for s in (1, 2, 3, 4)),
        f"{tab}• Wniosek: {w['omowienie']}",
    ]


def _fmt_zmiennosc(w: dict[str, Any], tab: str = "   ") -> list[str]:
    if "blad" in w:
        return [f"{tab}• {w['blad']}"]
    cykl = f"{w['sredni_cykl']:.2f} okresów" if w["sredni_cykl"] is not None else "brak wyraźnego cyklu"
    fft = f" (FFT: {w['dominujacy_okres_fft']:.2f})" if w["dominujacy_okres_fft"] is not None else ""
    return [
        f"{tab}• Średnia krocząca (okno={w['okno']}): start = {_fmt(w['ma_pierwsza'])}, koniec = {_fmt(w['ma_ostatnia'])} (min {_fmt(w['ma_min'])}, max {_fmt(w['ma_max'])})",
        f"{tab}• Odchylenie standardowe: całościowe = {_fmt(w['odch_std'])}, śr. kroczące = {_fmt(w['roll_std_srednie'])} (zmienność {w['zmiennosc_trend']})",
        f"{tab}• Średnia cykliczność:    {cykl}{fft}",
        f"{tab}• Wniosek: {w['omowienie']}",
    ]


def _fmt_dodatkowe(w: dict[str, Any], tab: str = "   ") -> list[str]:
    if "blad" in w:
        return [f"{tab}• {w['blad']}"]
    cv_s = f"{w['cv']:.1f}%" if w["cv"] is not None else "nieokreślony (średnia ≈ 0)"
    sk, ku = float(w["skosnosc"]), float(w["kurtoza"])
    o_sk = "symetryczny" if abs(sk) < 0.5 else ("prawostronnie skośny" if sk > 0 else "lewostronnie skośny")
    o_ku = "ciężkie ogony (skrajne wyskoki)" if ku > 1.0 else ("spłaszczony" if ku < -1.0 else "zbliżony do normalnego")
    fs = w["sila_sezonowosci"]
    sez_s = (
        "nieobliczona (za krótki szereg lub brak okresu sezonowego)" if fs is None
        else f"{fs:.3f} ({'silna' if fs >= 0.6 else ('umiarkowana' if fs >= 0.3 else 'słaba / brak')})"
    )
    return [
        f"{tab}• Współczynnik zmienności (CV): {cv_s} | IQR = {_fmt(w['iqr'])}",
        f"{tab}• Skośność: {sk:+.3f} ({o_sk}) | Kurtoza: {ku:+.3f} ({o_ku})",
        f"{tab}• Wartości odstające (IQR): {w['liczba_odstajacych']} ({w['procent_odstajacych']:.1f}%) | Udział zer: {w['procent_zer']:.1f}%",
        f"{tab}• Siła sezonowości (F_s):   {sez_s}",
    ]


def _rekomendacje(n: int, nieujemny: bool, stacj: dict, autokor: dict, trend: dict, dod: dict) -> list[str]:
    modele: list[str] = []
    uwagi: list[str] = []
    sezonowy = isinstance(dod.get("sila_sezonowosci"), float) and dod["sila_sezonowosci"] >= 0.35
    ma_trend = trend.get("sila") in ("silny", "umiarkowany") or stacj.get("werdykt") == "niestacjonarny"
    nieliniowy = trend.get("sila") in ("silny", "umiarkowany") and int(trend.get("najlepszy_stopien") or 1) >= 2

    if nieujemny and float(dod.get("procent_zer") or 0.0) >= 20.0:
        modele.append("CROSTON")
        uwagi.append("duży udział zer (szereg przerywany)")

    if sezonowy:
        modele.extend(["SARIMA", "STLS", "DHR", "PROPHET", "BTST", "THETA"])
        uwagi.append("wyraźna sezonowość")
        if ma_trend:
            uwagi.append("trend / niestacjonarność")
    elif ma_trend:
        if nieliniowy:
            modele.extend(["GAM", "GAMLSS", "ETS", "STS", "ARIMA"])
            uwagi.append("trend nieliniowy / niestacjonarność")
        else:
            modele.extend(["ETS", "ARIMA", "STS", "THETA"])
            uwagi.append("trend / niestacjonarność")

    if not modele:
        modele, uwagi = ["ETS", "THETA", "ARIMA"], ["brak silnego trendu i sezonowości — zalecane proste modele"]

    reg_modele = "SARIMAX, STLS, DHR, PROPHET, XG_BOOST" if sezonowy else "ARDL, ARIMA, SARIMAX, PROPHET, GAM, XG_BOOST"
    linie = [
        f"   • Główne cechy:        {', '.join(uwagi)}.",
        f"   • Sugerowane modele:   {', '.join(list(dict.fromkeys(modele))[:5])}",
        f"   • Z regresorami:       {reg_modele}",
    ]
    if autokor.get("jest_autokorelacja"):
        if n >= 60:
            linie.append("   • Opcja ML (n >= 60):  XG_BOOST, LSTM, GRU, TFT, NNAR")
        elif n >= 30:
            linie.append("   • Opcja ML (n >= 30):  NNAR, XG_BOOST")
    if float(dod.get("procent_odstajacych") or 0.0) >= 5.0:
        linie.append("   • Uwaga na odstające:  w danych występują wartości odstające — warto rozważyć PROPHET, XG_BOOST lub GAMLSS.")
    return linie


def analizuj_szereg(
    df: pd.DataFrame,
    jednostka: str,
    wynik_prognozy: tuple[str, pd.Series] | None = None,
) -> str:
    """Generuje tekstowy raport opisujący szereg historyczny oraz opcjonalnie reszty po prognozie."""
    y = df.iloc[:, 0].astype(float)
    nazwa_czest, okres = _OKRESY_SEZONOWE.get(jednostka.upper(), ("Miesięczna", 12))
    stacj = sprawdz_stacjonarnosc(y)
    autokor = sprawdz_autokorelacje(y, okres=okres)
    trend = analizuj_trend(y)
    zmiennosc = analizuj_zmiennosc_i_cyklicznosc(y, okres=okres)
    dod = analizuj_dodatkowe_mierniki(y, okres=okres)

    linie = [
        f"=== ANALIZA SZEREGU CZASOWEGO: {df.columns[0]} ===", "",
        "1. Podstawowe informacje o danych",
        f"   • Liczba obserwacji:  {len(y)}",
        f"   • Zakres dat:         {df.index[0].date()} – {df.index[-1].date()}",
        f"   • Częstotliwość:      {nazwa_czest} (okres sezonowy s = {okres})",
        f"   • Minimum / Maksimum: {_fmt(y.min())} / {_fmt(y.max())}",
        f"   • Średnia / Mediana:  {_fmt(y.mean())} / {_fmt(y.median())}", "",
        "2. Stacjonarność (ADF i KPSS, α = 0.05)", *_fmt_stacjonarnosc(stacj), "",
        "3. Autokorelacja (ACF, PACF i Test Ljunga-Boxa, α = 0.05)", *_fmt_autokorelacja(autokor), "",
        "4. Dekompozycja trendu (wielomiany stopnia 1–4 i R²)", *_fmt_trend(trend), "",
        "5. Średnia krocząca, odchylenie standardowe i cykliczność", *_fmt_zmiennosc(zmiennosc), "",
        "6. Dodatkowe mierniki (rozkład, sezonowość, odstające)", *_fmt_dodatkowe(dod), "",
        "7. Podsumowanie i podpowiedź wyboru modelu", *_rekomendacje(len(y), bool(y.min() >= 0), stacj, autokor, trend, dod),
    ]

    if wynik_prognozy is not None:
        nazwa_modelu, prognoza = wynik_prognozy
        reszty = (y - prognoza.reindex(df.index)).dropna()
        linie.extend(["", f"8. Analiza po prognozie — reszty modelu {nazwa_modelu}"])
        if reszty.empty:
            linie.append("   • Brak wspólnych obserwacji do wyznaczenia reszt modelu.")
        else:
            linie.extend([
                f"   • Liczba reszt:             {len(reszty)}",
                f"   • Średnia reszt:            {reszty.mean():.4f}",
                f"   • Odchylenie std. reszt:    {float(reszty.std(ddof=1)) if len(reszty) > 1 else 0.0:.4f}",
                f"   • MAE (średni błąd bezwz.): {reszty.abs().mean():.4f}",
                f"   • RMSE (pierwiastek MSE):   {np.sqrt((reszty ** 2).mean()):.4f}",
                "   Stacjonarność reszt (ADF i KPSS):",
                *_fmt_stacjonarnosc(sprawdz_stacjonarnosc(reszty), tab="     "),
                "   Autokorelacja reszt (ACF, PACF i Ljung-Box):",
                *_fmt_autokorelacja(sprawdz_autokorelacje(reszty, okres=okres), dla_reszt=True, tab="     "),
            ])
    else:
        linie.extend(["", "Wskazówka: po wygenerowaniu prognozy kliknij ponownie „Testuj i omów”,", "aby dołączyć analizę reszt dopasowanego modelu."])

    return "\n".join(linie)


def zapisz_analize_txt(raport: str, sciezka: Path) -> Path:
    """Zapisuje tekstowy raport analizy do pliku .txt w kodowaniu UTF-8."""
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    sciezka.write_text(raport, encoding="utf-8")
    return sciezka
