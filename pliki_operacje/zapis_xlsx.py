import openpyxl  # noqa: F401 - wymagane dla PyInstaller przy dynamicznym imporcie w pandas
import pandas as pd
from .przedzial_ufnosci import oblicz_przedzial_ufnosci
from .sciezki import katalog_bazowy

FOLDER_ZAPISU = katalog_bazowy() / "szeregi_czasowe"


def zbuduj_tabele_wynikow(
    df: pd.DataFrame,
    prognoza: pd.Series,
    przedzial_ufnosci: tuple[pd.Series, pd.Series] | None = None,
) -> pd.DataFrame:
    """Łączy wartości rzeczywiste, predykcję oraz przedział ufności w jedną tabelę."""
    df_hist = df[[df.columns[0]]].copy()
    df_hist.columns = ["Wartość rzeczywista"]

    df_prog = prognoza.to_frame(name="Predykcja")
    if przedzial_ufnosci is not None:
        dolna, gorna = przedzial_ufnosci
        if not dolna.empty and not gorna.empty:
            df_prog[dolna.name] = dolna
            df_prog[gorna.name] = gorna

    return df_hist.join(df_prog, how="outer")


def zapisz_prognoze(
    df: pd.DataFrame,
    prognoza: pd.Series,
    nazwa_modelu: str,
    horyzont: int,
    przedzial_ufnosci: tuple[pd.Series, pd.Series] | None = None,
) -> None:
    if przedzial_ufnosci is None and horyzont > 0:
        przedzial_ufnosci = oblicz_przedzial_ufnosci(df, prognoza, horyzont)

    wynik = zbuduj_tabele_wynikow(df, prognoza, przedzial_ufnosci)

    sciezka = FOLDER_ZAPISU / f"{nazwa_modelu}_{horyzont}.xlsx"
    FOLDER_ZAPISU.mkdir(parents=True, exist_ok=True)
    wynik.to_excel(sciezka, index_label="Data", engine="openpyxl")

    print(f"\n[Zapis] Pomyślnie utworzono plik z pełną predykcją: {sciezka}")
