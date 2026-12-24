"""Die Wächter des Laufs: Selbstprüfung und Einbruchsmeldung."""

from datetime import date

import pytest

from festivalfinder import cli, pruefung
from festivalfinder.kern.festival import Festival
from festivalfinder.pfade import schreib_json
from festivalfinder.werkzeug import schnappschuss


def festival(**rest):
    grund = dict(name="Testival", jahr="2026", von=date(2026, 6, 1),
                 bis=date(2026, 6, 2), stadt="Kiel", land="DE",
                 lat=54.3, lon=10.1, quellen={"festivalticker": "https://x/y"})
    return Festival(**{**grund, **rest})


class TestStimmigkeit:
    def test_sauberer_bestand_meldet_nichts(self):
        assert pruefung.stimmigkeit([festival()]) == []

    @pytest.mark.parametrize("kaputt,meldung", [
        ({"name": "  "}, "ohne Namen"),
        ({"quellen": {}}, "ohne Quelle"),
        ({"jahr": "2027"}, "Jahr passt nicht zum Termin"),
        ({"bis": date(2026, 5, 1)}, "Ende vor Anfang"),
        ({"lat": 91.0, "lon": -58.4}, "Koordinate ausserhalb der Erde"),
        ({"besucher": "2.000"}, "Besucherzahl keine Zahl"),
        ({"besucher": "99999999"}, "Besucherzahl unplausibel"),
        ({"land": "Bayern"}, "Land nicht erkannt"),
        ({"stadt": "104 45 Athen"}, "Postleitzahl im Ortsfeld"),
        ({"preis": "Pop Punk"}, "Preis ohne Preis"),
        ({"ort": "Tickets Ticket"}, "Spielstätte ist eine Knopfbeschriftung"),
        ({"stadt": "None"}, "Nullwert als Text im Feld"),
        ({"plz": "None"}, "Nullwert als Text im Feld"),
        ({"webseite": "None"}, "Nullwert als Text im Feld"),
        ({"genre": "undefined"}, "Nullwert als Text im Feld"),
        ({"webseite": "www.beispiel.de"}, "Webseite ist keine Adresse"),
    ])
    def test_jeder_widerspruch_wird_gemeldet(self, kaputt, meldung):
        gefunden = pruefung.stimmigkeit([festival(**kaputt)])
        assert any(meldung in z for z in gefunden), gefunden

    def test_ein_ortsname_der_zufaellig_so_heisst_bleibt_unbeanstandet(self):
        """Gemeint ist das Wort allein — „Nonesuch" ist ein Ortsname."""
        assert pruefung.stimmigkeit([festival(stadt="Nonesuch")]) == []

    def test_dublette_faellt_auf(self):
        doppelt = [festival(), festival(quellen={"festivalsunited": "https://a/b"})]
        assert any("Dublette" in z for z in pruefung.stimmigkeit(doppelt))

    def test_zwei_ausgaben_im_jahr_sind_keine_dublette(self):
        """Heartbeatz gibt es im Juni und im September."""
        juni = festival(von=date(2026, 6, 14), bis=date(2026, 6, 14))
        september = festival(von=date(2026, 9, 5), bis=date(2026, 9, 5))
        assert pruefung.stimmigkeit([juni, september]) == []


class TestGeweseneAusgabe:
    def test_terminlos_mit_vergangenem_jahr_im_namen(self):
        """„Big Day Out 2000 Auckland" ist keine offene Ankündigung."""
        alt = festival(name="Big Day Out 2000 Auckland", von=None, bis=None, jahr="")
        assert pruefung.gewesene_ausgabe(alt, 2026) is True

    def test_mit_termin_zaehlt_der_termin(self):
        assert pruefung.gewesene_ausgabe(festival(name="Fest 2000"), 2026) is False

    def test_ohne_jahr_im_namen_bleibt_es_offen(self):
        offen = festival(name="Irgendein Fest", von=None, bis=None, jahr="")
        assert pruefung.gewesene_ausgabe(offen, 2026) is False


class TestAusbeute:
    @pytest.fixture(autouse=True)
    def eigener_stand(self, tmp_path, monkeypatch):
        monkeypatch.setattr(pruefung, "STAND", tmp_path / "quellen_stand.json")

    def test_der_erste_lauf_meldet_nichts(self):
        assert pruefung.ausbeute({"festivalticker": 1000}, 900) == []

    def test_ein_fuenftel_weniger_ist_ein_einbruch(self):
        pruefung.ausbeute({"festivalticker": 1000}, 900)
        warnungen = pruefung.ausbeute({"festivalticker": 700}, 900)
        assert any("700 statt 1000" in w for w in warnungen)

    def test_kein_einziger_fund_ist_die_schlimmste_stoerung(self):
        """Eine Null ist als Maßstab unbrauchbar (`0 < 0 * 0.8` ist falsch) —
        deshalb der eigene Fall. Ohne ihn blieb es fast zwei Wochen lang
        stumm."""
        pruefung.ausbeute({"festivalticker": 0}, 900)
        assert any("kein einziger Fund" in w
                   for w in pruefung.ausbeute({"festivalticker": 0}, 900))

    def test_eine_angehaltene_quelle_hat_nach_einem_neuanfang_nichts(self):
        """Und bekommt nichts mehr. Als Einbruch bliebe das Issue für immer offen
        und der Maßstab für den ganzen Bestand auf dem ersten Wert stehen."""
        for gesamt in (12000, 11000, 10000, 9000):
            assert pruefung.ausbeute({"festivalticker": 0, "wannafest": 1000}, gesamt,
                                     angehalten={"festivalticker"}) == []

    def test_verliert_eine_angehaltene_ihren_stand_faellt_das_auf(self):
        """Er kommt nicht wieder, denn gefragt wird sie nicht mehr."""
        pruefung.ausbeute({"festivalticker": 1900}, 900, angehalten={"festivalticker"})
        for _ in range(2):
            assert pruefung.ausbeute({"festivalticker": 0}, 900, angehalten={"festivalticker"}) == [
                "festivalticker: kein einziger Fund"]

    def test_der_alte_massstab_bleibt_bei_einem_einbruch_stehen(self):
        """Sonst gilt der schlechte Wert ab morgen als normal."""
        pruefung.ausbeute({"festivalticker": 1000}, 900)
        pruefung.ausbeute({"festivalticker": 700}, 900)
        assert any("statt 1000" in w
                   for w in pruefung.ausbeute({"festivalticker": 700}, 900))

    def test_kleine_schwankungen_sind_normal(self):
        pruefung.ausbeute({"festivalticker": 1000}, 900)
        assert pruefung.ausbeute({"festivalticker": 850}, 900) == []

    def test_ein_mitgebrachter_stand_wird_nach_seinem_alter_beurteilt(self):
        """Nicht das Schweigen der Quelle zählt, sondern das Datum."""
        warnungen = pruefung.ausbeute({"festivalticker": 1900}, 900,
                                      {"festivalticker": "2020-01-01"})
        assert any("Tage alt" in w for w in warnungen)

    def test_ein_alter_stand_friert_den_massstab_nicht_ein(self):
        """Den Stand von festivalticker frischte nur ein Lauf von zu Hause auf,
        die Alterswarnung stand also oft wochenlang in jedem Lauf. Zählte sie
        als Einbruch, bliebe
        der Maßstab für immer auf dem höchsten je erreichten Wert stehen — und
        meldete Jahre später einen Einbruch, den es nie gab."""
        alt = {"festivalticker": "2020-01-01"}
        pruefung.ausbeute({"festivalticker": 1900, "jambase": 2000}, 13000, alt)
        # Der Bestand schrumpft langsam, wie er es normalerweise tut
        for gesamt in (12000, 11000, 10000, 9000):
            warnungen = pruefung.ausbeute(
                {"festivalticker": 1900, "jambase": 2000}, gesamt, alt)
            assert not any("Festivals gesamt" in w for w in warnungen), warnungen
        assert any("Tage alt" in w for w in warnungen)

    def test_ein_frischer_mitgebrachter_stand_ist_in_ordnung(self):
        heute = date.today().isoformat()
        assert pruefung.ausbeute({"festivalticker": 1900}, 900,
                                 {"festivalticker": heute}) == []


class TestDubletten:
    """Die Prüfung fragt nach dem Namenskern, nicht nach dem Schlüssel.

    Sonst prüfte sie genau das, was das Zusammenführen ohnehin schon
    zusammengelegt hat — und könnte nie anschlagen.
    """

    def test_umlautschreibung_faellt_auf(self):
        a = festival(name="Glücksgefühle Festival", stadt="Hockenheim")
        b = festival(name="Gluecksgefuehle Festival", stadt="Hockenheim")
        assert any("Dublette" in z for z in pruefung.stimmigkeit([a, b]))

    def test_land_im_namen_faellt_auf(self):
        a = festival(name="Time Warp Festival", stadt="Mannheim")
        b = festival(name="Time Warp Germany", stadt="Mannheim")
        assert any("Dublette" in z for z in pruefung.stimmigkeit([a, b]))

    def test_zwei_feste_am_selben_tag_sind_keine_dublette(self):
        a = festival(name="Gay Pride Festival", stadt="Amsterdam", land="NL")
        b = festival(name="Hunkering Gay Pride Festival", stadt="Amsterdam",
                     land="NL")
        assert pruefung.stimmigkeit([a, b]) == []


def bestand(*termine) -> list[dict]:
    """Der veröffentlichte Bestand, wie data/festivals.json ihn führt."""
    return [{"date_from": von, "date_to": bis} for von, bis in termine]


class TestSchranke:
    """Am 1. Dezember 2026 ging ein Bestand mit 11.001 statt 14.242 Festivals
    hinaus. Die Warnung stand im Bericht, die Seite war trotzdem kleiner."""

    HEUTE = date(2026, 12, 14)

    def test_ein_kleiner_rueckgang_geht_hinaus(self):
        alt = bestand(*[("01.06.2027", "02.06.2027")] * 100)
        neu = [festival(von=date(2027, 6, 1), bis=date(2027, 6, 2))] * 90
        assert pruefung.schranke(neu, alt, self.HEUTE) == ""

    def test_ein_grosser_rueckgang_wird_zurueckgehalten(self):
        alt = bestand(*[("01.06.2027", "02.06.2027")] * 100)
        neu = [festival(von=date(2027, 6, 1), bis=date(2027, 6, 2))] * 80
        grund = pruefung.schranke(neu, alt, self.HEUTE)
        assert "80 statt 100" in grund

    def test_was_vorbei_ist_zaehlt_nicht(self):
        """Im Sommer gehen jede Woche über tausend Festivals zu Ende, im
        Januar der ganze Vorjahrgang. Das ist kein Einbruch."""
        alt = bestand(*[("01.06.2026", "02.06.2026")] * 900,
                      *[("01.06.2027", "02.06.2027")] * 100)
        neu = [festival(von=date(2027, 6, 1), bis=date(2027, 6, 2))] * 100
        assert pruefung.schranke(neu, alt, self.HEUTE) == ""

    def test_terminlose_zaehlen_mit(self):
        alt = bestand(*[("", "")] * 100)
        neu = [festival(von=None, bis=None, jahr="")] * 50
        assert pruefung.schranke(neu, alt, self.HEUTE)

    def test_was_heute_endet_steht_noch_bevor(self):
        alt = bestand(("10.12.2026", "14.12.2026"))
        assert pruefung.schranke([], alt, self.HEUTE)

    def test_ohne_alten_bestand_geht_alles_hinaus(self):
        assert pruefung.schranke([festival()], [], self.HEUTE) == ""

    def test_was_nur_abgeschaltete_quellen_kannten_fehlt_zu_recht(self):
        """Dass eine Quelle ruht oder ganz herausfällt, hat ein Mensch
        entschieden. Ohne die Ausnahme bliebe der alte Bestand samt ihren
        Festivals Woche für Woche stehen."""
        kommend = ("01.06.2027", "02.06.2027")
        alt = [*[{"date_from": kommend[0], "date_to": kommend[1],
                  "sources": {"abgeschaltet": "x"}}] * 30,
               *[{"date_from": kommend[0], "date_to": kommend[1],
                  "sources": {"abgeschaltet": "x", "wannafest": "y"}}] * 10,
               *bestand(*[kommend] * 60)]
        neu = [festival(von=date(2027, 6, 1), bis=date(2027, 6, 2))] * 70
        assert "70 statt 100" in pruefung.schranke(neu, alt, self.HEUTE)
        assert pruefung.schranke(neu, alt, self.HEUTE, aktiv={"wannafest"}) == ""
        # Was auch eine laufende Quelle kannte, zählt weiter: Fehlt es, ist das
        # ein Einbruch wie jeder andere
        assert "50 statt 70" in pruefung.schranke(neu[:50], alt, self.HEUTE,
                                                   aktiv={"wannafest"})


class TestBauenOhneAbgeschalteteQuellen:
    """Ein Push baut aus dem Bestand des letzten Laufs. Stammt der von vor dem
    Abschalten einer Quelle, soll die Seite trotzdem nichts mehr zeigen, was
    nur sie kannte, und nicht mehr auf sie verweisen."""

    def test_nur_was_eine_laufende_quelle_kennt(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cli, "DATA", tmp_path)
        schreib_json(tmp_path / "festivals.json", [
            festival(name="Nur entfernt", quellen={"entfernt": "https://e/1"}).als_json(),
            festival(name="Nur ruhend", quellen={"festivalflyer": "https://f/1"}).als_json(),
            festival(name="Gemischt", quellen={"entfernt": "https://e/2",
                                               "wannafest": "https://w/2"}).als_json(),
            festival(name="Ohne Quelle", quellen={}).als_json()])
        gelesen = {f.name: f for f in cli._festivals_lesen()}
        assert set(gelesen) == {"Gemischt", "Ohne Quelle"}
        assert gelesen["Gemischt"].quellen == {"wannafest": "https://w/2"}


def test_die_adressen_abgeschalteter_quellen():
    bestand = [{"sources": {"entfernt": "https://e/1", "wannafest": "https://w/1"}},
               {"sources": {"wannafest": "https://w/2"}}, {"sources": {}}, {}]
    assert cli.adressen_abgeschalteter(bestand, {"wannafest"}) == ["https://e/1"]


class Ergebnis:
    """So viel von `sammeln.Ergebnis`, wie `rueckgriffe` liest."""

    def __init__(self, funde, uebernommen, mitgebracht=None, takt=None, aeltester=None,
                 parsefehler=None):
        self.funde, self.uebernommen = funde, uebernommen
        self.mitgebracht, self.takt = mitgebracht or {}, takt or {}
        self.aeltester, self.parsefehler = aeltester or {}, parsefehler or {}


class TestRueckgriffe:
    def test_ein_paar_uebernommene_seiten_sind_alltag(self):
        assert pruefung.rueckgriffe(Ergebnis({"jambase": 1000}, {"jambase": 100})) == []

    def test_viele_sind_eine_meldung_wert(self):
        warnungen = pruefung.rueckgriffe(Ergebnis(
            {"jambase": 1000}, {"jambase": 400}, aeltester={"jambase": "2026-11-30"}))
        assert warnungen == ["jambase: 400 von 1000 Datensätzen aus früheren "
                             "Läufen, der älteste vom 2026-11-30"]

    def test_eine_quelle_die_schweigt_wird_gemeldet(self):
        warnungen = pruefung.rueckgriffe(Ergebnis(
            {"festivalalarm": 1391}, {"festivalalarm": 1391},
            mitgebracht={"festivalalarm": "2026-12-07"}))
        assert any("hat nicht geantwortet" in w for w in warnungen)

    def test_ein_umbau_heisst_nicht_schweigen(self):
        """Schweigen gibt sich meist von selbst, an einem Umbau muss jemand arbeiten."""
        warnungen = pruefung.rueckgriffe(Ergebnis(
            {"festileaks": 408}, {"festileaks": 408},
            mitgebracht={"festileaks": "2026-12-28"}, parsefehler={"festileaks": 1}))
        assert warnungen == ["festileaks: ließ sich nicht lesen, vermutlich umgebaut - "
                             "eingesprungen ist ihr Stand vom 2026-12-28 mit 408 Datensätzen"]

    def test_was_von_zu_hause_kommt_darf_schweigen(self, monkeypatch):
        """Den Stand frischt ein Lauf von zu Hause auf — ihr Schweigen ist gewollt."""
        monkeypatch.setattr(schnappschuss, "MITGEBEN", ("festivalticker",))
        assert pruefung.rueckgriffe(Ergebnis(
            {"festivalticker": 2000}, {"festivalticker": 2000},
            mitgebracht={"festivalticker": "2026-12-07"})) == []

    def test_ein_planmaessig_ausgelassener_lauf_ist_keine_stoerung(self):
        assert pruefung.rueckgriffe(Ergebnis(
            {"festivism": 5200}, {"festivism": 5200},
            takt={"festivism": "2026-12-01"})) == []


class TestVerfallen:
    @pytest.fixture(autouse=True)
    def eigener_stand(self, tmp_path, monkeypatch):
        monkeypatch.setattr(pruefung, "STAND", tmp_path / "quellen_stand.json")

    def test_ein_verfallener_stand_sagt_was_zu_tun_ist(self, monkeypatch):
        monkeypatch.setattr(schnappschuss, "MITGEBEN", ("festivalticker",))
        pruefung.ausbeute({"festivalticker": 2000}, 900)
        warnungen = pruefung.ausbeute({"festivalticker": 0}, 900, {},
                                      {"festivalticker": "2026-10-04"})
        assert len(warnungen) == 1
        assert "heimlauf" in warnungen[0] and "kein einziger Fund" not in warnungen[0]

    def test_bei_einer_angehaltenen_steht_es_ein_mal_da(self):
        """Auffrischen kann den Stand niemand. Stünde es jede Woche da, ginge das
        Issue nie wieder zu."""
        wer = {"festivalticker"}
        pruefung.ausbeute({"festivalticker": 1900}, 900, angehalten=wer)
        berichte = [pruefung.ausbeute({"festivalticker": 0}, 900, {},
                                      {"festivalticker": "2026-10-04"}, wer) for _ in range(3)]
        assert [len(b) for b in berichte] == [1, 0, 0]


class TestSchluessel:
    """Woran der Lauf erkennt, ob eine Warnung neu ist — nicht am Wortlaut,
    denn die Zahlen darin ändern sich jede Woche."""

    @pytest.mark.parametrize("warnung,schluessel", [
        ("jambase: 700 statt 1000 Funde", "jambase:einbruch"),
        ("jambase: 600 statt 1000 Funde", "jambase:einbruch"),
        ("festivalalarm: kein einziger Fund", "festivalalarm:leer"),
        ("festivalticker: mitgebrachter Stand vom 2026-10-04 ist 30 Tage alt",
         "festivalticker:alt"),
        ("festivalticker: mitgebrachter Stand vom 2026-10-04 ist 71 Tage alt und "
         "trägt nach 56 Tagen nicht mehr", "festivalticker:verfallen"),
        ("jambase: 400 von 1000 Datensätzen aus früheren Läufen, der älteste vom "
         "2026-11-30", "jambase:teils"),
        ("festileaks: hat nicht geantwortet - eingesprungen ist ihr Stand vom "
         "2026-12-28 mit 408 Datensätzen", "festileaks:schweigt"),
        ("festileaks: ließ sich nicht lesen, vermutlich umgebaut - eingesprungen ist "
         "ihr Stand vom 2026-12-28 mit 408 Datensätzen", "festileaks:unlesbar"),
        ("festivalflyer: ruht, gibt aber wieder Daten heraus", "festivalflyer:offen"),
    ])
    def test_je_art_ein_schluessel(self, warnung, schluessel):
        assert pruefung.schluessel(warnung) == schluessel
