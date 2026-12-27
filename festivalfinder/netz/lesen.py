"""Aus einer abgerufenen Seite das herausholen, was maschinenlesbar ist.

Drei Wege, die sich die Quellen teilen: der Elementbaum, die Sitemap
und das Datenblatt nach schema.org. Reine Funktionen ohne Netz — was hier
hineingeht, ist bereits abgerufen.

Der Text stammt von fremden Rechnern und kann kaputt sein. Gesucht wird deshalb
so, dass die Zeit mit der Länge wächst und nicht mit ihrem Quadrat: Ein offenes
`<lastmod>` mit 32.000 Leerzeichen dahinter hielt sonst alle Quellen an, bis
GitHub den Lauf abbrach — Python lässt neben einem Suchmuster keinen anderen
Faden arbeiten.
"""

import json
import re

from bs4 import BeautifulSoup


def soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def sitemap_adressen(xml: str | None) -> list[str]:
    """Alle <loc>-Einträge einer Sitemap."""
    return re.findall(r"<loc>([^<]+)</loc>", xml or "")


def sitemap_staende(xml: str | None) -> dict[str, str]:
    """Adresse → `lastmod` jedes Eintrags einer Sitemap; leer, wo keins steht.

    Für den Abrufer (`staende_merken`): Gleicht das `lastmod` dem beim letzten
    Abruf, muss die Seite nicht neu geholt werden. Die Adresse steht genau so
    da wie in `sitemap_adressen`.
    """
    staende: dict[str, str] = {}
    for eintrag in re.split(r"</(?:url|sitemap)>", xml or ""):
        if (loc := re.search(r"<loc>([^<]+)</loc>", eintrag)):
            lastmod = re.search(r"<lastmod>([^<]{0,80})</lastmod>", eintrag)
            staende[loc.group(1)] = lastmod.group(1).strip() if lastmod else ""
    return staende


def _datenblaetter(html: str) -> list[str]:
    """Der Inhalt jedes `<script type="application/ld+json">`."""
    blaetter = []
    anfang = html.find("<script")
    while anfang >= 0 and (auf := html.find(">", anfang)) >= 0:
        if "application/ld+json" in html[anfang:auf]:
            if (zu := html.find("</script>", auf)) < 0:
                break
            blaetter.append(html[auf + 1:zu])
            auf = zu
        anfang = html.find("<script", auf)
    return blaetter


#: Was in einem Datenblatt als Veranstaltung gilt
_EREIGNIS = {"event", "festival", "musicevent", "musicfestival"}


def json_ld_events(html: str) -> list[dict]:
    """Alle Veranstaltungsblöcke aus dem Datenblatt einer Seite (schema.org).

    Die Blöcke stecken mal einzeln, mal als Liste, mal in einem `@graph` — alle
    drei Formen kommen in den Quellen vor. Auch die Art steht mal als Wort,
    mal als Liste da (`["Event", "Festival"]`). Ein Zeilenumbruch mitten in
    einem Text ist in JSON verboten und kommt trotzdem vor; er allein macht
    ein Datenblatt nicht unlesbar.
    """
    treffer: list[dict] = []
    for blatt in _datenblaetter(html):
        try:
            daten = json.loads(blatt.strip(), strict=False)
        except (ValueError, RecursionError):
            continue
        stapel = daten if isinstance(daten, list) else [daten]
        while stapel:
            d = stapel.pop()
            if not isinstance(d, dict):
                continue
            if isinstance(d.get("@graph"), list):
                stapel.extend(d["@graph"])
            art = d.get("@type")
            if any(str(a).lower() in _EREIGNIS for a in (art if isinstance(art, list) else [art])):
                treffer.append(d)
    return treffer


def erstes_objekt(wert) -> dict:
    """Ein Datenblattfeld, das mal ein Objekt und mal eine Liste ist.

    `location`, `offers` und `performer` kommen in beiden Formen vor; ohne
    diese Vereinheitlichung stünde in jedem Leser dieselbe Fallunterscheidung.
    """
    if isinstance(wert, list):
        wert = wert[0] if wert else {}
    return wert if isinstance(wert, dict) else {}
