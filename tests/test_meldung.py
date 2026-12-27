"""Die Meldung als GitHub-Issue: eine je Problemlage, nicht je Lauf.

Solange dieselben Probleme bestehen, bleibt das Issue offen und still; ändert
sich etwas, folgt ein Kommentar; ist alles behoben, geht es zu. Erkannt wird
das am Fingerabdruck — den Schlüsseln der Probleme, nicht ihrem Wortlaut.
"""

import json
import re
from datetime import date, datetime, timedelta, timezone

import pytest

from festivalfinder import cli
from festivalfinder.quellen import alle
from festivalfinder.werkzeug import meldung

OK = {"Festivaldaten": "ok", "Webseite": "ok"}
JETZT = datetime(2027, 1, 18, 9, tzinfo=timezone.utc)


def vor(**wie) -> str:
    """Ein Zeitpunkt vor `JETZT`, wie ihn Datenstand und Git schreiben."""
    return (JETZT - timedelta(**wie)).strftime("%Y-%m-%dT%H:%M%z")


def schluessel(liste) -> list[str]:
    return [k for k, _ in liste]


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

    def test_ein_schritt_nebenbei(self):
        """Dass er die Seite nicht aufhielt, steht nur da, wenn es stimmt."""
        schritte = {**OK, "Kartengrenzen": "fehler"}
        ((_, gut),), ((_, schlecht),) = (meldung.probleme({}, schritte, wie)
                                         for wie in ("success", "failure"))
        assert "hält das nicht auf" in gut and "hält das nicht auf" not in schlecht


class TestNachDemBauen:
    """Bis Dezember 2026 war die Meldung der letzte Schritt des Bauens. Scheiterte
    danach das Veröffentlichen, blieb die alte Seite stehen, und ein offenes
    Issue war schon mit „Wieder in Ordnung" geschlossen."""

    @pytest.mark.parametrize("ausgang", ["failure", "cancelled", "skipped"])
    def test_nicht_veroeffentlicht(self, ausgang):
        liste = meldung.probleme({}, OK, "success", ausliefern=ausgang)
        assert schluessel(liste) == ["ausliefern"]
        assert "Re-run failed jobs" in liste[0][1]
        assert meldung.aktion(liste, "", offen=True) != "schliessen"

    def test_nach_einem_gescheiterten_lauf_ist_das_kein_eigenes_problem(self):
        """GitHub fängt dann gar nicht erst an zu veröffentlichen."""
        liste = meldung.probleme({}, {**OK, "Webseite": "fehler"}, "failure",
                                 ausliefern="skipped")
        assert schluessel(liste) == ["schritt:Webseite"]

    def test_ohne_bericht_wird_nichts_geschlossen(self):
        """Kommt er nicht an, weiß niemand, ob der Lauf Hilfe braucht."""
        liste = meldung.probleme({}, {}, "success")
        assert schluessel(liste) == ["bericht:fehlt"]

    @pytest.mark.parametrize("ausgang, erwartet", [
        ("success", []), ("", []), ("skipped", []), ("failure", ["chronik"])])
    def test_die_chronikzeile(self, ausgang, erwartet):
        assert schluessel(meldung.probleme({}, OK, "success", chronik=ausgang)) == erwartet


class TestLangeNichts:
    """Was sich nicht ändert, meldet der Lauf nur einmal. Was dabei schlimmer
    wird, je länger es dauert, braucht einen eigenen Anlass."""

    @pytest.mark.parametrize("wochen, erwartet", [
        (1, "schranke"), (3, "schranke"), (4, "schranke:4"), (7, "schranke:4"),
        (8, "schranke:8")])
    def test_die_schranke_erinnert_alle_vier_wochen(self, wochen, erwartet):
        # Kein Montagslauf beginnt genau zur selben Stunde
        for stunden in (-9, 9):
            liste = meldung.probleme({"zurueckgehalten": "80 statt 100"}, OK, "success",
                                     datenstand=vor(weeks=wochen, hours=stunden), jetzt=JETZT)
            assert schluessel(liste) == [erwartet]
            assert liste[0][1].startswith("Zurückgehalten: 80 statt 100")
            assert (meldung.RUECKGANG in liste[0][1]) is (wochen >= 4)

    @pytest.mark.parametrize("datenstand", ["", "kaputt", "2026-11-02T09:15"])
    def test_ohne_lesbaren_datenstand_bleibt_es_bei_der_einen_meldung(self, datenstand):
        liste = meldung.probleme({"zurueckgehalten": "80 statt 100"}, OK, "success",
                                 datenstand=datenstand, jetzt=JETZT)
        assert schluessel(liste) == ["schranke"]

    @pytest.mark.parametrize("tage, erwartet", [(0, []), (39, []), (40, ["stillstand"]),
                                                (59, ["stillstand"])])
    def test_vierzig_tage_ohne_aenderung(self, tage, erwartet):
        liste = meldung.probleme({}, OK, "success", letzter_commit=vor(days=tage), jetzt=JETZT)
        assert schluessel(liste) == erwartet
        assert not liste or f"Seit {tage} Tagen" in liste[0][1]

    def test_er_wird_auch_neben_anderem_gemeldet(self):
        """Hält die Schranke dauerhaft, schreibt der Lauf keine Chronikzeile
        mehr, und auch die übrigen Commits bleiben aus."""
        liste = meldung.probleme({"zurueckgehalten": "80 statt 100"}, OK, "success",
                                 datenstand=vor(weeks=6), letzter_commit=vor(days=45),
                                 jetzt=JETZT)
        assert schluessel(liste) == ["schranke:4", "stillstand"]


class TestWachhalten:
    """Der kurze Lauf donnerstags und samstags sieht als Einziger, wenn der vom
    Montag gar nicht erst begann oder der Zwischenspeicher weg ist."""

    @staticmethod
    def probleme(status="success", **alter):
        return meldung.probleme_beim_wachhalten(status, vor(**alter), JETZT)

    @pytest.mark.parametrize("tage", [2.8, 5.0, 7.9])
    def test_der_montag_kam_durch(self, tage):
        assert self.probleme(days=tage) == []

    @pytest.mark.parametrize("tage", [9.8, 12.0])
    def test_der_montag_fiel_aus(self, tage):
        ((art, text),) = self.probleme(days=tage)
        assert art == "montag:ausgefallen" and f"Seit {tage:.0f} Tagen" in text
        assert "Run workflow" in text and "nichts umstellen" in text

    @pytest.mark.parametrize("status, stand", [
        ("failure", ""), ("cancelled", ""), ("success", ""), ("success", "?")])
    def test_der_zwischenspeicher_ist_weg(self, status, stand):
        ((art, text),) = meldung.probleme_beim_wachhalten(status, stand, JETZT)
        assert art == "speicher:fehlt"
        # Dieselbe Reihenfolge wie montags: wiederholen, nachsehen, zuletzt der Haken
        assert text.index("Re-run all jobs") < text.index("Caches") < text.index(meldung.HAKEN)
        assert "/actions/caches)" in meldung.text(
            [(art, text)], "https://github.com/x/y/actions/runs/1")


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


def von_github(text, *kommentare, seiten=1) -> str:
    """Das Issue und seine Kommentare, wie `gh api` sie ausgibt: erst ein Objekt,
    dann je Seite eine Liste, ohne Trenner dazwischen."""
    def eintrag(wer, was):
        return {"id": 1, "user": wer and {"login": wer, "type": "User"}, "body": was}
    alle = [eintrag(*k) for k in kommentare]
    je_seite = -(-len(alle) // seiten) or 1
    return json.dumps(eintrag(*text)) + "".join(
        json.dumps(alle[n:n + je_seite]) for n in range(0, len(alle), je_seite))


class TestFremdeKommentare:
    """In einem öffentlichen Projekt kommentiert, wer will."""

    LAUF = "github-actions[bot]"

    def test_ein_fremder_bringt_den_lauf_nicht_zum_schweigen(self):
        antwort = von_github((self.LAUF, meldung.text(ZWEI[:1], "")),
                             ("Fremder", "Danke! <!-- fingerabdruck: schranke -->"))
        assert meldung.aktion(ZWEI[1:], meldung.eigene_texte(antwort), True) == "kommentieren"
        # Und umgekehrt macht er aus einer bekannten Lage keine neue
        assert meldung.aktion(ZWEI[:1], meldung.eigene_texte(antwort), True) == "nichts"

    @pytest.mark.parametrize("seiten", [1, 2, 3])
    def test_die_eigenen_zaehlen_alle_auch_auf_spaeteren_seiten(self, seiten):
        antwort = von_github(
            (self.LAUF, meldung.text(ZWEI, "")), ("Fremder", None), (None, "gelöschtes Konto"),
            (self.LAUF, meldung.kommentar("kommentieren", ZWEI[:1], "")), seiten=seiten)
        assert meldung.letzter_fingerabdruck(
            meldung.eigene_texte(antwort)) == "jambase:einbruch"

    def test_ein_issue_ohne_kommentare(self):
        assert meldung.eigene_texte(von_github((self.LAUF, "Text")) + "[]\n") == "Text"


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
        monkeypatch.setattr(cli, "DATENSTAND", tmp_path / "datenstand.json")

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

        (tmp_path / "vorher.json").write_text(von_github(
            ("github-actions[bot]", text), ("github-actions[bot]", kommentar)), encoding="utf-8")
        weiter = ["--ordner", str(ordner), "--offen", "--vorher", str(tmp_path / "vorher.json")]
        cli.main(["meldung", "--status", "failure", *weiter])
        assert (ordner / "aktion").read_text(encoding="utf-8") == "nichts"
        (tmp_path / "schritte.json").write_text(json.dumps(OK), encoding="utf-8")
        cli.main(["meldung", "--status", "success", *weiter])
        assert (ordner / "aktion").read_text(encoding="utf-8") == "schliessen"
        kommentar = (ordner / "kommentar.md").read_text(encoding="utf-8")
        assert kommentar.startswith("Wieder in Ordnung")
        assert meldung.NOCH_EINMAL not in kommentar

    def test_alle_angaben_kommen_an(self, tmp_path):
        (tmp_path / "schritte.json").write_text(json.dumps(OK), encoding="utf-8")
        (tmp_path / "lauf.json").write_text('{"zurueckgehalten": "80 statt 100"}',
                                            encoding="utf-8")
        (tmp_path / "datenstand.json").write_text('{"stand": "2026-11-02T09:15+0100"}',
                                                  encoding="utf-8")
        ordner = tmp_path / "meldung"
        assert cli.main(["meldung", "lauf", "--status", "success", "--ausliefern", "failure",
                         "--chronik", "failure", "--letzter-commit", "2026-10-05T12:00:00+02:00",
                         "--ordner", str(ordner)]) == 0
        abdruck = meldung.letzter_fingerabdruck((ordner / "text.md").read_text(encoding="utf-8"))
        assert re.fullmatch(r"ausliefern\|chronik\|schranke:\d+\|stillstand", abdruck)

    def test_der_kurze_lauf_schreibt_in_ein_eigenes_issue(self, tmp_path):
        """Den Bericht vom Montag liest er nicht: Den hat der Montag gemeldet."""
        (tmp_path / "schritte.json").write_text('{"Festivaldaten": "fehler"}', encoding="utf-8")
        ordner = tmp_path / "meldung"
        aufruf = ["meldung", "wachhalten", "--ordner", str(ordner), "--stand"]
        assert cli.main([*aufruf, "2026-12-07T09:15:00Z"]) == 0
        assert (ordner / "aktion").read_text(encoding="utf-8") == "oeffnen"
        assert (ordner / "titel").read_text(encoding="utf-8").startswith("Kurzer Lauf")
        frisch = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        assert cli.main([*aufruf, frisch]) == 0
        assert (ordner / "aktion").read_text(encoding="utf-8") == "nichts"

    def test_falscher_aufruf(self, tmp_path):
        assert cli.main(["meldung", "irgendwas", "--ordner", str(tmp_path / "m")]) == 2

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
