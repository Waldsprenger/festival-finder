"""Der Ablauf des Sammellaufs — nicht die Kunst der einzelnen Quelle.

Geprüft wird hier, was `sammeln.py` selbst entscheidet: dass ein Parsefehler
das Festival kostet und nicht den Lauf, dass eine schweigende oder umgebaute
Quelle ihren mitgebrachten Stand bekommt — und dass ein Lauf, der jede Seite
von der Platte nimmt, diesen Stand nicht neu datiert. Dazu, Seite für Seite,
wann ein Datensatz aus einem früheren Lauf einspringen darf und wann nicht mehr,
und woran zu merken ist, dass eine Quelle zwar antwortet, aber nichts Brauchbares.
"""

import gzip
import json
import threading
from datetime import date, timedelta

import pytest

from festivalfinder import pruefung, sammeln
from festivalfinder.kern.fund import fund
from festivalfinder.quellen import Quelle, alle
from festivalfinder.werkzeug import chronik, schnappschuss

from .conftest import StillerAbrufer

#: Ein heiler Stand, gepackt — zum Abschneiden und Verdrehen
GANZ = gzip.compress(json.dumps({"quelle": "wannafest", "stand": "2026-12-01", "records": [
    {"quelle": "wannafest", "url": f"https://ft.test/{i}", "name": f"Fest {i}"}
    for i in range(50)]}).encode("utf-8"))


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


def vor_tagen(tage: int) -> str:
    return (date.today() - timedelta(days=tage)).isoformat()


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
        _stand_setzen(vor_tagen(7))
        netz = netz_mit([])                        # keine Seite antwortet
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026,
                                                quellen=[Verzeichnis()])
        assert [f.name for f in funde] == ["Fest alt"]
        assert ergebnis.mitgebracht == {"festivalticker": vor_tagen(7)}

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


def vorrat_anlegen(*kennungen: str, stand: str = "", **angaben) -> None:
    """Der Stand vom letzten Lauf, also von vor einer Woche."""
    schnappschuss.schreiben("wannafest", [
        fund("wannafest", f"https://ft.test/{k}", f"Fest {k}", **angaben)
        for k in kennungen])
    _stand_setzen(stand or vor_tagen(7), "wannafest")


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
        _stand_setzen(vor_tagen(7), "festileaks")
        netz = StillerAbrufer()                    # die Agenda antwortet nicht
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[quelle])
        assert len(netz.gefragt) == 1 and "/agenda-ajax/" in netz.gefragt[0]
        assert namen(funde) == ["Pitfest"]
        assert ergebnis.mitgebracht == {"festileaks": vor_tagen(7)}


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

    def test_auch_ein_unerwarteter_fehler_kostet_nur_seine_quelle(self, ordner, monkeypatch):
        def bricht(name):
            if name == "wannafest":
                raise RuntimeError("Platte weg")
            return schnappschuss.Vorrat()

        monkeypatch.setattr(schnappschuss, "vorrat", bricht)
        netz = netz_mit(["a", "b"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Andere(), Verzeichnis()])
        assert {f.quelle for f in funde} == {"festivalticker"} and len(funde) == 2
        assert ergebnis.funde == {"wannafest": 0, "festivalticker": 2}
        assert any("Platte weg" in m for m in netz.meldungen)

    def test_laesst_sich_der_stand_nicht_ablegen_bleiben_die_funde(self, ordner, monkeypatch):
        def voll(*args, **kw):
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(schnappschuss, "schreiben", voll)
        netz = netz_mit(["a", "b"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Andere()])
        assert namen(funde) == ["Fest a", "Fest b"]
        assert ergebnis.parsefehler == {}
        assert any("Stand nicht abgelegt" in m for m in netz.meldungen)

    @pytest.mark.parametrize("inhalt", [
        b"", b"kein gzip", GANZ[:60], GANZ[:20] + b"\xff\x07\xff" + GANZ[23:],
        gzip.compress(b'{"records": [{"quelle"'), gzip.compress(b'["keine", "Quelle"]')])
    def test_ein_beschaedigter_stand_kostet_nur_sich_selbst(self, ordner, inhalt):
        """Vorher brach das Lesen ab, bevor die Quelle gefragt wurde — und zwar
        in jeder Woche wieder, denn die Datei blieb liegen."""
        vorrat_anlegen("a", "b", "c")
        schnappschuss.datei("wannafest").write_bytes(inhalt)
        netz = netz_mit(["a", "b"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Andere()])
        assert namen(funde) == ["Fest a", "Fest b"]
        assert any("ist nicht lesbar" in m for m in netz.meldungen)
        # … und der nächste Lauf findet wieder einen heilen
        assert len(schnappschuss.vorrat("wannafest").funde) == 2


class TestJahreswechsel:
    """Am 4. Januar 2027 springt der Jahrgang weiter. Mehrere Quellen werden
    dann nach dem Vorjahr nicht mehr gefragt, und was nicht gefragt wurde, ist
    nicht ausgefallen."""

    @pytest.mark.parametrize("von,bis,jahr,alt", [
        (date(2026, 7, 1), date(2026, 7, 3), "", True),
        (date(2026, 12, 30), date(2027, 1, 1), "", False),     # endet im neuen Jahr
        (date(2027, 7, 1), None, "", False),
        (None, None, "2026", True),                            # nur der Jahrgang genannt
        (None, None, "2027", False),
        (None, None, "", False),                               # gar nichts: weiter offen
    ])
    def test_was_zum_alten_jahrgang_gehoert(self, von, bis, jahr, alt):
        f = fund("wannafest", "https://ft.test/x", "Fest", von=von, bis=bis, jahr=jahr)
        assert sammeln.vorbei(f, 2027) is alt
        assert sammeln.vorbei(f, 2026) is False

    def test_der_vorjahrgang_ist_nicht_ausgefallen(self, ordner):
        """Sonst stünden von Januar bis in den Herbst „1.785 von 3.625
        Datensätzen aus früheren Läufen" im Issue."""
        alt = [fund("wannafest", f"https://ft.test/alt{i}", f"Alt {i}",
                    von=date(2026, 7, 1)) for i in range(20)]
        neu = [fund("wannafest", f"https://ft.test/{k}", f"Fest {k}",
                    von=date(2027, 7, 1)) for k in "ab"]
        schnappschuss.schreiben("wannafest", alt + neu)
        _stand_setzen(vor_tagen(7), "wannafest")
        netz = netz_mit(["a", "b"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2027, quellen=[Andere()])
        assert namen(funde) == ["Fest a", "Fest b"]
        assert ergebnis.uebernommen == {} and ergebnis.ungenannt == {}
        assert pruefung.rueckgriffe(ergebnis) == []
        # Gefragt wurde auch keine der alten Adressen
        assert not [u for u in netz.gefragt if "alt" in u]

    def test_antworten_gelten_auch_wenn_der_jahrgang_klein_ist(self, ordner):
        """Gemessen an 23 Festivals wären zwei Funde verdächtig wenig, gemessen
        an den drei des neuen Jahrgangs nicht: Die leere Seite c ist eine Antwort."""
        alt = [fund("wannafest", f"https://ft.test/alt{i}", f"Alt {i}",
                    von=date(2026, 7, 1)) for i in range(20)]
        neu = [fund("wannafest", f"https://ft.test/{k}", f"Fest {k}",
                    von=date(2027, 7, 1)) for k in "abc"]
        schnappschuss.schreiben("wannafest", alt + neu)
        _stand_setzen(vor_tagen(7), "wannafest")
        funde, _ = sammeln.funde_sammeln(netz_mit("abc"), 2027,
                                         quellen=[Andere("abc", leer="c")])
        assert namen(funde) == ["Fest a", "Fest b"]


class Neutral(Andere):
    """Liest, was auf der Seite steht: `Name|Termin`."""

    def ganz(self, html):
        return True

    def lesen(self, netz, url, html):
        name, _, tag = html.partition("|")
        return fund(self.name, url, name, von=date.fromisoformat(tag) if tag else None)


def viele(n: int, zeile) -> StillerAbrufer:
    return StillerAbrufer({f"https://ft.test/{i}": zeile(i) for i in range(n)})


class TestSeitenOhneAntwort:
    """Was der Abrufer über eine Seite weiß, entscheidet über ihr Festival."""

    def test_eine_halbe_seite_ist_keine_antwort(self, ordner):
        vorrat_anlegen("a", "b")
        netz = StillerAbrufer({"https://ft.test/a": "<html>x</html>",
                               "https://ft.test/b": "<html><body>abgeschn"})
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Andere(["a", "b"])])
        assert namen(funde) == ["Fest a", "Fest b"]
        assert ergebnis.frisch == {"wannafest": 1}
        assert ergebnis.uebernommen == {"wannafest": 1}

    def test_wer_auf_eine_andere_seite_der_quelle_umzieht_steht_nicht_doppelt_da(self, ordner):
        """Die Quelle hat „a" in „b" aufgehen lassen; ihre Übersicht nennt noch
        beide, oder nur noch „b"."""
        for uebersicht in (["a", "b"], ["b"]):
            vorrat_anlegen("a", "b")
            netz = netz_mit(["a", "b"])
            netz.umgezogen = {"https://ft.test/a": "https://ft.test/b"}
            funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Andere(uebersicht)])
            assert namen(funde) == ["Fest b"], uebersicht
            assert ergebnis.uebernommen == {}

    def test_wer_an_eine_neue_adresse_zieht_bleibt(self, ordner):
        vorrat_anlegen("a")
        netz = netz_mit(["a"])
        netz.umgezogen = {"https://ft.test/a": "https://ft.test/festival/a"}
        funde, _ = sammeln.funde_sammeln(netz, 2026, quellen=[Andere(["a"])])
        assert namen(funde) == ["Fest a"]

    def test_was_nichts_hergab_wird_naechstes_mal_wirklich_geholt(self, ordner):
        """Ein unlesbares Datenblatt und eine Seite, auf der plötzlich nichts
        mehr steht: Beide lägen sonst als „unverändert" im Speicher."""
        class Stumm(Andere):
            def lesen(self, netz, url, html):
                return None if url.endswith("/stumm") else super().lesen(netz, url, html)

        vorrat_anlegen("a", "kaputt", "stumm")
        netz = netz_mit(["a", "kaputt", "stumm"])
        gemerkt = []
        netz.nicht_vertrauen = gemerkt.extend
        sammeln.funde_sammeln(netz, 2026, quellen=[Stumm(["a", "kaputt", "stumm"],
                                                         kaputt=["kaputt"])])
        assert sorted(gemerkt) == ["https://ft.test/kaputt", "https://ft.test/stumm"]


class TestAntwortOhneInhalt:
    """Die Quelle antwortet mit „200 OK", aber nicht mit ihren Festivals."""

    BALD = (date.today() + timedelta(days=60)).isoformat()

    def test_ueberall_dieselbe_seite(self, ordner):
        """Eine Wartungsseite unter jeder Adresse: 30 Funde wie immer, alle
        gleichen Namens. Der letzte gute Stand darf ihnen nicht weichen."""
        vorrat_anlegen(*map(str, range(30)))
        netz = viele(30, lambda i: "Wartungsarbeiten")
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Neutral(range(30))])
        assert {f.name for f in funde} == {f"Fest {i}" for i in range(30)}
        assert ergebnis.parsefehler == {"wannafest": 30}
        assert any("Wartungsarbeiten" in m for m in netz.meldungen)
        assert {f.name for f in schnappschuss.vorrat("wannafest").funde} == {
            f"Fest {i}" for i in range(30)}
        assert pruefung.rueckgriffe(ergebnis)

    def test_nur_auf_einem_teil_der_seiten(self, ordner):
        vorrat_anlegen(*map(str, range(40)))
        netz = viele(40, lambda i: "Fehler" if i < 12 else f"Fest {i}")
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Neutral(range(40))])
        assert {f.name for f in funde} == {f"Fest {i}" for i in range(40)}
        assert ergebnis.uebernommen == {"wannafest": 12}

    def test_ein_oktoberfest_gibt_es_in_vielen_staedten(self, ordner):
        """Hießen sie schon beim letzten Mal so, ist nichts passiert."""
        schnappschuss.schreiben("wannafest", [
            fund("wannafest", f"https://ft.test/{i}", "Oktoberfest 2026") for i in range(12)])
        _stand_setzen(vor_tagen(7), "wannafest")
        netz = viele(12, lambda i: "Oktoberfest")
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Neutral(range(12))])
        assert len(funde) == 12 and ergebnis.parsefehler == {}
        assert {f.name for f in funde} == {"Oktoberfest"}

    def test_die_termine_sind_verschwunden(self, ordner):
        """Schreibt die Quelle ihr Datum anders, kommen alle Festivals an, nur
        ohne Termin — und fielen damit lautlos aus jeder Suche."""
        vorrat_anlegen(*map(str, range(30)), von=date.fromisoformat(self.BALD))
        netz = viele(30, lambda i: f"Fest {i}")
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Neutral(range(30))])
        assert all(f.von for f in funde) and len(funde) == 30
        assert ergebnis.mitgebracht == {"wannafest": vor_tagen(7)}
        assert all(f.von for f in schnappschuss.vorrat("wannafest").funde)
        assert any("nur noch bei 0 einen" in m for m in netz.meldungen)
        (warnung,) = pruefung.rueckgriffe(ergebnis)
        assert warnung.startswith("wannafest: ließ sich nicht lesen")

    def test_ein_paar_verschobene_festivals_sind_kein_umbau(self, ordner):
        vorrat_anlegen(*map(str, range(30)), von=date.fromisoformat(self.BALD))
        netz = viele(30, lambda i: f"Fest {i}" + (f"|{self.BALD}" if i > 9 else ""))
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Neutral(range(30))])
        assert sum(1 for f in funde if f.von) == 20
        assert ergebnis.mitgebracht == {}

    def test_ein_termin_der_vorbei_ist_darf_gehen(self, ordner):
        """festivalabroad nimmt ihn weg, sobald das Fest vorüber ist."""
        vorrat_anlegen(*map(str, range(30)), von=date.today() - timedelta(days=3))
        netz = viele(30, lambda i: f"Fest {i}")
        funde, ergebnis = sammeln.funde_sammeln(netz, 2020, quellen=[Neutral(range(30))])
        assert not any(f.von for f in funde) and ergebnis.mitgebracht == {}

    def test_viele_verstummte_seiten_auf_einmal_sind_keine_antwort(self, ordner):
        """Ein Drittel der Seiten kommt ohne Festival: Vor Weihnachten 2026 war
        das eine Antwort, und die 40 Festivals waren weg."""
        kennungen = [str(i) for i in range(120)]
        vorrat_anlegen(*kennungen)
        funde, ergebnis = sammeln.funde_sammeln(
            netz_mit(kennungen), 2026, quellen=[Andere(kennungen, leer=kennungen[:40])])
        assert len(funde) == 120 and ergebnis.uebernommen == {"wannafest": 40}
        assert ergebnis.seiten == {"wannafest": 120}
        assert ergebnis.ohne_fund == {"wannafest": 40}


class TestNichtMehrGenannt:
    """Was eine Übersicht nicht mehr nennt, wird einzeln gefragt."""

    def test_eine_404_nimmt_es_sofort_heraus(self, ordner):
        """Ein zurückgezogenes Festival blieb sonst bis zu acht Wochen stehen."""
        class Weg(StillerAbrufer):
            def fetch(self, url, retries=3, pruefen=None):
                if url.endswith("/z"):
                    self.verschwunden.add(url)
                return super().fetch(url, retries, pruefen)

        vorrat_anlegen("a", "b", "z")
        netz = Weg({"https://ft.test/a": "x", "https://ft.test/b": "x"})
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Andere()])
        assert namen(funde) == ["Fest a", "Fest b"]
        assert "https://ft.test/z" in netz.gefragt
        assert ergebnis.ungenannt == {"wannafest": 1}

    def test_eine_seite_die_es_noch_gibt_bleibt(self, ordner):
        vorrat_anlegen("a", "b", "z")
        funde, ergebnis = sammeln.funde_sammeln(netz_mit("abz"), 2026, quellen=[Andere()])
        assert namen(funde) == ["Fest a", "Fest b", "Fest z"]
        assert ergebnis.uebernommen == {}

    def test_was_vorbei_ist_wird_nicht_mehr_gefragt(self, ordner):
        vorrat_anlegen("a", "z", von=date.today() - timedelta(days=3))
        netz = netz_mit("az")
        _, ergebnis = sammeln.funde_sammeln(netz, 2020, quellen=[Andere()])
        assert not [u for u in netz.gefragt if u.endswith("/z")]
        assert ergebnis.ungenannt == {}

    def test_nennt_sie_gar_nichts_wird_auch_nichts_einzeln_gefragt(self, ordner):
        """Dann ist die Übersicht selbst ausgefallen."""
        vorrat_anlegen("a", "b")
        netz = netz_mit("ab")
        funde, ergebnis = sammeln.funde_sammeln(netz, 2026, quellen=[Andere(seiten=())])
        assert netz.gefragt == [] and namen(funde) == ["Fest a", "Fest b"]
        assert ergebnis.mitgebracht == {"wannafest": vor_tagen(7)}


class Selten(Andere):
    """Eine Quelle, die nur alle vier Wochen gefragt wird."""

    takt_tage = 25


#: Der Jahrgang, nach dem ein gewöhnlicher Lauf fragt — ein früherer holt das Archiv
DIESES_JAHR = date.today().year


class TestTakt:
    def test_solange_ihr_stand_gilt_wird_sie_nicht_gefragt(self, ordner):
        vorrat_anlegen("a", "b", stand=vor_tagen(3))
        netz = netz_mit(["a", "b"])
        funde, ergebnis = sammeln.funde_sammeln(netz, DIESES_JAHR, quellen=[Selten()])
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

    def test_ohne_eigene_angabe_hoechstens_einmal_je_woche(self, ordner):
        """So ist es den Betreibern zugesagt. Bis Weihnachten 2026 fragte jeder
        Handlauf alle Quellen noch einmal, und das README riet sogar dazu."""
        vorrat_anlegen("a", "b", stand=vor_tagen(5))
        netz = netz_mit(["a", "b"])
        funde, ergebnis = sammeln.funde_sammeln(netz, DIESES_JAHR, quellen=[Andere()])
        assert netz.gefragt == [] and namen(funde) == ["Fest a", "Fest b"]
        assert ergebnis.takt == {"wannafest": vor_tagen(5)}
        assert pruefung.rueckgriffe(ergebnis) == []

        vorrat_anlegen("a", "b", stand=vor_tagen(6))        # der nächste Montag
        sammeln.funde_sammeln(netz, DIESES_JAHR, quellen=[Andere()])
        assert len(netz.gefragt) == 2

    def test_wer_das_archiv_holt_fragt_nur_nach_dem_was_fehlt(self, ordner):
        """`--since 2006` will Jahrgänge, die im Stand nicht stehen."""
        vorrat_anlegen("a", "b", stand=vor_tagen(2))
        netz = netz_mit(["a", "b", "von2006"])
        funde, ergebnis = sammeln.funde_sammeln(netz, 2006, quellen=[Andere(["a", "b", "von2006"])])
        assert netz.gefragt == ["https://ft.test/von2006"]
        assert namen(funde) == ["Fest a", "Fest b", "Fest von2006"]
        assert ergebnis.takt == {} and ergebnis.uebernommen == {}

    def test_auch_eine_liste_wartet(self, ordner):
        class Gefragt(Liste):
            def sammeldatei(self, netz, seit):
                pytest.fail("wurde gefragt")

        vorrat_anlegen("a", stand=vor_tagen(2))
        funde, _ = sammeln.funde_sammeln(netz_mit([]), DIESES_JAHR, quellen=[Gefragt()])
        assert namen(funde) == ["Fest a"]

    def test_nach_einem_halben_abruf_kommt_der_rest_dran(self, ordner):
        """Lief die Frist ab, trug der Stand trotzdem das Datum von heute, und
        eine Quelle mit vier Wochen Takt ließ den Rest so lange liegen."""
        schnappschuss.schreiben("wannafest", [
            fund("wannafest", f"https://ft.test/{k}", f"Alt {k}") for k in "abcd"],
            gelesen={f"https://ft.test/{k}": vor_tagen(30) for k in "cd"})
        netz = netz_mit("abcd")
        netz.geholt["ft.test"] = 1
        funde, ergebnis = sammeln.funde_sammeln(netz, DIESES_JAHR, quellen=[Selten("abcd")])
        assert sorted(netz.gefragt) == ["https://ft.test/c", "https://ft.test/d"]
        assert namen(funde) == ["Alt a", "Alt b", "Fest c", "Fest d"]
        assert ergebnis.uebernommen == {} and ergebnis.takt == {}
        assert ergebnis.funde == {"wannafest": 4}
        # Jeder Datensatz behält das Datum, an dem er gelesen wurde
        vorrat = schnappschuss.vorrat("wannafest")
        assert {vorrat.datum(f) for f in vorrat.funde} == {date.today().isoformat()}

    def test_ein_paar_liegen_gebliebene_warten(self, ordner):
        """Fünf von hundert Seiten antworten nie auf Anhieb."""
        kennungen = [str(i) for i in range(100)]
        schnappschuss.schreiben("wannafest", [
            fund("wannafest", f"https://ft.test/{k}", f"Fest {k}") for k in kennungen],
            gelesen={f"https://ft.test/{k}": vor_tagen(30) for k in kennungen[:5]})
        netz = netz_mit(kennungen)
        funde, ergebnis = sammeln.funde_sammeln(netz, DIESES_JAHR, quellen=[Selten(kennungen)])
        assert netz.gefragt == [] and len(funde) == 100
        assert ergebnis.takt == {"wannafest": date.today().isoformat()}

    def test_offline_gilt_kein_takt(self, ordner):
        """`--offline` liest die gespeicherten Seiten mit den Lesern von heute."""
        vorrat_anlegen("a", stand=vor_tagen(1))
        netz = netz_mit(["a"])
        netz.offline = True
        sammeln.funde_sammeln(netz, 2026, quellen=[Andere("a")])
        assert netz.gefragt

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
    p = schnappschuss.datei(quelle)
    inhalt = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
    inhalt["stand"] = datum
    p.write_bytes(gzip.compress(json.dumps(inhalt).encode("utf-8")))
