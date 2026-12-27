"""Wann ist es — und ist es ein Fest oder sind es zwei?

Die Quellen datieren dasselbe Fest verschieden: Die eine zählt den Anreisetag
mit, die andere nennt nur den Haupttag, die dritte rechnet bis zum Morgen
danach. Welche recht hat, weiß der Lauf nicht. Er lässt sie abstimmen
(`zeitraum`).

Davor steht die andere Frage: Manche Feste gibt es zweimal im Jahr, im Mai und
im Oktober oder an zwei Wochenenden hintereinander. Woran das zu erkennen ist
und woran ein bloßer Irrtum, steht in `ausgaben`.
"""

from collections import Counter
from collections.abc import Callable, Iterable
from datetime import date, timedelta
from typing import NamedTuple

from ..kern.fund import Fund
from ..kern.orte import GEHOERT_ZU

#: So weit dürfen zwei Termine auseinanderliegen und noch dasselbe Fest sein.
#: Die Quellen zählen Anreise- und Aufbautage verschieden und datieren
#: mehrtägige Feste mal auf den ersten, mal auf den Haupttag.
NAHER_TERMIN = 14

#: Nennt eine Quelle kein Ende, dauert das Fest vermutlich ein Wochenende: So
#: weit reicht ihre Angabe, wenn zu klären ist, ob andere dieselben Tage meinen
OFFENES_ENDE = timedelta(days=2)

#: Quellen, deren Termin nur zählt, wenn sonst niemand einen nennt. wannafest
#: führt mehrtägige Feste meist mit dem letzten Tag und rechnet ihn bis zum
#: Morgen danach: Bei 144 Festen, für die sich zwei andere Quellen einig sind,
#: stimmte dort der Beginn 33-mal und das Ende 45-mal.
UNSCHARF = frozenset({"wannafest"})

#: Länger als dies dauert kaum ein Fest …
SEHR_LANG = 31
#: … und nennt jemand höchstens so viele Tage, war das lange Ende ein Tippfehler
KURZ = 14


class Angabe(NamedTuple):
    """Der Termin, den eine Quelle nennt."""

    rang: int
    quelle: str
    von: date
    #: None, wenn die Quelle kein Ende nennt. Das ist etwas anderes als ein
    #: eintägiges Fest: Wer kein Ende kennt, darf niemanden überstimmen.
    bis: date | None

    @property
    def ende(self) -> date:
        return self.bis or self.von


def tage(von: date, bis: date | None) -> int:
    """Wie viele Tage ein Fest dauert; ein einzelner Tag ist einer."""
    return ((bis or von) - von).days + 1


def anderes_land(a: str, b: str) -> bool:
    """Zwei verschiedene Länder — ein Überseegebiet zählt zu seinem Staat."""
    return bool(a and b) and a != b and GEHOERT_ZU.get(a) != b and GEHOERT_ZU.get(b) != a


# --------------------------------------------------------------------------
# Abstimmen
# --------------------------------------------------------------------------

def zeitraum(angaben: list[Angabe]) -> tuple[date, date | None]:
    """Beginn und Ende, wie die meisten Quellen sie nennen.

    Abgestimmt wird unter denen, deren Angaben sich überschneiden. Steht eine
    Quelle mit einem ganz anderen Termin allein, zählt sie nicht mit
    (festival-alarm datierte Elbjazz auf den Juni). Beginn und Ende werden
    getrennt gezählt; bei Gleichstand entscheidet der Rang der Quelle.

    Nicht der früheste Beginn und das späteste Ende: Dann gewänne immer, wer
    sich nach außen irrt. Und nicht die ranghöchste Quelle allein: Für „Rock
    das Ding" in Balge nannte sie nur den Samstag, drei andere auch den Freitag.
    """
    genaue = [a for a in angaben if a.quelle not in UNSCHARF]
    einig = max(_ueberschneidende(_je_quelle(genaue or angaben)),
                key=lambda gruppe: (len({a.quelle for a in gruppe}),
                                    -min(a.rang for a in gruppe)))
    von = _mehrheit(einig, lambda a: a.von)
    mit_ende = [a for a in einig if a.bis and a.bis >= von]
    bis = _mehrheit(mit_ende, lambda a: a.bis)
    if tage(von, bis) > SEHR_LANG:
        # „20.08. bis 22.12." statt 22.08.: Ein vertippter Monat reicht, und das
        # Fest steht in jeder Suche des Herbstes
        kurz = [a for a in mit_ende if 1 < tage(a.von, a.bis) <= KURZ]
        if len({a.quelle for a in kurz}) >= 2:
            bis = _mehrheit(kurz, lambda a: a.bis)
    return von, bis


def _mehrheit(angaben: list[Angabe], feld: Callable[[Angabe], date]) -> date | None:
    """Der Wert, den die meisten Quellen nennen; bei Gleichstand der Rang."""
    quellen: dict[date, set[tuple[int, str]]] = {}
    for a in angaben:
        quellen.setdefault(feld(a), set()).add((a.rang, a.quelle))
    if not quellen:
        return None
    return max(quellen, key=lambda wert: (len(quellen[wert]), -min(quellen[wert])[0],
                                          -wert.toordinal()))


def _je_quelle(angaben: Iterable[Angabe]) -> list[Angabe]:
    """Aneinandergrenzende Tage einer Quelle werden eine Angabe.

    festivalticker führt das „Irish Heartbeat Festival" in Eisleben mit einer
    Seite je Abend: Das sind zwei Tage eines Festes.
    """
    fertig: list[Angabe] = []
    for a in sorted(set(angaben), key=lambda a: (a.rang, a.quelle, a.von, a.ende)):
        if fertig and fertig[-1].quelle == a.quelle and _schliesst_an(fertig[-1].ende, a.von):
            vorige = fertig.pop()
            bis = max(vorige.ende, a.ende) if vorige.bis or a.bis or a.von > vorige.von else None
            a = vorige._replace(bis=bis)
        fertig.append(a)
    return fertig


def _schliesst_an(ende: date, beginn: date) -> bool:
    return beginn <= ende + timedelta(days=1)


def _ueberschneidende(angaben: list[Angabe]) -> list[list[Angabe]]:
    """Angaben, die sich überschneiden, jeweils zusammen."""
    gruppen: list[list[Angabe]] = []
    ende = date.min
    for a in sorted(angaben, key=lambda a: (a.von, a.ende)):
        if gruppen and a.von <= ende:
            gruppen[-1].append(a)
        else:
            gruppen.append([a])
            ende = date.min
        ende = max(ende, a.bis or a.von + OFFENES_ENDE)
    return gruppen


# --------------------------------------------------------------------------
# Ausgaben trennen
# --------------------------------------------------------------------------

class Ausgabe:
    """Die Funde, die zu einer Ausgabe eines Festes gehören."""

    def __init__(self, funde: Iterable[Fund] = ()):
        self.funde = list(funde)
        datierte = [f for f in self.funde if f.von]
        #: Die Tage, an denen die Ausgabe zu erkennen ist: die ihrer ersten Quelle
        self.von = min((f.von for f in datierte), default=None)
        self.bis = max((f.bis or f.von for f in datierte), default=None)
        #: Was jeder Fund zum Termin sagt, für die Abstimmung in `zeitraum`;
        #: None bei einem Fund ohne Termin
        self.angaben: list[Angabe | None] = []

    @property
    def quellen(self) -> set[str]:
        return {f.quelle for f in self.funde}

    @property
    def land(self) -> str:
        return next((f.land for f in self.funde if f.land), "")

    def ueberschneidet(self, andere: "Ausgabe") -> bool:
        return self.von <= andere.bis and andere.von <= self.bis

    def abstand(self, andere: "Ausgabe") -> int:
        return abs((self.von - andere.von).days)


def ausgaben(funde: list[Fund], rang: dict[str, int]) -> list[Ausgabe]:
    """Funde mit gleichem Namen, Jahr und Ort auf die Ausgaben verteilen.

    Zwei Ausgaben sind es, wenn

    * eine Quelle selbst zwei getrennte Termine nennt: „Bo-Mit-Rock" im März
      und im September, das Mittelalterfest in Bückeburg an zwei Wochenenden;
    * mindestens zwei Quellen gemeinsam auf einem anderen Termin stehen als die
      übrigen: „London Calling" in Amsterdam gibt es im Mai und im Oktober, und
      jede Quelle führt nur eines davon;
    * die Länder verschieden sind und die Termine weit auseinanderliegen:
      „Bergenfest" in Norwegen, „Bergen Live" in den Niederlanden.

    Nennt dagegen eine einzelne Quelle einen abweichenden Termin, irrt sie
    meist. Dann bleibt es bei einer Ausgabe.

    Funde ohne Termin schließen sich der Ausgabe an, wenn es nur eine gibt.
    Sonst bleiben sie für sich, bis Stufe 6 weiß, welche gemeint ist.
    """
    laeufe = _laeufe([f for f in funde if f.von])
    termine_je_quelle = Counter(lauf.funde[0].quelle for lauf in laeufe)

    def nennt_mehrere(lauf: Ausgabe) -> bool:
        return termine_je_quelle[lauf.funde[0].quelle] > 1

    # Wer selbst mehrere Termine nennt, kennt sich aus und kommt zuerst dran
    laeufe.sort(key=lambda lauf: (not nennt_mehrere(lauf),
                                  rang.get(lauf.funde[0].quelle, len(rang)), lauf.von))
    feste: list[Ausgabe] = []
    abseits: list[Ausgabe] = []
    for lauf in laeufe:
        if (ziel := _nahe(feste, lauf)):
            ziel.funde += lauf.funde
        elif not feste or nennt_mehrere(lauf):
            feste.append(lauf)
        else:
            abseits.append(lauf)

    mehrere = len(feste) > 1
    while abseits:
        lauf = abseits.pop(0)
        einig = [x for x in abseits if x.ueberschneidet(lauf)]
        if (ziel := _nahe(feste, lauf)):
            ziel.funde += lauf.funde
        elif mehrere or einig or anderes_land(lauf.land, feste[0].land):
            for x in einig:
                abseits.remove(x)
                lauf.funde += x.funde
            feste.append(lauf)
        else:
            feste[0].funde += lauf.funde

    ohne_termin: list[Ausgabe] = []
    for f in (f for f in funde if not f.von):
        ziel = [x for x in feste if not anderes_land(x.land, f.land)]
        if len(ziel) != 1:
            ziel = [x for x in ohne_termin if not anderes_land(x.land, f.land)]
        if ziel:
            ziel[0].funde.append(f)
        else:
            ohne_termin.append(Ausgabe([f]))

    alle = feste + ohne_termin
    platz = {id(f): n for n, f in enumerate(funde)}
    for fest in alle:
        fest.funde.sort(key=lambda f: platz[id(f)])     # die beste Quelle zuerst
        fest.angaben = [_angabe(f, fest, feste, rang) for f in fest.funde]
    return alle


def _angabe(f: Fund, fest: Ausgabe, feste: list[Ausgabe],
            rang: dict[str, int]) -> Angabe | None:
    """Was ein Fund zum Termin seiner Ausgabe sagt.

    Fasst eine Quelle zwei Wochenenden zu einer Spanne zusammen (Zugvögel in
    Hellenthal: „31.07. bis 09.08."), sagt sie nichts darüber, wann das erste
    zu Ende ist.
    """
    if not f.von:
        return None
    umfasst = any(x is not fest and f.von <= x.von <= (f.bis or f.von) for x in feste)
    return Angabe(rang.get(f.quelle, len(rang)), f.quelle, f.von,
                  None if umfasst else f.bis)


def _laeufe(funde: list[Fund]) -> list[Ausgabe]:
    """Je Quelle ihre Termine; aneinandergrenzende Tage sind einer."""
    laeufe: list[Ausgabe] = []
    for f in sorted(funde, key=lambda f: (f.quelle, f.von, f.bis or f.von, f.url)):
        voriger = laeufe[-1] if laeufe else None
        if (voriger and voriger.funde[0].quelle == f.quelle
                and _schliesst_an(voriger.bis, f.von)
                and not anderes_land(voriger.land, f.land)):
            laeufe[-1] = Ausgabe([*voriger.funde, f])
        else:
            laeufe.append(Ausgabe([f]))
    return laeufe


def _nahe(feste: list[Ausgabe], lauf: Ausgabe) -> Ausgabe | None:
    """Die Ausgabe, die dieser Termin meint: eine, mit der er sich überschneidet,
    sonst die nächste in der Nähe. Was dieselbe Quelle trennt, bleibt getrennt."""
    fremde = [x for x in feste if not x.quellen & lauf.quellen]
    passend = ([x for x in fremde if x.ueberschneidet(lauf)]
               or [x for x in fremde if x.abstand(lauf) <= NAHER_TERMIN])
    return min(passend, key=lambda x: (x.abstand(lauf), x.von), default=None)
