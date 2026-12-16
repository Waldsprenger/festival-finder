"""Vergangene Ausgaben bleiben 500 Tage im Bestand.

Die Quellen räumen ein Fest ab, sobald es vorbei ist, jede zu ihrer Zeit. Der
Lauf übernimmt deshalb aus dem letzten Bestand, was vorbei ist und keine
Quelle mehr führt. Dabei darf nichts doppelt dastehen und nichts von einer
Quelle bleiben, die inzwischen ruht.
"""

from datetime import date

from festivalfinder.bund.lauf import (AUFBEWAHREN_TAGE, untergrenze,
                                      vergangene_behalten)
from festivalfinder.kern.festival import Festival

HEUTE = date(2027, 1, 4)              # der erste Montagslauf 2027
GRENZE = untergrenze(HEUTE, 2027)
AKTIV = {"festivalticker", "festivalalarm"}


def fest(name, von, bis=None, *, stadt="Kiel", land="DE", quellen=("festivalticker",)):
    return Festival(name=name, jahr=str(von.year), von=von, bis=bis or von,
                    stadt=stadt, land=land,
                    quellen={q: f"https://{q}.example/{name}" for q in quellen})


def behalten(neu, alt):
    festivals = list(neu)
    n = vergangene_behalten(festivals, list(alt), HEUTE, GRENZE, AKTIV)
    return n, festivals


class TestUntergrenze:
    def test_500_tage_statt_jahreswechsel(self):
        """Bis Dezember 2026 fiel am ersten Montag im Januar der ganze Vorjahrgang."""
        assert AUFBEWAHREN_TAGE == 500
        assert untergrenze(HEUTE, 2027) == date(2025, 8, 22)

    def test_der_archivlauf_reicht_weiter_zurueck(self):
        assert untergrenze(HEUTE, 2006) == date(2006, 1, 1)


class TestVergangeneBehalten:
    def test_was_keine_quelle_mehr_fuehrt_bleibt(self):
        alt = [fest("Wacken Open Air", date(2026, 7, 29), date(2026, 8, 1), stadt="Wacken")]
        neu = [fest("Rockharz", date(2027, 7, 1))]
        n, festivals = behalten(neu, alt)
        assert n == 1
        assert [f.name for f in festivals] == ["Wacken Open Air", "Rockharz"]

    def test_was_noch_dasteht_kommt_nicht_doppelt(self):
        alt = [fest("Kieler Woche", date(2026, 6, 20), date(2026, 6, 28))]
        neu = [fest("Kieler Woche", date(2026, 6, 20), date(2026, 6, 28))]
        assert behalten(neu, alt)[0] == 0

    def test_auch_unter_neuem_namen_nicht(self):
        """Räumt die Quelle ab, die den Namen gab, gibt ihn jetzt eine andere."""
        alt = [fest("Rock Hard Festival", date(2026, 5, 22), date(2026, 5, 24),
                    stadt="Gelsenkirchen")]
        neu = [fest("Rock Hard Festival Gelsenkirchen 2026", date(2026, 5, 22),
                    date(2026, 5, 24), stadt="Gelsenkirchen", quellen=("festivalalarm",))]
        assert behalten(neu, alt)[0] == 0

    def test_auch_mit_berichtigtem_termin_nicht(self):
        alt = [fest("Kieler Woche", date(2026, 6, 13), date(2026, 6, 21))]
        neu = [fest("Kieler Woche", date(2026, 6, 20), date(2026, 6, 28))]
        assert behalten(neu, alt)[0] == 0

    def test_zwei_stadtfeste_am_selben_wochenende_sind_zwei(self):
        alt = [fest("Stadtfest Kiel", date(2026, 8, 7), date(2026, 8, 9))]
        neu = [fest("Stadtfest", date(2026, 8, 7), date(2026, 8, 9), stadt="Lübeck")]
        assert behalten(neu, alt)[0] == 1

    def test_kommende_traegt_der_lauf_nicht_nach(self):
        """Dafür gibt es den Stand je Quelle, und der endet nach acht Wochen."""
        alt = [fest("Rockharz", date(2027, 7, 1), date(2027, 7, 4))]
        assert behalten([], alt)[0] == 0

    def test_heute_endende_sind_noch_nicht_vorbei(self):
        assert behalten([], [fest("Neujahrsfest", date(2027, 1, 2), HEUTE)])[0] == 0

    def test_nach_500_tagen_ist_schluss(self):
        alt = [fest("Sommerfest", date(2025, 8, 20), date(2025, 8, 21)),
               fest("Spätsommerfest", date(2025, 8, 22), date(2025, 8, 22))]
        n, festivals = behalten([], alt)
        assert n == 1 and festivals[0].name == "Spätsommerfest"

    def test_was_eine_ruhende_quelle_kannte_geht(self):
        """Ruht eine Quelle, sollen ihre Daten gehen, auch die alten."""
        alt = [fest("Bonnaroo", date(2026, 6, 11), land="US", quellen=("jambase",)),
               fest("Hurricane", date(2026, 6, 19), stadt="Scheeßel",
                    quellen=("festivalticker", "jambase"))]
        assert behalten([], alt)[0] == 0

    def test_ohne_termin_bleibt_nichts(self):
        alt = [Festival(name="Summer Festival", quellen={"festivalticker": "x"})]
        assert behalten([], alt)[0] == 0

    def test_zwei_ausgaben_behalten_ihre_eigene_kennung(self):
        """Bo-Mit-Rock im März und im September: Die frühere behält die Kennung."""
        alt = [fest("Bo-Mit-Rock", date(2026, 3, 7))]
        neu = [fest("Bo-Mit-Rock", date(2026, 9, 12))]
        n, festivals = behalten(neu, alt)
        assert n == 1
        maerz, september = festivals
        assert maerz.von.month == 3 and maerz.zusatz == ""
        assert september.zusatz == "2026-09-12"
        assert maerz.kennung != september.kennung


class TestRueckweg:
    def test_was_hinausging_kommt_genauso_zurueck(self):
        f = fest("Wacken Open Air", date(2026, 7, 29), date(2026, 8, 1), stadt="Wacken")
        f.bands = {"powerwolf": "Powerwolf", "saltatio": "Saltatio Mortis"}
        f.preis, f.besucher, f.lat, f.lon = "333 €", "85000", 54.02, 9.37
        zurueck = Festival.aus_json(f.als_json())
        assert zurueck.als_json() == f.als_json()
        assert zurueck.kennung == f.kennung
