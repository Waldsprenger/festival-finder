"""Neun Stufen, die aus Funden Festivals machen.

Die Quellen beschreiben dieselbe Veranstaltung verschieden: anderer Ort
(„Kronach" gegen „Burg Lichtenberg"), anderer Anreisetag, andere Schreibweise
(„Reloadfestival"), andere Sprache („Posen" gegen „Poznań"). Jede Stufe hat
eine eigene Sicherung gegen falsche Treffer — Tour-Formate wie das Irish Spring
Festival laufen unter einem Namen an 30 Orten und müssen getrennt bleiben, und
zwei Festivals gleichen Namens in verschiedenen Städten erst recht.

Der Schlüssel einer Gruppe ist überall derselbe: (Namensschlüssel, Jahr,
Ortsschlüssel), bei einer zweiten Ausgabe oder einem zweiten Land unter
demselben Schlüssel ergänzt um eine laufende Nummer.
"""

from collections.abc import Callable
from datetime import date
from functools import partial

from ..kern import zeit
from ..kern.festival import Festival
from ..kern.fund import Fund
from ..kern.text import bandname, city_key, festival_key, fold, genres_vereinen
from .naehe import NACHBARN_KM, derselbe_ort, entfernung
from .regeln import (adresse, dieselbe_veranstaltung, kuendigt_an, name_deckt_sich,
                     namen_verwandt, ort_deckt_sich, schreibweise_gleich, stamm)
from .termine import NAHER_TERMIN, Ausgabe, anderes_land, ausgaben, zeitraum

#: Schlüssel einer Gruppe: Namensschlüssel, Jahr, Ortsschlüssel — und, wo
#: Stufe 1 zwei Ausgaben oder zwei Länder auseinanderhält, eine laufende Nummer
Schluessel = tuple
Bestand = dict[Schluessel, Festival]

#: Felder, bei denen der gefüllte Wert den leeren ersetzt
FELDER = ("stadt", "land", "ort", "plz", "preis", "webseite", "besucher",
          "kapazitaet", "hinweis")


def ueberlappt(a: Festival, b: Festival) -> bool:
    return zeit.ueberlappt(a.von, a.bis, b.von, b.bis)


def verschmelzen(keep: Festival, drop: Festival) -> None:
    """Zwei Einträge zu einem: fehlende Angaben, Genres, Quellen, Lineups.

    Über Beginn und Ende stimmen die Angaben beider Seiten gemeinsam ab
    (`termine.zeitraum`). Kennt nur eine den Termin, fällt der Hinweis „Termin
    offen" der anderen weg, und nennt dieselbe Quelle beide Seiten, gilt der
    Verweis der mit Termin.
    """
    if keep.von and not drop.von:
        drop.hinweis = ""
        keep.quellen = {**drop.quellen, **keep.quellen}
    else:
        if drop.von and not keep.von:
            keep.hinweis = ""
        keep.quellen = {**keep.quellen, **drop.quellen}
    if drop.von:
        keep.angaben = [*keep.angaben, *drop.angaben]
        keep.von, keep.bis = zeitraum(keep.angaben)
        keep.jahr = str(keep.von.year)
    elif not keep.von:
        # Zweimal „Termin offen": Angekündigt ist die nähere der beiden Ausgaben
        keep.jahr = min(filter(None, (keep.jahr, drop.jahr)), default="")
    for feld in FELDER:
        if not getattr(keep, feld) and getattr(drop, feld):
            setattr(keep, feld, getattr(drop, feld))
    keep.genre = genres_vereinen(keep.genre, drop.genre)
    if keep.lat is None and drop.lat is not None:
        keep.lat, keep.lon = drop.lat, drop.lon
    keep.abgesagt = keep.abgesagt or drop.abgesagt
    keep.bands.update(drop.bands)


def _jahrgaenge(rec: Festival) -> list[str]:
    """Die Jahrgänge, unter denen ein Eintrag seinen Zwilling suchen soll.

    Meist einer. Rund um Silvester zwei: Nennt eine Quelle den 31. Dezember
    und die andere den 1. Januar, träfen sich beide im Kalenderjahr nie, und
    das Fest stünde zweimal da.
    """
    if rec.von and (rec.von.month, rec.von.day) >= (12, 31 - NAHER_TERMIN):
        return [rec.jahr, f"{rec.von.year}/{rec.von.year + 1}"]
    if rec.von and (rec.von.month, rec.von.day) <= (1, NAHER_TERMIN):
        return [rec.jahr, f"{rec.von.year - 1}/{rec.von.year}"]
    return [rec.jahr]


def _paarweise(bestand: Bestand, gruppen: dict, passt, quelle_egal: bool = False) -> None:
    """Jede Gruppe paarweise prüfen; was zusammengehört, wird verschmolzen.

    Gemeinsam für die Stufen 3 bis 5: Zwei Einträge derselben Quelle bleiben
    immer getrennt — dieselbe Quelle führt kein Festival zweimal, wohl aber
    zwei gleichnamige an verschiedenen Orten. Stufe 7 hebt das mit
    `quelle_egal` auf; sie ist die ausdrückliche Ausnahme dafür und sichert
    sich stattdessen am Namenskern.
    """
    for gruppe in gruppen.values():
        if len(gruppe) < 2:
            continue
        for i in range(len(gruppe)):
            ka, a = gruppe[i]
            if ka not in bestand:
                continue
            for j in range(i + 1, len(gruppe)):
                kb, b = gruppe[j]
                if kb not in bestand or ka not in bestand:
                    continue
                if not quelle_egal and set(a.quellen) & set(b.quellen):
                    continue
                if not passt(ka, a, kb, b):
                    continue
                keep, drop, weg = ((a, b, kb) if a.rang <= b.rang else (b, a, ka))
                verschmelzen(keep, drop)
                bestand.pop(weg, None)
                if weg == ka:
                    break


# --------------------------------------------------------------------------
# Stufe 1: der Grundstock
# --------------------------------------------------------------------------

def stufe1_exakt(funde: list[Fund], namen: dict[str, str],
                 band_key, rang: dict[str, int]) -> Bestand:
    """Gleicher Name, gleiches Jahr, gleiche Stadt.

    Die Stadt gehört bewusst zum Schlüssel: Tour-Formate laufen unter einem
    Namen an vielen Orten und sind eigenständige Termine.

    Zwei Ausnahmen, wo der Schlüssel allein zu viel verbindet:

    * Manche Feste gibt es zweimal im Jahr (siehe `termine.ausgaben`).
    * Nennen zwei Einträge verschiedene Länder, sind es zwei Feste — sofern
      beide terminlos sind oder ihre Termine weit auseinanderliegen. Sonst
      wurden „Bergenfest" in Norwegen und „Bergen Live" in den Niederlanden
      eins, und das „Summer Breeze" aus Deutschland, Südkorea und den USA,
      die festivism ohne Ort und Termin führt, ebenso. Bei nahem Termin irrt
      eher eine Quelle beim Land (wannafest führt „Noisy" in Hamburg unter NL).
    """
    gruppen: dict[tuple, list[Fund]] = {}
    for f in funde:
        gruppen.setdefault((festival_key(f.name), f.jahr, city_key(f.stadt)), []).append(f)
    return {(*grund, nr) if nr else grund: _festival(ausgabe, namen, band_key, rang)
            for grund, gruppe in gruppen.items()
            for nr, ausgabe in enumerate(ausgaben(gruppe, rang))}


def _festival(ausgabe: Ausgabe, namen: dict[str, str], band_key,
              rang: dict[str, int]) -> Festival:
    """Aus den Funden einer Ausgabe ein Festival; die beste Quelle steht vorn."""
    fertig = None
    for f, angabe in zip(ausgabe.funde, ausgabe.angaben):
        cur = Festival.aus_fund(f, rang.get(f.quelle, len(rang)))
        cur.quellen = {f.quelle: f.url}
        cur.angaben = [angabe] if angabe else []
        # Noch einmal gefiltert, obwohl jeder Leser das schon tut: Der Stand
        # einer Quelle, die nicht mehr antwortet, stammt von vor der Regel.
        cur.bands = {k: namen.get(k, b) for b in map(bandname, f.lineup)
                     if (k := band_key(b))}
        if fertig is None:
            # Auch beim ersten Datensatz, obwohl das nach einem Selbstgespräch
            # aussieht: Einzelne Quellseiten wiederholen sich in ihrer eigenen
            # Aufzählung ("Ska, NDH, Elektro, Ska, NDH, Elektro"), und der
            # Abgleich ohne Groß-/Kleinschreibung räumt das weg.
            cur.genre = genres_vereinen("", cur.genre)
            fertig = cur
            continue
        if len(f.name) > len(fertig.name) and f.quelle == "festivalticker":
            fertig.name = f.name
        # Bei gleicher Schreibung gewinnt die getrennte: festivalticker führt
        # das Reload Festival als „Reloadfestival", und so stand es dann auch
        # auf der Seite.
        if (fold(f.name).replace(" ", "") == fold(fertig.name).replace(" ", "")
                and f.name.count(" ") > fertig.name.count(" ")):
            fertig.name = f.name
        verschmelzen(fertig, cur)
    return fertig


# --------------------------------------------------------------------------
# Stufen 2 bis 9: was Stufe 1 nicht zusammenbrachte
# --------------------------------------------------------------------------

def termine_passen(gruppe: list[tuple]) -> bool:
    """Liegen alle Termine der Gruppe nah beieinander?

    Ohne diese Frage verband Stufe 2 das „Campus Festival" in Dresden mit dem
    in Debrecen und das „Sommer im Park" in Vellmar mit dem in Gera — gleicher
    Name, gleiches Jahr, verschiedene Quellen, aber Monate auseinander. Eines
    der beiden verschwand dabei aus der Liste.
    """
    termine = [rec.von for _, rec in gruppe if rec.von]
    return all((zeit.abstand_tage(a, b) or 0) <= NAHER_TERMIN
               for a in termine for b in termine)


def orte_passen(gruppe: list[tuple]) -> bool:
    """Steht kein Eintrag ohne Termin in einer nachweislich anderen Stadt?

    Bei zwei datierten Einträgen genügt der nahe Termin: Dann nennt eher die
    eine Quelle die Gemeinde und die andere den Ortsteil. Ohne Termin schützt
    nichts mehr davor, das „Blues Festival" in Breda mit dem in Groningen zu
    verbinden.
    """
    feste = [rec for _, rec in gruppe]
    return not any(derselbe_ort(a, b) is False
                   for a in feste if not a.von for b in feste)


def _andere_adresse(a: Festival, b: Festival) -> bool:
    """Nennen beide eine eigene Adresse, und es sind zwei verschiedene?"""
    seiten = {adresse(a.webseite), adresse(b.webseite)}
    return "" not in seiten and len(seiten) == 2


def webseite_passt(a: Festival, b: Festival) -> bool:
    """Dieselbe offizielle Adresse — dann ist es dasselbe Fest."""
    seite = adresse(a.webseite)
    return bool(seite and seite == adresse(b.webseite))


def laender_passen(gruppe: list[tuple]) -> bool:
    """Liegen alle Einträge der Gruppe in einem Land?

    Ein naher Termin allein trägt nicht: „Country To Country" läuft in
    Rotterdam und einen Tag später in Berlin, „Playtime" am selben Wochenende
    in den Niederlanden und in der Mongolei. Beim Land irrt auch hier einmal
    eine Quelle; anders als in Stufe 1 nennen die Einträge aber noch dazu
    verschiedene Orte. Dann steht ein Fest lieber zweimal da, als dass eines
    von zweien aus der Liste fällt. Beginnen beide am selben Tag, verbindet
    Stufe 3 sie trotzdem.

    Es sei denn, beide nennen dieselbe offizielle Adresse: „70000 Tons of
    Metal" legt in Florida ab und auf den Bahamas an.
    """
    feste = [rec for _, rec in gruppe]
    return not any(anderes_land(a.land, b.land) and not webseite_passt(a, b)
                   for a in feste for b in feste)


def stufe2_quellenpaare(bestand: Bestand) -> None:
    """Eindeutige Quellenpaare über abweichende Ortsschreibweisen hinweg.

    Gibt es zu Name + Jahr in jeder Quelle genau einen Kandidaten, liegen die
    Termine nah beieinander und nennt niemand ein anderes Land, gehören sie
    zusammen — auch wenn die eine Quelle die Gemeinde nennt und die andere den
    Ortsteil („Stemwede" und „Wehdem") oder den deutschen statt des polnischen
    Namens („Kattowitz" und „Katowice").
    """
    nach_name: dict[tuple[str, str], list[tuple]] = {}
    mit_ort: dict[str, list[Festival]] = {}
    for key, rec in bestand.items():
        for jahrgang in _jahrgaenge(rec):
            nach_name.setdefault((key[0], jahrgang), []).append((key, rec))
        if rec.stadt:
            mit_ort.setdefault(fold(rec.name), []).append(rec)

    def meint_ein_anderes(ohne: Festival, gruppe: list[tuple]) -> bool:
        """Eine Ankündigung ohne Termin und Ort, aber mit einer anderen eigenen
        Adresse. „Baden in Blut" hat seine nur gewechselt; „Krach am Bach"
        heißen in Deutschland drei Feste, und dann entscheidet sie."""
        return (any(_andere_adresse(ohne, rec) for _, rec in gruppe)
                and not eine_stadt([f for f in mit_ort.get(fold(ohne.name), [])
                                    if not anderes_land(f.land, ohne.land)]))

    for gruppe in nach_name.values():
        gruppe = [(key, rec) for key, rec in gruppe if key in bestand]
        if len(gruppe) < 2:
            continue
        # Keine Quelle darf zwei der Kandidaten führen: Wer dasselbe Fest
        # zweimal listet, meint zwei verschiedene („Krach am Bach" steht bei
        # festivalticker für drei Feste in drei Orten).
        #
        # Früher musste dafür jeder Kandidat aus genau einer Quelle stammen.
        # Das schloss die Fälle aus, in denen der Beweis am stärksten ist: Beim
        # San Hejmo Festival standen fünf Quellen für „Weeze" gegen eine für
        # „Airport Weeze" — und blieben getrennt.
        quellen = [q for _, rec in gruppe for q in rec.quellen]
        if len(set(quellen)) != len(quellen):
            continue
        if not (termine_passen(gruppe) and laender_passen(gruppe) and orte_passen(gruppe)):
            continue
        if any(meint_ein_anderes(rec, gruppe) for _, rec in gruppe
               if not rec.von and not rec.stadt):
            continue
        gruppe = sorted(gruppe, key=lambda kr: kr[1].rang)
        _, keep = gruppe[0]
        for weg, drop in gruppe[1:]:
            verschmelzen(keep, drop)
            bestand.pop(weg, None)


def stufe3_gleicher_start(bestand: Bestand) -> None:
    """Dieselbe Veranstaltung, unterschiedlich benannt.

    „Kosmos Festival" (festivalticker) und „Kosmos Festival Chemnitz"
    (festivalsunited) sind dasselbe. Verlangt werden gleicher Starttermin,
    gleiche Stadt und ein gemeinsamer Namensbestandteil; heißen beide gleich,
    genügt der Starttermin. Er ist der entscheidende Schutz: „Winter Wutzrock"
    im Februar und „Wutzrock" im August teilen Stadt und Namen, sind aber zwei
    Feste.
    """
    gruppen: dict[date, list[tuple]] = {}
    for key, rec in bestand.items():
        if rec.von and rec.stadt:
            gruppen.setdefault(rec.von, []).append((key, rec))

    def passt(ka, a, kb, b):
        if not (set(ka[0].split()) & set(kb[0].split())):
            return False
        # Bei identischem Namensschlüssel genügt der gleiche Tag; sonst muss
        # auch der Ort zusammenpassen (Gemeinde statt Ortsteil).
        return ka[0] == kb[0] or ort_deckt_sich(ka[2], kb[2])

    _paarweise(bestand, gruppen, passt)


def stufe4_ueberlappung(bestand: Bestand) -> None:
    """Dieselbe Veranstaltung, von den Quellen einen Tag versetzt datiert.

    Statt des Termins schützt hier der strengere Namensvergleich. Einsortiert
    wird auch unter der Spielstätte: Beim „Kein Bock auf Nazis Festival" nennt
    festivalhopper die Burg Lichtenberg als Ort, die anderen Quellen die
    Gemeinde Thallichtenberg — ohne diesen zweiten Schlüssel treffen sich die
    Einträge nie.

    Wer genau gleich heißt, muss nur noch laut Karte am selben Ort liegen: „I-Days"
    in „Mailand" und in „Milan", „Krach am Bach" in Rauhenebrach und im Ortsteil
    Prölsdorf. Kennt sie einen der Orte nicht, bürgt dieselbe eigene Adresse:
    „Paradise City" in Perk und in Steenokkerzeel.
    """
    gruppen: dict[tuple[str, str], list[tuple]] = {}
    for key, rec in bestand.items():
        if not (rec.von and rec.stadt):
            continue
        for ort in {city_key(rec.stadt), city_key(rec.ort)}:
            for jahrgang in _jahrgaenge(rec) if ort else ():
                gruppen.setdefault((jahrgang, ort), []).append((key, rec))

    _paarweise(bestand, gruppen,
               lambda ka, a, kb, b: ueberlappt(a, b) and name_deckt_sich(ka[0], kb[0]))

    gleichnamig: dict[tuple[str, str], list[tuple]] = {}
    for key, rec in bestand.items():
        for jahrgang in _jahrgaenge(rec) if rec.von else ():
            gleichnamig.setdefault((jahrgang, key[0]), []).append((key, rec))

    def passt(ka, a, kb, b):
        if not ueberlappt(a, b):
            return False
        am_selben_ort = derselbe_ort(a, b)
        return webseite_passt(a, b) if am_selben_ort is None else am_selben_ort

    _paarweise(bestand, gleichnamig, passt)


def stufe5_schreibweise(bestand: Bestand) -> None:
    """Derselbe Name, andere Schreibweise.

    „Sonne Mond Sterne" gegen „SonneMondSterne", „Sziget" gegen „Szigit" — bei
    so vielen Quellen treffen solche Varianten regelmäßig aufeinander. Der
    Ortsvergleich hält gleichnamige Feste in anderen Städten auseinander.
    """
    gruppen: dict[tuple[str, str], list[tuple]] = {}
    for key, rec in bestand.items():
        teile = key[2].split()
        for jahrgang in _jahrgaenge(rec) if teile and rec.von else ():
            gruppen.setdefault((jahrgang, teile[0]), []).append((key, rec))

    _paarweise(bestand, gruppen,
               lambda ka, a, kb, b: (ort_deckt_sich(ka[2], kb[2])
                                     and ueberlappt(a, b)
                                     and schreibweise_gleich(a.name, b.name)))


def stufe6_ohne_termin(bestand: Bestand, heute: date) -> None:
    """Eine Quelle kennt noch keinen Termin.

    Eine Seite ohne Termin kündigt die nächste Ausgabe an, nicht die letzte.
    Nennt sie ein Jahr, gehört sie zur Ausgabe dieses Jahres. Nennt sie keines,
    gehört sie zur frühesten, die noch nicht vorbei ist. Steht die noch nicht
    im Bestand, bleibt der Eintrag für sich: „Termin offen". Bis Dezember 2026
    ging er auch in vergangenen Ausgaben auf, und von Hunderten angekündigten
    Festen blieb in der Suche nach vorn nichts übrig.

    Die Quellen dürfen sich hier überschneiden: Eine terminlose Seite ist die
    Übersichtsseite des Festivals, kein zweites Fest am selben Ort.
    """
    nach_ort: dict[str, list[tuple]] = {}
    nach_adresse: dict[str, list[tuple]] = {}
    nach_land: dict[tuple[str, str], list[tuple]] = {}
    for key, rec in bestand.items():
        if not rec.von:
            continue
        # Nach Ort suchen, nicht nach Namensanfang: „BigCityBeats World Club
        # Dome" und „World Club Dome" beginnen verschieden und träfen sich
        # sonst nie. Die terminlose Seite trägt oft die Spielstätte im
        # Ortsfeld („Festung Rosenberg" statt Kronach).
        for o in {city_key(rec.stadt), city_key(rec.ort)}:
            if o:
                nach_ort.setdefault(o, []).append((key, rec))
        if (a := adresse(rec.webseite)):
            nach_adresse.setdefault(a, []).append((key, rec))
        nach_land.setdefault((stamm(rec.name), rec.land), []).append((key, rec))

    def gemeint(rec: Festival, ohne: Festival) -> bool:
        if ohne.jahr:
            return rec.jahr == ohne.jahr
        return (rec.bis or rec.von) >= heute

    def ausgabe_zu(ohne: Festival) -> Festival | None:
        def moegliche(gruppe: list[tuple]) -> list[Festival]:
            return [r for k, r in gruppe if k in bestand and gemeint(r, ohne)]

        treffer = [r for r in moegliche(nach_ort.get(city_key(ohne.stadt), []))
                   if not anderes_land(r.land, ohne.land) and _derselbe_name(r, ohne)]
        if not treffer:
            # Die offizielle Adresse gehört genau einem Fest. Nur wenn alle
            # Kandidaten in derselben Stadt liegen: Sonst wäre offen, welches
            # gemeint ist.
            treffer = [r for r in moegliche(nach_adresse.get(adresse(ohne.webseite), []))
                       if _derselbe_name(r, ohne)]
            if not eine_stadt(treffer):
                treffer = []
        if not treffer and ohne.land and not adresse(ohne.webseite):
            # Weder Ort noch Adresse: 2.900 terminlose Einträge nennen nur
            # Name und Land. Dann trägt allein der Name — und nur, wenn er im
            # ganzen Land auf eine einzige Stadt zeigt. Das „Irish Spring
            # Festival" läuft unter einem Namen in dreißig Orten und bliebe
            # sonst nicht auseinander.
            #
            # Ein Ort, der zu keiner Ausgabe passt, hält nicht auf: festivism
            # nennt oft den Bezirk oder den Bundesstaat statt der Stadt
            # („Queensland" für Woodford).
            #
            # Wer eine Adresse nennt, fällt nicht hierher: Eine andere Adresse
            # ist ein Gegenbeweis, kein fehlender Beweis.
            treffer = moegliche(nach_land.get((stamm(ohne.name), ohne.land), []))
            if not eine_stadt(treffer):
                treffer = []
        return min(treffer, key=lambda r: r.von, default=None)

    for ohne_key in [k for k, r in bestand.items() if not r.von]:
        ohne = bestand[ohne_key]
        if (mit := ausgabe_zu(ohne)):
            verschmelzen(mit, ohne)
            del bestand[ohne_key]

    _terminlose_zusammenlegen(bestand, heute)


def _derselbe_name(a: Festival, b: Festival) -> bool:
    return kuendigt_an(a.name, b.name, a.stadt or b.stadt)


def eine_stadt(feste: list[Festival]) -> bool:
    """Liegen alle in derselben Stadt?

    Die Quellen schreiben sie verschieden („Lüttich", „Liège") und verschieden
    genau („Ostrava", „Ostrava-Vitkovice"); darüber entscheidet `naehe`. Nennt
    eines keine Stadt, bleibt die Frage offen.
    """
    erstes, *rest = feste or [None]
    return all(derselbe_ort(erstes, f) for f in rest)


def _terminlose_zusammenlegen(bestand: Bestand, heute: date) -> None:
    """Dasselbe Fest, von mehreren Quellen ohne Termin angekündigt.

    festivalsunited nennt dazu meist Jahr und Adresse, festivism bei jedem
    zweiten Eintrag nur Name und Land. Auf der Seite sähen beide gleich aus.
    Zusammen gehören sie bei verwandtem Namen am selben Ort (festivism führt
    „37. Fränkische Musiktage" und „Fränkische Musiktage Alzenau" als zwei)
    oder unter derselben Adresse — und bei gleichem Namen im selben Land, wenn
    niemand eine zweite Stadt oder eine zweite Adresse nennt.

    Ein Jahrgang, der schon vorbei ist, bleibt außen vor: Er ist keine
    Ankündigung mehr und zöge die der anderen mit sich.
    """
    offen = [(key, rec) for key, rec in bestand.items()
             if not rec.von and not (rec.jahr and rec.jahr < str(heute.year))]
    am_ort: dict[str, list[tuple]] = {}
    unter_adresse: dict[str, list[tuple]] = {}
    im_land: dict[tuple[str, str], list[tuple]] = {}
    for key, rec in offen:
        if (ort := city_key(rec.stadt)):
            am_ort.setdefault(ort, []).append((key, rec))
        if (a := adresse(rec.webseite)):
            unter_adresse.setdefault(a, []).append((key, rec))
        if rec.land:
            im_land.setdefault((stamm(rec.name), rec.land), []).append((key, rec))

    def passt(ka, a, kb, b):
        return (_derselbe_name(a, b) and not anderes_land(a.land, b.land)
                and derselbe_ort(a, b) is not False)

    _paarweise(bestand, am_ort, passt, quelle_egal=True)
    _paarweise(bestand, unter_adresse, passt, quelle_egal=True)
    for merkmal, gruppe in im_land.items():
        gruppe = [(key, rec) for key, rec in gruppe if key in bestand]
        if (eine_stadt([rec for _, rec in gruppe if rec.stadt])
                and len({adresse(rec.webseite) for _, rec in gruppe} - {""}) < 2):
            _paarweise(bestand, {merkmal: gruppe}, lambda *_: True, quelle_egal=True)


def stufe7_gleiche_quelle(bestand: Bestand) -> None:
    """Dieselbe Quelle führt dasselbe Festival zweimal.

    Sonst gilt: Zwei Einträge derselben Quelle bleiben getrennt, weil eine
    Quelle kein Festival doppelt führt — wohl aber zwei gleichnamige an
    verschiedenen Orten. Mehrere tun es doch: wannafest mit „Nacht Wacht XL"
    und „Nachtwacht XL" (Arnheim, derselbe Tag), festivalabroad mit
    „Glücksgefühle Festival" und „Gluecksgefuehle Festival" (Hockenheim) und
    mit „Time Warp Festival" und „Time Warp Germany" (Mannheim).

    Deshalb zum Schluss diese Ausnahme, an drei Seiten gesichert: gleiche
    Stadt, gleicher Jahrgang, überlappender Zeitraum — und derselbe Namenskern.
    Der Kern verzeiht Ausgabenummer, Orts- und Landesnamen im Titel und die
    Umlautschreibung, sonst nichts: „Innings Festival" und „Extra Innings
    Festival" laufen am selben Wochenende in Tempe und bleiben zwei.
    """
    gruppen: dict[tuple[str, str], list[tuple]] = {}
    for key, rec in bestand.items():
        for jahrgang in _jahrgaenge(rec) if rec.von and rec.stadt else ():
            gruppen.setdefault((jahrgang, key[2]), []).append((key, rec))

    _paarweise(bestand, gruppen,
               lambda ka, a, kb, b: (ueberlappt(a, b)
                                     and dieselbe_veranstaltung(a.name, b.name,
                                                                a.stadt)),
               quelle_egal=True)


def stufe8_gleicher_punkt(bestand: Bestand) -> None:
    """Dieselbe Koordinate, derselbe Tag, ein verwandter Name.

    „Das Fest" und „DAS FEST Karlsruhe" stehen auf demselben Punkt am selben
    Tag; die Namensstufen greifen nicht, weil vom Schlüssel nur „das" übrig
    bleibt. Die Koordinate ist hier das stärkere Zeichen.

    Der Name muss trotzdem passen: In Attard auf Malta liegen am 11. September
    zwei verschiedene Veranstaltungen auf demselben Punkt, und die gehören
    auseinander.
    """
    punkte: dict[tuple, list[tuple]] = {}
    for key, rec in bestand.items():
        if rec.lat is None or not rec.von:
            continue
        punkte.setdefault((round(rec.lat, 2), round(rec.lon, 2), rec.von),
                          []).append((key, rec))

    for gruppe in punkte.values():
        if len(gruppe) < 2:
            continue
        quellen = [q for _, rec in gruppe for q in rec.quellen]
        if len(set(quellen)) != len(quellen):
            continue
        gruppe = sorted(gruppe, key=lambda kr: kr[1].rang)
        _, keep = gruppe[0]
        for weg, drop in gruppe[1:]:
            if weg not in bestand or not namen_verwandt(keep.name, drop.name):
                continue
            verschmelzen(keep, drop)
            bestand.pop(weg, None)


def stufe9_gleiche_adresse(bestand: Bestand) -> None:
    """Dieselbe offizielle Adresse, derselbe erste Tag, ein verwandter Name.

    Was bis hierher doppelt blieb, steht meist bei derselben Quelle zweimal,
    unter zwei Namen, die keine Regel für gleich hält: „Sea You" und „See You",
    „Rock in Rio Lisboa" und „Rock in Rio Lisbon". Die eigene Adresse und der
    Tag bürgen dafür, dass es ein Fest ist.

    Die Orte dürfen sich nicht widersprechen. Desertfest, Summer Sonic und das
    Fantasy Filmfest laufen unter einer Adresse am selben Wochenende in mehreren
    Städten. Kennt die Karte einen der beiden Orte nicht, bleiben es zwei.
    """
    gruppen: dict[tuple, list[tuple]] = {}
    for key, rec in bestand.items():
        if rec.von and (a := adresse(rec.webseite)):
            gruppen.setdefault((a, rec.von), []).append((key, rec))

    def passt(ka, a, kb, b):
        if not namen_verwandt(a.name, b.name):
            return False
        am_selben_ort = derselbe_ort(a, b)
        if am_selben_ort is None and not (a.stadt and b.stadt):
            km = entfernung(a, b)
            return km is None or km <= NACHBARN_KM
        return bool(am_selben_ort)

    _paarweise(bestand, gruppen, passt, quelle_egal=True)


def nach_stufe1(heute: date) -> tuple[Callable[[Bestand], None], ...]:
    """Die Stufen nach Stufe 1, in der Reihenfolge, in der sie laufen."""
    return (stufe2_quellenpaare, stufe3_gleicher_start, stufe4_ueberlappung,
            stufe5_schreibweise, partial(stufe6_ohne_termin, heute=heute),
            stufe7_gleiche_quelle, stufe8_gleicher_punkt, stufe9_gleiche_adresse)
