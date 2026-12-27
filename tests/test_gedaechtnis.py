"""Das Gedächtnis des Serverlaufs: packen, auspacken, zusammenführen.

Bis Dezember 2026 legte der Zwischenspeicher von GitHub Actions seine Dateien
beim Zurückholen über die des Projekts — auch über neuere. Geprüft wird hier,
dass jetzt der neuere Stand gewinnt, Ortskoordinaten zusammengelegt werden und
nichts aus dem Archiv außerhalb von `data/` landet.
"""

import gzip
import io
import json
import os
import shutil
import tarfile
from collections import defaultdict
from datetime import datetime, timezone
from subprocess import CompletedProcess

import pytest

from festivalfinder import cli
from festivalfinder.kern.festival import Festival
from festivalfinder.netz.abrufer import ZETTEL
from festivalfinder.werkzeug import (gazetteer, gedaechtnis, meldung, neuheiten, preisverlauf,
                                     weltkarte)


@pytest.fixture(autouse=True)
def eigener_seitencache(tmp_path, monkeypatch):
    """Das Packen räumt den Seitencache — hier nie den echten."""
    (tmp_path / "cache").mkdir()
    monkeypatch.setattr(cli, "CACHE", tmp_path / "cache")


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
        """Den Stand von festivalticker schrieb bis zum 24. Dezember 2026 ein
        Lauf von zu Hause ins Projekt — der ältere aus dem Zwischenspeicher
        durfte ihn nicht schlagen."""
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


def preis(erst, aktuell, seit="2026-09-01", stand="2026-12-21"):
    return {"erst": erst, "seit": seit, "aktuell": aktuell, "stand": stand}


@pytest.fixture
def spuren(tmp_path):
    """Verläufe und Bestand nach dem Lauf vom 21. Dezember 2026, dem ersten
    ohne festapp, festivalnetworks und jambase."""
    daten = tmp_path / "data"
    schreib(daten / "preis_verlauf.json", {
        "nur-bei-festapp": preis("ab EUR 40,00", "ab EUR 40,00", stand="2026-12-14"),
        "festapp-start": preis("ab EUR 35,80", "VVK 39 €"),
        "fn-start": preis("ca. 120 €", "VVK 130 €"),
        "jambase-start": preis("Eintritt frei", "VVK 10 €"),
        "leere-waehrung": preis("ab 9,90", "VVK 12 €"),
        "unveraendert": preis("ab EUR 50,00", "ab EUR 50,00"),
        "andere-schreibweise": preis("VVK ab 35,30 € - Tickets kaufen", "VVK 31 €"),
        "erst-seit-ihrem-ende": preis("ab EUR 20,00", "ab EUR 25,00", seit="2026-12-21"),
    })
    schreib(daten / "bestand_verlauf.json", {
        "beginn": "2026-08-23", "stand": "2026-12-21", "feste": {
            "nur-bei-jambase": {"seit": "2026-09-01", "stand": "2026-11-30",
                                "bands": {"Band A": "2026-09-01"}},
            "noch-da": {"seit": "2026-09-01", "stand": "2026-12-21",
                        "bands": {"Band B": "2026-10-05"}}}})
    schreib(daten / "festivals.json", [
        {"name": "Stadtpark", "price": "VVK 39 €",
         "price_start": "ab EUR 35,80", "price_start_seit": "2026-09-01"},
        {"name": "Zeltspektakel", "price": "VVK 31 €",
         "price_start": "VVK ab 35,30 € - Tickets kaufen", "price_start_seit": "2026-08-21"},
        {"name": "Neu beobachtet", "price": "ab EUR 25,00",
         "price_start": "ab EUR 20,00", "price_start_seit": "2026-12-21"},
        {"name": "Ohne Startpreis", "price": "", "price_start": "", "price_start_seit": ""}])
    return daten


class TestSpurenTilgen:
    """Die Verläufe behalten ein verschwundenes Festival zwei Monate und den
    ersten Preis, solange es besteht. Was davon von den drei Quellen stammen
    kann, geht — einmal, beim nächsten Packen oder Auspacken."""

    def test_preisverlauf(self, spuren):
        weg = gedaechtnis.spuren_tilgen(spuren)
        assert set(lies(spuren / "preis_verlauf.json")) == {
            "andere-schreibweise", "erst-seit-ihrem-ende"}
        assert weg["preis_verlauf.json"] == 6

    def test_auch_nach_einer_preisaenderung_findet_es_nichts(self, tmp_path, monkeypatch):
        """Ein Preis, der am 21. Dezember noch derselbe war, geht gleich mit —
        nicht erst, wenn er sich ändert und die Seite schon gebaut ist."""
        daten = tmp_path / "data"
        monkeypatch.setattr(preisverlauf, "DATEI", daten / "preis_verlauf.json")
        f = Festival(name="Testival", jahr="2026", stadt="Kiel", preis="ab EUR 50,00")
        schreib(daten / "preis_verlauf.json",
                {f.kennung: preis("ab EUR 50,00", "ab EUR 50,00")})
        assert gedaechtnis.spuren_tilgen(daten) == {"preis_verlauf.json": 1}
        preisverlauf.verfolgen([f], heute="2026-12-28")
        teurer = Festival(name="Testival", jahr="2026", stadt="Kiel", preis="ab EUR 55,00")
        preisverlauf.verfolgen([teurer], heute="2027-01-04")
        assert (teurer.preis_start, teurer.preis_start_seit) == ("ab EUR 50,00", "2026-12-28")
        schreib(daten / "festivals.json", [teurer.als_json()])
        assert gedaechtnis.spuren_tilgen(daten) == {}

    def test_ein_gedaechtnis_von_vorher_beginnt_neu(self, tmp_path, monkeypatch):
        """Käme ein Gedächtnis von vor dem 21. Dezember zurück, ginge jeder
        Eintrag — mit dem alten Beginn wäre danach jedes Festival neu."""
        daten = tmp_path / "data"
        schreib(daten / "bestand_verlauf.json", {
            "beginn": "2026-08-23", "stand": "2026-12-14", "feste": {
                "testival|2026|kiel": {"seit": "2026-09-01", "stand": "2026-12-14",
                                       "bands": {}},
                "nur-bei-festapp": {"seit": "2026-10-01", "stand": "2026-12-14",
                                    "bands": {}}}})
        assert gedaechtnis.spuren_tilgen(daten) == {"bestand_verlauf.json": 2}
        assert not (daten / "bestand_verlauf.json").exists()
        monkeypatch.setattr(neuheiten, "DATEI", daten / "bestand_verlauf.json")
        zahlen = neuheiten.verfolgen([Festival(name="Testival", jahr="2026", stadt="Kiel")],
                                     heute="2026-12-28")
        assert zahlen["festivals"] == 0

    def test_bestandsverlauf_mit_lineup(self, spuren):
        gedaechtnis.spuren_tilgen(spuren)
        zustand = lies(spuren / "bestand_verlauf.json")
        assert set(zustand["feste"]) == {"noch-da"}
        assert (zustand["beginn"], zustand["stand"]) == ("2026-08-23", "2026-12-21")

    def test_startpreise_im_bestand(self, spuren):
        gedaechtnis.spuren_tilgen(spuren)
        start = {d["name"]: (d["price_start"], d["price_start_seit"])
                 for d in lies(spuren / "festivals.json")}
        assert start["Stadtpark"] == ("", "")
        assert start["Zeltspektakel"] == ("VVK ab 35,30 € - Tickets kaufen", "2026-08-21")
        assert start["Neu beobachtet"] == ("ab EUR 20,00", "2026-12-21")
        assert lies(spuren / "festivals.json")[0]["price"] == "VVK 39 €"

    def test_beim_zweiten_mal_findet_es_nichts(self, spuren):
        assert gedaechtnis.spuren_tilgen(spuren) == {
            "preis_verlauf.json": 6, "bestand_verlauf.json": 1, "festivals.json": 1}
        vorher = {p.name: p.read_bytes() for p in spuren.iterdir()}
        assert gedaechtnis.spuren_tilgen(spuren) == {}
        assert {p.name: p.read_bytes() for p in spuren.iterdir()} == vorher

    def test_ohne_dateien_kein_fehler(self, tmp_path):
        assert gedaechtnis.spuren_tilgen(tmp_path / "leer") == {}

    def test_ihre_schreibweisen(self):
        # Ohne Währung so, wie der Fund ihn ablegt: Leerraum zusammengezogen
        for p in ("ab EUR 35,80", "ab USD 1234,50", "ab None 5,00", "ab 9,90",
                  "ca. 120 €", "ca. 99.5 €", "Eintritt frei"):
            assert gedaechtnis.IHR_PREIS.match(p), p
        for p in ("ab 12,90 Eur", "VVK ab 35,30 € - Tickets kaufen", "VVK 25 € | AK 30 €",
                  "ab EUR 35", "ab NOK 1.190,00", "Eintritt frei (Spende)", "Pop Punk"):
            assert not gedaechtnis.IHR_PREIS.match(p), p

    def test_der_befehl_tilgt_beim_auspacken(self, spuren, tmp_path, monkeypatch, capsys):
        """Auch ohne Archiv: Was da ist, kann aus einem älteren Speicher stammen."""
        monkeypatch.setattr(gedaechtnis, "DATA", spuren)
        assert cli.main(["gedaechtnis", "auspacken", str(tmp_path / "fehlt.tar.gz")]) == 0
        assert "nur-bei-festapp" not in lies(spuren / "preis_verlauf.json")
        aus = capsys.readouterr().out
        assert "6 Einträge getilgt" in aus and "1 Startpreis getilgt" in aus

    def test_der_befehl_tilgt_nach_dem_zurueckholen(self, spuren, tmp_path, monkeypatch):
        datei = tmp_path / "g.tar.gz"
        gedaechtnis.packen(datei, spuren)
        hier = tmp_path / "hier"
        echt = gedaechtnis.auspacken
        monkeypatch.setattr(gedaechtnis, "DATA", hier)
        monkeypatch.setattr(gedaechtnis, "auspacken", lambda d: echt(d, hier))
        assert cli.main(["gedaechtnis", "auspacken", str(datei)]) == 0
        assert set(lies(hier / "bestand_verlauf.json")["feste"]) == {"noch-da"}

    def test_der_befehl_tilgt_vor_dem_packen(self, spuren, tmp_path, monkeypatch):
        echt = gedaechtnis.packen
        monkeypatch.setattr(gedaechtnis, "DATA", spuren)
        monkeypatch.setattr(gedaechtnis, "packen", lambda d: echt(d, spuren))
        datei = tmp_path / "g.tar.gz"
        assert cli.main(["gedaechtnis", "packen", str(datei)]) == 0
        with tarfile.open(datei, "r:gz") as tar:
            verlauf = json.loads(tar.extractfile("preis_verlauf.json").read())
        assert "festapp-start" not in verlauf

    def test_beim_packen_gehen_alte_seiten(self, spuren, tmp_path, monkeypatch, capsys):
        """Sitemaps und Feeds der drei nennt kein Bestand. Sie gehen, weil seit
        dem 21. Dezember 2026 kein Lauf sie anfasste; eine bestätigte bleibt."""
        cache = tmp_path / "cache"
        alt = seite(cache, "sitemap", VOR_DEM_TAG)
        geholt = seite(cache, "geholt", AM_TAG)
        bestaetigt = seite(cache, "bestaetigt", VOR_DEM_TAG, vermerk=AM_TAG)
        echt = gedaechtnis.packen
        monkeypatch.setattr(gedaechtnis, "DATA", spuren)
        monkeypatch.setattr(gedaechtnis, "packen", lambda d: echt(d, spuren))
        assert cli.main(["gedaechtnis", "packen", str(tmp_path / "g.tar.gz")]) == 0
        assert (alt.exists(), geholt.exists(), bestaetigt.exists()) == (False, True, True)
        assert "1 Seite gelöscht, die seit dem 21.12.2026" in capsys.readouterr().out

    def test_beim_auspacken_bleiben_die_seiten(self, spuren, tmp_path, monkeypatch):
        """Der Lauf, der gleich beginnt, kann eine ältere Seite noch als
        unverändert bestätigen."""
        alt = seite(tmp_path / "cache", "liste", VOR_DEM_TAG)
        monkeypatch.setattr(gedaechtnis, "DATA", spuren)
        assert cli.main(["gedaechtnis", "auspacken", str(tmp_path / "fehlt.tar.gz")]) == 0
        assert alt.exists()


#: Der letzte Lauf mit den drei Quellen und der erste ohne sie
VOR_DEM_TAG = datetime(2026, 12, 14, 20, tzinfo=timezone.utc).timestamp()
AM_TAG = datetime(2026, 12, 21, 11, tzinfo=timezone.utc).timestamp()


def seite(cache, name, angefasst, vermerk=None):
    """Eine Seite im Seitencache, zuletzt angefasst zu `angefasst`, auf Wunsch
    mit einem Vermerk, den eine Bestätigung zuletzt zu `vermerk` anfasste."""
    pfad = cache / f"{name}.html.gz"
    pfad.write_bytes(gzip.compress(b"<html></html>"))
    os.utime(pfad, (angefasst, angefasst))
    if vermerk is not None:
        zettel = cache / f"{name}{ZETTEL}"
        zettel.write_text("{}", encoding="utf-8")
        os.utime(zettel, (vermerk, vermerk))
    return pfad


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


def test_ein_gescheitertes_packen_laesst_das_letzte_liegen(tmp_path, monkeypatch):
    """Abgelegt wird auch nach einem Fehlschlag. Ein halbes Archiv verdeckte dann
    das letzte gute, und der nächste Lauf finge ohne Bestand an."""
    daten, ziel = tmp_path / "data", tmp_path / "ablage" / "gedaechtnis.tar.gz"
    schreib(daten / "festivals.json", [{"name": "Fest"}])
    gedaechtnis.packen(ziel, daten)
    vorher, echt = ziel.read_bytes(), gedaechtnis._eintrag

    def platte_voll(tar, name, roh):
        if name != gedaechtnis.VERZEICHNIS:
            raise OSError("Platte voll")
        echt(tar, name, roh)

    monkeypatch.setattr(gedaechtnis, "_eintrag", platte_voll)
    with pytest.raises(OSError):
        gedaechtnis.packen(ziel, daten)
    assert ziel.read_bytes() == vorher
    assert [p.name for p in ziel.parent.iterdir()] == [ziel.name]


class TestPruefen:
    """Ohne Gedächtnis kein Lauf auf GitHub. Finge er von vorn an, verdeckte sein
    neues Gedächtnis das gute, das vielleicht nur gerade nicht zu erreichen war."""

    @pytest.fixture
    def rechner(self, tmp_path, monkeypatch):
        daten = tmp_path / "rechner"
        daten.mkdir()
        monkeypatch.setattr(cli, "DATA", daten)
        monkeypatch.setattr(cli, "SCHRITTE", daten / "schritte.json")
        return daten

    def test_mit_gedaechtnis_geht_es_weiter(self, server, rechner):
        gedaechtnis.auspacken(server, rechner)
        assert cli.main(["gedaechtnis", "pruefen"]) == 0
        assert not (rechner / "schritte.json").exists()

    def test_ohne_endet_der_lauf_und_sagt_warum(self, rechner, capsys):
        assert cli.main(["gedaechtnis", "pruefen"]) == 1
        zeile, = capsys.readouterr().out.splitlines()
        # Eine Zeile: Was nach einem Umbruch käme, zeigte GitHub nicht mehr an
        assert zeile.startswith(f"::error::{meldung.OHNE_GEDAECHTNIS} ")
        assert "Re-run jobs" in zeile and "„Das Gedächtnis des Laufs“" in zeile
        assert lies(rechner / "schritte.json") == {"Gedächtnis": "fehlt"}

    def test_eines_ohne_bestand_genuegt(self, rechner, tmp_path):
        """Der Neuanfang brach beim Sammeln ab: Gepackt ist der Stand der Quellen,
        ein Bestand noch nicht. Der nächste Lauf macht dort weiter."""
        abgebrochen = tmp_path / "abgebrochen"
        stand_ablegen(abgebrochen, "wannafest", "2026-12-28")
        archiv_datei = tmp_path / "abgebrochen.tar.gz"
        gedaechtnis.packen(archiv_datei, abgebrochen)
        gedaechtnis.auspacken(archiv_datei, rechner)
        assert not (rechner / "festivals.json").exists()
        assert cli.main(["gedaechtnis", "pruefen"]) == 0


class TestAusDemProjekt:
    """Ortsverzeichnis und Karte liegen einzeln im Zwischenspeicher, und der legt
    sie über die des Projekts. Montags baut der Lauf sie neu. Wer sie danach im
    Projekt berichtigte, sah bis Dezember 2026 erst am nächsten Montag etwas."""

    @pytest.fixture
    def rechner(self, tmp_path, monkeypatch):
        """Ein Lauf auf GitHub: Projekt, Zwischenspeicher, Downloads. `lauf(...)`
        gibt zurück, mit welchem Ortsverzeichnis die Seite gebaut wird."""
        daten, projekt = tmp_path / "data", {"gazetteer.json": "alt", "welt_grob.json": "Karte"}
        for modul in (cli, gedaechtnis, gazetteer, weltkarte):
            monkeypatch.setattr(modul, "DATA", daten)
        auspacken = gedaechtnis.auspacken
        monkeypatch.setattr(gedaechtnis, "auspacken", lambda datei: auspacken(datei, daten))
        for modul in (gazetteer, weltkarte):
            monkeypatch.setattr(modul, "ORDNER", tmp_path / modul.__name__)
            modul.ORDNER.mkdir()
        monkeypatch.setattr(gazetteer, "aktuell", lambda: True)
        monkeypatch.setattr(weltkarte, "vorhanden", lambda: True)

        def git(befehl, *rest):
            namen = [n.removeprefix("data/") for n in rest[rest.index("--") + 1:]]
            zeilen = [f"100644 blob {hash(projekt[n])}\tdata/{n}" for n in namen if n in projekt]
            if befehl == "checkout":
                for n in namen:
                    schreib(daten / n, projekt[n])
            else:
                assert befehl == "ls-tree"
            return CompletedProcess([], 0, "\n".join(zeilen), "")

        monkeypatch.setattr(cli.heimlauf, "git_in", lambda _wurzel: git)

        def bauer(modul, name):
            """Baut aus seinen Downloads; fehlen sie, lädt er den Stand von heute."""
            def bauen(_netz):
                if not (download := modul.ORDNER / gazetteer.QUELLEN[0]).exists():
                    rechner.geladen.append(name)
                    schreib(download, projekt[name])
                schreib(daten / name, lies(download))
                return defaultdict(int) if modul is gazetteer else {}
            return bauen

        monkeypatch.setattr(gazetteer, "bauen", bauer(gazetteer, "gazetteer.json"))
        monkeypatch.setattr(weltkarte, "bauen", bauer(weltkarte, "welt_grob.json"))

        def rechner(sammelt: bool) -> str:
            rechner.geladen.clear()
            shutil.rmtree(daten)                           # jeder Lauf beginnt frisch,
            for name, inhalt in projekt.items():           # erst das Projekt,
                schreib(daten / name, rechner.speicher.get(name, inhalt))     # dann das hier
            assert cli.main(["gedaechtnis", "auspacken", str(archiv_datei)]) == 0
            for schritt in ("verzeichnis", "karte"):
                assert cli.main([schritt, *(["--frisch"] if sammelt else [])]) == 0
            if sammelt:
                gedaechtnis.packen(archiv_datei, daten)
                rechner.speicher = {name: lies(daten / name) for name in projekt}
            return lies(daten / "gazetteer.json")

        daten.mkdir()
        archiv_datei = tmp_path / "gedaechtnis.tar.gz"
        gedaechtnis.packen(archiv_datei, daten)            # eines ohne Projektstand
        rechner.projekt, rechner.speicher, rechner.geladen = projekt, {}, []
        return rechner

    def test_eine_neuere_fassung_gilt_sofort_und_bleibt(self, rechner):
        assert rechner(sammelt=True) == "alt" and len(rechner.geladen) == 2
        assert rechner(sammelt=False) == "alt" and not rechner.geladen
        rechner.projekt["gazetteer.json"] = "neu"
        assert rechner(sammelt=False) == "neu", "gleich nach dem Push"
        assert not rechner.geladen, "ein Push lädt nichts herunter"
        assert rechner(sammelt=True) == "neu", "auch, nachdem der Lauf selbst gebaut hat"
        assert rechner.geladen == ["gazetteer.json"], "die Karte ist dieselbe geblieben"
        assert rechner(sammelt=True) == "neu" and not rechner.geladen

    def test_was_der_lauf_selbst_erneuert_hat_bleibt_beim_push(self, rechner):
        """Nach einem Neuanfang hat er jüngere Downloads als das Projekt."""
        rechner(sammelt=True)
        rechner.speicher["gazetteer.json"] = "vom Lauf"
        assert rechner(sammelt=False) == "vom Lauf"

    def test_ein_altes_gedaechtnis_aendert_nichts(self, rechner):
        rechner.speicher["gazetteer.json"] = "vom letzten Montag"
        assert rechner(sammelt=False) == "vom letzten Montag"

    @pytest.mark.parametrize("inhalt", [[], {}, {"gazetteer.json": None}])
    def test_auch_ein_unvollstaendiger_projektstand_haelt_nichts_auf(self, rechner, tmp_path,
                                                                     inhalt):
        schreib(tmp_path / "data" / gedaechtnis.PROJEKTSTAND, inhalt)
        gedaechtnis.packen(tmp_path / "gedaechtnis.tar.gz", tmp_path / "data")
        assert rechner(sammelt=False) == rechner(sammelt=True) == "alt"


class TestBefehl:
    def test_ohne_gedaechtnis_gilt_was_da_ist(self, tmp_path, capsys, monkeypatch):
        # Der Befehl tilgt auch hier — aber nicht in den echten Daten
        monkeypatch.setattr(gedaechtnis, "DATA", tmp_path / "data")
        assert cli.main(["gedaechtnis", "auspacken", str(tmp_path / "fehlt.tar.gz")]) == 0
        assert "es gilt, was da ist" in capsys.readouterr().out

    def test_falscher_aufruf(self):
        assert cli.main(["gedaechtnis", "irgendwas"]) == 2

    def test_eine_unlesbare_datei_darin_ist_ein_fehler(self, tmp_path, monkeypatch):
        """Der Lauf endet dann, statt ohne sie weiterzumachen."""
        daten, echt = tmp_path / "data", gedaechtnis.auspacken
        monkeypatch.setattr(gedaechtnis, "DATA", daten)
        monkeypatch.setattr(gedaechtnis, "auspacken", lambda datei: echt(datei, daten))
        datei = tmp_path / "halb.tar.gz"
        archiv(datei, {gedaechtnis.VERZEICHNIS: b'{"stand": "2999-01-01T00:00:00Z"}',
                       "festivals.json": b'[{"name": "Hal'})
        assert cli.main(["gedaechtnis", "auspacken", str(datei)]) == 1

    def test_ein_kaputtes_archiv_ist_ein_fehler_kein_absturz(self, tmp_path):
        datei = tmp_path / "kaputt.tar.gz"
        datei.write_bytes(b"kein archiv")
        assert cli.main(["gedaechtnis", "auspacken", str(datei)]) == 1
