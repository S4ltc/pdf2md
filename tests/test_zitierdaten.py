"""Quellenangaben im IEEE-Stil (zitierdaten.py), ohne Netz: Crossref und DNB werden nachgebildet."""
import json
import unicodedata

import pytest

import pdf2md as p
import zitierdaten as z

BUCH_DOI = "10.1007/978-3-000-00002-8"
CROSSREF = {
    f"https://api.crossref.org/works/{BUCH_DOI}": {
        "type": "reference-book", "title": ["Atlas der Beispiele"],
        "subtitle": ["Fachlicher Träger Beispielgesellschaft"],
        "editor": [{"given": "Petra", "family": "Sommer"}, {"given": "Jonas", "family": "Winter"}],
        "publisher": "Springer Berlin Heidelberg", "publisher-location": "Berlin, Heidelberg",
        "edition-number": "12", "ISBN": ["9783000000013"], "isbn-type": [{"type": "print", "value": "9783000000013"}],
        "issued": {"date-parts": [[2019]]}, "DOI": BUCH_DOI},
    f"https://api.crossref.org/works/{BUCH_DOI}_5": {
        "type": "book-chapter", "title": ["Berechnung von Beispielen"],
        "author": [{"given": "Hans-Jürgen", "family": "Muster"}, {"given": "Eva", "family": "Beispiel"}],
        "page": "33-48", "container-title": ["Atlas der Beispiele"], "DOI": f"{BUCH_DOI}_5"},
}
ARTIKEL_DOI = "10.1234/beispiel.2019.04.012"
CROSSREF[f"https://api.crossref.org/works/{ARTIKEL_DOI}"] = {
    "type": "journal-article", "title": ["Messung an Beispielnähten"],
    "author": [{"given": "Anna", "family": "Muster"}, {"given": "Bernd", "family": "Beispiel"},
               {"given": "Carla", "family": "Probe"}],
    "editor": [{"given": "Rita", "family": "Redaktion"}],        # Crossref nennt bei Artikeln manchmal den Editor
    "container-title": ["Zeitschrift für Beispielkunde"], "volume": "127", "issue": "4", "page": "489-500",
    "publisher": "Beispielverlag", "published-print": {"date-parts": [[2019, 4]]}, "DOI": ARTIKEL_DOI}
DNB = """<searchRetrieveResponse xmlns="http://www.loc.gov/zing/srw/"><records><record><recordData>
<record xmlns="http://www.loc.gov/MARC21/slim">
 <datafield tag="245" ind1="1" ind2="0"><subfield code="a">Atlas der Beispiele</subfield></datafield>
 <datafield tag="250" ind1=" " ind2=" "><subfield code="a">12. Auflage</subfield></datafield>
 <datafield tag="264" ind1=" " ind2="1"><subfield code="a">Berlin</subfield><subfield code="b">Springer Vieweg</subfield>
  <subfield code="c">[2019]</subfield></datafield>
 <datafield tag="700" ind1="1" ind2=" "><subfield code="a">Sommer, Petra</subfield><subfield code="4">edt</subfield>
 </datafield>
</record></recordData></record></records></searchRetrieveResponse>"""


@pytest.fixture
def netz(monkeypatch):
    """Ersetzt den Abruf: liefert die Antworten oben und merkt sich jede abgefragte Adresse."""
    abgefragt = []

    def abrufen(url):
        abgefragt.append(url)
        if url in CROSSREF:
            return json.dumps({"message": CROSSREF[url]}).encode()
        if url.startswith("https://services.dnb.de/") and "9783000000013" in url:
            return DNB.encode()
        return None

    monkeypatch.setattr(z, "_abrufen", abrufen)
    return abgefragt


class TestIeee:
    @pytest.mark.parametrize("vorname, erwartet", [
        ("Peter", "P."), ("Hans-Jürgen", "H.-J."), ("Alfred Herbert", "A. H."), ("Yuri A.W.", "Y. A. W."), ("", "")])
    def test_initialen(self, vorname, erwartet):
        assert z.initialen(vorname) == erwartet

    def test_personen(self):
        leute = [("Anna", "A"), ("Bert", "B"), ("Carl", "C")]
        assert z.personen_ieee(leute[:1]) == "A. A"
        assert z.personen_ieee(leute[:2]) == "A. A und B. B"
        assert z.personen_ieee(leute) == "A. A, B. B und C. C"
        assert z.personen_ieee(leute * 3) == "A. A et al."

    def test_buch_mit_auflage(self):
        d = {"titel": "Beispielkunde", "autoren": [("Hans Dieter", "Muster"), ("Stefan", "Beispiel")],
             "auflage": "16., aktualisierte Auflage", "ort": "Berlin", "verlag": "Springer Vieweg", "jahr": "2016",
             "doi": "10.1007/978-3-000-00003-7"}
        assert z.ieee_buch(d) == ("H. D. Muster und S. Beispiel, *Beispielkunde*, 16. Aufl. Berlin: Springer Vieweg, "
                                  "2016, doi: 10.1007/978-3-000-00003-7.")

    def test_erste_auflage_und_ohne_verlag(self):
        d = {"titel": "Titel", "autoren": [("Peter", "Muster")], "auflage": "1", "jahr": "2021"}
        assert z.ieee_buch(d) == "P. Muster, *Titel*. 2021."

    def test_norm(self):
        norm = {"bezeichnung": "DIN EN ISO 12345", "ausgabe": "2023-07", "jahr": "2023", "titel": "Klebtechnik – Teil"}
        assert z.ieee_norm(norm) == "*Klebtechnik – Teil*, DIN EN ISO 12345:2023-07, 2023."
        entwurf = dict(norm, bezeichnung="E DIN EN ISO 24680-1", ausgabe="2025-10", jahr="2025", entwurf=True)
        assert "E DIN EN ISO 24680-1:2025-10 (Entwurf), 2025." in z.ieee_norm(entwurf)


class TestNachschlagen:
    def test_crossref_und_dnb_zusammen(self, netz):
        d = z.nachschlagen([BUCH_DOI])
        assert d["quelle"] == "Crossref + DNB"
        assert (d["verlag"], d["ort"], d["auflage"]) == ("Springer Vieweg", "Berlin", "12. Auflage")   # DNB vor Crossref
        assert d["titel"] == "Atlas der Beispiele"                    # "Fachlicher Träger ..." ist kein Untertitel
        assert z.ieee_buch(d) == ("P. Sommer und J. Winter, Hrsg., *Atlas der Beispiele*, 12. Aufl. Berlin: Springer "
                                  f"Vieweg, 2019, doi: {BUCH_DOI}.")

    def test_es_wird_nur_doi_und_isbn_gesendet(self, netz):
        z.nachschlagen([BUCH_DOI, "978-3-000-00001-3"])
        for url in netz:
            abfrage = url.split("/works/")[-1] if "crossref" in url else url.split("query=num%3D")[-1]
            assert abfrage in (BUCH_DOI, "9783000000013")

    def test_user_agent_ohne_persoenliche_angaben(self, monkeypatch):
        gesehen = {}

        def urlopen(anfrage, timeout):
            gesehen["ua"] = anfrage.get_header("User-agent")
            gesehen["url"] = anfrage.full_url
            raise OSError("offline")

        monkeypatch.setattr(z.urllib.request, "urlopen", urlopen)
        z._zwischenspeicher.clear()
        assert z.crossref("10.1000/xyz") is None
        assert gesehen["ua"] == "pdf2md/1.0" and gesehen["url"] == "https://api.crossref.org/works/10.1000/xyz"

    def test_voruebergehender_fehler_wird_nicht_gemerkt(self, monkeypatch):
        """Zeitueberschreitung oder Serverfehler: der naechste Abruf fragt neu (vorher blieb None fuer den ganzen Lauf)."""
        aufrufe = []

        class Antwort:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"daten"

        def urlopen(anfrage, timeout):
            aufrufe.append(anfrage.full_url)
            if len(aufrufe) == 1:
                raise TimeoutError("zu langsam")
            return Antwort()

        monkeypatch.setattr(z.urllib.request, "urlopen", urlopen)
        z._zwischenspeicher.clear()
        assert z._abrufen("https://api.crossref.org/works/10.1000/abc") is None
        assert z._abrufen("https://api.crossref.org/works/10.1000/abc") == b"daten"

    def test_nicht_gefunden_wird_gemerkt(self, monkeypatch):
        aufrufe = []

        def urlopen(anfrage, timeout):
            aufrufe.append(anfrage.full_url)
            raise z.urllib.error.HTTPError(anfrage.full_url, 404, "Not Found", {}, None)

        monkeypatch.setattr(z.urllib.request, "urlopen", urlopen)
        z._zwischenspeicher.clear()
        assert z._abrufen("https://api.crossref.org/works/10.1000/fehlt") is None
        assert z._abrufen("https://api.crossref.org/works/10.1000/fehlt") is None
        assert len(aufrufe) == 1

    def test_offline(self, monkeypatch):
        monkeypatch.setattr(z, "_abrufen", lambda url: None)
        assert z.nachschlagen([BUCH_DOI, "9783000000013"]) is None


class TestKapitel:
    def test_kapitelquelle_am_kapitelanfang(self, netz):
        buch = z.nachschlagen([BUCH_DOI])
        text = ("<!-- Seite 32 (PDF 40) -->\nText.\n\n<!-- Seite 33 (PDF 41) -->\n# 5 Berechnung\n"
                f"Text\nhttps://doi.org/{BUCH_DOI}_5\n\n<!-- Seite 34 (PDF 42) -->\nweiter")
        neu, anzahl = z.kapitel_einfuegen(text, buch)
        assert anzahl == 1
        erwartet = ("<!-- Seite 33 (PDF 41) -->\n<!-- Kapitelquelle (IEEE): H.-J. Muster und E. Beispiel, "
                    "„Berechnung von Beispielen“, in *Atlas der Beispiele*, 12. Aufl., P. Sommer und J. Winter, "
                    f"Hrsg. Berlin: Springer Vieweg, 2019, S. 33–48, doi: {BUCH_DOI}_5. -->\n# 5 Berechnung")
        assert erwartet in neu

    def test_kapitel_ohne_antwort_wird_einmal_nachgefragt(self, netz, monkeypatch):
        """Crossref antwortet unter Last nicht auf jedes Kapitel (gleicher Code, mal 4, mal 5 Kapitelquellen).
        Kapitel ohne Antwort werden nach dem letzten Stapel einmal nachgefragt."""
        buch = z.nachschlagen([BUCH_DOI])
        kapitel6 = f"https://api.crossref.org/works/{BUCH_DOI}_6"
        antwort6 = dict(CROSSREF[f"https://api.crossref.org/works/{BUCH_DOI}_5"], title=["Zweites Beispiel"],
                        DOI=f"{BUCH_DOI}_6")
        vorher = z._abrufen
        versuche = []

        def abrufen(url):
            if url == kapitel6:
                versuche.append(url)
                return json.dumps({"message": antwort6}).encode() if len(versuche) > 1 else None
            return vorher(url)

        monkeypatch.setattr(z, "_abrufen", abrufen)
        monkeypatch.setattr(z, "NACHFRAGE_PAUSE", 0)
        text = (f"<!-- Seite 33 (PDF 41) -->\nhttps://doi.org/{BUCH_DOI}_5\n\n"
                f"<!-- Seite 49 (PDF 57) -->\nhttps://doi.org/{BUCH_DOI}_6\n")
        neu, anzahl = z.kapitel_einfuegen(text, buch)
        assert anzahl == 2 and len(versuche) == 2
        assert "„Zweites Beispiel“" in neu

    def test_ohne_netz_keine_nachfrage(self, netz, monkeypatch):
        buch = z.nachschlagen([BUCH_DOI])
        abgefragt = []
        monkeypatch.setattr(z, "_abrufen", lambda url: abgefragt.append(url))
        monkeypatch.setattr(z, "NACHFRAGE_PAUSE", 0)
        text = "".join(f"<!-- Seite {n} (PDF {n}) -->\nhttps://doi.org/{BUCH_DOI}_{n}\n" for n in range(1, 21))
        assert z.kapitel_einfuegen(text, buch) == (text, 0)
        assert len(abgefragt) == z.KAPITEL_STAPEL          # erster Stapel ohne jede Antwort: Schluss, keine Nachfrage

    def test_monografie_bekommt_keine_kapitelquellen(self, netz):
        buch = {"titel": "T", "autoren": [("A", "B")], "doi": BUCH_DOI, "typ": "monograph"}
        text = f"<!-- Seite 1 (PDF 1) -->\nhttps://doi.org/{BUCH_DOI}_5"
        assert z.kapitel_einfuegen(text, buch) == (text, 0)


class TestKopfblock:
    def test_ohne_netz_aus_titel_autor_jahr(self, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", False)
        felder, _ = p.zitierangaben({"titel": "Mein Buch", "autor": "Anna Beispiel, Bernd Muster", "jahr": "2020",
                                     "kennungen": []}, "Text")
        assert felder["quellenangabe"] == "A. Beispiel und B. Muster, *Mein Buch*. 2020."
        assert felder["zitierdaten_quelle"].startswith("nur ")

    def test_norm(self):
        norm = {"bezeichnung": "DIN EN ISO 13579", "ausgabe": "2023-07", "jahr": "2023", "titel": "Klebtechnik – Liste"}
        felder, _ = p.zitierangaben({"titel": "x", "autor": "DIN", "jahr": "2023", "kennungen": []}, "Text", norm)
        assert felder["quellenangabe"] == "*Klebtechnik – Liste*, DIN EN ISO 13579:2023-07, 2023."
        assert set(felder) == {"quellenangabe", "zitierstil", "bibtex"}

    def test_online(self, netz, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        text = f"<!-- Seite 1 (PDF 1) -->\n© 2019 Springer\nhttps://doi.org/{BUCH_DOI}"
        felder, _ = p.zitierangaben({"titel": "Atlas der Beispiele", "autor": "Petra Sommer", "jahr": "2019",
                                     "kennungen": []}, text)
        assert felder["verlag"] == "Springer Vieweg" and felder["doi"] == BUCH_DOI
        assert felder["herausgeber"] == "Petra Sommer, Jonas Winter"


BUCH = {"titel": "Beispielkunde", "autoren": [("Hans Dieter", "Muster"), ("Stefan", "Beispiel")],
        "auflage": "16., aktualisierte Auflage", "ort": "Berlin", "verlag": "Springer Vieweg", "jahr": "2016",
        "isbn": "9783000000037", "doi": "10.1007/978-3-000-00003-7"}
HRSG = {"titel": "Atlas der Beispiele", "herausgeber": [("Petra", "Sommer"), ("Jonas", "Winter")], "auflage": "12",
        "ort": "Berlin", "verlag": "Springer Vieweg", "jahr": "2019"}
KAPITEL = {"titel": "Berechnung von Beispielen", "autoren": [("Hans-Jürgen", "Muster"), ("Eva", "Beispiel")],
           "seiten": "33-48", "doi": "10.1007/978-3-000-00002-8_5"}
NORM = {"bezeichnung": "DIN EN ISO 12345", "ausgabe": "2023-07", "jahr": "2023", "titel": "Klebtechnik – Teil",
        "herausgeber": "DIN"}


class TestApa:
    def test_buch(self):
        assert z.apa_buch(BUCH) == ("Muster, H. D., & Beispiel, S. (2016). *Beispielkunde* (16. Aufl.). Springer "
                                    "Vieweg. https://doi.org/10.1007/978-3-000-00003-7")

    def test_eine_person_erste_auflage_ohne_verlag(self):
        assert z.apa_buch({"titel": "Titel", "autoren": [("Peter", "Muster")], "auflage": "1", "jahr": "2021"}) == \
            "Muster, P. (2021). *Titel*."

    def test_herausgeber(self):
        assert z.apa_buch(HRSG) == "Sommer, P., & Winter, J. (Hrsg.). (2019). *Atlas der Beispiele* (12. Aufl.). " \
                                   "Springer Vieweg."

    def test_ohne_jahr(self):
        assert z.apa_buch({"titel": "Titel", "autoren": [("Peter", "Muster")]}) == "Muster, P. (o. J.). *Titel*."

    def test_kapitel(self):
        assert z.apa_kapitel(KAPITEL, HRSG) == (
            "Muster, H.-J., & Beispiel, E. (2019). Berechnung von Beispielen. In P. Sommer & J. Winter (Hrsg.), "
            "*Atlas der Beispiele* (12. Aufl., S. 33–48). Springer Vieweg. https://doi.org/10.1007/978-3-000-00002-8_5")

    def test_norm_und_entwurf(self):
        assert z.apa_norm(NORM) == "DIN. (2023). *Klebtechnik – Teil* (DIN EN ISO 12345:2023-07)."
        entwurf = dict(NORM, bezeichnung="E DIN 9876", ausgabe="2026-09", jahr="2026", entwurf=True)
        assert z.apa_norm(entwurf) == "DIN. (2026). *Klebtechnik – Teil* (E DIN 9876:2026-09, Entwurf)."


class TestDin690:
    def test_buch(self):
        assert z.din_buch(BUCH) == ("MUSTER, Hans Dieter und Stefan BEISPIEL, 2016. *Beispielkunde*. 16. Aufl. "
                                    "Berlin: Springer Vieweg. ISBN 9783000000037. DOI: 10.1007/978-3-000-00003-7")

    def test_mehr_als_drei_personen(self):
        leute = [("Anna", "A"), ("Bert", "B"), ("Carl", "C"), ("Dora", "D")]
        assert z.din_buch({"titel": "T", "autoren": leute, "jahr": "2020"}) == "A, Anna et al., 2020. *T*."

    def test_herausgeber(self):
        assert z.din_buch(HRSG) == ("SOMMER, Petra und Jonas WINTER, Hrsg., 2019. *Atlas der Beispiele*. 12. Aufl. "
                                    "Berlin: Springer Vieweg.")

    def test_kapitel(self):
        assert z.din_kapitel(KAPITEL, HRSG) == (
            "MUSTER, Hans-Jürgen und Eva BEISPIEL, 2019. Berechnung von Beispielen. In: Petra SOMMER und Jonas "
            "WINTER, Hrsg. *Atlas der Beispiele*. 12. Aufl. Berlin: Springer Vieweg, S. 33–48. "
            "DOI: 10.1007/978-3-000-00002-8_5")

    def test_norm(self):
        assert z.din_norm(NORM) == "DIN EN ISO 12345:2023-07, 2023. *Klebtechnik – Teil*."
        entwurf = dict(NORM, bezeichnung="E DIN 9876", ausgabe="2026-09", jahr="2026", entwurf=True)
        assert z.din_norm(entwurf) == "E DIN 9876:2026-09 (Entwurf), 2026. *Klebtechnik – Teil*."


class TestStilWahl:
    @pytest.mark.parametrize("stil, anfang", [("ieee", "H. D. Muster und S. Beispiel, *"),
                                              ("apa", "Muster, H. D., & Beispiel, S. (2016)"),
                                              ("din", "MUSTER, Hans Dieter und Stefan BEISPIEL, 2016.")])
    def test_buch_im_stil(self, stil, anfang):
        assert z.buch(BUCH, stil).startswith(anfang)

    def test_unbekannter_stil_ist_ieee(self):
        assert z.buch(BUCH, "xyz") == z.ieee_buch(BUCH) and z.norm(NORM, "xyz") == z.ieee_norm(NORM)


class TestBibtex:
    def test_buch(self):
        assert z.bibtex_buch(BUCH) == (
            "@book{muster2016beispielkunde, author = {Muster, Hans Dieter and Beispiel, Stefan}, "
            "title = {{Beispielkunde}}, edition = {16}, publisher = {Springer Vieweg}, address = {Berlin}, "
            "year = {2016}, isbn = {9783000000037}, doi = {10.1007/978-3-000-00003-7}}")

    def test_herausgeber_und_erste_auflage(self):
        eintrag = z.bibtex_buch(dict(HRSG, auflage="1"))
        assert eintrag.startswith("@book{sommer2019atlas, editor = {Sommer, Petra and Winter, Jonas}, ")
        assert "edition" not in eintrag

    def test_sonderzeichen_und_umlaute(self):
        eintrag = z.bibtex_buch({"titel": "Über Lager & Wellen: 50 % Last", "autoren": [("Jörg", "Müßig")],
                                 "verlag": "Wiley & Sons", "jahr": "2020"})
        assert eintrag.startswith("@book{muessig2020ueber, ")
        assert "title = {{Über Lager \\& Wellen: 50 \\% Last}}" in eintrag
        assert "publisher = {Wiley \\& Sons}" in eintrag

    def test_schluessel_ohne_fuellwort(self):
        assert z.bibtex_schluessel([("Peter", "Muster")], "2021", "3D mit Beispielen") == "muster2021beispielen"

    def test_norm(self):
        assert z.bibtex_norm(NORM) == (
            "@standard{din12345_2023, title = {{Klebtechnik – Teil}}, number = {DIN EN ISO 12345:2023-07}, "
            "organization = {DIN}, year = {2023}}")
        entwurf = dict(NORM, bezeichnung="E DIN 9876", ausgabe="2026-09", jahr="2026", entwurf=True)
        assert z.bibtex_norm(entwurf).endswith("year = {2026}, note = {Entwurf}}")


class TestKopfblockStile:
    def test_apa_mit_bibtex(self, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", False)
        monkeypatch.setattr(p, "ZITIERSTIL", "apa")
        felder, _ = p.zitierangaben({"titel": "Mein Buch", "autor": "Anna Beispiel", "jahr": "2020",
                                     "kennungen": []}, "Text")
        assert felder["quellenangabe"] == "Beispiel, A. (2020). *Mein Buch*."
        assert felder["zitierstil"] == "APA 7" and felder["bibtex"].startswith("@book{beispiel2020mein, ")

    def test_ohne_bibtex(self, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", False)
        monkeypatch.setattr(p, "BIBTEX", False)
        felder, _ = p.zitierangaben({"titel": "Mein Buch", "autor": "Anna Beispiel", "jahr": "2020",
                                     "kennungen": []}, "Text")
        assert "bibtex" not in felder and felder["zitierstil"] == "IEEE"

    def test_norm_im_stil(self, monkeypatch):
        monkeypatch.setattr(p, "ZITIERSTIL", "din")
        felder, _ = p.zitierangaben({"titel": "x", "autor": "DIN", "jahr": "2023", "kennungen": []}, "Text", NORM)
        assert felder["quellenangabe"] == "DIN EN ISO 12345:2023-07, 2023. *Klebtechnik – Teil*."
        assert felder["zitierstil"] == "DIN ISO 690" and felder["bibtex"].startswith("@standard{")

    def test_kapitelquelle_im_stil(self, netz, monkeypatch):
        buch = z.nachschlagen([BUCH_DOI])
        text = f"<!-- Seite 33 (PDF 41) -->\n# 5 Berechnung\nhttps://doi.org/{BUCH_DOI}_5\n"
        neu, anzahl = z.kapitel_einfuegen(text, buch, "apa")
        assert anzahl == 1 and "<!-- Kapitelquelle (APA 7): Muster, H.-J., & Beispiel, E. (2019). " in neu

    def test_artikel_im_stil(self, netz, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        monkeypatch.setattr(p, "ZITIERSTIL", "apa")
        felder, _ = p.zitierangaben({"titel": "Messung an Beispielnähten", "autor": "Anna Muster", "jahr": "2019",
                                     "kennungen": [ARTIKEL_DOI]}, "Text")
        assert felder["quellenangabe"] == z.apa_artikel(z.nachschlagen([ARTIKEL_DOI]) | {"jahr": "2019"})

    @pytest.mark.parametrize("stil, im_text", [("ieee", "[Nr., S. S]"), ("apa", "(Autor, Jahr, S. S)"),
                                               ("din", "(AUTOR Jahr, S. S)")])
    def test_zitierhinweis_nennt_stil(self, monkeypatch, stil, im_text):
        monkeypatch.setattr(p, "ZITIERSTIL", stil)
        assert im_text in p.zitierhinweis() and z.STILE[stil] in p.zitierhinweis()


# ---------------------------------------------------------------- Zeitschriftenartikel (Crossref type journal-article)
ARTIKEL = {"titel": "Messung an Beispielnähten",
           "autoren": [("Anna", "Muster"), ("Bernd", "Beispiel"), ("Carla", "Probe")],
           "zeitschrift": "Zeitschrift für Beispielkunde", "jahrgang": "127", "heft": "4", "seiten": "489-500",
           "verlag": "Beispielverlag", "jahr": "2019", "doi": ARTIKEL_DOI, "typ": "journal-article"}


class TestArtikel:
    def test_crossref_liefert_zeitschrift_jahrgang_heft_seiten(self, netz):
        d = z.nachschlagen([ARTIKEL_DOI])
        assert (d["zeitschrift"], d["jahrgang"], d["heft"], d["seiten"]) == (
            "Zeitschrift für Beispielkunde", "127", "4", "489-500")
        assert z.ist_artikel(d)

    def test_buch_ist_kein_artikel(self, netz):
        d = z.nachschlagen([BUCH_DOI])
        assert not z.ist_artikel(d) and not d.get("zeitschrift")

    def test_ieee(self):
        assert z.ieee_artikel(ARTIKEL) == (
            "A. Muster, B. Beispiel und C. Probe, „Messung an Beispielnähten“, *Zeitschrift für Beispielkunde*, "
            f"Bd. 127, Nr. 4, S. 489–500, 2019, doi: {ARTIKEL_DOI}.")

    def test_ieee_ohne_heft_und_seiten(self):
        d = dict(ARTIKEL, heft=None, seiten=None, doi=None)
        assert z.ieee_artikel(d) == ("A. Muster, B. Beispiel und C. Probe, „Messung an Beispielnähten“, "
                                     "*Zeitschrift für Beispielkunde*, Bd. 127, 2019.")

    def test_apa(self):
        assert z.apa_artikel(ARTIKEL) == (
            "Muster, A., Beispiel, B., & Probe, C. (2019). Messung an Beispielnähten. *Zeitschrift für "
            f"Beispielkunde*, *127*(4), 489–500. https://doi.org/{ARTIKEL_DOI}")

    def test_din(self):
        assert z.din_artikel(ARTIKEL) == (
            "MUSTER, Anna, Bernd BEISPIEL und Carla PROBE, 2019. Messung an Beispielnähten. *Zeitschrift für "
            f"Beispielkunde*. Bd. 127, Nr. 4, S. 489–500. DOI: {ARTIKEL_DOI}")

    @pytest.mark.parametrize("stil", ["ieee", "apa", "din", "xyz"])
    def test_stilwahl(self, stil):
        erwartet = {"apa": z.apa_artikel, "din": z.din_artikel}.get(stil, z.ieee_artikel)(ARTIKEL)
        assert z.artikel(ARTIKEL, stil) == erwartet

    def test_bibtex(self):
        assert z.bibtex_artikel(ARTIKEL) == (
            "@article{muster2019messung, author = {Muster, Anna and Beispiel, Bernd and Probe, Carla}, "
            "title = {{Messung an Beispielnähten}}, journal = {Zeitschrift für Beispielkunde}, volume = {127}, "
            "number = {4}, pages = {489--500}, year = {2019}, publisher = {Beispielverlag}, "
            f"doi = {{{ARTIKEL_DOI}}}}}")


class TestArtikelKopfblock:
    def info(self):
        return {"titel": "Messung an Beispielnähten", "autor": "Anna Muster", "autor_quelle": "PDF-Metadaten",
                "jahr": "2019", "kennungen": []}

    def test_neue_kopffelder_und_quellenangabe(self, netz, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        felder, _ = p.zitierangaben(self.info(), f"<!-- Seite 489 (PDF 1) -->\nhttps://doi.org/{ARTIKEL_DOI}\n")
        assert (felder["zeitschrift"], felder["jahrgang"], felder["heft"], felder["seitenbereich"]) == (
            "Zeitschrift für Beispielkunde", "127", "4", "489–500")
        assert felder["quellenangabe"] == z.ieee_artikel(dict(ARTIKEL, verlag="Beispielverlag"))
        assert felder["bibtex"].startswith("@article{muster2019messung, ")
        assert "herausgeber" not in felder                     # Editor der Zeitschrift ist kein Herausgeber

    def test_volle_autorenliste_aus_crossref(self, netz, monkeypatch):
        """PDF-Metadaten nennen oft nur den Erstautor (oder eine fremde Person); bei Artikeln gilt Crossref."""
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        info = self.info()
        p.zitierangaben(info, f"https://doi.org/{ARTIKEL_DOI}")
        assert info["autor"] == "Anna Muster, Bernd Beispiel, Carla Probe"
        assert info["autor_quelle"] == "Crossref (über DOI)"

    def test_buch_behaelt_autor_aus_metadaten(self, netz, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        info = {"titel": "Atlas der Beispiele", "autor": "Petra Sommer", "autor_quelle": "PDF-Metadaten",
                "jahr": "2019", "kennungen": []}
        felder, _ = p.zitierangaben(info, f"https://doi.org/{BUCH_DOI}")
        assert (info["autor"], info["autor_quelle"]) == ("Petra Sommer", "PDF-Metadaten")
        assert "zeitschrift" not in felder and felder["bibtex"].startswith("@book{")

    def test_bibtex_aus_kopf_ist_article(self):
        werte = {"titel": "Messung an Beispielnähten", "autor": "Anna Muster, Bernd Beispiel", "jahr": "2019",
                 "zeitschrift": "Zeitschrift für Beispielkunde", "jahrgang": "127", "heft": "4",
                 "seitenbereich": "489–500", "doi": ARTIKEL_DOI}
        eintrag = p._bibtex_aus_kopf(werte)
        assert eintrag.startswith("@article{muster2019messung, author = {Muster, Anna and Beispiel, Bernd}, ")
        assert "journal = {Zeitschrift für Beispielkunde}" in eintrag and "pages = {489--500}" in eintrag

    def test_neue_felder_sind_zitierfelder(self):
        assert {"zeitschrift", "jahrgang", "heft", "seitenbereich"} <= set(p.ZITIERFELDER)

    def test_jahr_aus_crossref_statt_copyright(self, netz, monkeypatch):
        """U4: Der Copyright-Vermerk nennt oft das Online-Jahr (Vorjahr), zitiert wird das Heftjahr aus Crossref."""
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        info = dict(self.info(), jahr="2018", jahr_quelle="Copyright-/Erscheinungsvermerk im Text")
        felder, _ = p.zitierangaben(info, f"https://doi.org/{ARTIKEL_DOI}")
        assert (info["jahr"], info["jahr_quelle"]) == ("2019", "Crossref (über DOI)")
        assert ", 2019, doi:" in felder["quellenangabe"] and "year = {2019}" in felder["bibtex"]

    def test_buch_behaelt_jahr_aus_dem_text(self, netz, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        info = {"titel": "Atlas der Beispiele", "autor": "Petra Sommer", "jahr": "2020",
                "jahr_quelle": "Copyright-/Erscheinungsvermerk im Text", "kennungen": []}
        p.zitierangaben(info, f"https://doi.org/{BUCH_DOI}")
        assert (info["jahr"], info["jahr_quelle"]) == ("2020", "Copyright-/Erscheinungsvermerk im Text")


class TestZerlegteZeichen:
    """Kataloge liefern Namen teils in NFD ("r" + kombinierender Haken); Kopfblock und Quellenangabe bekommen NFC."""
    NFD_DOI = "10.1234/nfd.2020.1"

    def test_crossref(self, netz, monkeypatch):
        nfd = lambda s: unicodedata.normalize("NFD", s)    # noqa: E731
        monkeypatch.setitem(CROSSREF, f"https://api.crossref.org/works/{self.NFD_DOI}", {
            "type": "journal-article", "title": [nfd("Łączenie stali")], "DOI": self.NFD_DOI,
            "author": [{"given": nfd("Łukasz"), "family": nfd("Dvořák")}, {"given": "José", "family": nfd("Núñez")}],
            "container-title": [nfd("Revista de Soldadura")], "issued": {"date-parts": [[2020]]}})
        d = z.nachschlagen([self.NFD_DOI])
        assert d["titel"] == "Łączenie stali" and d["autoren"] == [("Łukasz", "Dvořák"), ("José", "Núñez")]
        assert "Dvořák" in z.ieee_artikel(d) and "J. Núñez" in z.ieee_artikel(d)

    def test_dnb(self, monkeypatch):
        satz = DNB.replace("Atlas der Beispiele", unicodedata.normalize("NFD", "Über Schweißnähte")) \
            .replace("Sommer, Petra", unicodedata.normalize("NFD", "Dvořák, Łukasz"))
        monkeypatch.setattr(z, "_abrufen", lambda url: satz.encode())
        d = z.dnb("9783000000013")
        assert d["titel"] == "Über Schweißnähte" and d["herausgeber"] == [("Łukasz", "Dvořák")]


class TestCrossrefJahr:
    def test_heftjahr_vor_online_jahr(self):
        """Online Ende Dezember, Heft im Januar: zitiert wird das Heft (journal-issue)."""
        eintrag = {"issued": {"date-parts": [[2021, 12, 30]]}, "published-online": {"date-parts": [[2021, 12, 30]]},
                   "journal-issue": {"issue": "1", "published-online": {"date-parts": [[2022, 1]]}}}
        assert z._jahr(eintrag) == "2022"

    def test_heft_print_vor_heft_online(self):
        eintrag = {"issued": {"date-parts": [[2016]]},
                   "journal-issue": {"published-print": {"date-parts": [[2017, 2]]},
                                     "published-online": {"date-parts": [[2016, 12]]}}}
        assert z._jahr(eintrag) == "2017"

    def test_ohne_heftangabe_wie_bisher(self):
        assert z._jahr({"published-print": {"date-parts": [[2019, 4]]}, "issued": {"date-parts": [[2018]]}}) == "2019"
        assert z._jahr({"journal-issue": {"issue": "3"}, "issued": {"date-parts": [[2020]]}}) == "2020"


class TestDoiMitKlammer:
    def test_schliessende_klammer_gehoert_nicht_zur_doi(self):
        """„[DOI 10.1234/…]“ in der Fußzeile: mit „]“ antwortet Crossref nicht, der ganze Abgleich fiel aus."""
        assert p.kennungen_sammeln({"kennungen": []}, "Text [DOI 10.1234/567890] weiter") == ["10.1234/567890"]

    def test_klammerpaar_in_der_doi_bleibt(self):
        assert p.kennungen_sammeln({"kennungen": []}, "doi 10.1234/abc[2]x.") == ["10.1234/abc[2]x"]


# ---------------------------------------------------------------- Bündel F: Kennung, Benutzerkonto, Doppelnennung, Artikelnummer
ARTIKELNR_DOI = "10.3390/bsp15010261"
CROSSREF[f"https://api.crossref.org/works/{ARTIKELNR_DOI}"] = {
    "type": "journal-article", "title": ["Beispielnähte im Vergleich"],
    "author": [{"given": "Anna", "family": "Muster"}],
    "container-title": ["Beispielmaterialien"], "volume": "15", "issue": "1", "page": "261",
    "publisher": "Beispielverlag", "issued": {"date-parts": [[2022, 1]]}, "DOI": ARTIKELNR_DOI}


class TestKennungImKopf:
    def test_gefundene_doi_wird_kennung_auch_ohne_fehlendes_feld(self, netz, monkeypatch):
        """Titel, Autor und Jahr standen schon fest: die DOI landete nur in doi, kennung blieb leer."""
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        info = {"titel": "Messung an Beispielnähten", "autor": "Anna Muster", "jahr": "2019", "kennungen": []}
        p.zitierangaben(info, f"Text doi: {ARTIKEL_DOI}\n")
        assert info["kennung"] == ARTIKEL_DOI

    def test_vorhandene_kennung_bleibt(self, netz, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        info = {"titel": "x", "autor": "Anna Muster", "jahr": "2019", "kennungen": [], "kennung": "978-3-000-00001-3"}
        p.zitierangaben(info, f"Text doi: {ARTIKEL_DOI}\n")
        assert info["kennung"] == "978-3-000-00001-3"


class TestBenutzerkontoAlsAutor:
    @pytest.mark.parametrize("autor", ["satz_konto", "max_muster", "Abt_Druck_2"])
    def test_wird_verworfen(self, autor):
        info = {"autor": None, "autor_quelle": None}
        p._autor_setzen(info, autor, "PDF-Metadaten")
        assert info["autor"] is None

    @pytest.mark.parametrize("autor", ["Anna Beispiel", "Jean-Luc Muster", "Muster"])
    def test_personen_bleiben(self, autor):
        info = {"autor": None, "autor_quelle": None}
        p._autor_setzen(info, autor, "PDF-Metadaten")
        assert info["autor"] == autor


class TestDoppelnennung:
    def test_crossref_person_doppelt(self):
        """Crossref nennt eine Kapitelautorin zweimal (gleiche Schreibweise): nur einmal zitieren."""
        m = {"title": ["Beispielkapitel"], "author": [{"given": "Anna", "family": "Muster"}, {"given": "Eva", "family": "Probe"},
                                            {"given": "Carl", "family": "Beispiel"}, {"given": "Eva", "family": "Probe"}]}
        assert z.aus_crossref(m)["autoren"] == [("Anna", "Muster"), ("Eva", "Probe"), ("Carl", "Beispiel")]

    def test_gleicher_nachname_anderer_vorname_bleibt(self):
        m = {"title": ["x"], "author": [{"given": "Eva", "family": "Probe"}, {"given": "Jan", "family": "Probe"}]}
        assert len(z.aus_crossref(m)["autoren"]) == 2


class TestArtikelnummer:
    def test_seite_ohne_bereich_am_ende_der_doi_ist_artikelnummer(self, netz):
        d = z.nachschlagen([ARTIKELNR_DOI])
        assert d["artikelnummer"] == "261" and not d.get("seiten")

    def test_crossref_feld_article_number(self):
        d = z.aus_crossref({"type": "journal-article", "title": ["x"], "container-title": ["Z"],
                            "article-number": "e0123", "page": "1-14", "DOI": "10.1234/x"})
        assert d["artikelnummer"] == "e0123" and d["seiten"] == "1-14"

    def test_echte_einzelseite_bleibt_seite(self):
        d = z.aus_crossref({"type": "journal-article", "title": ["x"], "container-title": ["Z"],
                            "page": "261", "DOI": "10.1234/beispiel.2019.04.012"})
        assert d["seiten"] == "261" and not d.get("artikelnummer")

    def test_stile_und_bibtex(self, netz):
        d = z.nachschlagen([ARTIKELNR_DOI])
        assert "Bd. 15, Nr. 1, Art. Nr. 261, 2022" in z.ieee_artikel(d)
        assert "*15*(1), Artikel 261." in z.apa_artikel(d)
        assert "Bd. 15, Nr. 1, Art. Nr. 261." in z.din_artikel(d)
        eintrag = z.bibtex_artikel(d)
        assert "eid = {261}" in eintrag and "pages" not in eintrag

    def test_kopfblock_und_bibtex_aus_kopf(self, netz, monkeypatch):
        monkeypatch.setattr(p, "ONLINE_ABGLEICH", True)
        info = {"titel": "Beispielnähte im Vergleich", "autor": "Anna Muster", "jahr": "2022",
                "kennungen": [ARTIKELNR_DOI]}
        felder, _ = p.zitierangaben(info, "Text")
        assert felder["artikelnummer"] == "261" and "seitenbereich" not in felder
        kopf = {"titel": info["titel"], "autor": info["autor"], "jahr": "2022", **felder}
        assert "eid = {261}" in p._bibtex_aus_kopf(kopf)


class TestSchluesselUmschrift:
    @pytest.mark.parametrize("person, titel, schluessel", [
        (("Анна", "Иванова"), "Теория упругости", "ivanova2020teoriya"),
        (("Νίκος", "Παπαδόπουλος"), "Θεωρία ελαστικότητας", "papadopoulos2020theoria"),
        (("Олена", "Шевченко"), "Зварювання", "shevchenko2020zvaryuvannya"),
        (("Jörg", "Müßig"), "Über Lager", "muessig2020ueber"),
    ])
    def test_kyrillisch_und_griechisch(self, person, titel, schluessel):
        assert z.bibtex_schluessel([person], "2020", titel) == schluessel
