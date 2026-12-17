import pandas as pd
from statsmodels.tsa.statespace.structural import UnobservedComponents

from modele._wspolne import zloz_prognoze_statsmodels


def prognozuj_sts(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    y = df.iloc[:, 0]
    exog_hist = df.iloc[:, 1:] if df.shape[1] > 1 else None

    print("\n--- Trenowanie modelu STS ---")
    dopasowany_model = UnobservedComponents(endog=y, level="local linear trend", exog=exog_hist).fit(disp=False)
    return zloz_prognoze_statsmodels(dopasowany_model, df, horyzont, exog_fut=df_przyszle)
