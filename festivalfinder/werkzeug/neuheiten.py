"""Seit wann kennen wir das? — die Grundlage für „was ist neu".

Zwei Arten von Neuigkeit, und die zweite ist die interessantere:

* **Ein Festival ist neu** — es stand vorher in keiner Quelle.
* **Eine Band ist bestätigt** — das Festival steht längst in der Liste, aber im
  Lineup steht jetzt jemand, der vorher nicht darin stand. Wacken kennt jeder;
  interessant wird es, wenn dort Powerwolf dazukommt.

Festgehalten wird deshalb nicht, *was an welchem Tag passiert ist*, sondern
*seit wann wir etwas kennen*: je Festival ein Datum, je Band im Lineup ein
Datum. Das ist dieselbe Auskunft, aber einmal je Sache statt einmal je
Ereignis — und damit ohne Zeitfenster. Wer nach vierzig Tagen wiederkommt,
bekommt die Änderungen aus vierzig Tagen; wer nach einem halben Jahr
wiederkommt, die aus einem halben Jahr. Ein Tagebuch mit Rückblickgrenze
konnte das nicht: Was älter war als die Grenze, fiel still heraus.

Begrenzt wird trotzdem, nur an der richtigen Stelle: Ein Festival, das aus
allen Quellen verschwunden ist, fliegt nach `GEDULD_TAGE` heraus. Damit wächst
die Datei nicht mit den Jahrgängen, sondern bleibt so groß wie der Bestand.

Vier Regeln halten das ruhig:

* **Der erste Lauf meldet nichts.** Ohne einen Zustand zum Vergleichen wäre
  jedes der 13.338 Festivals neu. Der Tag, an dem die Aufzeichnung begann,
  steht als `beginn` in der Datei; alles, was dieses Datum trägt, gilt als
  „schon immer da" — dauerhaft, nicht nur beim ersten Mal.
* **Was einen Lauf lang fehlt, ist nicht verschwunden**, weder ein Festival
  noch eine Band. Solange festivalticker den Serverlauf abwies, fehlten rund
  800 Festivals. Ohne Geduld wären sie bei der Rückkehr allesamt „neu" gewesen.
* **Ein anderer Name macht kein Festival neu.** Name, Ort und Termin nennt die
  beste Quelle, die es gerade führt. Fällt sie weg, heißt „Vatertags Rockweekend
  Open Air" plötzlich „Vatertags Rock Weekend". Wiedererkannt wird es an seinen
  Quellseiten, die deshalb mit in der Datei stehen (`_wiedererkannt`).
* **Eine andere Schreibweise macht keine Band neu.** Verglichen wird der
  Bandschlüssel: Kippt „Motorhead" zu „Motörhead", hat niemand zugesagt.
"""

from datetime import date

from ..kern.festival import Festival, aus_bestand
from ..kern.text import Kuerzel, band_key, bandname
from ..kern.zeit import tage_her
from ..netz import haus
from ..pfade import DATA, lies_json, schreib_json

#: Seit wann wir welches Festival und welche Band kennen
DATEI = DATA / "bestand_verlauf.json"

#: So lange bleibt ein Festival oder eine Band im Gedächtnis, auch wenn gerade
#: keine Quelle sie nennt
GEDULD_TAGE = 60

_OHNE_KUERZEL = Kuerzel({})


def lesen() -> dict:
    """Der aufgezeichnete Stand: `{"beginn": …, "stand": …, "feste": {…}}`.

    Je Festival, unter seiner Kennung: `seit` und `stand` (zum ersten und zum
    letzten Mal gesehen), `seiten` (die Adressen der Quellseiten), `bands`
    (Name → seit wann) und, wo es sie gibt, `fehlend` (Name → seit wann und bis
    wann im Lineup).
    """
    roh = lies_json(DATEI, {}) or {}
    return {"beginn": roh.get("beginn", ""), "stand": roh.get("stand", ""),
            "feste": roh.get("feste") or {}}


def verfolgen(festivals: list[Festival], heute: str | None = None) -> dict[str, int]:
    """Aufzeichnen, seit wann wir was kennen; gibt die Zugänge dieses Laufs zurück."""
    heute = heute or date.today().isoformat()
    vorher = lesen()
    beginn = vorher["beginn"] or heute
    # Ein Lauf nach langer Pause richtet sich neu aus, statt zu urteilen. Die
    # Geduld fragt „wie lange hat keine Quelle das mehr geliefert" — und wenn
    # zwei Monate lang gar nicht gesammelt wurde, hat niemand gefragt. Ohne
    # diese Ausnahme wäre nach einer Pause der ganze Bestand „neu"; GitHub
    # schaltet zeitgesteuerte Läufe nach 60 Tagen ohne Aktivität ab, die Pause
    # ist also keine Erfindung.
    pause = tage_her(vorher["stand"], heute) if vorher["stand"] else 0

    def frisch(stand: str) -> bool:
        return pause > GEDULD_TAGE or tage_her(stand, heute) <= GEDULD_TAGE

    bekannt = {k: e for k, e in _mit_seiten(vorher["feste"]).items()
               if frisch(e.get("stand", ""))}
    fruehere = _wiedererkannt(festivals, bekannt)

    feste: dict[str, dict] = {}
    neue_feste = neue_bands = 0

    for f in festivals:
        alte = [(k, bekannt[k]) for k in sorted(fruehere[f.kennung])]
        seit = min((e.get("seit") or beginn for _, e in alte), default=heute)
        erste, fehlend = _alte_bands(f, alte)
        # Bands, die es beim ersten Sehen des Festivals schon gab, tragen
        # dessen Datum: Sie sind keine eigene Neuigkeit.
        bands = {name: min((erste[k] for k in _schluessel(name) if k in erste), default=heute)
                 for name in f.lineup}

        feste[f.kennung] = {"seit": seit, "stand": heute, "bands": bands,
                            "seiten": sorted(set(f.quellen.values()))}
        if (fehlend := {name: tage for name, tage in fehlend.items() if frisch(tage[1])}):
            feste[f.kennung]["fehlend"] = fehlend
        if not alte and seit > beginn:
            neue_feste += 1
        elif alte:
            neue_bands += sum(1 for name in bands if not _schluessel(name) & erste.keys())

    for kennung, alt in bekannt.items():
        feste.setdefault(kennung, alt)

    schreib_json(DATEI, {"beginn": beginn, "stand": heute, "feste": feste},
                 kompakt=True)
    return {"festivals": neue_feste, "bands": neue_bands, "bekannt": len(feste)}


def vergessen(festivals: list[Festival], haeuser: set[str]) -> int:
    """Nach dem Abschalten einer Quelle: was nur von ihr stammen kann, geht.
    Gibt zurück, an wie vielen Festivals sie beteiligt war.

    Zu erkennen ist sie am Rechner ihrer Seiten (`haeuser`). Ein Fest, das sonst
    niemand führt, fällt heraus, ebenso eines ganz ohne Seiten. Den übrigen
    bleiben die Bands, die auch heute im Lineup stehen: `festivals` ist schon
    ohne die Quelle zusammengeführt.
    """
    zustand = lesen()
    spielt: dict[str, set[str]] = {}
    for f in festivals:
        for url in f.quellen.values():
            spielt.setdefault(url, set()).update(k for b in f.lineup for k in _schluessel(b))
    bleibt = {}
    beteiligt = 0
    for kennung, e in _mit_seiten(zustand["feste"]).items():
        seiten = [url for url in e["seiten"] if haus(url) not in haeuser]
        if seiten and len(seiten) == len(e["seiten"]):
            bleibt[kennung] = e
            continue
        beteiligt += 1
        if seiten:
            noch = set().union(*(spielt.get(url, ()) for url in seiten))
            bleibt[kennung] = {
                "seit": e.get("seit", ""), "stand": e.get("stand", ""), "seiten": seiten,
                "bands": {b: tag for b, tag in (e.get("bands") or {}).items()
                          if _schluessel(b) & noch}}
    if beteiligt:
        schreib_json(DATEI, {**zustand, "feste": bleibt}, kompakt=True)
    return beteiligt


def _mit_seiten(feste: dict[str, dict]) -> dict[str, dict]:
    """Ergänzt die Quellseiten, wo der Verlauf sie noch nicht mitschrieb.

    Bis zum 21. Dezember 2026 stand darin nur die Kennung. Die Seiten dazu
    kennt der letzte Bestand, der jetzt noch daneben liegt: Geschrieben wird
    der neue erst nach dem Verlauf.
    """
    if all("seiten" in e for e in feste.values()):
        return feste
    bestand = aus_bestand(lies_json(DATEI.with_name("festivals.json"), []) or [])
    seiten = {f.kennung: list(f.quellen.values()) for f in bestand}
    return {k: {"seiten": seiten.get(k, []), **e} for k, e in feste.items()}


def _wiedererkannt(festivals: list[Festival], bekannt: dict[str, dict]) -> dict[str, set[str]]:
    """Zu jeder Kennung die, unter denen wir das Festival schon kennen.

    Zuerst sagt es die Quellseite: Sie bleibt dieselbe, wenn eine andere Quelle
    den Namen stellt, der Ort nachgetragen oder der Termin bekannt wird. Das
    Jahr muss passen, denn viele Seiten beschreiben nach dem Fest die nächste
    Ausgabe, und die ist neu. Wer noch kein Jahr nennt, passt zu jedem.

    Sonst entscheidet die Kennung — es sei denn, der Eintrag gehört schon einer
    anderen Ausgabe desselben Jahres: Kommt zum Fest im September eines im März
    dazu, trägt das frühere die Kennung, unter der bisher das andere stand.
    """
    auf_seite: dict[str, list[str]] = {}
    for kennung, e in bekannt.items():
        for url in e.get("seiten") or ():
            auf_seite.setdefault(url, []).append(kennung)

    gefunden: dict[str, set[str]] = {}
    vergeben: set[str] = set()
    for f in festivals:
        treffer = {k for url in f.quellen.values() for k in auf_seite.get(url, ())
                   if not f.jahr or _jahr(k) in ("", f.jahr)}
        gefunden[f.kennung] = treffer
        vergeben |= {k for k in treffer if _jahr(k) == f.jahr}
    for kennung, treffer in gefunden.items():
        if not treffer and kennung in bekannt and kennung not in vergeben:
            treffer.add(kennung)
    return gefunden


def _jahr(kennung: str) -> str:
    return kennung.split("|")[1] if "|" in kennung else ""


def _alte_bands(f: Festival, alte: list[tuple[str, dict]]) -> tuple[dict[str, str], dict]:
    """Welche Bands wir bei diesem Festival schon kennen.

    Zurück kommen zu jedem Bandschlüssel das erste Datum und dazu die Bands, die
    heute fehlen, mit erstem und letztem Tag. Gemerkt wird das Fehlen nur für
    dieselbe Ausgabe: Wer 2026 spielte, ist für 2027 noch nicht bestätigt.
    """
    erste: dict[str, str] = {}
    fehlend: dict[str, list[str]] = {}
    heute = {k for name in f.lineup for k in _schluessel(name)}
    for kennung, e in alte:
        stand = {name: [seit, e.get("stand", "")] for name, seit in (e.get("bands") or {}).items()}
        for name, (seit, zuletzt) in {**(e.get("fehlend") or {}), **stand}.items():
            schluessel = _schluessel(name)
            for k in schluessel:
                erste[k] = min(seit, erste.get(k, seit))
            if not schluessel & heute and _jahr(kennung) in ("", f.jahr):
                vorher = fehlend.get(name, [seit, zuletzt])
                fehlend[name] = [min(seit, vorher[0]), max(zuletzt, vorher[1])]
    return erste, fehlend


def _schluessel(band: str) -> set[str]:
    """Woran eine Band zu erkennen ist, wie auch immer sie geschrieben steht.

    Ob „LP" für Linkin Park steht, entscheidet jeder Lauf für sich
    (`bund.bandnamen.kollisionen`); deshalb gelten beide Lesarten. Und was vor
    einer neuen Regel aufgezeichnet wurde, wird gelesen wie heute: „19 Uhr
    Friffer Galore" ist Friffer Galore.
    """
    name = bandname(band) or band
    return {band_key(name), _OHNE_KUERZEL.band_key(name)}


def zugaenge(zustand: dict, kennung: str) -> tuple[str, dict[str, str]]:
    """Seit wann es dieses Festival gibt, und welche Band seit wann dazu.

    Zurück kommt nur, was nach dem Beginn der Aufzeichnung liegt — und bei den
    Bands nur, was später kam als das Festival selbst. Wer beim ersten Sehen
    schon im Lineup stand, ist keine eigene Meldung wert.
    """
    beginn = zustand["beginn"]
    eintrag = zustand["feste"].get(kennung)
    if not eintrag:
        return "", {}
    seit = eintrag["seit"] if eintrag["seit"] > beginn else ""
    bands = {name: datum for name, datum in (eintrag.get("bands") or {}).items()
             if datum > beginn and datum > eintrag["seit"]}
    return seit, bands
