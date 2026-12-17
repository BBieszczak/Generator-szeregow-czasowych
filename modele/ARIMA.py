import pandas as pd
from statsmodels.tsa.arima.model import ARIMA

from modele._wspolne import zloz_prognoze_statsmodels


def prognozuj_arima(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    y = df.iloc[:, 0]
    exog_hist = df.iloc[:, 1:] if df.shape[1] > 1 else None

    print("\n--- Trenowanie modelu ARIMA(1,1,1) ---")
    dopasowany_model = ARIMA(endog=y, exog=exog_hist, order=(1, 1, 1)).fit()
    return zloz_prognoze_statsmodels(dopasowany_model, df, horyzont, exog_fut=df_przyszle)
