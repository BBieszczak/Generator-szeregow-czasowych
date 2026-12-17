import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.deterministic import DeterministicProcess, Fourier

from modele._wspolne import zloz_prognoze_statsmodels


def prognozuj_dhr(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    y = df.iloc[:, 0]
    exog_user_hist = df.iloc[:, 1:] if df.shape[1] > 1 else None

    print("\n--- Trenowanie modelu DHR (Dynamic Harmonic Regression) ---")
    period = 12 if len(df) >= 24 else max(2, min(4, len(df) // 2))
    order = 1 if period <= 4 else 2

    dp = DeterministicProcess(index=df.index, period=period, additional_terms=[Fourier(period=period, order=order)])
    fourier_hist = dp.in_sample()
    fourier_fut = dp.out_of_sample(steps=horyzont)

    if exog_user_hist is not None:
        exog_hist = pd.concat([fourier_hist, exog_user_hist], axis=1)
        exog_fut = pd.concat([fourier_fut, df_przyszle], axis=1)
    else:
        exog_hist, exog_fut = fourier_hist, fourier_fut

    dopasowany_model = ARIMA(endog=y, exog=exog_hist, order=(1, 1, 1)).fit()
    return zloz_prognoze_statsmodels(dopasowany_model, df, horyzont, exog_fut=exog_fut)
