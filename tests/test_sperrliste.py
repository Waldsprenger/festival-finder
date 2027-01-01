"""Was jemand herausgenommen haben will: `data/gesperrt.json`.

Gepflegt wird die Datei von Hand auf der Webseite von GitHub. Ein Tippfehler darf
weder den Lauf kosten noch die Sperren, die schon darin stehen. Die mitgelieferte
Datei selbst prüft hier niemand: Diese Tests laufen vor jedem Lauf, und ein
vergessenes Komma hielte sonst alles auf.
"""

import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from festivalfinder import cli, pruefung, sammeln, sperrliste
from festivalfinder.ausgabe import dateien
from festivalfinder.kern.festival import Festival
from festivalfinder.kern.fund import fund
from festivalfinder.pfade import SITE, schreib_json
from festivalfinder.werkzeug import chronik, neuheiten, preisverlauf


@pytest.fixture
def lesen(tmp_path):
    """Die Liste aus einem Text, wie er in der Datei steht."""
    def aus(text):
        (tmp_path / "gesperrt.json").write_text(text, encoding="utf-8")
        return sperrliste.lesen(tmp_path / "gesperrt.json")
    return aus


def rechner(*namen):
    return json.dumps({"rechner": namen, "festivals": []})


def feste(*eintraege):
    return json.dumps({"rechner": [], "festivals": eintraege})


class TestLinks:
    @pytest.mark.parametrize("sperre,adresse,weg", [
        ("beispiel.de", "https://beispiel.de", True),
        ("beispiel.de", "https://www.beispiel.de/tickets?tag=1", True),
        ("beispiel.de", "http://tickets.beispiel.de/", True),
        ("beispiel.de", "https://meinbeispiel.de/", False),
        ("beispiel.de", "https://beispiel.de.com/", False),
        # Eingefügt wird, was der Browser hergibt
        (" https://WWW.Beispiel.de/ ", "https://beispiel.de/tickets", True),
        # Ein Eintrag bei Eventbrite sperrt nicht ganz Eventbrite
        ("https://www.eventbrite.de/e/123/", "https://www.eventbrite.de/e/123?lang=de", True),
        ("https://www.eventbrite.de/e/123", "https://www.eventbrite.de/e/1234", False),
        ("https://www.eventbrite.de/e/123", "https://www.eventbrite.de/e/9", False),
        ("shop.de/?id=5", "https://shop.de/?id=5&lang=de", True),
        # Aus der Adresszeile kopiert steht der Umlaut verschlüsselt da
        ("xn--wnnstock-65a.de", "https://wünnstock.de/", True),
        ("wünnstock.de", "https://wünnstock.de/", True),
    ])
    def test_welche_links_wegfallen(self, lesen, sperre, adresse, weg):
        liste = lesen(rechner(sperre))
        assert liste.fehler == []
        assert liste.link(adresse) is weg

    def test_der_eintrag_bleibt_nur_der_link_geht(self, lesen):
        a, b = (Festival(name=n, webseite=w) for n, w in (
            ("Rock am See", "https://tickets.beispiel.de/1"), ("Jazz am See", "https://jazz.de")))
        assert lesen(rechner("beispiel.de")).anwenden([a, b]) == [a, b]
        assert (a.webseite, b.webseite) == ("", "https://jazz.de")

    @pytest.mark.parametrize("unsinn", ["beispiel", "beispiel de", "a.de, b.de", "", 5, None,
                                        {"name": "Rock am See"}, "http://[beispiel.de"])
    def test_was_kein_rechnername_ist(self, lesen, unsinn):
        liste = lesen(rechner(unsinn, "gut.de"))
        assert liste.adressen == [("gut.de", "")]
        assert len(liste.fehler) == 1 and "gilt nicht" in liste.fehler[0]


class TestFestivals:
    def weg(self, liste, name, stadt="", jahr="", ort=""):
        return liste.anwenden([Festival(name=name, stadt=stadt, jahr=jahr, ort=ort)]) == []

    def test_der_name_genuegt_und_gilt_fuer_jedes_jahr(self, lesen):
        for liste in (lesen(feste({"name": "Rock am See"})), lesen(feste("Rock am See"))):
            assert self.weg(liste, "Rock am See", "Konstanz", "2027")
            # So nennt es im nächsten Jahr eine andere Quelle
            assert self.weg(liste, "Rock am See Festival 2028", "Konstanz", "2028")
            assert not self.weg(liste, "Rock am Ring", "Nürburg", "2027")

    def test_ort_und_jahr_grenzen_ein(self, lesen):
        liste = lesen(feste({"name": "Schlagernacht des Jahres", "ort": "Dortmund", "jahr": 2027}))
        assert self.weg(liste, "Schlagernacht des Jahres", "Dortmund", "2027")
        assert not self.weg(liste, "Schlagernacht des Jahres", "Mannheim", "2027")
        assert not self.weg(liste, "Schlagernacht des Jahres", "Dortmund", "2028")
        assert not self.weg(liste, "Schlagernacht des Jahres", "", "2027")

    @pytest.mark.parametrize("ort", ["Mannheim", "68161 Mannheim", "Maimarkthalle, Mannheim, DE"])
    def test_der_ort_wie_er_auf_der_karte_steht(self, lesen, ort):
        liste = lesen(feste({"name": "Time Warp", "ort": ort}))
        assert self.weg(liste, "Time Warp", "Mannheim", "2027", ort="Maimarkthalle")
        assert not self.weg(liste, "Time Warp", "Santiago", "2027")

    @pytest.mark.parametrize("unsinn", [{}, {"name": ""}, {"ort": "Kiel"}, "", 7, None, [],
                                        # Ohne Meldung gälte die Sperre für jeden Ort
                                        {"name": "Blues Festival", "stadt": "Kiel"},
                                        {"name": "Blues Festival", "jahr": "27"}])
    def test_was_kein_festival_ist(self, lesen, unsinn):
        liste = lesen(feste(unsinn, "Rock am See"))
        assert [name for name, _, _ in liste.festivals] == ["rock am see"]
        assert len(liste.fehler) == 1 and "gilt nicht" in liste.fehler[0]


GUT = """{
  "rechner": [
    "beispiel.de",
    "anderes.de"
  ],
  "festivals": [
    {"name": "Rock am See", "ort": "Konstanz"},
    {"name": "Jazz am See"}
  ]
}
"""


class TestDieDateiVonHand:
    def gilt(self, liste):
        return (sorted(r for r, _ in liste.adressen), sorted(n for n, _, _ in liste.festivals))

    ALLES = (["anderes.de", "beispiel.de"], ["jazz am see", "rock am see"])

    def test_richtig_geschrieben(self, lesen):
        liste = lesen(GUT)
        assert self.gilt(liste) == self.ALLES and liste.fehler == []

    @pytest.mark.parametrize("alt,neu,hinweis", [
        ('"beispiel.de",', '"beispiel.de"', "über Zeile 4"),       # Komma vergessen
        ('"anderes.de"', '"anderes.de",', "über Zeile"),           # eines zu viel
        ('"Konstanz"},', '"Konstanz"}', "über Zeile 8"),
        ('"beispiel.de"', '„beispiel.de“', "über Zeile 3"),        # vom Telefon
        ('{"name": "Jazz am See"}', '{“name”: “Jazz am See”}', "über Zeile 8"),
        # Aus der Anleitung kopiert
        ('{"name": "Jazz', '{\u00a0"name":\u00a0"Jazz', "über Zeile 8"),
        ("\n}\n", "\n", "über Zeile 10"),                          # letzte Klammer gelöscht
        # Json nähme von zwei gleichnamigen Abschnitten nur den zweiten
        ('"anderes.de"\n  ],', '"anderes.de"\n  ],\n  "rechner": [\n  ],', "„rechner“ steht doppelt"),
    ])
    def test_ein_tippfehler_hebt_keine_sperre_auf(self, lesen, alt, neu, hinweis):
        assert alt in GUT
        liste = lesen(GUT.replace(alt, neu, 1))
        assert self.gilt(liste) == self.ALLES
        assert len(liste.fehler) == 1 and hinweis in liste.fehler[0]
        assert liste.fehler[0].startswith("gesperrt.json: Die Sperren gelten, aber ")

    def test_eine_unlesbare_zeile_kostet_nur_sich_selbst(self, lesen):
        liste = lesen(GUT.replace('"beispiel.de"', '"beispiel.de'))
        assert self.gilt(liste) == (["anderes.de"], self.ALLES[1])
        assert len(liste.fehler) == 1 and "Zeile 3 ist nicht lesbar" in liste.fehler[0]

    def test_ein_abschnitt_den_es_nicht_gibt(self, lesen):
        liste = lesen(GUT.replace('"festivals"', '"festival"'))
        assert self.gilt(liste) == (self.ALLES[0], [])
        assert len(liste.fehler) == 2 and "Abschnitt „festival“" in liste.fehler[0]

    @pytest.mark.parametrize("inhalt", ["", "  \n", "{}", '{"rechner": [], "festivals": []}',
                                        '\ufeff{"rechner": [\n  ],\n  "festivals": [\n  ]\n}'])
    def test_leer(self, lesen, inhalt):
        assert lesen(inhalt) == sperrliste.Sperrliste()

    def test_ohne_datei(self, tmp_path):
        assert sperrliste.lesen(tmp_path / "fehlt.json") == sperrliste.Sperrliste()

    @pytest.mark.parametrize("inhalt", ["[", "null", "5", '["a.de"]', "Rock am See", "}{", '"',
                                        '{"rechner": "a.de", "festivals": {"name": "X"}}'])
    def test_nichts_davon_wirft(self, lesen, inhalt):
        lesen(inhalt).anwenden([Festival(name="Rock am See", webseite="https://b.de")])


class TestImLauf:
    def test_ein_push_baut_ohne_das_gesperrte(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cli, "DATA", tmp_path)
        monkeypatch.setattr(sperrliste, "DATEI", tmp_path / "gesperrt.json")
        schreib_json(tmp_path / "festivals.json", [
            Festival(name=n, stadt="Kiel", jahr="2027", webseite=w, quellen={"wannafest": n}).als_json()
            for n, w in (("Rock am See", ""), ("Jazz am See", "https://www.beispiel.de/"),
                         ("Folk am See", "https://folk.de/"))])
        assert len(cli._festivals_lesen()) == 3, "ohne die Datei bleibt alles"
        (tmp_path / "gesperrt.json").write_text(GUT, encoding="utf-8")
        assert {f.name: f.webseite for f in cli._festivals_lesen()} == {
            "Rock am See": "", "Folk am See": "https://folk.de/"}

    def test_ein_montagslauf_bringt_es_nicht_zurueck(self, tmp_path, monkeypatch):
        """Die Quellen führen es ja weiter, und der Bestand kennt noch die letzte Ausgabe.

        Erst damit stimmt, was das Impressum zusagt. Bis Januar 2027 stand dort,
        beim Verlinken seien keine Rechtsverstöße erkennbar gewesen; nachgesehen
        hatte niemand."""
        impressum = " ".join((SITE / "impressum.html").read_text(encoding="utf-8").split())
        assert "nicht einzeln geprüft. Nach einem Hinweis entferne ich sie." in impressum
        assert "keine Rechtsverstöße erkennbar" not in impressum

        for modul in (cli, dateien):
            monkeypatch.setattr(modul, "DATA", tmp_path)
        monkeypatch.setattr(cli, "DATENSTAND", tmp_path / "datenstand.json")
        monkeypatch.setattr(pruefung, "STAND", tmp_path / "quellen_stand.json")
        for modul in (sperrliste, chronik, neuheiten, preisverlauf):
            monkeypatch.setattr(modul, "DATEI", tmp_path / modul.DATEI.name)
        (tmp_path / "gesperrt.json").write_text(GUT, encoding="utf-8")

        im = lambda tage: date.today() + timedelta(tage)   # noqa: E731
        schreib_json(tmp_path / "festivals.json", [Festival(
            name=n, stadt="Konstanz", land="DE", von=im(-90), bis=im(-90), jahr=str(im(-90).year),
            quellen={"wannafest": n}).als_json() for n in ("Rock am See", "Blues am See")])
        funde = [fund("wannafest", f"https://wannafest.com/{n}", n, stadt="Konstanz", land="DE",
                      von=im(200), bis=im(200), webseite=w)
                 for n, w in (("Rock am See", ""), ("Folk am See", "https://www.beispiel.de/"))]
        monkeypatch.setattr(sammeln, "funde_sammeln", lambda *a, **k: (
            funde, sammeln.Ergebnis(funde={"wannafest": 2}, frisch={"wannafest": 2})))
        monkeypatch.setattr(cli, "_netz", lambda args: SimpleNamespace(
            haus_vergessen=lambda haeuser: 0,
            vergessen=lambda adressen: 0, fehlgeschlagen=[], verschwunden=[], meldungen=[],
            bestaetigt={}, unveraendert={}, ausgelassen={}, verboten={}))

        assert cli.main(["sammeln", "--offline"]) == 0
        bestand = json.loads((tmp_path / "festivals.json").read_text(encoding="utf-8"))
        assert sorted((f["name"], f["website"]) for f in bestand) == [
            ("Blues am See", ""), ("Folk am See", "")]
