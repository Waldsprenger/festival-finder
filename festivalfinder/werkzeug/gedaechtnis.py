"""Was ein Lauf dem nächsten mitgibt — gepackt in eine einzige Datei.

Der Lauf auf GitHub beginnt jedes Mal auf einem frischen Rechner. Was er von
früheren Läufen braucht, steht in `DATEIEN`: der veröffentlichte Bestand
(Maßstab der Schranke und Grundlage jedes Bauschritts), der letzte gute Stand
jeder Quelle, Preis- und Neuheitenverlauf, der Maßstab der Ausbeute, die
Ortskoordinaten von Nominatim und der Bericht des letzten Laufs.

Bis Dezember 2026 lagen diese Dateien einzeln im Zwischenspeicher von GitHub
Actions, und der legte sie beim Zurückholen über die Dateien des Projekts —
auch über neuere. Jetzt reisen sie gepackt, und beim Auspacken gilt:

* Der **neuere Stand** gewinnt, gemessen am Inhaltsverzeichnis, das beim
  Packen mitkommt und danach neben den Daten liegen bleibt (`VERZEICHNIS`).
* Die **Ortskoordinaten** werden zusammengelegt: Was nur eine Seite kennt,
  bleibt. Jede fehlende kostet sonst eine Anfrage bei Nominatim.
* Der **Stand einer Quelle** gewinnt, wenn sein Datum neuer ist. So schlug bis
  zum 24. Dezember 2026 der Stand, den ein Lauf von zu Hause ins Projekt
  schrieb, den älteren aus dem Zwischenspeicher.
* Den Stand einer Quelle, die **ruht oder entfernt** ist, nimmt das Gedächtnis
  weder auf noch gibt es ihn heraus: Ihre Daten sollen gehen, auch die alten.
  Im Dezember 2026 widersprachen zwei Betreiber, ein dritter gibt seine Daten
  nur über eine eigene Schnittstelle her.
* Was **Verläufe und Bestand** noch von diesen dreien tragen können, tilgt
  `spuren_tilgen` beim Packen und beim Auspacken; Seiten im Zwischenspeicher,
  die seitdem kein Lauf mehr anfasste, gehen beim Packen (beides über
  `python -m festivalfinder gedaechtnis`).

Ortsverzeichnis und Kartengrenzen reisen daneben, als einzelne Dateien im
Zwischenspeicher. Der legt sie weiterhin über die des Projekts, und das soll er
auch: Der Lauf baut sie montags neu, und der nächste Push soll nicht wieder die
alten zeigen. Hat sie seitdem jemand im Projekt erneuert, holt der Lauf sie von
dort zurück (`aus_dem_projekt`).

Kommt gar keines zurück, endet der Lauf auf GitHub, bevor er sammelt oder baut
(`python -m festivalfinder gedaechtnis pruefen`): Finge er von vorn an, verdeckte
sein neues Gedächtnis das gute, das vielleicht nur gerade nicht zu erreichen war.

Ausgepackt wird nur, was hierher gehört, nur, was sich lesen lässt, und nie
über einen Pfad aus dem Archiv: Ein Eintrag „../.github/workflows/x.yml" bliebe
sonst nicht in `data/`.

Wo die Datei liegt, entscheidet der Workflow: im Zwischenspeicher von GitHub
Actions, den GitHub nicht zum Herunterladen anbietet (wie verschlossen er ist,
steht im README unter „Das Gedächtnis des Laufs"), und auf Wunsch verschlüsselt
in einem Release. Unverschlüsselt gehört sie in kein Release — das kann in
einem öffentlichen Projekt jeder herunterladen, und entschieden ist, dass außer
dem Laufbericht keine Rohdaten mehr öffentlich sind.
"""

import gzip
import io
import json
import re
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path

from ..pfade import DATA, lies_json, schreib_bytes, schreib_json

#: Name → Fassung des Projekts, die es gab, als der Lauf die Datei zuletzt baute
PROJEKTSTAND = "projektstand.json"
#: Einzelne Dateien in data/, die der nächste Lauf braucht
DATEIEN = ("festivals.json", "lauf.json", "datenstand.json", "quellen_stand.json",
           "preis_verlauf.json", "bestand_verlauf.json", "geo.json", PROJEKTSTAND)
#: Der Stand je Quelle
SCHNAPPSCHUSS = re.compile(r"^schnappschuss/[a-z0-9]+\.json\.gz$")
#: Das Inhaltsverzeichnis: im Archiv und, nach dem Packen, neben den Daten
VERZEICHNIS = "gedaechtnis.json"
#: Der erste Lauf ohne festapp, festivalnetworks und jambase: Zwei Betreiber
#: hatten widersprochen, der dritte gibt seine Daten nur über eine eigene
#: Schnittstelle her
OHNE_DIE_DREI_SEIT = "2026-12-21"
#: Derselbe Tag als Zeitpunkt (0 Uhr UTC), für die Seiten im Zwischenspeicher:
#: Was ein Lauf seitdem holte oder bestätigte, ist jünger; die letzten Seiten
#: der drei kamen am 14. Dezember
OHNE_DIE_DREI_AB = datetime.fromisoformat(OHNE_DIE_DREI_SEIT).replace(
    tzinfo=timezone.utc).timestamp()
#: So schrieben die drei einen Preis: „ab EUR 35,80" (festapp; ohne Währung
#: „ab 35,80", wie ihn der Fund ablegt), „ca. 120 €" (festivalnetworks),
#: „Eintritt frei" (jambase). Genauso schreiben festivalsunited und festivalalarm
#: („ab EUR …") und festivalabroad („Eintritt frei").
IHR_PREIS = re.compile(r"^(?:ab (?:\S{1,4} | )?\d+,\d\d|ca\. \S+ €|Eintritt frei)$")


def _jetzt() -> str:
    """In UTC, damit sich zwei Stände als Text vergleichen lassen."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _eintrag(tar: tarfile.TarFile, name: str, roh: bytes) -> None:
    info = tarfile.TarInfo(name)
    info.size, info.mode, info.mtime = len(roh), 0o644, int(time.time())
    tar.addfile(info, io.BytesIO(roh))


def laufende_quellen() -> set[str]:
    """Die Namen der Quellen, die mitlaufen — nur deren Stand reist mit."""
    from ..quellen import BAUPLAN
    return {bauart.name for bauart in BAUPLAN if not bauart.ruht}


def _quelle_des_standes(name: str) -> str:
    """„schnappschuss/wannafest.json.gz" → „wannafest"."""
    return name.rsplit("/", 1)[-1].split(".", 1)[0]


def packen(ziel: Path, daten: Path = DATA, quellen: set[str] | None = None) -> dict:
    """Das Gedächtnis in eine Datei packen; gibt das Inhaltsverzeichnis zurück.

    `quellen`: deren Stand mitkommt; ohne Angabe die, die mitlaufen.
    """
    quellen = laufende_quellen() if quellen is None else quellen
    namen = [n for n in DATEIEN if (daten / n).is_file()]
    namen += [f"schnappschuss/{p.name}"
              for p in sorted((daten / "schnappschuss").glob("*.json.gz"))
              if _quelle_des_standes(p.name) in quellen]
    verzeichnis = {"stand": _jetzt(), "dateien": namen}
    # Erst fertig packen, dann an seinen Platz: Abgelegt wird auch nach einem
    # Fehlschlag, und ein halbes Archiv verdeckte das letzte gute
    puffer = io.BytesIO()
    with tarfile.open(fileobj=puffer, mode="w:gz") as tar:
        _eintrag(tar, VERZEICHNIS, json.dumps(verzeichnis, indent=1).encode("utf-8"))
        for name in namen:
            _eintrag(tar, name, (daten / name).read_bytes())
    ziel.parent.mkdir(parents=True, exist_ok=True)
    schreib_bytes(ziel, puffer.getvalue())
    schreib_json(daten / VERZEICHNIS, verzeichnis)
    return verzeichnis


def _lesbar(name: str, roh: bytes) -> bool:
    """Ein abgerissener Lauf hinterlässt halbe Dateien — die bleiben draußen."""
    try:
        json.loads(gzip.decompress(roh) if name.endswith(".gz") else roh)
    except (OSError, EOFError, ValueError):
        return False
    return True


def _inhalt(datei: Path) -> dict[str, bytes]:
    """Name → Inhalt, nur für Einträge, die hierher gehören."""
    erlaubt = {*DATEIEN, VERZEICHNIS}
    inhalt: dict[str, bytes] = {}
    with tarfile.open(datei, "r:gz") as tar:
        for eintrag in tar:
            name = eintrag.name
            if not eintrag.isfile() or (name not in erlaubt
                                        and not SCHNAPPSCHUSS.match(name)):
                continue
            if (roh := tar.extractfile(eintrag)) is not None:
                inhalt[name] = roh.read()
    return inhalt


def _stand_einer_quelle(roh: bytes) -> str:
    try:
        return str(json.loads(gzip.decompress(roh)).get("stand", ""))
    except (OSError, EOFError, ValueError, AttributeError):
        return ""


def _orte_zusammenlegen(ziel: Path, roh: bytes, neuer: bool) -> str:
    eigen = lies_json(ziel, {}) or {}
    fremd = json.loads(roh)
    # Widersprechen sich beide, gilt der neuere Stand
    zusammen = {**eigen, **fremd} if neuer else {**fremd, **eigen}
    if zusammen == eigen:
        return "behalten"
    schreib_json(ziel, zusammen)
    return f"zusammengelegt (+{len(zusammen) - len(eigen)})"


def auspacken(datei: Path, daten: Path = DATA,
              quellen: set[str] | None = None) -> dict[str, str]:
    """Ein Gedächtnis zurückholen; gibt je Datei an, was mit ihr geschah.

    `quellen`: deren Stand zurückkommt; ohne Angabe die, die mitlaufen.
    """
    quellen = laufende_quellen() if quellen is None else quellen
    inhalt = _inhalt(datei)
    try:
        verzeichnis = json.loads(inhalt.pop(VERZEICHNIS, b"{}"))
    except ValueError:
        verzeichnis = {}
    hier = lies_json(daten / VERZEICHNIS, {}) or {}
    neuer = str(verzeichnis.get("stand", "")) > str(hier.get("stand", ""))

    was: dict[str, str] = {}
    for name, roh in sorted(inhalt.items()):
        ziel = daten / name
        ziel.parent.mkdir(parents=True, exist_ok=True)
        if SCHNAPPSCHUSS.match(name) and _quelle_des_standes(name) not in quellen:
            was[name] = "verworfen"
        elif not _lesbar(name, roh):
            was[name] = "unlesbar"
        elif name == "geo.json":
            was[name] = _orte_zusammenlegen(ziel, roh, neuer)
        elif SCHNAPPSCHUSS.match(name):
            eigen = _stand_einer_quelle(ziel.read_bytes()) if ziel.exists() else ""
            if _stand_einer_quelle(roh) > eigen:
                schreib_bytes(ziel, roh)
                was[name] = "übernommen"
            else:
                was[name] = "behalten"
        elif neuer or not ziel.exists():
            schreib_bytes(ziel, roh)
            was[name] = "übernommen"
        else:
            was[name] = "behalten"
    if neuer:
        schreib_json(daten / VERZEICHNIS, verzeichnis)
    return was


def _fassungen(git, namen) -> dict[str, str]:
    """Name → Kennung der Fassung im Projekt. Was nicht mitversioniert ist, fehlt."""
    zeilen = git("ls-tree", "HEAD", "--", *(f"data/{n}" for n in namen)).stdout.splitlines()
    return {pfad.removeprefix("data/"): kennung
            for _rechte, _art, kennung, pfad in (z.split(maxsplit=3) for z in zeilen)}


def _projektstand() -> dict[str, str]:
    stand = lies_json(DATA / PROJEKTSTAND)
    return stand if isinstance(stand, dict) else {}


def aus_dem_projekt(git, namen) -> list[str]:
    """Zurückholen, was im Projekt neuer ist als das, was der Lauf zuletzt baute.

    Bis Dezember 2026 sah, wer das Ortsverzeichnis berichtigte, nach dem Push
    noch bis Montag das alte. Ein Gedächtnis von damals kennt keinen
    Projektstand; dann bleibt alles, wie es ist.
    """
    if not (gebaut := _projektstand()):
        return []
    neuer = [n for n, kennung in _fassungen(git, namen).items()
             if n in gebaut and gebaut[n] != kennung]
    if not neuer or git("checkout", "HEAD", "--", *(f"data/{n}" for n in neuer)).returncode:
        return []
    # Leer heißt: Dagegen sind die Downloads des Laufs veraltet
    schreib_json(DATA / PROJEKTSTAND, {**gebaut, **dict.fromkeys(neuer, "")})
    return neuer


def downloads_veraltet(namen) -> bool:
    gebaut = _projektstand()
    return any(gebaut.get(n) == "" for n in namen)


def gebaut_merken(git, namen) -> None:
    """Der Lauf hat diese Dateien gerade neu gebaut."""
    schreib_json(DATA / PROJEKTSTAND, {**_projektstand(), **_fassungen(git, namen)})


def _vorher(tag) -> bool:
    """Liegt der Tag vor dem ersten Lauf ohne die drei? Wer keinen hat, auch."""
    return not isinstance(tag, str) or tag < OHNE_DIE_DREI_SEIT


def _ihr_startpreis(preis, seit) -> bool:
    return isinstance(preis, str) and bool(IHR_PREIS.match(preis)) and _vorher(seit)


def spuren_tilgen(daten: Path | None = None) -> dict[str, int]:
    """Was Verläufe und Bestand noch von festapp, festivalnetworks und jambase
    tragen können.

    Ihr Stand reist nicht mehr mit, ihre gespeicherten Seiten löscht der Lauf,
    und der Bestand führt nichts mehr, woran sie beteiligt waren. Die Verläufe
    aber behalten ein verschwundenes Festival zwei Monate lang und den ersten
    Preis, solange es besteht. Deshalb gehen:

    * im Preis- und im Bestandsverlauf die Einträge, die seit
      `OHNE_DIE_DREI_SEIT` kein Lauf mehr gesehen hat — darunter alles, was nur
      die drei kannten, mit Preis und Lineup. Bleibt vom Bestandsverlauf nichts,
      geht die Datei ganz, wie bei einem verlorenen Gedächtnis: Mit ihrem alten
      Beginn hielte der nächste Lauf sonst jedes Festival für neu. So käme es,
      holte der Lauf ein Gedächtnis von vor diesem Tag zurück.
    * im Preisverlauf jeder Eintrag, dessen erster Preis ihre Schreibweise hat
      und vor diesem Tag gesehen wurde, im Bestand ein solcher Startpreis. Das
      trifft auch festivalsunited, festivalalarm und festivalabroad, die genauso
      schreiben — welche Quelle den ersten Preis gab, steht nirgends. Ihre
      Beobachtung beginnt neu; sichtbar wird das nur an Startpreisen, die bis
      dahin in Klammern standen.

    Hat es einmal gegriffen, findet es nichts mehr: Was ein Lauf danach
    einträgt, trägt ein späteres Datum. Schreibt nur, was sich ändert; gibt je
    Datei zurück, wie viele Einträge oder Startpreise gingen.
    """
    daten = DATA if daten is None else daten
    weg: dict[str, int] = {}

    pfad = daten / "preis_verlauf.json"
    if isinstance(verlauf := lies_json(pfad), dict):
        bleibt = {k: e for k, e in verlauf.items()
                  if not isinstance(e, dict) or not (
                      _vorher(e.get("stand"))
                      or _ihr_startpreis(e.get("erst"), e.get("seit")))}
        if len(bleibt) < len(verlauf):
            schreib_json(pfad, bleibt)
            weg[pfad.name] = len(verlauf) - len(bleibt)

    pfad = daten / "bestand_verlauf.json"
    if isinstance(zustand := lies_json(pfad), dict) and isinstance(zustand.get("feste"), dict):
        feste = zustand["feste"]
        bleibt = {k: e for k, e in feste.items()
                  if not isinstance(e, dict) or not _vorher(e.get("stand"))}
        if feste and not bleibt:
            pfad.unlink()
            weg[pfad.name] = len(feste)
        elif len(bleibt) < len(feste):
            schreib_json(pfad, {**zustand, "feste": bleibt}, kompakt=True)
            weg[pfad.name] = len(feste) - len(bleibt)

    pfad = daten / "festivals.json"
    if isinstance(bestand := lies_json(pfad), list):
        getroffen = [d for d in bestand if isinstance(d, dict)
                     and _ihr_startpreis(d.get("price_start"), d.get("price_start_seit"))]
        for d in getroffen:
            d["price_start"] = d["price_start_seit"] = ""
        if getroffen:
            schreib_json(pfad, bestand)
            weg[pfad.name] = len(getroffen)
    return weg
