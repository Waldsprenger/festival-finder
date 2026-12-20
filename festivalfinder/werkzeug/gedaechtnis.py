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
* Der **Stand einer Quelle** gewinnt, wenn sein Datum neuer ist. So schlägt der
  Stand, den ein Lauf von zu Hause ins Projekt schreibt, den älteren aus dem
  Zwischenspeicher.
* Den Stand einer Quelle, die **ruht oder entfernt** ist, nimmt das Gedächtnis
  weder auf noch gibt es ihn heraus: Ihre Daten sollen gehen, auch die alten.
  Im Dezember 2026 baten drei Betreiber darum.

Ausgepackt wird nur, was hierher gehört, nur, was sich lesen lässt, und nie
über einen Pfad aus dem Archiv: Ein Eintrag „../.github/workflows/x.yml" bliebe
sonst nicht in `data/`.

Wo die Datei liegt, entscheidet der Workflow: im Zwischenspeicher von GitHub
Actions, der nicht öffentlich ist, und auf Wunsch verschlüsselt in einem
Release. Unverschlüsselt gehört sie in kein Release — das kann in einem
öffentlichen Projekt jeder herunterladen, und entschieden ist, dass außer dem
Laufbericht keine Rohdaten mehr öffentlich sind.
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

#: Einzelne Dateien in data/, die der nächste Lauf braucht
DATEIEN = ("festivals.json", "lauf.json", "datenstand.json", "quellen_stand.json",
           "preis_verlauf.json", "bestand_verlauf.json", "geo.json")
#: Der Stand je Quelle
SCHNAPPSCHUSS = re.compile(r"^schnappschuss/[a-z0-9]+\.json\.gz$")
#: Das Inhaltsverzeichnis: im Archiv und, nach dem Packen, neben den Daten
VERZEICHNIS = "gedaechtnis.json"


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
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(ziel, "w:gz") as tar:
        _eintrag(tar, VERZEICHNIS, json.dumps(verzeichnis, indent=1).encode("utf-8"))
        for name in namen:
            _eintrag(tar, name, (daten / name).read_bytes())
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
