"""Aus vielen Funden ein Bestand.

Zuerst wird die Reihenfolge festgelegt. Die Seiten kommen aus vier Fäden
zurück, also jedes Mal anders, und die Stufen sind nicht vollständig
reihenfolgeunabhängig: Verschmilzt A mit B, findet C danach vielleicht keinen
Partner mehr. Bei acht Quellen fiel das nicht auf, bei zwölf unterschieden sich
zwei Läufe über denselben Funden um bis zu 29 Festivals — ohne dass sich an den
Quellen etwas geändert hätte.
"""

from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta

from ..kern import zeit
from ..kern.festival import Festival, kennungen_eindeutig
from ..kern.fund import Fund
from ..kern.orte import land_code, punkt_passt_zum_land
from ..kern.text import (Kuerzel, band_key, bandname, city_key, clean, festival_key,
                         festival_name, jahr_im_namen)
from ..quellen import RANG
from . import bandnamen
from .naehe import derselbe_ort
from .regeln import adresse, dieselbe_veranstaltung, kuendigt_an, namen_verwandt, stamm
from .stufen import eine_stadt, nach_stufe1, stufe1_exakt
from .termine import KURZ, NAHER_TERMIN, SEHR_LANG, anderes_land, tage

#: So lange bleibt eine Ausgabe nach ihrem letzten Tag im Bestand, auch wenn
#: keine Quelle sie mehr führt. Auf der Seite erscheint sie nur, wenn der
#: gewählte Zeitraum so weit zurückreicht; Suchen nach vorn sehen sie nicht.
AUFBEWAHREN_TAGE = 500

#: Quellen, die nicht Besucher zählen, sondern Plätze
NENNT_KAPAZITAET = frozenset({"festivalsunited", "festivalplaner", "festivalabroad"})

#: Quellen, die nie einen Termin nennen, also auch keinen mitbestimmt haben
OHNE_TERMINE = frozenset({"festivism"})


def zusammenfuehren(funde: list[Fund], namen: dict[str, str], kuerzel: Kuerzel,
                    heute: date | None = None) -> list[Festival]:
    """Alle Funde zu Festivals bündeln, chronologisch sortiert.

    `heute` entscheidet, welche Ausgabe eine Seite ohne Termin ankündigt: eine
    vergangene kann es nicht sein.
    """
    funde = sorted(map(_aufgefrischt, funde),
                   key=lambda f: (RANG.get(f.quelle, 99), f.url, f.name))

    bestand = stufe1_exakt(funde, namen, kuerzel.band_key, RANG)
    for stufe in nach_stufe1(heute or date.today()):
        stufe(bestand)

    festivals = list(bestand.values())
    for f in festivals:
        # Erst jetzt, nachdem jede Quelle gefragt ist: Wofür niemand ein Ende
        # kennt, das dauert einen Tag. Und nur, wenn niemand Besucher zählt,
        # sagt die Kapazität etwas über die Größe.
        f.bis = f.bis or f.von
        f.besucher = f.besucher or f.kapazitaet
        f.land = land_code(f.land)
        # Noch einmal, jetzt gegen das zusammengetragene Land: Beim
        # Verschmelzen kann die Koordinate der einen Quelle auf das Land der
        # anderen treffen. So stand Lollapalooza Berlin in Chicago, obwohl jede
        # Quelle für sich stimmig war.
        if not punkt_passt_zum_land(f.lat, f.lon, f.land):
            f.lat = f.lon = None

    festivals.sort(key=_reihenfolge)
    kennungen_eindeutig(festivals)
    return festivals


def _aufgefrischt(f: Fund) -> Fund:
    """Ein Fund aus einem gespeicherten Stand, so gelesen wie einer von heute.

    Jede Quelle hat einen Stand für Seiten, die gerade nicht zu holen sind, und
    der von festivalticker trägt bis Februar 2027. Was darin steht, ist durch
    die Regeln von damals gegangen: Die Namen kennen weder die neuen Zweitnamen
    noch das weiche Trennzeichen, und die Kapazität steht als Besucherzahl da.

    Und wer keinen Termin nennt, aber eine Jahreszahl im Namen führt, nennt
    damit seinen Jahrgang: „NOS Alive 2026" kündigt nicht die Ausgabe 2027 an.
    """
    aenderung: dict[str, str] = {}
    if (name := festival_name(clean(f.name))) != f.name:
        aenderung["name"] = name
    if not f.von and not f.jahr and (jahr := jahr_im_namen(name)):
        aenderung["jahr"] = jahr
    if f.besucher and not f.kapazitaet and f.quelle in NENNT_KAPAZITAET:
        aenderung.update(kapazitaet=f.besucher, besucher="")
    return replace(f, **aenderung) if aenderung else f


def untergrenze(heute: date, seit: int) -> date:
    """Bis wohin der Bestand zurückreicht, gemessen am letzten Festivaltag.

    Bis Dezember 2026 schnitt der Lauf am Jahreswechsel: Am ersten Montag im
    Januar fiel der ganze Vorjahrgang heraus, mitten in der Zeit, in der die
    Seite am meisten gefragt ist. Jetzt sind es `AUFBEWAHREN_TAGE`. Ein
    Archivlauf (`--since 2006`) reicht weiter zurück; er holt die alten
    Jahrgänge ja eigens.
    """
    return min(heute - timedelta(days=AUFBEWAHREN_TAGE), date(seit, 1, 1))


# --------------------------------------------------------------------------
# Was vorbei ist
# --------------------------------------------------------------------------

def vergangene_behalten(festivals: list[Festival], alt: list[Festival], heute: date,
                        grenze: date, aktiv: set[str]) -> int:
    """Vergangene Ausgaben aus dem letzten Bestand, die keine Quelle mehr führt.

    Die Quellen räumen ein Fest ab, sobald es vorbei ist, jede zu ihrer Zeit,
    und manche beschreibt auf derselben Seite schon die nächste Ausgabe.
    Übernommen wird aus `alt`, was vorbei ist, aber noch nicht vor `grenze`
    endete, und was nicht ohnehin noch dasteht. Das kann es auch unter neuem
    Namen: Räumt die Quelle ab, die bisher den Namen gab, gibt ihn jetzt eine
    andere.

    Nicht übernommen wird, woran eine Quelle beteiligt war, die nicht mehr in
    `aktiv` steht. Ruht eine Quelle oder ist sie entfernt, sollen ihre Daten
    gehen, auch die alten; welche Angaben eines Eintrags von ihr stammen, weiß
    der Bestand nicht mehr.

    Steht die Ausgabe noch da, bekommt sie zurück, was ihr inzwischen fehlt
    (`_bewahren`): Im Januar führt oft nur noch eines von drei Verzeichnissen
    das alte Jahr, und das Lineup kannte ein anderes.

    Eine Band heißt danach überall, wie sie heute heißt: Die Schreibweise
    bestimmt die Mehrheit der Funde, und die ändert sich, wenn das alte Jahr
    herausfällt. 491 Bands standen sonst im Januar doppelt in der Bandsuche.

    Mit den vergangenen Ausgaben zur Hand werden danach die kommenden ergänzt
    (`_aus_frueheren_lernen`). Ergänzt und ordnet `festivals`; gibt zurück, wie
    viele dazukamen.
    """
    # Erst bereinigen, dann vergleichen: „AMF" steht im alten Bestand neben dem
    # „Amsterdam Music Festival" und ist nach dem neuen Zweitnamen dasselbe
    alt = [_bereinigt(a) for a in alt]
    schluessel_von = Kuerzel({}).band_key       # ohne Kürzel: LP ist nicht Linkin Park
    schreibweise = {schluessel_von(b): b for f in festivals for b in f.lineup}
    heute_unter = _im_neuen_bestand(festivals, alt, heute)
    paare = [(a, heute_unter(a)) for a in alt
             if a.von and grenze <= (a.bis or a.von) < heute
             and a.quellen and set(a.quellen) <= aktiv]
    for a, b in paare:
        if b is not None and (b.bis or b.von) < heute:
            _bewahren(b, a)
    # Auch zwei alte Einträge können nach einem neuen Zweitnamen derselbe sein:
    # „Different Sounds Festival" ist das Lubliner „Inne Brzmienia"
    einmal: dict[tuple, Festival] = {}
    for a in sorted((a for a, b in paare if b is None), key=lambda a: -len(a.quellen)):
        schluessel = (festival_key(a.name), city_key(a.stadt), a.von)
        if schluessel in einmal:
            _bewahren(einmal[schluessel], a)
        else:
            einmal[schluessel] = a
    dazu = list(einmal.values())
    festivals.extend(dazu)
    for f in festivals:
        f.bands = {k: schreibweise.get(schluessel_von(b), b) for k, b in f.bands.items()}
    _aus_frueheren_lernen(festivals, heute)
    festivals.sort(key=_reihenfolge)
    kennungen_eindeutig(festivals)
    return len(dazu)


def _im_neuen_bestand(neu: list[Festival], alt: list[Festival],
                      heute: date) -> Callable[[Festival], Festival | None]:
    """Die Frage, unter welchem Eintrag eine alte Ausgabe heute dasteht."""
    neue, alte = _Verzeichnis(neu), _Verzeichnis(alt)
    nach_woche: dict[tuple[str, int], list[Festival]] = {}
    for b in neu:
        if b.von:
            nach_woche.setdefault((b.land, _woche(b.von)), []).append(b)

    def vergeben(b: Festival, a: Festival) -> bool:
        """Steht `b` schon für eine andere alte Ausgabe als `a`?

        Räumt eine Quelle das erste der beiden Wochenenden in Bückeburg ab, ist
        das zweite kein Ersatz dafür.
        """
        return any(x is not a and _ueberlappt(x, b) and _dieselbe_ausgabe(x, b)
                   for x in alte.verwandte(b))

    def meint(a: Festival, b: Festival) -> bool:
        return _dieselbe_ausgabe(a, b) and (_ueberlappt(a, b) or not vergeben(b, a))

    def verlegt(a: Festival) -> Festival | None:
        """In der Woche seines Termins verschoben: Die eigene Seite nennt jetzt
        einen anderen Tag desselben Jahres, und der alte fand nie statt.

        Später ist ein anderer Termin auf derselben Seite kein Umzug mehr,
        sondern die nächste Ausgabe: Bo-Mit-Rock gibt es im März und im
        September. Außer es ist der Rest von `a`: Fiel eine Quelle weg und nennt
        die verbliebene einen Tag, der auch vorbei ist und den der alte Bestand
        nicht kannte, war sie bisher überstimmt. So stand North Sea Jazz im
        Januar ein zweites Mal da, im November.
        """
        frisch = (heute - (a.bis or a.von)).days <= NAHER_TERMIN
        return next((b for b in neue.auf_seite(a) if b.von.year == a.von.year
                     and (frisch or b.quellen.keys() < a.quellen.keys()
                          and (b.bis or b.von) < heute and not vergeben(b, a))), None)

    def heute_unter(a: Festival) -> Festival | None:
        w = _woche(a.von)
        return (next((b for b in neue.verwandte(a) if meint(a, b)), None) or verlegt(a)
                or next((b for land in dict.fromkeys((a.land, "")) for k in range(w - 3, w + 4)
                         for b in nach_woche.get((land, k), ()) if meint(a, b)), None))

    return heute_unter


class _Verzeichnis:
    """Festivals mit Termin, nachzuschlagen über Quellseite und Namen."""

    def __init__(self, festivals: list[Festival]):
        self.seiten: dict[str, list[Festival]] = {}
        self.namen: dict[str, list[Festival]] = {}
        for f in festivals:
            if f.von:
                for url in f.quellen.values():
                    self.seiten.setdefault(url, []).append(f)
                self.namen.setdefault(festival_key(f.name), []).append(f)

    def auf_seite(self, f: Festival) -> list[Festival]:
        return [x for url in f.quellen.values() for x in self.seiten.get(url, ())]

    def verwandte(self, f: Festival) -> list[Festival]:
        return self.auf_seite(f) + self.namen.get(festival_key(f.name), [])


def _woche(tag: date) -> int:
    return tag.toordinal() // 7


def _ueberlappt(a: Festival, b: Festival) -> bool:
    return zeit.ueberlappt(a.von, a.bis, b.von, b.bis)


def _dieselbe_ausgabe(a: Festival, b: Festival) -> bool:
    """Sind `a` aus dem alten und `b` aus dem neuen Bestand dieselbe Ausgabe?

    Der Termin muss passen, auf zwei Wochen genau wie beim Zusammenführen. Dann
    genügt eine gemeinsame Quellseite. Sonst entscheiden Name und Ort: Von
    vierundzwanzig Stationen des „Irish Folk Festival" blieb eine übrig, solange
    der Name allein zählte, und „DAS FEST Karlsruhe" verschwand hinter dem
    „Unifest Karlsruhe". Stimmen Name, Ort und Tag überein, darf das Land
    abweichen: Es wird mitunter berichtigt oder nachgetragen.
    """
    if not (_ueberlappt(a, b) or abs((a.von - b.von).days) <= NAHER_TERMIN):
        return False
    if set(a.quellen.values()) & set(b.quellen.values()):
        return True
    gleichnamig = festival_key(a.name) == festival_key(b.name)
    am_ort = derselbe_ort(a, b)
    if gleichnamig and am_ort and a.von == b.von:
        return True
    if am_ort is None:
        # Ein Ort fehlt oder steht nicht auf der Karte. Führt ihn dieselbe
        # Quelle unter zwei Adressen, meint sie zwei Feste.
        am_ort = (not a.stadt or not b.stadt
                  or gleichnamig and not set(a.quellen) & set(b.quellen))
    return (am_ort and not anderes_land(a.land, b.land)
            and (gleichnamig or namen_verwandt(a.name, b.name)
                 or dieselbe_veranstaltung(a.name, b.name, a.stadt)))


#: Was eine vergangene Ausgabe behält, wenn eine ihrer Quellen sie fallen lässt
_VORHER = ("name", "jahr", "von", "bis", "stadt", "land", "ort", "plz", "lat", "lon",
           "preis", "webseite", "genre", "besucher", "hinweis")


def _bewahren(neu: Festival, alt: Festival) -> None:
    """Einer vergangenen Ausgabe zurückgeben, was sie bis eben noch hatte.

    Im Januar lassen die Verzeichnisse das alte Jahr fallen, jedes zu seiner
    Zeit. Nachgerechnet für den 4. Januar 2027: Von 5.917 vergangenen Ausgaben
    hätten 667 ihr ganzes Lineup verloren, 588 den Preis, zusammen mehr als die
    Hälfte aller Auftritte — obwohl das Fest noch dastand, nur eben aus einer
    Quelle weniger.

    Ergänzt wird, was fehlt. Das Lineup auch dann, wenn es nur kürzer wurde,
    aber nur, wenn eine Quelle wegfiel: Kürzen es dieselben, haben sie es
    berichtigt. Mit den Angaben kommt der Verweis auf die Quelle zurück. Ohne
    ihn wüsste niemand, was zu gehen hat, wenn sie einmal abgeschaltet wird.

    Fiel eine weg, gilt auch bei Termin, Ort und allem Übrigen, was vorher
    dastand: Das haben alle zusammen gesagt. Die eine, die noch übrig ist,
    verlegte sonst im Januar 54 Feste, die längst gewesen sind — Sick New World
    dauerte ein halbes Jahr, und Yard zog von Portugal nach Schweden. War es
    nur eine ohne Termine, gilt, was die übrigen heute sagen.
    """
    weg = alt.quellen.keys() - neu.quellen.keys()
    if weg or not neu.bands:
        da = {*neu.bands, *map(band_key, neu.bands.values())}
        neu.bands.update((k, b) for b in alt.lineup if (k := band_key(b)) not in da)
    if weg:
        neu.abgesagt = neu.abgesagt or alt.abgesagt
    neu.quellen.update((q, url) for q, url in alt.quellen.items() if q in weg)
    if weg - OHNE_TERMINE:
        jetzt = replace(neu)
        for feld in _VORHER:
            setattr(neu, feld, getattr(alt, feld))
        alt = jetzt                      # ergänzt nur noch, was vorher fehlte
    for feld in ("preis", "besucher", "hinweis"):
        setattr(neu, feld, getattr(neu, feld) or getattr(alt, feld))
    if neu.lat is None and (not neu.stadt or derselbe_ort(neu, alt)):
        neu.lat, neu.lon = alt.lat, alt.lon
    _ergaenzen(neu, alt)


def _bereinigt(a: Festival) -> Festival:
    """Eine Ausgabe aus dem alten Bestand nach den Regeln von heute.

    Bis Dezember 2026 ging die Ankündigung des nächsten Jahres in der
    vergangenen Ausgabe auf und ließ dort ihren Hinweis zurück: 364 Feste
    standen mit Termin da und zugleich mit „Termin offen".
    """
    a.name = festival_name(clean(a.name))
    a.bands = {b: b for b in map(bandname, a.lineup) if b}
    if a.hinweis.startswith("Termin "):
        a.hinweis = ""
    return a


def _aus_frueheren_lernen(festivals: list[Festival], heute: date) -> None:
    """Was über eine kommende Ausgabe fehlt, weiß oft eine frühere.

    * Einer Ankündigung ohne Termin fehlt meist noch mehr. Stadt, Land,
      Postleitzahl, Spielstätte, offizielle Adresse und Genre bekommt sie von
      der jüngsten vergangenen Ausgabe desselben Festes. Termin, Lineup, Preis,
      Besucherzahl und Hinweis nie: Eine Suche nach vorn fände sonst, was
      vorbei ist.
    * Dauert ein Fest laut einer einzigen Quelle über einen Monat und in einem
      anderen Jahr nur ein paar Tage, ist das Ende vertippt („Rock im Feld"
      vom 20.08. bis 22.12.) und es gilt die Dauer der anderen Ausgabe.
    """
    unter_namen: dict[tuple[str, str], list[Festival]] = {}
    unter_adresse: dict[str, list[Festival]] = {}
    auf_seite: dict[str, list[Festival]] = {}
    for f in festivals:
        if f.von:
            unter_namen.setdefault((stamm(f.name), f.land), []).append(f)
            if (seite := adresse(f.webseite)):
                unter_adresse.setdefault(seite, []).append(f)
            for url in f.quellen.values():
                auf_seite.setdefault(url, []).append(f)

    for f in festivals:
        if not f.von:
            fruehere = [p for p in (
                *(p for url in f.quellen.values() for p in auf_seite.get(url, ())),
                *(p for p in unter_adresse.get(adresse(f.webseite), ())
                  if kuendigt_an(p.name, f.name, p.stadt)),
                *unter_namen.get((stamm(f.name), f.land), ()))
                if (p.bis or p.von) < heute and derselbe_ort(f, p) is not False]
            if fruehere and eine_stadt(fruehere):
                _ergaenzen(f, max(fruehere, key=lambda p: p.von))
        elif tage(f.von, f.bis) > SEHR_LANG and len({a.quelle for a in f.angaben}) < 2:
            andere = [x for x in unter_namen[stamm(f.name), f.land]
                      if x is not f and derselbe_ort(f, x)]
            dauer = [tage(x.von, x.bis) for x in sorted(andere, key=lambda x: x.von)]
            kurz = [n for n in dauer if 1 < n <= KURZ]
            if kurz and max(dauer) <= SEHR_LANG:
                f.bis = f.von + timedelta(days=kurz[-1] - 1)


def _ergaenzen(f: Festival, frueher: Festival) -> None:
    for feld in ("land", "webseite", "genre"):
        setattr(f, feld, getattr(f, feld) or getattr(frueher, feld))
    if not f.stadt or derselbe_ort(f, frueher):
        for feld in ("stadt", "plz", "ort"):
            setattr(f, feld, getattr(f, feld) or getattr(frueher, feld))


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
