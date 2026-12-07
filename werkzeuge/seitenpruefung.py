"""Prueft die gedruckten Seitenzahlen (seitenzahlen.py) unabhaengig: Das Inhaltsverzeichnis nennt zu jedem Kapitel die
gedruckte Seite ("12.3 Getriebe ..... 197"), das Lesezeichen desselben Kapitels zeigt auf die PDF-Seite. Stimmt die
zugeordnete Zahl dieser PDF-Seite mit dem Inhaltsverzeichnis ueberein, ist die Zuordnung dort richtig.
Nur lesend.  Aufruf: python werkzeuge/seitenpruefung.py <ordner mit PDFs oder einzelne PDF> [...]"""
import concurrent.futures as cf
import os
import re
import sys
from pathlib import Path

CODE_DIR = os.environ.get("CODE_DIR", str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, CODE_DIR)

INHALT_ZEILE = re.compile(r"(.{4,}?)(?:\s*(?:\.\s*){2,}|\s*…\s*|\s+)(\d{1,4}|[ivxlcdm]{1,6})\s*$", re.IGNORECASE)
# Nachschlagewerke zaehlen je Teil ("B 11" oder "B11"); nur wenn die Seiten selbst so gezaehlt sind (mit_praefix),
# sonst wuerde aus "Anhang B 5" die Seite "B 5"
INHALT_ZEILE_PRAEFIX = re.compile(r"(.{4,}?)(?:\s*(?:\.\s*){2,}|\s*…\s*|\s+)([A-Z]{1,2} ?\d{1,4}|\d{1,4}|[ivxlcdm]{1,6})\s*$",
                                  re.IGNORECASE)
PRAEFIX_SEITE = re.compile(r"[A-Z]{1,2}\d{1,4}")
# so weit reicht das Inhaltsverzeichnis hoechstens; Nachschlagewerke mit Praefix-Zaehlung bis Seite 58. Bei anderen
# Buechern machten 60 Seiten einzelne Titel "mehrfach" (Kapitelzeilen im Text) und damit unpruefbar
INHALT_SEITEN, INHALT_SEITEN_PRAEFIX = 40, 60
MAX_GROESSE = 150_000_000   # ganze Ordner: grosse PDFs aus; einzeln genannte PDFs werden immer geprueft


def vergleichswert(seite: str) -> str:
    return re.sub(r"\s+", "", seite).lower()


def mit_praefix(gedruckt: list[str | None]) -> bool:
    """Mehr als die Haelfte der zugeordneten Seitenzahlen hat einen Teil-Praefix ("B2", "C17")."""
    werte = [g for g in gedruckt if g]
    return bool(werte) and sum(1 for g in werte if PRAEFIX_SEITE.fullmatch(g)) * 2 > len(werte)


def inhalt_lesen(zeilen: list[str], praefix: bool) -> tuple[dict, set]:
    """Inhaltsverzeichnis: normierter Titel -> gedruckte Seite, dazu die Titel, die mehrfach vorkommen."""
    import pdf2md
    muster = INHALT_ZEILE_PRAEFIX if praefix else INHALT_ZEILE
    inhalt, mehrfach = {}, set()
    for z in zeilen:
        m = muster.fullmatch(z.strip())
        if m:
            schluessel = pdf2md._norm_titel(m.group(1))
            if schluessel in inhalt:
                mehrfach.add(schluessel)            # "Literatur" in jedem Kapitel: nicht eindeutig
            inhalt.setdefault(schluessel, vergleichswert(m.group(2)))
    return inhalt, mehrfach


def pruefen(pfad: str) -> dict:
    import pypdfium2 as pdfium
    import pdf2md
    import seitenzahlen
    p = Path(pfad)
    dok = pdfium.PdfDocument(pfad)
    try:
        labels = seitenzahlen.label_lesen(dok)
        roh = []
        for i in range(len(dok)):
            seite = dok[i]
            tp = seite.get_textpage()
            roh.append(tp.get_text_range())
            tp.close()
            seite.close()
    finally:
        dok.close()
    zeilen = [[z.rstrip() for z in (pdf2md.LIZENZVERMERK.sub("", z) for z in s.replace("\r\n", "\n").split("\n"))
               if z.strip()] for s in roh]
    gedruckt, quelle = seitenzahlen.zuordnen(labels, [seitenzahlen.kandidaten(z) for z in zeilen])
    # Inhaltsverzeichnis: erste 15 % der Seiten (hoechstens INHALT_SEITEN bzw. INHALT_SEITEN_PRAEFIX)
    praefix = mit_praefix(gedruckt)
    grenze = INHALT_SEITEN_PRAEFIX if praefix else INHALT_SEITEN
    vorn = [z for s in zeilen[:min(grenze, max(6, len(zeilen) * 15 // 100))] for z in s]
    inhalt, mehrfach = inhalt_lesen(vorn, praefix)
    gleich, anders, beispiele = 0, 0, []
    lesezeichen = pdf2md.lesezeichen_lesen(p)
    zaehler = {}
    for eintraege in lesezeichen.values():
        for _, titel in eintraege:
            zaehler[pdf2md._norm_titel(titel)] = zaehler.get(pdf2md._norm_titel(titel), 0) + 1
    mehrfach |= {t for t, n in zaehler.items() if n > 1}
    for seite, eintraege in lesezeichen.items():
        for _, titel in eintraege:
            if pdf2md._norm_titel(titel) in mehrfach:
                continue
            soll = inhalt.get(pdf2md._norm_titel(titel))
            if soll is None or seite < len(zeilen) * 10 // 100:      # Eintraege im Vorspann selbst zaehlen nicht
                continue
            ist = vergleichswert(gedruckt[seite] or "")
            if ist == soll:
                gleich += 1
            else:
                anders += 1
                if len(beispiele) < 3:
                    beispiele.append(f"{titel[:30]!r}: Inhalt {soll}, zugeordnet {ist or '-'} (PDF {seite + 1})")
    return {"name": p.name, "seiten": len(zeilen), "mit_zahl": sum(1 for g in gedruckt if g), "quelle": quelle,
            "gleich": gleich, "anders": anders, "beispiele": beispiele}


def main():
    dateien = [f for a in map(Path, sys.argv[1:]) for f in ([a] if a.is_file() else sorted(a.glob("*.pdf")))
               if a.is_file() or f.stat().st_size <= MAX_GROESSE]
    summe = {"seiten": 0, "mit_zahl": 0, "gleich": 0, "anders": 0}
    with cf.ProcessPoolExecutor(max_workers=min(10, os.cpu_count() or 4)) as pool:
        for e in pool.map(pruefen, map(str, dateien)):
            for k in summe:
                summe[k] += e[k]
            flag = "!!" if e["anders"] else "  "
            print(f"{flag} {e['name'][:50]:50} {e['mit_zahl']:5}/{e['seiten']:<5} {e['quelle'][:26]:26} "
                  f"Inhalt: {e['gleich']} gleich, {e['anders']} anders", flush=True)
            for b in e["beispiele"]:
                print(f"      {b}")
    print(f"GESAMT Seiten mit Zahl {summe['mit_zahl']}/{summe['seiten']}, Inhaltsverzeichnis: {summe['gleich']} gleich, "
          f"{summe['anders']} anders")


if __name__ == "__main__":
    main()
