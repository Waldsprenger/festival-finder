"""wannafest.com — Sitemap, überwiegend Clubabende.

In einer Stichprobe von 400 Einträgen waren 359 „Indoor", darunter Sachen wie
„Bootshaus DJ Contest". Übernommen wird nur, was sich als Festival zu erkennen
gibt: am Namen oder daran, dass es draußen stattfindet.
"""

import re
from datetime import date, timedelta

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.orte import ist_land, land_code
from ..kern.text import KNOPFBESCHRIFTUNG, clean
from ..netz import Abrufer, json_ld_events, sitemap_adressen, sitemap_staende, soup
from .basis import Quelle, acts_aus_datenblatt, erster_link, ohne_jahr

WF = "https://wannafest.com"

DRAUSSEN = {"outdoor", "buiten", "draussen", "draußen", "strand", "beach", "boot", "park"}
FESTIVALWORT = re.compile(r"(?i)festival|open ?air|openair|\bfest\b|"
                          r"weekender|\bdagen\b|\bdays\b|\bfestivals\b")
_TERMIN = re.compile(r"Date\s+(\w+ \d{1,2}, \d{4})[^A-Za-z]*(?:to\s+(\w+ \d{1,2}, \d{4}))?")
#: „Location Plainfeld, Austria Festivalterrein Salzburgring Place Type"
_ORT = re.compile(r"Location\s+([^,]{2,40}),\s*(.*?)\s*(?:Place Type|Website|Past events)")
#: Termin und Ort hinter dem Namen, wie sie der Seitentitel seit Ende 2026
#: anhängt: „Fort Fiesta Festival – 27–28 Jun 2026, Wommelgem | WannaFest"
_TITEL_HINTEN = re.compile(r"\s+–\s+\d{1,2}\b[^|]*?\b(?:19|20)\d{2}(?:,[^|–]*)?$")
#: Endet ein Festival vor dieser Stunde, gehört die Nacht zum Tag davor
NACHT_BIS = 10
#: „Other days in this event July 29, 2026 · 17:30 Wacken View July 30, 2026 · …"
_WEITERE_TAGE = re.compile(r"Other days in this event"
                           r"((?: \w+ \d{1,2}, \d{4} · \d\d:\d\d .{0,60}?\bView\b)+)")
#: So weit liegen zwei genannte Tage eines Festivals höchstens auseinander.
#: Mancher Tag fehlt in der Aufzählung: Hellfest nennt den 18., 20. und 21. Juni.
ABSTAND_DER_TAGE = timedelta(days=3)


def land_und_ort(rest: str) -> tuple[str, str]:
    """„Austria Festivalterrein Salzburgring": erst das Land, dann die
    Spielstätte. Das Land kann mehrere Wörter haben („United Kingdom")."""
    woerter = rest.split()
    for laenge in (3, 2, 1):
        if ist_land(code := land_code(" ".join(woerter[:laenge]))):
            return code, clean(" ".join(woerter[laenge:]))
    return (land_code(" ".join(woerter[:2])) if woerter else ""), ""


def letzter_tag(von: date | None, bis: date | None, blatt: dict) -> date | None:
    """Der letzte Festivaltag, nicht der Tag, an dem das Licht angeht.

    „June 27, 2026 to June 28, 2026" steht auch da, wenn das Fest um 16 Uhr
    beginnt und um 0:59 Uhr endet; die Uhrzeit nennt nur das Datenblatt. Bis
    Dezember 2026 dauerten so 724 von 1.138 Festivals einen Tag zu lang.
    """
    uhr = re.search(r"T(\d\d):", str(blatt.get("endDate") or ""))
    if von and bis and bis > von and uhr and int(uhr[1]) < NACHT_BIS:
        return bis - timedelta(days=1)
    return bis


def alle_tage(von: date | None, bis: date | None,
              flach: str) -> tuple[date | None, date | None]:
    """Der ganze Zeitraum. Jede Seite zeigt nur einen Tag, meist den letzten.

    Die übrigen stehen weiter unten. Bis Dezember 2026 zählte allein der
    gezeigte, und Wacken 2026 war eintägig: 297 von 1.138 Festivals fehlten so
    ihre ersten Tage. Liegt ein Tag weiter weg, ist er eine andere Ausgabe:
    „MIP Festival" nennt den 13. Juni neben dem 10. und 11. Juli.
    """
    if not (von and (m := _WEITERE_TAGE.search(flach))):
        return von, bis
    tage = sorted(filter(None, (zeit.aus_englisch(t) for t in
                                re.findall(r"(\w+ \d{1,2}, \d{4}) ·", m[1]))))
    anfang, ende = von, bis or von
    for tag in reversed(tage):
        if anfang - ABSTAND_DER_TAGE <= tag < anfang:
            anfang = tag
    for tag in tage:
        if ende < tag <= ende + ABSTAND_DER_TAGE:
            ende = tag
    return anfang, (bis if (anfang, ende) == (von, bis or von) else ende)


class WannaFest(Quelle):
    name = "wannafest"
    startseite = WF
    zweck = "Elektronisches, Benelux"

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        """Die Sitemap nennt die Serveradresse statt des Namens — deshalb ersetzt."""
        if not (xml := netz.fetch(f"{WF}/sitemaps/festivals-1.xml")):
            netz.melde("wannafest: Sitemap nicht ladbar")
            return []
        netz.staende_merken({WF + re.sub(r"^https?://[^/]+", "", loc): stand
                             for loc, stand in sitemap_staende(xml).items()})
        pfade = {re.sub(r"^https?://[^/]+", "", loc) for loc in sitemap_adressen(xml)}
        return [WF + p for p in pfade if re.fullmatch(r"/festivals/[a-z0-9\-]+", p)]

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        s = soup(html)
        titel = clean(s.title.get_text()) if s.title else ""
        # „Veerplas Festival - 2026 - WannaFest": Seitenname und Jahr fallen
        # weg. Seit wannafest zwischen Oktober und Dezember 2026 auch Termin
        # und Ort in den Titel schreibt, fallen die mit: Sonst hieß das
        # Festival „Fort Fiesta Festival – 27–28 Jun 2026, Wommelgem" und
        # fand nicht mehr zu seinem Eintrag aus anderen Quellen.
        ohne_seite = re.sub(r"\s*[-–|]\s*WannaFest\s*$", "", titel).strip()
        if not (name := ohne_jahr(_TITEL_HINTEN.sub("", ohne_seite))):
            return None

        flach = clean(s.get_text(" ", strip=True))
        dm = _TERMIN.search(flach)
        lm = _ORT.search(flach)
        land, spielstaette = land_und_ort(clean(lm.group(2))) if lm else ("", "")
        if not ist_land(land):
            return None

        art = re.search(r"Place Type\s+([A-Za-zÄÖÜäöü]+)", flach)
        if not (art and art.group(1).casefold() in DRAUSSEN) and not FESTIVALWORT.search(name):
            return None

        brauchbar = len(spielstaette) <= 60 and not KNOPFBESCHRIFTUNG.match(spielstaette)
        blatt = next(iter(json_ld_events(html)), {})
        von, bis = (zeit.aus_englisch(t) for t in (dm.groups() if dm else ("", "")))
        von, bis = alle_tage(von, letzter_tag(von, bis, blatt), flach)
        return fund(
            self.name, url, name, von=von, bis=bis,
            abgesagt="cancelled" in str(blatt.get("eventStatus", "")).lower(),
            stadt=clean(lm.group(1)) if lm else "", land=land,
            ort=spielstaette if brauchbar else "",
            webseite=erster_link(s, text="official"),
            lineup=acts_aus_datenblatt(blatt),
        )
