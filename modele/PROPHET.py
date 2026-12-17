import logging
import pandas as pd
from prophet import Prophet

logging.getLogger("cmdstanpy").setLevel(logging.WARNING)


def prognozuj_prophet(df: pd.DataFrame, df_przyszle: pd.DataFrame | None, horyzont: int) -> pd.Series:
    print("\n--- Trenowanie modelu Prophet ---")

    df_p = pd.DataFrame({"ds": df.index, "y": df.iloc[:, 0].values})
    has_exog = df.shape[1] > 1
    m = Prophet(interval_width=0.95)

    if has_exog:
        for col in df.columns[1:]:
            df_p[col] = df[col].values
            m.add_regressor(col)

    m.fit(df_p)
    future = m.make_future_dataframe(periods=horyzont, freq=df.index.freq)

    if has_exog and df_przyszle is not None:
        for col in df.columns[1:]:
            future[col] = list(df[col].values) + list(df_przyszle[col].values)

    forecast = m.predict(future)
    przyszle_daty = pd.date_range(start=df.index[-1], periods=horyzont + 1, freq=df.index.freq)[1:]
    pelna = pd.Series(forecast["yhat"].values, index=df.index.append(przyszle_daty))
    pelna.attrs["przedzial_ufnosci"] = (
        pd.Series(forecast["yhat_lower"].values[-horyzont:], index=przyszle_daty, name="Dolna granica (95%)"),
        pd.Series(forecast["yhat_upper"].values[-horyzont:], index=przyszle_daty, name="Górna granica (95%)"),
    )
    return pelna
