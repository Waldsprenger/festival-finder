"""Der Ablauf auf GitHub: was nach einem Abbruch noch läuft und was nicht.

Der gefährlichste Fall steht in keiner Python-Datei: Kommt das Gedächtnis des
letzten Laufs nicht zurück, darf der Lauf auch keines ablegen. Sonst verdeckte
seines das gute, denn zurückgeholt wird immer das jüngste.

Gelesen wird der Text des Workflows, ohne YAML-Paket: Der Lauf auf GitHub
installiert nur, was er zum Arbeiten braucht, und führt diese Tests mit aus.
"""

import json
import re
from collections import defaultdict

import pytest

from festivalfinder import ausgabe, cli
from festivalfinder.pfade import BASE
from festivalfinder.werkzeug import gazetteer, meldung, weltkarte

WORKFLOW = (BASE / ".github" / "workflows" / "update.yml").read_text(encoding="utf-8")
README = (BASE / "README.md").read_text(encoding="utf-8")


def schritte() -> dict[str, str]:
    """Name → Text je Schritt des Jobs `build`, in ihrer Reihenfolge."""
    zeilen = [z for z in WORKFLOW.splitlines() if not z.lstrip().startswith("#")]
    build = "\n".join(zeilen).split("\n  build:\n")[1].split("\n  deploy:\n")[0]
    teile = re.split(r"\n {6}- ", build)[1:]
    return {m.group(1): t for t in teile if (m := re.match(r"name: (.+)", t))}


def bedingung(schritt: str) -> str:
    """Was hinter `if:` steht, auch über mehrere Zeilen; leer, wenn nichts."""
    m = re.search(r"\n {8}if: (?:>-((?:\n {10}.*)+)|(.*))", schritt)
    return " ".join((m.group(1) or m.group(2)).split()) if m else ""


def gilt(ausdruck: str, werte: dict[str, str]) -> bool:
    """Den Ausdruck auswerten; was nicht in `werte` steht, ist leer, wie auf GitHub."""
    text = ausdruck.replace("&&", "and").replace("||", "or").replace("always()", "True")
    text = re.sub(r"\b(?:steps|env)\.[\w.-]+", lambda m: repr(werte.get(m.group(), "")), text)
    return eval(text)


ABLEGEN = ("Gedächtnis packen", "Zwischenspeicher ablegen", "Gedächtnis ins Release")


def test_erst_pruefen_dann_laufen():
    reihe = list(schritte())
    stellen = [reihe.index(n) for n in (
        "Zwischenspeicher zurückholen", "Gedächtnis auspacken", "Gedächtnis aus dem Release",
        "Gedächtnis prüfen", "Laufart bestimmen", "Datenlauf", "Gedächtnis packen",
        "Zwischenspeicher ablegen")]
    assert stellen == sorted(stellen)


def test_geprueft_wird_bei_jeder_laufart():
    """Auch beim Push: So zeigt jeder, dass die Prüfung ein gutes durchlässt."""
    schritt = schritte()["Gedächtnis prüfen"]
    assert not bedingung(schritt) and "continue-on-error" not in schritt
    assert "python -m festivalfinder gedaechtnis pruefen" in schritt


def test_nur_der_haken_ueberspringt_die_pruefung():
    skript = schritte()["Gedächtnis prüfen"].split("run: |\n")[1]
    zeilen = [z.strip() for z in skript.splitlines() if z.strip()]
    assert [z for z in zeilen if not z.startswith("echo ")] == [
        'if [ "${{ inputs.neuanfang }}" = "true" ]; then', "else",
        "python -m festivalfinder gedaechtnis pruefen", "fi"]


def test_ein_beschaedigtes_beendet_den_lauf_auch_mit_haken():
    """Darunter liegt womöglich noch ein heiles; ein Neuanfang verdeckte es."""
    assert " ".join(schritte()["Gedächtnis auspacken"].split()) == (
        "name: Gedächtnis auspacken run: python -m festivalfinder gedaechtnis "
        "auspacken gedaechtnis/gedaechtnis.tar.gz")


def test_nach_einem_abbruch_wird_nichts_abgelegt():
    """Ohne eigene Bedingung fällt ein Schritt nach einem gescheiterten aus. So
    gibt `Laufart bestimmen` dann nichts aus, und daran hängt das Ablegen. Auch
    ein Push legt nichts ab: Er hat nichts gesammelt."""
    alle = schritte()
    assert not bedingung(alle["Laufart bestimmen"]) and not bedingung(alle["Datenlauf"])
    for name in ABLEGEN:
        for sammeln, erwartet in (("", False), ("nein", False), ("ja", True)):
            werte = {"env.MIT_RELEASE": "true", "steps.art.outputs.sammeln": sammeln}
            assert gilt(bedingung(alle[name]), werte) is erwartet, (name, sammeln)


def test_wer_sammelt_legt_ab():
    """Die Gegenrichtung. Fiele das Ablegen aus, sähe man es keinem Lauf an: Der
    nächste finge nur jedes Mal beim selben alten Gedächtnis an. Abgelegt wird
    auch nach einem gescheiterten Datenlauf, was er bis dahin geholt hat."""
    alle = schritte()
    assert all(bedingung(alle[name]).startswith("always() && ") for name in ABLEGEN)
    laufart = alle["Laufart bestimmen"]
    assert "\n        id: art\n" in laufart
    push, uebrige = laufart.split("\n          elif ", 1)
    meldet = r'echo "sammeln=(\w+)" >> "\$GITHUB_OUTPUT"'
    assert re.findall(meldet, push) == ["nein"] and re.findall(meldet, uebrige) == ["ja", "ja"]


def test_nach_einem_abbruch_kommt_das_issue():
    assert bedingung(schritte()["Meldung"]) == "always() && github.event_name != 'push'"


def test_ein_neues_issue_schickt_seinen_text_per_mail():
    """Zur Zuweisung verschickt GitHub nur eine Zeile, Kommentare im Wortlaut —
    aber nur an Beteiligte. Deshalb: öffnen, zuweisen, dann kommentieren."""
    skript = schritte()["Meldung"].split("run: |\n")[1]
    vorher, faelle = skript.split('case "$aktion" in\n')
    assert vorher.index("gh issue create") < vorher.index("--add-assignee")
    zweige = {name: " ".join(befehle.replace("\\\n", "").split())
              for name, befehle in re.findall(r"(\w+)\)(.+?);;", faelle, re.S)}
    kommentar = 'gh issue comment "$nr" --body-file /tmp/meldung/kommentar.md'
    assert zweige == {"oeffnen": f"sleep 60 {kommentar}", "kommentieren": kommentar,
                      "schliessen": f'{kommentar} && gh issue close "$nr"'}


def test_das_offene_issue_kommt_aus_der_liste():
    """Mit `--label` ginge `gh issue list` über den Suchindex. Fehlt ihm das
    Issue noch, öffnete der Lauf ein zweites. Ebenso, wenn die Liste zu kurz ist:
    In einem öffentlichen Projekt kann jeder ein jüngeres aufmachen."""
    (suche,) = re.findall(r"nr=\$\(gh issue list ((?:.*\\\n)*.*)\)\n", schritte()["Meldung"])
    assert "--label" not in suche and "--search" not in suche
    assert "--state open --limit 100 " in suche and '.name == "lauf"' in suche


def test_ein_wiederholter_lauf_nimmt_den_neuesten_code():
    """Ohne Angabe holte „Re-run jobs" den Commit von damals."""
    assert re.search(r"\n {6}- uses: actions/checkout@v\d+\n {8}with:\n"
                     r" {10}ref: \$\{\{ github\.ref \}\}\n", WORKFLOW)


def test_wachgehalten_wird_zweimal_die_woche():
    """Der Zeitplan steht dreimal da. Weicht eine Stelle ab, sammelt auch
    donnerstags und samstags der volle Lauf."""
    assert re.findall(r"\n {4}- cron: \"(.+?)\"", WORKFLOW) == ["17 3 * * 1", "17 3 * * 4,6"]
    assert re.findall(r"\n {4}if: github\.event\.schedule (.+)", WORKFLOW) == [
        "== '17 3 * * 4,6'", "!= '17 3 * * 4,6'"]


def test_der_naechste_lauf_findet_das_gedaechtnis():
    """GitHub findet einen Eintrag nur unter der Pfadliste wieder, mit der er
    abgelegt wurde, und nur am Anfang seines Namens. Der Rest ist je Lauf und
    Versuch neu, denn überschreiben lässt sich keiner."""
    listen = re.findall(r"\n {10}path: \|\n((?: {12}\S.*\n)+)", WORKFLOW)
    assert len(listen) == 3 and len(set(listen)) == 1
    assert re.findall(r"\n {10}key: (.+)", WORKFLOW) == [
        "festival-gedaechtnis-${{ github.run_id }}-${{ github.run_attempt }}"] * 3
    assert re.findall(r"\n {10}restore-keys: (.+)", WORKFLOW) == ["festival-gedaechtnis-"] * 2


def test_der_haken_heisst_ueberall_gleich():
    """Issue und README nennen ihn; gesucht wird er dann bei „Run workflow"."""
    eingabe = re.search(r"\n      neuanfang:\n(?: {8}#.*\n)* {8}description: \"(.+)\"\n"
                        r" {8}type: boolean\n {8}default: false\n", WORKFLOW)
    assert eingabe and eingabe.group(1) == meldung.HAKEN
    assert f"*{meldung.HAKEN}*" in " ".join(README.split())


def test_den_abschnitt_den_die_fehlerzeile_nennt_gibt_es():
    assert "\n### Das Gedächtnis des Laufs\n" in README


#: Fallen sie aus, gilt der Stand vom letzten Mal
NEBENBEI = ("Ortsverzeichnis", "Ortskoordinaten", "Kartengrenzen", "Tabellen")


class TestAlles:
    """`alles` ist der Datenlauf auf GitHub. Endet er mit einem Fehler, geht
    nichts hinaus; deshalb darf das nur geschehen, wenn es nichts gibt, was
    hinausgehen könnte."""

    @pytest.fixture
    def laufen(self, tmp_path, monkeypatch):
        """`alles` mit Schritten, die nichts tun, außer zu scheitern."""
        monkeypatch.setattr(cli, "DATA", tmp_path)
        monkeypatch.setattr(cli, "SCHRITTE", tmp_path / "schritte.json")

        def laufen(*scheitern: str, code: int = 0, angaben: tuple = ()) -> int:
            def schritt(name: str):
                def tun(args) -> int:
                    if name == "Festivaldaten":
                        (tmp_path / "lauf.json").write_text('{"festivals": 3}', encoding="utf-8")
                    if name not in scheitern:
                        return 0
                    if code:
                        return code
                    raise ConnectionError("Leitung weg")
                return tun
            schritte = [(name, schritt(name)) for name, _ in cli.ALLES]
            monkeypatch.setattr(cli, "ALLES", schritte)
            monkeypatch.setattr(cli, "befehl_sammeln", dict(schritte)["Festivaldaten"])
            return cli.main(["alles", *angaben])
        return laufen

    @staticmethod
    def lies(ordner, datei: str) -> dict:
        return json.loads((ordner / datei).read_text(encoding="utf-8"))

    def test_jeder_schritt_ist_noetig_oder_nebenbei(self):
        assert {name for name, _ in cli.ALLES} == {*cli.NOETIG, *NEBENBEI}

    @pytest.mark.parametrize("code", [0, 1], ids=["wirft", "gibt 1 zurueck"])
    @pytest.mark.parametrize("name", NEBENBEI)
    def test_ein_schritt_nebenbei_haelt_die_seite_nicht_auf(self, laufen, tmp_path, name, code):
        assert laufen(name, code=code) == 0
        schritte = self.lies(tmp_path, "schritte.json")
        assert {n for n, wie in schritte.items() if wie == "fehler"} == {name}
        assert len(schritte) == len(cli.ALLES), "die übrigen liefen trotzdem"
        # Gemeldet wird es trotzdem, im Bericht und im Issue
        bericht = self.lies(tmp_path, "lauf.json")
        assert bericht["schritte"] == schritte and bericht["festivals"] == 3
        (problem,) = meldung.probleme(bericht, schritte, "success")
        assert problem == (f"schritt:{name}", f"Schritt „{name}“ ist gescheitert. "
                                              "Die Seite hält das nicht auf")

    @pytest.mark.parametrize("code", [0, 1], ids=["wirft", "gibt 1 zurueck"])
    @pytest.mark.parametrize("name", cli.NOETIG)
    def test_ohne_daten_oder_seite_gibt_es_nichts_zu_veroeffentlichen(self, laufen, name, code):
        assert laufen(name, code=code) == 1

    def test_ein_push_laesst_den_bericht_vom_montag_stehen(self, laufen, tmp_path):
        (tmp_path / "lauf.json").write_text('{"festivals": 7}', encoding="utf-8")
        assert laufen("Kartengrenzen", angaben=("--ohne-sammeln",)) == 0
        assert self.lies(tmp_path, "lauf.json") == {"festivals": 7}
        assert self.lies(tmp_path, "schritte.json")["Festivaldaten"] == "ausgelassen"


class TestBauen:
    @pytest.fixture
    def gebaut(self, tmp_path, monkeypatch):
        """Was in welcher Reihenfolge entsteht, ohne es wirklich zu bauen."""
        monkeypatch.setattr(cli, "DATA", tmp_path)
        monkeypatch.setattr(cli, "_festivals_lesen", lambda: ["ein Festival"])
        for name in (*gazetteer.ERGEBNISSE, *weltkarte.ERGEBNISSE):
            (tmp_path / name).write_text("[]", encoding="utf-8")
        zahlen = defaultdict(float, versionen={"geo": "x"}, vorrat=[], skripte=[])
        reihe: list[str] = []
        for teil, funktion in (("daten_js", "bauen"), ("pwa", "bauen"), ("artefakt", "bauen"),
                               ("dateien", "tabellen"), ("uebersicht", "bauen")):
            monkeypatch.setattr(getattr(ausgabe, teil), funktion,
                                lambda *a, teil=teil: reihe.append(teil) or zahlen)
        return reihe

    @staticmethod
    def schritt(name: str) -> int:
        return dict(cli.ALLES)[name](None)

    def test_erst_die_seite_dann_die_tabellen(self, gebaut):
        """Die Tabellen gehen nicht hinaus. Bis Dezember 2026 entstanden sie
        trotzdem zuerst, und ein Fehler dabei hätte die Seite gekostet."""
        erwartet = ["daten_js", "pwa", "artefakt", "dateien", "uebersicht"]
        assert cli.main(["bauen"]) == 0 and gebaut == erwartet
        gebaut.clear()
        assert self.schritt("Webseite") == self.schritt("Tabellen") == 0
        assert gebaut == erwartet

    def test_ohne_bestand_entsteht_auch_keine_leere_tabelle(self, gebaut, monkeypatch):
        monkeypatch.setattr(cli, "_festivals_lesen", list)
        assert self.schritt("Webseite") == self.schritt("Tabellen") == 1 and not gebaut

    @pytest.mark.parametrize("name", ["wohnort.json", "welt_fein.json"])
    def test_ohne_verzeichnis_oder_karte_bleibt_die_alte_seite(self, gebaut, tmp_path, name):
        """Ein Ausfall kostet nichts, solange das Ergebnis vom letzten Mal da
        ist. Nach einem Neuanfang gibt es keines."""
        (tmp_path / name).unlink()
        assert self.schritt("Webseite") == 1 and not gebaut
