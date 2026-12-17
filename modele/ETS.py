import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from modele._wspolne import okres_z_indeksu


def prognozuj_ets(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    print("\n--- Trenowanie modelu ETS (Holt-Winters) ---")
    y = df.iloc[:, 0]
    okres = okres_z_indeksu(df)

    if okres > 1:
        model = ExponentialSmoothing(y, trend="add", seasonal="add", seasonal_periods=okres)
    else:
        model = ExponentialSmoothing(y, trend="add")

    dopasowany_model = model.fit()
    return pd.concat([dopasowany_model.fittedvalues, dopasowany_model.forecast(steps=horyzont)])
