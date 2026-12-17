from __future__ import annotations

import contextlib
import ctypes
import math
import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

if __name__ == "__main__":
    if __package__ in (None, ""):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from pliki_operacje.sciezki import uruchom_w_venv_jesli_dostepne

    uruchom_w_venv_jesli_dostepne([str(Path(__file__).resolve()), *sys.argv[1:]])

import pandas as pd

from gui.logika import (
    WynikPrognozy,
    etykiety_czestotliwosci,
    etykiety_modeli,
    formatuj_opcje_kolumny,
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
    zbuduj_tabele_podgladu,
)
from gui.motyw import (
    KOLORY,
    MaterialButton,
    MaterialCard,
    MaterialStepper,
    SegmentedTabs,
    StatusBadge,
    czcionka,
    konfiguruj_styl_ttk,
    rysuj_ikone_aplikacji,
)
from pliki_operacje import wyjatki


class _KolejkowyStrumien:
    def __init__(self, kolejka: queue.Queue) -> None:
        self._kolejka = kolejka

    def write(self, tekst: str) -> int:
        if tekst:
            self._kolejka.put(("log", tekst))
        return len(tekst)

    def flush(self) -> None:
        return None


def _wlacz_dpi_windows() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def _otworz_w_systemie(sciezka: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(sciezka))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(sciezka)])
    else:
        subprocess.Popen(["xdg-open", str(sciezka)])


def _formatuj_liczbe(wartosc: object) -> str:
    return "" if (wartosc is None or pd.isna(wartosc)) else f"{float(wartosc):,.2f}".replace(",", " ")


class OknoRegresorow(tk.Toplevel):
    """Wyskakujące okno na głównym ekranie do wpisywania wartości regresorów na X okresów."""

    _WIERSZY_NA_STRONE = 12

    def __init__(
        self,
        rodzic: tk.Tk | tk.Toplevel,
        daty: pd.DatetimeIndex,
        wybrane: list[str],
        nazwy: dict[str, str],
        wartosci_docelowe: dict[tuple[str, str], str],
        on_save,
        tekst_zatwierdz: str = "Zapisz",
        wymagaj_wszystkich: bool = False,
    ) -> None:
        super().__init__(rodzic)
        self.title("Przyszłe wartości regresorów")
        self.configure(bg=KOLORY["tlo_aplikacji"])
        self.transient(rodzic)
        self.grab_set()

        szer, wys = min(920, max(540, 210 + len(wybrane) * 145)), 540
        rodzic.update_idletasks()
        x = rodzic.winfo_rootx() + max((rodzic.winfo_width() - szer) // 2, 20)
        y = rodzic.winfo_rooty() + max((rodzic.winfo_height() - wys) // 2, 20)
        self.geometry(f"{szer}x{wys}+{x}+{y}")
        self.minsize(520, 400)

        self._daty = daty
        self._wybrane = wybrane
        self._nazwy = nazwy
        self._docelowe = wartosci_docelowe
        self._bufor = dict(wartosci_docelowe)
        self._on_save = on_save
        self._tekst_zatwierdz = tekst_zatwierdz
        self._wymagaj_wszystkich = wymagaj_wszystkich
        self._strona = 0
        self._liczba_stron = max(1, math.ceil(len(daty) / self._WIERSZY_NA_STRONE))
        self._pola: dict[tuple[str, str], ttk.Entry] = {}

        self._zbuduj_okno()
        self._rysuj_strone()

    def _zbuduj_okno(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        karta = MaterialCard(
            self,
            tytul=f"Wprowadź wartości na {len(self._daty)} okresów",
            podtytul=f"{len(self._wybrane)} kol.",
        )
        karta.grid(row=1, column=0, sticky="nsew", padx=14, pady=14)
        karta.tresc.columnconfigure(0, weight=1)
        karta.tresc.rowconfigure(1, weight=1)

        # Pasek narzędzi
        narzedzia = tk.Frame(karta.tresc, bg=KOLORY["powierzchnia"])
        narzedzia.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        MaterialButton(
            narzedzia, text="Wypełnij puste zerem", variant="tonal", height=30, font_size=8,
            command=lambda: self._wypelnij_wszystkie("0", tylko_puste=True),
        ).pack(side="left", padx=(0, 6))
        MaterialButton(
            narzedzia, text="Wyczyść wszystko", variant="outlined", height=30, font_size=8,
            command=lambda: self._wypelnij_wszystkie("", tylko_puste=False),
        ).pack(side="left")

        if self._liczba_stron > 1:
            paginacja = tk.Frame(narzedzia, bg=KOLORY["powierzchnia"])
            paginacja.pack(side="right")
            self.btn_poprz = MaterialButton(
                paginacja, text="‹ Poprzednia", variant="outlined", height=28, font_size=8,
                command=lambda: self._zmien_strone(-1),
            )
            self.btn_poprz.pack(side="left")
            self.lbl_strona = tk.Label(
                paginacja, text="", bg=KOLORY["powierzchnia"], fg=KOLORY["tekst_drugorzedny"], font=czcionka(8, "bold"), padx=8
            )
            self.lbl_strona.pack(side="left")
            self.btn_nast = MaterialButton(
                paginacja, text="Następna ›", variant="outlined", height=28, font_size=8,
                command=lambda: self._zmien_strone(1),
            )
            self.btn_nast.pack(side="left")

        # Obszar przewijanej siatki pól
        kontener = tk.Frame(
            karta.tresc, bg=KOLORY["powierzchnia_alt"], highlightthickness=1, highlightbackground=KOLORY["obramowanie"]
        )
        kontener.grid(row=1, column=0, sticky="nsew")
        kontener.columnconfigure(0, weight=1)
        kontener.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(kontener, bg=KOLORY["powierzchnia_alt"], highlightthickness=0, bd=0)
        scroll_y = ttk.Scrollbar(kontener, orient="vertical", command=self.canvas.yview)
        scroll_x = ttk.Scrollbar(kontener, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")

        self.siatka = tk.Frame(self.canvas, bg=KOLORY["powierzchnia_alt"])
        self.canvas.create_window((0, 0), window=self.siatka, anchor="nw")
        self.siatka.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        # Dolne przyciski
        dol = tk.Frame(karta.tresc, bg=KOLORY["powierzchnia"])
        dol.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        MaterialButton(dol, text="Anuluj", variant="outlined", height=34, command=self.destroy).pack(side="right")
        MaterialButton(
            dol, text=self._tekst_zatwierdz, variant="filled", height=34, command=self._zatwierdz
        ).pack(side="right", padx=(0, 8))

    def _zapisz_biezaca_strone(self) -> None:
        for klucz, pole in self._pola.items():
            self._bufor[klucz] = pole.get().strip()

    def _rysuj_strone(self) -> None:
        for widget in self.siatka.winfo_children():
            widget.destroy()
        self._pola.clear()

        start = self._strona * self._WIERSZY_NA_STRONE
        koniec = min(len(self._daty), start + self._WIERSZY_NA_STRONE)
        podzbior = self._daty[start:koniec]

        if self._liczba_stron > 1:
            self.lbl_strona.configure(text=f"Strona {self._strona + 1}/{self._liczba_stron} ({start + 1}–{koniec})")
            self.btn_poprz.configure(state="normal" if self._strona > 0 else "disabled")
            self.btn_nast.configure(state="normal" if self._strona < self._liczba_stron - 1 else "disabled")

        tk.Label(
            self.siatka, text="Data", bg=KOLORY["powierzchnia_alt"], fg=KOLORY["tekst_drugorzedny"], font=czcionka(9, "bold")
        ).grid(row=0, column=0, padx=(10, 12), pady=(8, 6), sticky="w")
        for c_idx, lit in enumerate(self._wybrane, start=1):
            tk.Label(
                self.siatka, text=f"{self._nazwy.get(lit, lit)} ({lit})",
                bg=KOLORY["powierzchnia_alt"], fg=KOLORY["tekst_drugorzedny"], font=czcionka(9, "bold"),
            ).grid(row=0, column=c_idx, padx=6, pady=(8, 6), sticky="w")

        pierwsze_puste: ttk.Entry | None = None
        for r_idx, data in enumerate(podzbior, start=1):
            data_str = str(data.date())
            tk.Label(
                self.siatka, text=data_str, bg=KOLORY["powierzchnia_alt"], fg=KOLORY["tekst"], font=czcionka(9)
            ).grid(row=r_idx, column=0, padx=(10, 12), pady=3, sticky="w")
            for c_idx, lit in enumerate(self._wybrane, start=1):
                pole = ttk.Entry(self.siatka, width=14, style="Material.TEntry", justify="right")
                wartosc = self._bufor.get((data_str, lit), "")
                if wartosc:
                    pole.insert(0, wartosc)
                elif pierwsze_puste is None:
                    pierwsze_puste = pole
                pole.grid(row=r_idx, column=c_idx, padx=6, pady=3, sticky="ew")
                self._pola[(data_str, lit)] = pole

        if pierwsze_puste is not None:
            self.after_idle(pierwsze_puste.focus_set)
        self.canvas.yview_moveto(0)

    def _zmien_strone(self, delta: int) -> None:
        self._zapisz_biezaca_strone()
        self._strona = max(0, min(self._liczba_stron - 1, self._strona + delta))
        self._rysuj_strone()

    def _wypelnij_wszystkie(self, wartosc: str, tylko_puste: bool) -> None:
        self._zapisz_biezaca_strone()
        for data in self._daty:
            data_str = str(data.date())
            for lit in self._wybrane:
                klucz = (data_str, lit)
                if not tylko_puste or not self._bufor.get(klucz, "").strip():
                    if wartosc:
                        self._bufor[klucz] = wartosc
                    else:
                        self._bufor.pop(klucz, None)
        self._rysuj_strone()

    def _zatwierdz(self) -> None:
        self._zapisz_biezaca_strone()
        if self._wymagaj_wszystkich:
            for d in self._daty:
                for lit in self._wybrane:
                    if not self._bufor.get((str(d.date()), lit), "").strip():
                        messagebox.showwarning(
                            "Brakujące wartości",
                            "Uzupełnij wszystkie komórki lub kliknij «Wypełnij puste zerem».",
                            parent=self,
                        )
                        return
        self._docelowe.clear()
        self._docelowe.update(self._bufor)
        self.destroy()
        self._on_save()


class AplikacjaGUI:
    """Główne okno aplikacji w stylistyce Google Material Design 3."""

    def __init__(self, root: tk.Tk | tk.Toplevel) -> None:
        self.root = root
        self.root.title("Generator szeregów czasowych")
        self.root.geometry("1220x800")
        self.root.minsize(960, 660)

        self._kolejka: queue.Queue = queue.Queue()
        self._zamknieto = False
        self._trwa_obliczanie = False
        self._kolumny_pliku: list[tuple[str, str]] = []
        self._zmienne_regresorow: dict[str, tk.BooleanVar] = {}
        self._nazwy_regresorow: dict[str, str] = {}
        self._zapisane_wartosci_regresorow: dict[tuple[str, str], str] = {}
        self._zaladowana_sciezka: Path | None = None
        self._przyszle_daty: pd.DatetimeIndex = pd.DatetimeIndex([])
        self._ostatni_wynik: WynikPrognozy | None = None
        self._ostatni_raport_analizy = ""
        self._oryginalny_obraz: tk.PhotoImage | None = None
        self._przeskalowany_obraz: tk.PhotoImage | None = None
        self._ostatni_czynnik_skali: int | None = None
        self._widoki_zakladek: dict[str, tk.Frame] = {}

        konfiguruj_styl_ttk(self.root)
        self._zbuduj_uklad()
        self._odswiez_liste_plikow(wybierz_domyslny=True)

        self.root.protocol("WM_DELETE_WINDOW", self._przy_zamknieciu)
        self.root.after(100, self._przetwarzaj_kolejke)

    def _ramka_z_obramowaniem(self, rodzic: tk.Misc, bg: str = KOLORY["powierzchnia"]) -> tk.Frame:
        ramka = tk.Frame(rodzic, bg=bg, highlightthickness=1, highlightbackground=KOLORY["obramowanie"])
        ramka.columnconfigure(0, weight=1)
        ramka.rowconfigure(0, weight=1)
        return ramka

    def _utworz_zakladke(self, rodzic: tk.Frame, klucz: str, wiersz_rozciagany: int = 0) -> tk.Frame:
        widok = tk.Frame(rodzic, bg=KOLORY["powierzchnia"])
        widok.grid(row=0, column=0, sticky="nsew")
        widok.columnconfigure(0, weight=1)
        widok.rowconfigure(wiersz_rozciagany, weight=1)
        self._widoki_zakladek[klucz] = widok
        return widok

    def _dodaj_pole(self, rodzic: tk.Frame, rzad: int, etykieta: str, widget: tk.Widget) -> None:
        ttk.Label(rodzic, text=etykieta, style="FieldLabel.TLabel").grid(row=rzad, column=0, sticky="w", pady=4, padx=(0, 10))
        widget.grid(row=rzad, column=1, sticky="ew", pady=4)

    def _zbuduj_uklad(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        pasek = self._ramka_z_obramowaniem(self.root)
        pasek.grid(row=0, column=0, sticky="ew")
        pasek.columnconfigure(1, weight=1)
        rysuj_ikone_aplikacji(pasek, rozmiar=38).grid(row=0, column=0, rowspan=2, padx=(18, 12), pady=12)
        tk.Label(
            pasek, text="Generator szeregów czasowych", bg=KOLORY["powierzchnia"], fg=KOLORY["tekst"], font=czcionka(14, "bold")
        ).grid(row=0, column=1, sticky="sw", pady=(10, 0))
        tk.Label(
            pasek, text="Prognozowanie danych z Excela z automatycznym wykresem i tabelą wyników",
            bg=KOLORY["powierzchnia"], fg=KOLORY["tekst_drugorzedny"], font=czcionka(9),
        ).grid(row=1, column=1, sticky="nw", pady=(0, 10))
        self.status_badge = StatusBadge(pasek, tekst="Gotowy")
        self.status_badge.grid(row=0, column=2, rowspan=2, padx=(12, 18), pady=12, sticky="e")

        obszar = tk.Frame(self.root, bg=KOLORY["tlo_aplikacji"])
        obszar.grid(row=1, column=0, sticky="nsew", padx=16, pady=(12, 16))
        obszar.columnconfigure(0, weight=0, minsize=430)
        obszar.columnconfigure(1, weight=1)
        obszar.rowconfigure(0, weight=1)

        lewy = tk.Frame(obszar, bg=KOLORY["tlo_aplikacji"], width=430)
        lewy.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        lewy.grid_propagate(False)
        prawy = tk.Frame(obszar, bg=KOLORY["tlo_aplikacji"])
        prawy.grid(row=0, column=1, sticky="nsew")

        self._zbuduj_panel_konfiguracji(lewy)
        self._zbuduj_panel_wynikow(prawy)

    def _zbuduj_panel_konfiguracji(self, rodzic: tk.Frame) -> None:
        rodzic.columnconfigure(0, weight=1)
        rodzic.rowconfigure(2, weight=1)

        # Karta 1: Plik Excel
        karta_plik = MaterialCard(rodzic, tytul="Wybierz plik Excel", krok="1")
        karta_plik.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        karta_plik.tresc.columnconfigure(0, weight=1)
        self.zmienna_plik = tk.StringVar()
        self.combo_plik = ttk.Combobox(karta_plik.tresc, textvariable=self.zmienna_plik)
        self.combo_plik.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.combo_plik.bind("<<ComboboxSelected>>", lambda _e: self._zaladuj_kolumny_z_wyboru())
        self.combo_plik.bind("<FocusOut>", lambda _e: self._zaladuj_kolumny_z_wyboru(cicho=True))

        przyciski = tk.Frame(karta_plik.tresc, bg=KOLORY["powierzchnia"])
        przyciski.grid(row=1, column=0, sticky="ew")
        MaterialButton(
            przyciski, text="Przeglądaj...", variant="tonal", height=32, command=self._wybierz_plik_z_dysku
        ).pack(side="left", padx=(0, 8))
        MaterialButton(
            przyciski, text="Odśwież listę", variant="outlined", height=32, command=self._odswiez_liste_plikow
        ).pack(side="left")

        # Karta 2: Kolumny i parametry
        karta_param = MaterialCard(rodzic, tytul="Kolumny i parametry prognozy", krok="2")
        karta_param.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        karta_param.tresc.columnconfigure(1, weight=1)
        self.zmienna_czas, self.zmienna_y = tk.StringVar(), tk.StringVar()
        self.zmienna_czestotliwosc = tk.StringVar(value=etykiety_czestotliwosci()[0])
        self.zmienna_horyzont = tk.StringVar(value="6")
        self.zmienna_model = tk.StringVar(value=etykiety_modeli()[0])

        self.combo_czas = ttk.Combobox(karta_param.tresc, textvariable=self.zmienna_czas)
        self.combo_y = ttk.Combobox(karta_param.tresc, textvariable=self.zmienna_y)
        self.combo_czestotliwosc = ttk.Combobox(
            karta_param.tresc, textvariable=self.zmienna_czestotliwosc, values=etykiety_czestotliwosci(), state="readonly"
        )
        self.spin_horyzont = MaterialStepper(
            karta_param.tresc, textvariable=self.zmienna_horyzont, minimum=1, maksimum=240, command=self._odswiez_stan_regresorow
        )
        self.combo_model = ttk.Combobox(
            karta_param.tresc, textvariable=self.zmienna_model, values=etykiety_modeli(), state="readonly"
        )
        for i, (etyk, wid) in enumerate((
            ("Kolumna z czasem:", self.combo_czas), ("Wartości (Y):", self.combo_y),
            ("Częstotliwość:", self.combo_czestotliwosc), ("Okresy w przód:", self.spin_horyzont),
            ("Model prognozy:", self.combo_model),
        )):
            self._dodaj_pole(karta_param.tresc, i, etyk, wid)

        for zd in ("<<ComboboxSelected>>", "<FocusOut>", "<Return>"):
            self.combo_czas.bind(zd, lambda _e: self._odswiez_checkboxy_regresorow())
            self.combo_y.bind(zd, lambda _e: self._odswiez_checkboxy_regresorow())
        self.combo_czestotliwosc.bind("<<ComboboxSelected>>", lambda _e: self._odswiez_stan_regresorow())

        # Karta 3: Regresory
        karta_reg = MaterialCard(rodzic, tytul="Dodatkowe kolumny", krok="3", podtytul="Opcjonalnie")
        karta_reg.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        karta_reg.tresc.columnconfigure(0, weight=1)
        karta_reg.tresc.rowconfigure(0, weight=1)

        kontener_chk = tk.Frame(karta_reg.tresc, bg=KOLORY["powierzchnia"])
        kontener_chk.grid(row=0, column=0, sticky="nsew")
        kontener_chk.columnconfigure(0, weight=1)
        kontener_chk.rowconfigure(0, weight=1)
        self.canvas_chk = tk.Canvas(kontener_chk, bg=KOLORY["powierzchnia"], highlightthickness=0, bd=0, height=90)
        scroll_chk = ttk.Scrollbar(kontener_chk, orient="vertical", command=self.canvas_chk.yview)
        self.canvas_chk.configure(yscrollcommand=scroll_chk.set)
        self.canvas_chk.grid(row=0, column=0, sticky="nsew")
        scroll_chk.grid(row=0, column=1, sticky="ns")
        self.ramka_checkboxy_reg = tk.Frame(self.canvas_chk, bg=KOLORY["powierzchnia"])
        self.canvas_chk.create_window((0, 0), window=self.ramka_checkboxy_reg, anchor="nw")
        self.ramka_checkboxy_reg.bind(
            "<Configure>", lambda _e: self.canvas_chk.configure(scrollregion=self.canvas_chk.bbox("all"))
        )

        pasek_reg = tk.Frame(karta_reg.tresc, bg=KOLORY["powierzchnia"])
        pasek_reg.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.etykieta_reg_info = ttk.Label(pasek_reg, text="Brak wybranych regresorów.", style="Hint.TLabel")
        self.etykieta_reg_info.pack(side="left", fill="x", expand=True)
        self.przycisk_edytuj_reg = MaterialButton(
            pasek_reg, text="Wprowadź wartości...", variant="tonal", height=32, font_size=8,
            command=lambda: self._otworz_okno_regresorow(),
        )

        # Karta akcji na dole
        karta_akcja = MaterialCard(rodzic)
        karta_akcja.grid(row=3, column=0, sticky="ew")
        karta_akcja.tresc.columnconfigure(0, weight=1)
        karta_akcja.tresc.grid_configure(pady=(12, 12))
        self.przycisk_analiza = MaterialButton(
            karta_akcja.tresc, text="Testuj i omów", variant="tonal", height=36, font_size=9, command=self._uruchom_analize
        )
        self.przycisk_analiza.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.przycisk_start = MaterialButton(
            karta_akcja.tresc, text="Generuj prognozę", variant="filled", height=42, font_size=10, command=self._uruchom_prognoze
        )
        self.przycisk_start.grid(row=1, column=0, sticky="ew")
        self.pasek_postepu = ttk.Progressbar(
            karta_akcja.tresc, mode="indeterminate", style="Material.Horizontal.TProgressbar"
        )
        self.pasek_postepu.grid(row=2, column=0, sticky="ew", pady=(10, 4))
        self.zmienna_statusu = tk.StringVar(value="Gotowy do wygenerowania prognozy.")
        tk.Label(
            karta_akcja.tresc, textvariable=self.zmienna_statusu, bg=KOLORY["powierzchnia"],
            fg=KOLORY["tekst_drugorzedny"], font=czcionka(8), anchor="w",
        ).grid(row=3, column=0, sticky="w")

    def _zbuduj_panel_wynikow(self, rodzic: tk.Frame) -> None:
        rodzic.columnconfigure(0, weight=1)
        rodzic.rowconfigure(0, weight=1)
        karta = MaterialCard(rodzic)
        karta.grid(row=0, column=0, sticky="nsew")
        karta.tresc.columnconfigure(0, weight=1)
        karta.tresc.rowconfigure(1, weight=1)
        karta.tresc.grid_configure(pady=(14, 14), padx=16)

        gorny = tk.Frame(karta.tresc, bg=KOLORY["powierzchnia"])
        gorny.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        gorny.columnconfigure(1, weight=1)
        self.przelacznik_zakladek = SegmentedTabs(
            gorny,
            [("wykres", "Wykres"), ("tabela", "Tabela wyników"), ("analiza", "Analiza"), ("logi", "Logi")],
            on_change=lambda k: self._widoki_zakladek[k].tkraise(),
        )
        self.przelacznik_zakladek.grid(row=0, column=0, sticky="w")
        self.zmienna_podsumowania = tk.StringVar(value="Brak wygenerowanych wyników")
        tk.Label(
            gorny, textvariable=self.zmienna_podsumowania, bg=KOLORY["powierzchnia"], fg=KOLORY["tekst_drugorzedny"], font=czcionka(8)
        ).grid(row=0, column=1, sticky="e")

        kontener = tk.Frame(karta.tresc, bg=KOLORY["powierzchnia"])
        kontener.grid(row=1, column=0, sticky="nsew")
        kontener.columnconfigure(0, weight=1)
        kontener.rowconfigure(0, weight=1)

        self._zbuduj_widok_wykresu(kontener)
        self._zbuduj_widok_tabeli(kontener)
        self._zbuduj_widok_analizy(kontener)
        self._zbuduj_widok_logow(kontener)
        self._widoki_zakladek["wykres"].tkraise()

        pasek_zapisu = tk.Frame(karta.tresc, bg=KOLORY["powierzchnia"])
        pasek_zapisu.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        pasek_zapisu.columnconfigure(0, weight=1)
        self.zmienna_plikow_wynikowych = tk.StringVar(value="Pliki zostaną zapisane w folderach wykresy/ i szeregi_czasowe/.")
        tk.Label(
            pasek_zapisu, textvariable=self.zmienna_plikow_wynikowych, bg=KOLORY["powierzchnia"],
            fg=KOLORY["tekst_drugorzedny"], font=czcionka(8), anchor="w",
        ).grid(row=0, column=0, sticky="w")

        przyciski = tk.Frame(pasek_zapisu, bg=KOLORY["powierzchnia"])
        przyciski.grid(row=0, column=1, sticky="e")
        self.przycisk_otworz_png = MaterialButton(
            przyciski, text="Otwórz wykres (.png)", variant="tonal", height=34, state="disabled",
            command=lambda: self._otworz_wynik("png"),
        )
        self.przycisk_otworz_png.pack(side="left", padx=(8, 6))
        self.przycisk_otworz_xlsx = MaterialButton(
            przyciski, text="Otwórz Excel (.xlsx)", variant="tonal", height=34, state="disabled",
            command=lambda: self._otworz_wynik("xlsx"),
        )
        self.przycisk_otworz_xlsx.pack(side="left", padx=(0, 6))
        self.przycisk_otworz_folder = MaterialButton(
            przyciski, text="Folder wyników", variant="outlined", height=34, state="disabled",
            command=lambda: self._otworz_wynik("folder"),
        )
        self.przycisk_otworz_folder.pack(side="left")

    def _zbuduj_widok_wykresu(self, rodzic: tk.Frame) -> None:
        widok = self._utworz_zakladke(rodzic, "wykres")
        self.ramka_wykresu = self._ramka_z_obramowaniem(widok, KOLORY["powierzchnia_alt"])
        self.ramka_wykresu.grid(row=0, column=0, sticky="nsew")
        self.etykieta_wykresu = tk.Label(
            self.ramka_wykresu,
            text="Wybierz dane i model po lewej stronie,\na następnie kliknij „Generuj prognozę”.",
            bg=KOLORY["powierzchnia_alt"], fg=KOLORY["tekst_drugorzedny"], font=czcionka(10), justify="center",
        )
        self.etykieta_wykresu.grid(row=0, column=0, sticky="nsew", padx=16, pady=16)
        self.ramka_wykresu.bind("<Configure>", lambda _e: self._dopasuj_podglad_wykresu())

    def _zbuduj_widok_tabeli(self, rodzic: tk.Frame) -> None:
        widok = self._utworz_zakladke(rodzic, "tabela", wiersz_rozciagany=1)
        self.zmienna_tylko_przyszlosc = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            widok, text="Pokaż tylko przyszłe okresy (prognozę)", variable=self.zmienna_tylko_przyszlosc,
            style="Card.TCheckbutton", command=self._wypelnij_tabele_wynikow,
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        ramka = self._ramka_z_obramowaniem(widok)
        ramka.grid(row=1, column=0, sticky="nsew")
        kolumny = ("data", "rzeczywista", "predykcja", "dolna", "gorna")
        self.tabela_wynikow = ttk.Treeview(ramka, columns=kolumny, show="headings", style="Material.Treeview")
        for klucz, tytul in zip(kolumny, ("Data", "Wartość rzeczywista", "Predykcja", "Dolna granica (95%)", "Górna granica (95%)")):
            self.tabela_wynikow.heading(klucz, text=tytul)
            self.tabela_wynikow.column(klucz, anchor="center" if klucz == "data" else "e", width=130)
        self.tabela_wynikow.tag_configure("przyszlosc", background=KOLORY["sukces_tlo"], foreground=KOLORY["sukces"])
        scroll_y = ttk.Scrollbar(ramka, orient="vertical", command=self.tabela_wynikow.yview)
        self.tabela_wynikow.configure(yscrollcommand=scroll_y.set)
        self.tabela_wynikow.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")

    def _zbuduj_widok_analizy(self, rodzic: tk.Frame) -> None:
        widok = self._utworz_zakladke(rodzic, "analiza", wiersz_rozciagany=1)
        pasek = tk.Frame(widok, bg=KOLORY["powierzchnia"])
        pasek.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        pasek.columnconfigure(0, weight=1)

        self.zmienna_analiza_po_prognozie = tk.BooleanVar(value=True)
        self.chk_analiza_po_prognozie = ttk.Checkbutton(
            pasek,
            text="Uwzględnij reszty ostatniej prognozy",
            variable=self.zmienna_analiza_po_prognozie,
            style="Card.TCheckbutton",
            state="disabled",
        )
        self.chk_analiza_po_prognozie.grid(row=0, column=0, sticky="w")
        przyciski = tk.Frame(pasek, bg=KOLORY["powierzchnia"])
        przyciski.grid(row=0, column=1, sticky="e")
        self.przycisk_eksport_analizy = MaterialButton(
            przyciski, text="Eksportuj do .txt", variant="tonal", height=30, font_size=8, state="disabled",
            command=self._eksportuj_analize_txt,
        )
        self.przycisk_eksport_analizy.pack(side="left", padx=(8, 6))
        MaterialButton(
            przyciski, text="Odśwież analizę", variant="outlined", height=30, font_size=8, command=self._uruchom_analize
        ).pack(side="left")

        ramka = self._ramka_z_obramowaniem(widok, KOLORY["powierzchnia_alt"])
        ramka.grid(row=1, column=0, sticky="nsew")
        self.pole_analizy = tk.Text(
            ramka, wrap="word", state="disabled", font=("Consolas", 9),
            bg=KOLORY["powierzchnia_alt"], fg=KOLORY["tekst"], bd=0, padx=12, pady=12,
        )
        scroll_y = ttk.Scrollbar(ramka, orient="vertical", command=self.pole_analizy.yview)
        self.pole_analizy.configure(yscrollcommand=scroll_y.set)
        self.pole_analizy.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        self._ustaw_tekst_analizy("Kliknij „Testuj i omów” po lewej stronie, aby przeanalizować wybrany szereg.")

    def _zbuduj_widok_logow(self, rodzic: tk.Frame) -> None:
        widok = self._utworz_zakladke(rodzic, "logi")
        ramka = self._ramka_z_obramowaniem(widok, KOLORY["powierzchnia_alt"])
        ramka.grid(row=0, column=0, sticky="nsew")
        self.pole_logow = tk.Text(
            ramka, wrap="word", state="disabled", font=("Consolas", 9),
            bg=KOLORY["powierzchnia_alt"], fg=KOLORY["tekst"], bd=0, padx=10, pady=10,
        )
        scroll_y = ttk.Scrollbar(ramka, orient="vertical", command=self.pole_logow.yview)
        self.pole_logow.configure(yscrollcommand=scroll_y.set)
        self.pole_logow.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        MaterialButton(
            widok, text="Wyczyść logi", variant="outlined", height=30, font_size=8, command=self._wyczysc_logi
        ).grid(row=1, column=0, sticky="e", pady=(8, 0))

    def _odswiez_liste_plikow(self, wybierz_domyslny: bool = False) -> None:
        pliki = lista_plikow_xlsx()
        self.combo_plik.configure(values=pliki)
        obecny = self.zmienna_plik.get().strip()
        if wybierz_domyslny and not obecny and pliki:
            self.zmienna_plik.set("dane.xlsx" if "dane.xlsx" in pliki else pliki[0])
            self._zaladuj_kolumny_z_wyboru(cicho=True)
        elif obecny:
            self._zaladuj_kolumny_z_wyboru(cicho=True)

    def _wybierz_plik_z_dysku(self) -> None:
        katalog = wyjatki.FOLDER_Z_PLIKAMI if wyjatki.FOLDER_Z_PLIKAMI.is_dir() else wyjatki.FOLDER_Z_PLIKAMI.parent
        sciezka = filedialog.askopenfilename(
            title="Wybierz plik Excel (.xlsx)", initialdir=str(katalog), filetypes=[("Pliki Excel", "*.xlsx")]
        )
        if sciezka:
            self.zmienna_plik.set(sciezka)
            self._zaladuj_kolumny_z_wyboru()

    def _zaladuj_kolumny_z_wyboru(self, cicho: bool = False) -> None:
        wybor = self.zmienna_plik.get().strip()
        if not wybor:
            return
        try:
            sciezka = rozwiaz_sciezke_pliku(wybor)
            kolumny = wczytaj_naglowki_kolumn(sciezka)
        except Exception as exc:
            if not cicho:
                messagebox.showerror("Błąd pliku", str(exc))
            return

        if self._zaladowana_sciezka != sciezka:
            self._zaladowana_sciezka = sciezka
            self._ostatni_wynik = None
            self.chk_analiza_po_prognozie.configure(state="disabled")
            self._zapisane_wartosci_regresorow.clear()
            for zmienna in self._zmienne_regresorow.values():
                zmienna.set(False)

        self._kolumny_pliku = kolumny
        opcje = [formatuj_opcje_kolumny(lit, nazwa) for lit, nazwa in kolumny]
        self.combo_czas.configure(values=opcje)
        self.combo_y.configure(values=opcje)
        if opcje:
            if self.zmienna_czas.get() not in opcje:
                self.zmienna_czas.set(opcje[0])
            if self.zmienna_y.get() not in opcje:
                self.zmienna_y.set(opcje[1] if len(opcje) > 1 else opcje[0])
        self._odswiez_checkboxy_regresorow()

    def _odswiez_checkboxy_regresorow(self) -> None:
        zaznaczone = {lit for lit, zmienna in self._zmienne_regresorow.items() if zmienna.get()}
        for widget in self.ramka_checkboxy_reg.winfo_children():
            widget.destroy()
        self._zmienne_regresorow.clear()
        self._nazwy_regresorow.clear()

        wykluczone = set()
        for surowa in (self.zmienna_czas.get(), self.zmienna_y.get()):
            if surowa.strip():
                with contextlib.suppress(ValueError):
                    wykluczone.add(wyodrebnij_litere_kolumny(surowa))

        dostepne = [(lit, nazwa) for lit, nazwa in self._kolumny_pliku if lit not in wykluczone]
        if not dostepne:
            ttk.Label(self.ramka_checkboxy_reg, text="Brak dodatkowych kolumn.", style="Hint.TLabel").grid(row=0, column=0, sticky="w")
        else:
            for idx, (lit, nazwa) in enumerate(dostepne):
                zmienna = tk.BooleanVar(value=lit in zaznaczone)
                self._zmienne_regresorow[lit] = zmienna
                self._nazwy_regresorow[lit] = nazwa
                ttk.Checkbutton(
                    self.ramka_checkboxy_reg, text=formatuj_opcje_kolumny(lit, nazwa),
                    variable=zmienna, style="Card.TCheckbutton", command=self._odswiez_stan_regresorow,
                ).grid(row=idx // 2, column=idx % 2, sticky="w", padx=(0, 12), pady=2)
        self._odswiez_stan_regresorow()

    def _wybrane_kody_regresorow(self) -> list[str]:
        return [lit for lit, zmienna in self._zmienne_regresorow.items() if zmienna.get()]

    def _odswiez_stan_regresorow(self) -> None:
        wybrane = self._wybrane_kody_regresorow()
        if not wybrane:
            self._przyszle_daty = pd.DatetimeIndex([])
            self.etykieta_reg_info.configure(text="Brak wybranych regresorów.")
            self.przycisk_edytuj_reg.pack_forget()
            return

        try:
            sciezka = rozwiaz_sciezke_pliku(self.zmienna_plik.get())
            horyzont = waliduj_horyzont(self.zmienna_horyzont.get())
            daty = oblicz_przyszle_daty(sciezka, self.zmienna_czas.get(), self.zmienna_czestotliwosc.get(), horyzont)
        except Exception as exc:
            self._przyszle_daty = pd.DatetimeIndex([])
            self.etykieta_reg_info.configure(text=f"Uzupełnij daty/horyzont ({exc})")
            self.przycisk_edytuj_reg.pack_forget()
            return

        self._przyszle_daty = daty
        wszystkie = len(wybrane) * len(daty)
        wypelnione = sum(
            1
            for d in daty
            for lit in wybrane
            if self._zapisane_wartosci_regresorow.get((str(d.date()), lit), "").strip()
        )
        self.etykieta_reg_info.configure(text=f"Wpisano: {wypelnione}/{wszystkie} ({len(wybrane)} kol. × {len(daty)} okr.)")
        self.przycisk_edytuj_reg.pack(side="right")

    def _otworz_okno_regresorow(self, uruchom_po_zapisie: bool = False) -> OknoRegresorow | None:
        wybrane = self._wybrane_kody_regresorow()
        if not wybrane:
            return None
        self._odswiez_stan_regresorow()
        if len(self._przyszle_daty) == 0:
            messagebox.showerror("Błąd danych", "Nie udało się wyliczyć przyszłych dat. Sprawdź kolumnę z czasem i horyzont.")
            return None

        return OknoRegresorow(
            self.root,
            daty=self._przyszle_daty,
            wybrane=wybrane,
            nazwy=self._nazwy_regresorow,
            wartosci_docelowe=self._zapisane_wartosci_regresorow,
            on_save=self._uruchom_prognoze if uruchom_po_zapisie else self._odswiez_stan_regresorow,
            tekst_zatwierdz="Zatwierdź i uruchom" if uruchom_po_zapisie else "Zapisz",
            wymagaj_wszystkich=uruchom_po_zapisie,
        )

    def _zbierz_wartosci_regresorow(self, wybrane: list[str]) -> list[list[str]]:
        if not wybrane:
            return []
        if len(self._przyszle_daty) == 0:
            raise ValueError("Nie udało się wyliczyć przyszłych dat dla regresorów.")
        return [
            [self._zapisane_wartosci_regresorow.get((str(d.date()), lit), "") for lit in wybrane]
            for d in self._przyszle_daty
        ]

    def _czy_brakuje_regresorow(self, wybrane: list[str]) -> bool:
        return any(
            not self._zapisane_wartosci_regresorow.get((str(d.date()), lit), "").strip()
            for d in self._przyszle_daty
            for lit in wybrane
        )

    def _uruchom_analize(self) -> None:
        if self._trwa_obliczanie:
            return
        try:
            sciezka = rozwiaz_sciezke_pliku(self.zmienna_plik.get())
            czas, y, _ = waliduj_wybor_kolumn(self.zmienna_czas.get(), self.zmienna_y.get(), [])
            jednostka = wyodrebnij_kod_czestotliwosci(self.zmienna_czestotliwosc.get())
        except Exception as exc:
            messagebox.showerror("Niepoprawne dane", str(exc))
            return

        ostatni = self._ostatni_wynik if self.zmienna_analiza_po_prognozie.get() else None
        self._ustaw_stan_pracy(True, "Analizowanie szeregu czasowego...", "busy", "Analizuję...")
        threading.Thread(
            target=self._watek_analizy,
            args=(sciezka, czas, y, jednostka, ostatni),
            daemon=True,
        ).start()

    def _watek_analizy(
        self, sciezka: Path, czas: str, y: str, jednostka: str, ostatni: WynikPrognozy | None
    ) -> None:
        try:
            raport = wykonaj_analize(sciezka, czas, y, jednostka, ostatni_wynik=ostatni)
            self._kolejka.put(("analiza_ok", raport))
        except Exception as exc:
            self._kolejka.put(("blad", str(exc), traceback.format_exc()))

    def _uruchom_prognoze(self) -> None:
        if self._trwa_obliczanie:
            return
        try:
            sciezka = rozwiaz_sciezke_pliku(self.zmienna_plik.get())
            wybrane_reg = self._wybrane_kody_regresorow()
            czas, y, wybrane_reg = waliduj_wybor_kolumn(self.zmienna_czas.get(), self.zmienna_y.get(), wybrane_reg)
            jednostka = wyodrebnij_kod_czestotliwosci(self.zmienna_czestotliwosc.get())
            horyzont = waliduj_horyzont(self.zmienna_horyzont.get())
            model = wyodrebnij_nazwe_modelu(self.zmienna_model.get())
            self._odswiez_stan_regresorow()
            if wybrane_reg and self._czy_brakuje_regresorow(wybrane_reg):
                self._otworz_okno_regresorow(uruchom_po_zapisie=True)
                return
            wartosci_reg = self._zbierz_wartosci_regresorow(wybrane_reg)
        except Exception as exc:
            messagebox.showerror("Niepoprawne dane", str(exc))
            return

        self._ustaw_stan_pracy(True, f"Trenowanie modelu {model}...", "busy", "Przetwarzanie...")
        self._dopisz_log(f"\n=== Start prognozy: {sciezka.name} | model: {model} | horyzont: {horyzont} ===\n")
        threading.Thread(
            target=self._watek_obliczen,
            args=(sciezka, czas, y, wybrane_reg, jednostka, horyzont, model, wartosci_reg),
            daemon=True,
        ).start()

    def _watek_obliczen(
        self, sciezka: Path, czas: str, y: str, regresory: list[str], jednostka: str,
        horyzont: int, model: str, wartosci_reg: list[list[str]],
    ) -> None:
        strumien = _KolejkowyStrumien(self._kolejka)
        try:
            with contextlib.redirect_stdout(strumien), contextlib.redirect_stderr(strumien):
                wynik = wykonaj_prognoze(
                    sciezka, czas, y, regresory, jednostka, horyzont, model, wartosci_reg, generuj_wykres=False
                )
            self._kolejka.put(("sukces", wynik))
        except Exception as exc:
            self._kolejka.put(("blad", str(exc), traceback.format_exc()))

    def _przetwarzaj_kolejke(self) -> None:
        if self._zamknieto:
            return
        with contextlib.suppress(queue.Empty):
            while True:
                zdarzenie = self._kolejka.get_nowait()
                if zdarzenie[0] == "log":
                    self._dopisz_log(zdarzenie[1])
                elif zdarzenie[0] == "sukces":
                    self._obsluz_sukces(zdarzenie[1])
                elif zdarzenie[0] == "analiza_ok":
                    self._obsluz_analize(zdarzenie[1])
                elif zdarzenie[0] == "blad":
                    self._obsluz_blad(zdarzenie[1], zdarzenie[2])
        if not self._zamknieto:
            self.root.after(100, self._przetwarzaj_kolejke)

    def _obsluz_sukces(self, wynik: WynikPrognozy) -> None:
        try:
            from pliki_operacje import generowanie_wykresu

            strumien = _KolejkowyStrumien(self._kolejka)
            with contextlib.redirect_stdout(strumien), contextlib.redirect_stderr(strumien):
                generowanie_wykresu.zapisz_wykres(
                    wynik.df, wynik.prognoza, wynik.nazwa_modelu, wynik.horyzont, przedzial_ufnosci=wynik.przedzial_ufnosci
                )
            self._ostatni_wynik = wynik
            self.chk_analiza_po_prognozie.configure(state="normal")
            self._zaladuj_obraz_wykresu(wynik.sciezka_png)
            self._wypelnij_tabele_wynikow()
            self._wlacz_przyciski_wyniku(wynik)
            self.zmienna_podsumowania.set(f"Model: {wynik.nazwa_modelu} | Horyzont: {wynik.horyzont}")
            self._ustaw_stan_pracy(
                False, f"Gotowe! Zapisano {wynik.sciezka_xlsx.name} i {wynik.sciezka_png.name}.", "success", "Zakończono"
            )
            self.przelacznik_zakladek.wybierz("wykres")
        except Exception as exc:
            self._obsluz_blad(str(exc), traceback.format_exc())

    def _obsluz_analize(self, raport: str) -> None:
        self._ostatni_raport_analizy = raport
        self._ustaw_tekst_analizy(raport)
        self.przycisk_eksport_analizy.configure(state="normal")
        self._ustaw_stan_pracy(False, "Gotowe! Zakończono analizę szeregu.", "success", "Zakończono")
        self.przelacznik_zakladek.wybierz("analiza")

    def _eksportuj_analize_txt(self) -> None:
        if not self._ostatni_raport_analizy:
            return
        from pliki_operacje.analiza_szeregu import FOLDER_ZAPISU, zapisz_analize_txt

        FOLDER_ZAPISU.mkdir(parents=True, exist_ok=True)
        surowa_nazwa = self.zmienna_y.get().split("—")[-1].strip()
        nazwa_y = re.sub(r'[\\/:*?"<>|\s]+', "_", surowa_nazwa).strip("_") or "szereg"
        domyslna = f"analiza_{nazwa_y}.txt"
        sciezka = filedialog.asksaveasfilename(
            title="Zapisz raport analizy",
            initialdir=str(FOLDER_ZAPISU),
            initialfile=domyslna,
            defaultextension=".txt",
            filetypes=[("Plik tekstowy", "*.txt")],
        )
        if not sciezka:
            return
        try:
            zapisany = zapisz_analize_txt(self._ostatni_raport_analizy, Path(sciezka))
            self.zmienna_statusu.set(f"Zapisano raport: {zapisany.name}")
        except Exception as exc:
            messagebox.showerror("Błąd zapisu", str(exc))

    def _ustaw_tekst_analizy(self, tekst: str) -> None:
        self.pole_analizy.configure(state="normal")
        self.pole_analizy.delete("1.0", "end")
        self.pole_analizy.insert("1.0", tekst)
        self.pole_analizy.configure(state="disabled")

    def _obsluz_blad(self, komunikat: str, szczegoly: str) -> None:
        self._dopisz_log(f"\n[BŁĄD] {szczegoly}\n")
        self._ustaw_stan_pracy(False, "Wystąpił błąd podczas działania programu.", "error", "Błąd")
        messagebox.showerror("Błąd", komunikat)

    def _ustaw_stan_pracy(
        self, aktywny: bool, tekst_statusu: str, tryb_badge: str = "neutral", badge_tekst: str = "Gotowy"
    ) -> None:
        self._trwa_obliczanie = aktywny
        self.zmienna_statusu.set(tekst_statusu)
        self.status_badge.ustaw(badge_tekst, tryb_badge)
        stan = "disabled" if aktywny else "normal"
        self.przycisk_start.configure(state=stan)
        self.przycisk_analiza.configure(state=stan)
        self.pasek_postepu.start(12) if aktywny else self.pasek_postepu.stop()

    def _dopisz_log(self, tekst: str) -> None:
        self.pole_logow.configure(state="normal")
        self.pole_logow.insert("end", tekst)
        self.pole_logow.see("end")
        self.pole_logow.configure(state="disabled")

    def _wyczysc_logi(self) -> None:
        self.pole_logow.configure(state="normal")
        self.pole_logow.delete("1.0", "end")
        self.pole_logow.configure(state="disabled")

    def _zaladuj_obraz_wykresu(self, sciezka_png: Path) -> None:
        self._oryginalny_obraz = tk.PhotoImage(file=str(sciezka_png))
        self._ostatni_czynnik_skali = None
        self._dopasuj_podglad_wykresu()

    def _dopasuj_podglad_wykresu(self) -> None:
        if self._oryginalny_obraz is None:
            return
        szerokosc = max(self.ramka_wykresu.winfo_width() - 28, 480)
        wysokosc = max(self.ramka_wykresu.winfo_height() - 28, 280)
        czynnik = max(1, math.ceil(max(self._oryginalny_obraz.width() / szerokosc, self._oryginalny_obraz.height() / wysokosc)))
        if czynnik == self._ostatni_czynnik_skali and self._przeskalowany_obraz is not None:
            return
        self._ostatni_czynnik_skali = czynnik
        self._przeskalowany_obraz = self._oryginalny_obraz.subsample(czynnik, czynnik) if czynnik > 1 else self._oryginalny_obraz
        self.etykieta_wykresu.configure(image=self._przeskalowany_obraz, text="", bg=KOLORY["powierzchnia"])
        self.ramka_wykresu.configure(bg=KOLORY["powierzchnia"])

    def _wypelnij_tabele_wynikow(self) -> None:
        for wiersz_id in self.tabela_wynikow.get_children():
            self.tabela_wynikow.delete(wiersz_id)
        if self._ostatni_wynik is None:
            return

        tabela = zbuduj_tabele_podgladu(
            self._ostatni_wynik.df, self._ostatni_wynik.prognoza, self._ostatni_wynik.przedzial_ufnosci
        )
        granica = self._ostatni_wynik.df.index[-1]
        tylko_przyszlosc = self.zmienna_tylko_przyszlosc.get()
        kol_dolna = next((k for k in tabela.columns if k.startswith("Dolna granica")), None)
        kol_gorna = next((k for k in tabela.columns if k.startswith("Górna granica")), None)

        ostatni_iid = None
        for data, wiersz in tabela.iterrows():
            czy_przyszlosc = data > granica
            if tylko_przyszlosc and not czy_przyszlosc:
                continue
            wartosci = (
                str(data.date()) if hasattr(data, "date") else str(data),
                _formatuj_liczbe(wiersz.get("Wartość rzeczywista")),
                _formatuj_liczbe(wiersz.get("Predykcja")),
                _formatuj_liczbe(wiersz.get(kol_dolna)) if kol_dolna else "",
                _formatuj_liczbe(wiersz.get(kol_gorna)) if kol_gorna else "",
            )
            ostatni_iid = self.tabela_wynikow.insert("", "end", values=wartosci, tags=("przyszlosc",) if czy_przyszlosc else ())
        if ostatni_iid is not None:
            self.tabela_wynikow.see(ostatni_iid)

    def _wlacz_przyciski_wyniku(self, wynik: WynikPrognozy) -> None:
        self.zmienna_plikow_wynikowych.set(
            f"Zapisano: {wynik.sciezka_png.parent.name}/{wynik.sciezka_png.name}  |  "
            f"{wynik.sciezka_xlsx.parent.name}/{wynik.sciezka_xlsx.name}"
        )
        for przycisk in (self.przycisk_otworz_png, self.przycisk_otworz_xlsx, self.przycisk_otworz_folder):
            przycisk.configure(state="normal")

    def _otworz_wynik(self, tryb: str) -> None:
        if self._ostatni_wynik is None:
            return
        cel = (
            self._ostatni_wynik.sciezka_png
            if tryb == "png"
            else self._ostatni_wynik.sciezka_xlsx if tryb == "xlsx" else self._ostatni_wynik.sciezka_xlsx.parent
        )
        if not cel.exists():
            messagebox.showwarning("Brak pliku", f"Nie odnaleziono ścieżki: {cel}")
            return
        _otworz_w_systemie(cel)

    def _przy_zamknieciu(self) -> None:
        self._zamknieto = True
        self.root.destroy()


def uruchom_gui() -> None:
    """Tworzy główne okno i uruchamia pętlę zdarzeń Tkinter."""
    _wlacz_dpi_windows()
    root = tk.Tk()
    AplikacjaGUI(root)
    root.mainloop()


if __name__ == "__main__":
    uruchom_gui()
