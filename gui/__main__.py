import sys

from pliki_operacje.sciezki import uruchom_w_venv_jesli_dostepne

from .aplikacja import uruchom_gui

if __name__ == "__main__":
    uruchom_w_venv_jesli_dostepne(["-m", "gui", *sys.argv[1:]])
    uruchom_gui()
