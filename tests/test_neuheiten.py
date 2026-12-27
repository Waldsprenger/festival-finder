"""Seit wann kennen wir das? — die Grundlage für „was ist neu".

Zwei Arten von Neuigkeit: ein Festival, das es vorher nicht gab, und eine
Band, die bei einem bekannten Festival dazukommt. Aufgezeichnet wird nicht,
*was wann passiert ist*, sondern *seit wann wir etwas kennen* — deshalb gibt es
keine Rückblickgrenze: Wer nach vierzig Tagen wiederkommt, bekommt vierzig
Tage, wer nach einem halben Jahr wiederkommt, ein halbes Jahr.

Dazu die Ruheregeln: Der erste Lauf meldet nichts, eine Quelle, die einen Tag
schweigt, macht ihre Festivals nicht neu, und ein anderer Name auch nicht.
"""

import json

import pytest

from festivalfinder.kern.festival import Festival
from festivalfinder.werkzeug import neuheiten


def fest(name="Testival", bands=(), jahr="2026", stadt="Kiel", seiten=()):
    return Festival(name=name, jahr=jahr, stadt=stadt,
                    bands={b.lower(): b for b in bands},
                    quellen={f"quelle{n}": url for n, url in enumerate(seiten)})


@pytest.fixture(autouse=True)
def eigene_datei(tmp_path, monkeypatch):
    monkeypatch.setattr(neuheiten, "DATEI", tmp_path / "bestand_verlauf.json")
    return tmp_path


def roh():
    return json.loads(neuheiten.DATEI.read_text(encoding="utf-8"))


def zugaenge(f):
    return neuheiten.zugaenge(neuheiten.lesen(), f.kennung)


class TestErsterLauf:
    def test_er_meldet_nichts(self):
        """Sonst wären beim ersten Mal alle 13.338 Festivals neu."""
        zahlen = neuheiten.verfolgen([fest(), fest(name="Zweitival")],
                                     heute="2026-08-24")
        assert (zahlen["festivals"], zahlen["bands"]) == (0, 0)
        assert zugaenge(fest()) == ("", {})

    def test_der_anfangsbestand_bleibt_stumm_auch_spaeter(self):
        """Der Beginn der Aufzeichnung steht in der Datei — was dieses Datum
        trägt, gilt dauerhaft als „schon immer da"."""
        neuheiten.verfolgen([fest(bands=["Ghost"])], heute="2026-08-24")
        for tag in ("2026-09-01", "2027-02-01"):
            neuheiten.verfolgen([fest(bands=["Ghost"])], heute=tag)
        assert roh()["beginn"] == "2026-08-24"
        assert zugaenge(fest()) == ("", {})


class TestNeueFestivals:
    def test_ein_neues_festival_bekommt_sein_datum(self):
        neuheiten.verfolgen([fest()], heute="2026-08-24")
        zahlen = neuheiten.verfolgen([fest(), fest(name="Neufest")],
                                     heute="2026-08-25")
        assert zahlen["festivals"] == 1
        seit, bands = zugaenge(fest(name="Neufest"))
        assert seit == "2026-08-25"
        assert bands == {}, "beim ersten Sehen ist das Lineup keine eigene Meldung"

    def test_sein_lineup_zaehlt_nicht_zusaetzlich(self):
        """Wer beim ersten Sehen schon dabei war, ist keine eigene Neuigkeit —
        sonst stünde jedes neue Festival zweimal da."""
        neuheiten.verfolgen([fest()], heute="2026-08-24")
        neuheiten.verfolgen([fest(), fest(name="Neufest", bands=["Ghost", "Kadavar"])],
                            heute="2026-08-25")
        assert zugaenge(fest(name="Neufest")) == ("2026-08-25", {})

    def test_das_datum_bleibt_stehen(self):
        neuheiten.verfolgen([fest()], heute="2026-08-24")
        for tag in ("2026-08-25", "2026-09-30"):
            neuheiten.verfolgen([fest(), fest(name="Neufest")], heute=tag)
        assert zugaenge(fest(name="Neufest"))[0] == "2026-08-25"


class TestBestaetigteBands:
    def test_eine_neue_band_bei_einem_bekannten_festival(self):
        """Wacken kennt jeder — interessant wird es, wenn dort Powerwolf
        dazukommt."""
        neuheiten.verfolgen([fest(bands=["Ghost"])], heute="2026-08-24")
        zahlen = neuheiten.verfolgen([fest(bands=["Ghost", "Powerwolf"])],
                                     heute="2026-08-25")
        assert zahlen["bands"] == 1
        assert zugaenge(fest()) == ("", {"Powerwolf": "2026-08-25"})

    def test_ein_unveraendertes_lineup_meldet_nichts(self):
        neuheiten.verfolgen([fest(bands=["Ghost"])], heute="2026-08-24")
        neuheiten.verfolgen([fest(bands=["Ghost"])], heute="2026-08-25")
        assert zugaenge(fest()) == ("", {})

    def test_eine_abgesagte_band_meldet_nichts(self):
        """Aufgezeichnet werden Zugänge. Ein Abgang ist keine Neuigkeit, für
        die jemand geweckt werden will."""
        neuheiten.verfolgen([fest(bands=["Ghost", "Powerwolf"])], heute="2026-08-24")
        neuheiten.verfolgen([fest(bands=["Ghost"])], heute="2026-08-25")
        assert zugaenge(fest()) == ("", {})

    def test_wer_wiederkommt_behaelt_sein_erstes_datum(self):
        """Eine Band, die aus einem Lauf herausfällt und im nächsten wieder
        dasteht, ist keine neue Bestätigung."""
        neuheiten.verfolgen([fest(bands=["Ghost"])], heute="2026-08-24")
        neuheiten.verfolgen([fest(bands=["Ghost", "Powerwolf"])], heute="2026-09-01")
        neuheiten.verfolgen([fest(bands=["Ghost"])], heute="2026-09-02")
        neuheiten.verfolgen([fest(bands=["Ghost", "Powerwolf"])], heute="2026-09-03")
        assert zugaenge(fest())[1] == {"Powerwolf": "2026-09-01"}

    def test_eine_andere_schreibweise_ist_keine_zusage(self):
        """Fiel eine Seite weg, kippte „Motorhead" zu „Motörhead", und die Band
        galt bei allen ihren Festivals als neu bestätigt."""
        neuheiten.verfolgen([fest(bands=["Ghost"])], heute="2026-08-24")
        neuheiten.verfolgen([fest(bands=["Ghost", "Motorhead"])], heute="2026-09-01")
        zahlen = neuheiten.verfolgen([fest(bands=["Ghost", "Motörhead"])], heute="2026-09-08")
        assert zahlen["bands"] == 0
        assert zugaenge(fest())[1] == {"Motörhead": "2026-09-01"}

    def test_ein_kuerzel_ist_keine_zusage(self):
        """Ob „BMTH" aufgelöst wird, entscheidet jeder Lauf für sich."""
        neuheiten.verfolgen([fest(bands=["BMTH"])], heute="2026-08-24")
        zahlen = neuheiten.verfolgen([fest(bands=["Bring Me the Horizon"])], heute="2026-08-31")
        assert zahlen["bands"] == 0

    def test_fehlende_bands_bleiben_sechzig_tage_bekannt(self):
        neuheiten.verfolgen([fest(bands=["Ghost", "Kadavar"])], heute="2026-01-01")
        for tag in ("2026-01-08", "2026-02-10", "2026-02-27"):
            neuheiten.verfolgen([fest(bands=["Ghost"])], heute=tag)
        assert neuheiten.verfolgen([fest(bands=["Ghost", "Kadavar"])],
                                   heute="2026-03-01")["bands"] == 0

        for tag in ("2026-04-01", "2026-05-01"):
            neuheiten.verfolgen([fest(bands=["Ghost"])], heute=tag)
        assert "fehlend" not in roh()["feste"][fest().kennung], "nach zwei Monaten vergessen"
        assert neuheiten.verfolgen([fest(bands=["Ghost", "Kadavar"])],
                                   heute="2026-05-08")["bands"] == 1


class TestWiedererkannt:
    """Name, Ort und Termin nennt die beste Quelle, die ein Fest gerade führt.
    Am 15. Februar 2027 fällt der letzte Stand von festivalticker weg, und
    Hunderte bekannte Feste heißen danach etwas anders."""

    def test_ein_anderer_name_macht_nichts_neu(self):
        neuheiten.verfolgen([fest("Vatertags Rockweekend Open Air", stadt="Wietze",
                                  seiten=["a.de/1", "b.de/1"], bands=["Ghost"])],
                            heute="2027-02-08")
        heute = fest("Vatertags Rock Weekend", stadt="Wietze OT Jeversen",
                     seiten=["b.de/1"], bands=["Ghost"])
        zahlen = neuheiten.verfolgen([heute], heute="2027-02-15")
        assert (zahlen["festivals"], zahlen["bands"]) == (0, 0)
        assert zugaenge(heute) == ("", {})

    def test_ein_bekannter_termin_macht_nichts_neu(self):
        """Wohl aber das Programm, das mit ihm kommt."""
        neuheiten.verfolgen([fest(jahr="", stadt="", seiten=["b.de/1"])], heute="2026-12-28")
        heute = fest(jahr="2027", seiten=["a.de/1", "b.de/1"], bands=["Ghost"])
        zahlen = neuheiten.verfolgen([heute], heute="2027-01-04")
        assert (zahlen["festivals"], zahlen["bands"]) == (0, 1)
        assert zugaenge(heute) == ("", {"Ghost": "2027-01-04"})

    def test_die_naechste_ausgabe_ist_neu(self):
        """Auch wenn dieselbe Seite sie beschreibt, die bisher das letzte Jahr
        beschrieb. Ihr Lineup gilt für das neue Jahr noch nicht."""
        neuheiten.verfolgen([fest(jahr="2026", seiten=["a.de/1"], bands=["Ghost"])],
                            heute="2026-12-28")
        heute = fest(jahr="2027", seiten=["a.de/1"])
        assert neuheiten.verfolgen([heute], heute="2027-01-04")["festivals"] == 1
        assert zugaenge(heute)[0] == "2027-01-04"
        assert "fehlend" not in roh()["feste"][heute.kennung]

    def test_eine_fruehere_zweite_ausgabe_nimmt_nur_die_kennung(self):
        """Bo-Mit-Rock gibt es im März und im September. Kommt der März dazu,
        trägt er die Kennung, unter der bisher der September stand."""
        herbst = fest(seiten=["a.de/herbst"], bands=["Ghost"])
        neuheiten.verfolgen([herbst], heute="2026-01-05")
        herbst.zusatz = "2026-09-12"
        maerz = fest(seiten=["a.de/maerz"])
        assert maerz.kennung != herbst.kennung
        zahlen = neuheiten.verfolgen([maerz, herbst], heute="2026-01-12")
        assert (zahlen["festivals"], zahlen["bands"]) == (1, 0)
        assert (zugaenge(maerz)[0], zugaenge(herbst)[0]) == ("2026-01-12", "")

    def test_aus_zwei_eintraegen_wird_einer(self):
        """„Provinssi" und „Provinssirock" standen als zwei Feste da. Seit sie
        eins sind, kennen wir es so lange wie das ältere, samt beiden Lineups."""
        neuheiten.verfolgen([fest("Provinssi", seiten=["a.de/1"], bands=["Ghost"])],
                            heute="2026-10-05")
        neuheiten.verfolgen([fest("Provinssi", seiten=["a.de/1"], bands=["Ghost"]),
                             fest("Provinssirock", seiten=["b.de/1"], bands=["Kadavar"])],
                            heute="2026-12-21")
        eins = fest("Provinssi", seiten=["a.de/1", "b.de/1"], bands=["Ghost", "Kadavar"])
        assert neuheiten.verfolgen([eins], heute="2026-12-28")["bands"] == 0
        assert zugaenge(eins)[0] == ""


class TestAlterVerlauf:
    """Bis zum 21. Dezember 2026 stand im Verlauf nur die Kennung."""

    ALT = {"beginn": "2026-10-04", "stand": "2026-12-21", "feste": {
        "vatertags rockweekend|2027|wietze": {
            "seit": "2026-11-02", "stand": "2026-12-21", "bands": {"Ghost": "2026-11-02"}}}}
    HEUTE = fest("Vatertags Rock Weekend", jahr="2027", stadt="Wietze",
                 seiten=["b.de/1"], bands=["Ghost"])

    def verlauf(self, inhalt):
        neuheiten.DATEI.write_text(json.dumps(inhalt), encoding="utf-8")

    def bestand(self, inhalt):
        neuheiten.DATEI.with_name("festivals.json").write_text(inhalt, encoding="utf-8")

    def test_die_quellseiten_kennt_der_letzte_bestand(self):
        self.verlauf(self.ALT)
        self.bestand(json.dumps([fest("Vatertags Rockweekend Open Air", jahr="2027",
                                      stadt="Wietze", seiten=["a.de/1", "b.de/1"]).als_json()]))
        zahlen = neuheiten.verfolgen([self.HEUTE], heute="2026-12-28")
        assert (zahlen["festivals"], zahlen["bands"]) == (0, 0)
        assert zugaenge(self.HEUTE) == ("2026-11-02", {})
        assert roh()["feste"][self.HEUTE.kennung]["seiten"] == ["b.de/1"]

    @pytest.mark.parametrize("inhalt", [None, "", "[]", "null", "[{\"name\": "])
    def test_ohne_brauchbaren_bestand_zaehlt_die_kennung(self, inhalt):
        self.verlauf(self.ALT)
        if inhalt is not None:
            self.bestand(inhalt)
        gleich = fest("Vatertags Rockweekend", jahr="2027", stadt="Wietze", seiten=["b.de/1"])
        assert neuheiten.verfolgen([gleich, self.HEUTE], heute="2026-12-28")["festivals"] == 1
        assert zugaenge(gleich)[0] == "2026-11-02"

    @pytest.mark.parametrize("inhalt", [{}, [], None, {"beginn": "2026-10-04"},
                                        {"beginn": "2026-10-04", "stand": "2026-12-21",
                                         "feste": {"testival|2026|kiel": {}, "ohne": {}}}])
    def test_ein_lueckenhafter_verlauf_haelt_den_lauf_nicht_auf(self, inhalt):
        self.verlauf(inhalt)
        neuheiten.verfolgen([fest(bands=["Ghost"])], heute="2026-12-28")
        assert roh()["feste"][fest().kennung]["bands"].keys() == {"Ghost"}


class TestOhneRueckblickgrenze:
    def test_auch_nach_einem_halben_jahr_stimmt_das_datum_noch(self):
        """Die Seite wird über den Winter oft aufgerufen und im Frühling
        selten. Wer nach vierzig Tagen wiederkommt, soll die Änderungen aus
        vierzig Tagen sehen — nicht nichts, weil ein Fenster abgelaufen ist."""
        neuheiten.verfolgen([fest()], heute="2026-01-01")
        neuheiten.verfolgen([fest(), fest(name="Neufest")], heute="2026-02-15")
        for tag in ("2026-04-01", "2026-06-01", "2026-08-01"):
            neuheiten.verfolgen([fest(), fest(name="Neufest")], heute=tag)
        assert zugaenge(fest(name="Neufest"))[0] == "2026-02-15"

    def test_die_datei_waechst_nicht_mit_den_jahren(self):
        """Begrenzt wird über den Bestand, nicht über die Zeit: Was aus allen
        Quellen verschwunden ist, fliegt heraus."""
        dauerhaft = fest(name="Dauerfest")
        neuheiten.verfolgen([dauerhaft] + [fest(name=f"Alt{i}") for i in range(5)],
                            heute="2026-01-01")
        assert len(roh()["feste"]) == 6
        neuheiten.verfolgen([dauerhaft], heute="2026-02-15")
        zahlen = neuheiten.verfolgen([dauerhaft], heute="2026-03-31")
        assert zahlen["bekannt"] == 1

    def test_ein_lauf_nach_langer_pause_urteilt_nicht(self):
        """GitHub schaltet zeitgesteuerte Läufe nach 60 Tagen ohne Aktivität
        ab. Wird danach wieder gesammelt, ist der Bestand nicht neu — es hat
        nur niemand gefragt."""
        alle = [fest(), fest(name="Zweit"), fest(name="Dritt")]
        neuheiten.verfolgen(alle, heute="2026-01-01")
        zahlen = neuheiten.verfolgen(alle, heute="2026-05-01")   # 120 Tage Pause
        assert (zahlen["festivals"], zahlen["bekannt"]) == (0, 3)
        assert zugaenge(fest()) == ("", {})


class TestRuhe:
    def test_eine_quelle_die_einen_tag_schweigt_macht_nichts_neu(self):
        """Solange festivalticker den Serverlauf abwies, fehlten rund 800
        Festivals."""
        neuheiten.verfolgen([fest(), fest(name="Zweit")], heute="2026-08-24")
        neuheiten.verfolgen([fest(name="Zweit")], heute="2026-08-25")
        zahlen = neuheiten.verfolgen([fest(), fest(name="Zweit")], heute="2026-08-26")
        assert zahlen["festivals"] == 0
        assert zugaenge(fest()) == ("", {})

    def test_nach_zwei_monaten_gilt_es_doch_als_neu(self):
        """Länger als die Geduld weg heißt: Es kommt wieder, nicht: Es war die
        ganze Zeit da."""
        dauerhaft = fest(name="Dauerfest")
        neuheiten.verfolgen([fest(), dauerhaft], heute="2026-01-01")
        neuheiten.verfolgen([dauerhaft], heute="2026-06-01")
        zahlen = neuheiten.verfolgen([fest(), dauerhaft], heute="2026-06-02")
        assert zahlen["festivals"] == 1
        assert zugaenge(fest())[0] == "2026-06-02"
