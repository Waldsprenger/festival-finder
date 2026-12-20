"""Das Gedächtnis des Serverlaufs: packen, auspacken, zusammenführen.

Bis Dezember 2026 legte der Zwischenspeicher von GitHub Actions seine Dateien
beim Zurückholen über die des Projekts — auch über neuere. Geprüft wird hier,
dass jetzt der neuere Stand gewinnt, Ortskoordinaten zusammengelegt werden und
nichts aus dem Archiv außerhalb von `data/` landet.
"""

import gzip
import io
import json
import tarfile

import pytest

from festivalfinder import cli
from festivalfinder.werkzeug import gedaechtnis


def schreib(pfad, inhalt):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(inhalt), encoding="utf-8")


def stand_ablegen(daten, quelle, stand, records=()):
    p = daten / "schnappschuss" / f"{quelle}.json.gz"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(gzip.compress(json.dumps(
        {"quelle": quelle, "stand": stand, "records": list(records)}).encode("utf-8")))


def stand_von(daten, quelle):
    p = daten / "schnappschuss" / f"{quelle}.json.gz"
    return json.loads(gzip.decompress(p.read_bytes()))["stand"]


def lies(pfad):
    return json.loads(pfad.read_text(encoding="utf-8"))


@pytest.fixture
def server(tmp_path):
    """Der Lauf von letzter Woche: Er packt sein Gedächtnis."""
    daten = tmp_path / "server"
    schreib(daten / "festivals.json", [{"name": "Testival"}])
    schreib(daten / "preis_verlauf.json", {"a": {"erst": "20 €"}})
    schreib(daten / "geo.json", {"kiel|DE": {"lat": 54.3}, "ulm|DE": {"lat": 48.4}})
    stand_ablegen(daten, "wannafest", "2026-12-07")
    stand_ablegen(daten, "festivalticker", "2026-10-04")
    datei = tmp_path / "gedaechtnis.tar.gz"
    gedaechtnis.packen(datei, daten)
    return datei


class TestPackenUndAuspacken:
    def test_auf_einem_frischen_rechner_kommt_alles_zurueck(self, server, tmp_path):
        daten = tmp_path / "frisch"
        was = gedaechtnis.auspacken(server, daten)
        assert lies(daten / "festivals.json") == [{"name": "Testival"}]
        assert stand_von(daten, "wannafest") == "2026-12-07"
        assert was["festivals.json"] == "übernommen"
        # Das Inhaltsverzeichnis bleibt liegen: Es sagt, wie alt der Stand ist
        assert lies(daten / gedaechtnis.VERZEICHNIS)["stand"]

    def test_ein_neuerer_stand_hier_wird_nicht_ueberschrieben(self, server, tmp_path):
        daten = tmp_path / "hier"
        schreib(daten / "festivals.json", [{"name": "Neuer"}])
        schreib(daten / gedaechtnis.VERZEICHNIS, {"stand": "2999-01-01T00:00:00Z"})
        was = gedaechtnis.auspacken(server, daten)
        assert lies(daten / "festivals.json") == [{"name": "Neuer"}]
        assert was["festivals.json"] == "behalten"
        # Was hier fehlt, kommt trotzdem
        assert lies(daten / "preis_verlauf.json") == {"a": {"erst": "20 €"}}

    def test_ortskoordinaten_werden_zusammengelegt(self, server, tmp_path):
        """Jede fehlende kostet eine Anfrage bei Nominatim."""
        daten = tmp_path / "hier"
        schreib(daten / "geo.json", {"bonn|DE": {"lat": 50.7}, "kiel|DE": {"lat": 0}})
        gedaechtnis.auspacken(server, daten)
        geo = lies(daten / "geo.json")
        assert set(geo) == {"bonn|DE", "kiel|DE", "ulm|DE"}
        assert geo["kiel|DE"] == {"lat": 54.3}      # der neuere Stand gewinnt

    def test_der_neuere_stand_einer_quelle_gewinnt(self, server, tmp_path):
        """Den Stand von festivalticker schreibt ein Lauf von zu Hause ins
        Projekt — der ältere aus dem Zwischenspeicher darf ihn nicht schlagen."""
        daten = tmp_path / "hier"
        stand_ablegen(daten, "festivalticker", "2026-12-14")
        stand_ablegen(daten, "wannafest", "2026-11-30")
        gedaechtnis.auspacken(server, daten)
        assert stand_von(daten, "festivalticker") == "2026-12-14"
        assert stand_von(daten, "wannafest") == "2026-12-07"


class TestAbgeschalteteQuellen:
    """Im Dezember 2026 baten drei Betreiber, ihre Daten zu löschen. Der Stand
    einer Quelle, die ruht oder entfernt ist, reist deshalb nicht mehr mit."""

    def test_ihr_stand_wird_nicht_gepackt(self, tmp_path):
        daten = tmp_path / "server"
        stand_ablegen(daten, "wannafest", "2026-12-07")
        stand_ablegen(daten, "entfernt", "2026-12-07")
        stand_ablegen(daten, "festivalflyer", "2026-12-07")    # ruht
        verzeichnis = gedaechtnis.packen(tmp_path / "g.tar.gz", daten)
        assert verzeichnis["dateien"] == ["schnappschuss/wannafest.json.gz"]

    def test_ein_altes_archiv_gibt_ihn_nicht_heraus(self, tmp_path):
        daten = tmp_path / "server"
        stand_ablegen(daten, "wannafest", "2026-12-07")
        stand_ablegen(daten, "entfernt", "2026-12-07")
        datei = tmp_path / "g.tar.gz"
        gedaechtnis.packen(datei, daten, quellen={"wannafest", "entfernt"})
        hier = tmp_path / "hier"
        was = gedaechtnis.auspacken(datei, hier)
        assert was["schnappschuss/entfernt.json.gz"] == "verworfen"
        assert not (hier / "schnappschuss" / "entfernt.json.gz").exists()
        assert stand_von(hier, "wannafest") == "2026-12-07"

    def test_laufende_quellen(self):
        laufend = gedaechtnis.laufende_quellen()
        assert "festivalticker" in laufend
        assert not laufend & {"festivalflyer", "festapp", "jambase", "festivalnetworks"}


def archiv(pfad, eintraege: dict[str, bytes]):
    with tarfile.open(pfad, "w:gz") as tar:
        for name, roh in eintraege.items():
            info = tarfile.TarInfo(name)
            info.size = len(roh)
            tar.addfile(info, io.BytesIO(roh))


class TestVorsicht:
    def test_nichts_landet_ausserhalb_von_data(self, tmp_path):
        daten = tmp_path / "data"
        datei = tmp_path / "boese.tar.gz"
        archiv(datei, {"../boese.json": b"{}", "skript.py": b"print(1)",
                       "schnappschuss/../../x.json.gz": b"",
                       "festivals.json": b"[]"})
        was = gedaechtnis.auspacken(datei, daten)
        assert set(was) == {"festivals.json"}
        assert not (tmp_path / "boese.json").exists()
        assert not (daten / "skript.py").exists()

    def test_eine_halbe_datei_bleibt_draussen(self, tmp_path):
        daten = tmp_path / "data"
        schreib(daten / "festivals.json", [{"name": "Heil"}])
        datei = tmp_path / "halb.tar.gz"
        archiv(datei, {gedaechtnis.VERZEICHNIS: b'{"stand": "2999-01-01T00:00:00Z"}',
                       "festivals.json": b'[{"name": "Hal'})
        assert gedaechtnis.auspacken(datei, daten) == {"festivals.json": "unlesbar"}
        assert lies(daten / "festivals.json") == [{"name": "Heil"}]


class TestBefehl:
    def test_ohne_gedaechtnis_gilt_was_da_ist(self, tmp_path, capsys):
        assert cli.main(["gedaechtnis", "auspacken", str(tmp_path / "fehlt.tar.gz")]) == 0
        assert "es gilt, was da ist" in capsys.readouterr().out

    def test_falscher_aufruf(self):
        assert cli.main(["gedaechtnis", "irgendwas"]) == 2

    def test_ein_kaputtes_archiv_ist_ein_fehler_kein_absturz(self, tmp_path):
        datei = tmp_path / "kaputt.tar.gz"
        datei.write_bytes(b"kein archiv")
        assert cli.main(["gedaechtnis", "auspacken", str(datei)]) == 1
