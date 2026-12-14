"""Die Meldung als GitHub-Issue: eine je Problemlage, nicht je Lauf.

Solange dieselben Probleme bestehen, bleibt das Issue offen und still; ändert
sich etwas, folgt ein Kommentar; ist alles behoben, geht es zu. Erkannt wird
das am Fingerabdruck — den Schlüsseln der Probleme, nicht ihrem Wortlaut.
"""

import json
from datetime import date

from festivalfinder import cli
from festivalfinder.werkzeug import meldung

OK = {"Festivaldaten": "ok", "Webseite": "ok"}


class TestProbleme:
    def test_ein_sauberer_lauf_hat_keine(self):
        assert meldung.probleme({"warnungen": []}, OK, "success") == []

    def test_warnungen_mit_ihrem_schluessel(self):
        liste = meldung.probleme({"warnungen": ["jambase: 700 statt 1000 Funde"]},
                                 OK, "success")
        assert liste == [("jambase:einbruch", "jambase: 700 statt 1000 Funde")]

    def test_ein_zurueckgehaltener_bestand(self):
        liste = meldung.probleme({"zurueckgehalten": "Kommende Festivals: 80 statt 100"},
                                 OK, "success")
        assert [k for k, _ in liste] == ["schranke"]

    def test_ein_gescheiterter_schritt(self):
        liste = meldung.probleme({}, {"Festivaldaten": "ok", "Webseite": "fehler"},
                                 "failure")
        assert [k for k, _ in liste] == ["schritt:Webseite"]

    def test_ein_abbruch_vor_dem_ende_des_sammelns(self):
        """Dann ist der Bericht der von letzter Woche und zählt nicht."""
        liste = meldung.probleme({"warnungen": ["alt: kein einziger Fund"]}, {}, "failure")
        assert [k for k, _ in liste] == ["lauf:abbruch"]

    def test_gescheitert_ohne_gescheiterten_schritt(self):
        assert [k for k, _ in meldung.probleme({}, OK, "failure")] == ["lauf:fehler"]


ZWEI = [("jambase:einbruch", "jambase: 700 statt 1000 Funde"),
        ("schranke", "Zurückgehalten: …")]


class TestAktion:
    def test_ohne_probleme_und_ohne_issue_nichts(self):
        assert meldung.aktion([], "", offen=False) == "nichts"

    def test_ohne_probleme_wird_das_issue_geschlossen(self):
        assert meldung.aktion([], "", offen=True) == "schliessen"

    def test_ein_neues_problem_oeffnet_ein_issue(self):
        assert meldung.aktion(ZWEI, "", offen=False) == "oeffnen"

    def test_dieselbe_lage_bleibt_still(self):
        """Auch wenn sich die Zahlen ändern: 690 statt 700 ist dasselbe Problem."""
        vorher = meldung.text(ZWEI, "")
        jetzt = [("jambase:einbruch", "jambase: 690 statt 1000 Funde"), ZWEI[1]]
        assert meldung.aktion(jetzt, vorher, offen=True) == "nichts"

    def test_eine_neue_lage_wird_kommentiert(self):
        vorher = meldung.text(ZWEI, "")
        assert meldung.aktion(ZWEI[:1], vorher, offen=True) == "kommentieren"

    def test_es_zaehlt_die_letzte_meldung_im_issue(self):
        vorher = meldung.text(ZWEI, "") + "\n" + meldung.text(ZWEI[:1], "")
        assert meldung.letzter_fingerabdruck(vorher) == "jambase:einbruch"
        assert meldung.aktion(ZWEI[:1], vorher, offen=True) == "nichts"


class TestText:
    def test_jedes_problem_eine_zeile_und_der_fingerabdruck(self):
        text = meldung.text(ZWEI, "https://github.com/x/y/actions/runs/1",
                            date(2026, 12, 21))
        assert "**Lauf vom 21.12.2026** - 2 Probleme" in text
        assert "- jambase: 700 statt 1000 Funde" in text
        assert "<!-- fingerabdruck: jambase:einbruch|schranke -->" in text

    def test_die_entwarnung(self):
        text = meldung.text([], "", date(2026, 12, 28))
        assert text.startswith("Wieder in Ordnung")
        assert meldung.letzter_fingerabdruck(text) == ""


class TestBefehl:
    def test_vom_bericht_zur_aktion(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cli, "DATA", tmp_path)
        monkeypatch.setattr(cli, "SCHRITTE", tmp_path / "schritte.json")
        (tmp_path / "schritte.json").write_text(json.dumps(OK), encoding="utf-8")
        (tmp_path / "lauf.json").write_text(json.dumps(
            {"warnungen": ["jambase: 700 statt 1000 Funde"]}), encoding="utf-8")
        ordner = tmp_path / "meldung"
        assert cli.main(["meldung", "--status", "success", "--ordner", str(ordner)]) == 0
        assert (ordner / "aktion").read_text(encoding="utf-8") == "oeffnen"
        assert "jambase" in (ordner / "text.md").read_text(encoding="utf-8")
        assert (ordner / "titel").read_text(encoding="utf-8").startswith("Wöchentlicher Lauf")
