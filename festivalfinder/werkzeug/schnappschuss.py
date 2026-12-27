"""Der letzte gute Stand jeder Quelle, für den Fall, dass sie einen Lauf nicht bedient.

Bis Dezember 2026 hatte nur festivalticker einen: Die Quelle antwortet dem
Lauf auf GitHub-Servern mit 403, also legte ein Lauf von zu Hause ab, was er
geholt hatte, und der Serverlauf las es. Vom 22. August bis zum 3. Oktober
2026 war das die letzte Abschrift dessen, was die Quelle beantwortet hatte
(siehe README, „Am 22. August 2026: zu schnell gefragt").

Jetzt hat jede Quelle einen Stand, und er springt nicht mehr nur ein, wenn sie
ganz schweigt, sondern Seite für Seite: Eine Seite, die heute nicht zu holen
war — Zeitüberschreitung, 429, Frist des Laufs —, behält den Datensatz, den sie
beim letzten Mal ergab. Im Dezember 2026 lieferte festival-alarm an einem Tag
793 statt 1.391 Festivals und am nächsten gar keine; festivalfinder.eu fiel mit
einem einzigen 429 auf der ersten Listenseite ganz aus.

Vier Regeln halten das ehrlich:

* **Geschrieben** wird nur, was auch wirklich gefunden wurde. Ein Lauf ohne
  Funde lässt den Stand unangetastet — sonst löschte ausgerechnet der Lauf,
  der nichts erreicht, die letzte Abschrift. Teilläufe (`--limit`) schreiben nie.
* **Datiert** wird je Datensatz: wann ihn die Quelle zuletzt beantwortet hat.
  Wer übernommen wird, behält sein altes Datum.
* **Acht Wochen** (`HOECHSTALTER_TAGE`) trägt ein Datensatz, dann fällt er
  heraus — auch wenn die Quelle bis heute schweigt. Das Alter bleibt sichtbar:
  Ab `ALTERSGRENZE_TAGE` steht es als Warnung im Bericht.
* **Neu datiert** wird nur, was die Quelle in diesem Lauf wirklich beantwortet
  hat. Ein Lauf aus dem Zwischenspeicher liefert dieselben Seiten und sähe von
  außen aus wie ein frischer; datierte er neu, verstummte die Alterswarnung
  für immer.

Abgelegt wird je Quelle eine Datei in `data/schnappschuss/`. Alle gehören zum
Gedächtnis des Serverlaufs (`werkzeug/gedaechtnis.py`), keine liegt öffentlich
im Projekt. Bis zum 24. Dezember 2026 war die von festivalticker die Ausnahme
(`MITGEBEN`), weil nur ein Lauf von zu Hause sie auffrischen konnte.
"""

import gzip
import json
import zlib
from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime

from ..kern import geld, zeit
from ..kern.fund import Fund, fund
from ..pfade import DATA, schreib_bytes

#: Quellen, die der Serverlauf nicht erreichen kann und die deshalb ein Lauf
#: von zu Hause auffrischt (`python -m festivalfinder heimlauf`). Zurzeit
#: keine: festivalticker ist seit dem 24. Dezember 2026 angehalten, und sein
#: Betreiber möchte die Daten nicht öffentlich auf GitHub liegen haben. Wer
#: hier eine einträgt, muss ihren Stand auch in .gitignore ausnehmen.
MITGEBEN: tuple[str, ...] = ()

ORDNER = DATA / "schnappschuss"
#: Ab hier ist ein Stand alt genug, um daran zu erinnern
ALTERSGRENZE_TAGE = 21
#: Länger trägt ein Datensatz nicht, den die Quelle nicht mehr bestätigt hat
HOECHSTALTER_TAGE = 56
#: Was beim Lesen einer beschädigten Datei herauskommt
UNLESBAR = (OSError, EOFError, zlib.error, ValueError, TypeError, AttributeError)
_FELDER = {f.name for f in fields(Fund)}


@dataclass
class Vorrat:
    """Der abgelegte Stand einer Quelle."""

    funde: list[Fund] = field(default_factory=list)
    #: Wann die Quelle zuletzt geantwortet hat
    stand: str = ""
    #: Adresse → wann sie zuletzt gelesen wurde, wo das vor `stand` liegt
    gelesen: dict[str, str] = field(default_factory=dict)
    #: Warum die Datei nicht zu lesen war; leer, wenn es nichts zu klagen gibt
    fehler: str = ""

    def datum(self, f: Fund) -> str:
        """Wann die Quelle diesen Datensatz zuletzt beantwortet hat."""
        return self.gelesen.get(f.url, self.stand)


def datei(quelle: str):
    return ORDNER / f"{quelle}.json.gz"


def _als_zeile(f: Fund) -> dict:
    """Ein Fund als JSON — Termine als ISO-Datum, alles andere unverändert."""
    d = asdict(f)
    d["von"] = zeit.iso(f.von)
    d["bis"] = zeit.iso(f.bis)
    d["lineup"] = list(f.lineup)
    return d


def _aus_zeile(d: dict) -> Fund:
    """Durch denselben Trichter wie eine frisch gelesene Seite: Ein Datensatz
    trägt bis zu acht Wochen, und was heute gilt, gilt auch für ihn. Felder, die
    es im `Fund` nicht mehr gibt, fallen weg: Sonst wäre nach dem Umbenennen
    eines Feldes jeder Stand unlesbar."""
    d = {k: v for k, v in d.items() if k in _FELDER}
    if geld.aus_bahnwerbung(d.get("preis", ""), (d.get("quelle"),)):
        d["preis"] = ""
    return fund(**{**d,
                   "von": zeit.aus_iso(d.get("von")),
                   "bis": zeit.aus_iso(d.get("bis"))})


def _inhalt(quelle: str) -> dict:
    p = datei(quelle)
    if not p.exists():
        return {}
    return json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))


def schreiben(quelle: str, funde: list[Fund], *, frisch: bool = True,
              gelesen: dict[str, str] | None = None) -> bool:
    """Den Stand einer Quelle ablegen. False, wenn es nichts abzulegen gab.

    `frisch=False` heißt: Jede Seite kam aus dem Zwischenspeicher, die Quelle
    selbst hat in diesem Lauf nicht geantwortet. Der Inhalt darf dann trotzdem
    geschrieben werden — er ist ja derselbe —, das Datum aber nicht: Sonst
    trüge der Stand immer das Datum des Laufs, und die Alterswarnung
    verstummte für immer, obwohl niemand mehr etwas Neues gesehen hat.

    `gelesen` nennt für übernommene Datensätze, wann sie zuletzt gelesen wurden.
    """
    if not funde:
        return False
    ORDNER.mkdir(parents=True, exist_ok=True)
    heute = datetime.now().astimezone().strftime("%Y-%m-%d")
    stand = heute if frisch else (stand_von(quelle) or heute)
    adressen = {f.url for f in funde}
    alt = {url: tag for url, tag in sorted((gelesen or {}).items())
           if url in adressen and tag and tag < stand}
    roh = {
        "quelle": quelle,
        "stand": stand,
        # Nach Adresse sortiert: Die Seiten kommen aus vier Fäden zurück, also
        # in wechselnder Reihenfolge. Ohne das Sortieren unterschiede sich die
        # Datei nach jedem Lauf, obwohl kein einziges Festival anders ist.
        "records": [_als_zeile(f) for f in sorted(funde, key=lambda f: (f.url, f.name))],
    }
    if alt:
        roh["gelesen"] = alt
    inhalt = json.dumps(roh, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    # mtime auf 0, aus demselben Grund.
    schreib_bytes(datei(quelle), gzip.compress(inhalt, 9, mtime=0))
    return True


def stand_von(quelle: str) -> str:
    """Nur das Datum des abgelegten Standes; leer, wenn es keinen lesbaren gibt."""
    try:
        return _inhalt(quelle).get("stand", "")
    except UNLESBAR:
        return ""


def vorrat(quelle: str) -> Vorrat:
    """Der abgelegte Stand samt Datum je Datensatz; leer, wenn es keinen gibt.

    Eine beschädigte Datei kostet diese Quelle ihren Stand, nicht den Lauf. Der
    Grund steht dann in `fehler`, damit er gemeldet werden kann.
    """
    try:
        inhalt = _inhalt(quelle)
        return Vorrat(funde=[_aus_zeile(d) for d in (inhalt.get("records") or [])],
                      stand=inhalt.get("stand", ""),
                      gelesen=dict(inhalt.get("gelesen") or {}))
    except UNLESBAR as exc:
        return Vorrat(fehler=f"{type(exc).__name__}: {exc}")


def lesen(quelle: str) -> tuple[list[Fund], str]:
    """Der abgelegte Stand und sein Datum; leer, wenn es keinen gibt."""
    v = vorrat(quelle)
    return v.funde, v.stand


def alter_in_tagen(stand: str) -> int | None:
    """Wie viele Tage der Stand auf dem Buckel hat."""
    try:
        return (date.today() - date.fromisoformat(stand)).days
    except (TypeError, ValueError):
        return None
