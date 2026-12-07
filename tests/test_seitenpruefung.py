"""werkzeuge/seitenpruefung.py: Inhaltsverzeichnis-Zeilen lesen, auch mit Teil-Praefix vor der Seitenzahl ("B 11",
"B2"), wie es Nachschlagewerke mit Seitenzaehlung je Teil drucken. Frueher war dort kein Eintrag auswertbar."""
import importlib.util
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("seitenpruefung", WURZEL / "werkzeuge" / "seitenpruefung.py")
sp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sp)


def test_seitenzahl_ohne_praefix_wie_bisher():
    """Ohne Praefix-Zaehlung bleibt "Anhang B 5" ein Eintrag "Anhang B" auf Seite 5."""
    inhalt, _ = sp.inhalt_lesen(["1.2 Beispielkunde ........ 17", "Anhang B 5"], praefix=False)
    assert sorted(inhalt.values()) == ["17", "5"]


def test_teil_praefix_mit_und_ohne_leerzeichen():
    zeilen = ["B1.1 Allgemeines ........... B2", "B1.2 Zusammensetzen von Kräften mit Angriffspunkt B 11",
              "Hinweise zur Benutzung ........ LI"]
    inhalt, _ = sp.inhalt_lesen(zeilen, praefix=True)
    assert sorted(inhalt.values()) == ["b11", "b2", "li"]


def test_praefix_nur_wenn_die_seiten_so_gezaehlt_sind():
    assert sp.mit_praefix(["B1", "B2", "C7", None, "C8"])
    assert not sp.mit_praefix(["1", "2", "iv", None, "C1"])


def test_vergleich_ohne_leerzeichen_und_gross_klein():
    assert sp.vergleichswert("B 11") == sp.vergleichswert("b11") == "b11"
