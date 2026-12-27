"""Ein Fund: was eine Quelle über eine Veranstaltung hergibt.

Ein eingefrorener Datensatz mit festen Feldern: Ein Tippfehler im Feldnamen
wirft sofort, und nach dem Bauen lässt sich nichts mehr heimlich ändern.

`fund()` ist der Trichter, durch den jede Quelle geht. Hier steht, was für alle
Quellen gilt — und nirgends sonst.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import parse_qsl, unquote, urlsplit, urlunsplit

from . import geld, orte, text


@dataclass(frozen=True, slots=True)
class Fund:
    """Was eine Quelle liefert — geprüft und geradegezogen. Gebaut wird ein
    Fund über `fund()`, nicht über den Konstruktor: Nur dort laufen die
    Prüfungen."""

    quelle: str
    url: str
    name: str
    von: date | None = None
    bis: date | None = None
    jahr: str = ""
    stadt: str = ""
    land: str = ""
    ort: str = ""                       # Spielstätte
    plz: str = ""
    lat: float | None = None
    lon: float | None = None
    preis: str = ""
    webseite: str = ""
    genre: str = ""
    besucher: str = ""
    hinweis: str = ""
    abgesagt: bool = False
    lineup: tuple[str, ...] = field(default_factory=tuple)
    #: Wie viele hineinpassen; das ist nicht, wie viele kommen
    kapazitaet: str = ""


#: Was als Ortsname dasteht, aber keiner ist: eine Jahreszahl gehört zum
#: Festivalnamen („Immergut Festival 2026" stand bei 24 Festivals im
#: Ortsfeld), eine Wikidata-Kennung („Q226941") zum Datenblatt dahinter.
_KEIN_ORT = re.compile(r"\b(?:19|20)\d\d\b|^Q\d+$")
#: Ein halbes Emoji: Schneidet eine Quelle ihren Text mitten im Zeichen ab,
#: steht im Datenblatt nur die erste Hälfte. Als UTF-8 lässt sie sich nicht
#: schreiben, und daran scheiterte der ganze Lauf, nicht nur dieses Festival.
_HALBES_ZEICHEN = re.compile("[\ud800-\udfff]")


def fund(quelle: str, url: str, name: str, *,
         von: date | None = None, bis: date | None = None, jahr: str = "",
         stadt: str = "", land: str = "", ort: str = "", plz: str = "",
         lat: float | None = None, lon: float | None = None,
         preis: str = "", webseite: str = "", genre: str = "",
         besucher: str = "", hinweis: str = "", abgesagt: bool = False,
         lineup=None, kapazitaet: str = "") -> Fund:
    """Ein Fund, wie ihn alle Quellen abliefern. Geradegezogen wird hier:

    * Der Name folgt `data/festival_aliase.json`, wo kein Buchstabenvergleich
      hilft.
    * Ein Termin, der vor seinem Anfang endet, ist keiner (festivalabroad:
      NorthSide vom 12. bis 6. Juni). Ohne Termin findet der Eintrag über Ort
      und Namen zu dem, den die anderen Quellen datieren.
    * Nennt eine Quelle kein Ende, bleibt es offen. Früher galt der Beginn als
      Ende, und ein Fest von vier Tagen stand eintägig da, weil die eine Quelle
      ohne Ende vor den dreien mit Ende kam. Eintägig wird erst, wofür am
      Schluss niemand ein Ende kennt (`bund.lauf`).
    * Das Jahr richtet sich nach dem Termin, nicht nach dem Titel.
    * Das Land als Kürzel, nicht als Name.
    * Die Postleitzahl gehört ins Postleitzahlfeld, nicht vor den Ortsnamen;
      eine Jahreszahl oder Wikidata-Kennung ist kein Ort.
    * Eine Spielstätte, die nur den Ort wiederholt, sagt nichts — auf der
      Karte stand sonst „Winnipeg, Winnipeg, CA", bei allen 2.960 Funden
      einer Quelle.
    * Eine Koordinate muss auf der Erde liegen, nicht bei null Grad null — und
      in dem Land, das die Quelle nennt.
    * Preis, Besucherzahl und Webseite müssen sein, was sie behaupten; aus der
      Webseite fallen Werbeparameter wie `utm_source=wannafest`.
    * Die Kapazität steht für sich: Ins Ulmer Zelt passen 1.000 Menschen, und
      über den Sommer kommen 80.000.
    * Ein Act steht einmal im Lineup, auch wenn er an zwei Tagen spielt.
    * Halbe Emojis fallen aus allen Texten heraus.
    """
    name, stadt, land, ort, plz, preis, webseite, genre, besucher, hinweis = map(
        _heil, (name, stadt, land, ort, plz, preis, webseite, genre, besucher, hinweis))
    if not von or (bis and bis < von):
        von = bis = None                 # auch ein Ende ohne Anfang ist kein Termin
    if not orte.punkt_plausibel(lat, lon) or not orte.punkt_passt_zum_land(lat, lon, land):
        lat = lon = None
    stadt, plz = text.plz_und_stadt(stadt, plz)
    if _KEIN_ORT.search(stadt):
        stadt = ""
    ort = text.clean(ort)
    if ort.casefold() == stadt.casefold():
        ort = ""
    return Fund(
        quelle=quelle, url=url, name=text.festival_name(name),
        von=von, bis=bis,
        jahr=str(von.year) if von else jahr,
        stadt=stadt, land=orte.land_code(land), ort=ort, plz=plz,
        lat=lat, lon=lon,
        preis=geld.ist_preis(preis), webseite=adresse(webseite),
        genre=genre, besucher=text.besucherzahl(besucher),
        hinweis=hinweis, abgesagt=abgesagt,
        lineup=tuple(dict.fromkeys(filter(None, map(_heil, lineup or ())))),
        kapazitaet=text.besucherzahl(kapazitaet),
    )


def _heil(t):
    """Der Text ohne halbe Zeichen; was keine hat, bleibt, wie es ist."""
    if isinstance(t, str) and _HALBES_ZEICHEN.search(t):
        return _HALBES_ZEICHEN.sub("", t).strip()
    return t


#: Woran Werbenetze und soziale Netze einen Klick wiedererkennen. Die Seite öffnet
#: sich auch ohne; wer dem Link folgt, reichte sonst die Kennung eines Fremden weiter.
_KLICKKENNUNG = re.compile(
    r"(?:utm|gad|mc)_.*|(?:fb|g|d|y|tt|tw)clid|msclkid|[gw]braid|igsh(?:id)?|"
    r"mibextid|msockid|psln|srsltid|_ga|_gl", re.I)
#: Worin eine Umleitung ihr Ziel nennt: Partnernetze, Facebook, Google
_ZIEL = {"u", "url", "ued", "murl", "q", "wgtarget", "destination", "redirect"}


def adresse(wert: str) -> str:
    """Eine Adresse, die mit http beginnt und einen Rechner nennt — ohne
    Werbeparameter und ohne Umweg.

    Acht Karten trugen einen Verweis auf „None", weil ein Datenblattfeld null
    hieß. Und wannafest hängt an 1.054 Adressen „?utm_source=wannafest" an.
    festivalplaner nennt als offizielle Seite mitunter nur „https://". Der
    Verweis der Griztronics führte über das Partnernetz von Ticketmaster
    („ticketmaster.evyy.net/…?u=https%3A%2F%2Fwww.ticketmaster.com…").
    """
    wert = (wert or "").strip()
    if not wert.lower().startswith("http"):
        return ""
    try:
        teile = urlsplit(wert)
    except ValueError:                   # „https://[…" ist kein Rechner
        return ""
    if "." not in (teile.hostname or ""):
        return ""
    for name, ziel in parse_qsl(teile.query):
        if name.lower() in _ZIEL and (direkt := adresse(ziel)):
            return direkt
    # Den Rest Zeichen für Zeichen stehen lassen, auch „?tickets" ohne Wert
    rest = [p for p in teile.query.split("&")
            if not _KLICKKENNUNG.fullmatch(unquote(p.partition("=")[0]))]
    return wert if "&".join(rest) == teile.query else urlunsplit(
        teile._replace(query="&".join(rest)))
