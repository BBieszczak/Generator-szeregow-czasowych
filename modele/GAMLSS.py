import pandas as pd
from pygam import ExpectileGAM

from modele._wspolne import prognozuj_pygam


def prognozuj_gamlss(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    return prognozuj_pygam(
        df,
        df_przyszle,
        horyzont,
        lambda formula: ExpectileGAM(formula, expectile=0.5),
        "Trenowanie modelu GAMLSS (ExpectileGAM)",
    )
