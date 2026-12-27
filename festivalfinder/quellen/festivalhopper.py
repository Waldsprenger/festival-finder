"""festivalhopper.de — Sitemap, der Jahrgang steht in der Adresse."""

import re

from bs4 import BeautifulSoup, Tag

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.geld import KOSTENLOS
from ..kern.orte import ist_land, land_code
from ..kern.text import clean, valid_band
from ..netz import Abrufer, json_ld_events, sitemap_adressen, sitemap_staende, soup
from .basis import Quelle, erster_link, felder, jahr_aus, ohne_jahr

FH = "https://www.festivalhopper.de"

#: „28. Summer Breeze 18.08.2027 (Mi) - 21.08.2027 (Sa)"; ein eintägiges
#: Festival nennt nur einen Tag: „Rock im Hinterland 04.07.2026 (Sa)"
TERMIN = re.compile(r"(\d{2}\.\d{2}\.\d{4})\s*\(\w{2}\)"
                    r"(?:\s*-\s*(\d{2}\.\d{2}\.\d{4})\s*\(\w{2}\))?")

#: Vor dem Wert stehen Bildzeichen („🌍 🇦🇹 Österreich", „👥 50000 Besucher
#: erwartet"). `\W` überspringt sie und hält vor jedem Buchstaben. Bis
#: Dezember 2026 stand hier [^A-Za-z0-9]: Das fraß auch Umlaute, aus
#: „Österreich" wurde „sterreich", und alle 38 Festivals dort fielen weg.
FELDER = {
    "genre":    r"Musikart:\W*(.*?)\s*(?:Region:|Festivalort:|Besucher:)",
    "region":   r"Region:\W*(.*?)\s*(?:Festivalort:|Besucher:|Tickets:)",
    "ort":      r"Festivalort:\W*(.*?)\s*(?:Besucher:|Tickets:|Infos)",
    # Dicht am Wort und mit dem Wort dahinter: „Besucher:[^0-9]*" sprang über
    # ganze Absätze und holte die nächste Ziffer der Seite — auf Seiten mit
    # „Besucherinformationen" ergab das Zahlen mit 66 Stellen.
    "besucher": r"Besucher:\W{0,6}([\d.]{1,9})\s*Besucher",
}

#: Ohne wenigstens eine dieser Beschriftungen ist es keine Festivalseite,
#: sondern etwa ein Wartungshinweis, der mit „200 OK" ankommt.
MERKMAL = re.compile(r"\b(?:Region|Festivalort):")

#: Eine Absage steht in der Datumszeile unter dem Titel („22. August 2026 -
#: Termin wurde abgesagt!") und im Datenblatt. Der Fließtext zählt nicht: Dort
#: geht es meist um frühere Jahre.
ABSAGE = re.compile(r"\babgesagt\b", re.I)

LEER = re.compile(r"(?i)^(unbekannt|keine angabe|-)$")

#: „Für das Rock am Ring 2027 sind 26 Bands bestätigt:", „… ist eine Band bestätigt:".
#: Ohne Doppelpunkt ist es eine Meldung über ein anderes Festival.
BESTAETIGT = re.compile(r"\b(?:sind|ist) (\d+|eine) Bands? bestätigt ?:")


def acts(s: BeautifulSoup) -> list[str]:
    """Das Line-up: erst die großen Namen, danach mit Kommas alle übrigen.

    Verlinkt ist nur, wer bei festivalhopper eine eigene Karte hat. Bis
    Dezember 2026 zählten allein diese Links: Von 15.079 bestätigten Auftritten
    kamen 8.950 an, und 575 von 632 Line-ups waren lückenhaft. Auf die Namen
    folgen „weitere Bands in Vorbereitung..." und Hinweise der Seite; wo das
    Line-up aufhört, sagt die Zahl davor.
    """
    for absatz in s.find_all("p"):
        if not (m := BESTAETIGT.search(clean(absatz.get_text(" ")))):
            continue
        namen, dabei = [], False
        for teil in absatz.descendants:
            if isinstance(teil, Tag):
                if dabei and teil.name == "a":
                    namen.append(clean(teil.get_text(" ")))
            elif not teil.find_parent("a"):
                text = clean(str(teil))
                if not dabei:
                    dabei = "bestätigt" in text
                    text = text.partition("bestätigt")[2].lstrip(": ")
                namen += filter(None, map(clean, text.split(",")))
        return namen[:int(m[1]) if m[1].isdigit() else 1]
    # Ohne diesen Satz bleiben die Bandkarten. Sie liegen unter /bands/karten/;
    # kürzere /bands/-Adressen sind Menüpunkte
    return [clean(a.get_text()) for a in s.find_all("a", href=True)
            if "/bands/karten/" in a["href"]]


class FestivalHopper(Quelle):
    name = "festivalhopper"
    startseite = FH
    zweck = "deutschsprachig, mit Lineups"

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        if not (xml := netz.fetch(f"{FH}/sitemap-festivals.xml")):
            netz.melde("festivalhopper: Sitemap nicht ladbar")
            return []
        # Das lastmod taugt: Im Vergleich Oktober–Dezember 2026 lasen sich
        # fünf von sechs Stichproben mit gleichem lastmod gleich; bei der
        # sechsten hatte sich nur das Preisfeld geändert
        netz.staende_merken(sitemap_staende(xml))
        muster = re.compile(rf"{FH}/festival/([a-z0-9\-]+?)-((?:19|20)\d{{2}})")
        return [loc for loc in sitemap_adressen(xml)
                if (m := muster.fullmatch(loc)) and int(m.group(2)) >= seit]

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        s = soup(html)
        h1 = s.find("h1")
        if not (roh := clean(h1.get_text()) if h1 else ""):
            return None
        blatt = next(iter(json_ld_events(html)), {})
        zeile = s.find("strong", class_="date")
        abgesagt = (zeile is not None and bool(ABSAGE.search(zeile.get_text()))
                    or "cancelled" in str(blatt.get("eventStatus", "")).lower())

        flach = clean(s.get_text(" ", strip=True))
        if not blatt and not MERKMAL.search(flach):
            return None
        werte = felder(flach, FELDER, LEER)

        # „Bayern , 🇩🇪 Deutschland" — das Land steht hinten, mit Flagge davor.
        # Was kein Land ist („Bayern"), bleibt leer: Ein Name, den wir nicht
        # kennen, soll das Land kosten und nicht das Festival.
        land = land_code(clean(re.sub(r"[^\w ÄÖÜäöüß-]", " ",
                                      werte.get("region", "").split(",")[-1])))
        if not ist_land(land):
            land = ""

        # Der Preis steht in der Feldliste unter „Tickets": „Festivalticket ca.
        # 239€+VVK", „noch kein Preis bekannt" oder „das Festival ist
        # kostenlos !". Der Ticketkasten danach gehört nicht dazu
        # („Southside Festival Tickets bestellen", Konzerte bei ADticket);
        # im Fließtext gelesen, stand er im Oktober 2026 bei 28 von 762
        # Festivals mit im Preis.
        tickets = s.find("dt", title="Tickets")
        eintrag = tickets.find_next_sibling("dd") if tickets else None
        preis = clean(eintrag.get_text(" ")) if eintrag else ""
        # Freier Eintritt ist ein Preis; bis Dezember 2026 fiel er weg, weil
        # der Leser eine Ziffer verlangte (56 Festivals im Oktober 2026)
        if KOSTENLOS.search(preis) and not re.search(r"\d", preis):
            preis = "Kostenlos"
        # Der Kopf der Seite; ändert er seine Form, hilft das Datenblatt. Auf
        # allen 801 Seiten vom Oktober 2026 nannten beide denselben Termin.
        if (tm := TERMIN.search(flach)):
            von, bis = zeit.aus_deutsch(tm.group(1)), zeit.aus_deutsch(tm.group(2) or "")
        else:
            von, bis = (zeit.aus_iso(str(blatt.get(k) or "")) for k in ("startDate", "endDate"))
        return fund(
            self.name, url, ohne_jahr(roh),
            von=von, bis=bis, abgesagt=abgesagt,
            jahr=jahr_aus(roh),
            # „91550 Dinkelsbühl", „CH-8152 Glattbrugg", „RG2 Reading": die
            # Postleitzahl löst fund()
            stadt=werte.get("ort", ""), land=land,
            preis=preis,                      # was kein Preis ist, verwirft fund()
            webseite=erster_link(s, ausser="festivalhopper", ziel_im_text=True,
                                 weg=r"openstreetmap|facebook|instagram|youtube|"
                                     r"twitter|ticket"),
            genre=werte.get("genre", ""), besucher=werte.get("besucher", ""),
            hinweis="" if von else "Termin noch nicht veröffentlicht",
            lineup=[a for a in acts(s) if valid_band(a)],
        )
