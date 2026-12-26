"""festivalfinder.eu — Trefferliste der European Festivals Association.

Klassik, Theater und Osteuropa. Der Filter artDisciplines=music entspricht der
Suche auf der Seite; ohne ihn kämen Film- und Tanzfestivals mit.
"""

import re

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.orte import ist_land, land_code
from ..kern.text import clean
from ..netz import Abrufer, soup
from .basis import Quelle, erster_link, ohne_jahr

FF = "https://www.festivalfinder.eu"

LISTE = re.compile(r'href="(/find-festival-organisations/[a-z0-9\-]+)"')
#: Ein Eintrag der Trefferliste: Bild, Name, Ort, „Next edition: …"
KARTE = re.compile(r'<a href="(/find-festival-organisations/[a-z0-9\-]+)"[^>]*>(.*?)</a>', re.S)
#: „05 Sep 2027"; mehrtägig „07 Oct 2026 - 11 Oct 2026". Seit Dezember 2026
#: steht der September als „Sept" da, deshalb jede Länge, die zeit kennt.
DATUM = re.compile(r"\d{1,2} [A-Za-z]{3,9}\.? \d{4}")
#: So viele Seiten der Trefferliste dürfen hintereinander ausfallen, bevor das
#: Blättern aufgibt. Bis Dezember 2026 endete es an der ersten, die nicht kam:
#: Eine einzige Seite, die nach vier Bitten um Ruhe (429) fehlte, kostete alle
#: Einträge dahinter ihren neuen Stand.
AUSFAELLE_IN_FOLGE = 3


class FestivalFinderEu(Quelle):
    name = "festivalfinder"
    startseite = FF
    zweck = "Klassik, Theater und Osteuropa"

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        """Die Trefferliste blättert über den Pfad: /p2, /p3 und so fort.

        Eine Sitemap der Festivals gibt es nicht. Dafür zeigt die Liste je
        Festival Name, Ort und nächsten Termin; solange dieser Eintrag gleich
        bleibt, holt der Abrufer die Seite des Festivals nicht neu. Im Lauf
        vom 14. Dezember 2026 brauchte festivalfinder.eu für 2.273 Seiten
        2 Stunden 34 Minuten, weil es immer wieder um Ruhe bat (429).
        """
        links: dict[str, None] = {}
        ausfaelle = 0
        for seite in range(1, 260):
            pfad = f"{FF}/find-festival-organisations" + ("" if seite == 1 else f"/p{seite}")
            listenseite = f"{pfad}?query&country&daterange&artDisciplines%5B0%5D=music"
            # Eine Listenseite nennt immer Festivals. Fehlseiten kommen hier mit
            # „200 OK"; ohne die Prüfung sähe eine aus wie das Ende der Liste,
            # und alles dahinter fehlte, ohne dass es jemand erführe.
            if not (html := netz.fetch(listenseite, pruefen=LISTE.search)):
                # Hinter der letzten Seite zeigt die Liste wieder die letzte
                # (unten: nichts Neues). Gibt es eine Seite nicht, weist der
                # Rechner ab oder ist der Lauf um, ist das Blättern zu Ende;
                # die Gründe nennt der Abrufer selbst.
                if (listenseite in netz.verschwunden or netz.weist_ab(listenseite)
                        or netz.unerreichbar(listenseite) or netz.frist_um()):
                    break
                # Sonst fehlt nur diese Seite. Ihre Festivals bleiben mit dem
                # Stand des letzten Laufs im Bestand.
                netz.melde(f"Trefferliste nicht ladbar: {listenseite}")
                ausfaelle += 1
                if ausfaelle >= AUSFAELLE_IN_FOLGE:
                    break
                continue
            ausfaelle = 0
            netz.staende_merken({FF + adresse: clean(re.sub(r"<[^>]+>", " ", eintrag))
                                 for adresse, eintrag in KARTE.findall(html)})
            neu = {FF + t for t in LISTE.findall(html)} - set(links)
            if not neu:
                break
            links.update(dict.fromkeys(neu))
        return list(links)

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        s = soup(html)
        # Die ersten beiden <h1> gehören dem Cookie-Hinweis, deshalb der Titel.
        # Fehlseiten antworten mit 200, erkennbar nur an ihrem Text.
        titel = clean(s.title.get_text()) if s.title else ""
        name = re.sub(r"\s*[-–|]\s*European Festivals Association\s*$", "", titel)
        if not name or name.lower().startswith("we could not find"):
            return None

        # Der Kopf der Seite nennt den nächsten Termin und darunter jeden
        # Spielort („Delft, Netherlands"); frühere Ausgaben folgen weiter
        # unten. Bis Dezember 2026 suchte der Leser die erste Spanne im
        # Seitentext und den Ort gleich dahinter. Eintägige Festivals und
        # solche mit mehreren Spielorten fielen so durch: 479 von 2.103.
        kalender = s.find("i", class_="icon--calendar")
        termin = DATUM.findall(kalender.parent.get_text(" "))[:2] if kalender else []
        ort = s.find("i", class_="icon--location-on")
        angabe = ort.find_next_sibling("span") if ort else None
        # „Holt, Norfolk, United Kingdom": vorn die Stadt, hinten das Land
        teile = [clean(t) for t in angabe.get_text(" ").split(",")] if angabe else []
        stadt, land = (teile[0], land_code(teile[-1])) if len(teile) > 1 else ("", "")
        if not termin or not ist_land(land):
            return None

        von = zeit.aus_englisch(termin[0])
        return fund(
            self.name, url, ohne_jahr(name),
            von=von, bis=zeit.aus_englisch(termin[-1]),
            stadt=stadt, land=land,
            webseite=erster_link(s, text="visit website"),
            hinweis="" if von else "Termin noch nicht veröffentlicht",
        )
