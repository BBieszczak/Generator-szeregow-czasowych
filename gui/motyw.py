from __future__ import annotations

import sys
import tkinter as tk
from collections.abc import Callable
from tkinter import font as tkfont
from tkinter import ttk

KOLORY: dict[str, str] = {
    "tlo_aplikacji": "#F0F4F9",
    "powierzchnia": "#FFFFFF",
    "powierzchnia_alt": "#F8FAFD",
    "powierzchnia_hover": "#E9EEF6",
    "obramowanie": "#DDE3EA",
    "obramowanie_pole": "#C4C7C5",
    "primary": "#0B57D0",
    "primary_hover": "#0842A0",
    "primary_pressed": "#062E6F",
    "primary_container": "#D3E3FD",
    "primary_container_hover": "#C2D7FA",
    "on_primary": "#FFFFFF",
    "on_primary_container": "#041E49",
    "tekst": "#1F1F1F",
    "tekst_drugorzedny": "#444746",
    "tekst_wylaczony": "#8E918F",
    "sukces": "#146C2E",
    "sukces_tlo": "#E6F4EA",
    "blad": "#B3261E",
    "blad_tlo": "#F9DEDC",
    "wylaczone_tlo": "#E3E5E8",
}

RODZINA_CZCIONKI = "Segoe UI" if sys.platform == "win32" else "Helvetica"


def czcionka(rozmiar: int, waga: str = "normal", rodzina: str | None = None) -> tuple[str, int, str]:
    """Zwraca krotkę czcionki spójną w całej aplikacji."""
    return (rodzina or RODZINA_CZCIONKI, rozmiar, waga)


def _tlo_rodzica(rodzic: tk.Misc) -> str:
    return rodzic.cget("bg") if isinstance(rodzic, (tk.Frame, tk.Tk, tk.Toplevel)) else KOLORY["powierzchnia"]


def _zaokraglony_prostokat(
    canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, promien: float, **kwargs
) -> int:
    """Rysuje gładki zaokrąglony prostokąt na Canvasie."""
    r = min(promien, max(x2 - x1, 2) / 2, max(y2 - y1, 2) / 2)
    punkty = [
        x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1,
        x2, y1 + r, x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2,
        x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2, x1, y2,
        x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(punkty, smooth=True, **kwargs)


def rysuj_ikone_aplikacji(rodzic: tk.Misc, rozmiar: int = 38) -> tk.Canvas:
    """Tworzy wektorową ikonę aplikacji w stylu Google Material 3."""
    canvas = tk.Canvas(rodzic, width=rozmiar, height=rozmiar, bg=_tlo_rodzica(rodzic), highlightthickness=0, bd=0)
    _zaokraglony_prostokat(
        canvas, 1, 1, rozmiar - 1, rozmiar - 1, promien=11, fill=KOLORY["primary_container"], outline=""
    )
    canvas.create_line(8, 26, 15, 20, 21, 22, fill=KOLORY["primary"], width=2.5, capstyle="round", joinstyle="round")
    canvas.create_line(21, 22, 30, 11, fill=KOLORY["primary"], width=2.5, dash=(3, 2), capstyle="round")
    for cx, cy in ((8, 26), (15, 20), (21, 22), (30, 11)):
        canvas.create_oval(
            cx - 2.3, cy - 2.3, cx + 2.3, cy + 2.3,
            fill=KOLORY["primary"], outline=KOLORY["primary_container"], width=1,
        )
    return canvas


class MaterialButton(tk.Canvas):
    """Przycisk w stylu Google Material 3 (pigułka z wariantami filled/tonal/outlined)."""

    def __init__(
        self,
        rodzic: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        variant: str = "filled",
        height: int = 36,
        width: int | None = None,
        state: str = "normal",
        font_size: int = 9,
        icon: str | None = None,
    ) -> None:
        self._font = czcionka(font_size, "bold" if variant == "filled" else "normal")
        self._tekst = text
        self._command = command
        self._variant = variant
        self._state = state
        self._icon = icon
        self._najechany = False
        self._wcisniety = False
        self._wysokosc = height

        if width is None:
            width = max(tkfont.Font(font=self._font).measure(text) + 34, 88)

        super().__init__(
            rodzic, width=width, height=height, bg=_tlo_rodzica(rodzic), highlightthickness=0, bd=0, takefocus=1
        )
        self._aktualizuj_kursor()
        self.bind("<Configure>", lambda _e: self._rysuj())
        self.bind("<Enter>", lambda _e: self._ustaw_interakcje(najechany=True))
        self.bind("<Leave>", lambda _e: self._ustaw_interakcje(najechany=False, wcisniety=False))
        self.bind("<ButtonPress-1>", lambda _e: self._state == "normal" and self._ustaw_interakcje(wcisniety=True))
        self.bind("<ButtonRelease-1>", self._przy_puszczeniu)
        self.bind("<Return>", lambda _e: self.invoke())
        self.bind("<space>", lambda _e: self.invoke())
        self._rysuj()

    def _aktualizuj_kursor(self) -> None:
        super().configure(cursor="hand2" if self._state == "normal" else "arrow")

    def _ustaw_interakcje(self, najechany: bool | None = None, wcisniety: bool | None = None) -> None:
        if najechany is not None:
            self._najechany = najechany
        if wcisniety is not None:
            self._wcisniety = wcisniety
        self._rysuj()

    def _kolory_stanu(self) -> tuple[str, str, str]:
        if self._state == "disabled":
            if self._variant == "outlined":
                return KOLORY["powierzchnia"], KOLORY["obramowanie"], KOLORY["tekst_wylaczony"]
            return KOLORY["wylaczone_tlo"], "", KOLORY["tekst_wylaczony"]
        if self._variant == "filled":
            bg = KOLORY["primary_pressed"] if self._wcisniety else KOLORY["primary_hover"] if self._najechany else KOLORY["primary"]
            return bg, "", KOLORY["on_primary"]
        if self._variant == "tonal":
            bg = KOLORY["primary_container_hover"] if (self._wcisniety or self._najechany) else KOLORY["primary_container"]
            return bg, "", KOLORY["on_primary_container"]
        bg = KOLORY["powierzchnia_hover"] if (self._najechany or self._wcisniety) else KOLORY["powierzchnia"]
        return bg, KOLORY["primary"] if self._najechany else KOLORY["obramowanie_pole"], KOLORY["primary"]

    def _rysuj(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), int(self["width"]), 40)
        h = max(self.winfo_height(), self._wysokosc, 24)
        wypelnienie, obrys, kolor_tekstu = self._kolory_stanu()
        _zaokraglony_prostokat(
            self, 1, 1, w - 1, h - 1, promien=h / 2, fill=wypelnienie, outline=obrys, width=1 if obrys else 0
        )
        if self._icon in ("up", "down"):
            cx, cy = w / 2, h / 2
            dy = -4 if self._icon == "up" else 4
            self.create_line(
                cx - 6, cy - dy / 2, cx, cy + dy, cx + 6, cy - dy / 2,
                fill=kolor_tekstu, width=2.4, capstyle="round", joinstyle="round",
            )
        else:
            self.create_text(w / 2, h / 2, text=self._tekst, fill=kolor_tekstu, font=self._font)

    def _przy_puszczeniu(self, event: tk.Event) -> None:
        byl_wcisniety = self._wcisniety
        self._ustaw_interakcje(wcisniety=False)
        if (
            byl_wcisniety
            and self._state == "normal"
            and 0 <= event.x <= self.winfo_width()
            and 0 <= event.y <= self.winfo_height()
        ):
            self.invoke()

    def invoke(self) -> None:
        if self._state == "normal" and self._command is not None:
            self._command()

    def configure(self, cnf=None, **kw):
        przerysuj = False
        if "state" in kw:
            self._state = str(kw.pop("state"))
            self._aktualizuj_kursor()
            przerysuj = True
        if "text" in kw:
            self._tekst = str(kw.pop("text"))
            przerysuj = True
        if "command" in kw:
            self._command = kw.pop("command")
        wynik = super().configure(cnf, **kw) if (cnf or kw) else None
        if przerysuj:
            self._rysuj()
        return wynik

    config = configure

    def cget(self, key: str):
        if key == "state":
            return self._state
        if key == "text":
            return self._tekst
        return super().cget(key)


class MaterialStepper(tk.Frame):
    """Pole liczbowe z wyraźnymi przyciskami strzałek w stylu Material 3."""

    def __init__(
        self,
        rodzic: tk.Misc,
        textvariable: tk.StringVar,
        minimum: int = 1,
        maksimum: int = 240,
        command: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(rodzic, bg=_tlo_rodzica(rodzic))
        self._var, self._min, self._max, self._command = textvariable, minimum, maksimum, command

        self.columnconfigure(0, weight=1)
        self.pole = ttk.Entry(self, textvariable=textvariable, style="Material.TEntry", justify="center")
        self.pole.grid(row=0, column=0, sticky="ew")

        self.przycisk_dol = MaterialButton(
            self, text="", icon="down", variant="tonal", height=32, width=38, command=lambda: self._zmien(-1)
        )
        self.przycisk_dol.grid(row=0, column=1, padx=(6, 4))
        self.przycisk_gora = MaterialButton(
            self, text="", icon="up", variant="tonal", height=32, width=38, command=lambda: self._zmien(1)
        )
        self.przycisk_gora.grid(row=0, column=2)

        self.pole.bind("<Up>", lambda _e: self._zmien(1))
        self.pole.bind("<Down>", lambda _e: self._zmien(-1))
        if command is not None:
            self.pole.bind("<FocusOut>", lambda _e: command())
            self.pole.bind("<Return>", lambda _e: command())

    def _zmien(self, krok: int) -> None:
        try:
            obecna = int(self._var.get().strip())
        except ValueError:
            obecna = self._min
        self._var.set(str(max(self._min, min(self._max, obecna + krok))))
        if self._command is not None:
            self._command()


class StatusBadge(tk.Canvas):
    """Pigułka statusu w stylu Material 3."""

    _TRYBY: dict[str, tuple[str, str, str]] = {
        "neutral": (KOLORY["powierzchnia_hover"], KOLORY["tekst_drugorzedny"], KOLORY["tekst_drugorzedny"]),
        "busy": (KOLORY["primary_container"], KOLORY["primary"], KOLORY["on_primary_container"]),
        "success": (KOLORY["sukces_tlo"], KOLORY["sukces"], KOLORY["sukces"]),
        "error": (KOLORY["blad_tlo"], KOLORY["blad"], KOLORY["blad"]),
    }

    def __init__(self, rodzic: tk.Misc, tekst: str = "Gotowy") -> None:
        self._font = czcionka(8, "bold")
        super().__init__(rodzic, width=150, height=28, bg=_tlo_rodzica(rodzic), highlightthickness=0, bd=0)
        self.ustaw(tekst, "neutral")

    def ustaw(self, tekst: str, tryb: str = "neutral") -> None:
        tryb = tryb if tryb in self._TRYBY else "neutral"
        szerokosc = max(tkfont.Font(font=self._font).measure(tekst) + 34, 96)
        super().configure(width=szerokosc)
        self.delete("all")
        tlo, kropka, kolor_tekstu = self._TRYBY[tryb]
        _zaokraglony_prostokat(self, 1, 1, szerokosc - 1, 27, promien=13, fill=tlo, outline="")
        self.create_oval(10, 10, 18, 18, fill=kropka, outline="")
        self.create_text(24, 14, text=tekst, fill=kolor_tekstu, font=self._font, anchor="w")


class MaterialCard(tk.Frame):
    """Biała karta Material 3 z subtelną ramką tonalną i opcjonalnym numerem kroku."""

    def __init__(self, rodzic: tk.Misc, tytul: str = "", krok: str | None = None, podtytul: str = "") -> None:
        super().__init__(
            rodzic, bg=KOLORY["powierzchnia"], highlightthickness=1, highlightbackground=KOLORY["obramowanie"], bd=0
        )
        self.columnconfigure(0, weight=1)
        wiersz = 0
        if tytul:
            naglowek = tk.Frame(self, bg=KOLORY["powierzchnia"])
            naglowek.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 6))
            if krok is not None:
                badge = tk.Canvas(naglowek, width=22, height=22, bg=KOLORY["powierzchnia"], highlightthickness=0)
                badge.pack(side="left", padx=(0, 8))
                badge.create_oval(1, 1, 21, 21, fill=KOLORY["primary_container"], outline="")
                badge.create_text(11, 11, text=krok, fill=KOLORY["on_primary_container"], font=czcionka(8, "bold"))
            tk.Label(
                naglowek, text=tytul, bg=KOLORY["powierzchnia"], fg=KOLORY["tekst"], font=czcionka(10, "bold")
            ).pack(side="left")
            if podtytul:
                tk.Label(
                    naglowek, text=podtytul, bg=KOLORY["powierzchnia"], fg=KOLORY["tekst_drugorzedny"], font=czcionka(8)
                ).pack(side="right")
            wiersz = 1

        self.tresc = tk.Frame(self, bg=KOLORY["powierzchnia"])
        self.tresc.grid(row=wiersz, column=0, sticky="nsew", padx=14, pady=(2, 12))
        self.rowconfigure(wiersz, weight=1)


class SegmentedTabs(tk.Frame):
    """Przełącznik zakładek w stylu Material 3 Segmented Button."""

    def __init__(self, rodzic: tk.Misc, opcje: list[tuple[str, str]], on_change: Callable[[str], None]) -> None:
        super().__init__(rodzic, bg=KOLORY["powierzchnia_hover"], padx=4, pady=4)
        self._on_change = on_change
        self._przyciski: dict[str, tk.Label] = {}
        self._aktywny = opcje[0][0] if opcje else ""

        for idx, (klucz, etykieta) in enumerate(opcje):
            lbl = tk.Label(self, text=etykieta, font=czcionka(9, "bold"), padx=14, pady=6, cursor="hand2")
            lbl.grid(row=0, column=idx, padx=(0 if idx == 0 else 3, 0))
            lbl.bind("<Button-1>", lambda _e, k=klucz: self.wybierz(k))
            self._przyciski[klucz] = lbl
        self._odswiez_wyglad()

    def wybierz(self, klucz: str) -> None:
        if klucz not in self._przyciski:
            return
        self._aktywny = klucz
        self._odswiez_wyglad()
        self._on_change(klucz)

    def _odswiez_wyglad(self) -> None:
        for klucz, lbl in self._przyciski.items():
            aktywny = klucz == self._aktywny
            lbl.configure(
                bg=KOLORY["powierzchnia"] if aktywny else KOLORY["powierzchnia_hover"],
                fg=KOLORY["primary"] if aktywny else KOLORY["tekst_drugorzedny"],
                highlightthickness=1 if aktywny else 0,
                highlightbackground=KOLORY["obramowanie"],
            )


def konfiguruj_styl_ttk(root: tk.Tk | tk.Toplevel) -> None:
    """Konfiguruje style widgetów ttk pod wytyczne Google Material Design 3."""
    root.configure(bg=KOLORY["tlo_aplikacji"])
    styl = ttk.Style(root)
    if "clam" in styl.theme_names():
        styl.theme_use("clam")

    styl.configure(".", font=czcionka(9), foreground=KOLORY["tekst"])
    styl.configure("TFrame", background=KOLORY["tlo_aplikacji"])
    styl.configure("Card.TFrame", background=KOLORY["powierzchnia"])
    styl.configure("TLabel", background=KOLORY["powierzchnia"], foreground=KOLORY["tekst"], font=czcionka(9))
    styl.configure("FieldLabel.TLabel", background=KOLORY["powierzchnia"], foreground=KOLORY["tekst_drugorzedny"], font=czcionka(9))
    styl.configure("Hint.TLabel", background=KOLORY["powierzchnia"], foreground=KOLORY["tekst_drugorzedny"], font=czcionka(8))
    styl.configure("Card.TCheckbutton", background=KOLORY["powierzchnia"], foreground=KOLORY["tekst"], font=czcionka(9))
    styl.map("Card.TCheckbutton", background=[("active", KOLORY["powierzchnia"])])

    styl.configure(
        "TCombobox",
        fieldbackground=KOLORY["powierzchnia_alt"], background=KOLORY["powierzchnia_hover"],
        foreground=KOLORY["tekst"], bordercolor=KOLORY["obramowanie_pole"],
        lightcolor=KOLORY["powierzchnia_alt"], darkcolor=KOLORY["powierzchnia_alt"],
        arrowcolor=KOLORY["tekst_drugorzedny"], arrowsize=16, padding=6,
    )
    styl.map(
        "TCombobox",
        bordercolor=[("focus", KOLORY["primary"])],
        fieldbackground=[("readonly", KOLORY["powierzchnia_alt"])],
        selectbackground=[("readonly", KOLORY["powierzchnia_alt"])],
        selectforeground=[("readonly", KOLORY["tekst"])],
    )

    styl.configure(
        "Material.TEntry",
        fieldbackground=KOLORY["powierzchnia_alt"], foreground=KOLORY["tekst"],
        bordercolor=KOLORY["obramowanie_pole"], padding=5,
    )
    styl.map("Material.TEntry", bordercolor=[("focus", KOLORY["primary"])])

    styl.configure(
        "Material.Horizontal.TProgressbar",
        troughcolor=KOLORY["primary_container"], background=KOLORY["primary"],
        bordercolor=KOLORY["primary_container"], lightcolor=KOLORY["primary"],
        darkcolor=KOLORY["primary"], thickness=5,
    )
    styl.configure(
        "Material.Treeview",
        background=KOLORY["powierzchnia"], fieldbackground=KOLORY["powierzchnia"],
        foreground=KOLORY["tekst"], bordercolor=KOLORY["obramowanie"], rowheight=28, font=czcionka(9),
    )
    styl.configure(
        "Material.Treeview.Heading",
        background=KOLORY["tlo_aplikacji"], foreground=KOLORY["tekst_drugorzedny"],
        bordercolor=KOLORY["obramowanie"], relief="flat", font=czcionka(9, "bold"), padding=(8, 6),
    )
    styl.map(
        "Material.Treeview",
        background=[("selected", KOLORY["primary_container"])],
        foreground=[("selected", KOLORY["on_primary_container"])],
    )
    styl.map("Material.Treeview.Heading", background=[("active", KOLORY["powierzchnia_hover"])])

    for nazwa in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        styl.configure(
            nazwa,
            background=KOLORY["powierzchnia_hover"], troughcolor=KOLORY["powierzchnia"],
            bordercolor=KOLORY["powierzchnia"], arrowcolor=KOLORY["tekst_drugorzedny"],
        )
