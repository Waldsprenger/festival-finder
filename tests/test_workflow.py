"""Der Ablauf auf GitHub: was nach einem Abbruch noch läuft und was nicht.

Der gefährlichste Fall steht in keiner Python-Datei: Kommt das Gedächtnis des
letzten Laufs nicht zurück, darf der Lauf auch keines ablegen. Sonst verdeckte
seines das gute, denn zurückgeholt wird immer das jüngste.

Gelesen wird der Text des Workflows, ohne YAML-Paket: Der Lauf auf GitHub
installiert nur, was er zum Arbeiten braucht, und führt diese Tests mit aus.
"""

import re

from festivalfinder.pfade import BASE
from festivalfinder.werkzeug import meldung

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
