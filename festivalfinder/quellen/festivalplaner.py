"""festivalplaner.de — gut 3.000 Festivals, vor allem Deutschland und Nachbarn.

Das Verzeichnis des VISIONS Verlags. Termin und Ort stehen im Datenblatt der
Seite (schema.org), Preis, Kapazität und offizielle Seite in den Kästen
darunter, das Line-up als einzelne Verweise. AGB und Impressum regeln das
Auslesen nicht (geprüft im Dezember 2026).

Drei Eigenheiten, alle aus einer Stichprobe vom Dezember 2026:

* 2.767 der 3.016 Festivalseiten stammen aus einem Massenimport vom 28. Mai
  2026. Darunter sind vergangene Ausgaben mit eigener Seite („lowlands-2016",
  im Datenblatt „Lowlands 2016 2016"), Testeinträge („test-festival-002") und
  leere Doppel („hurricane-2": nur Name und Land).
* Die Sitemap nennt die Seiten ohne „www.", jede Anfrage dorthin wird
  umgeleitet.
* Die offizielle Seite steht mitunter mit doppeltem Schema da:
  „https://https://www.enzland.de/".
"""

import re

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.text import clean, feld, valid_band
from ..netz import Abrufer, erstes_objekt, json_ld_events, sitemap_staende, soup
from .basis import Quelle, ohne_jahr

FP = "https://www.festivalplaner.de"

#: Eine Festivalseite, mit oder ohne „www." — Unterseiten gibt es nicht
_FESTIVALSEITE = re.compile(r"https?://(?:www\.)?festivalplaner\.de/festivals/([a-z0-9-]+)/?")
#: Eine vergangene Ausgabe mit eigener Seite: „lowlands-2016"
_JAHR_IM_PFAD = re.compile(r"-((?:19|20)\d{2})$")
#: „https://https://www.enzland.de/" — das Schema doppelt eingetragen
_DOPPELTES_SCHEMA = re.compile(r"^(?:https?://)+(?=https?://)", re.I)
#: Was ohne Schema dasteht, aber eine Adresse ist: „www.lowlands.nl"
_NACKTE_ADRESSE = re.compile(r"(?:[\w-]+\.)+[a-z]{2,}(?:/\S*)?", re.I)


def ohne_jahre(name: str) -> str:
    """„Lowlands 2016 2016" → „Lowlands": jedes angehängte Jahr, nicht nur eins."""
    while (kuerzer := ohne_jahr(name)) != name:
        name = kuerzer
    return name


def kaesten(s) -> dict[str, str]:
    """Die beschrifteten Angaben aus „Facts" und „Location": Termin, Preis,
    Kapazität, Stadt, Land, Website — Beschriftung → Text."""
    raus: dict[str, str] = {}
    for dt in s.select(".facts-box dt, .location-box dt"):
        if (dd := dt.find_next_sibling("dd")) is not None:
            raus[clean(dt.get_text())] = clean(dd.get_text(" "))
    return raus


def webseite(s) -> str:
    """Die offizielle Seite aus dem Kasten „Location" — der Verweis, nicht
    die Beschriftung, und mit einem Schema statt zweien."""
    for dt in s.select(".location-box dt"):
        if clean(dt.get_text()).lower() != "website":
            continue
        dd = dt.find_next_sibling("dd")
        a = dd.find("a", href=True) if dd is not None else None
        ziel = (a["href"] if a else dd.get_text() if dd is not None else "").strip()
        ziel = _DOPPELTES_SCHEMA.sub("", ziel)
        if not ziel.lower().startswith("http") and _NACKTE_ADRESSE.fullmatch(ziel):
            ziel = "https://" + ziel
        return "" if "festivalplaner.de" in ziel else ziel
    return ""


class FestivalPlaner(Quelle):
    name = "festivalplaner"
    startseite = FP
    zweck = "Deutschland und Nachbarn, mit Preis, Kapazität und Line-up"

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        """Die Festivalseiten der Sitemap, gleich unter der Adresse mit „www.".

        Sonst kostete jede Seite zwei Anfragen: die eine, die umgeleitet wird,
        und die eigentliche. Vergangene Ausgaben mit eigener Seite und
        Testeinträge werden gar nicht erst geholt.
        """
        if not (xml := netz.fetch(f"{FP}/sitemap.xml")):
            netz.melde(f"Sitemap nicht ladbar: {FP}")
            return []
        staende: dict[str, str] = {}
        for loc, stand in sitemap_staende(xml).items():
            if not (m := _FESTIVALSEITE.fullmatch(loc.strip())):
                continue
            pfad = m.group(1)
            if pfad.startswith("test-") or (
                    (j := _JAHR_IM_PFAD.search(pfad)) and int(j.group(1)) < seit):
                continue
            staende[f"{FP}/festivals/{pfad}"] = stand
        netz.staende_merken(staende)
        return sorted(staende)

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        for d in json_ld_events(html):
            if not (name := ohne_jahre(feld(d.get("name")))):
                continue
            s = soup(html)
            angaben = kaesten(s)
            platz = erstes_objekt(d.get("location"))
            anschrift = erstes_objekt(platz.get("address"))
            von = zeit.aus_iso(d.get("startDate"))
            stadt = feld(anschrift.get("addressLocality")) or angaben.get("Stadt", "")
            # Ohne Termin und ohne Ort ist es ein leeres Gerüst: „Hurricane"
            # ein zweites Mal (hurricane-2), „Test-Festival 002"
            if not (von or stadt):
                return None
            return fund(
                self.name, url, name,
                von=von, bis=zeit.aus_iso(d.get("endDate")),
                stadt=stadt,
                land=feld(anschrift.get("addressCountry")) or angaben.get("Land", ""),
                # Meist nur der Ort noch einmal — dann fällt er im Trichter weg
                ort=feld(platz.get("name")),
                preis=angaben.get("Preis", ""),
                kapazitaet=angaben.get("Kapazität", ""),
                webseite=webseite(s),
                abgesagt="cancel" in feld(d.get("eventStatus")).lower(),
                lineup=[n for a in s.select("a.lineup-pill")
                        if valid_band(n := clean(a.get_text()))],
            )
        return None
