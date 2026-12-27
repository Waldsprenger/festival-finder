"""Die offizielle Adresse, wenn eine bessere bekannt ist.

Beim Zusammenführen gewinnt die Quelle, die im Rang vorn steht. Manche nennt aber
noch den Ticketladen von vor fünf Jahren („wurzelfestival2022.reservix.de"), und
die Seite verspricht dahinter „die verbindlichen Termine, Preise und Tickets".
Oft kennt eine andere Quelle die eigene Seite des Festivals, und noch öfter steht
sie bei der Ausgabe vom letzten Jahr.
"""

import re
from collections.abc import Iterable

from ..kern.festival import Festival
from ..kern.fund import Fund
from ..kern.text import city_key, festival_key
from .regeln import ort_deckt_sich

_JAHR = re.compile(r"(?<!\d)20\d\d(?!\d)")


def veraltet(adresse: str, jahr: str) -> bool:
    """Nennt die Adresse ein früheres Jahr als das des Festivals und kein späteres?

    Es zählen nur die zehn Jahre davor: „2000trees.co.uk" heißt so.
    """
    jahre = [int(j) for j in _JAHR.findall(adresse.partition("?")[0])]
    return bool(jahre) and jahr.isdigit() and 0 < int(jahr) - max(jahre) <= 10


def waehlen(festivals: list[Festival], funde: Iterable[Fund] = ()) -> int:
    """Veraltete Adressen ersetzen, wo es eine bessere gibt; sonst bleiben sie.

    Zuerst zählt, was die übrigen Quellen dieses Eintrags nennen, dann die anderen
    Ausgaben desselben Fests, die jüngste voran. Beim Bauen aus dem gespeicherten
    Bestand gibt es keine Funde mehr, nur noch die Ausgaben. Gibt zurück, wie oft.
    """
    je_seite = {(f.quelle, f.url): f.webseite for f in funde}
    ausgaben: dict[tuple[str, str], list[Festival]] = {}
    for f in sorted(festivals, key=lambda f: f.jahr, reverse=True):
        ausgaben.setdefault((festival_key(f.name), f.land), []).append(f)

    ersetzt = 0
    for f in festivals:
        if veraltet(f.webseite, f.jahr):
            andere = [je_seite.get(seite, "") for seite in f.quellen.items()] + [
                x.webseite for x in ausgaben[festival_key(f.name), f.land]
                if ort_deckt_sich(city_key(x.stadt), city_key(f.stadt))]
            if (bessere := [w for w in andere if w and not veraltet(w, f.jahr)]):
                f.webseite = bessere[0]
                ersetzt += 1
    return ersetzt
