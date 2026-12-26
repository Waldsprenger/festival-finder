"""Preise lesen, prüfen, umrechnen.

Vorher gab es zwei Stellen dafür — eine im Sammler, eine im Seitenbau, jede
mit eigener Währungsliste. Diese Tests gelten jetzt für beide, weil es nur
noch eine gibt.

Umgerechnet wird hier mit den Kursen aus `geld.py` und nie mit festen Zahlen:
Wer die Kurse erneuert, soll dafür keinen Test ändern müssen.
"""

import re

import pytest

from festivalfinder.kern.geld import (JE_EURO, KURSE, WAEHRUNG_LAND, betrag,
                                      einstieg, in_euro, ist_preis)


class TestBetrag:
    @pytest.mark.parametrize("roh,erwartet", [
        ("1690.00", 1690.0),
        ("8.900.00", 8900.0),        # Tausenderpunkt plus Nachkommastellen
        ("1.690,00", 1690.0),
        ("85,00", 85.0),
        ("175.000.00", 175000.0),
        ("1.250", 1250.0),           # stand bis Weihnachten 2026 für 1,25
        ("1,150.00", 1150.0),
        ("€ 13,75", 13.75),
        ("49,-", 49.0),
    ])
    def test_zahlen_aus_datenblaettern(self, roh, erwartet):
        assert betrag(roh) == erwartet

    @pytest.mark.parametrize("roh", ["", "kostenlos", "abc", ".", None])
    def test_keine_zahl(self, roh):
        assert betrag(roh) is None


class TestIstPreis:
    def test_eine_zahl_genuegt(self):
        assert ist_preis("ab 85,00 EUR") == "ab 85,00 EUR"

    def test_worte_ohne_zahl_nur_wenn_sie_gratis_meinen(self):
        assert ist_preis("Eintritt frei") == "Eintritt frei"
        # Auf einer Seite stand „Preis: Pop Punk" — das Genre war ins
        # Preisfeld gerutscht.
        assert ist_preis("Pop Punk") == ""

    def test_leergebliebenes_feld(self):
        """Eine Ziffer allein genügt nicht: „ab EUR ,00" ist kein Preis."""
        assert ist_preis("ab EUR ,00") == ""


class TestInEuro:
    @pytest.mark.parametrize("text,erwartet", [
        ("ab 85,00 EUR", 85.0),
        ("351 €", 351.0),
        ("EUR 49,50", 49.5),
        ("19,80 - 27,50 €", 19.8),          # die Spanne beginnt unten
        ("ab CHF 100", 100 * KURSE["CHF"]),  # umgerechnet
        ("Eintritt frei", 0.0),
        ("kostenlos bis 39 EUR je Event", 0.0),
        ("Kotenlos bis 20 € je Event", 0.0),
    ])
    def test_guenstigster_einstieg(self, text, erwartet):
        assert in_euro(text) == pytest.approx(erwartet)

    def test_nur_zahlen_an_einer_waehrung_zaehlen(self):
        """Sonst würde „VVK 199 EUR (Stufe 2)" als 2 EUR gelesen."""
        assert in_euro("VVK 199 EUR (Stufe 2)") == 199.0

    def test_eine_zahl_gehoert_zu_einer_waehrung(self):
        """„EUR" stand auch vor der 2, und das Ticket kostete zwei Euro."""
        assert in_euro("VVK 99 EUR 2 Tage") == 99.0

    def test_ohne_waehrung_zaehlt_die_erste_zahl(self):
        """Die Nachsätze nennen Preisstufen, nicht den günstigsten Preis."""
        assert in_euro("VVK 42,95 (Stufe 2)") == 42.95
        assert in_euro("44") == 44.0

    def test_ein_nachsatz_hebt_den_preis_nicht_auf(self):
        assert in_euro("VVK 45-172 EUR (Pay what you can)") == 45.0

    @pytest.mark.parametrize("text", ["", "Pop Punk", None])
    def test_kein_preis(self, text):
        assert in_euro(text) is None

    def test_unplausibles_faellt_weg(self):
        assert in_euro("999999 EUR") is None


class TestSchreibweisenDerZahl:
    """Alles echte Angaben aus dem Bestand vom Dezember 2026. Bis dahin las der
    Lauf höchstens drei Ziffern vor dem Komma: „70.000 Tons Of Metal" kostete
    109,48 € statt rund 1.100, Skogsröjet 9,33 € statt gut 90."""

    @pytest.mark.parametrize("text,wert,waehrung", [
        ("ab USD 1199,00", 1199.0, "USD"),
        ("ab NOK 1690,00", 1690.0, "NOK"),
        ("ab SEK 1060,00", 1060.0, "SEK"),
        ("ab GBP 1272,00", 1272.0, "GBP"),
        ("ab EUR 1290,00", 1290.0, "EUR"),
        ("VVK 1049,00 €", 1049.0, "EUR"),
        ("EUR 1200", 1200.0, "EUR"),
        ("ab EUR 1.650,00", 1650.0, "EUR"),
        ("ab NOK 4.295,00", 4295.0, "NOK"),
        ("1.250 €", 1250.0, "EUR"),
        ("1200,50 €", 1200.5, "EUR"),
        ("VVK 1206.45 PLN | mit Camping VVK 1489.95 PLN", 1206.45, "PLN"),
        ("VVK 2495 NOK | mit Camping VVK 3295 NOK", 2495.0, "NOK"),
        ("USD 1,150.00", 1150.0, "USD"),
        ("1'200 CHF", 1200.0, "CHF"),
        ("1 200 SEK", 1200.0, "SEK"),
        ("20,- bis 35,- €", 20.0, "EUR"),
        ("VVK 62.65 €", 62.65, "EUR"),
        ("VVK 41.80 - 97.90 CHF je Tag/Kategorie", 41.8, "CHF"),
        ("VVK 56 - 55 € je Tag", 55.0, "EUR"),
    ])
    def test_tausender_und_nachkommastellen(self, text, wert, waehrung):
        assert einstieg(text) == (wert, waehrung)

    def test_ein_tausenderpunkt_ist_kein_komma(self):
        """2.800 Kronen waren einmal 2,80 — und das Fest kostete elf Cent."""
        assert einstieg("VVK 2.800 CZK (Stufe 3)") == (2800.0, "CZK")

    def test_vertippte_nachkommastellen(self):
        # Eine Null zu viel und ein Leerzeichen vor dem Komma, beides echt
        assert in_euro("VVK 67,920 - 80,40 € je Tag") == 67.92
        assert in_euro("VVK 59,90 - 109 ,90 € je Kategorie") == 59.9

    @pytest.mark.parametrize("text,erwartet", [
        ("VVK1 15 € | VVK 17,50 € | AK 20 €", 15.0),
        ("VVK1 150 €", 150.0),              # die erste Verkaufsstufe
        ("Fr 16.04.2027 120 €", 120.0),     # ein Tag, dann der Preis
        ("Festival 2027 199 €", 199.0),
    ])
    def test_ein_leerzeichen_trennt_nicht_immer_tausender(self, text, erwartet):
        assert in_euro(text) == erwartet


class TestFremdesGeld:
    """Was keinen Kurs hatte, galt eins zu eins als Euro: Chilfest kostete 97 €
    statt 97 Pfund, Lollapalooza Chile 175 € statt 175.000 Pesos."""

    @pytest.mark.parametrize("text,wert,waehrung", [
        ("VVK 97 £", 97.0, "GBP"),
        ("VVK 145 £", 145.0, "GBP"),
        ("ab 195 Pfund", 195.0, "GBP"),
        ("ab CAD 425,00", 425.0, "CAD"),
        ("ab AUD 442,00", 442.0, "AUD"),
        ("ab MXN 3480,00", 3480.0, "MXN"),
        ("ab ZAR 1095,00", 1095.0, "ZAR"),
        ("ab JPY 18000,00", 18000.0, "JPY"),
        ("3 Tage VVK 17400 ISK", 17400.0, "ISK"),
        ("VVK 937,33 RON (Stufe 2)", 937.33, "RON"),
        ("VVK 3998 SKR", 3998.0, "SEK"),
        ("12 Euros", 12.0, "EUR"),
        ("ab 59 Eur", 59.0, "EUR"),
    ])
    def test_mit_kurs(self, text, wert, waehrung):
        assert einstieg(text) == (wert, waehrung)
        assert in_euro(text) == round(wert * KURSE[waehrung], 2)

    @pytest.mark.parametrize("text", [
        "ab CLP 175000,00", "VVK 9256 RSD", "ab PYG 395000,00", "ab ARS 60,00",
        "VVK 235 CHH",                      # vertippt; geraten wird nicht
        "ab $50",                           # ob US, Kanada oder Australien?
        "ab 1200 kr",                       # ob Schweden, Norwegen, Dänemark?
    ])
    def test_ohne_kurs_kein_betrag(self, text):
        assert in_euro(text) is None

    @pytest.mark.parametrize("text", ["ab IDR 1990,00", "ab KRW 168,00", "ab TRY 3,50"])
    def test_wenige_cent_sind_ein_schreibfehler(self, text):
        """168 Won sind zwölf Cent. Gemeint waren wohl 168.000 — wissen kann es
        niemand, also gilt der Preis als unbekannt."""
        assert in_euro(text) is None

    def test_ein_wort_ist_keine_waehrung(self):
        """In „Rondell" steckt RON, der rumänische Leu."""
        assert in_euro("10 Rondell") is None

    @pytest.mark.parametrize("text", ["Tickets am 7.2.", "VVK-Start am 4.12.",
                                      "VVK ab 4.12.2026", "VVK ab 2027"])
    def test_ein_termin_ist_kein_preis(self, text):
        assert in_euro(text) is None


class TestNebenkosten:
    """Die Karte zählt, nicht der Zeltplatz."""

    @pytest.mark.parametrize("text,erwartet", [
        ("VVK 119 € | Camping VVK 15 €", 119.0),
        ("60 € | Camping 15 €", 60.0),
        ("VVK 199 € | Camping ab VVK 69 €", 199.0),
        ("VVK 89 € | Camoing VVK 39 €", 89.0),
        ("VVK 99,90 € | Cmaping VVK 9,90 €", 99.9),
        ("VVK 169,90 € | Campimg VVK ab 29 €", 169.9),
        ("VVK 28 € | je Zelt VVK 20 €", 28.0),
        ("Do VVK 15€ | WE VVK 95€ | Camping VVK 10€", 15.0),
        ("Kostenlos | Camping 25 - 50 €", 0.0),
        # Ohne Strich dazwischen
        ("VVK 32 € Camping VVK ab 17 €", 32.0),
        ("VVK 39,76 € (Camping + 15 € Müllpfand)", 39.76),
        # „mit Camping" ist eine ganze Karte
        ("VVK 57,10 € | mit Camping VVK 98,90 €", 57.1),
        ("VVK 299 € mit Camping VVK ab 364 €", 299.0),
        ("mit Camping VVK 98,90 €", 98.9),
        ("VVK 20 - 60 € je Tag ohne Camping", 20.0),
        ("VVK 79 € (Stufe 2) + Camping", 79.0),
        ("Zeltfestival 25 €", 25.0),
    ])
    def test_der_zeltplatz_ist_nicht_der_eintritt(self, text, erwartet):
        assert in_euro(text) == erwartet


class TestWaehrungen:
    def test_jede_zugeordnete_waehrung_hat_einen_kurs(self):
        """Eine Grenze in einer Währung ohne Kurs wäre eine Zahl ohne
        Bedeutung — die Seite dürfte sie nicht anbieten."""
        ohne = {w for w in WAEHRUNG_LAND.values() if w not in KURSE}
        assert not ohne, f"ohne Kurs: {sorted(ohne)}"

    def test_euro_ist_die_bezugsgroesse(self):
        assert KURSE["EUR"] == 1.0

    def test_die_seite_bietet_nur_kuerzel_an(self):
        """Aus dieser Tabelle baut die Seite die Auswahl neben der Preisgrenze.
        „€" und „£" sind Schreibweisen, keine eigenen Währungen."""
        assert all(re.fullmatch("[A-Z]{3}", w) for w in KURSE)

    def test_die_tabelle_der_ezb_wird_umgekehrt(self):
        """Sie nennt Einheiten je Euro, gerechnet wird mit Euro je Einheit."""
        assert set(KURSE) == {"EUR", *JE_EURO}
        assert all(KURSE[w] * n == pytest.approx(1, rel=1e-3) for w, n in JE_EURO.items())
