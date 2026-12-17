import pandas as pd
from statsmodels.tsa.forecasting.theta import ThetaModel

from modele._wspolne import okres_z_indeksu


def prognozuj_theta(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    print("\n--- Trenowanie modelu Theta ---")
    y = df.iloc[:, 0]
    okres = okres_z_indeksu(df)

    dopasowany = ThetaModel(y, period=okres if okres > 1 else None, deseasonalize=okres > 1).fit()
    alpha = max(0.05, min(0.95, float(dopasowany.params.get("alpha", 0.5))))
    prognoza_hist = y.ewm(alpha=alpha, adjust=False).mean().shift(1).fillna(y.iloc[0])
    prognoza_przyszlosc = dopasowany.forecast(steps=horyzont)

    pelna = pd.concat([prognoza_hist, prognoza_przyszlosc])
    ci = dopasowany.prediction_intervals(steps=horyzont)
    pelna.attrs["przedzial_ufnosci"] = (
        pd.Series(ci["lower"].to_numpy(dtype=float), index=prognoza_przyszlosc.index, name="Dolna granica (95%)"),
        pd.Series(ci["upper"].to_numpy(dtype=float), index=prognoza_przyszlosc.index, name="Górna granica (95%)"),
    )
    return pelna
