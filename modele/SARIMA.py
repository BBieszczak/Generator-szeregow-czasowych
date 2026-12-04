import pandas as pd

from modele.SARIMAX import prognozuj_sarimax


def prognozuj_sarima(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    return prognozuj_sarimax(df, df_przyszle, horyzont, naglowek="SARIMA")
