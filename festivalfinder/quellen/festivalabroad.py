"""festivalabroad.com — gut 3.000 Festivals weltweit, fast jedes mit Datenblatt.

Die vollständigste der weltweiten Quellen: Termin, Koordinate, Kapazität und
Genres stehen im Datenblatt der Seite. Feste ohne neuen Termin haben keins;
dann trägt der Seitentitel Name, Ort und Land.
"""

import re

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.orte import ist_land, land_code, zahl_oder_nichts
from ..kern.text import clean, feld
from ..netz import (Abrufer, erstes_objekt, json_ld_events, sitemap_adressen,
                    sitemap_staende, soup)
from .basis import Quelle

FB = "https://www.festivalabroad.com"

#: „2000trees – Gloucestershire, United Kingdom 2027"
TITEL = re.compile(r"^(.*?)\s+[–-]\s+(.*?)(?:\s+(\d{4}))?$")
#: Verweis auf die Länderseite, beschriftet mit dem Ort: „Bend, United States"
LAENDERSEITE = re.compile(r"^/festivals-in-")

#: Die Quelle streicht aus der Anschrift nur die Ziffern: Von „1012 AB Amsterdam"
#: bleibt „AB Amsterdam", von „20121 Milano MI" „Milano MI". Je Land, denn
#: „A Coruña" heißt so.
_REST = {land: re.compile(muster) for land, muster in {
    "NL": r"^[A-Z]{2} (?=\S{2})", "AD": r"^AD (?=\S)", "IT": r" [A-Z]{2}$", "CH": r" [A-Z]{2}$",
    "GB": r"(?: [A-Z]{1,2}){1,2}$", "MT": r" [A-Z]{3}$", "DK": r" [A-Z]$", "SG": r" \d{6}$",
    "AU": r" (?:ACT|NSW|NT|QLD|SA|TAS|VIC|WA)$"}.items()}
#: Nur noch das Kürzel: „D YC" war einmal Dublin, „PG" Perugia
_KUERZEL = re.compile(r"[A-Z]{1,4}(?: [A-Z]{1,3})?")
_MIT_KUERZEL = {"GB", "IE", "IT", "MT", "NL", "PT"}
#: Eine Straße statt des Orts: „Rue Ravenstein", „Jamaica Street", „Unterer
#: Stadtplatz -". Neustadt an der Weinstrasse und Adwick le Street sind Orte.
_STRASSE = re.compile(
    r"(?:a )?(?:rue|avenue|via|ul\.) .+|.+ -|\d+ min\b.*|"
    r"(?!.*\b(?:an der|le) )(?:.*\S)?(?:stra(?:ß|ss)e|straat| street| road|vej)", re.I)


def ort_aus(angabe: str, land: str) -> str:
    """Der Ort aus „Dresden, Germany": Er steht vorn. Leer, wenn dort keiner steht."""
    ort, land = angabe.split(",")[0].strip(), land_code(land)
    if land in _REST:
        ort = _REST[land].sub("", ort).strip()
    if _STRASSE.fullmatch(ort) or land in _MIT_KUERZEL and _KUERZEL.fullmatch(ort):
        return ""
    return ort


class FestivalAbroad(Quelle):
    name = "festivalabroad"
    startseite = FB
    zweck = "weltweit, mit Koordinaten und Genres"

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        """Alle Festivalseiten aus der Sitemap; der Termin steht erst auf der Seite.

        Im Oktober 2026 trugen 143 von 3.262 Festivalseiten der Sitemap ein
        lastmod, im Dezember alle. Wo es gleich blieb, holt der Abrufer die
        Seite nicht neu.
        """
        if not (index := sitemap_adressen(netz.fetch(f"{FB}/sitemap.xml"))):
            netz.melde(f"Sitemap nicht ladbar: {FB}")
            return []
        adressen: set[str] = set()
        for karte in index:
            if karte.endswith(".xml"):
                netz.staende_merken(sitemap_staende(xml := netz.fetch(karte)))
                adressen.update(u for u in sitemap_adressen(xml)
                                if re.search(r"/festivals/[^/]+$", u))
        return sorted(adressen)

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        for d in json_ld_events(html):
            if not (name := feld(d.get("name"))):
                continue
            platz = erstes_objekt(d.get("location"))
            anschrift = erstes_objekt(platz.get("address"))
            geo = erstes_objekt(platz.get("geo"))
            # Das Datenblatt nennt als `url` bei 85 Festivals die eigene Seite
            # bei festivalabroad — eine offizielle Adresse ist das nicht.
            webseite = feld(d.get("url"))
            return fund(
                self.name, url, name,
                von=zeit.aus_iso(d.get("startDate")), bis=zeit.aus_iso(d.get("endDate")),
                stadt=ort_aus(feld(anschrift.get("addressLocality")),
                              feld(anschrift.get("addressCountry"))),
                land=feld(anschrift.get("addressCountry")),
                ort=feld(platz.get("name")),
                lat=zahl_oder_nichts(geo.get("latitude")),
                lon=zahl_oder_nichts(geo.get("longitude")),
                webseite="" if "festivalabroad.com" in webseite else webseite,
                genre=feld(d.get("keywords")),
                kapazitaet=feld(d.get("maximumAttendeeCapacity")),
                preis="Eintritt frei" if d.get("isAccessibleForFree") is True else "",
                abgesagt="cancel" in feld(d.get("eventStatus")).lower(),
            )
        return self._ohne_datenblatt(url, html)

    def _ohne_datenblatt(self, url: str, html: str) -> Fund | None:
        """Feste, deren nächster Termin noch aussteht („TBA - last edition: 8 Jul 2026").

        Seit 2026 lautet der Titel „4 Peaks Music Festival – Dates to Be
        Announced | Bend, Unit…" — so stand es bei allen 145 terminlosen
        Festivals als Ort in den Daten, und keines fand zu seinem datierten
        Eintrag. Vollständig steht der Ort im Verweis auf die Länderseite; der
        Titel hilft, wo der Verweis fehlt.
        """
        s = soup(html)
        titel = re.sub(r"\s*[|–-]\s*Festival Abroad\s*$", "",
                       clean(s.title.get_text()) if s.title else "")
        if not (m := TITEL.match(titel)) or not (name := clean(m.group(1))):
            return None
        ort = next((clean(a.get_text()) for a in s.find_all("a", href=LAENDERSEITE)
                    if "," in a.get_text()), "") or (m.group(2) or "").split("|")[-1]
        teile = [t.strip(" .…") for t in ort.split(",") if t.strip(" .…")]
        if len(teile) < 2:
            return None
        # Ein abgeschnittener Titel macht aus „United States" „United State…";
        # was kein Land mehr ergibt, bleibt lieber leer als falsch.
        land = teile[-1] if ist_land(teile[-1]) else ""
        return fund(self.name, url, name, stadt=ort_aus(teile[0], land), land=land)
