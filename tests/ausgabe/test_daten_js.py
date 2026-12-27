"""Die Auslieferung: Was nicht stimmt, darf nicht raus.

Die Webseite liest jede Zeile über feste Spaltennummern und jede Band über
ihren Index. Stimmt daran etwas nicht, bleibt die Seite leer — und zwar still.
Deshalb geht eine fehlerhafte Zeile nicht hinaus. Sind es viele, bricht der Bau
ab: Dann behält die Veröffentlichung den letzten guten Stand.
"""

import json
import re
from datetime import date

import pytest

from festivalfinder.ausgabe import daten_js
from festivalfinder.ausgabe.daten_js import (als_javascript, datenrahmen,
                                             frueheste_monatsgrenze, pruefe,
                                             schreiben_wenn_neu)
from festivalfinder.kern.festival import Festival
from festivalfinder.kern.text import band_key
from festivalfinder.werkzeug import neuheiten


def zeile(**rest):
    grund = dict(name="Testival", von="2026-06-01", bis="2026-06-02", stadt="Kiel",
                 land="DE", ort="", eur=45.0, preis="45 €", web="", lat=54.3,
                 lon=10.1, lineup=[0], hinweis="", abgesagt=0, genres=[0],
                 preis_start="", besucher=None, einzeln=[])
    grund.update(rest)
    return [grund["name"], grund["von"], grund["bis"], grund["stadt"], grund["land"],
            grund["ort"], grund["eur"], grund["preis"], grund["web"], grund["lat"],
            grund["lon"], grund["lineup"], grund["hinweis"], grund["abgesagt"],
            grund["genres"], grund["preis_start"], grund["besucher"], grund["einzeln"]]


BANDS = ["Powerwolf"]
GENRES = ["rock"]


class TestPruefung:
    def test_saubere_zeile_geht_durch(self):
        pruefe(zeile(), BANDS, GENRES)

    @pytest.mark.parametrize("kaputt,text", [
        ({"name": ""}, "ohne Namen"),
        ({"lineup": [7]}, "Bandnummer"),
        ({"einzeln": [7]}, "Bandnummer"),
        ({"genres": [3]}, "Genrenummer"),
        ({"lon": None}, "Koordinatenhälfte"),
        ({"eur": 99999.0}, "unplausibel"),
        ({"besucher": 3}, "Besucher sind unplausibel"),
        ({"lat": float("nan")}, "not JSON compliant"),
        ({"preis": "45 \ud83c"}, "surrogates not allowed"),    # halbes Emoji
    ])
    def test_fehler_fallen_auf(self, kaputt, text):
        with pytest.raises(ValueError, match=text):
            pruefe(zeile(**kaputt), BANDS, GENRES)

    def test_falsche_spaltenzahl(self):
        with pytest.raises(ValueError, match="18 Spalten"):
            pruefe(zeile()[:12], BANDS, GENRES)

    def test_mit_besucherzahl_geht_durch(self):
        pruefe(zeile(besucher=85000), BANDS, GENRES)


class TestBesucher:
    """Die Zahl für den Größenfilter: aus dem Bestand, wie die Quelle sie nannte."""

    @pytest.mark.parametrize("roh,wert", [
        ("85000", 85000), ("10", 10), ("5000000", 5_000_000),
        ("", None), ("9", None), ("5000001", None), ("ca. 5000", None),
        # Aus der Zeit, als Datumsangaben zu Besucherzahlen wurden
        ("2026060120260602", None),
        # isdigit() hält auch hochgestellte Ziffern für Ziffern, int() nicht
        ("²", None),
    ])
    def test_nur_glaubhafte_zahlen(self, roh, wert):
        assert daten_js.besucher(Festival(name="Testival", besucher=roh)) == wert


def rueckwaerts(inhalt):
    """Wie der Browser: erst die JS-Zeichenkette, dann das JSON.

    `json.loads` läse auch NaN; der Browser nicht."""
    def zeichen(m):
        art, rest = m.group(1)[0], m.group(1)[1:]
        return chr(int(rest, 16)) if art in "xu" else art

    roh = inhalt[inhalt.index("('") + 2: inhalt.rindex("')")]
    js = re.sub(r"\\(x[0-9a-f]{2}|u[0-9a-f]{4}|.)", zeichen, roh)
    return json.loads(js, parse_constant=lambda wort: pytest.fail(f"{wort} in data.js"))


class TestAlsJavascript:
    def test_gewoehnliche_daten(self):
        daten = {"bands": ["Powerwolf", "AC/DC"], "n": 5, "leer": None}
        assert rueckwaerts(als_javascript("DATA", daten)) == daten

    def test_eine_zahl_die_keine_ist(self):
        """Lieber keine Datei als eine, die kein Browser liest."""
        with pytest.raises(ValueError):
            als_javascript("DATA", {"lat": float("nan")})

    def test_apostroph_und_anfuehrungszeichen(self):
        daten = {"bands": ["Manfred Mann's Earth Band", 'Zeichen: "Rock"']}
        assert rueckwaerts(als_javascript("DATA", daten)) == daten

    def test_rueckstrich_bleibt_erhalten(self):
        daten = {"name": "AC\\DC", "pfad": "C:\\Temp"}
        assert rueckwaerts(als_javascript("DATA", daten)) == daten

    def test_script_ende_wird_entschaerft(self):
        """In der gebündelten Einzelseite steht alles in einem <script>."""
        text = als_javascript("DATA", {"name": "</script><b>"})
        assert "</script>" not in text
        assert rueckwaerts(text) == {"name": "</script><b>"}

    def test_kein_kleiner_zeichen_bleibt_stehen(self):
        """Nach „<!--<script" beendet auch </script> den Block nicht mehr, und
        die Einzelseite bliebe leer."""
        daten = {"name": "Rock <!--<script> am See"}
        text = als_javascript("DATA", daten)
        assert "<" not in text
        assert rueckwaerts(text) == daten

    def test_zeilentrenner(self):
        """In JSON erlaubt, in einer JS-Zeichenkette nicht."""
        daten = {"name": "vor\u2028nach"}
        assert rueckwaerts(als_javascript("DATA", daten)) == daten

    def test_der_name_steht_vorn(self):
        assert als_javascript("ORTE_WELT", {}).startswith("window.ORTE_WELT = JSON.parse('")


@pytest.fixture
def eigene_ordner(tmp_path, monkeypatch):
    """Ein ganzer Bau, der weder die echten Daten liest noch die echte Seite schreibt."""
    for name in ("DATA", "SITE"):
        monkeypatch.setattr(daten_js, name, tmp_path)
    monkeypatch.setattr(neuheiten, "DATEI", tmp_path / "bestand_verlauf.json")
    return tmp_path


class TestGemeinsameAuftritte:
    """„Cloudy b2b Ki/Ki" galt als eine Band: Wer Ki/Ki wählte, sah die Time Warp nicht."""

    def fest(self, name, *bands):
        return Festival(name=name, jahr="2027", stadt="Mannheim", land="DE",
                        von=date(2027, 4, 3), bis=date(2027, 4, 3),
                        quellen={"wannafest": f"https://wannafest.com/{name}"},
                        bands={band_key(b): b for b in bands})

    def gebaut(self, ordner, *feste):
        daten_js.bauen(list(feste))
        d = rueckwaerts((ordner / "data.js").read_text(encoding="utf-8"))
        namen = lambda nummern: [d["bands"][b] for b in nummern]   # noqa: E731
        return d, {z[0]: (sorted(namen(z[daten_js.LINEUP])), sorted(namen(z[daten_js.EINZELN])))
                   for z in d["festivals"]}

    def test_wer_dabei_ist_wird_gefunden_und_gezaehlt_wird_der_auftritt(self, eigene_ordner):
        _, zeilen = self.gebaut(
            eigene_ordner,
            self.fest("Time Warp", "Cloudy b2b Ki/Ki", "Sven Väth", "Alarico B3B Chlär b3b Yanamaste"),
            # Allein heißt er so: Unter diesem Namen steht er in der Bandliste
            self.fest("Awakenings", "KI/KI"))
        assert zeilen["Time Warp"] == (
            ["Alarico B3B Chlär b3b Yanamaste", "Cloudy b2b Ki/Ki", "Sven Väth"],
            ["Alarico", "Chlär", "Cloudy", "KI/KI", "Yanamaste"])
        assert zeilen["Awakenings"] == (["KI/KI"], [])

    def test_wer_auch_allein_spielt_steht_nicht_doppelt_da(self, eigene_ordner):
        _, zeilen = self.gebaut(eigene_ordner, self.fest("Time Warp", "Cloudy b2b Ki/Ki", "Cloudy"))
        assert zeilen["Time Warp"] == (["Cloudy", "Cloudy b2b Ki/Ki"], ["Ki/Ki"])

    def test_andere_verbindungen_stehen_auch_in_bandnamen(self, eigene_ordner):
        bands = ["Abor & Tynna", "D-Sturb vs. Mish", "Eraserhead x Xiu Xiu"]
        _, zeilen = self.gebaut(eigene_ordner, self.fest("Testival", *bands))
        assert zeilen["Testival"] == (sorted(bands), [])

    def test_neu_ist_auch_wer_mit_dem_auftritt_dazukam(self, eigene_ordner):
        """Sonst erführe von der Time Warp nicht, wer Ki/Ki in einer Suche gemerkt hat."""
        neuheiten.verfolgen([self.fest("Time Warp", "Cloudy")], heute="2026-12-14")
        jetzt = self.fest("Time Warp", "Cloudy", "Cloudy b2b Ki/Ki")
        neuheiten.verfolgen([jetzt], heute="2026-12-21")
        d, _ = self.gebaut(eigene_ordner, jetzt)
        assert sorted((d["bands"][b], tag) for _, b, tag in d["neu"]["bands"]) == [
            ("Cloudy b2b Ki/Ki", 7), ("Ki/Ki", 7)]


class TestEineZeileKostetNurSichSelbst:
    """Eine einzige Zahl, die keine ist, machte die ganze data.js unlesbar."""

    def bestand(self, anzahl):
        return [Festival(name=f"Fest {n}", jahr="2027", stadt="Kiel", land="DE",
                         von=date(2027, 7, 1), bis=date(2027, 7, 3),
                         quellen={"wannafest": f"https://wannafest.com/{n}"},
                         lat=54.3, lon=10.1, bands={"ghost": "Ghost"}) for n in range(anzahl)]

    def test_das_eine_fehlt_und_die_uebrigen_bleiben(self, eigene_ordner):
        feste = self.bestand(200)
        neuheiten.verfolgen(feste[:-1], heute="2026-12-21")
        neuheiten.verfolgen(feste, heute="2026-12-28")
        feste[3].lat = float("nan")
        feste[5].name = ""
        z = daten_js.bauen(feste)
        d = rueckwaerts((eigene_ordner / "data.js").read_text(encoding="utf-8"))
        assert [f[0] for f in d["festivals"]] == [f"Fest {n}" for n in range(200)
                                                  if n not in (3, 5)]
        assert len(z["ausgelassen"]) == 2 and z["ausgelassen"][0].startswith("'Fest 3': ")
        # „Neu" zeigt auf die Zeile, auf der das Fest jetzt steht
        assert d["neu"]["feste"] == [[197, 7]]
        assert d["festivals"][197][0] == "Fest 199"

    def test_viele_fehler_sind_keiner_der_daten(self, eigene_ordner):
        feste = self.bestand(200)
        for f in feste[:3]:
            f.name = ""
        with pytest.raises(ValueError, match="3 von 200 Festivals"):
            daten_js.bauen(feste)
        assert not (eigene_ordner / "data.js").exists(), "die alte Datei bliebe stehen"


class TestGeodaten:
    """geo.js ändert sich fast nie — und darf deshalb auch nicht neu entstehen.

    Vorher steckten die Geodaten in data.js, und jeder Besucher lud nach jedem
    täglichen Lauf 5 MB neu, die sich nicht geändert hatten.
    """

    @pytest.fixture(autouse=True)
    def eigener_ordner(self, tmp_path, monkeypatch):
        monkeypatch.setattr(daten_js, "SITE", tmp_path)
        return tmp_path

    def test_gleicher_inhalt_gleiche_kennung_keine_neue_datei(self, eigener_ordner):
        k1 = schreiben_wenn_neu("geo.js", "window.GEO = 1;\n")
        zeit = (eigener_ordner / "geo.js").stat().st_mtime_ns
        assert schreiben_wenn_neu("geo.js", "window.GEO = 1;\n") == k1
        assert (eigener_ordner / "geo.js").stat().st_mtime_ns == zeit

    def test_anderer_inhalt_andere_kennung(self, eigener_ordner):
        assert schreiben_wenn_neu("geo.js", "a") != schreiben_wenn_neu("geo.js", "b")
        assert (eigener_ordner / "geo.js").read_text(encoding="utf-8") == "b"


class TestGrenzen:
    def test_datenrahmen_umschliesst_alle_punkte(self):
        zeilen = [zeile(lat=54.3, lon=10.1), zeile(lat=48.1, lon=11.6)]
        lat0, lat1, lon0, lon1 = datenrahmen(zeilen)
        assert lat0 == 48.1 and lat1 == 54.3
        assert lon0 == 10.1 and lon1 == 11.6

    def test_der_rahmen_schliesst_auch_die_raender_ein(self):
        """Gerundet wird nach aussen: round(-46.4137, 2) laege noerdlich des
        suedlichsten Punktes, und die Karte schnitte ihn ab."""
        zeilen = [zeile(lat=-46.4137, lon=-73.5561),
                  zeile(lat=64.1466, lon=178.0042)]
        lat0, lat1, lon0, lon1 = datenrahmen(zeilen)
        for z in zeilen:
            assert lat0 <= z[9] <= lat1 and lon0 <= z[10] <= lon1

    def test_ohne_punkte_der_feine_ausschnitt(self):
        from festivalfinder.kern.orte import FEINRAHMEN
        assert datenrahmen([zeile(lat=None, lon=None)]) == list(FEINRAHMEN)

    def test_kalender_beginnt_am_monatsersten(self):
        """Damit sich nichts einstellen lässt, wofür es keine Daten gibt."""
        assert frueheste_monatsgrenze([zeile(von="2026-05-16", bis="2026-05-17")]) == "2026-05-01"

    def test_ein_fest_ueber_jahre_zieht_den_kalender_nicht_zurueck(self):
        """Musica Mirabilis lief laut Quelle vom Oktober 2022 bis August 2026."""
        zeilen = [zeile(von="2022-10-08", bis="2026-08-15"),
                  zeile(von="2025-09-05", bis="2025-09-07")]
        assert frueheste_monatsgrenze(zeilen) == "2025-09-01"

    def test_ohne_ende_zaehlt_der_beginn(self):
        assert frueheste_monatsgrenze([zeile(von="2026-03-14", bis="")]) == "2026-03-01"

    def test_ohne_termine_keine_untergrenze(self):
        assert frueheste_monatsgrenze([zeile(von="")]) == ""


class TestNeuigkeiten:
    """`D.neu` — seit wann die Seite welches Festival und welche Band kennt."""

    @pytest.fixture(autouse=True)
    def eigene_datei(self, tmp_path, monkeypatch):
        monkeypatch.setattr(neuheiten, "DATEI", tmp_path / "bestand_verlauf.json")
        return tmp_path

    def aufzeichnen(self, laeufe):
        """Mehrere Laeufe nacheinander: [(datum, [Festival, ...]), ...]"""
        for datum, feste in laeufe:
            neuheiten.verfolgen(feste, heute=datum)

    def test_ein_neuzugang_zeigt_auf_seine_zeile(self):
        alt, neu = Festival(name="Altfest", jahr="2026", stadt="Kiel"),             Festival(name="Neufest", jahr="2026", stadt="Kiel")
        self.aufzeichnen([("2026-08-24", [alt]), ("2026-08-27", [alt, neu])])

        d = daten_js.neuigkeiten([alt, neu], {}, {})
        assert d["beginn"] == "2026-08-24"
        assert d["feste"] == [[1, 3]], "Zeile 1, drei Tage nach dem Beginn"
        assert d["bands"] == []

    def test_eine_bestaetigte_band_zeigt_auf_ihre_nummer(self):
        def wacken(*bands):
            return Festival(name="Wacken", jahr="2026", stadt="Wacken",
                            bands={b.lower(): b for b in bands})
        self.aufzeichnen([("2026-08-24", [wacken("Ghost")]),
                          ("2026-08-25", [wacken("Ghost", "Powerwolf")])])

        d = daten_js.neuigkeiten([wacken("Ghost", "Powerwolf")],
                                 {"Ghost": 0, "Powerwolf": 7}, {})
        assert d["feste"] == [], "das Festival selbst ist nicht neu"
        assert d["bands"] == [[0, 7, 1]], "Zeile 0, Band 7, einen Tag nach dem Beginn"

    def test_der_anfangsbestand_kommt_nicht_vor(self):
        """Sonst waere beim ersten Lauf alles neu."""
        f = Festival(name="Testival", jahr="2026", stadt="Kiel",
                     bands={"ghost": "Ghost"})
        self.aufzeichnen([("2026-08-24", [f]), ("2026-08-25", [f])])
        d = daten_js.neuigkeiten([f], {"Ghost": 0}, {})
        assert (d["feste"], d["bands"]) == ([], [])

    def test_eine_band_ohne_nummer_faellt_weg(self):
        """Sie kann aus allen Quellen verschwunden sein — dann gibt es keine
        Zeile, auf die sich die Meldung beziehen koennte."""
        def f(*bands):
            return Festival(name="Testival", jahr="2026", stadt="Kiel",
                            bands={b.lower(): b for b in bands})
        self.aufzeichnen([("2026-08-24", [f("Ghost")]),
                          ("2026-08-25", [f("Ghost", "Powerwolf")])])
        assert daten_js.neuigkeiten([f("Ghost")], {"Ghost": 0}, {})["bands"] == []

    def test_ohne_aufzeichnung_bleibt_es_leer(self):
        d = daten_js.neuigkeiten([], {}, {})
        assert d == {"beginn": "", "feste": [], "bands": []}
