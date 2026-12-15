"""technoairlines.com — rund 900 Techno- und Elektrofestivals weltweit.

Ein Musik- und Reisemagazin mit eigenem Festivalverzeichnis: je Festival eine
Seite mit Datenblatt (schema.org), darin Termin, Spielstätte, Ort, Land und
als Veranstalter die offizielle Seite. Line-up und Preise führt es nicht.

Die Festivalkarten der Sitemap tragen echte `lastmod`-Angaben, und das Jahr
steht in der Adresse („electric-island-toronto-on-canada-2027"). Das zählt:
Jede Seite wiegt eine halbe Megabyte, und was laut Sitemap gleich blieb, holt
der Abrufer nicht neu.

Die Quelle ruht, bis der Betreiber zustimmt. Seine Bedingungen verbieten, die
Inhalte ohne vorherige schriftliche Erlaubnis zu vervielfältigen, zu verbreiten
oder zu nutzen (geprüft im Dezember 2026). Bis dahin bekommt sie keine einzige
Anfrage, auch keine Prüfung. Stimmt er zu, genügt es, `ruht` zu leeren.
"""

import re

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.text import feld
from ..netz import Abrufer, erstes_objekt, json_ld_events, sitemap_adressen, sitemap_staende
from .basis import Quelle, ohne_jahr

TA = "https://www.technoairlines.com"

#: Die Festivalkarten im Inhaltsverzeichnis: festival-sitemap1.xml, …2.xml
_FESTIVALKARTE = re.compile(r"/festival-sitemap\d*\.xml$")
_FESTIVALSEITE = re.compile(r"https://www\.technoairlines\.com/festival/([a-z0-9-]+)/?")
#: Das Jahr am Ende der Adresse: „…-toronto-on-canada-2027"
_JAHR_HINTEN = re.compile(r"-((?:19|20)\d{2})$")
#: „Electric Island (Toronto, ON, Canada)": Ort und Land in Klammern am Namen
_KLAMMER_HINTEN = re.compile(r"\s*\(([^()]*)\)\s*$")


def name_ohne_ort(name: str, stadt: str, land: str) -> str:
    """„Electric Island (Toronto, ON, Canada) 2027" → „Electric Island".

    Die Klammer fällt nur, wenn sie den Ort oder das Land nennt; eine wie
    „(Day 1)" bliebe stehen.
    """
    name = ohne_jahr(name)
    if (m := _KLAMMER_HINTEN.search(name)):
        inhalt = m.group(1).casefold()
        if any(t and t.casefold() in inhalt for t in (stadt, land)):
            name = name[:m.start()].strip() or name
    return name


class TechnoAirlines(Quelle):
    name = "technoairlines"
    startseite = TA
    zweck = "Techno und Elektro weltweit, mit Spielstätte und offizieller Seite"
    ruht = ("ihre Bedingungen verbieten, die Inhalte ohne vorherige schriftliche "
            "Erlaubnis zu nutzen, und die steht noch aus")

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        """Die Festivalseiten aus den Festivalkarten des Inhaltsverzeichnisses.

        Die übrigen Karten (Artikel, Clubs, Übersetzungen) werden nicht geholt,
        und Ausgaben vor `seit` fallen schon an der Adresse weg.
        """
        if not (index := netz.fetch(f"{TA}/sitemap_index.xml")):
            netz.melde(f"Sitemap nicht ladbar: {TA}")
            return []
        netz.staende_merken(sitemap_staende(index))
        adressen: set[str] = set()
        for karte in sitemap_adressen(index):
            if not _FESTIVALKARTE.search(karte):
                continue
            if not (xml := netz.fetch(karte)):
                netz.melde(f"Sitemap nicht ladbar: {karte}")
                continue
            netz.staende_merken(sitemap_staende(xml))
            for loc in sitemap_adressen(xml):
                if not (m := _FESTIVALSEITE.fullmatch(loc := loc.strip())):
                    continue
                if (j := _JAHR_HINTEN.search(m.group(1))) and int(j.group(1)) < seit:
                    continue
                adressen.add(loc)
        return sorted(adressen)

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        for d in json_ld_events(html):
            platz = erstes_objekt(d.get("location"))
            anschrift = erstes_objekt(platz.get("address"))
            # „Toronto, ON": der Ort vorn, Bundesstaat oder Provinz dahinter
            stadt = feld(anschrift.get("addressLocality")).split(",")[0].strip()
            land = feld(anschrift.get("addressCountry"))
            if not (name := name_ohne_ort(feld(d.get("name")), stadt, land)):
                continue
            # Die offizielle Seite steht beim Veranstalter; `offers.url` ist
            # ein Ticketshop
            webseite = feld(erstes_objekt(d.get("organizer")).get("url"))
            return fund(
                self.name, url, name,
                von=zeit.aus_iso(d.get("startDate")), bis=zeit.aus_iso(d.get("endDate")),
                stadt=stadt, land=land, ort=feld(platz.get("name")),
                webseite="" if "technoairlines.com" in webseite else webseite,
                abgesagt="cancel" in feld(d.get("eventStatus")).lower(),
            )
        return None
