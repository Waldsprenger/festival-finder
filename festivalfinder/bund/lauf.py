"""Aus vielen Funden ein Bestand.

Zuerst wird die Reihenfolge festgelegt. Die Seiten kommen aus vier Fäden
zurück, also jedes Mal anders, und die Stufen sind nicht vollständig
reihenfolgeunabhängig: Verschmilzt A mit B, findet C danach vielleicht keinen
Partner mehr. Bei acht Quellen fiel das nicht auf, bei zwölf unterschieden sich
zwei Läufe über denselben Funden um bis zu 29 Festivals — ohne dass sich an den
Quellen etwas geändert hätte.
"""

from datetime import date, timedelta

from ..kern import zeit
from ..kern.festival import Festival
from ..kern.fund import Fund
from ..kern.orte import land_code, punkt_passt_zum_land
from ..kern.text import Kuerzel, city_key, festival_key
from ..quellen import RANG
from . import bandnamen
from .regeln import dieselbe_veranstaltung, namen_verwandt, ort_deckt_sich
from .stufen import NACH_STUFE1, NAHER_TERMIN, stufe1_exakt

#: So lange bleibt eine Ausgabe nach ihrem letzten Tag im Bestand, auch wenn
#: keine Quelle sie mehr führt. Auf der Seite erscheint sie nur, wenn der
#: gewählte Zeitraum so weit zurückreicht; Suchen nach vorn sehen sie nicht.
AUFBEWAHREN_TAGE = 500


def zusammenfuehren(funde: list[Fund], namen: dict[str, str],
                    kuerzel: Kuerzel) -> list[Festival]:
    """Alle Funde zu Festivals bündeln, chronologisch sortiert."""
    funde = sorted(funde, key=lambda f: (RANG.get(f.quelle, 99), f.url, f.name))

    bestand = stufe1_exakt(funde, namen, kuerzel.band_key, RANG)
    for stufe in NACH_STUFE1:
        stufe(bestand)

    festivals = list(bestand.values())
    for f in festivals:
        f.land = land_code(f.land)
        # Noch einmal, jetzt gegen das zusammengetragene Land: Beim
        # Verschmelzen kann die Koordinate der einen Quelle auf das Land der
        # anderen treffen. So stand Lollapalooza Berlin in Chicago, obwohl jede
        # Quelle für sich stimmig war.
        if not punkt_passt_zum_land(f.lat, f.lon, f.land):
            f.lat = f.lon = None

    festivals.sort(key=_reihenfolge)
    _kennungen_eindeutig(festivals)
    return festivals


def untergrenze(heute: date, seit: int) -> date:
    """Bis wohin der Bestand zurückreicht, gemessen am letzten Festivaltag.

    Bis Dezember 2026 schnitt der Lauf am Jahreswechsel: Am ersten Montag im
    Januar fiel der ganze Vorjahrgang heraus, mitten in der Zeit, in der die
    Seite am meisten gefragt ist. Jetzt sind es `AUFBEWAHREN_TAGE`. Ein
    Archivlauf (`--since 2006`) reicht weiter zurück; er holt die alten
    Jahrgänge ja eigens.
    """
    return min(heute - timedelta(days=AUFBEWAHREN_TAGE), date(seit, 1, 1))


def vergangene_behalten(festivals: list[Festival], alt: list[Festival], heute: date,
                        grenze: date, aktiv: set[str]) -> int:
    """Vergangene Ausgaben aus dem letzten Bestand, die keine Quelle mehr führt.

    Die Quellen räumen ein Fest ab, sobald es vorbei ist, jede zu ihrer Zeit.
    Übernommen wird aus `alt`, was vorbei ist, aber noch nicht vor `grenze`
    endete, und was nicht ohnehin noch dasteht. Das kann es auch unter neuem
    Namen: Räumt die Quelle ab, die bisher den Namen gab, gibt ihn jetzt eine
    andere.

    Nicht übernommen wird, woran eine Quelle beteiligt war, die nicht mehr in
    `aktiv` steht. Ruht eine Quelle oder ist sie entfernt, sollen ihre Daten
    gehen, auch die alten; welche Angaben eines Eintrags von ihr stammen, weiß
    der Bestand nicht mehr.

    Ergänzt `festivals` und ordnet neu; gibt zurück, wie viele dazukamen.
    """
    nach_woche: dict[tuple[str, int], list[Festival]] = {}
    for f in festivals:
        if f.von:
            nach_woche.setdefault((f.land, _woche(f.von)), []).append(f)

    def steht_noch_da(a: Festival) -> bool:
        w = _woche(a.von)
        return any(_dieselbe_ausgabe(a, b)
                   for land in {a.land, ""}
                   for k in range(w - 3, w + 4)
                   for b in nach_woche.get((land, k), ()))

    dazu = [a for a in alt
            if a.von and grenze <= (a.bis or a.von) < heute
            and a.quellen and set(a.quellen) <= aktiv
            and not steht_noch_da(a)]
    if dazu:
        festivals.extend(dazu)
        festivals.sort(key=_reihenfolge)
        _kennungen_eindeutig(festivals)
    return len(dazu)


def _woche(tag: date) -> int:
    return tag.toordinal() // 7


def _dieselbe_ausgabe(a: Festival, b: Festival) -> bool:
    """Steht die alte Ausgabe `a` als `b` noch im Bestand?

    Der Termin muss passen, auf zwei Wochen genau wie beim Zusammenführen. Bei
    verwandtem statt gleichem Namen muss zusätzlich der Ort passen: Zwei
    Stadtfeste am selben Wochenende sind zwei Feste. Lieber fehlt einmal eine
    alte Ausgabe als dass ein Fest doppelt dasteht.
    """
    if not (zeit.ueberlappt(a.von, a.bis, b.von, b.bis)
            or abs((a.von - b.von).days) <= NAHER_TERMIN):
        return False
    if festival_key(a.name) == festival_key(b.name):
        return True
    ort = (not a.stadt or not b.stadt
           or ort_deckt_sich(city_key(a.stadt), city_key(b.stadt)))
    return ort and (namen_verwandt(a.name, b.name)
                    or dieselbe_veranstaltung(a.name, b.name, a.stadt))


def _kennungen_eindeutig(festivals: list[Festival]) -> None:
    """Jedem Festival seine eigene Kennung.

    Bo-Mit-Rock im März und im September, Edgefest in Kanada und in
    Neuseeland: Name, Jahr und Ort sind gleich, Preisgeschichte und Neuzugänge
    gehören trotzdem getrennt. Der früheste Eintrag behält die bisherige
    Kennung — so wird kein schon bekanntes Fest über Nacht „neu" —, die übrigen
    bekommen ihr Land oder, im selben Land, ihren Termin dazu.
    """
    gruppen: dict[str, list[Festival]] = {}
    for f in festivals:
        gruppen.setdefault(f.kennung, []).append(f)
    vergeben = set(gruppen)
    for gruppe in gruppen.values():
        if len(gruppe) < 2:
            continue
        erster, *rest = sorted(gruppe, key=lambda f: (f.von or date.max, f.land, f.name))
        for f in rest:
            zusatz = (f.land if f.land != erster.land
                      else f.von.isoformat() if f.von else f.land) or "2"
            f.zusatz = zusatz
            n = 2
            while f.kennung in vergeben:
                f.zusatz, n = f"{zusatz}-{n}", n + 1
            vergeben.add(f.kennung)


def _reihenfolge(f: Festival):
    """Chronologisch, bei gleichem Termin alphabetisch.

    Das Jahr kann vom Termin abweichen: Verschmilzt ein terminloser Eintrag mit
    einem datierten, bringt er sein leeres Jahr mit. Dann zählt der Termin.
    """
    jahr = f.jahr or (str(f.von.year) if f.von else "") or "9999"
    monat = f"{f.von.month:02d}" if f.von else "99"
    tag = f"{f.von.day:02d}" if f.von else "99"
    return (jahr, monat, tag, f.name.casefold())


def vorbereiten(funde: list[Fund]) -> tuple[dict[str, str], dict, list[str], Kuerzel]:
    """Bandnamen ordnen, bevor zusammengeführt wird.

    Gibt die verbindlichen Schreibweisen zurück, die Statistik dazu, die
    abgeschalteten Kürzel und die Kürzeltabelle dieses Laufs.
    """
    kuerzel = Kuerzel()
    doppelt = bandnamen.kollisionen(funde, kuerzel)
    namen, statistik = bandnamen.verzeichnis(funde, kuerzel)
    return namen, statistik, doppelt, kuerzel
