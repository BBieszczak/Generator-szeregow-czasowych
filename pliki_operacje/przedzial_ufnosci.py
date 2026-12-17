from statistics import NormalDist

import numpy as np
import pandas as pd

try:
    from scipy import stats
except ModuleNotFoundError:
    stats = None


def _kwantyl_t(alfa: float, df_t: int) -> float:
    if stats is not None:
        return float(stats.t.ppf(alfa, df=df_t))
    z = float(NormalDist().inv_cdf(alfa))
    v = max(1, df_t)
    return z + (z**3 + z) / (4 * v) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * v**2)


def _oczysc_reszty(y_hist: np.ndarray, prog_hist: np.ndarray) -> np.ndarray:
    maska = np.isfinite(y_hist) & np.isfinite(prog_hist)
    y_ok, p_ok = y_hist[maska], prog_hist[maska]
    reszty = y_ok - p_ok
    n = len(reszty)
    if n <= 4:
        return reszty

    # Pomiń sztuczne zera z początku okna opóźnień (np. LSTM/GRU/NNAR/XGBoost)
    start = 0
    max_burn = min(4, n // 4)
    while start < max_burn and reszty[start] == 0.0:
        start += 1
    if start > 0 and n - start >= 4:
        return reszty[start:]

    # Pomiń artefakt pierwszego punktu z różnicowania d=1 (prog[0] == 0 w ARIMA/SARIMA)
    if p_ok[0] == 0.0 and y_ok[0] != 0.0:
        med = float(np.median(np.abs(reszty[1:])))
        if med > 0 and abs(reszty[0]) > 3.0 * med:
            return reszty[1:]
    return reszty


def _natywny_przedzial(
    prognoza: pd.Series, horyzont: int, poziom: float, max_margines: float
) -> tuple[np.ndarray, np.ndarray] | None:
    if abs(poziom - 0.95) > 1e-9:
        return None
    natywny = prognoza.attrs.get("przedzial_ufnosci")
    if not (isinstance(natywny, tuple) and len(natywny) == 2):
        return None
    dolna, gorna = natywny
    if len(dolna) != horyzont or len(gorna) != horyzont:
        return None
    d_arr, g_arr = dolna.to_numpy(dtype=float), gorna.to_numpy(dtype=float)
    if not (np.all(np.isfinite(d_arr)) and np.all(np.isfinite(g_arr)) and np.all(d_arr <= g_arr)):
        return None
    # Bezpiecznik: jeśli natywny przedział modelu eksploduje (np. ARIMA bez sezonowości lub STS), użyj stabilnych reszt
    if float(np.max(g_arr - d_arr)) / 2.0 > 1.5 * max_margines:
        return None
    return d_arr, g_arr


def oblicz_przedzial_ufnosci(
    df: pd.DataFrame, prognoza: pd.Series, horyzont: int, poziom: float = 0.95
) -> tuple[pd.Series, pd.Series]:
    """Oblicza dolną i górną granicę przedziału predykcji dla horyzontu przyszłego.

    Dla modeli z natywnym przedziałem (ARIMA, SARIMA/SARIMAX, STS, DHR, Prophet) zwraca
    ich przedział 95% (o ile nie eksploduje); dla pozostałych stosuje oczyszczone reszty
    (RMSE + EWMA) oraz rozkład t-Studenta z korektą skończonej próby sqrt(h + 1/n).
    """
    if horyzont <= 0 or len(prognoza) <= len(df):
        puste = pd.Series(dtype=float)
        return puste, puste

    y_hist = df.iloc[:, 0].to_numpy(dtype=float)
    prog_hist = prognoza.reindex(df.index).to_numpy(dtype=float)
    reszty = _oczysc_reszty(y_hist, prog_hist)
    n_r = len(reszty)

    if n_r > 0:
        rmse_all = float(np.sqrt(np.sum(reszty**2) / max(1, n_r - 1)))
        if n_r >= 12:
            span = max(6, min(24, n_r // 2))
            ewma_var = float(pd.Series(reszty**2).ewm(span=span, adjust=False).mean().iloc[-1])
            se = float(np.sqrt(0.5 * rmse_all**2 + 0.5 * ewma_var))
        else:
            se = rmse_all
    else:
        se = 0.0

    if not np.isfinite(se) or se == 0.0:
        std_y = float(np.nanstd(y_hist))
        se = std_y * 0.05 if np.isfinite(std_y) and std_y > 0 else 1.0

    alfa = 1.0 - (1.0 - poziom) / 2.0
    kryt = _kwantyl_t(alfa, max(1, n_r - 1))
    fut_daty = prognoza.index[-horyzont:]
    prog_fut = prognoza.loc[fut_daty].to_numpy(dtype=float)
    margines = kryt * se * np.sqrt(np.arange(1, horyzont + 1, dtype=float) + 1.0 / max(1, n_r))

    natywny = _natywny_przedzial(prognoza, horyzont, poziom, max_margines=float(margines[-1]))
    d_arr, g_arr = natywny if natywny is not None else (prog_fut - margines, prog_fut + margines)

    # Dla szeregów ściśle nieujemnych dolna granica nie powinna spadać poniżej zera
    if np.isfinite(y_hist).any() and float(np.nanmin(y_hist)) >= 0.0:
        d_arr = np.maximum(d_arr, 0.0)

    etykieta = f"{int(round(poziom * 100))}%"
    return (
        pd.Series(d_arr, index=fut_daty, name=f"Dolna granica ({etykieta})"),
        pd.Series(g_arr, index=fut_daty, name=f"Górna granica ({etykieta})"),
    )
