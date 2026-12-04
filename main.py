from pathlib import Path
import sys

from modele import NAZWY_MODELI, normalizuj_nazwe_modelu, uruchom_model
from pliki_operacje import wybor_kolumn
from pliki_operacje.sciezki import uruchom_w_venv_jesli_dostepne


def main() -> None:
    print("--- Start programu: Generator Szeregów Czasowych ---")

    # 1. Wczytanie i przygotowanie danych
    wyniki = wybor_kolumn()

    # Zabezpieczenie na wypadek, gdyby wybor_kolumn() zwróciło błąd
    if wyniki[0] is None:
        print("\nBłąd podczas wczytywania danych. Zatrzymuję program.")
        return

    df, df_przyszle, horyzont = wyniki

    # 2. Wybór modelu przez użytkownika
    print("\nDostępne modele:")
    print(" 1. ARIMA       6. ETS         11. NNAR       16. STS")
    print(" 2. ARDL        7. GAM         12. PROPHET    17. TFT")
    print(" 3. BTST        8. GAMLSS      13. SARIMA     18. THETA")
    print(" 4. CROSTON     9. GRU         14. SARIMAX    19. XG_BOOST")
    print(" 5. DHR        10. LSTM        15. STLS")

    surowy_wybor = input("\nWpisz nazwę lub numer modelu (np. ARIMA lub 1): ")
    wybor = normalizuj_nazwe_modelu(surowy_wybor)

    prognoza = None
    nazwa_modelu = wybor

    # 3. Leniwy import i uruchomienie wybranego modelu
    if wybor in NAZWY_MODELI:
        prognoza = uruchom_model(wybor, df, df_przyszle, horyzont)
    else:
        print(f"\nBłąd: Nie rozpoznano modelu '{wybor}'. Upewnij się, że nazwa została wpisana poprawnie.")

    # 4. Zapis wyników (Tabela .xlsx oraz Wykres .png)
    if prognoza is not None:
        from pliki_operacje.zapis_xlsx import zapisz_prognoze
        from pliki_operacje.generowanie_wykresu import zapisz_wykres

        zapisz_prognoze(df, prognoza, nazwa_modelu, horyzont)
        zapisz_wykres(df, prognoza, nazwa_modelu, horyzont)
        print(f"\nGenerowanie plików dla modelu {nazwa_modelu} zakończone pomyślnie.")
    else:
        if wybor in NAZWY_MODELI:
            print("\nWystąpił problem z wygenerowaniem prognozy.")
        else:
            print(f"\nModel {wybor} nie wygenerował danych, ponieważ jego logika nie została jeszcze napisana.")

    print("\n--- Zakończono działanie programu ---")


def uruchom_aplikacje(argv: list[str] | None = None) -> None:
    """Uruchamia interfejs graficzny (domyślnie) lub wersję konsolową (--cli)."""
    argumenty = sys.argv[1:] if argv is None else argv
    if "--cli" in argumenty:
        main()
    else:
        from gui import uruchom_gui

        uruchom_gui()


if __name__ == "__main__":
    uruchom_w_venv_jesli_dostepne([str(Path(__file__).resolve()), *sys.argv[1:]])
    uruchom_aplikacje()
