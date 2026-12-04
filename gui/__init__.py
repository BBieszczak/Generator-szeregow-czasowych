__all__ = ["uruchom_gui"]


def __getattr__(name: str):
    """Leniwe ładowanie komponentów GUI."""
    if name == "uruchom_gui":
        from .aplikacja import uruchom_gui

        return uruchom_gui
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
