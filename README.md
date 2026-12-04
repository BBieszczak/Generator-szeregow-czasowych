# Generator szeregów czasowych

Aplikacja tworzy prognozę liczbową (tabelę `.xlsx` oraz wykres `.png`) na podstawie danych historycznych z pliku Excel.

## Jak przygotować dane w Excelu

Plik `.xlsx` wrzuć do folderu **`pliki_do_wczytania`** obok pliku `GeneratorSzeregowCzasowych.exe` (na start jest tam gotowy plik `dane.xlsx`).

Dane umieść w **1. arkuszu** według poniższego układu:

| | A (data) | B (wartość Y) | C (opcjonalny regresor) |
|---|---|---|---|
| **1** | `Data` | `Sprzedaz` | `Cena` |
| **2** | `2023-01-01` | `1200` | `19,99` |
| **3** | `2023-02-01` | `1350,50` | `19,99` |
| **4** | `2023-03-01` | `1410` | `21,50` |

* **1. wiersz:** dowolne nazwy kolumn (nagłówki).
* **Daty:** kolejne okresy po kolei bez przerw, jako pierwszy dzień okresu (np. `2023-01-01` lub `2023M01` dla miesięcy; `01-01`, `04-01`, `07-01`, `10-01` dla kwartałów; `01-01` dla lat).
* **Wartości:** same liczby bez tekstu i jednostek (bez `zł`, `%`) i bez pustych komórek.

## Jak korzystać z aplikacji (krok po kroku)

1. **Uruchom program:** kliknij dwukrotnie **`GeneratorSzeregowCzasowych.exe`**.
2. **Wpisz dane w oknie programu** (każdą odpowiedź zatwierdź **`Enter`**):
   * **Nazwa pliku:** np. `dane.xlsx`
   * **Kolumna z czasem / wartościami Y:** same litery kolumn z Excela, np. `A` i `B`
   * **Ile regresorów?:** wpisz `0` (lub liczbę dodatkowych kolumn — wtedy podasz też ich litery oraz wartości na przyszłe okresy)
   * **Częstotliwość:** wpisz `M` (miesiące), `K` (kwartały) lub `R` (roki)
   * **Na ile okresów w przód?:** wpisz liczbę całkowitą, np. `6`
   * **Wybór modelu:** wpisz numer lub nazwę z listy na ekranie, np. `1`
3. **Odbierz wyniki:** po zakończeniu otwórz wygenerowany wykres w folderze **`wykresy`** (`.png`) oraz tabelę w folderze **`szeregi_czasowe`** (`.xlsx`).

---

## Wymagania i instalacja (PyCharm / terminal)

* **Python:** wersja `3.10` lub nowsza (zalecana `3.13`).
* Umieść plik wejściowy `.xlsx` w folderze `pliki_do_wczytania` (w projekcie znajduje się przykładowy plik `dane.xlsx`).

### Uruchomienie w PyCharmie
1. Pobierz lub sklonuj repozytorium i otwórz folder projektu w PyCharmie.
2. Utwórz lokalne środowisko wirtualne (`.venv`) z posiadanego Pythona (`>= 3.10`): **Settings → Project → Python Interpreter → Add Interpreter → Add Local Interpreter → Virtualenv Environment**.
3. PyCharm zaproponuje instalację zależności z `requirements.txt` (albo uruchom w terminalu PyCharma):
   ```bash
   pip install -r requirements.txt
   ```
4. Uruchom plik `main.py`.

### Uruchomienie testów
```bash
pytest
```

### Budowanie pliku `.exe` (opcjonalnie)
```bash
pip install pyinstaller
pyinstaller --onedir --name GeneratorSzeregowCzasowych main.py
```
Po zbudowaniu w trybie `--onedir` (zalecany dla szybszego uruchamiania) w folderze `dist/GeneratorSzeregowCzasowych/` powstanie plik `.exe`. Przed wysłaniem programu na inne urządzenie umieść obok pliku `.exe` folder `pliki_do_wczytania` z danymi `.xlsx`. Foldery `szeregi_czasowe` i `wykresy` utworzą się automatycznie.

---

## Przebieg programu

### Inicjalizacja i pobranie ustawień
* Uruchomienie pliku main
* Pobieranie od użytkownika danych:
  * Nazwa pliku
  * Odpowiednie kolumny
  * Występowanie regresorów
  * Ilość okresów prognozy (miesięcy/kwartałów/lat)
  
### Oczyszczenie i budowa struktury
* Łączenie wskazanych danych w jedną tabelę
* Przystosowanie dat pod działanie biblioteki pandas
* Ustawienie daty jako indeks tabeli
* Ustalanie odległości między okresami

### Wybór algorytmu i przekierowanie strumienia
* Wskazanie przez użytkownika jednego z dostępnych modeli
* `match case` uruchamia odpowiednią funkcję (z leniwym importem wybranego modelu)

### Trenowanie modelu i generowanie predykcji
* Przejście do modułu z modelami i uruchomienie odpowiedniego pliku
* Generowanie wyniku za pośrednictwem zewnętrznych bibliotek
* LSTM, GRU i TFT - korzystają z Deep Learningu
* Do otrzymanego wyniku generowany jest przedział ufności 

### Zapisanie wyników do Excela
* Utworzenie pliku `.xlsx` zawierającego daty, wartości rzeczywiste oraz predykcję
* Zapisanie pliku `.xlsx` pod nazwą: `model_liczba_okresow.xlsx` (np. `LSTM_5.xlsx`, `ARIMA_3.xlsx`) w folderze `szeregi_czasowe`
* Uwaga: regresory nie są zapisywane w pliku!

### Generowanie wizualizacji
* Utworzenie pliku `.png` zawierającego wizualizację wykresu rzeczywistego oraz predykcji
* Zapisanie pliku `.png` pod nazwą: `model_liczba_okresow.png` (np. `LSTM_5.png`, `ARIMA_3.png`) w folderze `wykresy`
