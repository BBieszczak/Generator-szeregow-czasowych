import pandas as pd
from sklearn.compose import TransformedTargetRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from modele._wspolne import prognozuj_z_opoznieniami


def prognozuj_nnar(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    model = TransformedTargetRegressor(
        regressor=make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(16,), max_iter=500, random_state=42)),
        transformer=StandardScaler(),
    )
    return prognozuj_z_opoznieniami(df, df_przyszle, horyzont, model, "Trenowanie modelu NNAR")
