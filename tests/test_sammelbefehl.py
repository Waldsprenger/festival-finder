"""Der Sammelbefehl als Ganzes: erfundene Quellen hinein, Bestand und Bericht heraus.

Jeder Baustein hat seine eigenen Tests. Hier geht es um das, was erst im
Zusammenspiel schiefgeht — allen voran um den ersten Montag im Januar: Dann
springt der Jahrgang weiter, mehrere Quellen räumen das Vorjahr ab, und der
Vergleich mit dem letzten Lauf darf das nicht für eine Störung halten.
"""

import json
import os
import time
from datetime import date, datetime, timedelta

import pytest

from festivalfinder import cli, pruefung, sammeln
from festivalfinder.ausgabe import dateien
from festivalfinder.kern.fund import fund
from festivalfinder.netz import Abrufer
from festivalfinder.quellen import Quelle
from festivalfinder.werkzeug import chronik, neuheiten, preisverlauf, schnappschuss

from .conftest import StillerAbrufer

DEZEMBER, JANUAR = date(2026, 12, 28), date(2027, 1, 4)


class Erfunden(Quelle):
    """Nennt nur Ausgaben ab dem gefragten Jahrgang, wie festival-alarm."""

    def __init__(self, name: str, termine: dict[str, date], **angaben):
        self.name, self.termine, self.angaben = name, termine, angaben

    def adressen(self, netz, seit):
        return [f"https://{self.name}.test/{k}" for k, tag in self.termine.items()
                if tag.year >= seit]

    def lesen(self, netz, url, html):
        kennung = url.rsplit("/", 1)[-1]
        return fund(self.name, url, f"Fest {kennung}", von=self.termine[kennung],
                    stadt="Kiel", land="DE", **self.angaben)


class AllesDa(StillerAbrufer):
    """Jede Seite antwortet, bis auf die in `weg`: Die gibt es nicht mehr."""

    def __init__(self, weg=()):
        super().__init__()
        self.weg = set(weg)

    def fetch(self, url, retries=3, pruefen=None):
        self.gefragt.append(url)
        if url in self.weg:
            self.verschwunden.add(url)
            return None
        return "<html></html>"

    def hat_geholt(self, urls):
        return True


@pytest.fixture
def projekt(tmp_path, monkeypatch):
    """Ein leeres Projekt ohne Netz. `lauf(tag, quellen)` sammelt an diesem Tag
    und gibt den Bericht zurück."""
    for modul, name, datei in ((cli, "DATA", "."), (dateien, "DATA", "."),
                               (cli, "DATENSTAND", "datenstand.json"),
                               (pruefung, "STAND", "quellen_stand.json"),
                               (chronik, "DATEI", "chronik.jsonl"),
                               (neuheiten, "DATEI", "bestand_verlauf.json"),
                               (preisverlauf, "DATEI", "preis_verlauf.json"),
                               (schnappschuss, "ORDNER", "schnappschuss")):
        monkeypatch.setattr(modul, name, tmp_path / datei)

    class Projekt:
        ordner = tmp_path

        def lauf(self, tag: date, quellen: list[Quelle], *weiter: str, weg=()) -> dict:
            class Heute(date):
                @classmethod
                def today(cls):
                    return tag

            class Jetzt(datetime):
                @classmethod
                def now(cls, tz=None):
                    return datetime(tag.year, tag.month, tag.day, 9)

            for modul in (cli, sammeln, pruefung, chronik, neuheiten, preisverlauf,
                          schnappschuss):
                monkeypatch.setattr(modul, "date", Heute)
            monkeypatch.setattr(schnappschuss, "datetime", Jetzt)
            netz = AllesDa(weg)
            netz.cache = tmp_path / "cache"
            monkeypatch.setattr(cli, "_netz", lambda args: netz)
            monkeypatch.setattr(cli, "alle", lambda: quellen)
            monkeypatch.setattr(sammeln, "alle", lambda: quellen)
            assert cli.main(["sammeln", "--since", str(tag.year), *weiter]) == 0
            self.gefragt = netz.gefragt
            return self.json("lauf.json")

        def json(self, name: str):
            return json.loads((tmp_path / name).read_text(encoding="utf-8"))

        def bestand(self) -> set[str]:
            return {d["name"] for d in self.json("festivals.json")}

    return Projekt()


def termine(anfang: str, n: int, ab: date) -> dict[str, date]:
    """n Festivals im Abstand von vier Tagen."""
    return {f"{anfang}{i}": ab + timedelta(days=4 * i) for i in range(n)}


class TestJahreswechsel:
    ALT, NEU = termine("alt", 60, date(2026, 3, 1)), termine("neu", 25, date(2027, 5, 1))

    def quellen(self):
        return [Erfunden("wannafest", {**self.ALT, **self.NEU})]

    def test_der_erste_montag_im_januar_meldet_keine_stoerung(self, projekt):
        """Von 85 Festivals nennt die Quelle nur noch 25. Vorher standen im
        Issue „25 statt 85 Funde" und „60 von 85 Datensätzen aus früheren
        Läufen", und das bis in den Herbst."""
        assert projekt.lauf(DEZEMBER, self.quellen())["quellen"] == {"wannafest": 85}
        bericht = projekt.lauf(JANUAR, self.quellen())
        assert bericht["quellen"] == {"wannafest": 25}
        assert bericht["warnungen"] == [] and bericht["zurueckgehalten"] == ""
        assert bericht["uebernommen"] == {} and bericht["ungenannt"] == {}
        # Zu finden bleibt der alte Jahrgang trotzdem
        assert projekt.bestand() == {f"Fest {k}" for k in {**self.ALT, **self.NEU}}

    def test_ein_echter_einbruch_faellt_auch_dann_auf(self, projekt):
        """Gemessen am neuen Jahrgang: 18 von 25, nicht 18 von 85. Und der
        Maßstab bleibt stehen, bis der Einbruch behoben ist."""
        projekt.lauf(DEZEMBER, self.quellen())
        weg = [f"https://wannafest.test/neu{i}" for i in range(7)]
        for woche in range(3):
            bericht = projekt.lauf(JANUAR + timedelta(weeks=woche), self.quellen(),
                                   "--rueckgang-annehmen" if woche == 2 else "--frisch", weg=weg)
            erwartet = ["wannafest: 18 statt 25 Funde"] if woche < 2 else []
            assert bericht["warnungen"] == erwartet, woche

    def test_nennt_die_uebersicht_nur_noch_einen_teil_steht_das_im_bericht(self, projekt):
        """Einzeln sind die übrigen noch zu finden, die Zahl fällt also nicht.
        Neue Festivals fehlten dagegen unbemerkt."""
        projekt.lauf(DEZEMBER, self.quellen())
        rest = Erfunden("wannafest", self.NEU)
        rest.adressen = lambda netz, seit: ["https://wannafest.test/neu0"]
        bericht = projekt.lauf(JANUAR, [rest])
        assert bericht["quellen"] == {"wannafest": 25}
        assert bericht["ungenannt"] == {"wannafest": 24}
        (warnung,) = bericht["warnungen"]
        assert pruefung.schluessel(warnung) == "wannafest:uebersicht"


    def test_auch_ein_zweiter_lauf_im_januar_bleibt_still(self, projekt):
        """Diese Quelle nennt das Vorjahr weiter. Was sie am Montag geliefert
        hat, gilt am Mittwoch noch — samt den 60 vergangenen."""
        quelle = Erfunden("festivalfinder", {**self.ALT, **self.NEU})
        quelle.adressen = lambda netz, seit: [
            f"https://festivalfinder.test/{k}" for k in quelle.termine]
        for tag in (DEZEMBER, JANUAR, JANUAR + timedelta(days=2), JANUAR + timedelta(days=7)):
            bericht = projekt.lauf(tag, [quelle])
            assert bericht["quellen"] == {"festivalfinder": 85}, tag
            assert bericht["warnungen"] == [], tag
            assert bool(projekt.gefragt) is (tag.weekday() == 0)


class TestZurueckgehalten:
    def test_ein_bestand_der_nicht_hinausgeht_ist_kein_massstab(self, projekt):
        """Sonst wäre der magere Lauf beim nächsten Mal das, woran sich alles misst."""
        voll = termine("x", 40, date(2027, 5, 1))
        projekt.lauf(DEZEMBER, [Erfunden("wannafest", voll)])
        massstab = projekt.json("quellen_stand.json")
        weg = [f"https://wannafest.test/x{i}" for i in range(20)]
        bericht = projekt.lauf(JANUAR, [Erfunden("wannafest", voll)], weg=weg)
        assert bericht["zurueckgehalten"].startswith("Kommende Festivals: 20 statt 40")
        assert bericht["warnungen"] == ["wannafest: 20 statt 40 Funde",
                                        "Festivals gesamt: 20 statt 40"]
        assert projekt.json("quellen_stand.json") == massstab
        assert len(projekt.bestand()) == 40


class TestGespeicherteSeiten:
    """Was im Zwischenspeicher bleibt und was geht."""

    def seiten(self, projekt, *adressen, alter=0):
        speicher = projekt.ordner / "cache"
        speicher.mkdir(exist_ok=True)
        netz = Abrufer(cache=speicher, robots=False)
        for url in adressen:
            netz._schreib(url, "<html></html>")
            zeit = datetime(2026, 12, 28).timestamp() - alter * 86400
            os.utime(netz._datei(url), (zeit, zeit))
        return lambda: {u for u in adressen if netz._datei(u).exists()}

    def test_von_einer_abgeschalteten_quelle_bleibt_nichts(self, projekt):
        """Auch nicht ihre Listen und Sitemaps; deren Adressen kennt kein
        Festival. Vorher blieben sie bis zu zwei Wochen liegen."""
        laeuft, ruht = Erfunden("wannafest", termine("a", 3, date(2027, 5, 1))), Erfunden("weg", {})
        laeuft.startseite, ruht.startseite = "https://wannafest.test/", "https://weg.test/"
        ruht.ruht = "auf Wunsch des Betreibers"
        da = self.seiten(projekt, "https://weg.test/sitemap.xml",
                         "https://weg.test/festival/1", "https://wannafest.test/sitemap.xml")
        projekt.lauf(DEZEMBER, [laeuft, ruht])
        assert da() == {"https://wannafest.test/sitemap.xml"}

    def test_seiten_seltener_quellen_warten_auf_ihren_takt(self, projekt):
        """festivism ist alle vier Wochen dran. Nach einer Woche waren seine
        5.700 Seiten fort, und jede musste ganz neu kommen."""
        monatlich = Erfunden("festivism", termine("a", 3, date(2027, 5, 1)))
        monatlich.takt_tage = 25
        url = "https://festivism.test/festival/a"
        frist = time.time() - datetime(2026, 12, 28).timestamp()
        for alter, bleibt in ((35, {url}), (45, set())):
            da = self.seiten(projekt, url, alter=alter - frist / 86400)
            projekt.lauf(DEZEMBER, [monatlich], "--frisch")
            assert da() == bleibt, alter


class TestBericht:
    def test_ein_widerspruch_in_den_daten_steht_darin(self, projekt):
        """Bis Weihnachten 2026 stand er nur im Protokoll, und das liest niemand."""
        kaputt = Erfunden("wannafest", termine("x", 1, date(2027, 5, 1)), ort="Tickets Ticket")
        bericht = projekt.lauf(DEZEMBER, [kaputt])
        (warnung,) = bericht["warnungen"]
        assert warnung.startswith("Widerspruch in den Daten: 1x Spielstätte")

    def test_was_vorbei_ist_wird_nicht_mehr_beanstandet(self, projekt):
        """Es kommt teils aus alten Beständen, und besser wird es nicht mehr."""
        kaputt = Erfunden("wannafest", termine("x", 1, date(2026, 5, 1)), ort="Tickets Ticket")
        assert projekt.lauf(DEZEMBER, [kaputt])["warnungen"] == []

    def test_wie_viele_seiten_kamen_und_wie_viele_leer_waren(self, projekt):
        class Leer(Erfunden):
            def lesen(self, netz, url, html):
                if url.endswith("x0"):
                    raise ValueError("Aufbau geändert")
                return None if url.endswith("x1") else super().lesen(netz, url, html)

        bericht = projekt.lauf(DEZEMBER, [Leer("wannafest", termine("x", 5, date(2027, 5, 1)))])
        assert bericht["seiten"] == {"wannafest": 5}
        assert bericht["ohne_fund"] == {"wannafest": 1}
        assert bericht["parsefehler"] == {"wannafest": 1}
        assert bericht["frisch_gelesen"] == {"wannafest": 3}

    def test_von_jeder_meldung_die_ersten(self):
        """Am 21. Dezember 2026 füllte eine einzige Quelle alle vierzig Zeilen."""
        meldungen = [f"Liste nicht ladbar: https://a.test/seite/{i}" for i in range(60)]
        meldungen += ["wannafest: Lesen gescheitert: KeyError"]
        kurz = cli._zusammenfassen(meldungen)
        assert kurz == [*meldungen[:3], "… und 57 weitere dieser Art", meldungen[-1]]
        assert cli._zusammenfassen([]) == []

    def test_auch_viele_verschiedene_finden_ein_ende(self):
        kurz = cli._zusammenfassen(["Meldung " + "x" * i for i in range(100)])
        assert len(kurz) == 41 and kurz[-1] == "… und 60 weitere Zeilen"


class TestZweiterLaufDerWoche:
    def test_er_fragt_niemanden_und_verliert_nichts(self, projekt):
        """Etwa mit „Auch veröffentlichen, wenn deutlich weniger Festivals da
        sind": Dafür müssen nicht 13.000 Seiten ein zweites Mal kommen."""
        quellen = [Erfunden("wannafest", termine("x", 40, date(2027, 5, 1)))]
        projekt.lauf(DEZEMBER, quellen)
        assert len(projekt.gefragt) == 40
        bericht = projekt.lauf(DEZEMBER + timedelta(days=2), quellen, "--frisch")
        assert projekt.gefragt == []
        assert bericht["nach_takt"] == {"wannafest": DEZEMBER.isoformat()}
        assert bericht["quellen"] == {"wannafest": 40} and bericht["warnungen"] == []
        assert len(projekt.bestand()) == 40
        # Am Montag darauf wieder
        projekt.lauf(DEZEMBER + timedelta(days=7), quellen)
        assert len(projekt.gefragt) == 40
