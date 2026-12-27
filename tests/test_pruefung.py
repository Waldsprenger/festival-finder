"""Die Wächter des Laufs: Selbstprüfung und Einbruchsmeldung."""

from datetime import date, timedelta

import pytest

from festivalfinder import cli, pruefung, sammeln
from festivalfinder.kern.festival import Festival
from festivalfinder.kern.fund import fund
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

    @pytest.mark.parametrize("jahr,gewesen", [("2025", True), ("2026", False), ("2027", False)])
    def test_terminlos_mit_einem_jahrgang_der_quelle(self, jahr, gewesen):
        """Ein Festival „2026, Termin offen" ist im Januar 2027 keine
        Ankündigung mehr, auch wenn die Quelle es weiter führt."""
        f = festival(name="Irgendein Fest", von=None, bis=None, jahr=jahr)
        assert pruefung.gewesene_ausgabe(f, 2026) is gewesen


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


def funde(n: int, monat: str, mit: str = "alles") -> list:
    """n Funde eines Monats, mit Line-up und Preis oder ohne."""
    return [fund("wannafest", f"https://w/{monat}/{i}", f"Fest {i}",
                 von=date.fromisoformat(f"{monat}-05"),
                 lineup=["Powerwolf"] if mit in ("alles", "lineup") else [],
                 preis="ab EUR 50,00" if mit in ("alles", "preis") else "")
            for i in range(n)]


class TestKennzahlen:
    def test_gezaehlt_wird_nach_dem_letzten_tag(self):
        liste = [*funde(2, "2027-06"), *funde(1, "2027-07", "nichts"),
                 fund("wannafest", "u", "Silvester", von=date(2026, 12, 30),
                      bis=date(2027, 1, 1), lineup=["Doro"]),
                 fund("wannafest", "u", "Nur Jahrgang", jahr="2027"),
                 fund("wannafest", "u", "Ganz offen")]
        assert pruefung.kennzahlen(liste) == {
            "alle": {"": 1, "2027": 1, "2027-01": 1, "2027-06": 2, "2027-07": 1},
            "lineup": {"2027-01": 1, "2027-06": 2},
            "preis": {"2027-06": 2}}


class TestSchwund:
    """Was unter jeder Schwelle bleibt, die nur den letzten Lauf kennt."""

    @pytest.fixture(autouse=True)
    def eigener_stand(self, tmp_path, monkeypatch):
        monkeypatch.setattr(pruefung, "STAND", tmp_path / "quellen_stand.json")

    @staticmethod
    def lauf(liste, heute, **weiter):
        return pruefung.ausbeute({"wannafest": len(liste)}, 900,
                                 zahlen={"wannafest": pruefung.kennzahlen(liste)},
                                 heute=heute, seit=heute.year, **weiter)

    def test_ein_langsamer_verlust_faellt_auf(self):
        """14 % weniger je Woche: jede für sich normal, nach zwölf Wochen sind
        von tausend Festivals noch 164 da."""
        n, gemeldet = 1000, []
        for woche in range(12):
            gemeldet.append(self.lauf(funde(int(n), "2027-07"),
                                      date(2027, 1, 4) + timedelta(weeks=woche)))
            n *= 0.86
        assert gemeldet[0] == gemeldet[1] == []
        # 1000 → 739: Das ist mehr als ein Viertel
        assert gemeldet[2] == ["wannafest: 739 Festivals nach 2027-01, "
                               "am 2027-01-04 waren es noch 1000"]
        assert all(gemeldet[2:])

    def test_der_sommer_der_zu_ende_geht_ist_kein_verlust(self):
        """Eine Quelle, die nur Kommendes führt, hat im Herbst weniger als im
        Mai. Gezählt wird nur, was nach dem laufenden Monat noch kommt."""
        jahr = {f"2027-{m:02}": n for m, n in
                ((5, 90), (6, 200), (7, 300), (8, 300), (9, 100), (10, 60), (11, 50), (12, 45))}
        for woche in range(26):
            heute = date(2027, 5, 3) + timedelta(weeks=woche)
            liste = [f for monat, n in jahr.items() if monat >= heute.isoformat()[:7]
                     for f in funde(n, monat)]
            warnungen = self.lauf(liste, heute)
            assert not [w for w in warnungen if "waren es noch" in w], (heute, warnungen)

    @pytest.mark.parametrize("rest,wort,art", [
        ("preis", "Line-up", "lineups"), ("lineup", "Preis", "preise")])
    def test_fehlt_auf_einmal_eine_angabe_faellt_das_auf(self, rest, wort, art):
        """Die Zahl der Funde bleibt gleich, wenn eine Quelle ihre Preise
        anders schreibt. Bis Weihnachten 2026 merkte das niemand."""
        self.lauf(funde(100, "2027-07"), date(2027, 1, 4))
        (warnung,) = self.lauf(funde(100, "2027-07", rest), date(2027, 1, 11))
        assert warnung == (f"wannafest: 0 Festivals mit {wort} nach 2027-01, "
                           f"am 2027-01-04 waren es noch 100")
        assert pruefung.schluessel(warnung) == f"wannafest:{art}"
        # … und bleibt stehen, solange sie fehlt
        assert self.lauf(funde(100, "2027-07", rest), date(2027, 1, 18)) == [
            warnung.replace("2027-01-11", "2027-01-18")]

    def test_nach_drei_monaten_ist_der_alte_wert_kein_massstab_mehr(self):
        self.lauf(funde(100, "2027-07"), date(2027, 1, 4))
        assert self.lauf(funde(100, "2027-07", "preis"), date(2027, 4, 12)) == []

    def test_fehlt_das_festival_steht_der_rest_nicht_auch_noch_da(self):
        self.lauf(funde(100, "2027-07"), date(2027, 1, 4))
        self.lauf(funde(85, "2027-07"), date(2027, 1, 11))
        warnungen = self.lauf(funde(70, "2027-07"), date(2027, 1, 18))
        assert len(warnungen) == 1 and "70 Festivals nach" in warnungen[0]

    def test_eine_handvoll_ist_zufall(self):
        self.lauf(funde(30, "2027-07"), date(2027, 1, 4))
        assert self.lauf(funde(30, "2027-07", "preis"), date(2027, 1, 11)) == []

    def test_eine_angehaltene_quelle_schrumpft_zu_recht(self):
        """Gefragt wird sie nicht mehr; ihr Stand läuft ab."""
        wer = {"angehalten": {"wannafest"}}
        for woche, n in enumerate((100, 85, 70)):
            assert self.lauf(funde(n, "2027-07"), date(2027, 1, 4) + timedelta(weeks=woche),
                             **wer) == []


class TestMassstab:
    """Woran sich der nächste Lauf misst — und woran nicht."""

    @pytest.fixture(autouse=True)
    def eigener_stand(self, tmp_path, monkeypatch):
        monkeypatch.setattr(pruefung, "STAND", tmp_path / "quellen_stand.json")

    @staticmethod
    def lauf(liste, seit, **weiter):
        return pruefung.ausbeute({"wannafest": len(liste)}, 900, seit=seit,
                                 zahlen={"wannafest": pruefung.kennzahlen(liste)}, **weiter)

    def test_im_neuen_jahrgang_zaehlt_nur_was_in_ihn_gehoert(self):
        alt, neu = funde(900, "2026-07"), funde(100, "2027-07")
        self.lauf(alt + neu, 2026, heute=date(2026, 12, 28))
        assert self.lauf(neu, 2027, heute=date(2027, 1, 4)) == []

    def test_auch_wenn_die_quelle_das_vorjahr_weiter_nennt(self):
        """Sonst verdeckten 900 vergangene Festivals, dass die kommenden fehlen."""
        alt, neu = funde(900, "2026-07"), funde(100, "2027-07")
        self.lauf(alt + neu, 2026, heute=date(2026, 12, 28))
        assert self.lauf(alt + neu[:30], 2027, heute=date(2027, 1, 4)) == [
            "wannafest: 30 statt 100 Funde"]

    def test_zahlen_ohne_monate_sind_im_neuen_jahrgang_kein_massstab(self):
        """So sieht die Datei aus, die der Lauf vom 21. Dezember 2026 schrieb."""
        schreib_json(pruefung.STAND, {"quellen": {"wannafest": 1000}, "festivals": 900})
        assert self.lauf(funde(700, "2027-07"), 2026, heute=date(2026, 12, 28)) == [
            "wannafest: 700 statt 1000 Funde"]
        schreib_json(pruefung.STAND, {"quellen": {"wannafest": 1000}, "festivals": 900})
        assert self.lauf(funde(100, "2027-07"), 2027, heute=date(2027, 1, 4)) == []

    def test_was_zurueckgehalten_wurde_zaehlt_nicht(self):
        self.lauf(funde(100, "2027-07"), 2026, heute=date(2026, 12, 7))
        vorher = pruefung.STAND.read_bytes()
        assert self.lauf(funde(50, "2027-07"), 2026, heute=date(2026, 12, 14), merken=False)
        assert pruefung.STAND.read_bytes() == vorher

    def test_ein_angenommener_rueckgang_ist_der_neue_massstab(self):
        """Ein Mensch hat nachgesehen: Es sind wirklich weniger geworden. Vorher
        stand die Warnung trotzdem in jedem weiteren Lauf."""
        self.lauf(funde(100, "2027-07"), 2026, heute=date(2026, 12, 7))
        assert self.lauf(funde(50, "2027-07"), 2026, heute=date(2026, 12, 14))
        assert self.lauf(funde(50, "2027-07"), 2026, heute=date(2026, 12, 16), annehmen=True) == []
        assert self.lauf(funde(50, "2027-07"), 2026, heute=date(2026, 12, 21)) == []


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

    def test_verlorene_termine_halten_ihn_zurueck(self):
        """Verlieren die Leser die Termine, wechseln die Festivals nur von einer
        Seite auf die andere: Die Summe bleibt gleich, aber auf der Seite stehen
        Terminlose erst, wenn jemand sie eigens dazuwählt."""
        alt = bestand(*[("01.06.2027", "02.06.2027")] * 100, *[("", "")] * 300)
        offen = festival(von=None, bis=None, jahr="")
        neu = [festival(von=date(2027, 6, 1), bis=date(2027, 6, 2))] * 70 + [offen] * 330
        assert pruefung.schranke(neu, alt, self.HEUTE).startswith(
            "Kommende Festivals mit Termin: 70 statt 100 (-30%)")
        assert pruefung.schranke(neu + neu[:20], alt, self.HEUTE) == ""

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

    def test_was_von_ihr_stammen_kann_steht_nicht_mehr_da(self, tmp_path, monkeypatch):
        """Der Notbehelf, wenn sich der Bestand nicht neu zusammenführen ließ:
        Wer den Preis nannte, ist ihm nicht anzusehen."""
        monkeypatch.setattr(cli, "DATA", tmp_path)
        angaben = dict(preis="ab EUR 40,00", besucher="5000", bands={"x": "Band X"},
                       genre="Metal", webseite="https://fest.test/")
        schreib_json(tmp_path / "festivals.json", [
            festival(name=name, quellen=quellen, **angaben).als_json() for name, quellen in (
                ("Gemischt", {"entfernt": "https://e/2", "wannafest": "https://w/2"}),
                ("Unberührt", {"wannafest": "https://w/3"}))])
        gemischt, unberuehrt = cli._festivals_lesen()
        assert (gemischt.preis, gemischt.besucher, gemischt.genre, gemischt.webseite,
                gemischt.lineup) == ("", "", "", "", [])
        assert gemischt.von and gemischt.name == "Gemischt"
        assert unberuehrt.preis == "ab EUR 40,00" and unberuehrt.lineup == ["Band X"]


def test_die_adressen_abgeschalteter_quellen():
    bestand = [{"sources": {"entfernt": "https://e/1", "wannafest": "https://w/1"}},
               {"sources": {"wannafest": "https://w/2"}}, {"sources": {}}, {}]
    assert cli.adressen_abgeschalteter(bestand, {"wannafest"}) == ["https://e/1"]


def Ergebnis(funde, uebernommen=None, **rest) -> sammeln.Ergebnis:
    return sammeln.Ergebnis(funde=funde, uebernommen=uebernommen or {}, **rest)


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

    def test_eine_uebersicht_die_kaum_noch_etwas_nennt(self):
        assert pruefung.rueckgriffe(Ergebnis({"wannafest": 1000}, ungenannt={"wannafest": 100})) == []
        (warnung,) = pruefung.rueckgriffe(
            Ergebnis({"wannafest": 1000}, ungenannt={"wannafest": 400}))
        assert "400 bekannte Festivals fehlen in der Übersicht" in warnung

    def test_seiten_an_denen_der_leser_scheitert(self):
        """Gezählt wurden sie, nur stand die Zahl nirgends, wo sie jemand sah."""
        def warnungen(n):
            return pruefung.rueckgriffe(Ergebnis(
                {"wannafest": 900}, parsefehler={"wannafest": n}, seiten={"wannafest": 1000}))
        assert warnungen(4) == []
        assert warnungen(20) == ["wannafest: 20 von 1000 Seiten nicht lesbar"]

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
        ("wannafest: 400 bekannte Festivals fehlen in der Übersicht und wurden einzeln "
         "gefragt - neue bleiben so unentdeckt", "wannafest:uebersicht"),
        ("wannafest: 20 von 1000 Seiten nicht lesbar", "wannafest:seiten"),
        ("wannafest: 739 Festivals nach 2027-01, am 2027-01-04 waren es noch 1000",
         "wannafest:schwund"),
        ("wannafest: 9 Festivals mit Termin nach 2027-01, am 2027-01-04 waren es noch 100",
         "wannafest:termine"),
        ("Widerspruch in den Daten: 3x Ende vor Anfang", "widerspruch:Ende vor Anfang"),
        ("Widerspruch in den Daten: 12x Ende vor Anfang", "widerspruch:Ende vor Anfang"),
        ("Widerspruch in den Daten: 1x Dublette", "widerspruch:Dublette"),
    ])
    def test_je_art_ein_schluessel(self, warnung, schluessel):
        assert pruefung.schluessel(warnung) == schluessel
