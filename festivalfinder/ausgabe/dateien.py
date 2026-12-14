"""Der Bestand als Datei: JSON für die Webseite, CSV für die Tabelle.

Die Feldnamen im JSON sind englisch und bleiben es — `data/festivals.json`
ist das Gedächtnis des Laufs, und ein Umbau muss den Bestand der Vorwoche
weiter lesen können: Gegen ihn prüft die Schranke vor dem Veröffentlichen. Die Zuordnung steht an einer Stelle: `Festival.als_json`.

Zwei Funktionen, weil zwei Schritte: **`bestand()` gehört zum Sammeln** und
schreibt das einzige Ergebnis, das ein Lauf hinterlässt. **`tabellen()` gehört
zum Bauen** und leitet daraus ab. Ein Bauschritt, der nur den Code betrifft,
kommt damit ohne einen neuen Abruf bei zwölf Quellen aus: Er liest den Bestand
des letzten Laufs und erzeugt alles Übrige neu.
"""

import csv

from ..kern.festival import Festival
from ..kern.zeit import deutsch
from ..pfade import DATA, schreib_json


def bestand(festivals: list[Festival]) -> None:
    """Was ein Sammellauf hinterlässt: der Bestand als JSON."""
    schreib_json(DATA / "festivals.json", [f.als_json() for f in festivals])


def tabellen(festivals: list[Festival]) -> None:
    """Was sich daraus ableiten lässt: drei CSV-Tabellen."""
    _festivals_csv(festivals)
    _lineups_csv(festivals)
    _bands_csv(festivals)


def _tabelle(name: str, kopf: list[str], zeilen) -> None:
    with (DATA / name).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(kopf)
        w.writerows(zeilen)


def _festivals_csv(festivals: list[Festival]) -> None:
    _tabelle("festivals.csv",
             ["Name", "Jahr", "Von", "Bis", "Ort", "Land", "Venue", "Preis",
              "Webseite", "Genre", "Besucher", "Abgesagt", "Hinweis",
              "Preis zum Start", "Anzahl Acts", "Lineup", "Quellen"],
             ([f.name, f.jahr, deutsch(f.von), deutsch(f.bis), f.stadt,
               f.land, f.ort, f.preis, f.webseite, f.genre, f.besucher,
               "ja" if f.abgesagt else "", f.hinweis, f.preis_start,
               len(f.lineup), ", ".join(f.lineup),
               " | ".join(f.quellen.values())] for f in festivals))


def _lineups_csv(festivals: list[Festival]) -> None:
    _tabelle("lineups.csv",
             ["Band", "Festival", "Von", "Bis", "Ort", "Land"],
             ([b, f.name, deutsch(f.von), deutsch(f.bis), f.stadt, f.land]
              for f in festivals for b in f.lineup))


def _bands_csv(festivals: list[Festival]) -> None:
    """Acts über mehrere Festivals hinweg — zeigt Mehrfachbuchungen."""
    bands: dict[str, list[str]] = {}
    for f in festivals:
        for b in f.lineup:
            bands.setdefault(b, []).append(f.name)
    _tabelle("bands.csv",
             ["Band", "Anzahl Festivals", "Festivals"],
             ([b, len(fs), ", ".join(sorted(set(fs)))]
              for b, fs in sorted(bands.items(),
                                  key=lambda kv: (-len(kv[1]), kv[0].casefold()))))
