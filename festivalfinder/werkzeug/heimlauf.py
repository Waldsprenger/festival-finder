"""Der wöchentliche Heimlauf: festivalticker von zu Hause, ohne dass jemand daran denkt.

**Er steht seit dem 24. Dezember 2026.** Der Betreiber bietet statt des
Auslesens der Seiten eine Schnittstelle an, die auch GitHub erreicht. Die
Aufgabe startet weiter täglich, zieht den Code nach und hört dort auf, solange
`schnappschuss.MITGEBEN` keine Quelle nennt. Was folgt, beschreibt, wie er
arbeitete.

festivalticker antwortet den Servern von GitHub mit 403; seinen Stand frischt
nur ein Lauf vom eigenen Rechner auf (`python -m festivalfinder heimlauf`,
siehe README, „Am 22. August 2026: zu schnell gefragt"). Seit Dezember 2026
stößt ihn wieder die Windows-Aufgabenplanung an, aber anders als im August,
als eine Aufgabe jeden Abend alles holen sollte:

* **Einmal die Woche, vor dem Montagslauf.** Die Aufgabe startet täglich um
  20 Uhr; um 18 Uhr, wie anfangs, war der Rechner selten an. Gearbeitet wird
  erst, wenn der Stand eine Woche alt ist, an einem Samstag oder Sonntag
  schon ab vier Tagen (`faellig`). So liegt der neue Stand meist am
  Samstagabend bereit, und der Serverlauf am Montag rechnet ihn ein. War der
  Rechner aus, holt der nächste Start das nach.
* **Ein Versuch am Tag**, auch ein abgebrochener. Nach einer Absage (403)
  ruht die Quelle eine Woche: Die Sperre vom August 2026 hob festivalticker
  erst nach sechs Wochen auf, und jeder neue Anlauf hätte sie verlängern
  können. Was bis zur Absage gelesen war, wird trotzdem veröffentlicht.
* **Nach drei Stunden** (`FRIST_MIN`) fragt der Lauf nichts mehr und legt
  ab, was er hat, lange bevor die Aufgabenplanung ihn abbräche.
* **In einer eigenen Kopie des Projekts** (`KOPIE`), die vorher den
  veröffentlichten Stand holt. Gerechnet wird mit geprüftem Code,
  veröffentlicht nur der Stand von festivalticker; was im Arbeitsordner
  gerade entsteht, bleibt unberührt.
* **Wach** bleibt der Rechner, solange der Lauf dauert (gut zwei Stunden).

Veröffentlicht wird mit „[skip ci]": Ein Push baut nur, er sammelt nicht.
Den neuen Stand rechnet erst der nächste Montagslauf ein, ein Bau
dazwischen brächte nichts Neues.
"""

import json
import os
import subprocess
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from ..pfade import BASE, schreib_json
from . import schnappschuss

QUELLE = "festivalticker"
#: Die Datei, die der Heimlauf ablegt und veröffentlicht
STAND = f"data/schnappschuss/{QUELLE}.json.gz"

#: So alt darf der Stand an jedem Tag werden ...
TAKT_TAGE = 7
#: ... samstags und sonntags nur so alt, damit er vor dem Montagslauf bereitliegt
WOCHENENDE_TAGE = 4
#: So lange ruht die Quelle nach einer Absage
PAUSE_NACH_ABSAGE_TAGE = 7

#: Ausgang von `python -m festivalfinder heimlauf`
OK, NICHTS, ABGEWIESEN = 0, 1, 2

AUFGABE = "Festival-Finder Heimlauf"
UHRZEIT = "20:00"
#: Die eigene Kopie des Projekts, in der die Aufgabe arbeitet
KOPIE = Path.home() / "festival-finder-heimlauf"
#: Zustand und Protokoll, je Kopie; nicht in der Versionsverwaltung
ZUSTAND = "data/heimlauf.json"
PROTOKOLL = "data/heimlauf.log"
#: Größer wird das Protokoll nicht; das vorige bleibt als .alt daneben
PROTOKOLL_HOECHSTENS = 1_000_000
#: Nach so vielen Minuten fragt der Lauf nichts mehr und legt ab, was er hat;
#: gut zwei Stunden braucht er ...
FRIST_MIN = 180
#: ... und nach so vielen Stunden bräche ihn die Aufgabenplanung ab, samt allem,
#: was er bis dahin gelesen hat
ZEITLIMIT_STUNDEN = 4

#: Unter pythonw ginge sonst für jeden git-Aufruf ein Konsolenfenster auf
_OHNE_FENSTER = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _datum(text) -> date | None:
    try:
        return date.fromisoformat(str(text))
    except ValueError:
        return None


def faellig(stand: str, zustand: dict, heute: date) -> str:
    """Leer, wenn heute ein Lauf ansteht; sonst der Grund, warum nicht."""
    versuch = _datum(zustand.get("versuch"))
    if versuch == heute:
        return "heute schon versucht"
    if versuch and zustand.get("ausgang") == "abgewiesen" \
            and (heute - versuch).days < PAUSE_NACH_ABSAGE_TAGE:
        return (f"{QUELLE} hat am {versuch} abgewiesen, Ruhe bis "
                f"{versuch + timedelta(days=PAUSE_NACH_ABSAGE_TAGE)}")
    if (alt := _datum(stand)) is None:
        return ""                                       # noch nie geholt
    tage = (heute - alt).days
    grenze = WOCHENENDE_TAGE if heute.weekday() >= 5 else TAKT_TAGE
    if tage >= grenze:
        return ""
    if tage < 1:
        return f"Stand vom {alt} ist von heute"
    return f"Stand vom {alt} ist erst {'einen Tag' if tage == 1 else f'{tage} Tage'} alt"


def zustand_lesen(pfad: Path) -> dict:
    """Wann zuletzt versucht, mit welchem Ausgang; leer, wenn unbekannt."""
    try:
        inhalt = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return inhalt if isinstance(inhalt, dict) else {}


def protokoll_umleiten(pfad: Path, *, drehen: bool = False) -> None:
    """Ausgaben in eine Datei statt auf die Konsole: pythonw hat keine.

    Nur der Lauf der Aufgabe dreht das Protokoll weiter, nie der Kindlauf,
    der in dieselbe Datei schreibt, während sie offen ist.
    """
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if drehen and pfad.exists() and pfad.stat().st_size > PROTOKOLL_HOECHSTENS:
        pfad.replace(pfad.with_name(pfad.name + ".alt"))
    # Bleibt offen, solange der Lauf dauert
    sys.stdout = sys.stderr = open(pfad, "a", encoding="utf-8", buffering=1)


@contextmanager
def wach():
    """Solange der Lauf dauert, schläft Windows nicht ein; anderswo geschieht nichts."""
    kern = None
    if sys.platform == "win32":
        import ctypes
        kern = ctypes.windll.kernel32
        kern.SetThreadExecutionState(0x80000001)   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    try:
        yield
    finally:
        if kern is not None:
            kern.SetThreadExecutionState(0x80000000)   # ES_CONTINUOUS: wieder wie sonst


def git_in(wurzel: Path):
    """git in diesem Ordner, ohne Fenster; gibt das Ergebnis samt Ausgabe zurück."""
    def git(*args: str) -> subprocess.CompletedProcess:
        ergebnis = subprocess.run(["git", "-C", str(wurzel), *args], capture_output=True,
                                  text=True, encoding="utf-8", errors="replace",
                                  creationflags=_OHNE_FENSTER)
        if ergebnis.returncode:
            print(f"git {' '.join(args[:2])}: {(ergebnis.stderr or ergebnis.stdout).strip()}")
        return ergebnis
    return git


def kind_in(wurzel: Path):
    """`python -m festivalfinder heimlauf` als eigener Prozess, mit dem frisch geholten Code."""
    def kind() -> int:
        protokoll = wurzel / PROTOKOLL
        if sys.stdout:
            sys.stdout.flush()
        with open(protokoll, "a", encoding="utf-8") as ausgabe:
            return subprocess.run(
                [sys.executable, "-m", "festivalfinder", "heimlauf",
                 "--frist", str(FRIST_MIN), "--protokoll", str(protokoll)],
                cwd=wurzel, stdin=subprocess.DEVNULL, stdout=ausgabe,
                stderr=subprocess.STDOUT, creationflags=_OHNE_FENSTER).returncode
    return kind


def schieben(git) -> int:
    """Veröffentlichen, was hier liegt; hat der Serverlauf inzwischen etwas
    abgelegt (die Chronik), erst nachziehen."""
    if git("push").returncode == 0:
        return OK
    if git("pull", "--rebase", "--autostash").returncode == 0 and git("push").returncode == 0:
        return OK
    print("Nicht veröffentlicht - der nächste Start versucht es wieder")
    return NICHTS


def veroeffentlichen(git, stand: str) -> int:
    """Den neuen Stand von festivalticker committen und pushen, sonst nichts."""
    if not git("status", "--porcelain", "--", STAND).stdout.strip():
        print("Stand unverändert, nichts zu veröffentlichen")
        return OK
    nachricht = (f"Stand von {QUELLE}: {stand}\n\n"
                 "Woechentlicher Heimlauf, angestossen von der Aufgabenplanung.\n"
                 "Einrechnen wird ihn der naechste Montagslauf. [skip ci]\n")
    if git("commit", "-m", nachricht, "--", STAND).returncode:
        return NICHTS
    return schieben(git)


def woechentlich(wurzel: Path = BASE, *, git=None, kind=None, heute: date | None = None,
                 stand_von=None) -> int:
    """Was die Aufgabe jeden Tag tut: nachziehen, prüfen, ob fällig, laufen,
    veröffentlichen. Gibt 0 zurück, wenn nichts zu tun war oder alles klappte."""
    heute = heute or date.today()
    git = git or git_in(wurzel)
    kind = kind or kind_in(wurzel)
    stand_von = stand_von or (lambda: schnappschuss.stand_von(QUELLE))
    zustand_pfad = wurzel / ZUSTAND
    print(f"--- {datetime.now():%Y-%m-%d %H:%M} Heimlauf in {wurzel}")

    if git("pull", "--rebase", "--autostash").returncode:
        print("Den veröffentlichten Stand nicht bekommen - kein Netz? Der nächste Start versucht es wieder")
        return NICHTS
    # Ein Stand, der beim letzten Mal nicht hinauskam
    vorn = git("rev-list", "--count", "@{u}..HEAD")
    if vorn.returncode == 0 and vorn.stdout.strip() not in ("", "0"):
        print(f"Noch nicht veröffentlicht: {vorn.stdout.strip()} Commit(s)")
        schieben(git)

    if QUELLE not in schnappschuss.MITGEBEN:
        print(f"Angehalten: {QUELLE} wird nicht mehr abgerufen")
        return OK
    if grund := faellig(stand_von(), zustand_lesen(zustand_pfad), heute):
        print(f"Nicht fällig: {grund}")
        return OK
    schreib_json(zustand_pfad, {"versuch": heute.isoformat(), "ausgang": "läuft"})
    with wach():
        code = kind()
    ausgang = {OK: "ok", ABGEWIESEN: "abgewiesen"}.get(code, "nichts")
    schreib_json(zustand_pfad, {"versuch": heute.isoformat(), "ausgang": ausgang})
    print(f"Heimlauf: {ausgang}")
    # Auch nach einer Absage: Was bis dahin gelesen war, ist neuer als der
    # veröffentlichte Stand (jeder Datensatz trägt sein Datum). Liegen bleiben
    # darf es in der Kopie nicht, sonst rechnete `faellig` mit einem Stand,
    # den sonst niemand hat.
    veroeffentlicht = veroeffentlichen(git, stand_von())
    return code if code != OK else veroeffentlicht


# --------------------------------------------------------------------------
# Einrichten
# --------------------------------------------------------------------------

BESCHREIBUNG = ("Holt einmal die Woche festivalticker von diesem Rechner und "
                "veröffentlicht den Stand für festival-finder. Startet täglich, "
                "arbeitet nur, wenn der Stand fällig ist (siehe README).")


def aufgabe_xml(programm: Path, kopie: Path, benutzer: str, ab: date) -> str:
    """Die Aufgabe für die Windows-Aufgabenplanung.

    Nur angemeldet und ohne gespeichertes Kennwort (InteractiveToken): Dann
    kommt git an die Anmeldung, die die Windows-Anmeldeinformationen für
    GitHub halten. Wird ein Start verpasst, folgt er, sobald der Rechner
    wieder läuft; nach vier Stunden bricht die Planung einen hängenden Lauf ab.
    Das Programm steht in Anführungszeichen, weil sein Pfad Leerzeichen
    enthalten kann („C:\\Users\\Arne Waldsperger\\..."); das Startverzeichnis
    nimmt die Planung ohne.
    """
    e = escape
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>{e(BESCHREIBUNG)}</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>{ab.isoformat()}T{UHRZEIT}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>1</DaysInterval>
      </ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{e(benutzer)}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT{ZEITLIMIT_STUNDEN}H</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>"{e(str(programm))}"</Command>
      <Arguments>-m festivalfinder heimlauf --woechentlich --protokoll {PROTOKOLL}</Arguments>
      <WorkingDirectory>{e(str(kopie))}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def einrichten(kopie: Path = KOPIE, *, ausfuehren=subprocess.run, heute: date | None = None,
               quelle: str = "") -> int:
    """Die eigene Kopie anlegen oder nachziehen und die Aufgabe eintragen.

    Darf beliebig oft laufen: Eine vorhandene Aufgabe wird ersetzt. Geklont
    wird, woher auch dieser Ordner stammt.
    """
    if (kopie / ".git").exists():
        schritt = ["git", "-C", str(kopie), "pull", "--rebase", "--autostash"]
    else:
        quelle = quelle or git_in(BASE)("remote", "get-url", "origin").stdout.strip()
        schritt = ["git", "clone", quelle, str(kopie)]
    if ausfuehren(schritt).returncode:
        print(f"Gescheitert: {' '.join(schritt)}")
        return NICHTS
    programm = Path(sys.executable).with_name("pythonw.exe")
    if not programm.exists():
        programm = Path(sys.executable)
    benutzer = f"{os.environ.get('USERDOMAIN', '')}\\{os.environ.get('USERNAME', '')}".lstrip("\\")
    datei = kopie / "data" / "heimlauf-aufgabe.xml"
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(aufgabe_xml(programm, kopie, benutzer, heute or date.today()),
                     encoding="utf-16")
    if ausfuehren(["schtasks", "/Create", "/TN", AUFGABE, "/XML", str(datei), "/F"]).returncode:
        print("Die Aufgabe ließ sich nicht eintragen")
        return NICHTS
    print(f"Eingetragen: „{AUFGABE}\", täglich um {UHRZEIT} in {kopie}; "
          f"gearbeitet wird nur, wenn der Stand fällig ist.")
    return OK
