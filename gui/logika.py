from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.utils import get_column_letter

from modele import DOSTEPNE_MODELE, NAZWY_MODELI, normalizuj_nazwe_modelu, uruchom_model
from pliki_operacje import wyjatki
from pliki_operacje.wczytanie_xlsx import parsuj_kolumne_dat

CZESTOTLIWOSCI: tuple[tuple[str, str], ...] = (
    ("M", "M — Miesięczna"),
    ("K", "K — Kwartalna"),
    ("R", "R — Roczna"),
)

_MAPA_CZESTOTLIWOSCI_PANDAS: dict[str, str] = {
    "M": "MS",
    "K": "QS",
    "R": "YS",
}


@dataclass(slots=True)
class WynikPrognozy:
    """Przechowuje dane wejściowe, wynik prognozy oraz ścieżki zapisanych plików."""

    df: pd.DataFrame
    prognoza: pd.Series
    przedzial_ufnosci: tuple[pd.Series, pd.Series]
    nazwa_modelu: str
    horyzont: int
    sciezka_xlsx: Path
    sciezka_png: Path


def etykiety_modeli() -> list[str]:
    """Zwraca listę modeli w formacie przyjaznym dla listy rozwijanej."""
    return [f"{numer}. {nazwa}" for numer, nazwa in DOSTEPNE_MODELE]


def etykiety_czestotliwosci() -> list[str]:
    """Zwraca listę częstotliwości w formacie wyświetlanym w GUI."""
    return [etykieta for _, etykieta in CZESTOTLIWOSCI]


def lista_plikow_xlsx(folder: Path | None = None) -> list[str]:
    """Zwraca posortowaną listę nazw plików .xlsx z folderu wejściowego."""
    katalog = wyjatki.FOLDER_Z_PLIKAMI if folder is None else folder
    if not katalog.is_dir():
        return []
    return sorted(
        sciezka.name
        for sciezka in katalog.iterdir()
        if sciezka.is_file() and sciezka.suffix.lower() == ".xlsx" and not sciezka.name.startswith("~$")
    )


def rozwiaz_sciezke_pliku(wybor: str, folder: Path | None = None) -> Path:
    """Zamienia nazwę pliku lub pełną ścieżkę na zweryfikowany obiekt Path."""
    oczyszczony = wybor.strip()
    if not oczyszczony:
        raise ValueError("Wybierz plik .xlsx z listy lub wskaż go przyciskiem 'Przeglądaj...'.")

    katalog = wyjatki.FOLDER_Z_PLIKAMI if folder is None else folder
    kandydat = Path(oczyszczony)
    sciezka = kandydat if (kandydat.is_absolute() or len(kandydat.parts) > 1) else katalog / kandydat

    if sciezka.suffix.lower() != ".xlsx":
        raise ValueError("Plik musi mieć rozszerzenie .xlsx.")

    if not sciezka.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku: {sciezka}")

    return sciezka


def wczytaj_naglowki_kolumn(sciezka: Path) -> list[tuple[str, str]]:
    """Odczytuje litery i nazwy kolumn z pierwszego wiersza pierwszego arkusza."""
    wb = openpyxl.load_workbook(sciezka, read_only=True, data_only=True)
    try:
        arkusz = wb.active
        pierwszy_wiersz = list(next(arkusz.iter_rows(min_row=1, max_row=1, values_only=True), ()))
    finally:
        wb.close()

    while pierwszy_wiersz and (pierwszy_wiersz[-1] is None or not str(pierwszy_wiersz[-1]).strip()):
        pierwszy_wiersz.pop()

    wynik: list[tuple[str, str]] = []
    for indeks, wartosc in enumerate(pierwszy_wiersz, start=1):
        litera = get_column_letter(indeks)
        etykieta = str(wartosc).strip() if wartosc is not None else ""
        wynik.append((litera, etykieta or f"Kolumna {litera}"))
    return wynik


def formatuj_opcje_kolumny(litera: str, nazwa: str) -> str:
    """Tworzy czytelną etykietę kolumny do listy rozwijanej."""
    return f"{litera} — {nazwa}"


def _prefiks_opcji(wartosc: str) -> str:
    return wartosc.strip().split("—", 1)[0].split("-", 1)[0].strip().upper()


def wyodrebnij_litere_kolumny(wartosc: str) -> str:
    """Wyciąga i waliduje literę kolumny z etykiety (np. 'A — Data' -> 'A')."""
    czesc = _prefiks_opcji(wartosc)
    wyjatki.wartosc_kolumny(czesc)
    return czesc


def wyodrebnij_kod_czestotliwosci(wartosc: str) -> str:
    """Wyciąga jednoliterowy kod częstotliwości ('M', 'K' lub 'R')."""
    kod = _prefiks_opcji(wartosc)
    if kod not in _MAPA_CZESTOTLIWOSCI_PANDAS:
        raise ValueError("Wybierz częstotliwość: M (miesiące), K (kwartały) lub R (roki).")
    return kod


def wyodrebnij_nazwe_modelu(wartosc: str) -> str:
    """Zamienia wpis z listy lub numer/nazwę na kanoniczną nazwę modelu."""
    oczyszczony = wartosc.strip().upper()
    if not oczyszczony:
        raise ValueError("Wybierz model prognozowania.")

    if "." in oczyszczony:
        prefiks = oczyszczony.split(".", 1)[0].strip()
        kandydat = prefiks if prefiks.isdigit() else oczyszczony
    else:
        kandydat = oczyszczony

    nazwa = normalizuj_nazwe_modelu(kandydat)
    if nazwa not in NAZWY_MODELI:
        raise ValueError(f"Nie rozpoznano modelu '{wartosc}'. Wybierz model z listy.")
    return nazwa


def waliduj_wybor_kolumn(czas: str, y: str, regresory: list[str]) -> tuple[str, str, list[str]]:
    """Sprawdza poprawność i rozłączność wybranych kolumn."""
    kod_czasu = wyodrebnij_litere_kolumny(czas)
    kod_y = wyodrebnij_litere_kolumny(y)
    if kod_czasu == kod_y:
        raise ValueError("Kolumna z czasem i kolumna z wartościami Y muszą być różne.")

    kody_regresorow: list[str] = []
    widziane = {kod_czasu, kod_y}
    for reg in regresory:
        kod_reg = wyodrebnij_litere_kolumny(reg)
        if kod_reg in widziane:
            raise ValueError(
                f"Kolumna '{kod_reg}' została wybrana więcej niż raz (czas, Y i regresory muszą się różnić)."
            )
        widziane.add(kod_reg)
        kody_regresorow.append(kod_reg)

    return kod_czasu, kod_y, kody_regresorow


def waliduj_horyzont(wartosc: str | int) -> int:
    """Waliduje liczbę okresów prognozy."""
    try:
        horyzont = int(str(wartosc).strip())
    except ValueError as exc:
        raise ValueError("Horyzont prognozy musi być liczbą całkowitą.") from exc
    if horyzont < 1:
        raise ValueError("Horyzont prognozy musi wynosić co najmniej 1.")
    return horyzont


@lru_cache(maxsize=32)
def _ostatnia_data_z_pliku(sciezka_str: str, mtime_ns: int, kod_czasu: str) -> pd.Timestamp:
    df_czas = pd.read_excel(sciezka_str, usecols=kod_czasu, engine="openpyxl")
    if df_czas.empty:
        raise ValueError("Wybrana kolumna z czasem nie zawiera żadnych wierszy.")
    daty = parsuj_kolumne_dat(df_czas.iloc[:, 0]).dropna().sort_values()
    if daty.empty:
        raise ValueError("Nie udało się odczytać poprawnych dat z wybranej kolumny.")
    return daty.iloc[-1]


def oblicz_przyszle_daty(
    sciezka: Path,
    kolumna_czasu: str,
    jednostka: str,
    horyzont: int,
) -> pd.DatetimeIndex:
    """Wylicza daty przyszłych okresów na podstawie ostatniej daty w pliku."""
    kod_czasu = wyodrebnij_litere_kolumny(kolumna_czasu)
    kod_jedn = wyodrebnij_kod_czestotliwosci(jednostka)
    horyzont_int = waliduj_horyzont(horyzont)

    sciezka_abs = sciezka.resolve()
    ostatnia_data = _ostatnia_data_z_pliku(str(sciezka_abs), sciezka_abs.stat().st_mtime_ns, kod_czasu)
    freq_kod = _MAPA_CZESTOTLIWOSCI_PANDAS[kod_jedn]
    return pd.date_range(start=ostatnia_data, periods=horyzont_int + 1, freq=freq_kod)[1:]


def zbuduj_df_przyszle(
    daty: pd.DatetimeIndex,
    nazwy_regresorow: list[str],
    wartosci_wierszami: list[list[str]],
) -> pd.DataFrame | None:
    """Waliduje wpisane w GUI wartości regresorów i buduje DataFrame przyszłości."""
    if not nazwy_regresorow:
        return None

    if len(wartosci_wierszami) != len(daty):
        raise ValueError("Liczba wierszy regresorów nie zgadza się z wybranym horyzontem prognozy.")

    dane: dict[str, list[float]] = {reg: [] for reg in nazwy_regresorow}
    for data, wiersz in zip(daty, wartosci_wierszami):
        if len(wiersz) != len(nazwy_regresorow):
            raise ValueError(f"Brakuje kolumn regresorów dla okresu {data.date()}.")
        for nazwa_reg, surowa in zip(nazwy_regresorow, wiersz):
            oczyszczona = str(surowa).strip().replace(" ", "").replace("\xa0", "").replace(",", ".")
            if not oczyszczona:
                raise ValueError(f"Podaj wartość dla regresora '{nazwa_reg}' w okresie {data.date()}.")
            try:
                dane[nazwa_reg].append(float(oczyszczona))
            except ValueError as exc:
                raise ValueError(
                    f"Nieprawidłowa wartość liczbowa '{surowa}' dla '{nazwa_reg}' ({data.date()})."
                ) from exc

    df_przyszle = pd.DataFrame(dane, index=daty)
    df_przyszle.index.name = "Data"
    return df_przyszle


def zbuduj_tabele_podgladu(
    df: pd.DataFrame,
    prognoza: pd.Series,
    przedzial_ufnosci: tuple[pd.Series, pd.Series],
) -> pd.DataFrame:
    """Łączy historię, predykcję i przedział ufności do wyświetlenia w tabeli GUI."""
    from pliki_operacje.zapis_xlsx import zbuduj_tabele_wynikow

    return zbuduj_tabele_wynikow(df, prognoza, przedzial_ufnosci)


def _wczytaj_szereg(
    sciezka: Path,
    kod_czasu: str,
    kod_y: str,
    kody_reg: list[str],
    kod_jedn: str,
) -> pd.DataFrame:
    """Wczytuje szereg historyczny z Excela i weryfikuje kompletność danych."""
    from pliki_operacje.wczytanie_xlsx import buduj_szereg_historyczny

    df = buduj_szereg_historyczny(sciezka, kod_czasu, kod_y, kody_reg, kod_jedn)
    if df.empty:
        raise ValueError("Wczytana tabela nie zawiera żadnych danych.")
    if df.isna().any().any():
        raise ValueError(
            "W danych pojawiły się puste wartości po dopasowaniu częstotliwości. "
            "Sprawdź, czy daty są kolejnymi początkami okresów bez przerw i bez pustych komórek."
        )
    return df


def wykonaj_analize(
    sciezka: Path,
    czas: str,
    y: str,
    jednostka: str,
    ostatni_wynik: WynikPrognozy | None = None,
) -> str:
    """Wczytuje szereg historyczny i generuje raport analizy (przed lub po prognozie)."""
    from pliki_operacje.analiza_szeregu import analizuj_szereg

    kod_czasu, kod_y, _ = waliduj_wybor_kolumn(czas, y, [])
    kod_jedn = wyodrebnij_kod_czestotliwosci(jednostka)
    df = _wczytaj_szereg(sciezka, kod_czasu, kod_y, [], kod_jedn)

    wynik_prognozy: tuple[str, pd.Series] | None = None
    if (
        ostatni_wynik is not None
        and ostatni_wynik.df.columns[0] == df.columns[0]
        and ostatni_wynik.df.index.equals(df.index)
    ):
        wynik_prognozy = (ostatni_wynik.nazwa_modelu, ostatni_wynik.prognoza)

    return analizuj_szereg(df, kod_jedn, wynik_prognozy=wynik_prognozy)


def wykonaj_prognoze(
    sciezka: Path,
    czas: str,
    y: str,
    regresory: list[str],
    jednostka: str,
    horyzont: int,
    nazwa_modelu: str,
    wartosci_regresorow: list[list[str]] | None = None,
    generuj_wykres: bool = True,
) -> WynikPrognozy:
    """Wczytuje dane, uruchamia model i zapisuje pliki wynikowe."""
    from pliki_operacje import generowanie_wykresu, zapis_xlsx
    from pliki_operacje.przedzial_ufnosci import oblicz_przedzial_ufnosci

    kod_czasu, kod_y, kody_reg = waliduj_wybor_kolumn(czas, y, regresory)
    kod_jedn = wyodrebnij_kod_czestotliwosci(jednostka)
    horyzont_int = waliduj_horyzont(horyzont)
    model_kanoniczny = wyodrebnij_nazwe_modelu(nazwa_modelu)

    df = _wczytaj_szereg(sciezka, kod_czasu, kod_y, kody_reg, kod_jedn)

    df_przyszle: pd.DataFrame | None = None
    if kody_reg:
        nazwy_reg = list(df.columns[1:])
        freq_kod = _MAPA_CZESTOTLIWOSCI_PANDAS[kod_jedn]
        przyszle_daty = pd.date_range(start=df.index[-1], periods=horyzont_int + 1, freq=freq_kod)[1:]
        df_przyszle = zbuduj_df_przyszle(przyszle_daty, nazwy_reg, wartosci_regresorow or [])
        df_przyszle.index.name = df.index.name

    prognoza = uruchom_model(model_kanoniczny, df, df_przyszle, horyzont_int)
    if prognoza is None:
        raise RuntimeError(f"Model {model_kanoniczny} nie zwrócił prognozy.")

    przedzial = oblicz_przedzial_ufnosci(df, prognoza, horyzont_int)
    zapis_xlsx.zapisz_prognoze(df, prognoza, model_kanoniczny, horyzont_int, przedzial_ufnosci=przedzial)
    if generuj_wykres:
        generowanie_wykresu.zapisz_wykres(df, prognoza, model_kanoniczny, horyzont_int, przedzial_ufnosci=przedzial)

    sciezka_xlsx = zapis_xlsx.FOLDER_ZAPISU / f"{model_kanoniczny}_{horyzont_int}.xlsx"
    sciezka_png = generowanie_wykresu.FOLDER_ZAPISU / f"{model_kanoniczny}_{horyzont_int}.png"
    return WynikPrognozy(
        df=df,
        prognoza=prognoza,
        przedzial_ufnosci=przedzial,
        nazwa_modelu=model_kanoniczny,
        horyzont=horyzont_int,
        sciezka_xlsx=sciezka_xlsx,
        sciezka_png=sciezka_png,
    )
