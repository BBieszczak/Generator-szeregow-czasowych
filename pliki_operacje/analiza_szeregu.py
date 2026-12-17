from __future__ import annotations

import numpy as np
import pandas as pd

_OKRESY_SEZONOWE: dict[str, tuple[str, int]] = {
    "M": ("Miesięczna", 12),
    "K": ("Kwartalna", 4),
    "R": ("Roczna", 1),
}


def okres_sezonowy(jednostka: str) -> int:
    """Zwraca domyślny okres sezonowy dla częstotliwości M/K/R."""
    return _OKRESY_SEZONOWE.get(jednostka.upper(), ("Miesięczna", 12))[1]


def analizuj_szereg(
    df: pd.DataFrame,
    jednostka: str,
    wynik_prognozy: tuple[str, pd.Series] | None = None,
) -> str:
    """Generuje tekstowy raport opisujący szereg historyczny oraz opcjonalnie reszty po prognozie."""
    y = df.iloc[:, 0].astype(float)
    nazwa_y = str(df.columns[0])
    nazwa_czest, okres = _OKRESY_SEZONOWE.get(jednostka.upper(), ("Miesięczna", 12))

    linie = [
        f"=== ANALIZA SZEREGU CZASOWEGO: {nazwa_y} ===",
        "",
        "1. Podstawowe informacje o danych",
        f"   • Liczba obserwacji: {len(y)}",
        f"   • Zakres dat:        {df.index[0].date()} – {df.index[-1].date()}",
        f"   • Częstotliwość:     {nazwa_czest} (okres sezonowy s = {okres})",
        f"   • Minimum / Maksimum: {y.min():,.2f} / {y.max():,.2f}".replace(",", " "),
        f"   • Średnia / Mediana:  {y.mean():,.2f} / {y.median():,.2f}".replace(",", " "),
    ]

    if wynik_prognozy is not None:
        nazwa_modelu, prognoza = wynik_prognozy
        reszty = (y - prognoza.reindex(df.index)).dropna()
        linie.extend(["", f"2. Analiza po prognozie — reszty modelu {nazwa_modelu}"])
        if reszty.empty:
            linie.append("   • Brak wspólnych obserwacji do wyznaczenia reszt modelu.")
        else:
            odch = float(reszty.std(ddof=1)) if len(reszty) > 1 else 0.0
            mae = float(reszty.abs().mean())
            rmse = float(np.sqrt((reszty ** 2).mean()))
            linie.extend([
                f"   • Liczba reszt:            {len(reszty)}",
                f"   • Średnia reszt:           {reszty.mean():.4f}",
                f"   • Odchylenie std. reszt:   {odch:.4f}",
                f"   • MAE (średni błąd bezwz.): {mae:.4f}",
                f"   • RMSE (pierwiastek MSE):  {rmse:.4f}",
            ])
    else:
        linie.extend([
            "",
            "Wskazówka: po wygenerowaniu prognozy kliknij ponownie „Testuj i omów”,",
            "aby dołączyć analizę reszt dopasowanego modelu.",
        ])

    return "\n".join(linie)
