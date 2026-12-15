"""jambase.com — Nordamerika, mit vollständigen Lineups.

Die Sitemap ist nach Monaten geteilt, der Jahrgang steht am Ende der Adresse
(„/festival/the-yarnival-2026"). Danach wird gefiltert, sonst holte der Lauf
26.000 Seiten, von denen die meisten vergangene Jahrgänge sind.

Diese Quelle bat den ersten weltweiten Lauf 1.575-mal um Ruhe (429) — sie ist
der Grund für die Bremse in `netz.abrufer`.

Seit dem 15. Dezember 2026 ruht sie. Ihre Nutzungsbedingungen verbieten
Roboter, Spider und Scraper; ihre Daten verkauft jambase über eine eigene
Schnittstelle. Bis der Betreiber einen Zugang erlaubt, bekommt die Quelle
keine Anfrage, auch keine Prüfung im Monat: Ob ihre Seiten erreichbar sind,
war bei ihr nie die Frage. Der Leser bleibt, falls der Betreiber das Abrufen
der Seiten erlaubt.
"""

import re

from bs4 import BeautifulSoup, SoupStrainer

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.orte import zahl_oder_nichts
from ..kern.text import feld, valid_band
from ..netz import (Abrufer, erstes_objekt, json_ld_events, sitemap_adressen,
                    sitemap_staende)
from .basis import Quelle

JB = "https://www.jambase.com"

#: Nur die Verweise — mehr braucht `_webseite` nicht vom Elementbaum
NUR_LINKS = SoupStrainer("a", href=True)

#: Adressen, die keine offizielle Festivalseite sind
KEINE_SEITE = re.compile(
    r"(?i)facebook|twitter|x\.com|instagram|tiktok|youtube|spotify|google\.|"
    r"jambase|ticketmaster|seetickets|eventbrite|theticketing|axs\.com|"
    r"bandsintown|linktr\.ee")


class JamBase(Quelle):
    name = "jambase"
    startseite = JB
    zweck = "Nordamerika, mit vollen Lineups"
    ruht = "ihre Nutzungsbedingungen erlauben kein automatisches Abrufen"

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        """Das Inhaltsverzeichnis nennt zu jeder Monatskarte ihr lastmod, jede
        Karte das jeder Seite: Was gleich blieb, holt der Abrufer nicht neu."""
        xml = netz.fetch(f"{JB}/sitemap.xml")
        netz.staende_merken(sitemap_staende(xml))
        karten = [k for k in sitemap_adressen(xml) if "pt-festival" in k]
        if not karten:
            netz.melde(f"Sitemap ohne Festivalkarten: {JB}")
            return []
        adressen: set[str] = set()
        for karte in karten:
            netz.staende_merken(sitemap_staende(teil := netz.fetch(karte)))
            for u in sitemap_adressen(teil):
                jahr = re.search(r"-(\d{4})/?$", u)
                if jahr and int(jahr.group(1)) >= seit:
                    adressen.add(u)
        return sorted(adressen)

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        for d in json_ld_events(html):
            name = feld(d.get("name"))
            if not name:
                continue
            platz = erstes_objekt(d.get("location"))
            anschrift = erstes_objekt(platz.get("address"))
            geo = erstes_objekt(platz.get("geo"))
            acts = [feld(p.get("name")) for p in (d.get("performer") or [])
                    if isinstance(p, dict)]
            return fund(
                self.name, url, name,
                von=zeit.aus_iso(d.get("startDate")),
                bis=zeit.aus_iso(d.get("endDate")),
                stadt=feld(anschrift.get("addressLocality")),
                # Region statt Land: „NY" gehört zu US, nicht zu Norwegen
                land=feld(anschrift.get("addressCountry")),
                ort=feld(platz.get("name")),
                plz=feld(anschrift.get("postalCode")),
                lat=zahl_oder_nichts(geo.get("latitude")),
                lon=zahl_oder_nichts(geo.get("longitude")),
                webseite=self._webseite(html),
                preis="Eintritt frei" if d.get("isAccessibleForFree") is True else "",
                lineup=[b for b in acts if valid_band(b)],
                abgesagt="cancel" in feld(d.get("eventStatus")).lower(),
            )
        return None

    def _webseite(self, html: str) -> str:
        """Die offizielle Seite unter den ausgehenden Verweisen.

        Alles andere steht im Datenblatt, deshalb baut der Parser hier nur die
        Verweise auf: Die ganze Seite als Baum kostete 61 ms je Festival, nur
        die Verweise 40 — bei 2.342 Seiten dasselbe Ergebnis.
        """
        for a in BeautifulSoup(html, "html.parser", parse_only=NUR_LINKS).find_all(
                "a", href=True):
            ziel = a["href"].strip()
            if ziel.startswith("http") and not KEINE_SEITE.search(ziel):
                return ziel
        return ""
