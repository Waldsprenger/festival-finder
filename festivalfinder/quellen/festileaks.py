"""festileaks.com — die Festivalagenda der niederländischen Festivalgemeinde.

Gut 400 Festivals (Dezember 2026), knapp die Hälfte in den Niederlanden, dazu
Belgien und die großen Festivals Europas, gepflegt von den Lesern der Seite.
Die Agenda lädt ihre Liste über eine eigene Adresse nach, 20 Festivals je
Seite. Gelesen wird diese Liste, 21 Seiten; sie nennt Name, Termin und Ort. Die
Festivalseiten bleiben ungelesen: Sie antworten mit 404, obwohl sie im Browser
zu sehen sind.

Was die Liste nicht hergibt:

* Höchstens drei Acts je Festival stehen beim Namen, von den übrigen nur die
  Zahl („+294 meer"). Die drei zählen wie jedes angefangene Line-up.
* Preis, Spielstätte und offizielle Seite fehlen.

Die robots.txt sperrt nur die Verwaltung, und weder der Disclaimer noch die
Hausregeln des Forums verbieten das Auslesen (geprüft im Dezember 2026).
"""

import re
from datetime import date, timedelta
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup, Tag

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.text import clean, valid_band
from ..netz import Abrufer, soup
from .basis import Quelle, jahr_aus, ohne_jahr

FL = "https://festileaks.com"
LISTE = f"{FL}/wp-content/themes/festileaks/inc/agenda-ajax/search_results.php"
#: So viele Festivals zeigt die Agenda je Seite
JE_SEITE = 20
#: 21 Seiten hatte die Liste im Dezember 2026. Nennt sie einmal mehr als das,
#: stimmt eher die Zahl nicht, als dass es so viele Festivals gäbe.
HOECHSTENS = 100
#: Länger dauert kein Festival der Liste. Was darüber liegt, ist verschrieben —
#: „25 juli - 10 juni 2027" wäre sonst ein Fest über den Jahreswechsel.
LAENGSTENS = timedelta(days=183)
#: So viele Festivals dürfen fehlen oder ohne Termin oder Ort ankommen. Im
#: Dezember 2026 fehlte von 408 keinem der Termin und zweien der Ort.
LUECKEN = 20

#: Das Land steht als Flagge neben dem Ort, und die heißt wie sein Kürzel
_FLAGGE = re.compile(r"/flags/([a-z]{2})\.")
#: „Bergen (NO)", „Meldert (Hoegaarden)"
_KLAMMER = re.compile(r"\s*\([^)]*\)$")
#: Die Marke hinter dem Namen: „Cancelled", sonst „Uitverkocht" oder „Featured"
_ABGESAGT = re.compile(r"cancel|annule|afgelast", re.I)

#: Städte, die hier niederländisch heißen und im übrigen Bestand anders — die
#: aus dem Ortsfilter der Agenda. „Neurenberg" fände die Karte nicht.
STAEDTE = {
    "Athene": "Athen", "Berlijn": "Berlin", "Boedapest": "Budapest",
    "Den Bosch": "'s-Hertogenbosch", "Edingen": "Enghien", "Keulen": "Köln",
    "Lessen": "Lessines", "Luik": "Lüttich", "Mexico-Stad": "Mexico City",
    "Milaan": "Mailand", "Namen": "Namur", "Neurenberg": "Nürnberg",
    "Parijs": "Paris", "Praag": "Prag",
    # Steht dort mal niederländisch, mal französisch
    "Liège": "Lüttich",
}


def listenseite(ab: date, nr: int) -> str:
    """Seite `nr` der Agenda mit allem, was ab `ab` noch läuft oder kommt.

    Es zählt der letzte Tag: Gefragt ab dem 12. Dezember 2026, nannte die Liste
    auch das Festival, das vom 11. bis zum 13. dauerte.

    Die Anfrage gleicht der, die die Agenda selbst stellt, bis auf zweierlei:
    Sie reicht bis ans Ende des übernächsten Jahres statt ein Jahr weit, und
    die Grenzen für Preis und Größe fehlen. Deren Regler enden bei 3.550 Euro
    und 245.000 Besuchern; mit ihnen fehlten vier Festivals.
    """
    return f"{LISTE}?" + urlencode({
        "event_title": "", "event_startdate": ab.isoformat(),
        "event_enddate": date(ab.year + 2, 12, 31).isoformat(),
        "country_id": 0, "city_id": 0, "terrain_id": 0, "artists": "", "genres": "",
        "weekender": "true", "soldout": "true", "cancelled": "true",
        "organizer": "undefined", "label_slug": "", "pg": nr, "results": JE_SEITE})


def gesamtzahl(s: BeautifulSoup) -> int:
    """So viele Festivals zählt die Liste über alle Seiten; 0, wo nichts steht."""
    zahl = s.select_one("#totalres-val")
    wert = zahl.get("value", "") if zahl else ""
    return int(wert) if wert.isdecimal() else 0


def eintraege(s: BeautifulSoup) -> list[Tag]:
    return s.select(".festivals-list-item")


def ist_ganz(html: str, nr: int) -> bool:
    """Trägt Seite `nr` so viele Festivals, wie ihre eigene Zählung verlangt?"""
    s = soup(html)
    gesamt = gesamtzahl(s)
    return gesamt > 0 and len(eintraege(s)) == max(
        0, min(JE_SEITE, gesamt - (nr - 1) * JE_SEITE))


def termin(text: str) -> tuple[date | None, date | None]:
    """„31 december 2026", „13-16 januari 2027", „10 juni - 25 juli 2027".

    Monat und Jahr stehen nur einmal da, wenn sie für beide Tage gelten. Der
    Anfang bekommt deshalb vom Ende, was ihm fehlt. Läge er dann danach, geht
    das Festival über den Jahreswechsel.
    """
    anfang, _, ende = clean(text).replace("–", "-").rpartition("-")
    bis = zeit.aus_englisch(ende)
    if not (bis and anfang):
        return bis, bis
    vorn, hinten = anfang.split(), ende.split()
    von = zeit.aus_englisch(" ".join(vorn + hinten[len(vorn):]))
    if von and von > bis and len(vorn) == 2:
        von = zeit.aus_englisch(" ".join([*vorn, str(bis.year - 1)]))
    if not von or not timedelta(0) <= bis - von <= LAENGSTENS:
        return None, None
    return von, bis


def ort_und_land(e: Tag) -> tuple[str, str]:
    """„Groningen, Nederland" neben der niederländischen Flagge → Groningen, NL.

    Nicht jeder Eintrag hat beides: Mal steht nur das Land da („Denemarken"),
    mal nur der Ort, ohne Flagge, mal gar nichts.
    """
    feld = e.select_one(".festival-location")
    if not feld:
        return "", ""
    flagge = feld.find("img", src=True)
    kuerzel = _FLAGGE.search(flagge["src"]) if flagge else None
    ort = clean(feld.get_text(" "))
    if flagge and (land := clean(flagge.get("alt"))):
        ort = ort.removesuffix(land).rstrip(", ")
    # „Chicago, Illinois": der Ort vorn, der Bundesstaat dahinter
    ort = _KLAMMER.sub("", ort.split(",")[0])
    return STAEDTE.get(ort, ort), kuerzel[1].upper() if kuerzel else ""


class Festileaks(Quelle):
    name = "festileaks"
    startseite = FL
    zweck = "Niederlande und Belgien, dazu die großen Festivals Europas"

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        raise NotImplementedError("diese Quelle liest ihre Festivals aus der Agendaliste")

    def sammeldatei(self, netz: Abrufer, seit: int) -> list[Fund]:
        return self.liste_lesen(netz, seit, date.today())

    def liste_lesen(self, netz: Abrufer, seit: int, heute: date) -> list[Fund]:
        """Alle Festivals der Agenda ab dem laufenden Monat, Seite für Seite.

        Ab dem Monatsersten statt ab heute: So bleiben die Adressen einen Monat
        lang gleich, und ein zweiter Lauf findet sie im Zwischenspeicher.

        Fehlt eine Seite oder kommt sie nicht ganz, gilt der ganze Abruf als
        gescheitert: Was eine Sammelquelle liefert, ist ihre ganze Antwort, und
        die Festivals der fehlenden Seite fielen sonst aus dem Bestand. So
        springt der letzte Stand ein.

        Fehlen nur einzelne Festivals, gilt der Abruf trotzdem, und der Bericht
        nennt die Zahl. Ein Eintrag, der sich auf Dauer nicht lesen lässt,
        hielte sonst die ganze Quelle auf ihrem letzten Stand fest. Lassen sich
        viele nicht lesen, hat die Liste ihren Aufbau geändert: Dann scheitert
        der Leser lieber, als den guten Stand mit Festivals ohne Termin zu
        überschreiben.
        """
        ab = max(date(heute.year, heute.month, 1), date(seit, 1, 1))
        funde: dict[str, Fund] = {}
        gesamt = 0
        for nr in range(1, HOECHSTENS + 1):
            html = netz.fetch(listenseite(ab, nr),
                              pruefen=lambda text, nr=nr: ist_ganz(text, nr))
            if not html:
                netz.melde(f"Agendaseite {nr} nicht ladbar oder nicht vollständig: {FL}")
                return []
            s = soup(html)
            for e in eintraege(s):
                try:
                    f = self.festival(e)
                except Exception as exc:
                    netz.melde(f"Parsefehler auf Agendaseite {nr}: {exc}")
                    continue
                # Kommt während des Lesens ein Festival dazu, rückt eines auf
                # die nächste Seite und steht zweimal da
                if f and f.url not in funde:
                    funde[f.url] = f
            # Fällt währenddessen eines weg, rückt dafür eines auf eine Seite,
            # die schon gelesen ist. Das verrät nur die höchste Zählung.
            gesamt = max(gesamt, gesamtzahl(s))
            if nr * JE_SEITE >= gesamtzahl(s):
                break
        else:
            netz.melde(f"Agenda mit mehr als {HOECHSTENS} Seiten, das kann nicht stimmen: {FL}")
            return []

        if len(funde) < gesamt:
            netz.melde(f"{len(funde)} von {gesamt} Festivals der Agenda gelesen: {FL}")
        brauchbar = sum(1 for f in funde.values() if f.von and (f.stadt or f.land))
        if gesamt - brauchbar > LUECKEN:
            raise ValueError(f"nur {brauchbar} von {gesamt} Festivals der Agenda mit "
                             f"Termin und Ort: {FL}")
        return list(funde.values())

    def festival(self, e: Tag) -> Fund | None:
        """Ein Eintrag der Liste als Fund."""
        link, titel = e.select_one("a.festival-item[href]"), e.select_one(".festival-title")
        if not (link and titel):
            return None
        # Die Marke steht im Titel, gehört aber nicht zum Namen
        marke = titel.select_one(".festival-status")
        status = clean(marke.extract().get_text()) if marke else ""
        if not (name := ohne_jahr(clean(titel.get_text(" ")))):
            return None
        pfad = link["href"].strip()
        tage = e.select_one(".festival-date")
        von, bis = termin(tage.get_text(" ") if tage else "")
        stadt, land = ort_und_land(e)
        # Nur die Verweise auf Künstlerseiten sind Acts; ohne Line-up steht an
        # ihrer Stelle die Bitte, eins einzutragen
        acts = (clean(a.get_text()) for a in e.select(".line-up-names a[href*='/artist/']"))
        return fund(
            self.name, urljoin(FL, pfad), name, von=von, bis=bis,
            # „/festival/strandopening-2026/2027/": Die Ausgabe steht hinten
            jahr=jahr_aus(pfad.rstrip("/").rpartition("/")[2]),
            stadt=stadt, land=land,
            hinweis="" if von else "Termin noch nicht veröffentlicht",
            abgesagt=bool(_ABGESAGT.search(status)),
            lineup=[a for a in acts if valid_band(a)],
        )
