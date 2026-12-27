"""thatfestivalsite.com — rund 1.700 Festivals, vor allem aus Australien.

Ein australisches Festivalmagazin mit Verzeichnis: je Festival eine Seite, die
mit Next.js gebaut ist. Ihre Daten stehen vollständig im Seitenkopf
(`__NEXT_DATA__`): der nächste Termin, Land, Koordinaten und jede Ausgabe seit
der ersten, mit Spielstätte und Line-up.

Das macht jede Seite schwer, rund 1,5 Megabyte, und die Sitemap hilft nicht
beim Aussuchen: Alle 1.699 Adressen tragen als Änderungsdatum den Augenblick,
in dem die Sitemap entstand. Deshalb wird sie höchstens alle vier Wochen
gefragt (`takt_tage`), mit einer Sekunde Abstand.

Die Quelle ruht, bis der Betreiber zustimmt. Seine Bedingungen verbieten, die
Seite ohne ausdrückliche Erlaubnis zu vervielfältigen oder sonst zu verwerten
(geprüft im Dezember 2026). Bis dahin bekommt sie keine einzige Anfrage, auch
keine Prüfung. Stimmt er zu, genügt es, `ruht` zu leeren.
"""

import json
import re
from datetime import date, datetime, timedelta

from ..kern.fund import Fund, fund
from ..kern.orte import zahl_oder_nichts
from ..kern.text import feld, valid_band
from ..netz import Abrufer, sitemap_adressen
from .basis import Quelle, ohne_jahr

#: Ohne „www" leitet die Seite jede Anfrage um; die Sitemap nennt es trotzdem so
TFS = "https://www.thatfestivalsite.com"
SITEMAP = f"{TFS}/server-sitemap/festivals.xml"

_FESTIVALSEITE = re.compile(r"https://(?:www\.)?thatfestivalsite\.com/festival/([^/?#]+)")
_SEITENDATEN = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
#: Siehe `tag()`
_ZUM_TAG = timedelta(hours=12)


def tag(stempel) -> date | None:
    """„2026-12-03T13:00:00.000Z" → 4. Dezember 2026.

    Das Datenblatt nennt Mitternacht in Sydney, umgerechnet in UTC: Clockenflap
    beginnt am 4. Dezember. Zwölf Stunden dazu treffen den gemeinten Tag für
    jede Mitternacht zwischen UTC−12 und UTC+12, auch für ältere Einträge, die
    schlicht Mitternacht UTC nennen.
    """
    try:
        zeitpunkt = datetime.fromisoformat(str(stempel).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (zeitpunkt + _ZUM_TAG).date()


def seitendaten(html: str) -> dict:
    """Das Festival aus den Seitendaten von Next.js; {} ohne lesbare Daten."""
    if not (m := _SEITENDATEN.search(html)):
        return {}
    try:
        daten = json.loads(m.group(1))
    except ValueError:
        return {}
    festival = ((daten.get("props") or {}).get("pageProps") or {}).get("festival")
    return festival if isinstance(festival, dict) else {}


def naechste_ausgabe(festival: dict) -> dict:
    """Die Ausgabe, die an `nextDate` beginnt: Dort stehen Ende, Spielstätte und
    Line-up. Zieht ein Festival durch mehrere Städte, zählt die erste."""
    if not (beginn := tag(festival.get("nextDate"))):
        return {}
    for jahrgang in festival.get("festivalYears") or []:
        for ausgabe in jahrgang.get("festivalEvents") or []:
            if tag(ausgabe.get("startDate")) == beginn:
                return ausgabe
    return {}


def acts(ausgabe: dict) -> list[str]:
    """Das Line-up einer Ausgabe, ohne abgesagte Acts. Der Name steht beim
    Künstler; fehlt der, in der Zeile selbst."""
    namen = []
    for zeile in ausgabe.get("lineups") or []:
        if "cancel" in feld(zeile.get("status")).lower():
            continue
        kuenstler = zeile.get("artist") or {}
        namen.append(feld(kuenstler.get("artistName")) or feld(zeile.get("artistName")))
    return [n for n in namen if valid_band(n)]


class ThatFestivalSite(Quelle):
    name = "thatfestivalsite"
    startseite = TFS
    zweck = "Australien und die großen Festivals weltweit, mit Koordinaten"
    ruht = ("ihre Bedingungen verbieten, die Seite ohne ausdrückliche Erlaubnis "
            "zu verwerten, und die steht noch aus")
    # Höchstens alle vier Wochen: 1.699 Seiten zu je 1,5 Megabyte, und die
    # Sitemap sagt nicht, welche sich geändert haben
    takt_tage = 28

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        """Die Festivalseiten der Sitemap, gleich unter „www".

        Ein Jahrgang steht nicht in der Adresse; `seit` wirkt erst beim Lesen.
        """
        if not (xml := netz.fetch(SITEMAP)):
            netz.melde(f"Sitemap nicht ladbar: {SITEMAP}")
            return []
        adressen = {f"{TFS}/festival/{m.group(1)}" for loc in sitemap_adressen(xml)
                    if (m := _FESTIVALSEITE.fullmatch(loc.strip()))}
        return sorted(adressen)

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        festival = seitendaten(html)
        # Wer nicht mehr stattfindet („2022 - 2023"), steht nicht im Bestand
        if not (name := feld(festival.get("festivalName"))) or festival.get("isActive") is False:
            return None
        ausgabe = naechste_ausgabe(festival)
        # „Somerset, England": vorn der Ort
        stadt = (feld(ausgabe.get("shortLocation"))
                 or feld(festival.get("location")).split(",")[0].strip())
        # „Central Harbourfront, Hong Kong": die Spielstätte ohne den Ort
        ort = feld(ausgabe.get("location"))
        if stadt and ort.casefold().endswith(f", {stadt.casefold()}"):
            ort = ort[:-len(stadt) - 2].strip()
        return fund(
            self.name, url, ohne_jahr(name),
            von=tag(festival.get("nextDate")), bis=tag(ausgabe.get("endDate")),
            stadt=stadt, land=feld(festival.get("country")), ort=ort,
            lat=zahl_oder_nichts(ausgabe.get("latitude") or festival.get("latitude")),
            lon=zahl_oder_nichts(ausgabe.get("longitude") or festival.get("longitude")),
            kapazitaet=feld(ausgabe.get("capacity")),
            abgesagt="cancel" in feld(ausgabe.get("status")).lower(),
            lineup=acts(ausgabe),
        )
