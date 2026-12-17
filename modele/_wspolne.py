from __future__ import annotations

from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    import pandas as pd


def _przyszle_daty(df: pd.DataFrame, horyzont: int) -> pd.DatetimeIndex:
    import pandas as pd

    return pd.date_range(start=df.index[-1], periods=horyzont + 1, freq=df.index.freq)[1:]


def okres_z_indeksu(df: pd.DataFrame) -> int:
    """Wyznacza okres sezonowy z częstotliwości indeksu (MS→12, QS→4, YS→1)."""
    freq = (getattr(df.index, "freqstr", None) or "").upper()
    if freq.startswith("M"):
        okres = 12
    elif freq.startswith("Q"):
        okres = 4
    elif freq.startswith(("Y", "A")):
        okres = 1
    else:
        okres = 12 if len(df) >= 24 else (4 if len(df) >= 8 else 1)
    return okres if len(df) >= 2 * okres else 1


def zloz_prognoze_statsmodels(dopasowany_model, df: pd.DataFrame, horyzont: int, exog_fut=None) -> pd.Series:
    """Łączy predykcję historyczną, prognozę przyszłą i natywny 95% przedział predykcji statsmodels."""
    import pandas as pd

    prog_hist = dopasowany_model.predict(start=df.index[0], end=df.index[-1])
    wynik_fut = dopasowany_model.get_forecast(steps=horyzont, exog=exog_fut)
    pelna = pd.concat([prog_hist, wynik_fut.predicted_mean])
    ci = wynik_fut.conf_int(alpha=0.05)
    idx = wynik_fut.predicted_mean.index
    pelna.attrs["przedzial_ufnosci"] = (
        pd.Series(ci.iloc[:, 0].to_numpy(dtype=float), index=idx, name="Dolna granica (95%)"),
        pd.Series(ci.iloc[:, 1].to_numpy(dtype=float), index=idx, name="Górna granica (95%)"),
    )
    return pelna


def trenuj_i_prognozuj_torch(
    df: pd.DataFrame,
    df_przyszle: pd.DataFrame | None,
    horyzont: int,
    model_cls: type,
    naglowek: str,
    epoki: int,
    lr: float,
) -> pd.Series:
    """Wspólny trening i prognoza dla modeli PyTorch (LSTM, GRU, TFT)."""
    import numpy as np
    import pandas as pd
    import torch
    import torch.nn as nn

    print(f"\n--- {naglowek} ---")
    torch.manual_seed(42)

    y_raw = df.iloc[:, 0].to_numpy(dtype=float)
    n = len(y_raw)
    mean_y = y_raw.mean()
    std_y = y_raw.std() if y_raw.std() > 0 else 1.0
    y_norm = (y_raw - mean_y) / std_y

    has_exog = df.shape[1] > 1 and df_przyszle is not None
    if has_exog:
        exog_raw = df.iloc[:, 1:].to_numpy(dtype=float)
        mean_exog = exog_raw.mean(axis=0)
        std_exog = np.where(exog_raw.std(axis=0) > 0, exog_raw.std(axis=0), 1.0)
        exog_fut_norm = (df_przyszle.to_numpy(dtype=float) - mean_exog) / std_exog
        features = np.column_stack([y_norm, (exog_raw - mean_exog) / std_exog])
    else:
        exog_fut_norm = None
        features = y_norm.reshape(-1, 1)

    okres = okres_z_indeksu(df)
    window = max(1, min(okres if okres > 1 else 3, n // 3))
    X_t = torch.tensor(np.array([features[i : i + window] for i in range(n - window)]), dtype=torch.float32)
    Y_t = torch.tensor(np.array([y_norm[i + window] for i in range(n - window)]), dtype=torch.float32).unsqueeze(-1)

    model = model_cls(features.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.MSELoss()
    for _ in range(epoki):
        loss = loss_fn(model(X_t), Y_t)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        in_sample = model(X_t).squeeze(-1).numpy() * std_y + mean_y
    pred_hist = np.concatenate([y_raw[:window], in_sample])

    curr_features = [features[i] for i in range(n)]
    fut_preds = []
    for h in range(horyzont):
        inp = torch.tensor(np.array(curr_features[-window:]), dtype=torch.float32).unsqueeze(0)
        with torch.no_grad():
            next_y_norm = model(inp).item()
        fut_preds.append(next_y_norm * std_y + mean_y)
        next_feat = np.concatenate([[next_y_norm], exog_fut_norm[h]]) if has_exog else np.array([next_y_norm])
        curr_features.append(next_feat)

    return pd.concat([pd.Series(pred_hist, index=df.index), pd.Series(fut_preds, index=_przyszle_daty(df, horyzont))])


def prognozuj_z_opoznieniami(
    df: pd.DataFrame,
    df_przyszle: pd.DataFrame | None,
    horyzont: int,
    model,
    naglowek: str,
) -> pd.Series:
    """Wspólny schemat opóźnień (lags) i prognozy krokowej dla NNAR i XGBoost."""
    import numpy as np
    import pandas as pd

    print(f"\n--- {naglowek} ---")
    y = df.iloc[:, 0].to_numpy(dtype=float)
    n = len(y)
    has_exog = df.shape[1] > 1 and df_przyszle is not None
    exog = df.iloc[:, 1:].to_numpy(dtype=float) if has_exog else None
    exog_fut = df_przyszle.to_numpy(dtype=float) if has_exog else None

    okres = okres_z_indeksu(df)
    p = max(1, min(okres if okres > 1 else 3, n // 3))
    X = np.array([list(y[i - p : i]) + (list(exog[i]) if has_exog else []) for i in range(p, n)])
    Y = y[p:]
    model.fit(X, Y)

    prog_hist = np.concatenate([y[:p], model.predict(X)])
    curr_y = list(y[-p:])
    prog_fut = []
    for h in range(horyzont):
        row = list(curr_y[-p:]) + (list(exog_fut[h]) if (has_exog and exog_fut is not None) else [])
        pred = float(model.predict(np.array([row]))[0])
        prog_fut.append(pred)
        curr_y.append(pred)

    return pd.concat([pd.Series(prog_hist, index=df.index), pd.Series(prog_fut, index=_przyszle_daty(df, horyzont))])


def prognozuj_pygam(
    df: pd.DataFrame,
    df_przyszle: pd.DataFrame | None,
    horyzont: int,
    buduj_model: Callable,
    naglowek: str,
) -> pd.Series:
    """Wspólna obsługa modeli PyGAM (GAM i GAMLSS)."""
    import numpy as np
    import pandas as pd
    from pygam import s

    print(f"\n--- {naglowek} ---")
    y = df.iloc[:, 0].to_numpy(dtype=float)
    n = len(y)
    t_hist = np.arange(n).reshape(-1, 1)

    if df.shape[1] > 1 and df_przyszle is not None:
        X_hist = np.column_stack([t_hist, df.iloc[:, 1:].to_numpy(dtype=float)])
        X_fut = np.column_stack([np.arange(n, n + horyzont).reshape(-1, 1), df_przyszle.to_numpy(dtype=float)])
        X_all = np.vstack([X_hist, X_fut])
        formula = s(0)
        for col_idx in range(1, X_hist.shape[1]):
            formula += s(col_idx)
    else:
        X_hist = t_hist
        X_all = np.arange(n + horyzont).reshape(-1, 1)
        formula = s(0)

    gam = buduj_model(formula).fit(X_hist, y)
    pelen_indeks = df.index.append(_przyszle_daty(df, horyzont))
    return pd.Series(gam.predict(X_all), index=pelen_indeks)
