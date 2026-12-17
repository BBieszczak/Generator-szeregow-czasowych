import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from modele._wspolne import okres_z_indeksu, zloz_prognoze_statsmodels


def prognozuj_sarimax(
    df: pd.DataFrame,
    df_przyszle: pd.DataFrame | None,
    horyzont: int,
    naglowek: str = "SARIMAX",
) -> pd.Series:
    y = df.iloc[:, 0]
    exog_hist = df.iloc[:, 1:] if df.shape[1] > 1 else None

    print(f"\n--- Trenowanie modelu {naglowek} ---")
    s = okres_z_indeksu(df)
    seasonal_order = (1, 1, 0, s) if s > 1 else (0, 0, 0, 0)

    dopasowany_model = SARIMAX(
        endog=y,
        exog=exog_hist,
        order=(1, 1, 1),
        seasonal_order=seasonal_order,
        enforce_stationarity=False,
        enforce_invertibility=False,
    ).fit(disp=False)
    return zloz_prognoze_statsmodels(dopasowany_model, df, horyzont, exog_fut=df_przyszle)
