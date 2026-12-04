import pandas as pd
from pygam import LinearGAM

from modele._wspolne import prognozuj_pygam


def prognozuj_gam(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    return prognozuj_pygam(
        df, df_przyszle, horyzont, LinearGAM, "Trenowanie modelu GAM (Generalized Additive Model)"
    )
