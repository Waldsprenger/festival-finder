"""Wann ist es — und ist es ein Fest oder sind es zwei?

Die Quellen datieren dasselbe Fest verschieden. Der Lauf lässt sie abstimmen
und hält auseinander, was wirklich zweimal im Jahr stattfindet.
"""

from datetime import date

import pytest

from festivalfinder.bund.lauf import (untergrenze, vergangene_behalten, vorbereiten,
                                      zusammenfuehren)
from festivalfinder.kern.fund import fund
from festivalfinder.quellen import RANG


def f(quelle, von=None, bis=None, name="Testival", stadt="Bonn", seite="", **rest):
    return fund(quelle, f"https://{quelle}.example/{seite or von}", name,
                von=date.fromisoformat(von) if von else None,
                bis=date.fromisoformat(bis) if bis else None,
                stadt=stadt, **{"land": "DE", **rest})


def bund(*funde):
    namen, _s, _d, kuerzel = vorbereiten(list(funde))
    return zusammenfuehren(list(funde), namen, kuerzel, date(2026, 1, 1))


def zeiten(*funde):
    """Beginn und Ende aller Festivals, „07-16..07-17"."""
    return [f"{x.von:%m-%d}..{x.bis:%m-%d}" for x in bund(*funde)]


class TestZeitraum:
    def test_ohne_ende_ueberstimmt_niemanden(self):
        """Eine Quelle ohne Ende kam vor dreien mit vier Tagen, und das Fest
        stand eintägig da."""
        assert zeiten(f("festivalticker", "2027-07-09"),
                      f("festivalsunited", "2027-07-09", "2027-07-12"),
                      f("festivalalarm", "2027-07-09", "2027-07-12"),
                      f("festivalhopper", "2027-07-09", "2027-07-12")) == ["07-09..07-12"]

    def test_wofuer_niemand_ein_ende_kennt_das_dauert_einen_tag(self):
        assert zeiten(f("festivalticker", "2027-07-09")) == ["07-09..07-09"]

    def test_die_mehrheit_entscheidet(self):
        """Rock das Ding in Balge: Die ranghöchste Quelle nennt nur den Samstag,
        eine rechnet bis zum Sonntag."""
        assert zeiten(f("festivalticker", "2027-07-17", "2027-07-17"),
                      f("festivalsunited", "2027-07-16", "2027-07-17"),
                      f("festivalhopper", "2027-07-16", "2027-07-17"),
                      f("festivalalarm", "2027-07-16", "2027-07-18")) == ["07-16..07-17"]

    def test_bei_gleichstand_der_rang(self):
        assert RANG["festivalsunited"] < RANG["festivalalarm"]
        assert zeiten(f("festivalalarm", "2027-07-15", "2027-07-19"),
                      f("festivalsunited", "2027-07-16", "2027-07-18")) == ["07-16..07-18"]

    def test_wannafest_zaehlt_nur_wenn_sonst_niemand_etwas_sagt(self):
        """Dort steht meist der letzte Tag, gerechnet bis zum Morgen danach."""
        assert zeiten(f("wannafest", "2027-07-18", "2027-07-19"),
                      f("festileaks", "2027-07-16", "2027-07-18")) == ["07-16..07-18"]
        assert zeiten(f("wannafest", "2027-07-18", "2027-07-19")) == ["07-18..07-19"]

    def test_ein_vertipptes_ende_verliert_gegen_zwei_kurze(self):
        """„20.08. bis 22.12." statt 22.08.: Das Fest stand in jeder Suche des
        Herbstes."""
        assert zeiten(f("festivalsunited", "2027-08-20", "2027-12-22"),
                      f("festivalalarm", "2027-08-20", "2027-08-22"),
                      f("festivalhopper", "2027-08-20", "2027-08-22")) == ["08-20..08-22"]

    @pytest.mark.parametrize("frueher, ende", [
        ("2026-08-23", "08-22"),        # drei Tage im Jahr davor: vertippt
        ("2026-11-30", "12-22")])       # dort auch Monate: eine Reihe
    def test_ein_vertipptes_ende_verliert_gegen_die_vorige_ausgabe(self, frueher, ende):
        festivals = bund(f("festivalalarm", "2026-08-21", frueher, "Rock im Feld"),
                         f("festivalsunited", "2027-08-20", "2027-12-22", "Rock im Feld"))
        heute = date(2027, 1, 4)
        vergangene_behalten(festivals, [], heute, untergrenze(heute, 2027), set(RANG))
        assert f"{festivals[-1].bis:%m-%d}" == ende


class TestZweiAusgaben:
    def test_zwei_quellen_nennen_gemeinsam_einen_anderen_termin(self):
        """London Calling in Amsterdam gibt es im Mai und im Oktober; jede
        Quelle führt nur eines davon."""
        assert zeiten(f("festivalticker", "2026-10-30", "2026-10-31"),
                      f("festivalalarm", "2026-05-15", "2026-05-16"),
                      f("wannafest", "2026-05-16", "2026-05-17")) == [
                          "05-15..05-16", "10-30..10-31"]

    def test_eine_einzelne_irrt_eher(self):
        assert zeiten(f("festivalticker", "2026-10-30"), f("festivalsunited", "2026-10-30"),
                      f("festivalalarm", "2026-05-15")) == ["10-30..10-30"]

    def test_zwei_wochenenden_derselben_quelle(self):
        """Das Mittelalterfest in Bückeburg läuft an zwei Wochenenden
        hintereinander; das zweite fehlte."""
        assert zeiten(f("festivalticker", "2026-07-25", "2026-07-26"),
                      f("festivalticker", "2026-08-01", "2026-08-02")) == [
                          "07-25..07-26", "08-01..08-02"]

    def test_eine_spanne_ueber_beide_verlaengert_keines(self):
        """Zugvögel in Hellenthal: Die andere Quelle fasst beide zusammen."""
        assert zeiten(f("festivalticker", "2026-07-31", "2026-08-02"),
                      f("festivalticker", "2026-08-07", "2026-08-09"),
                      f("festivalsunited", "2026-07-31", "2026-08-09")) == [
                          "07-31..08-02", "08-07..08-09"]

    def test_aufeinanderfolgende_tage_sind_ein_fest(self):
        """festivalticker führt das Irish Heartbeat Festival in Eisleben mit
        einer Seite je Abend."""
        assert zeiten(f("festivalticker", "2026-03-09"),
                      f("festivalticker", "2026-03-10")) == ["03-09..03-10"]


class TestUeberSilvester:
    def test_ein_fest_nicht_in_jedem_jahr_einmal(self):
        """Die eine Quelle nennt den 31. Dezember, die andere den 1. Januar."""
        [einmal] = bund(f("festivalticker", "2026-12-31", "2027-01-01", "Silvesterrock"),
                        f("festivalsunited", "2027-01-01", None, "Silvesterrock"))
        assert (einmal.jahr, len(einmal.quellen)) == ("2026", 2)

    def test_auch_mit_anderem_namen_und_ort(self):
        assert len(bund(
            f("festivalticker", "2026-12-31", "2027-01-01", "Silvesterrock", "Oberndorf"),
            f("festivalsunited", "2027-01-01", None, "Silvesterrock Festival Oberndorf",
              "Oberndorf am Neckar"))) == 1

    def test_zwei_jahre_bleiben_zwei(self):
        assert len(bund(f("festivalticker", "2026-12-31", "2027-01-01", "Silvesterrock"),
                        f("festivalsunited", "2027-12-31", None, "Silvesterrock"))) == 2
