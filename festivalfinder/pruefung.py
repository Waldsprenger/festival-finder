"""Was am Ergebnis nicht stimmen kann — und was gegenüber dem letzten Lauf fehlt.

Drei verschiedene Fragen, deshalb drei Funktionen:

* **Stimmigkeit** fragt nicht „wie beim letzten Mal", sondern „in sich
  stimmig": Passt das Jahr zum Termin, liegt das Ende nicht vor dem Anfang,
  zählt das Lineup richtig? Jeder dieser Punkte war schon einmal falsch.
* **Ausbeute** vergleicht mit dem letzten Lauf und mit den letzten drei
  Monaten. Ändert eine Quelle ihren Seitenaufbau, liefert ihr Leser plötzlich
  weniger oder nichts mehr, oder er findet nur den Termin nicht mehr — in der
  Gesamtliste fällt das kaum auf, weil die anderen Quellen weiter füllen.
* **Schranke** entscheidet, ob ein Bestand veröffentlicht wird. Am 1. Dezember
  2026 ging einer mit 11.001 statt 14.242 Festivals hinaus; die Warnung stand
  im Bericht, die Seite war trotzdem für einen Tag ein Viertel kleiner.
"""

import re
from collections.abc import Iterable
from datetime import date, timedelta

from .bund.regeln import dieselbe_veranstaltung
from .kern.festival import Festival
from .kern.geld import KOSTENLOS
from .kern.orte import ist_land
from .kern.text import KNOPFBESCHRIFTUNG, PLZ_VORN, city_key
from .kern.zeit import aus_deutsch, ueberlappt
from .pfade import DATA, lies_json, schreib_json
from .werkzeug import schnappschuss

#: So viel weniger kommende Festivals nimmt der Lauf nicht hin
SCHRANKE = 0.15
#: Ab diesem Anteil übernommener Datensätze ist eine Quelle eine Warnung wert
UEBERNOMMEN_AB = 0.15
#: Ab so vielen Seiten, an denen ihr Leser scheitert, ebenfalls
PARSEFEHLER_AB = 5
#: Unter diesem Anteil vom letzten Mal gilt eine Zahl als eingebrochen
EINBRUCH_UNTER = 0.8
#: So viele Tage reicht der Vergleich zurück, der Schwund findet, …
RUECKBLICK_TAGE = 92
#: … unter diesem Anteil des höchsten Werts meldet er ihn, …
SCHWUND_UNTER = 0.75
#: … sofern es dabei um wenigstens so viele Festivals geht
SCHWUND_AB = 40
#: Die Zahlen von vor Weihnachten 2026 nennen ihren Jahrgang nicht
ERSTER_JAHRGANG = 2026
#: Woran eine Alterswarnung zu erkennen ist — sie ist kein Einbruch
ALTERSHINWEIS = "mitgebrachter Stand"
#: Wer eine Warnung der Stimmigkeit ausspricht, statt eines Quellennamens
WIDERSPRUCH = "Widerspruch in den Daten"
#: Die Arten von Warnungen, jede an einer Wendung ihres Textes erkennbar.
#: Daran hängt, ob eine Meldung neu ist: Eine Zahl, die sich ändert, macht aus
#: einem bekannten Problem kein neues; ein Stand, der erst alt ist und dann
#: ganz wegfällt, dagegen schon.
ARTEN = {
    # Vor „alt": Ein verfallener Stand ist auch ein alter, aber schlimmer
    "verfallen": "trägt nach",
    "alt": ALTERSHINWEIS,
    "leer": "kein einziger Fund",
    "teils": "aus früheren Läufen",
    "schweigt": "hat nicht geantwortet",
    "unlesbar": "ließ sich nicht lesen",
    "offen": "gibt aber wieder Daten heraus",
    "uebersicht": "fehlen in der Übersicht",
    "seiten": "Seiten nicht lesbar",
    "termine": "Festivals mit Termin nach",
    "lineups": "Festivals mit Line-up nach",
    "preise": "Festivals mit Preis nach",
    "schwund": "waren es noch",
    "einbruch": " statt ",
}


def schluessel(warnung: str) -> str:
    """„wannafest: 700 statt 1000 Funde" → „wannafest:einbruch"."""
    wer, _, was = warnung.partition(":")
    if wer == WIDERSPRUCH:
        # Jeder Widerspruch ist ein Problem für sich, seine Zahl nicht
        return f"widerspruch:{re.sub(r'^[0-9]+x ', '', was.strip())}"
    art = next((a for a, wendung in ARTEN.items() if wendung in warnung), "sonst")
    return f"{wer.strip()}:{art}"

#: Ein Jahr im Festivalnamen („Big Day Out 2000 Auckland")
JAHR_IM_NAMEN = re.compile(r"\b(19\d\d|20\d\d)\b")

#: Was ein leeres Datenblattfeld hinterlässt, wenn es durch `str()` gegangen ist
NULLWORT = {"none", "null", "nil", "undefined", "nan", "n/a"}

#: Felder, in denen ein solches Wort nie ein echter Wert wäre
TEXTFELDER = ("stadt", "land", "ort", "plz", "preis", "webseite", "genre",
              "besucher", "hinweis")


def gewesene_ausgabe(f: Festival, seit: int) -> bool:
    """Terminlos, aber aus einem vergangenen Jahr — das war einmal.

    Nachschlagewerke führen auch, was gewesen ist. Ohne Termin sähe der Eintrag
    auf der Seite aus wie eine offene Ankündigung. Dass er keine ist, sagt der
    Jahrgang, den die Quelle dazu nennt, oder der im Namen.
    """
    if f.von:
        return False
    if f.jahr.isdigit() and int(f.jahr) < seit:
        return True
    jahre = [int(j) for j in JAHR_IM_NAMEN.findall(f.name)]
    return bool(jahre) and max(jahre) < seit


def stimmigkeit(festivals: list[Festival]) -> list[str]:
    """Widersprüche im Ergebnis finden, bevor sie auf die Seite kommen."""
    zaehler: dict[str, int] = {}

    def merke(bedingung: bool, was: str) -> None:
        if not bedingung:
            zaehler[was] = zaehler.get(was, 0) + 1

    for f in festivals:
        merke(bool(f.name.strip()), "ohne Namen")
        merke(bool(f.quellen), "ohne Quelle")
        merke(not f.von or f.jahr == str(f.von.year), "Jahr passt nicht zum Termin")
        merke(not (f.von and f.bis) or f.bis >= f.von, "Ende vor Anfang")
        merke(f.lat is None or (abs(f.lat) <= 90 and abs(f.lon) <= 180),
              "Koordinate ausserhalb der Erde")
        merke(not f.besucher or f.besucher.isdigit(), "Besucherzahl keine Zahl")
        # „isdigit" allein ließ Zahlen mit 66 Stellen durch, zusammengeklebt aus
        # Datumsangaben — eine Zahl war es ja.
        merke(not f.besucher.isdigit() or 10 <= int(f.besucher) <= 5_000_000,
              "Besucherzahl unplausibel")
        merke(not f.land or ist_land(f.land), "Land nicht erkannt")
        merke(not PLZ_VORN.match(f.stadt or ""), "Postleitzahl im Ortsfeld")
        merke(not f.preis or bool(re.search(r"[1-9]", f.preis))
              or bool(KOSTENLOS.search(f.preis)), "Preis ohne Preis")
        merke(not f.ort or not KNOPFBESCHRIFTUNG.match(f.ort),
              "Spielstätte ist eine Knopfbeschriftung")
        # `str(blatt.get("city", ""))` sieht sicher aus und ist es nicht: Steht
        # der Schlüssel im Datenblatt und trägt den Wert null, greift der
        # Standardwert nicht, und heraus kommt die Zeichenkette „None". Genau
        # das stand bei 2.490 Festivals als Ortsname — auf der Karte, in der
        # Suche, und der Geokodierer fragte in 111 Ländern nach einem Ort
        # namens „None".
        merke(not any(getattr(f, feld).strip().lower() in NULLWORT
                      for feld in TEXTFELDER), "Nullwert als Text im Feld")
        merke(not f.webseite or f.webseite.lower().startswith("http"),
              "Webseite ist keine Adresse")

    # Dubletten: derselbe Namenskern, gleicher Ort, sich überschneidender
    # Termin. Zwei Ausgaben desselben Festivals im selben Jahr gibt es wirklich
    # (Heartbeatz im Juni und im September) — die dürfen bleiben.
    #
    # Gefragt wird nach dem Kern, nicht nach dem Schlüssel: Sonst prüfte diese
    # Stelle genau das, was das Zusammenführen ohnehin schon zusammengelegt
    # hat, und könnte nie anschlagen. „Glücksgefühle" gegen „Gluecksgefuehle"
    # in Hockenheim stand ein halbes Jahr unbemerkt doppelt in den Daten.
    gruppen: dict[tuple[str, str], list[Festival]] = {}
    for f in festivals:
        gruppen.setdefault((f.jahr, city_key(f.stadt)), []).append(f)
    for gleiche in gruppen.values():
        for i, a in enumerate(gleiche):
            for b in gleiche[i + 1:]:
                merke(not (ueberlappt(a.von, a.bis, b.von, b.bis)
                           and dieselbe_veranstaltung(a.name, b.name, a.stadt)),
                      "Dublette übrig geblieben")

    return [f"{n}x {was}" for was, n in sorted(zaehler.items())]


STAND = DATA / "quellen_stand.json"


def kennzahlen(funde: Iterable) -> dict[str, dict[str, int]]:
    """Was sich der Lauf von einer Quelle merkt, um den nächsten daran zu messen.

    Gezählt wird nach dem Monat des letzten Tages, Terminlose nach dem Jahrgang,
    den die Quelle nennt: einmal alle Funde, einmal die mit Line-up, einmal die
    mit Preis. Damit lässt sich vergleichen, was vergleichbar ist — im Januar
    nur, was ab Januar kommt, und im Herbst nicht mit dem Sommer.
    """
    zahlen: dict[str, dict[str, int]] = {"alle": {}, "lineup": {}, "preis": {}}
    for f in funde:
        letzter = f.bis or f.von
        monat = letzter.isoformat()[:7] if letzter else f.jahr
        for reihe, zaehlt in (("alle", True), ("lineup", f.lineup), ("preis", f.preis)):
            if zaehlt:
                zahlen[reihe][monat] = zahlen[reihe].get(monat, 0) + 1
    return {reihe: dict(sorted(monate.items())) for reihe, monate in zahlen.items()}


def _ab_jahrgang(monate: dict[str, int], seit: int) -> int:
    """Wie viele Funde gehören in den Jahrgang `seit`, in spätere oder in keinen?"""
    return sum(n for m, n in monate.items() if not m[:4].isdigit() or int(m[:4]) >= seit)


def _nach(monate: dict[str, int], monat: str, terminlose: bool = False) -> int:
    """Wie viele enden erst nach diesem Monat — auf Wunsch samt den Terminlosen,
    sofern die nicht aus einem vergangenen Jahrgang sind?"""
    return sum(n for m, n in monate.items()
               if (m > monat if len(m) == 7
                   else terminlose and not (m.isdigit() and m < monat[:4])))


def ausbeute(funde: dict[str, int], festivals: int,
             mitgebracht: dict[str, str] | None = None,
             verfallen: dict[str, str] | None = None,
             angehalten: set[str] = frozenset(), *,
             zahlen: dict[str, dict] | None = None, seit: int = ERSTER_JAHRGANG,
             merken: bool = True, annehmen: bool = False,
             heute: date | None = None) -> list[str]:
    """Vergleicht die Ausbeute mit früheren Läufen und meldet Einbrüche.

    Ein Fünftel weniger als beim letzten Mal gilt als Einbruch; kleinere
    Schwankungen sind normal, Festivals kommen und gehen. Mit `zahlen` (je
    Quelle `kennzahlen`) kommt der Vergleich über drei Monate dazu (`_schwund`).

    Springt der Jahrgang `seit` weiter, werden mehrere Quellen nach dem Vorjahr
    nicht mehr gefragt. Verglichen wird dann nur, was in den neuen Jahrgang
    gehört. Sonst meldete der Lauf jedes Jahr vom Januar bis in den Herbst
    Einbrüche, die keine sind, und verdeckte damit echte.

    `verfallen` nennt Quellen, die nichts lieferten und deren Stand zu alt
    war, um einzuspringen. Für sie steht statt „kein einziger Fund" da, was zu
    tun ist.

    `angehalten` nennt Quellen, die kein Lauf mehr fragt. Verfällt ihr Stand,
    steht das ein Mal da. Danach haben sie nichts und bekommen auch nichts mehr,
    ebenso, wenn das Gedächtnis von vorn anfing. Stünde es jede Woche da, bliebe
    das Issue für immer offen. Verschwindet ihr Stand vor der Zeit, ist das
    dagegen ein Verlust, der auffallen muss.

    `merken=False` vergleicht nur: Geht ein Bestand nicht hinaus, soll sich der
    nächste nicht an ihm messen. `annehmen` heißt, ein Mensch hat den Rückgang
    geprüft: Dann gelten die Zahlen von heute ohne Vergleich.
    """
    heute = heute or date.today()
    zahlen = zahlen or {}
    vorher = {} if annehmen else lies_json(STAND, {}) or {}
    quellen_vorher = vorher.get("quellen", {})
    monate_vorher = vorher.get("monate", {})
    neuer_jahrgang = int(vorher.get("seit", ERSTER_JAHRGANG)) < seit
    fenster = (heute - timedelta(days=RUECKBLICK_TAGE)).isoformat()
    verlauf = [e for e in vorher.get("verlauf", []) if e.get("tag", "") >= fenster]
    mitgebracht = mitgebracht or {}
    verfallen = verfallen or {}
    #: Angehaltene, die schon im letzten Lauf nichts mehr hatten
    leer = {name for name in angehalten if not quellen_vorher.get(name)}
    #: Hinweise auf das Alter eines mitgebrachten Standes
    alterung: list[str] = []
    #: Einbrüche gegenüber dem letzten Lauf
    einbrueche: list[str] = []
    #: Was über mehrere Läufe verloren ging
    schwund: list[str] = []

    for name, datum in verfallen.items():
        if name in leer:
            continue
        tage = schnappschuss.alter_in_tagen(datum)
        rat = (" - auffrischen mit: python -m festivalfinder heimlauf"
               if name in schnappschuss.MITGEBEN else "")
        alterung.append(f"{name}: {ALTERSHINWEIS} vom {datum} ist {tage} Tage alt "
                        f"und trägt nach {schnappschuss.HOECHSTALTER_TAGE} Tagen "
                        f"nicht mehr{rat}")

    for name, datum in mitgebracht.items():
        # Die Quelle bedient diesen Lauf nicht, ihr Stand liegt aber bei. Zu
        # melden ist deshalb nicht ihr Schweigen, sondern sein Alter.
        tage = schnappschuss.alter_in_tagen(datum)
        if tage is None:
            alterung.append(f"{name}: {ALTERSHINWEIS} ohne lesbares Datum")
        elif tage > schnappschuss.ALTERSGRENZE_TAGE:
            alterung.append(f"{name}: {ALTERSHINWEIS} vom {datum} "
                            f"ist {tage} Tage alt")

    gemerkt: dict[str, int] = {}
    monate: dict[str, dict[str, int]] = {}
    for name, jetzt in funde.items():
        z = zahlen.get(name) or kennzahlen(())
        gemerkt[name], monate[name] = jetzt, z["alle"]
        frueher, heutige = quellen_vorher.get(name), jetzt
        if neuer_jahrgang:
            # Gleiches mit Gleichem; ohne Monatszahlen gibt es keinen Vergleich
            frueher = (_ab_jahrgang(monate_vorher[name], seit)
                       if name in monate_vorher else None)
            heutige = _ab_jahrgang(z["alle"], seit)

        if name in mitgebracht or name in verfallen or (not jetzt and name in leer):
            continue
        if not jetzt:
            # Ohne diesen Fall bleibt die schlimmste Störung stumm: Eine Null
            # ist als Maßstab unbrauchbar (`0 < 0 * 0.8` ist falsch), also
            # meldete der Vergleich nichts — und beim Lauf auf fremden Servern
            # lieferte festivalticker im August 2026 fast zwei Wochen lang
            # nichts, ohne dass es auffiel.
            einbrueche.append(f"{name}: kein einziger Fund")
        elif frueher and heutige < frueher * EINBRUCH_UNTER:
            einbrueche.append(f"{name}: {heutige} statt {frueher} Funde")
        else:
            if name not in angehalten:
                schwund += _schwund(name, z, verlauf, heute)
            continue
        # Bei einem Einbruch bleibt der alte Maßstab stehen: Sonst gilt der
        # schlechte Wert ab morgen als normal und die Warnung verstummt, obwohl
        # nichts repariert ist.
        #
        # Nur bei einem Einbruch. Die Alterswarnung zählt hier nicht: Einen
        # Stand, den nur ein Lauf von zu Hause auffrischt, trägt sie oft
        # wochenlang durch jeden Lauf. Zählte sie mit, fröre der Maßstab für
        # immer auf dem höchsten je erreichten Wert ein — und meldete Jahre
        # später einen Einbruch, den es nie gab.
        gemerkt[name] = jetzt if frueher is None else frueher
        monate[name] = monate_vorher.get(name, z["alle"])

    frueher_gesamt = vorher.get("festivals")
    if frueher_gesamt and festivals < frueher_gesamt * EINBRUCH_UNTER:
        einbrueche.append(f"Festivals gesamt: {festivals} statt {frueher_gesamt}")

    if merken:
        verlauf = [e for e in verlauf if e["tag"] != heute.isoformat()]
        if zahlen:
            verlauf.append({"tag": heute.isoformat(), "quellen": zahlen})
        schreib_json(STAND, {"seit": seit, "quellen": gemerkt,
                             "festivals": max(festivals, frueher_gesamt or 0)
                             if einbrueche else festivals,
                             "monate": monate, "verlauf": verlauf}, kompakt=True)
    return alterung + einbrueche + schwund


def _schwund(name: str, zahlen: dict[str, dict[str, int]], verlauf: list[dict],
             heute: date) -> list[str]:
    """Was die Quelle in den letzten drei Monaten verlor: Festivals, Termine,
    Line-ups, Preise.

    Schreibt eine Quelle ihre Preise anders, bleibt die Zahl der Funde gleich.
    Und ein Verlust von 14 % je Woche bleibt unter jeder Schwelle, die nur den
    letzten Lauf kennt; nach zwölf Wochen sind von 10.000 Festivals noch 1.640
    da.

    Verglichen wird, was von heute aus noch bevorsteht: Festivals, die erst nach
    diesem Monat enden, damals wie heute gezählt. Von allein werden die nicht
    weniger, denn angekündigt wird laufend dazu — weder im Herbst, wenn eine
    Quelle ihren Sommer abräumt, noch im Januar.
    """
    monat = heute.isoformat()[:7]
    raus = []
    for reihe, terminlose, mit in (("alle", True, ""), ("alle", False, " mit Termin"),
                                   ("lineup", False, " mit Line-up"),
                                   ("preis", False, " mit Preis")):
        damals = [(_nach(e["quellen"][name][reihe], monat, terminlose), e["tag"])
                  for e in verlauf if name in e["quellen"]]
        hoch, tag = max(damals, default=(0, ""))
        jetzt = _nach(zahlen[reihe], monat, terminlose)
        if hoch >= SCHWUND_AB and jetzt < hoch * SCHWUND_UNTER:
            raus.append(f"{name}: {jetzt} Festivals{mit} nach {monat}, "
                        f"am {tag} waren es noch {hoch}")
            if not mit:
                break                    # Fehlt das Festival, fehlt auch der Rest
    return raus


def rueckgriffe(ergebnis) -> list[str]:
    """Wo eine Quelle heute nichts beitrug und frühere Läufe einspringen.

    Für Quellen in `schnappschuss.MITGEBEN` ist das der Normalfall: Ihren
    Stand bringt ein Lauf von zu Hause, und gemeldet wird nur sein Alter. Bei
    jeder anderen Quelle ist es eine Störung — auch wenn die Seite davon
    nichts merkt, weil der Stand von letzter Woche einspringt. Ein paar
    übernommene Seiten sind dagegen Alltag; erst ab `UEBERNOMMEN_AB` ist es
    eine Meldung wert.

    `ergebnis` ist das `sammeln.Ergebnis` des Laufs.
    """
    warnungen: list[str] = []
    for name, n in ergebnis.uebernommen.items():
        if name in ergebnis.takt:
            continue                      # planmäßig nicht gefragt oder angehalten
        if name in ergebnis.mitgebracht:
            if name not in schnappschuss.MITGEBEN:
                # Schweigen gibt sich meist von selbst. Kam dagegen etwas an,
                # woran der Leser scheiterte, muss jemand den Leser anpassen.
                grund = ("ließ sich nicht lesen, vermutlich umgebaut"
                         if ergebnis.parsefehler.get(name) else "hat nicht geantwortet")
                warnungen.append(f"{name}: {grund} - eingesprungen "
                                 f"ist ihr Stand vom {ergebnis.mitgebracht[name]} "
                                 f"mit {n} Datensätzen")
            continue
        gesamt = ergebnis.funde.get(name, 0)
        if gesamt and n > UEBERNOMMEN_AB * gesamt:
            warnungen.append(f"{name}: {n} von {gesamt} Datensätzen aus früheren "
                             f"Läufen, der älteste vom "
                             f"{ergebnis.aeltester.get(name, '?')}")
    for name, n in ergebnis.ungenannt.items():
        # Einzeln waren sie noch zu finden, ihre Zahl fällt also nicht. Neue
        # Festivals fehlten dagegen, und das merkte niemand.
        if n > UEBERNOMMEN_AB * ergebnis.funde.get(name, 0):
            warnungen.append(f"{name}: {n} bekannte Festivals fehlen in der Übersicht "
                             f"und wurden einzeln gefragt - neue bleiben so unentdeckt")
    for name, n in ergebnis.parsefehler.items():
        # Hat die Quelle deshalb gar nichts geliefert, steht das schon oben
        if name not in ergebnis.mitgebracht and n >= PARSEFEHLER_AB:
            warnungen.append(f"{name}: {n} von {ergebnis.seiten.get(name, n)} "
                             f"Seiten nicht lesbar")
    return warnungen


def kommend(von: date | None, bis: date | None, heute: date) -> bool:
    """Steht das Festival noch bevor — oder hat es gar keinen Termin?"""
    return von is None or (bis or von) >= heute


def schranke(neu: list[Festival], alt: list[dict], heute: date | None = None,
             aktiv=None) -> str:
    """Darf der neue Bestand hinaus? Leer heißt ja, sonst steht da, warum nicht.

    Gezählt werden nur Festivals, die noch bevorstehen, und solche ohne Termin
    — im alten Bestand wie im neuen, beide vom heutigen Tag aus. Was seit dem
    letzten Lauf vorbei ist, fehlt zu Recht: Im Sommer gehen jede Woche mehr
    als tausend Festivals zu Ende, und im Januar fällt der ganze Vorjahrgang
    heraus. Ein Vergleich aller Einträge hielte beides für einen Einbruch.

    Festivals mit Termin zählen noch einmal für sich. Terminlose waren im
    Dezember 2026 drei Viertel der kommenden: Hätten vier Quellen ihre Termine
    verloren, wären die Festivals nur von einer Seite auf die andere gewechselt
    und die Summe gleich geblieben. Auf der Seite stehen Terminlose aber erst,
    wenn jemand sie eigens dazuwählt.

    Ebenso zu Recht fehlt, was nur Quellen kannten, die nicht mehr in `aktiv`
    stehen: Dass eine Quelle ruht oder ganz herausfällt, hat ein Mensch
    entschieden. Im Dezember 2026 begann jambase zu ruhen, und festapp und
    festivalnetworks fielen auf Wunsch ihrer Betreiber heraus. Ohne diese
    Ausnahme hätte die Schranke den alten Bestand samt ihren Festivals
    womöglich Woche für Woche stehen lassen. Ohne `aktiv` zählt alles.

    `alt` ist der veröffentlichte Bestand, wie `data/festivals.json` ihn führt.
    """
    heute = heute or date.today()

    def kannten_andere(d: dict) -> bool:
        quellen = set(d.get("sources") or {})
        return not quellen or aktiv is None or bool(quellen & set(aktiv))

    termine_alt = [(aus_deutsch(d.get("date_from")), aus_deutsch(d.get("date_to")))
                   for d in alt if kannten_andere(d)]
    termine_neu = [(f.von, f.bis) for f in neu]
    for was, mit in (("Kommende Festivals", False),
                     ("Kommende Festivals mit Termin", True)):
        vorher, jetzt = (sum(1 for von, bis in termine
                             if kommend(von, bis, heute) and (von or not mit))
                         for termine in (termine_alt, termine_neu))
        if vorher and jetzt < vorher * (1 - SCHRANKE):
            return (f"{was}: {jetzt} statt {vorher} (-{1 - jetzt / vorher:.0%}) - "
                    f"veröffentlicht bleibt der letzte Bestand")
    return ""
