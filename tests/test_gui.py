import sys
import tkinter as tk
import types
from unittest.mock import patch

import pandas as pd
import pytest

from gui.aplikacja import AplikacjaGUI
from gui.logika import (
    WynikPrognozy,
    lista_plikow_xlsx,
    oblicz_przyszle_daty,
    rozwiaz_sciezke_pliku,
    waliduj_horyzont,
    waliduj_wybor_kolumn,
    wczytaj_naglowki_kolumn,
    wykonaj_analize,
    wykonaj_prognoze,
    wyodrebnij_kod_czestotliwosci,
    wyodrebnij_litere_kolumny,
    wyodrebnij_nazwe_modelu,
    zbuduj_df_przyszle,
    zbuduj_tabele_podgladu,
)
from gui.motyw import MaterialButton, MaterialStepper, SegmentedTabs, StatusBadge
from main import uruchom_aplikacje
from modele import normalizuj_nazwe_modelu, uruchom_model
from pliki_operacje.przedzial_ufnosci import oblicz_przedzial_ufnosci


@pytest.fixture(scope="module")
def tk_root():
    root = tk.Tk()
    root.withdraw()
    yield root
    try:
        root.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def przykladowy_excel(tmp_path):
    sciezka = tmp_path / "sprzedaz.xlsx"
    pd.DataFrame(
        {
            "Data": ["2024M01", "2024M02", "2024M03"],
            "Sprzedaz": ["1 000,50", "1 200,00", "1 300,25"],
            "Cena": [10.0, 11.0, 12.0],
        }
    ).to_excel(sciezka, index=False)
    return sciezka


def test_lista_plikow_xlsx_filtruje_tymczasowe(tmp_path):
    (tmp_path / "b.xlsx").touch()
    (tmp_path / "a.xlsx").touch()
    (tmp_path / "~$a.xlsx").touch()
    (tmp_path / "notatki.txt").touch()

    assert lista_plikow_xlsx(tmp_path) == ["a.xlsx", "b.xlsx"]
    assert lista_plikow_xlsx(tmp_path / "brak") == []


def test_rozwiaz_sciezke_pliku(przykladowy_excel):
    assert rozwiaz_sciezke_pliku("sprzedaz.xlsx", przykladowy_excel.parent) == przykladowy_excel
    assert rozwiaz_sciezke_pliku(str(przykladowy_excel)) == przykladowy_excel

    with pytest.raises(ValueError, match="rozszerzenie .xlsx"):
        rozwiaz_sciezke_pliku("dane.csv", przykladowy_excel.parent)

    with pytest.raises(FileNotFoundError):
        rozwiaz_sciezke_pliku("nie_ma.xlsx", przykladowy_excel.parent)


def test_wczytaj_naglowki_kolumn(tmp_path):
    sciezka = tmp_path / "naglowki.xlsx"
    pd.DataFrame({"Data": ["2024M01"], "": [1], "Cena": [5]}).to_excel(sciezka, index=False)

    naglowki = wczytaj_naglowki_kolumn(sciezka)
    assert naglowki[0] == ("A", "Data")
    assert naglowki[2] == ("C", "Cena")


def test_wyodrebnianie_i_walidacja():
    assert wyodrebnij_litere_kolumny("a — Data") == "A"
    assert wyodrebnij_litere_kolumny("bb") == "BB"
    assert wyodrebnij_kod_czestotliwosci("K — Kwartalna") == "K"
    assert wyodrebnij_nazwe_modelu("12. PROPHET") == "PROPHET"
    assert wyodrebnij_nazwe_modelu("2.") == "ARDL"
    assert waliduj_horyzont("6") == 6
    assert waliduj_wybor_kolumn("A — Data", "B — Y", ["C — X"]) == ("A", "B", ["C"])

    with pytest.raises(ValueError):
        waliduj_wybor_kolumn("A", "A", [])

    with pytest.raises(ValueError):
        waliduj_wybor_kolumn("A", "B", ["B"])

    with pytest.raises(ValueError):
        waliduj_horyzont("0")

    with pytest.raises(ValueError):
        wyodrebnij_nazwe_modelu("NIEZNANY")


def test_przedzial_ufnosci_fallback_bez_scipy():
    daty = pd.date_range("2024-01-01", periods=5, freq="MS")
    df = pd.DataFrame({"Y": [10.0, 12.0, 14.0, 16.0, 18.0]}, index=daty)
    daty_pelne = pd.date_range("2024-01-01", periods=7, freq="MS")
    prognoza = pd.Series([10.5, 11.5, 14.2, 15.8, 18.1, 20.0, 22.0], index=daty_pelne)

    with patch("pliki_operacje.przedzial_ufnosci.stats", None):
        dolna, gorna = oblicz_przedzial_ufnosci(df, prognoza, horyzont=2)
        assert len(dolna) == 2
        assert (dolna < gorna).all()


def test_oblicz_przyszle_daty_i_df_przyszle(przykladowy_excel):
    daty = oblicz_przyszle_daty(przykladowy_excel, "A — Data", "M — Miesięczna", 2)
    assert [str(d.date()) for d in daty] == ["2024-04-01", "2024-05-01"]

    assert zbuduj_df_przyszle(daty, [], []) is None

    df_fut = zbuduj_df_przyszle(daty, ["Cena"], [["12,5"], ["13.0"]])
    assert df_fut["Cena"].tolist() == [12.5, 13.0]

    with pytest.raises(ValueError, match="Podaj wartość"):
        zbuduj_df_przyszle(daty, ["Cena"], [[""], ["13.0"]])

    with pytest.raises(ValueError, match="Nieprawidłowa wartość"):
        zbuduj_df_przyszle(daty, ["Cena"], [["abc"], ["13.0"]])


def test_wykonaj_prognoze_z_mockiem(przykladowy_excel, tmp_path):
    pelne_daty = pd.date_range("2024-01-01", periods=5, freq="MS")
    prognoza = pd.Series([1000.0, 1200.0, 1300.0, 1400.0, 1500.0], index=pelne_daty)
    dolna = pd.Series([1350.0, 1420.0], index=pelne_daty[-2:], name="Dolna granica (95%)")
    gorna = pd.Series([1450.0, 1580.0], index=pelne_daty[-2:], name="Górna granica (95%)")

    with (
        patch("gui.logika.uruchom_model", return_value=prognoza) as mock_model,
        patch("pliki_operacje.przedzial_ufnosci.oblicz_przedzial_ufnosci", return_value=(dolna, gorna)),
        patch("pliki_operacje.zapis_xlsx.FOLDER_ZAPISU", tmp_path / "xlsx"),
        patch("pliki_operacje.zapis_xlsx.zapisz_prognoze") as mock_zapis_xlsx,
        patch("pliki_operacje.generowanie_wykresu.FOLDER_ZAPISU", tmp_path / "png"),
        patch("pliki_operacje.generowanie_wykresu.zapisz_wykres") as mock_zapis_png,
    ):
        wynik = wykonaj_prognoze(
            sciezka=przykladowy_excel,
            czas="A — Data",
            y="B — Sprzedaz",
            regresory=["C — Cena"],
            jednostka="M — Miesięczna",
            horyzont=2,
            nazwa_modelu="1. ARIMA",
            wartosci_regresorow=[["12,5"], ["13,0"]],
        )

    assert wynik.nazwa_modelu == "ARIMA"
    assert wynik.horyzont == 2
    assert wynik.sciezka_xlsx.name == "ARIMA_2.xlsx"
    assert wynik.sciezka_png.name == "ARIMA_2.png"
    mock_model.assert_called_once()
    mock_zapis_xlsx.assert_called_once()
    mock_zapis_png.assert_called_once()

    tabela = zbuduj_tabele_podgladu(wynik.df, wynik.prognoza, wynik.przedzial_ufnosci)
    assert len(tabela) == 5
    assert "Predykcja" in tabela.columns


def test_wspolny_dispatcher_i_uruchom_aplikacje():
    assert normalizuj_nazwe_modelu("1.") == "ARIMA"
    df = pd.DataFrame({"Y": [1.0, 2.0, 3.0]}, index=pd.date_range("2024-01-01", periods=3, freq="MS"))
    oczekiwana = pd.Series([1.0, 2.0, 3.0, 4.0], index=pd.date_range("2024-01-01", periods=4, freq="MS"))

    with patch("modele.ARIMA.prognozuj_arima", return_value=oczekiwana) as mock_arima:
        wynik = uruchom_model("1", df, None, 1)
        mock_arima.assert_called_once()
        assert len(wynik) == 4

    with pytest.raises(ValueError, match="Nie rozpoznano modelu"):
        uruchom_model("BRAK", df, None, 1)

    with patch("main.main") as mock_cli:
        uruchom_aplikacje(["--cli"])
        mock_cli.assert_called_once()

    with patch("gui.uruchom_gui") as mock_gui:
        uruchom_aplikacje([])
        mock_gui.assert_called_once()


def test_komponenty_material_i_aplikacja_gui(tk_root, przykladowy_excel):
    okno = tk.Toplevel(tk_root)
    okno.withdraw()
    try:
        kliknieto = []
        przycisk = MaterialButton(okno, text="Test", command=lambda: kliknieto.append(True))
        przycisk.invoke()
        assert len(kliknieto) == 1

        przycisk.configure(state="disabled")
        przycisk.invoke()
        assert len(kliknieto) == 1

        zakladki_zdarzenia = []
        tabs = SegmentedTabs(okno, [("a", "A"), ("b", "B")], on_change=zakladki_zdarzenia.append)
        tabs.wybierz("b")
        assert zakladki_zdarzenia[-1] == "b"

        badge = StatusBadge(okno)
        badge.ustaw("Zakończono", "success")

        horyzont_var = tk.StringVar(value="2")
        stepper = MaterialStepper(okno, textvariable=horyzont_var, minimum=1, maksimum=5)
        stepper.przycisk_gora.invoke()
        assert horyzont_var.get() == "3"
        stepper.przycisk_dol.invoke()
        stepper.przycisk_dol.invoke()
        stepper.przycisk_dol.invoke()
        assert horyzont_var.get() == "1"

        with patch("pliki_operacje.wyjatki.FOLDER_Z_PLIKAMI", przykladowy_excel.parent):
            app = AplikacjaGUI(okno)
            okno.update_idletasks()

            assert app.zmienna_plik.get() == "sprzedaz.xlsx"
            assert app.zmienna_czas.get() == "A — Data"
            assert app.zmienna_y.get() == "B — Sprzedaz"
            assert "C" in app._zmienne_regresorow

            app._zmienne_regresorow["C"].set(True)
            app._odswiez_stan_regresorow()
            assert app.przycisk_edytuj_reg.winfo_manager() != ""

            raport_przed = wykonaj_analize(przykladowy_excel, "A — Data", "B — Sprzedaz", "M — Miesięczna")
            assert "Sprzedaz" in raport_przed
            assert "Analiza po prognozie" not in raport_przed

            app._obsluz_analize(raport_przed)
            assert "Sprzedaz" in app.pole_analizy.get("1.0", "end")
            assert str(app.chk_analiza_po_prognozie.cget("state")) == "disabled"
            assert app.przycisk_eksport_analizy.cget("state") == "normal"

            cel_txt = przykladowy_excel.parent / "raport_test.txt"
            with patch("gui.aplikacja.filedialog.asksaveasfilename", return_value=str(cel_txt)):
                app._eksportuj_analize_txt()
            assert cel_txt.is_file()
            assert "Sprzedaz" in cel_txt.read_text(encoding="utf-8")

            okno_reg = app._otworz_okno_regresorow()
            assert okno_reg is not None
            okno_reg._wypelnij_wszystkie("0", tylko_puste=True)
            okno_reg._zatwierdz()
            assert app._zbierz_wartosci_regresorow(["C"]) == [["0"]] * 6

            df_demo = pd.DataFrame({"Y": [1.0, 2.0]}, index=pd.date_range("2024-01-01", periods=2, freq="MS"))
            prog_demo = pd.Series([1.0, 2.0, 3.0], index=pd.date_range("2024-01-01", periods=3, freq="MS"))
            dolna_demo = pd.Series([2.5], index=pd.date_range("2024-03-01", periods=1, freq="MS"), name="Dolna granica (95%)")
            gorna_demo = pd.Series([3.5], index=pd.date_range("2024-03-01", periods=1, freq="MS"), name="Górna granica (95%)")
            wynik = WynikPrognozy(
                df=df_demo,
                prognoza=prog_demo,
                przedzial_ufnosci=(dolna_demo, gorna_demo),
                nazwa_modelu="ARIMA",
                horyzont=1,
                sciezka_xlsx=przykladowy_excel,
                sciezka_png=przykladowy_excel.with_suffix(".png"),
            )
            fake_wykres = types.ModuleType("pliki_operacje.generowanie_wykresu")
            fake_wykres.zapisz_wykres = lambda *_a, **_kw: None
            with (
                patch.dict(sys.modules, {"pliki_operacje.generowanie_wykresu": fake_wykres}),
                patch.object(app, "_zaladuj_obraz_wykresu"),
            ):
                app._obsluz_sukces(wynik)
                assert app.przycisk_otworz_xlsx.cget("state") == "normal"
                assert app.przycisk_otworz_png.cget("state") == "normal"
                assert str(app.chk_analiza_po_prognozie.cget("state")) == "normal"

            raport_po = wykonaj_analize(
                przykladowy_excel,
                "A — Data",
                "B — Sprzedaz",
                "M — Miesięczna",
                ostatni_wynik=WynikPrognozy(
                    df=pd.DataFrame(
                        {"Sprzedaz": [1000.5, 1200.0, 1300.25]},
                        index=pd.date_range("2024-01-01", periods=3, freq="MS"),
                    ),
                    prognoza=pd.Series(
                        [1000.0, 1205.0, 1295.0, 1350.0],
                        index=pd.date_range("2024-01-01", periods=4, freq="MS"),
                    ),
                    przedzial_ufnosci=(dolna_demo, gorna_demo),
                    nazwa_modelu="ARIMA",
                    horyzont=1,
                    sciezka_xlsx=przykladowy_excel,
                    sciezka_png=przykladowy_excel.with_suffix(".png"),
                ),
            )
            assert "Analiza po prognozie — reszty modelu ARIMA" in raport_po

            app._przy_zamknieciu()
    finally:
        try:
            okno.destroy()
        except tk.TclError:
            pass


def test_duza_liczba_regresorow_w_tabeli(tk_root, tmp_path):
    dane = {"Data": ["2024M01", "2024M02"], "Y": [10.0, 20.0]}
    for idx in range(1, 13):
        dane[f"Reg{idx}"] = [float(idx), float(idx + 1)]
    sciezka = tmp_path / "duzo.xlsx"
    pd.DataFrame(dane).to_excel(sciezka, index=False)

    okno = tk.Toplevel(tk_root)
    okno.withdraw()
    try:
        with patch("pliki_operacje.wyjatki.FOLDER_Z_PLIKAMI", tmp_path):
            app = AplikacjaGUI(okno)
            app.zmienna_horyzont.set("24")
            for zmienna in app._zmienne_regresorow.values():
                zmienna.set(True)
            app._odswiez_stan_regresorow()

            okno_reg = app._otworz_okno_regresorow()
            assert okno_reg is not None
            assert okno_reg._liczba_stron == 2
            assert len(okno_reg._pola) == 12 * 12  # 12 wierszy na stronę × 12 kolumn

            okno_reg._zmien_strone(1)
            assert okno_reg._strona == 1
            assert len(okno_reg._pola) == 12 * 12

            okno_reg._wypelnij_wszystkie("0", tylko_puste=True)
            okno_reg._zatwierdz()

            zebrane = app._zbierz_wartosci_regresorow(app._wybrane_kody_regresorow())
            assert len(zebrane) == 24
            assert all(len(w) == 12 and all(v == "0" for v in w) for w in zebrane)
            app._przy_zamknieciu()
    finally:
        try:
            okno.destroy()
        except tk.TclError:
            pass
