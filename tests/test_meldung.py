"""Die Meldung als GitHub-Issue: eine je Problemlage, nicht je Lauf.

Solange dieselben Probleme bestehen, bleibt das Issue offen und still; ändert
sich etwas, folgt ein Kommentar; ist alles behoben, geht es zu. Erkannt wird
das am Fingerabdruck — den Schlüsseln der Probleme, nicht ihrem Wortlaut.
"""

import json
from datetime import date

import pytest

from festivalfinder import cli
from festivalfinder.quellen import alle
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

    def test_ohne_gedaechtnis(self):
        """Ein Problem, nicht zwei: Dass der Lauf auch nicht bis zum Ende des
        Sammelns kam, versteht sich dann."""
        (schluessel, text), = meldung.probleme({}, {"Gedächtnis": "fehlt"}, "failure")
        assert schluessel == "gedaechtnis:fehlt"
        assert text.startswith(meldung.OHNE_GEDAECHTNIS)
        # Erst wiederholen, dann nachsehen, und nur zuletzt der Haken
        assert text.index("Re-run jobs") < text.index("Caches") < text.index(meldung.HAKEN)
        # Wer auf eine Mail wartet, wartete nach einer gescheiterten Wiederholung vergeblich
        assert "Scheitert er genauso, kommt keine neue Meldung" in text
        # Zu lange warten kostet das gute, zu früh neu anfangen verdeckt es
        assert "GitHub löscht es sieben Tage nach" in text
        assert "Nur wenn dort auch am nächsten Tag keines steht" in text

    def test_was_ein_neuanfang_kostet(self):
        """Den Stand einer angehaltenen Quelle holt kein Lauf wieder: Genau die
        nennt der Text, keine zu wenig und keine, die wieder gefragt wird."""
        genannt = {q.name for q in alle() if q.name in meldung.SO_GEHT_ES_WEITER}
        assert genannt == {q.name for q in alle() if q.angehalten}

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

    def test_folgezeilen_gehoeren_zum_selben_punkt(self):
        text = meldung.text([("x", "Was tun:\n1. eins\n2. zwei"), ZWEI[1]], "")
        assert "\n- Was tun:\n  1. eins\n  2. zwei\n- Zurückgehalten" in text

    def test_die_entwarnung(self):
        text = meldung.text([], "", date(2026, 12, 28))
        assert text.startswith("Wieder in Ordnung")
        assert meldung.letzter_fingerabdruck(text) == ""

    def test_ohne_gedaechtnis_fuehrt_ein_link_zu_den_caches(self):
        url = "https://github.com/x/y/actions/runs/1"
        fehlt = meldung.probleme({}, {"Gedächtnis": "fehlt"}, "failure")
        assert "[Caches](https://github.com/x/y/actions/caches)" in meldung.text(fehlt, url)
        assert "[Caches]" not in meldung.text(ZWEI, url)


class TestKommentar:
    """Kommentare verschickt GitHub im Wortlaut, zur Zuweisung nur eine Zeile."""

    ANGABEN = ZWEI, "https://github.com/x/y/actions/runs/1", date(2026, 12, 28)

    @pytest.mark.parametrize("was", ["oeffnen", "kommentieren", "schliessen"])
    def test_er_ist_der_text_mit_einem_nachsatz(self, was):
        kommentar = meldung.kommentar(was, *self.ANGABEN)
        zeilen = kommentar.splitlines()
        nachsatz = zeilen.pop(-3)
        assert "\n".join(zeilen[:-2] + zeilen[-1:]) + "\n" == meldung.text(*self.ANGABEN)
        assert nachsatz.endswith(meldung.NICHT_ANTWORTEN)
        assert (meldung.NOCH_EINMAL in nachsatz) is (was == "oeffnen")

    def test_er_gilt_nicht_als_neue_lage(self):
        beide = meldung.text(*self.ANGABEN) + "\n" + meldung.kommentar("oeffnen", *self.ANGABEN)
        assert meldung.aktion(ZWEI, beide, offen=True) == "nichts"


class TestBefehl:
    @pytest.fixture(autouse=True)
    def eigene_daten(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cli, "DATA", tmp_path)
        monkeypatch.setattr(cli, "SCHRITTE", tmp_path / "schritte.json")

    def test_vom_fehlenden_gedaechtnis_zum_issue(self, tmp_path):
        """Und wieder zu, sobald derselbe Lauf mit Gedächtnis durchkommt."""
        ordner = tmp_path / "meldung"
        cli.main(["gedaechtnis", "pruefen"])
        cli.main(["meldung", "--status", "failure", "--ordner", str(ordner)])
        assert (ordner / "aktion").read_text(encoding="utf-8") == "oeffnen"
        text = (ordner / "text.md").read_text(encoding="utf-8")
        assert "1 Problem\n" in text and "Re-run jobs" in text and meldung.HAKEN in text
        # Die Schritte stehen auch im Kommentar, und nur dort der Nachsatz
        kommentar = (ordner / "kommentar.md").read_text(encoding="utf-8")
        assert meldung.HAKEN in kommentar and meldung.NOCH_EINMAL in kommentar
        assert meldung.NOCH_EINMAL not in text and meldung.NICHT_ANTWORTEN not in text

        (tmp_path / "vorher.txt").write_text(f"{text}\n{kommentar}", encoding="utf-8")
        weiter = ["--ordner", str(ordner), "--offen", "--vorher", str(tmp_path / "vorher.txt")]
        cli.main(["meldung", "--status", "failure", *weiter])
        assert (ordner / "aktion").read_text(encoding="utf-8") == "nichts"
        (tmp_path / "schritte.json").write_text(json.dumps(OK), encoding="utf-8")
        cli.main(["meldung", "--status", "success", *weiter])
        assert (ordner / "aktion").read_text(encoding="utf-8") == "schliessen"
        kommentar = (ordner / "kommentar.md").read_text(encoding="utf-8")
        assert kommentar.startswith("Wieder in Ordnung")
        assert meldung.NOCH_EINMAL not in kommentar

    def test_vom_bericht_zur_aktion(self, tmp_path):
        (tmp_path / "schritte.json").write_text(json.dumps(OK), encoding="utf-8")
        (tmp_path / "lauf.json").write_text(json.dumps(
            {"warnungen": ["jambase: 700 statt 1000 Funde"]}), encoding="utf-8")
        ordner = tmp_path / "meldung"
        assert cli.main(["meldung", "--status", "success", "--ordner", str(ordner)]) == 0
        assert (ordner / "aktion").read_text(encoding="utf-8") == "oeffnen"
        assert "jambase" in (ordner / "text.md").read_text(encoding="utf-8")
        assert (ordner / "titel").read_text(encoding="utf-8").startswith("Wöchentlicher Lauf")

    @pytest.mark.parametrize("sammeln,im_bericht", [
        ("ok", ["alt: x", "data.js: eins fehlt"]),
        # Nach einem Push liegt dort noch der Bericht vom Montag
        ("ausgelassen", ["alt: x"]),
    ])
    def test_was_beim_bauen_auffaellt(self, sammeln, im_bericht, tmp_path, capsys):
        """Immer als Fehler am Lauf, und wenn er gesammelt hat, auch im Issue."""
        (tmp_path / "schritte.json").write_text(json.dumps({"Festivaldaten": sammeln}),
                                                encoding="utf-8")
        (tmp_path / "lauf.json").write_text(json.dumps({"warnungen": ["alt: x"], "funde": 7}),
                                            encoding="utf-8")
        cli._melden("data.js: eins fehlt")
        cli._melden("data.js: eins fehlt")
        assert "::error::data.js: eins fehlt\n" in capsys.readouterr().out
        assert json.loads((tmp_path / "lauf.json").read_text(encoding="utf-8")) == {
            "warnungen": im_bericht, "funde": 7}

    def test_was_beim_bauen_auffaellt_ohne_bericht(self, tmp_path):
        """Beide Dateien fehlen nach einem Neuanfang, und eine leere gibt es auch."""
        cli._melden("data.js: eins fehlt")
        assert not (tmp_path / "lauf.json").exists()
        (tmp_path / "schritte.json").write_text(json.dumps(OK), encoding="utf-8")
        (tmp_path / "lauf.json").write_text("", encoding="utf-8")
        cli._melden("data.js: eins fehlt")
        assert json.loads((tmp_path / "lauf.json").read_text(encoding="utf-8")) == {
            "warnungen": ["data.js: eins fehlt"]}
