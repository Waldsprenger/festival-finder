"""touslesfestivals.com — die französische Festivalagenda.

Die Agenda führt jedes Festival, dessen nächste Ausgabe einen Termin hat, zehn
je Seite und nach Datum: im Dezember 2026 rund 110 auf zwölf Seiten. Eine
Festival-Sitemap gibt es nicht, die Sitemaps der Seite verzeichnen nur Artikel.
Weiter geht es über den Verweis auf die nächste Seite im Kopf (`rel="next"`);
die letzte trägt keinen.

Jede Festivalseite hat ein Datenblatt (schema.org „Festival") mit Spielstätte,
Anschrift samt Postleitzahl, Koordinaten, dem Veranstalter mit offizieller
Seite und dem Line-up.

Die Quelle ruht, bis der Betreiber zustimmt. Die Mentions légales verbieten,
die Seite ganz oder in Teilen ohne vorherige schriftliche Erlaubnis zu
vervielfältigen oder zu veröffentlichen (geprüft im Dezember 2026). Bis dahin
bekommt sie keine einzige Anfrage, auch keine Prüfung. Stimmt er zu, genügt es,
`ruht` zu leeren.
"""

import re
from datetime import timedelta

from bs4 import BeautifulSoup

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.orte import zahl_oder_nichts
from ..kern.text import feld
from ..netz import Abrufer, erstes_objekt, json_ld_events, soup
from .basis import Quelle, acts_aus_datenblatt, ohne_jahr

TLF = "https://www.touslesfestivals.com"
AGENDA = f"{TLF}/agenda/liste"
#: Zwölf Seiten hatte die Agenda im Dezember 2026. Die Grenze fängt einen
#: Kreis ab, falls „nächste Seite" einmal zurückführt.
HOECHSTENS = 60
#: Ein Termin über mehr als ein Jahr ist ein Platzhalter: „Le Lavoir
#: Electrique" stand vom 5. Juli 2025 bis zum 5. Juli 2028 in der Agenda.
LAENGSTENS = timedelta(days=366)

_FESTIVALSEITE = re.compile(r"https://www\.touslesfestivals\.com/[a-z0-9-]+")
_AGENDASEITE = re.compile(r"https://www\.touslesfestivals\.com/agenda/liste\?page=\d+")


def festivalseiten(s: BeautifulSoup) -> list[str]:
    """Die Festivals einer Agendaseite — nur die Einträge, nicht das Menü."""
    hrefs = (a["href"].strip() for a in s.select("li.agenda-full-item a.agenda-full-link[href]"))
    return [h for h in hrefs if _FESTIVALSEITE.fullmatch(h)]


def naechste_seite(s: BeautifulSoup) -> str:
    """Der Verweis auf die nächste Agendaseite; die letzte hat keinen."""
    link = s.find("link", rel="next", href=True)
    href = link["href"].strip() if link else ""
    return href if _AGENDASEITE.fullmatch(href) else ""


class TousLesFestivals(Quelle):
    name = "touslesfestivals"
    startseite = TLF
    zweck = "Frankreich, mit Anschrift, Koordinaten und Line-up"
    ruht = ("ihre Mentions légales verbieten, die Seite ohne vorherige "
            "schriftliche Erlaubnis zu vervielfältigen, und die steht noch aus")

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        """Die Festivals der Agenda, Seite für Seite bis zur letzten.

        Fehlt eine Seite, endet die Runde dort. Was dahinter stand, hält der
        letzte Stand, bis die Seite wieder kommt — wie bei jeder Quelle, deren
        Seiten einzeln gelesen werden. `seit` braucht es nicht: Die Agenda
        zeigt nur, was noch kommt.
        """
        adressen: set[str] = set()
        seite, gesehen = AGENDA, set()
        while seite and seite not in gesehen and len(gesehen) < HOECHSTENS:
            gesehen.add(seite)
            if not (html := netz.fetch(seite)):
                netz.melde(f"Agendaseite nicht ladbar: {seite}")
                break
            s = soup(html)
            if not (neu := festivalseiten(s)):
                # Kam die Seite, aber ohne einen einzigen Eintrag, hat sich
                # eher der Aufbau geändert, als dass die Agenda leer wäre
                netz.melde(f"Agendaseite ohne Festivals: {seite}")
                break
            adressen.update(neu)
            seite = naechste_seite(s)
        return sorted(adressen)

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        for d in json_ld_events(html):
            # „Festival Panoramas - 2027"
            if not (name := ohne_jahr(feld(d.get("name")))):
                continue
            platz = erstes_objekt(d.get("location"))
            anschrift = erstes_objekt(platz.get("address"))
            von, bis = zeit.aus_iso(d.get("startDate")), zeit.aus_iso(d.get("endDate"))
            if von and bis and bis - von > LAENGSTENS:
                von = bis = None
            webseite = feld(erstes_objekt(d.get("organizer")).get("url"))
            return fund(
                self.name, url, name, von=von, bis=bis,
                stadt=feld(anschrift.get("addressLocality")),
                plz=feld(anschrift.get("postalCode")),
                land=feld(anschrift.get("addressCountry")),
                ort=feld(platz.get("name")),
                lat=zahl_oder_nichts(platz.get("latitude")),
                lon=zahl_oder_nichts(platz.get("longitude")),
                webseite="" if "touslesfestivals.com" in webseite else webseite,
                abgesagt="cancel" in feld(d.get("eventStatus")).lower(),
                lineup=acts_aus_datenblatt(d),
            )
        return None
