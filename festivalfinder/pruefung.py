"""Was am Ergebnis nicht stimmen kann — und was gegenüber dem letzten Lauf fehlt.

Drei verschiedene Fragen, deshalb drei Funktionen:

* **Stimmigkeit** fragt nicht „wie beim letzten Mal", sondern „in sich
  stimmig": Passt das Jahr zum Termin, liegt das Ende nicht vor dem Anfang,
  zählt das Lineup richtig? Jeder dieser Punkte war schon einmal falsch.
* **Ausbeute** vergleicht mit dem letzten Lauf. Ändert eine Quelle ihren
  Seitenaufbau, liefert ihr Leser plötzlich weniger oder nichts mehr — in der
  Gesamtliste fällt das kaum auf, weil die anderen elf weiter füllen.
* **Schranke** entscheidet, ob ein Bestand veröffentlicht wird. Am 1. Dezember
  2026 ging einer mit 11.001 statt 14.242 Festivals hinaus; die Warnung stand
  im Bericht, die Seite war trotzdem für einen Tag ein Viertel kleiner.
"""

import re
from datetime import date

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
#: Woran eine Alterswarnung zu erkennen ist — sie ist kein Einbruch
ALTERSHINWEIS = "mitgebrachter Stand"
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
    "einbruch": " statt ",
}


def schluessel(warnung: str) -> str:
    """„wannafest: 700 statt 1000 Funde" → „wannafest:einbruch"."""
    wer = warnung.split(":", 1)[0].strip()
    art = next((a for a, wendung in ARTEN.items() if wendung in warnung), "sonst")
    return f"{wer}:{art}"

#: Ein Jahr im Festivalnamen („Big Day Out 2000 Auckland")
JAHR_IM_NAMEN = re.compile(r"\b(19\d\d|20\d\d)\b")

#: Was ein leeres Datenblattfeld hinterlässt, wenn es durch `str()` gegangen ist
NULLWORT = {"none", "null", "nil", "undefined", "nan", "n/a"}

#: Felder, in denen ein solches Wort nie ein echter Wert wäre
TEXTFELDER = ("stadt", "land", "ort", "plz", "preis", "webseite", "genre",
              "besucher", "hinweis")


def gewesene_ausgabe(f: Festival, seit: int) -> bool:
    """Terminlos, aber mit vergangenem Jahr im Namen — das war einmal.

    Nachschlagewerke führen auch, was gewesen ist. Ohne Termin sähe der Eintrag
    auf der Seite aus wie eine offene Ankündigung; der Jahrgang im Namen sagt,
    dass er keine ist.
    """
    if f.von:
        return False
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


def ausbeute(funde: dict[str, int], festivals: int,
             mitgebracht: dict[str, str] | None = None,
             verfallen: dict[str, str] | None = None,
             angehalten: set[str] = frozenset()) -> list[str]:
    """Vergleicht die Ausbeute mit dem letzten Lauf und meldet Einbrüche.

    Ein Fünftel weniger gilt als Einbruch; kleinere Schwankungen sind normal,
    Festivals kommen und gehen.

    `verfallen` nennt Quellen, die nichts lieferten und deren Stand zu alt
    war, um einzuspringen. Für sie steht statt „kein einziger Fund" da, was zu
    tun ist.

    `angehalten` nennt Quellen, die kein Lauf mehr fragt. Verfällt ihr Stand,
    steht das ein Mal da. Danach haben sie nichts und bekommen auch nichts mehr,
    ebenso, wenn das Gedächtnis von vorn anfing. Stünde es jede Woche da, bliebe
    das Issue für immer offen. Verschwindet ihr Stand vor der Zeit, ist das
    dagegen ein Verlust, der auffallen muss.
    """
    vorher = lies_json(STAND, {}) or {}
    mitgebracht = mitgebracht or {}
    verfallen = verfallen or {}
    #: Angehaltene, die schon im letzten Lauf nichts mehr hatten
    leer = {name for name in angehalten if not vorher.get("quellen", {}).get(name)}
    #: Hinweise auf das Alter eines mitgebrachten Standes
    alterung: list[str] = []
    #: Einbrüche gegenüber dem letzten Lauf
    einbrueche: list[str] = []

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

    for name, jetzt in funde.items():
        if name in mitgebracht or name in verfallen:
            continue
        if not jetzt and name in leer:
            continue
        frueher = vorher.get("quellen", {}).get(name)
        if not jetzt:
            # Ohne diesen Fall bleibt die schlimmste Störung stumm: Eine Null
            # ist als Maßstab unbrauchbar (`0 < 0 * 0.8` ist falsch), also
            # meldete der Vergleich nichts — und beim Lauf auf fremden Servern
            # lieferte festivalticker im August 2026 fast zwei Wochen lang
            # nichts, ohne dass es auffiel.
            einbrueche.append(f"{name}: kein einziger Fund")
        elif frueher and jetzt < frueher * 0.8:
            einbrueche.append(f"{name}: {jetzt} statt {frueher} Funde")

    frueher_gesamt = vorher.get("festivals")
    if frueher_gesamt and festivals < frueher_gesamt * 0.8:
        einbrueche.append(f"Festivals gesamt: {festivals} statt {frueher_gesamt}")

    # Bei einem Einbruch bleibt der alte Maßstab stehen: Sonst gilt der
    # schlechte Wert ab morgen als normal und die Warnung verstummt, obwohl
    # nichts repariert ist.
    #
    # Nur bei einem Einbruch. Die Alterswarnung zählt hier nicht: Einen Stand,
    # den nur ein Lauf von zu Hause auffrischt, trägt sie oft wochenlang
    # durch jeden Lauf. Zählte sie mit, fröre der Maßstab für
    # immer auf dem höchsten je erreichten Wert ein — und meldete Jahre später
    # einen Einbruch, den es nie gab.
    gemerkt = {name: (vorher.get("quellen", {}).get(name, jetzt)
                      if any(name in w for w in einbrueche) else jetzt)
               for name, jetzt in funde.items()}
    schreib_json(STAND, {"quellen": gemerkt,
                         "festivals": max(festivals, frueher_gesamt or 0)
                         if einbrueche else festivals})
    return alterung + einbrueche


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
    return warnungen


def _kommend(von: date | None, bis: date | None, heute: date) -> bool:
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

    vorher = sum(1 for d in alt
                 if kannten_andere(d)
                 and _kommend(aus_deutsch(d.get("date_from")),
                              aus_deutsch(d.get("date_to")), heute))
    jetzt = sum(1 for f in neu if _kommend(f.von, f.bis, heute))
    if not vorher or jetzt >= vorher * (1 - SCHRANKE):
        return ""
    return (f"Kommende Festivals: {jetzt} statt {vorher} "
            f"(-{1 - jetzt / vorher:.0%}) - veröffentlicht bleibt der letzte Bestand")
