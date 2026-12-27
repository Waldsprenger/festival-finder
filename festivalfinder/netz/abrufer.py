"""Seiten holen, zwischenspeichern und dabei höflich bleiben.

Jede abgerufene Seite landet unter `cache/`, benannt nach dem SHA-1 ihrer
Adresse und gepackt. Ein zweiter Lauf am selben Tag kommt damit ohne einen
einzigen Abruf aus; ein Lauf mit `offline=True` stellt gar keine Anfrage und
nimmt jede gespeicherte Seite, gleich wie alt.

Rücksicht in fünf Stufen:

* **robots.txt** gilt, in jedem Lauf neu gelesen. Was sie verbietet, wird
  nicht gefragt, auch wenn es eine Quelle kostet. Ist sie wegen eines Server-
  oder Leitungsfehlers nicht zu bekommen, wird nach RFC 9309 gar nichts
  gefragt; gibt es sie nicht (404), ist alles erlaubt.
* **Mindestabstand** je Rechner, von Beginn zu Beginn gezählt, gleich wie
  viele Fäden fragen. festivalticker sperrte im August 2026 die Adresse des
  eigenen Rechners — zu viele Anfragen in zu kurzer Zeit, gemeldet mit 403
  ohne Vorwarnung. Dagegen hilft nur, vorher langsam genug zu sein.
* **429** heißt „zu schnell": einmal pausieren (so lange, wie `Retry-After`
  sagt), dann eine Sekunde mehr Abstand. Nach einer Reihe ruhiger Antworten
  wird der Abstand wieder kürzer. Ohne das galt eine einzige Bitte für den
  ganzen Lauf, und acht Sekunden je Seite machten aus 3.000 Seiten sieben
  Stunden — länger, als ein Lauf auf GitHub dauern darf. Hilft alle Geduld
  nicht, fünf Seiten in Folge, oder verlangt der Rechner eine längere Pause,
  als der Lauf sie einlegt, bleibt er für den Rest des Laufs in Ruhe.
* **403** ist eine Absage. Kein zweiter Anlauf, und nach fünf Absagen bleibt
  der Rechner für den Rest des Laufs in Ruhe. Umgangen wird nichts.
* **Keine Leitung** (Zeitüberschreitung, Verbindungsfehler, 5xx): Nach fünf
  Seiten in Folge gilt der Rechner für diesen Lauf als nicht erreichbar.
  festival-alarm nahm im Dezember 2026 keine Verbindung von GitHub-Servern an,
  und jede Seite hing dreimal 45 Sekunden.

Jede dieser Regeln gilt auch für das Ziel einer **Weiterleitung**: Der Lauf
folgt ihr selbst, Schritt für Schritt, und nur innerhalb desselben Auftritts.
Führt sie zu einem anderen Rechner, zählt die Seite als nicht geladen — eine
fremde Seite ist keine Auskunft dieser Quelle.

Und keine Antwort darf den Lauf aufhalten: Eine Seite, die größer ist als
`GROESSE_MAX` oder nach `DAUER_MAX` Sekunden noch tröpfelt, wird abgebrochen.
Die Wartezeit von `requests` gilt nur je Stück; ein Byte alle paar Sekunden
hielte die Leitung sonst bis zum Abbruch des ganzen Laufs.

Dazu eine **Frist** für den ganzen Lauf: Ist sie um, kommt nur noch, was im
Zwischenspeicher liegt. Was dann fehlt, ergänzt der letzte gute Stand der
Quelle (`werkzeug/schnappschuss.py`). Im November und Dezember 2026 brach
jeder vierte Lauf nach sechs Stunden ab, und mit ihm ging alles verloren, was er
bis dahin gesammelt hatte.

Und eine Prüfung, die eine Quelle mitgeben kann (`pruefen`): Kommt eine Seite
mit „200 OK", aber nicht ganz, wird sie wie nach einem Netzfehler noch zweimal
gefragt, nicht gespeichert und als „unvollständig" vermerkt. Am 14. Dezember
2026 fehlten im Lauf die 467 Festivals der Jahresseite 2027 von festival-alarm,
und der Bericht nannte keinen Fehler.

Was sich nicht geändert hat, wird nicht neu geholt — auf zwei Wegen:

* **Der Stand der Quelle.** Eine Sitemap nennt je Seite ihr `lastmod`, die
  Trefferliste von festivalfinder.eu Ort und nächsten Termin. Eine Quelle
  reicht das mit `staende_merken` weiter. Gleicht es dem Stand, der beim
  letzten Abruf galt, kommt die Seite ohne Anfrage aus dem Speicher, auch in
  einem frischen Lauf — höchstens vier bis sechs Wochen lang, dann wird sie
  doch neu gefragt.
* **Die bedingte Anfrage.** Gab der Server zur Seite ein `ETag` oder
  `Last-Modified` mit, fragt der Abrufer beim nächsten Mal mit
  `If-None-Match` bzw. `If-Modified-Since`. Ein „304" heißt unverändert und
  kommt ohne Inhalt.

Beides steht im Vermerk neben der gespeicherten Seite (`<sha1>.zettel.json`).
"""

import gzip
import hashlib
import io
import ipaddress
import json
import math
import os
import re
import sys
import threading
import time
import zlib
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

import requests

from ..pfade import CACHE, schreib_bytes, schreib_json
from .robots import Regeln

#: Ohne Browserkennung antworten mehrere Quellen mit 403. Entschieden im
#: Dezember 2026: Die Kennung bleibt, damit möglichst viele Quellen antworten.
#: In robots.txt schlägt der Lauf unter `ROBOTS_NAME` nach.
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "de-DE,de;q=0.9,en;q=0.8"}
#: Unter diesem Namen fragt der Lauf die robots.txt. Die Regeln für „*" gelten
#: ihm wie jedem anderen Abrufer; eine Gruppe für diesen Namen ginge vor.
ROBOTS_NAME = "FestivalFinder"

#: So oft wird eine Ablehnung hingenommen, dann bleibt der Rechner in Ruhe
SPERRE_AB = 5
#: So viele Seiten in Folge ohne Leitung, dann bleibt der Rechner in Ruhe
UNERREICHBAR_AB = 5
#: Weiter als so wächst der Abstand nach Bitten um Ruhe nicht
VERZOEGERUNG_MAX = 8.0
#: Eine längere Pause als diese legt der Lauf nicht ein. Verlangt ein Rechner
#: mehr („Retry-After: 3600"), wird er heute nicht mehr gefragt — nach zwei
#: Minuten wiederzukommen, hieße seine Bitte zu übergehen.
PAUSE_MAX = 120.0
#: So oft wird eine Bitte um Ruhe erfüllt, bevor die Seite liegen bleibt
GEDULD_429 = 4
#: Bleiben so viele Seiten in Folge auf diese Weise liegen, ist für heute Schluss
UEBERLASTET_AB = 5
#: Nach so vielen ruhigen Antworten in Folge wird der Abstand wieder kürzer …
RUHIG_NACH = 25
#: … und zwar um so viele Sekunden, bis hinunter zum festen Abstand
RUHIG_SCHRITT = 0.5
#: Mindestabstand in Sekunden zwischen zwei Anfragen an denselben Rechner:
#: höchstens eine je Sekunde. So steht es in den Anfragen an die Betreiber, und
#: so gilt es für jede neue Quelle, ohne dass jemand daran denken muss.
#: Kleine Verzeichnisse brauchen das: festivalplaner gehört einem kleinen
#: Verlag, festileaks einer Gemeinschaft von Freiwilligen, und
#: festivalfinder.eu bat am 21. Dezember 2026 bei vier Anfragen je Sekunde so
#: beharrlich um Ruhe, dass 40 Trefferlisten liegen blieben.
ABSTAND = 1.0
#: Ausnahmen, einzeln eingetragen. festivalticker sperrt bei zu dichter Folge
#: die Adresse, statt um Ruhe zu bitten; seit dem 24. Dezember 2026 fragt dort
#: kein Lauf mehr. Die übrigen antworten seit Monaten auf vier Anfragen je
#: Sekunde, ohne um Ruhe zu bitten; mit einer Sekunde Abstand passten ihre
#: 17.000 Seiten nicht in die Frist des Laufs.
ABSTAND_JE_HAUS = {"www.festivalticker.de": 3.0,
                   "www.festivalsunited.com": 0.25, "www.festival-alarm.com": 0.25,
                   "www.festivalhopper.de": 0.25, "wannafest.com": 0.25,
                   "www.festivalabroad.com": 0.25, "www.festivism.com": 0.25}
#: Sekunden bis zum Verbindungsaufbau: Wer in zehn Sekunden keine Verbindung
#: annimmt, nimmt sie auch in 45 nicht an.
WARTEN_VERBINDUNG = 10
#: Sekunden bis zur Antwort, wenn die Verbindung steht
WARTEN_ANTWORT = 45
#: Größer darf eine Seite nicht werden, entpackt und in Bytes. Die größte, die
#: bisher kam, hat gut vier Megabyte.
GROESSE_MAX = 20_000_000
#: Sekunden, bis eine Seite ganz da sein muss
DAUER_MAX = 120.0
#: Bytes, die auf einmal gelesen werden
STUECK = 65_536
#: So vielen Weiterleitungen folgt der Lauf je Seite
SPRUENGE_MAX = 5
#: So viele Tage bleibt eine Seite liegen, die niemand mehr liest. Zwei
#: ausgefallene Wochen kosten sie damit nicht; wer Quellen seltener als jede
#: Woche fragt, schlägt deren Takt auf (`aufraeumen`).
AUFHEBEN_TAGE = 15
#: Gleichzeitige Anfragen an denselben Rechner. Je Rechner statt über alle:
#: Früher teilten sich alle Quellen acht Leitungen, und ein Rechner, der nicht
#: antwortete, hielt vier davon fest.
JE_HAUS = 2
#: So viele Tage gilt eine Seite mindestens, die ihre Quelle als unverändert
#: ausweist, bevor sie doch neu gefragt wird …
VERTRAUEN_TAGE = 28
#: … und um bis zu so viele Tage länger, je Adresse fest verteilt
VERTRAUEN_STREUUNG = 14
#: Endung des Vermerks neben einer gespeicherten Seite
ZETTEL = ".zettel.json"

#: Platzhalter für „robots.txt nicht zu bekommen — nichts fragen"
NICHTS = object()


class Abgebrochen(Exception):
    """Eine Antwort, die der Lauf nicht zu Ende liest: zu groß oder zu langsam."""


def code_von(exc: Exception) -> int | None:
    """Der Statuscode hinter einem Fehler, falls es einen gibt."""
    return getattr(getattr(exc, "response", None), "status_code", None)


def haus(url: str) -> str:
    return urlparse(url).netloc


def gleicher_auftritt(a: str, b: str) -> bool:
    """Gehören beide Adressen zum selben Auftritt? „www." zählt nicht, und ein
    Unterrechner gehört dazu (`cdn.beispiel.de` zu `www.beispiel.de`)."""
    eins, zwei = ((urlparse(u).hostname or "").removeprefix("www.") for u in (a, b))
    return bool(eins and zwei) and (eins == zwei or eins.endswith("." + zwei)
                                    or zwei.endswith("." + eins))


def oeffentlich(rechner: str) -> bool:
    """Steht dieser Rechner im offenen Netz? Nicht: `localhost`, eine Adresse
    des eigenen Netzes oder die, unter der ein Mietrechner seine Zugangsdaten
    herausgibt (169.254.169.254)."""
    try:
        return ipaddress.ip_address(rechner).is_global
    except ValueError:
        return "." in rechner and not rechner.endswith((".local", ".internal", ".localhost"))


def als_text(inhalt: bytes) -> str:
    """Der Inhalt einer Antwort als Text.

    Fast jede Seite ist UTF-8. Erst wenn sie es nicht sein kann, wird die
    Schrift geraten. Ein paar kaputte Zeichen, etwa ein mitten im Umlaut
    abgeschnittener Text, machen aus einer UTF-8-Seite noch keine andere.
    """
    text = inhalt.decode("utf-8-sig", "replace")
    if (kaputt := text.count("\ufffd")):
        sonder = sum(1 for z in text if z > "\x7f")
        if kaputt * 5 > sonder:
            schrift = requests.models.chardet.detect(inhalt)["encoding"] or "utf-8"
            return str(inhalt, schrift, errors="replace")
    return text


def gewuenschte_pause(antwort) -> float:
    """„Retry-After" in Sekunden. Es kommt als Zahl oder als Zeitpunkt
    („Mon, 28 Dec 2026 04:00:00 GMT"); was sich nicht lesen lässt, zählt nicht."""
    wert = str((getattr(antwort, "headers", None) or {}).get("Retry-After") or "")
    try:
        sekunden = float(wert)
    except ValueError:
        try:
            zeitpunkt = parsedate_to_datetime(wert)
        except (TypeError, ValueError):
            return 0.0
        if zeitpunkt.tzinfo is None:
            zeitpunkt = zeitpunkt.replace(tzinfo=UTC)
        sekunden = (zeitpunkt - datetime.now(UTC)).total_seconds()
    return max(0.0, sekunden) if math.isfinite(sekunden) else 0.0


def vertrauen_tage(url: str) -> int:
    """So viele Tage gilt eine Seite höchstens, deren Quelle sie als
    unverändert ausweist: 28 bis 42, je Adresse fest.

    Ein `lastmod` übersieht, was eine Quelle am ganzen Auftritt ändert:
    wannafest stellte bis Dezember 2026 seine Seitentitel um, und auf sechs
    geprüften Seiten blieb das `lastmod` dabei, wie es war. Deshalb kommt jede
    Seite irgendwann doch neu. Mit einer Frist für alle liefe dagegen alles,
    was ein Lauf geholt hat, in derselben Woche ab und käme gemeinsam wieder.
    """
    streuung = int(hashlib.sha1(url.encode()).hexdigest()[:8], 16) % (VERTRAUEN_STREUUNG + 1)
    return VERTRAUEN_TAGE + streuung


def merkmale(antwort) -> dict[str, str]:
    """Woran der Server beim nächsten Mal erkennt, ob sich die Seite geändert hat."""
    kopf = getattr(antwort, "headers", None) or {}
    return {schluessel: wert for schluessel, wert in (
        ("etag", kopf.get("ETag")), ("geaendert", kopf.get("Last-Modified"))) if wert}


class Sitzung(requests.Session):
    """Eine Sitzung, die eine Weiterleitung liegen lässt, wenn sie nicht folgen soll.

    `requests` liest auch mit `allow_redirects=False` schon einmal ihren ganzen
    Inhalt, um das nächste Ziel zu nennen — ohne Grenze für Größe und Dauer.
    """

    def resolve_redirects(self, *args, yield_requests=False, **kwargs):
        return iter(()) if yield_requests else super().resolve_redirects(*args, **kwargs)


class Abrufer:
    """Holt Seiten und merkt sich, was dabei schiefging."""

    def __init__(self, *, cache: Path = CACHE, max_age_h: float = 24.0,
                 frisch: bool = False, offline: bool = False,
                 frist_min: float = 0, robots: bool = True, je_haus: int = JE_HAUS):
        self.cache = cache
        self.max_age_h = max_age_h
        self.frisch = frisch
        self.offline = offline
        #: Ob robots.txt gefragt wird. Nur Tests schalten das ab, die Abstand
        #: und Absagen prüfen und dafür jede Anfrage einzeln vorgeben.
        self.robots = robots
        self.je_haus = je_haus
        #: Zeitpunkt (time.monotonic), ab dem nichts mehr gefragt wird
        self._frist = time.monotonic() + frist_min * 60 if frist_min else None
        self._frist_gemeldet = False
        self._lokal = threading.local()
        self._takt = threading.Lock()

        #: Adressen, die nicht ladbar waren, mit Fehlerart
        self.fehlgeschlagen: list[str] = []
        #: Hinweise für den Bericht, etwa auf eine Listenseite ohne Inhalt
        self.meldungen: list[str] = []
        #: Adressen, die es nicht mehr gibt (404, 410, für immer zur Startseite)
        self.verschwunden: set[str] = set()
        #: Adresse → wohin ihre Weiterleitung führte
        self.umgezogen: dict[str, str] = {}
        #: Rechner → Absagen (403)
        self.abgewiesen: dict[str, int] = {}
        #: Rechner → Seiten, die dieser Lauf wirklich über das Netz bekam
        #: (auch als „304 unverändert")
        self.geholt: dict[str, int] = {}
        #: Rechner → Seiten, die ohne Anfrage aus dem Speicher kamen, weil ihre
        #: Quelle sie als unverändert auswies
        self.bestaetigt: dict[str, int] = {}
        #: Rechner → Seiten, die der Server als unverändert meldete (304)
        self.unveraendert: dict[str, int] = {}
        #: Adresse → Stand, wie ihn die Quelle ausweist (`staende_merken`)
        self.staende: dict[str, str] = {}
        #: Rechner → Seiten, die robots.txt verbot oder nicht zu fragen erlaubte
        self.verboten: dict[str, int] = {}
        #: Grund → Seiten, die gar nicht erst gefragt wurden (Absage, Frist …)
        self.ausgelassen: dict[str, int] = {}
        #: Rechner → Abstand nach Bitten um Ruhe, in Sekunden
        self.verzoegerung: dict[str, float] = {}
        #: Rechner → Abstand, den robots.txt verlangt (Crawl-delay)
        self.robots_abstand: dict[str, float] = {}
        #: Rechner → frühester Zeitpunkt (time.monotonic) der nächsten Anfrage
        self._naechste: dict[str, float] = {}
        #: Rechner → wann zuletzt nach einem 429 der Abstand wuchs
        self._gebremst: dict[str, float] = {}
        #: Rechner → ruhige Antworten seit der letzten Bitte um Ruhe
        self._ruhig: dict[str, int] = {}
        #: Rechner → Seiten in Folge ohne Leitung
        self._ohne_leitung: dict[str, int] = {}
        #: Rechner → Seiten in Folge, die trotz aller Geduld liegen blieben (429)
        self._ueberlastet: dict[str, int] = {}
        #: Rechner → Leitungen, die gerade belegt werden dürfen
        self._leitungen: dict[str, threading.Semaphore] = {}
        #: Rechner → gelesene robots.txt (None: keine da, NICHTS: nicht zu bekommen)
        self._regeln: dict[str, object] = {}
        self._regel_sperren: dict[str, threading.Lock] = {}
        #: Rechner, deren Bitte um Ruhe schon im Bericht steht
        self._gebeten_gemeldet: set[str] = set()

    def session(self) -> requests.Session:
        """Je Arbeitsfaden eine Verbindung, damit sie offen bleiben kann."""
        if (s := getattr(self._lokal, "s", None)) is None:
            s = self._lokal.s = Sitzung()
            s.headers.update(HEADERS)
        return s

    # ---------------- Speicher ----------------

    def _datei(self, url: str) -> Path:
        return self.cache / (hashlib.sha1(url.encode()).hexdigest() + ".html.gz")

    def _zettel(self, url: str) -> Path:
        """Der Vermerk neben der Seite: Stand der Quelle und Merkmale des Servers."""
        return self.cache / (hashlib.sha1(url.encode()).hexdigest() + ZETTEL)

    def _lies(self, pfad: Path) -> str | None:
        try:
            return gzip.decompress(pfad.read_bytes()).decode("utf-8", "replace") or None
        except (OSError, EOFError, zlib.error):
            return None

    def _gut(self, pfad: Path, pruefen: Callable[[str], bool] | None) -> str | None:
        """Die gespeicherte Seite, wenn es sie gibt und sie ganz ist."""
        text = self._lies(pfad)
        return text if text is not None and (pruefen is None or pruefen(text)) else None

    def _vermerk(self, url: str) -> dict[str, str]:
        """Der Vermerk zur Seite; leer, wenn es keinen gibt oder er nicht lesbar ist."""
        try:
            vermerk = json.loads(self._zettel(url).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return vermerk if isinstance(vermerk, dict) else {}

    def _vermerken(self, url: str, merkmale_: dict[str, str]) -> None:
        """Festhalten, woran der nächste Lauf erkennt, ob sich die Seite
        geändert hat. Gibt es nichts festzuhalten, verschwindet ein alter
        Vermerk — er gälte sonst für eine Seite, zu der er nicht mehr passt."""
        vermerk = dict(merkmale_)
        if (stand := self.staende.get(url)):
            vermerk["stand"] = stand
        if (ziel := self.umgezogen.get(url)):
            vermerk["ziel"] = ziel
        if vermerk:
            schreib_json(self._zettel(url), vermerk, kompakt=True)
        else:
            self._zettel(url).unlink(missing_ok=True)

    def nicht_vertrauen(self, urls) -> None:
        """Den Vermerk dieser Seiten löschen: Sie kamen, gaben aber nichts her.

        Eine Wartungsseite mit „200 OK" läge sonst wochenlang im Speicher und
        käme von dort, solange die Sitemap das Festival als unverändert führt.
        Ohne Vermerk holt der nächste Lauf sie wirklich neu.
        """
        for url in urls:
            self._zettel(url).unlink(missing_ok=True)

    def staende_merken(self, staende: dict[str, str]) -> None:
        """Den Stand von Seiten, wie ihre Quelle ihn ausweist: das `lastmod`
        einer Sitemap, ein Eintrag der Trefferliste. Was leer ist, zählt nicht."""
        with self._takt:
            self.staende.update((url, stand) for url, stand in staende.items() if stand)

    def _laut_quelle_unveraendert(self, url: str, pfad: Path,
                                  vermerk: dict[str, str]) -> bool:
        """Weist die Quelle die Seite als unverändert aus, seit sie zuletzt kam?

        Ihr Stand muss dem gleichen, der beim letzten Abruf galt, und die
        gespeicherte Seite darf nicht älter sein als `vertrauen_tage`. Was der
        Betreiber heute per robots.txt verbietet, kommt auch nicht aus dem
        Speicher.
        """
        stand = self.staende.get(url)
        if not stand or vermerk.get("stand") != stand:
            return False
        try:
            alter_s = time.time() - pfad.stat().st_mtime
        except OSError:
            return False
        return alter_s < vertrauen_tage(url) * 86400 and not self.verbietet(url)

    def _mitzaehlen(self, zaehler: dict[str, int], url: str) -> None:
        with self._takt:
            zaehler[haus(url)] = zaehler.get(haus(url), 0) + 1

    @staticmethod
    def _anfassen(pfad: Path) -> None:
        """Den Zeitstempel einer Datei auf jetzt setzen. Fehlt sie inzwischen,
        ist das kein Grund, die Seite nicht zu liefern."""
        try:
            os.utime(pfad)
        except OSError:
            pass

    def _schreib(self, url: str, text: str) -> None:
        """Die Seite ablegen, gepackt. Im Kopf der Datei steht, von welchem
        Rechner sie kommt — der Dateiname verrät es nicht, und verlangt ein
        Betreiber die Löschung, muss alles von ihm zu finden sein."""
        puffer = io.BytesIO()
        # mtime 0: sonst unterschiede sich die gepackte Datei bei jedem Lauf
        with gzip.GzipFile(filename=haus(url), mode="wb", compresslevel=6,
                           fileobj=puffer, mtime=0) as gepackt:
            gepackt.write(text.encode("utf-8"))
        schreib_bytes(self._datei(url), puffer.getvalue())

    def _frisch_genug(self, pfad: Path) -> bool:
        if self.offline:
            return True
        if self.frisch:
            return False
        try:
            alter_h = (time.time() - pfad.stat().st_mtime) / 3600
        except OSError:
            return False
        return self.max_age_h <= 0 or alter_h < self.max_age_h

    # ---------------- Rücksicht ----------------

    def weist_ab(self, url: str) -> bool:
        """Hat dieser Rechner den Lauf schon oft genug abgewiesen?"""
        return self.abgewiesen.get(haus(url), 0) >= SPERRE_AB

    def unerreichbar(self, url: str) -> bool:
        """Kam zu diesem Rechner zu oft in Folge keine Leitung zustande?"""
        return self._ohne_leitung.get(haus(url), 0) >= UNERREICHBAR_AB

    def frist_um(self) -> bool:
        """Ist die Frist des Laufs abgelaufen? Gemeldet wird das einmal."""
        if self._frist is None or time.monotonic() < self._frist:
            return False
        with self._takt:
            melden, self._frist_gemeldet = not self._frist_gemeldet, True
        if melden:
            self.melde("Frist abgelaufen - ab jetzt nur noch, was im "
                       "Zwischenspeicher liegt")
        return True

    def will_ruhe(self, url: str) -> bool:
        """Hat dieser Rechner so beharrlich um Ruhe gebeten, dass der Lauf ihn
        für heute in Ruhe lässt?"""
        return self._ueberlastet.get(haus(url), 0) >= UEBERLASTET_AB

    def _gesperrt(self, url: str) -> str:
        """Warum dorthin in diesem Lauf nicht mehr gefragt wird; leer, wenn doch."""
        if self.weist_ab(url):
            return "abgewiesen"
        if self.will_ruhe(url):
            return "bittet um Ruhe"
        if self.unerreichbar(url):
            return "nicht erreichbar"
        if self.frist_um():
            return "Frist abgelaufen"
        return ""

    def hat_geholt(self, urls) -> bool:
        """Kam für diese Adressen in diesem Lauf wirklich etwas über das Netz?

        Ein Lauf aus dem Zwischenspeicher sieht von außen aus wie ein frischer.
        Wer daraus einen „Stand von heute" macht, datiert alte Daten neu.
        """
        return any(self.geholt.get(haus(u)) for u in set(urls))

    def abstand(self, url: str) -> float:
        """So viele Sekunden liegen mindestens zwischen zwei Anfragen dorthin."""
        h = haus(url)
        return max(ABSTAND_JE_HAUS.get(h, ABSTAND), self.robots_abstand.get(h, 0.0),
                   self.verzoegerung.get(h, 0.0))

    def _anstellen(self, url: str) -> None:
        """Warten, bis dieser Rechner wieder gefragt werden darf.

        Jeder Faden reserviert sich den nächsten freien Zeitpunkt: Vier Fäden
        bei einem Rechner werden so nicht viermal so schnell wie erlaubt.
        """
        h = haus(url)
        with self._takt:
            jetzt = time.monotonic()
            dran = max(jetzt, self._naechste.get(h, 0.0))
            self._naechste[h] = dran + self.abstand(url)
        if dran > jetzt:
            time.sleep(dran - jetzt)

    def _leitung(self, url: str) -> threading.Semaphore:
        """Die Leitungen zu diesem Rechner; belegt wird nur für die Anfrage selbst."""
        h = haus(url)
        with self._takt:
            if (s := self._leitungen.get(h)) is None:
                s = self._leitungen[h] = threading.Semaphore(self.je_haus)
        return s

    def langsamer_werden(self, url: str, antwort=None,
                         gefragt_um: float | None = None) -> float:
        """Nach einem „zu viele Anfragen": eine Pause, dann mehr Abstand.

        Ein „Retry-After" gilt einmal, für den ganzen Rechner. Als Takt für den
        Rest des Laufs genommen, kamen bei jambase 2.160 Seiten im Abstand von
        sechs Sekunden — 3,6 Stunden, obwohl jambase in 0,6 Sekunden antwortet.

        Der Abstand wächst um eine Sekunde, gezählt vom Abstand, der gerade
        gilt, und nur einmal je Schub: Vier zugleich abgewiesene Fäden haben
        eine Bitte gehört. Erst eine Anfrage, die nach der letzten Bremsung
        losging (`gefragt_um`), zählt als neue.

        Verlangt der Rechner mehr als `PAUSE_MAX`, fragt der Lauf dort heute
        nichts mehr.
        """
        h = haus(url)
        gewuenscht = gewuenschte_pause(antwort)
        if gewuenscht > PAUSE_MAX:
            with self._takt:
                melden = self._ueberlastet.get(h, 0) < UEBERLASTET_AB
                self._ueberlastet[h] = UEBERLASTET_AB
            if melden:
                self.melde(f"{h} bittet um {gewuenscht / 60:.0f} Minuten Ruhe (429) - "
                           f"keine weiteren Anfragen dorthin")
            return gewuenscht
        with self._takt:
            jetzt = time.monotonic()
            if gefragt_um is None or gefragt_um >= self._gebremst.get(h, float("-inf")):
                self.verzoegerung[h] = min(VERZOEGERUNG_MAX, self.abstand(url) + 1.0)
                self._gebremst[h] = jetzt
            self._ruhig[h] = 0
            pause = min(PAUSE_MAX, max(gewuenscht, self.abstand(url)))
            self._naechste[h] = max(self._naechste.get(h, 0.0), jetzt + pause)
            melden = h not in self._gebeten_gemeldet
            self._gebeten_gemeldet.add(h)
        if melden:
            self.melde(f"{h} bittet um Ruhe (429) - ab jetzt "
                       f"{self.verzoegerung[h]:g}s zwischen den Anfragen")
        return pause

    def ruhiger_werden(self, url: str) -> None:
        """Nach einer Reihe ruhiger Antworten wird der Abstand wieder kürzer.

        Eine Bitte um Ruhe beschreibt einen Augenblick, keinen Dauerzustand.
        Galt sie für den Rest des Laufs, stand jambase nach drei Schüben bei
        acht Sekunden je Seite. Jetzt geht es nach `RUHIG_NACH` ruhigen
        Antworten um eine halbe Sekunde zurück; kommt die nächste Bitte, wächst
        der Abstand wieder. Bittet der Rechner nie mehr, ist er bald wieder
        beim festen Abstand.
        """
        h = haus(url)
        with self._takt:
            if h not in self.verzoegerung:
                return
            self._ruhig[h] = ruhig = self._ruhig.get(h, 0) + 1
            if ruhig < RUHIG_NACH:
                return
            self._ruhig[h] = 0
            kuerzer = self.verzoegerung[h] - RUHIG_SCHRITT
            if kuerzer <= ABSTAND_JE_HAUS.get(h, ABSTAND):
                del self.verzoegerung[h]
            else:
                self.verzoegerung[h] = kuerzer

    def abweisung_vermerken(self, url: str, code: int | None) -> bool:
        """Eine Ablehnung zählen; True, sobald der Rechner als abweisend gilt."""
        if code != 403:
            return False
        h = haus(url)
        with self._takt:
            self.abgewiesen[h] = absagen = self.abgewiesen.get(h, 0) + 1
        if absagen == SPERRE_AB:
            self.melde(f"{h} weist den Lauf ab (403) - keine weiteren Anfragen dorthin")
        return absagen >= SPERRE_AB

    def _liegen_geblieben(self, url: str) -> None:
        """Eine Seite kam trotz aller Geduld nicht (429)."""
        h = haus(url)
        with self._takt:
            self._ueberlastet[h] = folge = self._ueberlastet.get(h, 0) + 1
        if folge == UEBERLASTET_AB:
            self.melde(f"{h} bittet weiter um Ruhe ({folge} Seiten in Folge blieben "
                       f"liegen) - keine weiteren Anfragen dorthin")

    def _geantwortet(self, url: str) -> None:
        """Eine brauchbare Antwort: Die Folge liegen gebliebener Seiten ist zu Ende."""
        h = haus(url)
        with self._takt:
            if self._ueberlastet.get(h, 0) < UEBERLASTET_AB:
                self._ueberlastet.pop(h, None)

    def _ohne_leitung_vermerken(self, url: str) -> None:
        h = haus(url)
        with self._takt:
            self._ohne_leitung[h] = folge = self._ohne_leitung.get(h, 0) + 1
        if folge == UNERREICHBAR_AB:
            self.melde(f"{h} ist nicht erreichbar ({folge} Seiten in Folge ohne "
                       f"brauchbare Antwort) - keine weiteren Anfragen dorthin")

    def _leitung_steht(self, url: str) -> None:
        """Eine Antwort kam an: Die Folge ohne Leitung ist unterbrochen."""
        h = haus(url)
        with self._takt:
            if self._ohne_leitung.get(h, 0) < UNERREICHBAR_AB:
                self._ohne_leitung.pop(h, None)

    def _auslassen(self, grund: str) -> None:
        with self._takt:
            self.ausgelassen[grund] = self.ausgelassen.get(grund, 0) + 1

    def melde(self, text: str) -> None:
        """Hinweis in den Bericht und auf die Fehlerausgabe — in einem Stück,
        damit kein anderer Faden dazwischenschreibt. Von einem Rechner, der
        den Lauf abweist, genügt die eine Meldung über die Abweisung."""
        adresse = re.search(r"https?://\S+", text)
        if adresse and self.weist_ab(adresse.group()):
            return
        self.meldungen.append(text)
        sys.stderr.write(f"  ! {text}\n")
        sys.stderr.flush()

    # ---------------- robots.txt ----------------

    def erlaubt(self, url: str) -> bool:
        """Darf diese Adresse gefragt werden? Entscheidet die robots.txt.

        Ohne lesbare robots.txt wegen eines Server- oder Leitungsfehlers gilt
        nach RFC 9309: nichts fragen. Gibt es keine (4xx), ist alles erlaubt.
        """
        if not self.robots:
            return True
        regeln = self._regeln_fuer(url)
        if regeln is None:
            return True
        ok = regeln is not NICHTS and regeln.erlaubt(url)
        if not ok:
            h = haus(url)
            with self._takt:
                self.verboten[h] = n = self.verboten.get(h, 0) + 1
            if n == 1 and regeln is not NICHTS:
                self.melde(f"{h}: robots.txt verbietet {urlparse(url).path or '/'} "
                           f"- solche Seiten fragt der Lauf nicht")
        return ok

    def verbietet(self, url: str) -> bool:
        """Verbietet eine gelesene robots.txt diese Adresse ausdrücklich?

        Für den Stand früherer Läufe: Was der Betreiber heute verbietet, zeigt
        die Seite auch nicht aus dem Gedächtnis. Eine robots.txt, die nur nicht
        zu bekommen war, verbietet dagegen nichts — sie hindert am Fragen, nicht
        am Zeigen dessen, was früher erlaubt war.
        """
        if not self.robots or self.offline:
            return False
        regeln = self._regeln_fuer(url)
        return regeln is not None and regeln is not NICHTS and not regeln.erlaubt(url)

    def _regeln_fuer(self, url: str):
        h = haus(url)
        if h in self._regeln:
            return self._regeln[h]
        with self._takt:
            sperre = self._regel_sperren.setdefault(h, threading.Lock())
        with sperre:
            if h in self._regeln:
                return self._regeln[h]
            adresse = f"{urlparse(url).scheme or 'https'}://{h}/robots.txt"
            if self._gesperrt(adresse):
                # Abgewiesen, unerreichbar oder Frist um: Fragen ginge ohnehin
                # nicht, und der Grund steht schon im Bericht
                self._regeln[h] = NICHTS
                return NICHTS
            status, text = self._robots_abrufen(adresse)
            if status is not None and 200 <= status < 300:
                regeln = Regeln(text, ROBOTS_NAME)
                if regeln.abstand > 0:
                    self.robots_abstand[h] = regeln.abstand
                    self.melde(f"{h}: robots.txt verlangt {regeln.abstand:g}s "
                               f"zwischen den Anfragen")
            elif status is not None and 400 <= status < 500 and status != 429:
                regeln = None
            else:
                regeln = NICHTS
                self.melde(f"{h}: robots.txt nicht zu bekommen - nach RFC 9309 "
                           f"fragt der Lauf dort nichts")
            self._regeln[h] = regeln
            return regeln

    def _robots_abrufen(self, adresse: str) -> tuple[int | None, str]:
        """Die robots.txt holen: Status und Text, ohne Zwischenspeicher."""
        if self.offline:
            return None, ""
        status, text, _art, _merkmale = self._holen(adresse, ueberall=True)
        return status, text

    # ---------------- Abruf ----------------

    def _inhalt(self, antwort) -> bytes:
        """Eine Antwort Stück für Stück lesen, mit Grenzen für Größe und Dauer."""
        beginn = time.monotonic()
        stuecke: list[bytes] = []
        groesse = 0
        while (stueck := antwort.raw.read1(STUECK, decode_content=True)):
            stuecke.append(stueck)
            groesse += len(stueck)
            if groesse > GROESSE_MAX:
                raise Abgebrochen("zu groß")
            if time.monotonic() - beginn > DAUER_MAX or self.frist_um():
                raise Abgebrochen("zu langsam")
        return b"".join(stuecke)

    def _weiter(self, start: str, von: str, antwort, spruenge: int,
                ueberall: bool) -> tuple[str, int | None, str]:
        """Wohin eine Weiterleitung führt und ob der Lauf ihr folgt.

        Zurück kommt das Ziel — oder, wenn er nicht folgt, ein leeres Ziel mit
        Status und Fehlerart. `ueberall` erlaubt den Wechsel zu einem anderen
        Rechner; RFC 9309 verlangt das für die robots.txt.

        Führt der Weg für immer auf die Startseite, gibt es die Seite nicht
        mehr. Vorübergehend dorthin heißt dagegen, dass gerade etwas nicht
        stimmt; gelöscht wird deshalb nichts.
        """
        ort = str(antwort.headers.get("Location") or "")
        ort = ort.encode("latin-1", "ignore").decode("utf-8", "replace")
        ziel = urldefrag(urljoin(von, ort)).url
        teile = urlparse(ziel)
        if not ort or teile.scheme not in ("http", "https") or not teile.hostname:
            return "", None, "Weiterleitung ohne Ziel"
        if spruenge >= SPRUENGE_MAX:
            return "", None, "zu viele Weiterleitungen"
        if not gleicher_auftritt(start, ziel) and not (ueberall and oeffentlich(teile.hostname)):
            return "", None, f"leitet um nach {teile.netloc[:60]}"
        if (not ueberall and teile.path in ("", "/") and not teile.query
                and urlparse(start).path not in ("", "/")):
            if antwort.status_code in (301, 308):
                return "", 410, ""
            return "", None, "leitet auf die Startseite um"
        if not ueberall and not self.erlaubt(ziel):
            return "", None, ""
        return ziel, None, ""

    def _holen(self, url: str, retries: int = 3,
               pruefen: Callable[[str], bool] | None = None,
               kopf: dict[str, str] | None = None, ueberall: bool = False
               ) -> tuple[int | None, str, str, dict[str, str]]:
        """Eine Anfrage mit allen Rücksichten.

        Zurück kommen der Status (None ohne brauchbare Antwort), der Text, die
        Fehlerart für den Bericht — leer, wenn es geklappt hat oder gar nicht
        erst gefragt wurde — und die `merkmale` der Antwort. Eine Seite, die
        `pruefen` nicht besteht, gilt als nicht angekommen. `kopf` geht mit
        der Anfrage hinaus, etwa für eine bedingte Anfrage; deren „304" kommt
        ohne Text zurück. Weiterleitungen folgt die Schleife selbst, mit
        denselben Rücksichten wie bei der ersten Adresse (`_weiter`).
        """
        versuch = gebeten = spruenge = 0
        ziel = url
        while True:
            if (grund := self._gesperrt(ziel)):
                self._auslassen(grund)
                return None, "", "", {}
            r = None
            try:
                # Erst die Leitung, dann der Zeitpunkt. Andersherum wartete ein
                # Faden mit längst fälligem Zeitpunkt auf eine Leitung, und
                # wurden zwei zugleich frei, fragten zwei Fäden im selben
                # Augenblick.
                with self._leitung(ziel):
                    self._anstellen(ziel)
                    # Beim Warten kann die Frist ablaufen oder ein anderer
                    # Faden den Rechner als abweisend erkannt haben
                    if (grund := self._gesperrt(ziel)):
                        self._auslassen(grund)
                        return None, "", "", {}
                    gefragt_um = time.monotonic()
                    r = self.session().get(
                        ziel, timeout=(WARTEN_VERBINDUNG, WARTEN_ANTWORT), headers=kopf,
                        stream=True, allow_redirects=False)
                    inhalt = self._inhalt(r) if 200 <= r.status_code < 300 else b""
                if r.status_code < 500:
                    self._leitung_steht(ziel)
                if r.status_code == 429:
                    gebeten += 1
                    # Gewartet wird beim nächsten Anstellen — für alle Fäden
                    self.langsamer_werden(ziel, r, gefragt_um)
                    if gebeten <= GEDULD_429:
                        continue
                    self._liegen_geblieben(ziel)
                    return 429, "", "HTTPError 429", {}
                if r.status_code < 500 and r.status_code != 403:
                    self._geantwortet(ziel)
                if r.status_code in (301, 302, 303, 307, 308):
                    naechstes, code, art = self._weiter(url, ziel, r, spruenge, ueberall)
                    if not naechstes:
                        return code, "", art, {}
                    ziel, spruenge = naechstes, spruenge + 1
                    continue
                if r.status_code in (404, 410):
                    return r.status_code, "", "", {}
                # Wer nur sein Cookie setzt und auf dieselbe Adresse zurückschickt,
                # ist nicht umgezogen
                if spruenge and ziel != url:
                    with self._takt:
                        self.umgezogen[url] = ziel
                if r.status_code == 304:
                    self.ruhiger_werden(ziel)
                    return 304, "", "", merkmale(r)
                r.raise_for_status()
                if not 200 <= r.status_code < 300:
                    return r.status_code, "", f"Status {r.status_code}", {}
                text = als_text(inhalt)
                if pruefen is not None and not pruefen(text):
                    # Die Leitung steht, nur die Seite ist nicht ganz. Das
                    # zählt nicht als Störung des Rechners.
                    versuch += 1
                    if versuch >= retries:
                        return None, "", "unvollständig", {}
                    time.sleep(2.0 * versuch)
                    continue
                self.ruhiger_werden(ziel)
                return r.status_code, text, "", merkmale(r)
            except Abgebrochen as exc:
                # Wer zwei Minuten lang tröpfelt, tut es gleich noch einmal
                if self.frist_um():
                    self._auslassen("Frist abgelaufen")
                    return None, "", "", {}
                self._ohne_leitung_vermerken(ziel)
                return None, "", str(exc), {}
            except Exception as exc:
                # 403 ist zu achten, 503 abzuwarten — gegen ein 403 hilft auch
                # kein zweiter Anlauf.
                code = code_von(exc)
                versuch += 1
                if versuch >= retries or code == 403:
                    self.abweisung_vermerken(ziel, code)
                    if code is None or code >= 500:
                        self._ohne_leitung_vermerken(ziel)
                    return code, "", exc.__class__.__name__ + (f" {code}" if code else ""), {}
                time.sleep(2.0 * versuch)
            finally:
                if r is not None:
                    r.close()

    def fetch(self, url: str, retries: int = 3,
              pruefen: Callable[[str], bool] | None = None) -> str | None:
        """GET mit Plattencache; None, wenn die Seite nicht ladbar ist.

        `pruefen` sagt, ob eine Seite ganz angekommen ist. Eine, die es nicht
        ist, wird weder genommen noch gespeichert, auch aus dem Speicher nicht:
        Dort kann eine liegen, die vor der Prüfung kam.

        Eine gespeicherte Seite kommt auch in einem frischen Lauf ohne Anfrage,
        wenn ihre Quelle sie als unverändert ausweist, und nach einer
        bedingten Anfrage, wenn der Server sie als unverändert meldet (304).
        """
        pfad = self._datei(url)
        if self._frisch_genug(pfad) and (gespeichert := self._gut(pfad, pruefen)) is not None:
            return gespeichert
        # Gespeicherte Seiten kommen weiter aus dem Cache; neu gefragt wird nur,
        # wo der Lauf nicht abgewiesen wird und die robots.txt es erlaubt — und
        # offline nirgends.
        if self.offline:
            return None
        vermerk = self._vermerk(url)
        gespeichert = self._gut(pfad, pruefen) if vermerk else None
        if gespeichert is not None and self._laut_quelle_unveraendert(url, pfad, vermerk):
            # Der Vermerk wird angefasst, die Seite nicht: Ihr Alter zählt bis
            # zum nächsten echten Abruf, und das Aufräumen sieht am Vermerk,
            # dass sie noch in Gebrauch ist.
            self._anfassen(self._zettel(url))
            self._mitzaehlen(self.bestaetigt, url)
            if vermerk.get("ziel"):
                self.umgezogen[url] = vermerk["ziel"]
            return gespeichert
        if (grund := self._gesperrt(url)):
            self._auslassen(grund)
            return None
        if not self.erlaubt(url):
            return None

        bedingt = {}
        if gespeichert is not None and vermerk.get("etag"):
            bedingt["If-None-Match"] = vermerk["etag"]
        if gespeichert is not None and vermerk.get("geaendert"):
            bedingt["If-Modified-Since"] = vermerk["geaendert"]
        status, text, art, neue_merkmale = self._holen(url, retries, pruefen, bedingt or None)
        if status == 304 and gespeichert is not None:
            # Unverändert: Die gespeicherte Seite gilt jetzt als heute geholt
            self._anfassen(pfad)
            alte_merkmale = {k: v for k, v in vermerk.items() if k in ("etag", "geaendert")}
            self._vermerken(url, {**alte_merkmale, **neue_merkmale})
            self._mitzaehlen(self.unveraendert, url)
            self._mitzaehlen(self.geholt, url)
            return gespeichert
        if status == 304:
            art = "304 ohne gespeicherte Seite"
        if status is not None and 200 <= status < 300:
            self._schreib(url, text)
            self._vermerken(url, neue_merkmale)
            self._mitzaehlen(self.geholt, url)
            return text
        if status in (404, 410):
            with self._takt:
                self.verschwunden.add(url)
            self.vergessen([url])
        elif art:
            with self._takt:
                self.fehlgeschlagen.append(f"{url} ({art})")
        return None

    def endziel(self, link: str, eigene_domain: str) -> str:
        """Wohin führt eine Weiterleitung? Leer, wenn sie im Haus bleibt.

        festivalticker verlinkt jede offizielle Seite über eine eigene
        Weiterleitung. Das Ziel ändert sich so gut wie nie, deshalb wird es
        gemerkt; die Abfrage steht beim Abstand an wie jede Seite, und was die
        robots.txt verbietet, wird auch hier nicht gefragt.
        """
        merker = self.cache / (hashlib.sha1(("HEAD " + link).encode()).hexdigest() + ".txt")
        if (self.offline or not self.frisch) and merker.exists():
            return merker.read_text(encoding="utf-8")
        if self.offline or self._gesperrt(link) or not self.erlaubt(link):
            return ""
        try:
            with self._leitung(link):
                self._anstellen(link)
                r = self.session().head(link, allow_redirects=True,
                                        timeout=(WARTEN_VERBINDUNG, 20))
            ziel = r.url if eigene_domain not in r.url else ""
        except Exception:
            return ""                     # Fehlschläge nicht festschreiben
        merker.write_text(ziel, encoding="utf-8")
        return ziel

    def datei_holen(self, url: str, ziel: Path, was: str = "") -> bytes:
        """Große Datei einmal herunterladen und auf Platte behalten.

        Erst daneben, dann an den Platz: Ein Abbruch ließe sonst ein halbes ZIP
        zurück, das beim nächsten Lauf als fertig gälte.

        robots.txt fragt diese Stelle nicht. Sie holt Datendateien, die ihr
        Anbieter zum Herunterladen bereitstellt (GeoNames, Natural Earth), und
        deren robots.txt hält Suchmaschinen fern, nicht Leser der Downloads.
        """
        if ziel.exists() and ziel.stat().st_size > 0:
            return ziel.read_bytes()
        if self.offline:
            raise FileNotFoundError(f"{ziel.name} fehlt, und offline wird nichts geladen")
        print(f"  lade {was or ziel.name} …", flush=True)
        r = requests.get(url, headers=HEADERS, timeout=300)
        r.raise_for_status()
        ziel.parent.mkdir(parents=True, exist_ok=True)
        schreib_bytes(ziel, r.content)
        return r.content

    def vergessen(self, urls) -> int:
        """Gespeicherte Seiten samt Vermerk löschen; gibt zurück, wie viele es gab.

        Für die Seiten einer Quelle, die ruht oder entfernt ist: Ihre Daten
        sollen gehen, nicht erst, wenn die Frist von `aufraeumen` sie erreicht.
        """
        weg = 0
        for url in urls:
            seite, zettel = self._datei(url), self._zettel(url)
            weg += seite.exists()
            seite.unlink(missing_ok=True)
            zettel.unlink(missing_ok=True)
        return weg

    @staticmethod
    def _herkunft(pfad: Path) -> str:
        """Von welchem Rechner eine gespeicherte Seite stammt; leer, wenn es
        nicht dabeisteht (vor dem 28. Dezember 2026 geschrieben)."""
        try:
            with open(pfad, "rb") as datei:
                kopf = datei.read(300)
        except OSError:
            return ""
        # RFC 1952: Byte 3 nennt die Felder; der Name folgt nach zehn Bytes
        if kopf[:2] != b"\x1f\x8b" or len(kopf) < 11 or kopf[3] != 8:
            return ""
        return kopf[10:].split(b"\0", 1)[0].decode("latin-1")

    def haus_vergessen(self, haeuser: set[str]) -> int:
        """Alles löschen, was von diesen Rechnern gespeichert ist: Festivals,
        Übersichten, Sitemaps. Gibt zurück, wie viele Seiten es waren.

        `vergessen` braucht die Adressen, und die kennt der Bestand nur von
        Festivals. festileaks besteht aber nur aus Listenseiten.
        """
        weg, haeuser = 0, haeuser - {""}
        for datei in self.cache.glob("*.html.gz") if haeuser else ():
            if self._herkunft(datei) in haeuser:
                datei.unlink()
                datei.with_name(datei.name.split(".")[0] + ZETTEL).unlink(missing_ok=True)
                weg += 1
        return weg

    def aufraeumen(self, seit: float) -> tuple[int, float]:
        """Cachedateien löschen, die seit „seit" niemand angefasst hat.

        Nach einem frischen Lauf ist jede noch verlinkte Seite gerade neu
        geschrieben oder bestätigt; was älter als die Frist ist, gehört zu
        Festivals, die es in den Quellen nicht mehr gibt. Eine Seite, die heute
        nicht antwortet, behält ihren Stand, solange die Frist reicht. Sie muss
        deshalb länger sein als der Abstand zwischen zwei Läufen: Mit genau
        einer Woche war jede Seite nach dem ersten Ausfall ihrer Quelle fort.

        Eine Seite, die ihre Quelle als unverändert auswies, kam vielleicht vor
        Wochen und ist trotzdem in Gebrauch. Das zeigt ihr Vermerk, den jede
        Bestätigung anfasst. Ein Vermerk ohne seine Seite geht mit.
        """
        weg, frei = 0, 0
        for datei in [*self.cache.glob("*.html.gz"), *self.cache.glob("*.txt")]:
            info = datei.stat()
            if info.st_mtime >= seit:
                continue
            zettel = datei.with_name(datei.name.split(".")[0] + ZETTEL)
            if zettel.exists() and zettel.stat().st_mtime >= seit:
                continue
            frei += info.st_size
            datei.unlink()
            weg += 1
        for zettel in self.cache.glob("*" + ZETTEL):
            if not zettel.with_name(zettel.name[:-len(ZETTEL)] + ".html.gz").exists():
                frei += zettel.stat().st_size
                zettel.unlink()
        return weg, frei / 1e6
