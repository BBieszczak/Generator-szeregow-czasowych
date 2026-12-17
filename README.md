# Generator szeregów czasowych

Aplikacja okienkowa tworząca prognozę liczbową (tabelę `.xlsx`, wykres `.png`) oraz pełny raport diagnostyczny szeregu czasowego (`.txt`) na podstawie danych historycznych z pliku Excel.

## Jak przygotować dane w Excelu

Plik `.xlsx` możesz wrzucić do folderu **`pliki_do_wczytania`** obok `GeneratorSzeregowCzasowych.exe` (na start jest tam gotowy plik `dane.xlsx`) albo wybrać go z dowolnego miejsca na dysku przyciskiem **Przeglądaj...**.

Dane umieść w **1. arkuszu** według poniższego układu:

| | A (data) | B (wartość Y) | C (opcjonalny regresor) |
|---|---|---|---|
| **1** | `Data` | `Sprzedaz` | `Cena` |
| **2** | `2023-01-01` | `1200` | `19,99` |
| **3** | `2023-02-01` | `1350,50` | `19,99` |
| **4** | `2023-03-01` | `1410` | `21,50` |

* **1. wiersz:** dowolne nazwy kolumn (nagłówki — program wczyta je automatycznie na listy wyboru).
* **Daty:** kolejne okresy po kolei bez przerw, jako pierwszy dzień okresu (np. `2023-01-01` lub `2023M01` dla miesięcy; `01-01`, `04-01`, `07-01`, `10-01` dla kwartałów; `01-01` dla lat).
* **Wartości:** same liczby bez tekstu i jednostek (bez `zł`, `%`) i bez pustych komórek.

## Jak korzystać z aplikacji (krok po kroku)

1. **Uruchom program:** kliknij dwukrotnie **`GeneratorSzeregowCzasowych.exe`**.
2. **Krok 1 — Wybierz plik Excel:** wybierz plik z listy (domyślnie `dane.xlsx`) lub kliknij **`Przeglądaj...`**, aby wskazać inny plik `.xlsx`.
3. **Krok 2 — Kolumny i parametry:**
   * wskaż **Kolumnę z czasem** (np. `A — mc`) i **Wartości (Y)** (np. `B — Y1`),
   * wybierz **Częstotliwość** (`M` — miesięczna, `K` — kwartalna, `R` — roczna),
   * ustaw **Okresy w przód** wpisując liczbę lub klikając strzałki **`▼` / `▲`**,
   * wybierz **Model prognozy** z listy (np. `1. ARIMA`).
4. **Krok 3 — Dodatkowe kolumny (opcjonalnie):** jeśli chcesz użyć regresorów, zaznacz je na liście i kliknij **`Wprowadź wartości...`** (w wyskakującym oknie wpisz wartości na przyszłe okresy lub użyj **`Wypełnij puste zerem`** i kliknij **`Zapisz`**).
5. **Przeanalizuj dane (opcjonalnie — przed lub po prognozie):**
   * kliknij **`Testuj i omów`**, aby otworzyć zakładkę **Analiza** z opisem szeregu (stacjonarność ADF/KPSS, autokorelacja ACF/PACF/Ljung-Box, dekompozycja trendu st. 1–4 i $R^2$, średnia krocząca, zmienność, cykliczność, siła sezonowości oraz podpowiedź wyboru modelu),
   * po wygenerowaniu prognozy możesz zaznaczyć **`Uwzględnij reszty ostatniej prognozy`** i odświeżyć analizę, aby sprawdzić jakość dopasowania modelu,
   * przycisk **`Eksportuj do .txt`** zapisuje raport w folderze `analizy/`.
6. **Wygeneruj i odbierz wyniki:**
   * kliknij **`Generuj prognozę`** (jeśli wybrano regresory i nie uzupełniono pól, okno do ich wpisania otworzy się automatycznie),
   * po zakończeniu zobaczysz podgląd w zakładkach **Wykres**, **Tabela wyników** (z filtrem samych przyszłych okresów), **Analiza** oraz **Logi**,
   * na dole możesz od razu kliknąć **`Otwórz wykres (.png)`**, **`Otwórz Excel (.xlsx)`** lub **`Folder wyników`** (pliki zapisują się w folderach `wykresy/`, `szeregi_czasowe/` i `analizy/`).

---

## Wymagania i instalacja (PyCharm / terminal)

* **Python:** wersja `3.10` lub nowsza (zalecana `3.13`).
* Umieść plik wejściowy `.xlsx` w folderze `pliki_do_wczytania` (w projekcie znajduje się przykładowy plik `dane.xlsx`) lub wskaż go w GUI przez **Przeglądaj...**.

### Uruchomienie w PyCharmie
1. Pobierz lub sklonuj repozytorium i otwórz folder projektu w PyCharmie.
2. Utwórz lokalne środowisko wirtualne (`.venv`) z posiadanego Pythona (`>= 3.10`): **Settings → Project → Python Interpreter → Add Interpreter → Add Local Interpreter → Virtualenv Environment**.
3. PyCharm zaproponuje instalację zależności z `requirements.txt` (albo uruchom w aktywnym `.venv`):
   ```bash
   pip install -r requirements.txt
   ```
4. Uruchom plik `main.py` (uruchamia GUI; klasyczny tryb konsolowy działa z flagą `python main.py --cli`).

### Uruchomienie testów
```bash
pytest
```

### Budowanie pliku `.exe` (opcjonalnie)
```bash
pip install pyinstaller
pyinstaller --onedir --windowed --collect-all prophet --collect-all cmdstanpy --name GeneratorSzeregowCzasowych main.py
```
Po zbudowaniu w trybie `--onedir` (zalecany dla szybszego uruchamiania) w folderze `dist/GeneratorSzeregowCzasowych/` powstanie plik `.exe`. Przed wysłaniem programu na inne urządzenie umieść obok pliku `.exe` folder `pliki_do_wczytania` z danymi `.xlsx`. Foldery `szeregi_czasowe`, `wykresy` i `analizy` utworzą się automatycznie.

---

## Przebieg programu

### Inicjalizacja i pobranie ustawień (GUI / CLI)
* Uruchomienie `main.py` (z automatycznym przekierowaniem do lokalnego `.venv`, jeśli istnieje) otwiera okno GUI z modułu `gui` (lub tryb konsolowy przy `--cli`)
* Wskazanie przez użytkownika:
  * pliku `.xlsx` oraz kolumn czasu i wartości `Y`
  * opcjonalnych regresorów i ich wartości na przyszłe okresy
  * częstotliwości i liczby okresów prognozy (horyzontu)
  * wybranego modelu prognozowania

### Oczyszczenie i budowa struktury
* Wczytanie wskazanych kolumn z Excela (`pliki_operacje/wczytanie_xlsx.py`)
* Parsowanie dat i ustawienie ich jako indeks tabeli z odpowiednią częstotliwością (`MS` / `QS` / `YS`)
* Normalizacja separatorów dziesiętnych i konwersja na wartości liczbowe

### Wybór algorytmu i uruchomienie modelu
* Wspólny dispatcher `uruchom_model` (`modele/__init__.py`) z leniwym importem uruchamia wybrany model
* LSTM, GRU i TFT korzystają z PyTorch (`modele/_wspolne.py`)
* Do otrzymanego wyniku wyliczany jest przedział ufności (`pliki_operacje/przedzial_ufnosci.py`)

### Zapisanie wyników i wizualizacja
* Zapis tabeli `.xlsx` z datami, wartościami rzeczywistymi, predykcją i przedziałem ufności jako `model_liczba_okresow.xlsx` w folderze `szeregi_czasowe/` (`Uwaga: regresory nie są zapisywane w pliku!`)
* Zapis wykresu `.png` jako `model_liczba_okresow.png` w folderze `wykresy/` oraz wyświetlenie podglądu w oknie GUI
