"""Meinen zwei Ortsangaben denselben Ort?

Oft sagt es der Name: „Oberndorf" und „Oberndorf am Neckar". Wo er es nicht
tut, hilft die Karte: „Lüttich" und „Liège", „Kattowitz" und „Katowice" liegen
auf demselben Punkt, Bonn und Köln nicht.

Die Tabellen dafür liegen ohnehin im Projekt: der Geo-Cache mit den Orten, nach
denen schon einmal gefragt wurde, und das Ortsverzeichnis. Gelesen werden sie
erst, wenn der Name allein nicht reicht. Fehlen sie oder kennen sie einen Ort
nicht, bleibt die Frage offen (`None`) — wer fragt, entscheidet dann selbst.
"""

import math
from functools import cache

from ..kern.festival import Festival
from ..kern.orte import land_code, punkt_passt_zum_land
from ..kern.text import city_key
from ..pfade import DATA, lies_json
from .regeln import ort_deckt_sich

#: Bis hierher sind es Gemeinde und Ortsteil oder Nachbarorte: Das Reeperbahn
#: Festival bleibt in Hamburg, das Irish Folk Festival zieht weiter.
NACHBARN_KM = 15

Punkt = tuple[float, float]


@cache
def tabelle() -> dict[tuple[str, str], list[Punkt]]:
    """(Ortsschlüssel, Land) → die Punkte aller Orte, die so heißen."""
    orte: dict[tuple[str, str], list[Punkt]] = {}
    for schluessel, wert in (lies_json(DATA / "geo.json", {}) or {}).items():
        ort, _, land = schluessel.partition("|")
        land = land_code(land)
        lat, lon = (wert or {}).get("lat"), (wert or {}).get("lon")
        # Zu Sevilla hatte der Geokodierer einmal Buenos Aires geantwortet
        if land and punkt_passt_zum_land(lat, lon, land):
            orte.setdefault((city_key(ort), land), []).append((lat, lon))
    for name, lat, lon, land in lies_json(DATA / "gazetteer.json", []) or []:
        orte.setdefault((city_key(name), land), []).append((lat, lon))
    return orte


def entfernung(a: Festival, b: Festival) -> float | None:
    """Kilometer zwischen den Orten zweier Feste; None, wenn einer unbekannt ist.

    Heißen mehrere Orte gleich, zählt das nächste Paar.
    """
    punkte_a, punkte_b = _punkte(a, b.land), _punkte(b, a.land)
    if not punkte_a or not punkte_b:
        return None
    return min(_km(p, q) for p in punkte_a for q in punkte_b)


def _punkte(f: Festival, ersatzland: str) -> list[Punkt]:
    """Wo ein Fest liegt: nach seinem Ortsnamen, sonst nach seinem Datenblatt."""
    gefunden = tabelle().get((city_key(f.stadt), f.land or ersatzland))
    return gefunden or ([(f.lat, f.lon)] if f.lat is not None else [])


def _km(p: Punkt, q: Punkt) -> float:
    """Luftlinie. Auf diese kurzen Strecken genügt die Erde als Ebene."""
    breite = math.radians((p[0] + q[0]) / 2)
    return 111.2 * math.hypot(p[0] - q[0], (p[1] - q[1]) * math.cos(breite))


def derselbe_ort(a: Festival, b: Festival) -> bool | None:
    """Liegen zwei Feste am selben Ort? None, wenn das nicht zu klären ist.

    Manche Quelle schreibt die Spielstätte ins Ortsfeld („Airport Weeze").
    Deshalb zählt auch, wenn der Ort der einen Seite die Spielstätte der
    anderen ist. Und dieselbe Postleitzahl: „Alfeld OT Wispenstein" kennt
    keine Karte, „Alfeld (Leine)" hat dieselbe 31061.
    """
    if not a.stadt or not b.stadt:
        return None
    if a.plz and a.plz == b.plz and (a.land or b.land) == (b.land or a.land):
        return True
    ort_a, ort_b = city_key(a.stadt), city_key(b.stadt)
    if (ort_deckt_sich(ort_a, ort_b) or ort_deckt_sich(ort_a, city_key(b.ort))
            or ort_deckt_sich(city_key(a.ort), ort_b)):
        return True
    km = entfernung(a, b)
    return None if km is None else km <= NACHBARN_KM
