import pandas as pd
from sklearn.neural_network import MLPRegressor

from modele._wspolne import prognozuj_z_opoznieniami


def prognozuj_nnar(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    return prognozuj_z_opoznieniami(
        df,
        df_przyszle,
        horyzont,
        MLPRegressor(hidden_layer_sizes=(16,), max_iter=500, random_state=42),
        "Trenowanie modelu NNAR",
    )
