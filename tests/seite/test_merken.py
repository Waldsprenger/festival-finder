"""Merkliste und gemerkte Suchen: was sich ohne Browser prüfen lässt.

Wie sich die Seite verhält, zeigt nur ein Browser. Hier stehen die Stellen, an
denen ein harmlos aussehender Handgriff einen alten Fehler zurückholt.
"""

from .test_rechtstexte import DATENSCHUTZ, skript
from .test_sprachdatei import texte


def rumpf(datei: str, beginn: str) -> str:
    """Was in den geschweiften Klammern steht, die mit `beginn` aufgehen."""
    teile = skript(datei).split(beginn)
    assert len(teile) == 2, f"{datei}: „{beginn}“ kommt {len(teile) - 1}-mal vor"
    tiefe = 1
    for n, zeichen in enumerate(teile[1]):
        tiefe += (zeichen == "{") - (zeichen == "}")
        if not tiefe:
            return teile[1][:n]
    raise AssertionError(f"{datei}: „{beginn}“ geht nicht zu")


class TestMerkliste:
    def test_ein_zweiter_tab_liest_nur(self):
        """Kannten zwei Tabs verschiedene Termine, schrieb jeder seine Fassung
        zurück und weckte damit den anderen: über 13.000 Ereignisse in drei
        Sekunden, bis man einen schloss."""
        lauscher = rumpf("merkliste.js", "addEventListener('storage', (ev) => {")
        assert "laden();" in lauscher
        assert "sichern(" not in lauscher + rumpf("merkliste.js", "function laden() {")

    def test_nach_einem_anderen_wohnort_stimmen_die_kilometer(self):
        """Die Merkliste nannte weiter die Entfernung vom vorigen Ort. Neu
        gezeichnet wird vor dem frühen Ausstieg: Solange noch Fragen offen sind,
        gibt es keine Trefferliste, aber schon eine Merkliste."""
        zeichnen = rumpf("liste.js", "function zeichnen() {")
        assert 0 < zeichnen.find("FF.merkliste.nachziehen();") < zeichnen.find("return;")


def test_die_knoepfe_aus_dem_datenschutztext_gibt_es():
    """Der Text nennt drei Knöpfe beim Namen. Wer einen umbenennt, macht den
    Text falsch."""
    for wort, schluessel in {"Löschen": "lists.delete", "Link kopieren": "lists.share",
                             "In den Kalender": "fav.calendar"}.items():
        assert f"„{wort}“" in DATENSCHUTZ, f"„{wort}“ steht nicht mehr im Text"
        assert texte()[schluessel]["de"].startswith(wort), \
            f"{schluessel} heißt nicht mehr „{wort}“: Datenschutztext nachziehen"
