"""Preise über die Zeit verfolgen.

Die Quellen nennen fast immer den Preis zum Verkaufsstart und schreiben ihn
selten fort. Tagesaktuelle Preise von den Veranstalterseiten zu holen, geht
nicht: Ein Viertel der Seiten untersagt das Auslesen in der robots.txt, und wo
es erlaubt wäre, stehen die Preise in nachgeladenen Shop-Fenstern oder bei
Ticketanbietern — von 22 geprüften Ticket-Unterseiten enthielt keine einzige
einen lesbaren Preis.

Was bleibt, ist die eigene Beobachtung: Der Lauf holt die Quellseiten jede Woche.
Ändert eine Quelle ihren Preis, steht die Änderung hier fest — und die Seite
kann den heutigen Preis nennen und den ersten in Klammern dahinter.

Eine Änderung ist nur ein anderer Betrag derselben Quelle. Bis Weihnachten 2026
genügte ein anderer Wortlaut: „VVK 220 € (zum Start: VVK ab 220,00 € - Tickets
kaufen)" stand auf der Karte, und wo eine zweite Quelle den Preis übernahm,
sah deren anderer Betrag aus wie eine Preisentwicklung.

Festivals, die aus den Quellen verschwinden, bleiben zwei Monate stehen und
fallen dann heraus; sonst wüchse die Datei mit jedem Jahrgang — und ein
einziger Tag, an dem eine Quelle schweigt, würde die Geschichte aller ihrer
Festivals löschen.
"""

import re
from datetime import date

from ..kern.festival import Festival
from ..kern.fund import Fund
from ..kern.geld import aus_bahnwerbung, einstieg, hat_sich_geaendert, vergleichbar
from ..kern.zeit import tage_her
from ..pfade import DATA, lies_json, schreib_json

DATEI = DATA / "preis_verlauf.json"
#: So lange bleibt ein Festival in der Beobachtung, auch wenn es gerade fehlt
GEDULD_TAGE = 60

# Ein Eintrag führt vier Angaben, seit Weihnachten 2026 eine fünfte:
#   erst    der zuerst beobachtete Preis
#   seit    wann er zuerst beobachtet wurde
#   aktuell der jetzt geltende Preis
#   stand   wann das Festival zuletzt gesehen wurde - daran misst sich die
#           Geduld weiter unten, nicht an der letzten Preisänderung
#   quelle  wer den Preis nennt; fehlt, wo es sich nicht sagen lässt
#: Der erste Lauf, der die Quelle mitschreibt. Von wem ein älterer erster Preis
#: kam, verrät höchstens seine Schreibweise
MIT_QUELLE_SEIT = "2026-12-28"


def _quelle(f: Festival, preise: dict[tuple[str, str], str]) -> str:
    """Welche Quelle den Preis des Festivals gab; leer, wenn es offen ist.

    Beim Zusammenführen gewinnt die erste, die einen nennt. In derselben
    Reihenfolge stehen die Quellen am Festival.
    """
    return next((quelle for quelle, url in f.quellen.items()
                 if preise.get((quelle, url)) == f.preis), "")


def _handschrift(preis: str) -> str:
    """Was vor der ersten Zahl steht. Jede Quelle schreibt ihre Preise auf ihre
    Art: „VVK 55 €", „ab EUR 77,77", „Festivalticket ca. 30€+VVK"."""
    return re.split(r"\d", preis, maxsplit=1)[0].strip()


def _neu_ansetzen(alt: dict, preis: str, quelle: str) -> bool:
    """Gehört der heutige Preis zu einer anderen Beobachtung als der erste?

    Ja, wenn ihn eine andere Quelle nennt. Wer den ersten nannte, steht erst
    seit Weihnachten 2026 dabei; wo es fehlt, verrät es die Handschrift. Und ja,
    wenn er sich mit dem ersten nicht vergleichen lässt: Aus „Tickets am 7.2."
    wird später „VVK 39 €".
    """
    if quelle and alt.get("quelle"):
        if quelle != alt["quelle"]:
            return True
    elif _handschrift(preis) != _handschrift(alt["erst"]):
        return True
    jetzt = einstieg(preis)
    return bool(jetzt) and not vergleichbar(einstieg(alt["erst"]), jetzt)


def vergessen(gemeinsam: set[str], aktiv: set[str]) -> int:
    """Nach dem Abschalten einer Quelle: jeder Eintrag, dessen erster Preis von
    ihr stammen kann, geht. Gibt zurück, wie viele.

    Es bleibt, wessen Preis von einer laufenden Quelle kommt. In `gemeinsam`
    stehen die Kennungen, an denen die abgeschaltete beteiligt war; dort reicht
    das nur, wenn auch der erste Preis nach `MIT_QUELLE_SEIT` gesehen wurde.
    """
    verlauf = lies_json(DATEI, {}) or {}
    bleibt = {k: e for k, e in verlauf.items() if e.get("quelle") in aktiv
              and (k not in gemeinsam or e.get("seit", "") >= MIT_QUELLE_SEIT)}
    if len(bleibt) < len(verlauf):
        schreib_json(DATEI, bleibt)
    return len(verlauf) - len(bleibt)


def verfolgen(festivals: list[Festival], heute: str | None = None,
              funde: list[Fund] = ()) -> dict[str, int]:
    """Preise mit dem letzten Lauf vergleichen und die Historie fortschreiben.

    Trägt bei jedem Festival, dessen Preis sich seit der ersten Beobachtung
    geändert hat, den Startpreis nach. Aus `funde` geht hervor, welche Quelle
    den Preis nennt.
    """
    heute = heute or date.today().isoformat()
    vorher = {k: alt for k, alt in (lies_json(DATEI, {}) or {}).items()
              if alt.get("erst") and alt.get("seit") and not aus_bahnwerbung(alt["erst"])}
    preise = {(f.quelle, f.url): f.preis for f in funde}
    verlauf: dict[str, dict] = {}
    geaendert = 0

    for f in festivals:
        if not f.preis:
            continue
        k = f.kennung
        quelle = _quelle(f, preise)
        alt = vorher.get(k)
        if alt is None or _neu_ansetzen(alt, f.preis, quelle):
            alt = {"erst": f.preis, "seit": heute}
        # `stand` heißt „zuletzt gesehen", nicht „zuletzt geändert". Stünde das
        # Datum der letzten Änderung darin, wäre die Geduld unten für jeden
        # Preis aufgebraucht, der zwei Monate lang gleich blieb — und das ist
        # der Normalfall. Genau die Einträge, die sie schützen soll, fielen als
        # Erste heraus.
        eintrag = {**alt, "aktuell": f.preis, "stand": heute}
        if quelle:
            eintrag["quelle"] = quelle
        verlauf[k] = eintrag

        if hat_sich_geaendert(eintrag["erst"], f.preis):
            f.preis_start = eintrag["erst"]
            f.preis_start_seit = eintrag["seit"]
            geaendert += 1

    # Ein Festival, das in diesem Lauf fehlt, ist nicht unbedingt verschwunden:
    # Solange festivalticker den Serverlauf abwies, fehlten rund 800. Ihre
    # Geschichte einfach zu löschen hieße, den Startpreis beim nächsten
    # Auftauchen neu zu erfinden.
    for k, alt in vorher.items():
        if k not in verlauf and tage_her(alt.get("stand", ""), heute) <= GEDULD_TAGE:
            verlauf[k] = alt

    schreib_json(DATEI, verlauf)
    return {"beobachtet": len(verlauf), "geändert": geaendert,
            "neu": len(verlauf) - len(set(vorher) & set(verlauf))}
