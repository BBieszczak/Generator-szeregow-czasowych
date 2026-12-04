from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

DOSTEPNE_MODELE: tuple[tuple[str, str], ...] = (
    ("1", "ARIMA"), ("2", "ARDL"), ("3", "BTST"), ("4", "CROSTON"), ("5", "DHR"),
    ("6", "ETS"), ("7", "GAM"), ("8", "GAMLSS"), ("9", "GRU"), ("10", "LSTM"),
    ("11", "NNAR"), ("12", "PROPHET"), ("13", "SARIMA"), ("14", "SARIMAX"),
    ("15", "STLS"), ("16", "STS"), ("17", "TFT"), ("18", "THETA"), ("19", "XG_BOOST"),
)

MODELE_MAPA: dict[str, str] = dict(DOSTEPNE_MODELE)
NAZWY_MODELI: tuple[str, ...] = tuple(nazwa for _, nazwa in DOSTEPNE_MODELE)


def normalizuj_nazwe_modelu(wybor: str) -> str:
    """Zamienia numer lub nazwę modelu na kanoniczną wielką nazwę."""
    oczyszczony = wybor.strip().upper()
    return MODELE_MAPA.get(oczyszczony.rstrip("."), oczyszczony)


def uruchom_model(
    nazwa_modelu: str,
    df: pd.DataFrame,
    df_przyszle: pd.DataFrame | None,
    horyzont: int,
) -> pd.Series | None:
    """Leniwie importuje i uruchamia wybrany model prognozowania."""
    wybor = normalizuj_nazwe_modelu(nazwa_modelu)
    match wybor:
        case "ARIMA":
            from modele.ARIMA import prognozuj_arima
            return prognozuj_arima(df, df_przyszle, horyzont)
        case "ARDL":
            from modele.ARDL import prognozuj_ardl
            return prognozuj_ardl(df, df_przyszle, horyzont)
        case "BTST":
            from modele.BTST import prognozuj_btst
            return prognozuj_btst(df, df_przyszle, horyzont)
        case "CROSTON":
            from modele.CROSTON import prognozuj_croston
            return prognozuj_croston(df, df_przyszle, horyzont)
        case "DHR":
            from modele.DHR import prognozuj_dhr
            return prognozuj_dhr(df, df_przyszle, horyzont)
        case "ETS":
            from modele.ETS import prognozuj_ets
            return prognozuj_ets(df, df_przyszle, horyzont)
        case "GAM":
            from modele.GAM import prognozuj_gam
            return prognozuj_gam(df, df_przyszle, horyzont)
        case "GAMLSS":
            from modele.GAMLSS import prognozuj_gamlss
            return prognozuj_gamlss(df, df_przyszle, horyzont)
        case "GRU":
            from modele.GRU import prognozuj_gru
            return prognozuj_gru(df, df_przyszle, horyzont)
        case "LSTM":
            from modele.LSTM import prognozuj_lstm
            return prognozuj_lstm(df, df_przyszle, horyzont)
        case "NNAR":
            from modele.NNAR import prognozuj_nnar
            return prognozuj_nnar(df, df_przyszle, horyzont)
        case "PROPHET":
            from modele.PROPHET import prognozuj_prophet
            return prognozuj_prophet(df, df_przyszle, horyzont)
        case "SARIMA":
            from modele.SARIMA import prognozuj_sarima
            return prognozuj_sarima(df, df_przyszle, horyzont)
        case "SARIMAX":
            from modele.SARIMAX import prognozuj_sarimax
            return prognozuj_sarimax(df, df_przyszle, horyzont)
        case "STLS":
            from modele.STLS import prognozuj_stls
            return prognozuj_stls(df, df_przyszle, horyzont)
        case "STS":
            from modele.STS import prognozuj_sts
            return prognozuj_sts(df, df_przyszle, horyzont)
        case "TFT":
            from modele.TFT import prognozuj_tft
            return prognozuj_tft(df, df_przyszle, horyzont)
        case "THETA":
            from modele.THETA import prognozuj_theta
            return prognozuj_theta(df, df_przyszle, horyzont)
        case "XG_BOOST":
            from modele.XG_Boost import prognozuj_xgboost
            return prognozuj_xgboost(df, df_przyszle, horyzont)
        case _:
            raise ValueError(f"Nie rozpoznano modelu '{nazwa_modelu}'.")
