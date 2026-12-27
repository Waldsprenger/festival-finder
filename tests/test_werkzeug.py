"""Preisgeschichte und mitgebrachter Stand.

Zwei Dateien, die nirgends sonst stehen: Was in ihnen verloren geht, ist
verloren. Deshalb hat jede von beiden eine Regel, die sie davor schützt.
"""

import gzip
import json
from datetime import date

import pytest

from festivalfinder.kern.festival import Festival
from festivalfinder.kern.fund import fund
from festivalfinder.kern.zeit import aus_deutsch
from festivalfinder.werkzeug import preisverlauf, schnappschuss


# --------------------------------------------------------------------------
# Preisgeschichte
# --------------------------------------------------------------------------

def fest(preis, name="Testival", jahr="2026", stadt="Kiel"):
    return Festival(name=name, jahr=jahr, stadt=stadt, preis=preis)


@pytest.fixture
def verlaufsdatei(tmp_path, monkeypatch):
    ziel = tmp_path / "preis_verlauf.json"
    monkeypatch.setattr(preisverlauf, "DATEI", ziel)
    return ziel


class TestPreisverlauf:
    def test_erster_lauf_merkt_sich_den_preis(self, verlaufsdatei):
        f = fest("VVK 89 €")
        preisverlauf.verfolgen([f], heute="2026-08-21")
        assert f.preis_start == ""            # noch keine Änderung
        gespeichert = json.loads(verlaufsdatei.read_text(encoding="utf-8"))
        assert gespeichert["testival|2026|kiel"] == {
            "erst": "VVK 89 €", "seit": "2026-08-21",
            "aktuell": "VVK 89 €", "stand": "2026-08-21"}

    def test_gestiegener_preis_nennt_den_start(self, verlaufsdatei):
        preisverlauf.verfolgen([fest("VVK 89 €")], heute="2026-08-21")
        f = fest("VVK 129 €")
        preisverlauf.verfolgen([f], heute="2026-09-15")
        assert f.preis_start == "VVK 89 €"
        assert f.preis_start_seit == "2026-08-21"

    def test_der_start_bleibt_der_start(self, verlaufsdatei):
        preisverlauf.verfolgen([fest("VVK 89 €")], heute="2026-08-21")
        preisverlauf.verfolgen([fest("VVK 129 €")], heute="2026-09-15")
        f = fest("VVK 149 €")
        preisverlauf.verfolgen([f], heute="2026-10-01")
        assert f.preis_start == "VVK 89 €"     # nicht 129
        assert f.preis_start_seit == "2026-08-21"

    def test_unveraenderter_preis_bleibt_ohne_zusatz(self, verlaufsdatei):
        preisverlauf.verfolgen([fest("VVK 89 €")], heute="2026-08-21")
        f = fest("VVK 89 €")
        preisverlauf.verfolgen([f], heute="2026-09-15")
        assert f.preis_start == ""

    def test_ein_fehlendes_festival_bleibt_erst_einmal_stehen(self, verlaufsdatei):
        """An dem Tag, an dem eine Quelle den Lauf abwies, fehlten 800
        Festivals auf einmal. Ihre Geschichte zu löschen hieße, den Startpreis
        beim nächsten Auftauchen neu zu erfinden."""
        preisverlauf.verfolgen([fest("89 €", name="Altfest")], heute="2026-08-21")
        preisverlauf.verfolgen([fest("89 €", name="Neufest")], heute="2026-08-22")
        verlauf = json.loads(verlaufsdatei.read_text(encoding="utf-8"))
        assert sorted(verlauf) == ["altfest|2026|kiel", "neufest|2026|kiel"]

    def test_nach_zwei_monaten_faellt_es_heraus(self, verlaufsdatei):
        preisverlauf.verfolgen([fest("89 €", name="Altfest")], heute="2026-06-01")
        preisverlauf.verfolgen([fest("89 €", name="Neufest")], heute="2026-08-22")
        verlauf = json.loads(verlaufsdatei.read_text(encoding="utf-8"))
        assert list(verlauf) == ["neufest|2026|kiel"]

    def test_die_geduld_zaehlt_ab_dem_letzten_sehen(self, verlaufsdatei):
        """Nicht ab der letzten Preisänderung. Ein Preis, der ein halbes Jahr
        gleich bleibt, ist der Normalfall — gälte sein Alter, fielen genau die
        Einträge zuerst heraus, die die Geduld schützen soll."""
        for tag in ("2026-01-05", "2026-04-05", "2026-06-30"):
            preisverlauf.verfolgen([fest("89 €", name="Altfest")], heute=tag)
        # Einen Tag später fehlt es - und muss trotzdem stehen bleiben
        preisverlauf.verfolgen([fest("89 €", name="Neufest")], heute="2026-07-01")
        verlauf = json.loads(verlaufsdatei.read_text(encoding="utf-8"))
        assert "altfest|2026|kiel" in verlauf, verlauf
        assert verlauf["altfest|2026|kiel"]["seit"] == "2026-01-05"

    def test_der_startpreis_ueberlebt_eine_luecke(self, verlaufsdatei):
        preisverlauf.verfolgen([fest("89 €")], heute="2026-06-01")
        preisverlauf.verfolgen([], heute="2026-06-02")          # Quelle schweigt
        f = fest("99 €")
        preisverlauf.verfolgen([f], heute="2026-06-03")
        assert f.preis_start == "89 €"
        assert f.preis_start_seit == "2026-06-01"

    def test_festivals_ohne_preis_stehen_nicht_drin(self, verlaufsdatei):
        preisverlauf.verfolgen([fest("")], heute="2026-08-21")
        assert json.loads(verlaufsdatei.read_text(encoding="utf-8")) == {}

    def test_jahrgaenge_werden_getrennt_gefuehrt(self, verlaufsdatei):
        zahlen = preisverlauf.verfolgen(
            [fest("89 €", jahr="2026"), fest("99 €", jahr="2027")], heute="2026-08-21")
        assert zahlen["beobachtet"] == 2

    def test_zaehlt_die_aenderungen(self, verlaufsdatei):
        preisverlauf.verfolgen([fest("89 €")], heute="2026-08-21")
        zahlen = preisverlauf.verfolgen([fest("129 €")], heute="2026-09-15")
        assert zahlen["geändert"] == 1

    @pytest.mark.parametrize("erst,jetzt", [
        ("VVK ab 220,00 € - Tickets kaufen", "VVK 220 €"),      # Aalener Jazzfest
        ("ab CHF 110", "ab CHF 110,00"),
        ("VVK25€ , AK30€", "VVK 25 € , AK 30 €"),
        ("VVK 59 €", "VVK 59 € | Samstag 30 €"),                # nur etwas dazu
        ("VVK 2.800 CZK", "VVK 115 €"),                         # andere Währung
    ])
    def test_ein_anderer_wortlaut_ist_kein_anderer_preis(self, verlaufsdatei, erst, jetzt):
        preisverlauf.verfolgen([fest(erst)], heute="2026-12-28")
        f = fest(jetzt)
        zahlen = preisverlauf.verfolgen([f], heute="2027-01-04")
        assert f.preis_start == ""
        assert zahlen["geändert"] == 0

    def test_ein_unlesbarer_erster_preis_zaehlt_nicht(self, verlaufsdatei):
        """Between Mountains: Im August stand „ab EUR ,00" da."""
        verlaufsdatei.write_text(json.dumps({"testival|2026|kiel": {
            "erst": "ab EUR ,00", "seit": "2026-08-21",
            "aktuell": "ab EUR ,00", "stand": "2026-12-21"}}), encoding="utf-8")
        f = fest("ab EUR 80,00")
        preisverlauf.verfolgen([f], heute="2026-12-28")
        assert f.preis_start == ""
        f = fest("ab EUR 95,00")
        preisverlauf.verfolgen([f], heute="2027-01-04")
        assert (f.preis_start, f.preis_start_seit) == ("ab EUR 80,00", "2026-12-28")

    def test_die_bahnwerbung_faellt_aus_der_geschichte(self, verlaufsdatei):
        """Zürich Openair: „ab CHF 114,00 (zum Start: ab 12,90 Eur)"."""
        verlaufsdatei.write_text(json.dumps({"testival|2026|kiel": {
            "erst": "ab 12,90 Eur", "seit": "2026-08-21",
            "aktuell": "ab CHF 114,00", "stand": "2026-12-21"}}), encoding="utf-8")
        f = fest("ab CHF 114,00")
        preisverlauf.verfolgen([f], heute="2026-12-28")
        assert f.preis_start == ""
        assert "12,90" not in verlaufsdatei.read_text(encoding="utf-8")

    @pytest.mark.parametrize("inhalt", ["", "{}", "null",
                                        '{"testival|2026|kiel": {"aktuell": "VVK 5 €"}}'])
    def test_eine_leere_oder_halbe_datei(self, verlaufsdatei, inhalt):
        verlaufsdatei.write_text(inhalt, encoding="utf-8")
        f = fest("VVK 89 €")
        assert preisverlauf.verfolgen([f], heute="2026-12-28")["beobachtet"] == 1
        assert f.preis_start == ""


class TestPreisquelle:
    """Fällt eine Quelle weg, übernimmt eine andere den Preis. Am 15. Februar
    2027 verfällt der letzte Stand von festivalticker: 61 kommende Festivals
    hätten danach einen Startpreis getragen, den es nie gab — Brickmosh
    „Festivalticket ca. 23€+VVK (zum Start: VVK 27 €)"."""

    SEITEN = {"festivalticker": "https://ft/brickmosh", "festivalhopper": "https://fh/brickmosh"}

    def lauf(self, tag, **preise):
        """Ein Lauf, in dem die genannten Quellen die genannten Preise nennen;
        den ersten davon trägt das Festival."""
        f = fest(next(iter(preise.values())))
        f.quellen = {q: self.SEITEN[q] for q in preise}
        preisverlauf.verfolgen([f], heute=tag, funde=[
            fund(q, self.SEITEN[q], "Testival", preis=p) for q, p in preise.items()])
        return f

    def test_wer_den_preis_nennt_steht_dabei(self, verlaufsdatei):
        self.lauf("2026-12-28", festivalticker="VVK 27 €",
                  festivalhopper="Festivalticket ca. 23€+VVK")
        (eintrag,) = json.loads(verlaufsdatei.read_text(encoding="utf-8")).values()
        assert eintrag["quelle"] == "festivalticker"

    def test_uebernimmt_eine_andere_quelle_beginnt_es_neu(self, verlaufsdatei):
        self.lauf("2026-12-28", festivalticker="VVK 27 €")
        f = self.lauf("2027-02-15", festivalhopper="VVK 23 €")
        assert f.preis_start == ""
        # Ab hier zählt, was die neue Quelle sagt
        f = self.lauf("2027-03-01", festivalhopper="VVK 25 €")
        assert (f.preis_start, f.preis_start_seit) == ("VVK 23 €", "2027-02-15")

    @pytest.mark.parametrize("erst,jetzt", [("VVK 27 €", "AK 32 €"),
                                            ("Kostenlos", "VVK 10 €")])
    def test_dieselbe_quelle_in_anderer_form(self, verlaufsdatei, erst, jetzt):
        self.lauf("2026-12-28", festivalticker=erst)
        assert self.lauf("2027-01-04", festivalticker=jetzt).preis_start == erst

    @pytest.mark.parametrize("erst,jetzt,start", [
        # Andernach Rockt: erst festivalhopper, jetzt festivalticker
        ("Festivalticket ca. 30€+VVK", "VVK 55 €", ""),
        ("ab NOK 995,00", "ab NOK 1.099,00", "ab NOK 995,00"),
    ])
    def test_ohne_quelle_entscheidet_die_handschrift(self, verlaufsdatei, erst, jetzt, start):
        """Einträge von vor Weihnachten 2026 nennen ihre Quelle nicht."""
        verlaufsdatei.write_text(json.dumps({"testival|2026|kiel": {
            "erst": erst, "seit": "2026-08-21", "aktuell": jetzt,
            "stand": "2026-12-21"}}), encoding="utf-8")
        f = self.lauf("2026-12-28", festivalticker=jetzt)
        assert f.preis_start == start
        (eintrag,) = json.loads(verlaufsdatei.read_text(encoding="utf-8")).values()
        assert eintrag["quelle"] == "festivalticker"


# --------------------------------------------------------------------------
# Mitgebrachter Stand
# --------------------------------------------------------------------------

@pytest.fixture
def ordner(tmp_path, monkeypatch):
    monkeypatch.setattr(schnappschuss, "ORDNER", tmp_path / "schnappschuss")
    return tmp_path


def satz(name="Testival"):
    return fund("festivalticker", f"https://ft/{name}", name,
                von=aus_deutsch("01.06.2026"), stadt="Kiel", land="DE",
                lineup=["Powerwolf"])


class TestSchnappschuss:
    def test_hin_und_zurueck(self, ordner):
        assert schnappschuss.schreiben("festivalticker", [satz()]) is True
        funde, datum = schnappschuss.lesen("festivalticker")
        assert len(funde) == 1
        assert funde[0] == satz()
        assert datum == date.today().isoformat()

    def test_ein_lauf_ohne_funde_leert_nichts(self, ordner):
        """Sonst löschte ausgerechnet der Lauf, der nichts erreicht, die
        letzte Abschrift."""
        schnappschuss.schreiben("festivalticker", [satz()])
        assert schnappschuss.schreiben("festivalticker", []) is False
        funde, _ = schnappschuss.lesen("festivalticker")
        assert len(funde) == 1

    def test_jede_quelle_hat_einen_stand(self, ordner):
        """Bis Dezember 2026 hatte nur festivalticker einen. Dann fiel
        festivalfinder.eu mit einem einzigen 429 ganz aus."""
        assert schnappschuss.schreiben("festivalsunited", [satz()]) is True
        assert len(schnappschuss.lesen("festivalsunited")[0]) == 1

    def test_uebernommene_datensaetze_behalten_ihr_datum(self, ordner):
        a, b = satz("A"), satz("B")
        schnappschuss.schreiben("festivalsunited", [a, b],
                                gelesen={b.url: "2026-11-02"})
        vorrat = schnappschuss.vorrat("festivalsunited")
        assert vorrat.stand == date.today().isoformat()
        assert vorrat.datum(a) == vorrat.stand
        assert vorrat.datum(b) == "2026-11-02"

    def test_ein_datum_von_heute_muss_nicht_mit(self, ordner):
        """Nur, was älter ist als der Stand, braucht ein eigenes Datum."""
        heute = date.today().isoformat()
        schnappschuss.schreiben("festivalsunited", [satz()],
                                gelesen={satz().url: heute, "https://weg/": "2026-01-01"})
        assert schnappschuss.vorrat("festivalsunited").gelesen == {}

    def test_die_regeln_von_heute_gelten_auch_fuer_alte_datensaetze(self, ordner):
        """Ein Stand trägt bis zu acht Wochen. Geht er am Trichter vorbei, lebt
        ein berichtigter Fehler so lange weiter: Bis Weihnachten 2026 galt die
        Bahnwerbung auf festivalsunited als Ticketpreis."""
        schnappschuss.schreiben("festivalsunited", [satz()])
        p = schnappschuss.datei("festivalsunited")
        inhalt = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
        inhalt["records"][0] |= {"quelle": "festivalsunited", "preis": "ab 12,90 Eur",
                                 "webseite": "https://x.de/?utm_source=wannafest"}
        inhalt["records"].append({**inhalt["records"][0], "quelle": "festivalhopper"})
        p.write_bytes(gzip.compress(json.dumps(inhalt).encode("utf-8")))
        bahn, echt = schnappschuss.lesen("festivalsunited")[0]
        assert (bahn.preis, echt.preis) == ("", "ab 12,90 Eur")
        assert bahn.webseite == "https://x.de/"
        assert bahn.lineup == ("Powerwolf",) and bahn.von == aus_deutsch("01.06.2026")

    def test_ohne_datei_kommt_nichts(self, ordner):
        assert schnappschuss.lesen("festivalticker") == ([], "")

    def test_ein_feld_von_frueher_macht_den_stand_nicht_unlesbar(self, ordner):
        """Wird ein Feld umbenannt, liegen die Stände noch in der alten Form da."""
        schnappschuss.schreiben("festivalticker", [satz()])
        p = schnappschuss.datei("festivalticker")
        inhalt = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
        inhalt["records"][0]["veranstalter"] = "gibt es nicht mehr"
        p.write_bytes(gzip.compress(json.dumps(inhalt).encode("utf-8")))
        vorrat = schnappschuss.vorrat("festivalticker")
        assert vorrat.funde == [satz()] and vorrat.fehler == ""

    def test_eine_beschaedigte_datei_heisst_kein_stand(self, ordner):
        schnappschuss.schreiben("festivalticker", [satz()])
        p = schnappschuss.datei("festivalticker")
        p.write_bytes(p.read_bytes()[:-20])
        vorrat = schnappschuss.vorrat("festivalticker")
        assert vorrat.funde == [] and vorrat.stand == "" and vorrat.fehler
        assert schnappschuss.stand_von("festivalticker") == ""

    def test_dieselben_funde_ergeben_dieselbe_datei(self, ordner):
        """Sonst stünde sie nach jedem Lauf als neue Fassung in der
        Versionsgeschichte, obwohl kein einziges Festival anders ist."""
        schnappschuss.schreiben("festivalticker", [satz()])
        erste = schnappschuss.datei("festivalticker").read_bytes()
        schnappschuss.schreiben("festivalticker", [satz()])
        assert schnappschuss.datei("festivalticker").read_bytes() == erste

    def test_die_reihenfolge_spielt_keine_rolle(self, ordner):
        a, b = satz("A"), satz("B")
        schnappschuss.schreiben("festivalticker", [a, b])
        erste = schnappschuss.datei("festivalticker").read_bytes()
        schnappschuss.schreiben("festivalticker", [b, a])
        assert schnappschuss.datei("festivalticker").read_bytes() == erste

    def test_termine_reisen_als_iso_datum(self, ordner):
        schnappschuss.schreiben("festivalticker", [satz()])
        roh = gzip.decompress(
            schnappschuss.datei("festivalticker").read_bytes()).decode("utf-8")
        assert '"von":"2026-06-01"' in roh

    def test_ein_lauf_aus_dem_zwischenspeicher_datiert_nicht_um(self, ordner):
        """Kam jede Seite von der Platte, hat die Quelle nichts Neues gesagt.
        Trüge der Stand trotzdem das heutige Datum, verstummte die
        Alterswarnung für immer."""
        schnappschuss.schreiben("festivalticker", [satz()])
        # den abgelegten Stand künstlich altern lassen
        p = schnappschuss.datei("festivalticker")
        inhalt = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
        inhalt["stand"] = "2026-01-15"
        p.write_bytes(gzip.compress(json.dumps(inhalt).encode("utf-8")))

        assert schnappschuss.schreiben("festivalticker", [satz()],
                                       frisch=False) is True
        assert schnappschuss.lesen("festivalticker")[1] == "2026-01-15"

        assert schnappschuss.schreiben("festivalticker", [satz()],
                                       frisch=True) is True
        assert schnappschuss.lesen("festivalticker")[1] == date.today().isoformat()

    def test_ohne_alten_stand_gilt_doch_heute(self, ordner):
        """Der allererste Lauf hat kein Datum zu erben."""
        assert schnappschuss.schreiben("festivalticker", [satz()],
                                       frisch=False) is True
        assert schnappschuss.lesen("festivalticker")[1] == date.today().isoformat()

    def test_alter(self):
        assert schnappschuss.alter_in_tagen(date.today().isoformat()) == 0
        assert schnappschuss.alter_in_tagen("2020-01-01") > 200
        assert schnappschuss.alter_in_tagen("neulich") is None
