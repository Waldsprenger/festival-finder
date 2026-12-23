"""Der wöchentliche Heimlauf: wann er arbeitet, was er veröffentlicht, wie er sich einträgt.

Ohne Netz, ohne git und ohne Aufgabenplanung: Alle drei sind hier Attrappen,
die mitschreiben, was von ihnen verlangt wurde.
"""

import sys
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from festivalfinder import cli
from festivalfinder.werkzeug import heimlauf, schnappschuss

MONTAG = date(2026, 12, 14)
MITTWOCH = date(2026, 12, 16)
SAMSTAG = date(2026, 12, 19)


class Git:
    """Ein git, das mitschreibt. Antworten je Unterbefehl, der Reihe nach;
    ohne Angabe gelingt jeder Aufruf ohne Ausgabe."""

    def __init__(self, **antworten):
        self.aufrufe: list[tuple[str, ...]] = []
        self.antworten = {k.replace("_", "-"): list(v) for k, v in antworten.items()}

    def __call__(self, *args: str):
        self.aufrufe.append(args)
        liste = self.antworten.get(args[0], [])
        code, ausgabe = liste.pop(0) if liste else (0, "")
        return SimpleNamespace(returncode=code, stdout=ausgabe, stderr="")

    def gerufen(self, befehl: str) -> list[tuple[str, ...]]:
        return [a for a in self.aufrufe if a[0] == befehl]


GEAENDERT = (0, f" M {heimlauf.STAND}\n")


@pytest.fixture(autouse=True)
def in_betrieb(monkeypatch):
    """Seit dem 24. Dezember 2026 steht der Heimlauf. Was hier geprüft wird,
    gilt für den Betrieb; dass er steht, prüft `TestAngehalten`."""
    monkeypatch.setattr(schnappschuss, "MITGEBEN", (heimlauf.QUELLE,))


@pytest.fixture
def kopie(tmp_path):
    (tmp_path / "data").mkdir()
    return tmp_path


def lauf(kopie, git, *, heute, stand="2026-12-14", ausgang=heimlauf.OK):
    """Ein Start der Aufgabe; gibt den Rückgabewert und die Kindläufe zurück
    (je Kindlauf der Zustand, den er beim Start vorfand)."""
    kinder = []

    def kind():
        kinder.append(heimlauf.zustand_lesen(kopie / heimlauf.ZUSTAND))
        return ausgang

    code = heimlauf.woechentlich(kopie, git=git, kind=kind, heute=heute,
                                 stand_von=lambda: stand)
    return code, kinder


class TestFaellig:
    def test_nach_einer_woche(self):
        assert heimlauf.faellig("2026-12-09", {}, MITTWOCH) == ""
        assert "6 Tage" in heimlauf.faellig("2026-12-10", {}, MITTWOCH)

    def test_ein_tag_heisst_ein_tag(self):
        """Am 15. Dezember 2026 stand im Protokoll „ist erst 1 Tage alt"."""
        assert heimlauf.faellig("2026-12-15", {}, MITTWOCH) == (
            "Stand vom 2026-12-15 ist erst einen Tag alt")
        assert heimlauf.faellig("2026-12-16", {}, MITTWOCH) == (
            "Stand vom 2026-12-16 ist von heute")

    def test_am_wochenende_schon_nach_vier_tagen(self):
        """Damit der Stand vor dem Montagslauf bereitliegt."""
        assert heimlauf.faellig("2026-12-15", {}, SAMSTAG) == ""
        assert heimlauf.faellig("2026-12-16", {}, SAMSTAG) != ""

    def test_ohne_stand_sofort(self):
        assert heimlauf.faellig("", {}, MITTWOCH) == ""

    def test_ein_versuch_am_tag_auch_ein_abgebrochener(self):
        zustand = {"versuch": MITTWOCH.isoformat(), "ausgang": "läuft"}
        assert heimlauf.faellig("2026-11-01", zustand, MITTWOCH) == "heute schon versucht"
        assert heimlauf.faellig("2026-11-01", zustand, MITTWOCH + timedelta(days=1)) == ""

    def test_nach_einer_absage_eine_woche_ruhe(self):
        zustand = {"versuch": "2026-12-12", "ausgang": "abgewiesen"}
        assert "Ruhe bis 2026-12-19" in heimlauf.faellig("2026-11-01", zustand, MITTWOCH)
        assert heimlauf.faellig("2026-11-01", zustand, SAMSTAG) == ""

    def test_der_takt_landet_auf_dem_samstag(self):
        """Vom Montag aus erst am Samstag, dann jeden Samstag. War der Rechner
        am Wochenende aus, holt der Montag nach, und danach ist es wieder
        Samstag."""
        stand, laeufe = MONTAG.isoformat(), []
        aus = {date(2026, 12, 26), date(2026, 12, 27)}
        for i in range(1, 29):
            tag = MONTAG + timedelta(days=i)
            if tag not in aus and not heimlauf.faellig(stand, {}, tag):
                laeufe.append(tag)
                stand = tag.isoformat()
        assert laeufe == [SAMSTAG, date(2026, 12, 28), date(2027, 1, 2), date(2027, 1, 9)]

    def test_kaputter_zustand_zaehlt_als_keiner(self, tmp_path):
        datei = tmp_path / "heimlauf.json"
        datei.write_text("{halb", encoding="utf-8")
        assert heimlauf.zustand_lesen(datei) == {}
        assert heimlauf.zustand_lesen(tmp_path / "fehlt.json") == {}


class TestWoechentlich:
    def test_nicht_faellig_heisst_nur_nachziehen(self, kopie):
        git = Git()
        code, kinder = lauf(kopie, git, heute=MITTWOCH)
        assert code == heimlauf.OK and kinder == []
        assert [a[0] for a in git.aufrufe] == ["pull", "rev-list"]

    def test_faellig_laufen_und_veroeffentlichen(self, kopie):
        git = Git(status=[GEAENDERT])
        code, kinder = lauf(kopie, git, heute=SAMSTAG, stand="2026-12-14")
        assert code == heimlauf.OK and len(kinder) == 1
        (commit,) = git.gerufen("commit")
        nachricht = commit[commit.index("-m") + 1]
        assert nachricht.startswith("Stand von festivalticker: 2026-12-14")
        assert "[skip ci]" in nachricht           # ein Push baut nur, er sammelt nicht
        assert commit[-2:] == ("--", heimlauf.STAND)   # nur der Stand, sonst nichts
        assert git.gerufen("push")
        assert heimlauf.zustand_lesen(kopie / heimlauf.ZUSTAND) == \
            {"versuch": SAMSTAG.isoformat(), "ausgang": "ok"}

    def test_der_versuch_zaehlt_schon_vor_dem_lauf(self, kopie):
        """Bricht der Lauf ab — Rechner aus —, gilt der Tag trotzdem als versucht."""
        _, kinder = lauf(kopie, Git(), heute=SAMSTAG)
        assert kinder == [{"versuch": SAMSTAG.isoformat(), "ausgang": "läuft"}]

    def test_unveraenderter_stand_wird_nicht_committet(self, kopie):
        git = Git()
        assert lauf(kopie, git, heute=SAMSTAG)[0] == heimlauf.OK
        assert not git.gerufen("commit") and not git.gerufen("push")

    def test_nach_einer_absage_wird_das_gelesene_trotzdem_veroeffentlicht(self, kopie):
        """Was bis zur Absage kam, ist neuer als der veröffentlichte Stand."""
        git = Git(status=[GEAENDERT])
        code, _ = lauf(kopie, git, heute=SAMSTAG, ausgang=heimlauf.ABGEWIESEN)
        assert code == heimlauf.ABGEWIESEN
        assert git.gerufen("commit") and git.gerufen("push")
        assert heimlauf.zustand_lesen(kopie / heimlauf.ZUSTAND)["ausgang"] == "abgewiesen"
        # Am Tag darauf ruht die Quelle, obwohl der Stand längst fällig ist
        code, kinder = lauf(kopie, Git(), heute=SAMSTAG + timedelta(days=1))
        assert code == heimlauf.OK and kinder == []

    def test_ohne_den_veroeffentlichten_stand_kein_lauf(self, kopie):
        git = Git(pull=[(1, "")])
        code, kinder = lauf(kopie, git, heute=SAMSTAG)
        assert code == heimlauf.NICHTS and kinder == []
        assert not (kopie / heimlauf.ZUSTAND).exists()   # kein Versuch verbraucht

    def test_abgelehnter_push_zieht_nach_und_versucht_es_noch_einmal(self, kopie):
        """Inzwischen hat der Serverlauf die Chronik fortgeschrieben."""
        git = Git(status=[GEAENDERT], push=[(1, ""), (0, "")])
        assert lauf(kopie, git, heute=SAMSTAG)[0] == heimlauf.OK
        assert [a[0] for a in git.aufrufe][-3:] == ["push", "pull", "push"]

    def test_was_nicht_hinauskam_geht_beim_naechsten_start_hinaus(self, kopie):
        git = Git(rev_list=[(0, "1\n")])
        assert lauf(kopie, git, heute=MITTWOCH)[0] == heimlauf.OK
        assert git.gerufen("push")


class TestAngehalten:
    @pytest.fixture(autouse=True)
    def steht(self, in_betrieb, monkeypatch):
        monkeypatch.setattr(schnappschuss, "MITGEBEN", ())

    @pytest.mark.parametrize("stand", ["2026-11-01", ""])
    def test_die_aufgabe_zieht_nur_nach(self, kopie, stand):
        """Auch ohne Datei: Sonst hieße kein Stand „noch nie geholt", und der
        Lauf finge von vorn an."""
        git = Git()
        code, kinder = lauf(kopie, git, heute=SAMSTAG, stand=stand)
        assert code == heimlauf.OK and kinder == []
        assert [a[0] for a in git.aufrufe] == ["pull", "rev-list"]
        assert not (kopie / heimlauf.ZUSTAND).exists()

    def test_von_hand_fragt_er_auch_nichts(self, monkeypatch):
        """So ruft ihn am ersten Tag noch der alte Code der Aufgabe: Er zieht
        nach, hält den Lauf für fällig und startet diesen Befehl."""
        monkeypatch.setattr(cli, "_netz", lambda args: pytest.fail("darf nichts abrufen"))
        assert cli.main(["heimlauf"]) == heimlauf.OK


NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}


class TestEinrichten:
    def aufgabe(self, **k):
        xml = heimlauf.aufgabe_xml(Path(r"C:\Python\pythonw.exe"),
                                   Path(r"C:\Users\A & B\festival-finder-heimlauf"),
                                   "PC\\A & B", date(2026, 12, 15))
        # So, wie schtasks die Datei liest: UTF-16 samt Kennung am Anfang
        return ET.fromstring(xml.encode("utf-16"))

    def wert(self, pfad: str) -> str:
        return self.aufgabe().find(pfad, NS).text

    def test_taeglich_um_achtzehn_uhr(self):
        assert self.wert("t:Triggers/t:CalendarTrigger/t:StartBoundary") == "2026-12-15T20:00:00"
        assert self.wert("t:Triggers/t:CalendarTrigger/t:ScheduleByDay/t:DaysInterval") == "1"

    def test_verpasste_starts_werden_nachgeholt(self):
        assert self.wert("t:Settings/t:StartWhenAvailable") == "true"
        assert self.wert("t:Settings/t:MultipleInstancesPolicy") == "IgnoreNew"
        assert self.wert("t:Settings/t:ExecutionTimeLimit") == "PT4H"
        assert self.wert("t:Settings/t:DisallowStartIfOnBatteries") == "false"

    def test_ohne_gespeichertes_kennwort(self):
        assert self.wert("t:Principals/t:Principal/t:LogonType") == "InteractiveToken"
        assert self.wert("t:Principals/t:Principal/t:UserId") == "PC\\A & B"

    def test_ruft_den_heimlauf_in_der_kopie(self):
        # In Anführungszeichen: Benutzerordner enthalten oft Leerzeichen
        assert self.wert("t:Actions/t:Exec/t:Command") == r'"C:\Python\pythonw.exe"'
        assert self.wert("t:Actions/t:Exec/t:WorkingDirectory") == \
            r"C:\Users\A & B\festival-finder-heimlauf"
        assert "heimlauf --woechentlich" in self.wert("t:Actions/t:Exec/t:Arguments")

    def test_der_lauf_endet_vor_dem_zeitlimit_der_aufgabe(self, kopie, monkeypatch):
        """Sonst bräche die Planung ihn ab, und alles Gelesene wäre verloren."""
        gerufen = {}

        def run(befehl, **k):
            gerufen.update(befehl=befehl, **k)
            return SimpleNamespace(returncode=heimlauf.OK)

        monkeypatch.setattr(heimlauf.subprocess, "run", run)
        assert heimlauf.kind_in(kopie)() == heimlauf.OK
        befehl = gerufen["befehl"]
        assert befehl[1:4] == ["-m", "festivalfinder", "heimlauf"] and gerufen["cwd"] == kopie
        frist = float(befehl[befehl.index("--frist") + 1])
        limit = self.wert("t:Settings/t:ExecutionTimeLimit")          # „PT4H"
        assert frist + 30 <= int(limit.removeprefix("PT").removesuffix("H")) * 60

    def test_klont_einmal_und_traegt_ein(self, tmp_path):
        aufrufe = []

        def ausfuehren(befehl):
            aufrufe.append(befehl)
            if befehl[:2] == ["git", "clone"]:
                (Path(befehl[-1]) / ".git").mkdir(parents=True)
            return SimpleNamespace(returncode=0)

        kopie = tmp_path / "festival-finder-heimlauf"
        for _ in range(2):
            assert heimlauf.einrichten(kopie, ausfuehren=ausfuehren, heute=date(2026, 12, 15),
                                       quelle="https://example.invalid/festival-finder.git") == 0
        assert [b[:2] for b in aufrufe] == [["git", "clone"], ["schtasks", "/Create"],
                                            ["git", "-C"], ["schtasks", "/Create"]]
        assert aufrufe[1][aufrufe[1].index("/TN") + 1] == heimlauf.AUFGABE
        datei = kopie / "data" / "heimlauf-aufgabe.xml"
        assert ET.fromstring(datei.read_bytes()).tag.endswith("Task")

    def test_scheitert_der_klon_wird_nichts_eingetragen(self, tmp_path):
        aufrufe = []

        def ausfuehren(befehl):
            aufrufe.append(befehl)
            return SimpleNamespace(returncode=128)

        assert heimlauf.einrichten(tmp_path / "k", ausfuehren=ausfuehren,
                                   quelle="https://example.invalid/x.git") == heimlauf.NICHTS
        assert len(aufrufe) == 1


class TestBefehl:
    def test_woechentlich_nur_in_der_eigenen_kopie(self, monkeypatch, tmp_path):
        """Im Arbeitsordner veröffentlichte er sonst, woran gerade gearbeitet wird."""
        monkeypatch.setattr(heimlauf, "KOPIE", tmp_path / "anderswo")
        monkeypatch.setattr(heimlauf, "woechentlich",
                            lambda *a, **k: pytest.fail("darf hier nicht laufen"))
        assert cli.main(["heimlauf", "--woechentlich"]) == 1

    def test_eine_absage_gibt_einen_eigenen_ausgang(self, monkeypatch):
        """Daran erkennt die Aufgabe, dass sie eine Woche Ruhe geben muss."""
        netz = SimpleNamespace(fehlgeschlagen=[],
                               weist_ab=lambda url: "festivalticker" in url)
        monkeypatch.setattr(cli, "_netz", lambda args: netz)
        monkeypatch.setattr(cli.sammeln, "funde_sammeln", lambda *a, **k: (
            [], SimpleNamespace(frisch={}, uebernommen={})))
        assert cli.main(["heimlauf"]) == heimlauf.ABGEWIESEN

    def test_protokoll_dreht_nur_der_lauf_der_aufgabe(self, monkeypatch, tmp_path):
        monkeypatch.setattr(heimlauf, "PROTOKOLL_HOECHSTENS", 10)
        pfad = tmp_path / "heimlauf.log"
        pfad.write_text("x" * 20 + "\n", encoding="utf-8")
        vorher = sys.stdout, sys.stderr
        try:
            heimlauf.protokoll_umleiten(pfad)              # der Kindlauf
            print("kind")
            sys.stdout.close()
            assert not pfad.with_name("heimlauf.log.alt").exists()
            heimlauf.protokoll_umleiten(pfad, drehen=True)  # der Lauf der Aufgabe
            print("aufgabe")
            sys.stdout.close()
        finally:
            sys.stdout, sys.stderr = vorher
        assert pfad.with_name("heimlauf.log.alt").read_text(encoding="utf-8").endswith("kind\n")
        assert pfad.read_text(encoding="utf-8") == "aufgabe\n"

    def test_wach_halten_stoert_nirgends(self):
        with heimlauf.wach():
            pass
