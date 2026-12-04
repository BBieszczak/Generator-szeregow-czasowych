import pandas as pd
from xgboost import XGBRegressor

from modele._wspolne import prognozuj_z_opoznieniami


def prognozuj_xgboost(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    return prognozuj_z_opoznieniami(
        df,
        df_przyszle,
        horyzont,
        XGBRegressor(n_estimators=50, max_depth=3, random_state=42, verbosity=0),
        "Trenowanie modelu XGBoost",
    )
