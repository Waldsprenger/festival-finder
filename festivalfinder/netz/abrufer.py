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
  Stunden — länger, als ein Lauf auf GitHub dauern darf.
* **403** ist eine Absage. Kein zweiter Anlauf, und nach fünf Absagen bleibt
  der Rechner für den Rest des Laufs in Ruhe. Umgangen wird nichts.
* **Keine Leitung** (Zeitüberschreitung, Verbindungsfehler, 5xx): Nach fünf
  Seiten in Folge gilt der Rechner für diesen Lauf als nicht erreichbar.
  festival-alarm nahm im Dezember 2026 keine Verbindung von GitHub-Servern an,
  und jede Seite hing dreimal 45 Sekunden.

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
import json
import os
import re
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlparse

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
#: Länger hält ein „Retry-After" den Rechner nicht am Stück an
PAUSE_MAX = 120.0
#: So oft wird eine Bitte um Ruhe erfüllt, bevor die Seite liegen bleibt
GEDULD_429 = 4
#: Nach so vielen ruhigen Antworten in Folge wird der Abstand wieder kürzer …
RUHIG_NACH = 25
#: … und zwar um so viele Sekunden, bis hinunter zum festen Abstand
RUHIG_SCHRITT = 0.5
#: Mindestabstand in Sekunden zwischen zwei Anfragen an denselben Rechner:
#: höchstens vier je Sekunde.
ABSTAND = 0.25
#: Rechner, die mehr Abstand brauchen, als ihre Antworten verraten.
#: festivalticker sperrt bei zu dichter Folge die Adresse, statt um Ruhe zu
#: bitten; seit dem 24. Dezember 2026 fragt dort kein Lauf mehr.
#: festivalplaner ist das Verzeichnis eines kleinen Verlags; sein erster Lauf
#: holt 2.700 Seiten am Stück — mit einer Sekunde Abstand eine Dreiviertelstunde.
#: thatfestivalsite (ruht noch) liefert Seiten zu je anderthalb Megabyte.
#: festivalfinder.eu bat am 21. Dezember 2026 so beharrlich um Ruhe, dass 40
#: Trefferlisten liegen blieben; mit einer Sekunde Abstand dauern ihre gut
#: 2.000 Seiten eine gute halbe Stunde.
#: festileaks pflegt eine Gemeinschaft von Freiwilligen, und jede Seite der
#: Liste ist dort eine Datenbankabfrage; bei gut 20 Seiten kostet die Sekunde
#: nichts.
ABSTAND_JE_HAUS = {"www.festivalticker.de": 3.0, "www.festivalplaner.de": 1.0,
                   "www.thatfestivalsite.com": 1.0, "www.festivalfinder.eu": 1.0,
                   "festileaks.com": 1.0}
#: Sekunden bis zum Verbindungsaufbau: Wer in zehn Sekunden keine Verbindung
#: annimmt, nimmt sie auch in 45 nicht an.
WARTEN_VERBINDUNG = 10
#: Sekunden bis zur Antwort, wenn die Verbindung steht
WARTEN_ANTWORT = 45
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


def code_von(exc: Exception) -> int | None:
    """Der Statuscode hinter einem Fehler, falls es einen gibt."""
    return getattr(getattr(exc, "response", None), "status_code", None)


def haus(url: str) -> str:
    return urlparse(url).netloc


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
        #: Adressen, die es nicht mehr gibt (404, 410)
        self.verschwunden: set[str] = set()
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
            s = self._lokal.s = requests.Session()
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
        except (OSError, EOFError):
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
        if vermerk:
            schreib_json(self._zettel(url), vermerk, kompakt=True)
        else:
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

    def _schreib(self, pfad: Path, text: str) -> None:
        # mtime 0: sonst unterschiede sich die gepackte Datei bei jedem Lauf
        schreib_bytes(pfad, gzip.compress(text.encode("utf-8"), 6, mtime=0))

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

    def _gesperrt(self, url: str) -> str:
        """Warum dorthin in diesem Lauf nicht mehr gefragt wird; leer, wenn doch."""
        if self.weist_ab(url):
            return "abgewiesen"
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
        """
        h = haus(url)
        try:
            gewuenscht = float(antwort.headers.get("Retry-After", "") or 0)
        except (ValueError, AttributeError):
            gewuenscht = 0.0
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

    def _ohne_leitung_vermerken(self, url: str) -> None:
        h = haus(url)
        with self._takt:
            self._ohne_leitung[h] = folge = self._ohne_leitung.get(h, 0) + 1
        if folge == UNERREICHBAR_AB:
            self.melde(f"{h} ist nicht erreichbar ({folge} Seiten in Folge ohne "
                       f"Antwort) - keine weiteren Anfragen dorthin")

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
        status, text, _art, _merkmale = self._holen(adresse)
        return status, text

    # ---------------- Abruf ----------------

    def _holen(self, url: str, retries: int = 3,
               pruefen: Callable[[str], bool] | None = None,
               kopf: dict[str, str] | None = None
               ) -> tuple[int | None, str, str, dict[str, str]]:
        """Eine Anfrage mit allen Rücksichten.

        Zurück kommen der Status (None ohne brauchbare Antwort), der Text, die
        Fehlerart für den Bericht — leer, wenn es geklappt hat oder gar nicht
        erst gefragt wurde — und die `merkmale` der Antwort. Eine Seite, die
        `pruefen` nicht besteht, gilt als nicht angekommen. `kopf` geht mit
        der Anfrage hinaus, etwa für eine bedingte Anfrage; deren „304" kommt
        ohne Text zurück.
        """
        versuch = gebeten = 0
        while True:
            if (grund := self._gesperrt(url)):
                self._auslassen(grund)
                return None, "", "", {}
            try:
                # Erst die Leitung, dann der Zeitpunkt. Andersherum wartete ein
                # Faden mit längst fälligem Zeitpunkt auf eine Leitung, und
                # wurden zwei zugleich frei, fragten zwei Fäden im selben
                # Augenblick.
                with self._leitung(url):
                    self._anstellen(url)
                    # Beim Warten kann die Frist ablaufen oder ein anderer
                    # Faden den Rechner als abweisend erkannt haben
                    if (grund := self._gesperrt(url)):
                        self._auslassen(grund)
                        return None, "", "", {}
                    gefragt_um = time.monotonic()
                    r = self.session().get(
                        url, timeout=(WARTEN_VERBINDUNG, WARTEN_ANTWORT), headers=kopf)
                if r.status_code < 500:
                    self._leitung_steht(url)
                if r.status_code in (404, 410):
                    return r.status_code, "", "", {}
                if r.status_code == 429:
                    gebeten += 1
                    # Gewartet wird beim nächsten Anstellen — für alle Fäden
                    self.langsamer_werden(url, r, gefragt_um)
                    if gebeten <= GEDULD_429:
                        continue
                    return 429, "", "HTTPError 429", {}
                if r.status_code == 304:
                    self.ruhiger_werden(url)
                    return 304, "", "", merkmale(r)
                r.raise_for_status()
                r.encoding = r.apparent_encoding or "utf-8"
                if pruefen is not None and not pruefen(r.text):
                    # Die Leitung steht, nur die Seite ist nicht ganz. Das
                    # zählt nicht als Störung des Rechners.
                    versuch += 1
                    if versuch >= retries:
                        return None, "", "unvollständig", {}
                    time.sleep(2.0 * versuch)
                    continue
                self.ruhiger_werden(url)
                return r.status_code, r.text, "", merkmale(r)
            except Exception as exc:
                # 403 ist zu achten, 503 abzuwarten — gegen ein 403 hilft auch
                # kein zweiter Anlauf.
                code = code_von(exc)
                versuch += 1
                if versuch >= retries or code == 403:
                    self.abweisung_vermerken(url, code)
                    if code is None or code >= 500:
                        self._ohne_leitung_vermerken(url)
                    return code, "", exc.__class__.__name__ + (f" {code}" if code else ""), {}
                time.sleep(2.0 * versuch)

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
            alte_merkmale = {k: v for k, v in vermerk.items() if k != "stand"}
            self._vermerken(url, {**alte_merkmale, **neue_merkmale})
            self._mitzaehlen(self.unveraendert, url)
            self._mitzaehlen(self.geholt, url)
            return gespeichert
        if status == 304:
            art = "304 ohne gespeicherte Seite"
        if status is not None and 200 <= status < 300:
            self._schreib(pfad, text)
            self._vermerken(url, neue_merkmale)
            self._mitzaehlen(self.geholt, url)
            return text
        if status in (404, 410):
            with self._takt:
                self.verschwunden.add(url)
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

    def aufraeumen(self, seit: float) -> tuple[int, float]:
        """Cachedateien löschen, die seit „seit" niemand angefasst hat.

        Nach einem frischen Lauf ist jede noch verlinkte Seite gerade neu
        geschrieben oder bestätigt; was älter als die Frist ist, gehört zu
        Festivals, die es in den Quellen nicht mehr gibt. Eine Seite, die heute
        nicht antwortet, behält dank der Frist von einer Woche ihren Stand.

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
