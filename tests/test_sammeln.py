"""Der Ablauf des Sammellaufs — nicht die Kunst der einzelnen Quelle.

Geprüft wird hier, was `sammeln.py` selbst entscheidet: dass ein Parsefehler
das Festival kostet und nicht den Lauf, dass eine schweigende oder umgebaute
Quelle ihren mitgebrachten Stand bekommt — und dass ein Lauf, der jede Seite
von der Platte nimmt, diesen Stand nicht neu datiert. Dazu, Seite für Seite,
wann ein Datensatz aus einem früheren Lauf einspringen darf und wann nicht mehr.
"""

import threading
from datetime import date, timedelta

import pytest

from festivalfinder import pruefung, sammeln
from festivalfinder.kern.fund import fund
from festivalfinder.quellen import Quelle, alle
from festivalfinder.werkzeug import chronik, schnappschuss

from .conftest import StillerAbrufer


class Verzeichnis(Quelle):
    """Eine erfundene Quelle mit zwei Detailseiten."""

    name = "festivalticker"          # eine Quelle mit mitgebrachtem Stand
    startseite = "https://ft.test/"

    def __init__(self, seiten=("a", "b"), kaputt=()):
        self.seiten = list(seiten)
        self.kaputt = set(kaputt)

    def adressen(self, netz, seit):
        return [f"https://ft.test/{s}" for s in self.seiten]

    def lesen(self, netz, url, html):
        kennung = url.rsplit("/", 1)[-1]
        if kennung in self.kaputt:
            raise ValueError("Aufbau geändert")
        return fund(self.name, url, f"Fest {kennung}",
                    von=date(2026, 6, 1), stadt="Kiel", land="DE")


@pytest.fixture
def ordner(tmp_path, monkeypatch):
    monkeypatch.setattr(schnappschuss, "ORDNER", tmp_path / "schnappschuss")


def netz_mit(seiten):
    return StillerAbrufer({f"https://ft.test/{s}": "<html>x</html>"
                           for s in seiten})


class TestEinlesen:
    def test_ein_parsefehler_kostet_das_festival_nicht_den_lauf(self, ordner):
        netz = netz_mit(["a", "b"])
        quelle = Verzeichnis(kaputt=["a"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[quelle])
        assert [f.name for f in funde] == ["Fest b"]
        assert ergebnis.parsefehler == {"festivalticker": 1}

    def test_eine_seite_ohne_antwort_wird_uebergangen(self, ordner):
        netz = netz_mit(["a"])                     # b antwortet nicht
        funde, _ = sammeln.funde_sammeln(netz, 2026, quellen=[Verzeichnis()])
        assert [f.name for f in funde] == ["Fest a"]

    def test_ein_fehler_beim_abruf_kostet_nur_seine_seite(self, ordner):
        class Bricht(StillerAbrufer):
            def fetch(self, url, retries=3, pruefen=None):
                if url.endswith("/a"):
                    raise UnicodeError("label too long")
                return super().fetch(url, retries, pruefen)

        netz = Bricht({"https://ft.test/b": "<html>x</html>"})
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Verzeichnis()])
        assert [f.name for f in funde] == ["Fest b"]
        assert ergebnis.parsefehler == {"festivalticker": 1}


class TestMitgebrachterStand:
    def test_eine_schweigende_quelle_bekommt_ihren_stand(self, ordner):
        schnappschuss.schreiben("festivalticker", [
            fund("festivalticker", "https://ft.test/alt", "Fest alt")])
        netz = netz_mit([])                        # keine Seite antwortet
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026,
                                                quellen=[Verzeichnis()])
        assert [f.name for f in funde] == ["Fest alt"]
        assert ergebnis.mitgebracht == {"festivalticker": date.today().isoformat()}

    def test_ein_lauf_aus_dem_zwischenspeicher_datiert_nichts_um(self, ordner):
        """Der Zwischenspeicher liefert die Seiten weiter, auch wenn die Quelle
        den Lauf längst abweist. Dass sie geantwortet hätte, darf daraus nicht
        werden: Sonst trägt der Stand jeden Tag das heutige Datum, und die
        Alterswarnung verstummt für immer."""
        schnappschuss.schreiben("festivalticker", [
            fund("festivalticker", "https://ft.test/a", "Fest a")])
        alt = "2026-01-15"
        _stand_setzen(alt)

        netz = netz_mit(["a", "b"])                # kommt alles von der Platte
        sammeln.funde_sammeln(netz, 2026, quellen=[Verzeichnis()])
        assert schnappschuss.stand_von("festivalticker") == alt

    def test_eine_quelle_die_wirklich_antwortet_datiert_neu(self, ordner):
        schnappschuss.schreiben("festivalticker", [
            fund("festivalticker", "https://ft.test/a", "Fest a")])
        _stand_setzen("2026-01-15")

        netz = netz_mit(["a", "b"])
        netz.geholt["ft.test"] = 2                 # zwei Seiten kamen frisch
        sammeln.funde_sammeln(netz, 2026, quellen=[Verzeichnis()])
        assert schnappschuss.stand_von("festivalticker") == date.today().isoformat()


def vor_tagen(tage: int) -> str:
    return (date.today() - timedelta(days=tage)).isoformat()


class Andere(Verzeichnis):
    """Eine Quelle ohne mitgebrachten Stand — ihren legt der Lauf selbst ab."""

    name = "wannafest"

    def __init__(self, seiten=("a", "b"), kaputt=(), leer=()):
        super().__init__(seiten, kaputt)
        self.leer = set(leer)

    def lesen(self, netz, url, html):
        if url.rsplit("/", 1)[-1] in self.leer:
            return None                     # Seite kam, aber ohne Festival
        return super().lesen(netz, url, html)


def vorrat_anlegen(*kennungen: str, stand: str = "") -> None:
    schnappschuss.schreiben("wannafest", [
        fund("wannafest", f"https://ft.test/{k}", f"Fest {k}") for k in kennungen])
    if stand:
        _stand_setzen(stand, "wannafest")


def namen(funde) -> list[str]:
    return sorted(f.name for f in funde)


class TestLetzterGuterStand:
    """Seite für Seite: Was heute nicht zu holen war, kommt aus dem letzten Lauf.

    Im Dezember 2026 lieferte festival-alarm an einem Tag 793 statt 1.391
    Festivals, festivalfinder.eu fiel mit einem einzigen 429 ganz aus.
    """

    def test_eine_seite_ohne_antwort_behaelt_ihren_datensatz(self, ordner):
        vorrat_anlegen("a", "b")
        funde, ergebnis = sammeln.funde_sammeln(netz_mit(["a"]), 2026, quellen=[Andere()])
        assert namen(funde) == ["Fest a", "Fest b"]
        assert ergebnis.frisch == {"wannafest": 1}
        assert ergebnis.uebernommen == {"wannafest": 1}
        assert ergebnis.funde == {"wannafest": 2}

    def test_uebernommene_behalten_ihr_datum(self, ordner):
        vorher = vor_tagen(14)
        vorrat_anlegen("a", "b", stand=vorher)
        for _ in range(2):                       # auch beim zweiten Mal
            netz = netz_mit(["a"])
            netz.geholt["ft.test"] = 1
            _, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Andere()])
            vorrat = schnappschuss.vorrat("wannafest")
            assert vorrat.stand == date.today().isoformat()
            b = next(f for f in vorrat.funde if f.name == "Fest b")
            assert vorrat.datum(b) == vorher
            assert ergebnis.aeltester == {"wannafest": vorher}

    def test_nach_acht_wochen_faellt_ein_datensatz_heraus(self, ordner):
        vorrat_anlegen("a", "b", stand=vor_tagen(schnappschuss.HOECHSTALTER_TAGE + 1))
        funde, ergebnis = sammeln.funde_sammeln(netz_mit(["a"]), 2026, quellen=[Andere()])
        assert namen(funde) == ["Fest a"]
        assert ergebnis.uebernommen == {}

    def test_ein_verfallener_stand_wird_benannt(self, ordner):
        alt = vor_tagen(schnappschuss.HOECHSTALTER_TAGE + 1)
        vorrat_anlegen("a", stand=alt)
        funde, ergebnis = sammeln.funde_sammeln(netz_mit([]), 2026, quellen=[Andere()])
        assert funde == []
        assert ergebnis.verfallen == {"wannafest": alt}
        assert ergebnis.mitgebracht == {}

    def test_was_es_nicht_mehr_gibt_kommt_nicht_wieder(self, ordner):
        class Weg(StillerAbrufer):
            def fetch(self, url, retries=3, pruefen=None):
                if url.endswith("/b"):
                    self.verschwunden.add(url)
                return super().fetch(url, retries, pruefen)

        vorrat_anlegen("a", "b")
        netz = Weg({"https://ft.test/a": "<html>x</html>"})
        funde, _ = sammeln.funde_sammeln(netz, 2026, quellen=[Andere()])
        assert namen(funde) == ["Fest a"]

    def test_was_die_robots_txt_verbietet_kommt_nicht_wieder(self, ordner):
        vorrat_anlegen("a", "b")
        netz = netz_mit(["a"])
        netz.verbietet = lambda url: url.endswith("/b")
        funde, _ = sammeln.funde_sammeln(netz, 2026, quellen=[Andere()])
        assert namen(funde) == ["Fest a"]

    def test_eine_beantwortete_seite_ohne_festival_kommt_nicht_wieder(self, ordner):
        """Die Seite kam, nur steht kein Festival mehr darauf: Das ist eine Antwort."""
        vorrat_anlegen("a", "b")
        funde, _ = sammeln.funde_sammeln(netz_mit(["a", "b"]), 2026,
                                         quellen=[Andere(leer=["b"])])
        assert namen(funde) == ["Fest a"]

    def test_eine_sperrseite_raeumt_den_stand_nicht_ab(self, ordner):
        """Kommt auf fast jeder Seite nichts Brauchbares, ist es eher eine
        Sperrseite mit Status 200 als ein leeres Verzeichnis."""
        vorrat_anlegen("a", "b", "c", "d")
        funde, _ = sammeln.funde_sammeln(netz_mit(["a", "b", "c", "d"]), 2026,
                                         quellen=[Andere(seiten="abcd", leer="bcd")])
        assert namen(funde) == ["Fest a", "Fest b", "Fest c", "Fest d"]

    def test_ein_teillauf_ergaenzt_nichts_und_legt_nichts_ab(self, ordner):
        vorrat_anlegen("a", "b", "c")
        funde, _ = sammeln.funde_sammeln(netz_mit(["a", "b", "c"]), 2026, limit=1,
                                         quellen=[Andere(seiten="abc")])
        assert len(funde) == 1
        assert len(schnappschuss.vorrat("wannafest").funde) == 3

    def test_der_stand_je_quelle_steht_im_ergebnis(self, ordner):
        netz = netz_mit(["a"])
        netz.geholt["ft.test"] = 1
        _, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Andere()])
        assert ergebnis.stand == {"wannafest": date.today().isoformat()}


class Liste(Quelle):
    """Eine Quelle, die alle ihre Festivals auf einmal nennt, wie festileaks."""

    name = "wannafest"
    startseite = "https://ft.test/"

    def __init__(self, *kennungen):
        self.kennungen = kennungen

    def sammeldatei(self, netz, seit):
        return [fund(self.name, f"https://ft.test/{k}", f"Fest {k}") for k in self.kennungen]


class TestSammelquelle:
    """Eine Liste ist die ganze Antwort ihrer Quelle — oder gar keine."""

    def test_was_nicht_mehr_darin_steht_geht(self, ordner):
        vorrat_anlegen("a", "b", "c")
        funde, ergebnis = sammeln.funde_sammeln(netz_mit([]), 2026, quellen=[Liste("a", "b")])
        assert namen(funde) == ["Fest a", "Fest b"]
        assert ergebnis.uebernommen == {}

    def test_eine_auffallend_kurze_liste_raeumt_den_stand_nicht_ab(self, ordner):
        vorrat_anlegen("a", "b", "c")
        funde, ergebnis = sammeln.funde_sammeln(netz_mit([]), 2026, quellen=[Liste("a")])
        assert namen(funde) == ["Fest a", "Fest b", "Fest c"]
        assert ergebnis.uebernommen == {"wannafest": 2}

    def test_festileaks_ohne_liste_behaelt_den_letzten_stand(self, ordner):
        (quelle,) = (q for q in alle() if q.name == "festileaks")
        schnappschuss.schreiben("festileaks", [
            fund("festileaks", "https://festileaks.com/festival/pitfest/2027/", "Pitfest")])
        netz = StillerAbrufer()                    # die Agenda antwortet nicht
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[quelle])
        assert len(netz.gefragt) == 1 and "/agenda-ajax/" in netz.gefragt[0]
        assert namen(funde) == ["Pitfest"]
        assert ergebnis.mitgebracht == {"festileaks": date.today().isoformat()}


class TestGescheiterteQuelle:
    """Hat eine Quelle ihre Übersicht umgebaut, scheitert ihr Leser schon daran,
    bevor er ein einziges Festival sieht. Bis Weihnachten 2026 wäre damit der
    ganze Lauf abgebrochen."""

    @pytest.mark.parametrize("stelle", ["sammeldatei", "adressen"])
    def test_ihr_stand_springt_ein_und_die_uebrigen_laufen_weiter(self, ordner, stelle):
        def umgebaut(self, netz, seit):
            raise KeyError("href")

        quelle = type("Umgebaut", (Quelle,), {"name": "wannafest", stelle: umgebaut})()
        vorrat_anlegen("c", stand=vor_tagen(7))
        netz = netz_mit(["a", "b"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[quelle, Verzeichnis()])
        assert namen(funde) == ["Fest a", "Fest b", "Fest c"]
        assert ergebnis.mitgebracht == {"wannafest": vor_tagen(7)}
        # Still darf das nicht bleiben
        assert ergebnis.parsefehler == {"wannafest": 1}
        assert netz.meldungen == ["wannafest: Lesen gescheitert: KeyError: 'href'"]
        (warnung,) = pruefung.rueckgriffe(ergebnis)
        assert warnung.startswith("wannafest: ließ sich nicht lesen")

    def test_ohne_stand_bleibt_sie_leer(self, ordner):
        class Umgebaut(Quelle):
            name = "wannafest"

            def adressen(self, netz, seit):
                raise KeyError("href")

        funde, ergebnis = sammeln.funde_sammeln(netz_mit([]), 2026, quellen=[Umgebaut()])
        assert funde == [] and ergebnis.funde == {"wannafest": 0}


class Selten(Andere):
    """Eine Quelle, die nur alle vier Wochen gefragt wird."""

    takt_tage = 25


class TestTakt:
    def test_solange_ihr_stand_gilt_wird_sie_nicht_gefragt(self, ordner):
        vorrat_anlegen("a", "b", stand=vor_tagen(3))
        netz = netz_mit(["a", "b"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Selten()])
        assert netz.gefragt == []
        assert namen(funde) == ["Fest a", "Fest b"]
        assert ergebnis.takt == {"wannafest": vor_tagen(3)}
        assert ergebnis.funde == {"wannafest": 2}

    def test_danach_wieder(self, ordner):
        vorrat_anlegen("a", "b", stand=vor_tagen(25))
        netz = netz_mit(["a", "b"])
        _, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Selten()])
        assert netz.gefragt
        assert ergebnis.takt == {}

    def test_ohne_stand_sofort(self, ordner):
        netz = netz_mit(["a"])
        sammeln.funde_sammeln(netz, 2026, quellen=[Selten()])
        assert netz.gefragt

    def test_ein_teillauf_fragt_trotzdem(self, ordner):
        vorrat_anlegen("a", stand=vor_tagen(3))
        netz = netz_mit(["a"])
        sammeln.funde_sammeln(netz, 2026, limit=1, quellen=[Selten()])
        assert netz.gefragt

    def test_festivism_hat_einen_takt(self):
        from festivalfinder.quellen.festivism import Festivism
        assert 0 < Festivism.takt_tage < 28


class Angehalten(Andere):
    """Eine Quelle, deren Seiten nicht mehr gelesen werden sollen."""

    angehalten = "der Betreiber bietet eine Schnittstelle an"


class TestAngehalten:
    def test_ihr_stand_bleibt_zu_sehen_gefragt_wird_sie_nicht(self, ordner):
        vorrat_anlegen("a", "b", stand=vor_tagen(3))
        netz = netz_mit(["a", "b"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Angehalten()])
        assert netz.gefragt == []
        assert namen(funde) == ["Fest a", "Fest b"]
        assert ergebnis.funde == {"wannafest": 2}
        assert ergebnis.stand == {"wannafest": vor_tagen(3)}
        # Kein Ausfall, also keine Warnung
        assert ergebnis.mitgebracht == {} and ergebnis.verfallen == {}
        assert pruefung.rueckgriffe(ergebnis) == []

    def test_auch_ein_teillauf_und_die_robots_txt_fragen_nicht(self, ordner, monkeypatch):
        vorrat_anlegen("a", stand=vor_tagen(3))
        netz = netz_mit(["a"])
        monkeypatch.setattr(netz, "verbietet",
                            lambda url: pytest.fail("holte die robots.txt"))
        funde, _ = sammeln.funde_sammeln(netz, 2026, limit=1, quellen=[Angehalten()])
        assert netz.gefragt == [] and namen(funde) == ["Fest a"]

    def test_nach_acht_wochen_geht_auch_sie(self, ordner):
        vorrat_anlegen("a", stand=vor_tagen(schnappschuss.HOECHSTALTER_TAGE + 1))
        netz = netz_mit(["a"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Angehalten()])
        assert funde == [] and netz.gefragt == []
        assert list(ergebnis.verfallen) == ["wannafest"]

    def test_festivalticker_steht_hier_und_zu_hause(self):
        """Ein Schalter für den Serverlauf, einer für den Heimlauf: Steht der
        eine, muss auch der andere stehen."""
        steht = {q.name for q in alle() if q.angehalten}
        assert "festivalticker" in steht
        assert not steht & set(schnappschuss.MITGEBEN)


class TestZugleich:
    """Alle Quellen sammeln zugleich.

    Nacheinander wartete jede auf die vorige — und festivalticker brauchte mit
    drei Sekunden Abstand gut 100 Minuten, in denen die übrigen Rechner nichts
    zu tun hatten.
    """

    def test_eine_langsame_quelle_haelt_die_andere_nicht_auf(self, ordner):
        durch = threading.Event()

        class Langsam(Verzeichnis):
            def adressen(self, netz, seit):
                # Nacheinander käme die andere Quelle erst danach dran
                assert durch.wait(timeout=10), "die zweite Quelle kam nicht dran"
                return super().adressen(netz, seit)

        class Schnell(Verzeichnis):
            name = "wannafest"

            def adressen(self, netz, seit):
                durch.set()
                return super().adressen(netz, seit)

        funde, ergebnis = sammeln.funde_sammeln(netz_mit(["a", "b"]), 2026,
                                                quellen=[Langsam(), Schnell()])
        assert len(funde) == 4
        # Im Bericht in der Reihenfolge der Quellen, nicht der Fertigstellung
        assert list(ergebnis.funde) == ["festivalticker", "wannafest"]


class Ruhend(Verzeichnis):
    """Eine Quelle, die ruht — und bei der Prüfung antwortet, wie man sie lässt."""

    ruht = "verlangt ein Zugangszeichen"

    def __init__(self, offen=None):
        super().__init__()
        self.offen = offen
        self.geprueft = 0

    def wieder_offen(self, netz, seit):
        self.geprueft += 1
        if isinstance(self.offen, Exception):
            raise self.offen
        return self.offen


class TestRuhendeQuelle:
    def test_sie_wird_nicht_gefragt_und_zaehlt_nicht(self, ordner):
        """Keine Anfrage, keine Null in den Funden — sonst stünde jeden Tag
        „kein einziger Fund" im Bericht, obwohl das Schweigen gewollt ist."""
        netz = netz_mit(["a", "b"])
        quelle = Ruhend(offen=True)
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[quelle],
                                                pruefen=False)
        assert funde == [] and netz.gefragt == [] and quelle.geprueft == 0
        assert ergebnis.ruhend == {"festivalticker": "verlangt ein Zugangszeichen"}
        assert "festivalticker" not in ergebnis.funde
        assert ergebnis.geprueft == {}

    def test_bei_der_pruefung_wird_nachgesehen(self, ordner):
        """Was die Prüfung bringt, fließt nicht in den Bestand."""
        quelle = Ruhend(offen=True)
        funde, ergebnis = sammeln.funde_sammeln(netz_mit(["a"]), 2026,
                                                quellen=[quelle], pruefen=True)
        assert quelle.geprueft == 1 and funde == []
        assert ergebnis.geprueft == {"festivalticker": True}

    def test_weiter_gesperrt_steht_auch_da(self, ordner):
        _, ergebnis = sammeln.funde_sammeln(netz_mit([]), 2026,
                                            quellen=[Ruhend(offen=False)],
                                            pruefen=True)
        assert ergebnis.geprueft == {"festivalticker": False}

    def test_ohne_erlaubnis_auch_bei_der_pruefung_still(self, ordner):
        """Quellen, deren Betreiber noch nicht zugestimmt haben, bekommen keine
        Anfrage, auch nicht im ersten Lauf eines Monats: Ihre Bedingungen
        verbieten das Abrufen ohne Erlaubnis, und eine Prüfung ist nichts
        anderes."""
        leser = {q.name: q for q in alle()}
        netz = StillerAbrufer()
        funde, ergebnis = sammeln.funde_sammeln(
            netz, 2026, quellen=[leser["technoairlines"], leser["thatfestivalsite"]],
            pruefen=True)
        assert funde == [] and netz.gefragt == []
        assert set(ergebnis.ruhend) == {"technoairlines", "thatfestivalsite"}
        assert ergebnis.geprueft == {}

    def test_eine_gescheiterte_pruefung_heisst_nicht_gesperrt(self, ordner):
        netz = netz_mit([])
        _, ergebnis = sammeln.funde_sammeln(
            netz, 2026, quellen=[Ruhend(offen=ValueError("kaputt"))], pruefen=True)
        assert ergebnis.geprueft == {}
        assert any("Prüfung gescheitert" in m for m in netz.meldungen)

    def test_ohne_angabe_prueft_der_erste_lauf_des_monats(self, ordner, tmp_path,
                                                         monkeypatch):
        """Takt ist die Chronik: Fehlt die Zeile des Monats, wird geprüft."""
        monkeypatch.setattr(chronik, "DATEI", tmp_path / "chronik.jsonl")
        quelle = Ruhend(offen=False)
        sammeln.funde_sammeln(netz_mit([]), 2026, quellen=[quelle])
        assert quelle.geprueft == 1

        chronik.nachtragen({"quellen": {}}, 0)
        sammeln.funde_sammeln(netz_mit([]), 2026, quellen=[quelle])
        assert quelle.geprueft == 1


def _stand_setzen(datum: str, quelle: str = "festivalticker") -> None:
    """Den abgelegten Stand künstlich altern lassen."""
    import gzip
    import json
    p = schnappschuss.datei(quelle)
    inhalt = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
    inhalt["stand"] = datum
    p.write_bytes(gzip.compress(json.dumps(inhalt).encode("utf-8")))
