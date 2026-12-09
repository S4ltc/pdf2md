"""Zeichenkorrektur (zeichen.py): Umlaut-Leerzeichen, falsche Grossbuchstaben-Akzente, Symbol-/Wingdings-Schriften und
Texte in Mac-Roman statt Windows-1252. Die PDFium-Aufrufe werden durch eine nachgebaute Textseite ersetzt, so laesst
sich genau festlegen, welches Zeichen erzeugt ist, zu welcher Schrift es gehoert und wo es steht."""

import unicodedata

import pytest

import pdf2md as p
import zeichen


class Seite:
    """Nachgebaute PDFium-Textseite: Liste von Zeichen mit Schrift, 'erzeugt' (von PDFium eingefuegtes Leerzeichen),
    Rahmen und 'ausgelassen' (liefert get_text_range nicht)."""

    def __init__(self, text: str, schrift: str = "Cambria", erzeugt=(), schriften=None, rahmen=None, ausgelassen=()):
        self.zeichen = [{"c": c, "gen": k in erzeugt, "font": (schriften or {}).get(k, schrift),
                         "box": (rahmen or {}).get(k, (float(k), float(k) + 1, 0.0, 10.0)), "weg": k in ausgelassen}
                        for k, c in enumerate(text)]

    def count_chars(self) -> int:
        return len(self.zeichen)


class RawNachbau:
    @staticmethod
    def FPDFText_GetUnicode(tp, k):
        return ord(tp.zeichen[k]["c"])

    @staticmethod
    def FPDFText_IsGenerated(tp, k):
        return 1 if tp.zeichen[k]["gen"] else 0

    @staticmethod
    def FPDFText_GetFontInfo(tp, k, puffer, laenge, flags):
        name = tp.zeichen[k]["font"].encode("latin-1")
        puffer.value = name
        return len(name) + 1

    @staticmethod
    def FPDFText_GetCharBox(tp, k, links, rechts, unten, oben):
        links.value, rechts.value, unten.value, oben.value = tp.zeichen[k]["box"]
        return 1

    @staticmethod
    def FPDFText_GetTextIndexFromCharIndex(tp, k):
        return -1 if tp.zeichen[k]["weg"] else k


@pytest.fixture(autouse=True)
def nachbau(monkeypatch):
    monkeypatch.setattr(zeichen, "raw", RawNachbau)


def korrigiert(seite: Seite, korrektur: zeichen.Korrektur | None = None) -> str:
    k = korrektur or zeichen.Korrektur()
    return unicodedata.normalize("NFC", zeichen.zeichen_lesen(seite, 0, seite.count_chars(), k.korrektur(seite)))


def leerzeichen_nach(text: str, vor: str) -> set[int]:
    """Index des Leerzeichens direkt hinter dem ersten Vorkommen von vor."""
    return {text.index(vor) + len(vor)}


class TestUmlautLeerzeichen:
    def test_erzeugtes_leerzeichen_nach_trema_faellt_weg(self):
        text = "fu\u0308 r die Pru\u0308 fung"
        erzeugt = leerzeichen_nach(text, "fu\u0308") | leerzeichen_nach(text, "Pru\u0308")
        assert korrigiert(Seite(text, erzeugt=erzeugt)) == "für die Prüfung"

    def test_echtes_leerzeichen_bleibt(self):
        assert korrigiert(Seite("Menu\u0308 aus")) == "Menü aus"          # nicht erzeugt: steht so im PDF

    def test_vor_grossbuchstaben_bleibt_es(self):
        text = "Mu\u0308 Nord"
        assert korrigiert(Seite(text, erzeugt=leerzeichen_nach(text, "Mu\u0308"))) == "Mü Nord"

    def test_formelakzente_bleiben_unberuehrt(self):
        """Q-Punkt und u-Strich: dort ist das Leerzeichen echt ("Q\u0307 Wärmestrom", "ū werden")."""
        text = "Q\u0307 waerme und u\u0304 werden"
        erzeugt = leerzeichen_nach(text, "Q\u0307") | leerzeichen_nach(text, "u\u0304")
        assert korrigiert(Seite(text, erzeugt=erzeugt)) == unicodedata.normalize("NFC", text)

    def test_franzoesisches_a_mit_akzent_bleibt(self):
        text = "Soudage a\u0300 l'arc"
        assert korrigiert(Seite(text, erzeugt=leerzeichen_nach(text, "a\u0300"))) == "Soudage à l'arc"

    def test_falscher_grossbuchstaben_akzent(self):
        text = "aller Aǆ nderungen, Oǆ sterreich, EƵ preuve"
        erzeugt = leerzeichen_nach(text, "Aǆ") | leerzeichen_nach(text, "Oǆ") | leerzeichen_nach(text, "EƵ")
        assert korrigiert(Seite(text, erzeugt=erzeugt)) == "aller Änderungen, Österreich, Épreuve"

    def test_statistik(self):
        text = "fu\u0308 r"
        k = zeichen.Korrektur()
        korrigiert(Seite(text, erzeugt=leerzeichen_nach(text, "fu\u0308")), k)
        assert k.statistik() == {"akzente": 1}
        assert "1 Akzentfehler" in zeichen.statistik_text(k.statistik())


class TestSymbolschriften:
    def test_symbol(self):
        assert korrigiert(Seite("\uf061 = 5\uf0b0, \uf0b7 Punkt", schrift="SymbolMT")) == "α = 5°, • Punkt"

    def test_wingdings(self):
        assert korrigiert(Seite("ja \uf06f nein \uf06f \uf0e0 weiter", schrift="Wingdings-Regular")) == \
            "ja □ nein □ → weiter"

    def test_aufzaehlungsstrich_der_normen(self):
        """U+F8E7 (Pfeil-Verlaengerer der Symbol-Schrift) steht in Normen als Aufzaehlungsstrich."""
        assert korrigiert(Seite("\uf8e7 Teil 1\n\uf0be Teil 2", schrift="Symbol")) == "— Teil 1\n— Teil 2"

    def test_andere_schrift_bleibt(self):
        """Ein Zeichen aus dem privaten Bereich einer unbekannten Schrift ist nicht sicher zu deuten."""
        assert korrigiert(Seite("x \uf061 y", schrift="Arial")) == "x \uf061 y"

    def test_verdacht_am_text(self):
        assert zeichen.verdaechtig("• \uf0b7 Text") and not zeichen.verdaechtig("normaler Text für alle")


def ueber(text: str, akzent_vor_basis: dict[int, int]) -> dict[int, tuple]:
    """Rahmen: Akzent k liegt genau ueber dem Grundbuchstaben b (wie in LaTeX-PDFs mit OT1-Schrift)."""
    return {k: (b + 0.2, b + 0.8, 8.0, 12.0) for k, b in akzent_vor_basis.items()}


class TestGetrennteAkzente:
    """LaTeX (OT1) und manche Satzprogramme setzen Akzente als eigene Glyphe ueber den Buchstaben: PDFium liefert
    "Dvoˇrák", "Mu¨ller", "Jose´". Liegt der Akzent auf dem Nachbarbuchstaben, wird er zum kombinierenden Zeichen."""

    @pytest.mark.parametrize("text, akzent, basis, soll", [
        ("Dvoˇrák", 3, 4, "Dvořák"), ("Mu¨ller", 2, 1, "Müller"), ("Jose´ und", 4, 3, "José und"),
        ("Lefe`vre", 4, 3, "Lefèvre"), ("Franc¸ois", 5, 4, "François"), ("Gron˜a", 4, 3, "Groña"),
        ("Kacˇka", 3, 2, "Kačka"), ("Nu´ñez", 2, 1, "Núñez"), ("Anˇ", 2, 1, "Aň")])
    def test_akzent_ueber_dem_nachbarn(self, text, akzent, basis, soll):
        seite = Seite(text, schrift="CMR10", rahmen=ueber(text, {akzent: basis}))
        assert zeichen.verdaechtig(text)
        assert korrigiert(seite) == soll

    def test_akzent_neben_dem_buchstaben_bleibt(self):
        """Ein Akzent, der nicht ueber einem Buchstaben steht, ist ein echtes Zeichen (Apostroph-Ersatz, Zitat)."""
        assert korrigiert(Seite("Rock´n´Roll und a¨b", schrift="Arial")) == "Rock´n´Roll und a¨b"

    def test_formelschrift_bleibt(self):
        """Mathe-Kursiv (CMMI): x-Dach und x-Strich behandelt der Formelsatz, nicht die Zeichenkorrektur."""
        text = "xˆ und y˜"
        seite = Seite(text, schrift="CMMI10", rahmen=ueber(text, {1: 0, 7: 6}))
        assert korrigiert(seite) == text

    def test_kein_mac_roman_hinweis(self):
        """"c¸o" sieht aus wie Mac-Roman ("f¸r" = für); liegt die Cedille auf dem c, ist es ein echtes ç. Sonst wuerde die
        Schrift umkodiert und das "ß" daneben zu "§"."""
        text = "Franc¸ois, Franc¸aise, garc¸on, lec¸on, Fac¸ade, Groß"
        rahmen = ueber(text, {i: i - 1 for i, c in enumerate(text) if c == "¸"})
        seite = Seite(text, schrift="NimbusRomNo9L-Regu", rahmen=rahmen)    # Times aus LaTeX, keine Formelschrift
        k = zeichen.Korrektur()
        k.lernen(seite)
        assert korrigiert(seite, k) == "François, Française, garçon, leçon, Façade, Groß"

    @pytest.mark.parametrize("text, k", [("Muster´sche Kraft", 6), ("von 0˚bei", 5)])
    def test_zeichen_am_rand_des_nachbarn_bleibt(self, text, k):
        """Apostroph als Akut ("Muster´sche") oder Gradzeichen als Ring ("0˚bei") ragt nur an den Rand des
        Buchstabens daneben; ein echter Akzent sitzt mittig darueber (gemessen an zwei Lehrbuechern)."""
        rahmen = {k: (k + 0.75, k + 1.3, 8.0, 12.0)}            # Mitte 1,025: im linken Rand des Buchstabens k+1
        assert korrigiert(Seite(text, schrift="Times", rahmen=rahmen)) == text

    def test_strich_ueber_schmalem_kursivbuchstaben(self):
        """¯ ˜ ˙ ueber f, l, d sitzen in Kursivschrift am Rand; sie gehoeren trotzdem dazu ("f̄", "l̃", "ḋ")."""
        text = "bei ¯f und ˜l"
        rahmen = {4: (4.75, 5.3, 8.0, 12.0), 11: (11.75, 12.3, 8.0, 12.0)}
        assert korrigiert(Seite(text, schrift="Times", rahmen=rahmen)) == "bei f̄ und l̃"

    def test_ogonek_bleibt(self):
        """Ein Lehrbuch mit falsch kodierter Schrift setzt "α" als "˛" ueber den Nachbarn ("αN" wurde "N̨")."""
        assert korrigiert(Seite("˛N und", schrift="Times", rahmen=ueber("˛N und", {0: 1}))) == "˛N und"

    def test_ohne_punkt_i(self):
        """TeX setzt den Akzent auf das punktlose i (\\'{\\i})."""
        assert korrigiert(Seite("Mart´ınez", schrift="CMR10", rahmen=ueber("Mart´ınez", {4: 5}))) == "Martínez"

    def test_statistik(self):
        k = zeichen.Korrektur()
        korrigiert(Seite("Dvoˇrák", schrift="CMR10", rahmen=ueber("Dvoˇrák", {3: 4})), k)
        assert k.statistik() == {"akzente": 1}


def formelzeile(text: str, x: dict[int, float], akzente: dict[int, int], erzeugt=()) -> Seite:
    """Zeile aus einem Formelsatz mit MathTime (gemessen an einem Lehrbuch): Buchstaben in Times, das Trema in der
    Symbolschrift MTSY. PDFium liefert es nicht neben seinem Buchstaben, sondern hinter dem Wort, mit erzeugten
    Leerzeichen davor und danach ("Fullh ¨ ohe ¨"). x: linker Rand je Buchstabe, akzente: Trema -> Buchstabe darunter."""
    rahmen = {k: (links, links + 1, 0.0, 7.0) for k, links in x.items()}
    rahmen.update({k: (x[b] + 0.2, x[b] + 0.8, 7.5, 8.5) for k, b in akzente.items()})
    return Seite(text, schrift="Times-Roman", schriften={k: "MTSYN75" for k in akzente}, rahmen=rahmen,
                 erzeugt=erzeugt)


class TestTremaInFormeln:
    """Trema in der Mathe-Schrift ueber einem Buchstaben der Textschrift, im Zeichenstrom nicht daneben: Woerter in
    Formeln ("Oberfla¨che" im Bruch). Es gehoert zu dem Buchstaben, ueber dem es raeumlich liegt."""

    def test_bruch_mit_umlauten(self):
        text = "Fullh ¨ ohe ¨ = 1"
        #       F    u    l    l    h    o    h    e    =     1
        x = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 8: 5, 9: 6, 10: 7, 14: 10, 16: 12}
        seite = formelzeile(text, {k: float(v) for k, v in x.items()}, {6: 1, 12: 8}, erzeugt={5, 7, 11, 13, 15})
        assert zeichen.verdaechtig(text)
        assert korrigiert(seite) == "Füllhöhe = 1"

    def test_am_zeilenende(self):
        text = "Volumen\nOberflache ¨\nin"
        x = {k: float(k) for k, c in enumerate(text) if c.isalpha()}
        seite = formelzeile(text, x, {19: 14}, erzeugt={18})
        assert zeichen.verdaechtig(text)
        assert korrigiert(seite) == "Volumen\nOberfläche\nin"

    def test_einzelne_variable_bleibt(self):
        """Ein einzelner Buchstabe ist eine Formelvariable (zweite Ableitung), kein Wort."""
        text = "a ¨ = 0"
        seite = formelzeile(text, {0: 0.0, 4: 3.0, 6: 5.0}, {2: 0}, erzeugt={1, 3})
        assert korrigiert(seite) == text

    def test_buchstabe_in_matheschrift_bleibt(self):
        """Liegt der Buchstabe selbst in einer Mathe-Schrift (CMMI), behandelt der Formelsatz den Akzent."""
        text = "uvw ¨"
        seite = formelzeile(text, {0: 0.0, 1: 1.0, 2: 2.0}, {4: 0}, erzeugt={3})
        for k in range(3):
            seite.zeichen[k]["font"] = "CMMI10"
        assert korrigiert(seite) == text

    def test_nicht_ueber_dem_buchstaben_bleibt(self):
        """Ein Trema auf Hoehe der Zeile (nicht darueber) ist ein echtes Zeichen."""
        text = "Oberflache ¨"
        x = {k: float(k) for k, c in enumerate(text) if c.isalpha()}
        seite = formelzeile(text, x, {11: 6}, erzeugt={10})
        seite.zeichen[11]["box"] = (6.2, 6.8, 2.0, 3.0)
        assert korrigiert(seite) == text


def toc_zeile(wort: str, punkte: int, vokal: int) -> tuple[str, Seite]:
    """Inhaltsverzeichniszeile einer LaTeX-Schrift (gemessen an einem Lehrbuch): das Trema steht im Zeichenstrom ganz
    hinten, hinter Fuellpunkten und Seitenzahl ("Prufung . . . . 12 ¨"), raeumlich aber ueber dem Vokal im Wort."""
    text = "3.1 " + wort + " " + ". " * punkte + "12 ¨"
    u = 4 + vokal
    rahmen = {len(text) - 1: (u + 0.2, u + 0.8, 10.5, 11.5)}
    return text, Seite(text, schrift="CMR12", rahmen=rahmen, erzeugt={len(text) - 2})


class TestTremaImInhaltsverzeichnis:
    def test_trema_hinter_fuellpunkten(self):
        text, seite = toc_zeile("Prufung der Beispiele", 25, 2)
        assert len(text) - text.index("u") > zeichen.UMLAUT_FENSTER
        assert zeichen.verdaechtig(text)
        assert korrigiert(seite) == "3.1 Prüfung der Beispiele " + ". " * 25 + "12"

    def test_ohne_fuellpunkte_gilt_das_fenster(self):
        """Nur Fuellpunkte heben die Grenze auf; ohne sie bleibt ein weit entferntes Trema stehen."""
        text, seite = toc_zeile("Prufung der Beispiele und noch viel mehr Text dahinter", 0, 2)
        assert len(text) - text.index("u") > zeichen.UMLAUT_FENSTER
        assert korrigiert(seite) == text

    def test_nicht_ueber_die_zeile_hinaus(self):
        """Der Vokal wird nur in derselben Zeile gesucht, nicht im Eintrag darueber."""
        text, seite = toc_zeile("Muster", 25, 1)
        vorher = "1.1 Grundlagen\n"
        rahmen = {k + len(vorher): r for k, r in ((k, z["box"]) for k, z in enumerate(seite.zeichen))}
        u = vorher.index("a")                                           # das "a" in "Grundlagen" ...
        rahmen[len(vorher) + len(text) - 1] = (u + 0.2, u + 0.8, 10.5, 11.5)   # ... liegt unter dem Trema
        for k in range(len(vorher), len(vorher) + len(text) - 1):
            rahmen[k] = (float(k) + 100, float(k) + 101, 0.0, 10.0)    # die TOC-Zeile liegt woanders
        seite = Seite(vorher + text, schrift="CMR12", rahmen=rahmen, erzeugt={len(vorher) + len(text) - 2})
        assert korrigiert(seite) == vorher + text


MACROMAN_TEXT = ("Die Europ‰ische Norm gilt f¸r St‰hle. Die Pr¸fung muss durchgef¸hrt werden, "
                 "Ñharmonisierte Normì und Schweiﬂnaht ó nur so.")


class TestMacRoman:
    def lernen(self, seite: Seite) -> zeichen.Korrektur:
        k = zeichen.Korrektur()
        k.lernen(seite)
        return k

    def test_umkodiert(self):
        seite = Seite(MACROMAN_TEXT, schrift="Arial")
        k = self.lernen(seite)
        assert k.macroman_schrift("Arial")
        assert korrigiert(seite, k) == ("Die Europäische Norm gilt für Stähle. Die Prüfung muss durchgeführt werden, "
                                        "„harmonisierte Norm“ und Schweißnaht — nur so.")

    def test_zerlegte_fl_ligatur_ist_ein_sz(self):
        """PDFium zerlegt das Mac-Roman-"ﬂ" (= ß) in f + l mit gleichem Rahmen; ein echtes "fl" hat zwei Rahmen."""
        text = "Die Europ‰ische Norm f¸r St‰hle und Pr¸fung: Schweifl und Oberfl‰che"
        f = text.index("Schweifl") + len("Schwei")
        rahmen = {f: (50.0, 55.0, 0.0, 10.0), f + 1: (50.0, 55.0, 0.0, 10.0)}   # f und l aus einer Glyphe
        seite = Seite(text, schrift="Arial", rahmen=rahmen)
        erg = korrigiert(seite, self.lernen(seite))
        assert "Schweiß und Oberfläche" in erg

    def test_formelschrift_mit_dach_akzent_bleibt(self):
        """In TeX-Schriften ist "ˆ" das Dach ueber einer Variablen (xˆ, Gˆw), keine Kodierungspanne."""
        seite = Seite("Gˆw und Gˆw sowie xˆa, yˆb, zˆc und aˆbc", schrift="CMR10")
        k = self.lernen(seite)
        assert not k.macroman_schrift("CMR10")
        assert korrigiert(seite, k) == "Gˆw und Gˆw sowie xˆa, yˆb, zˆc und aˆbc"

    def test_schrift_mit_echten_umlauten_bleibt(self):
        seite = Seite(MACROMAN_TEXT + " Und hier ein echtes für.", schrift="Arial")
        assert not self.lernen(seite).macroman_schrift("Arial")

    def test_zu_wenig_hinweise(self):
        seite = Seite("Nur ein f¸r hier.", schrift="Arial")
        assert not self.lernen(seite).macroman_schrift("Arial")

    def test_andere_schrift_auf_der_seite_bleibt(self):
        text = MACROMAN_TEXT + " ‰"
        schriften = {len(text) - 1: "Times"}                   # das Promille-Zeichen gehoert zu einer anderen Schrift
        seite = Seite(text, schrift="Arial", schriften=schriften)
        assert korrigiert(seite, self.lernen(seite)).endswith(" ‰")


class TestDoppeltGedruckt:
    BLOCK = "Werkstoff Dichte\nStahl 7,85 g/cm3\nKupfer 8,96 g/cm3\nAluminium 2,70 g/cm3\n"

    def seite(self, kopie_gleiche_stelle=True):
        """Ein Block, danach dieselbe Zeichenfolge noch einmal: an denselben Positionen (doppelte Inhaltsebene) oder
        an anderen (echte Wiederholung im Text)."""
        text = self.BLOCK + self.BLOCK
        n = len(self.BLOCK)
        rahmen = {n + k: (float(k), float(k) + 1, 0.0, 10.0) for k in range(n)} if kopie_gleiche_stelle else {}
        return Seite(text, rahmen=rahmen)

    def test_verdacht(self):
        assert zeichen.doppelte_zeilen(self.BLOCK * 2)
        assert not zeichen.doppelte_zeilen(self.BLOCK + "Ganz anderer Text\nmit neuen Zeilen\nund noch mehr\nEnde")

    def test_kopie_an_derselben_stelle_faellt_weg(self):
        k = zeichen.Korrektur()
        assert korrigiert(self.seite(), k).strip() == self.BLOCK.strip()
        assert k.statistik()["doppelt"] == len(self.BLOCK.replace("\n", "").replace(" ", ""))

    def test_doppelte_formelzeichen(self):
        """Cambria Math: jede Kursivglyphe steht zweimal an derselben Stelle ("𝑁𝑁1,Ed" statt "𝑁1,Ed"). PDFium liefert
        Zeichen ausserhalb der Basisebene als zwei UTF-16-Haelften, die Kopie hat denselben Rahmen."""
        n, theta = "\U0001d441", "\U0001d703"
        assert zeichen.doppelt_verdacht(f"= 0,5{n}{n} sin {theta}{theta}")

        def haelften(z: str) -> str:
            b = z.encode("utf-16-le")
            return "".join(chr(int.from_bytes(b[i:i + 2], "little")) for i in range(0, len(b), 2))

        text = "N = " + haelften(n) * 2 + haelften(theta) * 2 + "1,Ed"
        rahmen = {k: (4.0, 5.0, 0.0, 10.0) for k in range(4, 8)} | {k: (6.0, 7.0, 0.0, 10.0) for k in range(8, 12)}
        assert korrigiert(Seite(text, rahmen=rahmen)) == f"N = {n}{theta}1,Ed"

    def test_aufgeloeste_ligatur_ist_keine_kopie(self):
        """Regression: PDFium loest "ﬃ" in f, f, i mit demselben Rahmen auf; das zweite f ist keine Kopie."""
        zusatz = "Effizienz der Anlage\n"
        text = self.BLOCK + self.BLOCK + zusatz
        n = len(self.BLOCK)
        rahmen = {n + k: (float(k), float(k) + 1, 0.0, 10.0) for k in range(n)}
        f = 2 * n + 1                                              # "E|ffi|zienz": f, f, i aus einer Glyphe
        rahmen.update({f + i: (500.0, 505.0, 0.0, 10.0) for i in range(3)})
        assert korrigiert(Seite(text, rahmen=rahmen)).endswith("Effizienz der Anlage\n")

    def test_zwei_verschiedene_texte_uebereinander_bleiben(self):
        """Regression: eine korrigierte Fassung ueber der alten; nur ein Teil der Zeichen deckt sich. Beide Zeilen
        bleiben vollstaendig, statt dass aus der zweiten Buchstabensalat wird."""
        alt, neu = "Die Gitterparameter sind Winkel\n", "Die Gittergroessen sind Kanten\n"
        text = self.BLOCK + self.BLOCK + alt + neu
        n = len(self.BLOCK)
        rahmen = {n + k: (float(k), float(k) + 1, 0.0, 10.0) for k in range(n)}
        a = 2 * n
        rahmen.update({a + len(alt) + k: (float(a + k), float(a + k) + 1, 0.0, 10.0) for k in range(len(neu))})
        assert korrigiert(Seite(text, rahmen=rahmen)).endswith(alt + neu)

    def test_echte_wiederholung_bleibt(self):
        """Steht derselbe Text an anderer Stelle (andere Position), ist er echter Inhalt."""
        assert korrigiert(self.seite(kopie_gleiche_stelle=False)) == self.BLOCK * 2


class TestZeichenLesen:
    def test_wie_get_text_range(self):
        """Ausgelassene Zeichen (z.B. \\x03) fehlen, der Trennstrich \\x02 wird wie bei PDFium zu U+FFFE."""
        seite = Seite("ab\x03c\x02\nd", ausgelassen={2})
        assert zeichen.zeichen_lesen(seite, 0, seite.count_chars(), {}) == "abc\ufffe\nd"

    def test_ersetzungen(self):
        seite = Seite("abc")
        assert zeichen.zeichen_lesen(seite, 0, 3, {1: "", 2: "XY"}) == "aXY"

    def test_bereich(self):
        seite = Seite("abcdef")
        assert zeichen.zeichen_lesen(seite, 2, 4, {}) == "cd"


class TestBereinigung:
    def test_nfc_und_tabulatoren(self):
        assert p._seite_bereinigen("Pru\u0308fung\tund\tmehr") == "Prüfung und mehr"
