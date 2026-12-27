"""Der Trichter, durch den jede Quelle geht.

Was hier steht, gilt für alle Quellen — und nirgends sonst. Dazu die Zusage, die
ein eingefrorener Datensatz gibt: Ein Tippfehler im Feldnamen fällt sofort auf,
und nachträglich ändern lässt sich nichts.
"""

from dataclasses import FrozenInstanceError
from datetime import date

import pytest

from festivalfinder.kern.festival import Festival
from festivalfinder.kern.fund import Fund, fund


class TestTrichter:
    def test_grundform(self):
        f = fund("festivalticker", "https://x/y", "Testival",
                 von=date(2026, 6, 1), stadt="Kiel", land="DE")
        assert f.bis is None        # „kein Ende genannt" ist kein eintägiges Fest
        assert f.jahr == "2026"
        assert f.lineup == ()

    def test_kapazitaet_ist_keine_besucherzahl(self):
        f = fund("festivalsunited", "u", "Ulmer Zelt", kapazitaet="1.000")
        assert (f.kapazitaet, f.besucher) == ("1000", "")

    def test_ein_alter_stand_kennt_das_feld_noch_nicht(self):
        """Der gespeicherte Stand einer Quelle wird Wochen später gelesen."""
        assert Fund(quelle="festivalsunited", url="u", name="X").kapazitaet == ""

    def test_termin_schlaegt_jahresangabe(self):
        """„Sommer im Park Gera 2027" mit Termin im August 2026: Der Termin ist
        die genauere Angabe."""
        f = fund("festivalhopper", "u", "Sommer im Park",
                 von=date(2026, 8, 27), jahr="2027")
        assert f.jahr == "2026"

    def test_jahr_ohne_termin_bleibt(self):
        assert fund("festivalsunited", "u", "X", jahr="2027").jahr == "2027"

    def test_ein_termin_der_sich_widerspricht_ist_keiner(self):
        """festivalabroad: NorthSide vom 12. bis zum 6. Juni."""
        f = fund("festivalabroad", "u", "NorthSide Festival Denmark",
                 von=date(2026, 6, 12), bis=date(2026, 6, 6), stadt="Aarhus")
        assert (f.von, f.bis, f.jahr) == (None, None, "")

    def test_ein_ende_ohne_anfang_ist_kein_termin(self):
        """Sonst stünde ein Festival mit Ende und ohne Beginn auf der Seite."""
        f = fund("festivalhopper", "u", "X", bis=date(2027, 7, 19), jahr="2027")
        assert (f.von, f.bis, f.jahr) == (None, None, "2027")

    def test_land_wird_zum_kuerzel(self):
        assert fund("festapp", "u", "X", land="Deutschland").land == "DE"

    def test_besucherzahl_wird_zur_zahl(self):
        assert fund("festivalticker", "u", "X", besucher="ca. 18.000").besucher == "18000"

    def test_preis_ohne_preis_faellt_weg(self):
        assert fund("festivalticker", "u", "X", preis="Pop Punk").preis == ""

    def test_ein_act_steht_einmal_im_lineup(self):
        """jambase nennt Acts zweimal, wenn sie an mehreren Tagen spielen."""
        f = fund("jambase", "u", "X", lineup=["A", "B", "A"])
        assert f.lineup == ("A", "B")

    def test_ein_halbes_emoji_faellt_heraus(self):
        """Schneidet eine Quelle mitten im Zeichen ab, lässt sich der Rest nicht
        schreiben — und daran scheiterte der ganze Lauf, nicht nur ein Festival."""
        f = fund("wannafest", "u", "Sommerfest \ud83c", stadt="Kiel\udf89", ort="Hafen \ud83d",
                 hinweis="Programm folgt \ud83d", lineup=["Doro \ud83e", "\ud83c", "Kärbholz 🎸"])
        assert (f.name, f.stadt, f.ort) == ("Sommerfest", "Kiel", "Hafen")
        assert f.lineup == ("Doro", "Kärbholz 🎸")
        for text in (f.name, f.stadt, f.ort, f.hinweis, *f.lineup):
            text.encode("utf-8")

    def test_ein_ganzes_emoji_bleibt(self):
        assert fund("wannafest", "u", "Sommerfest 🎉").name == "Sommerfest 🎉"

    def test_postleitzahl_aus_dem_ortsfeld(self):
        f = fund("festapp", "u", "X", stadt="104 45 Athen", land="GR")
        assert (f.stadt, f.plz) == ("Athen", "10445")

    def test_falsche_koordinate_wird_verworfen(self):
        f = fund("festivalsunited", "u", "Budapest Park",
                 stadt="Budapest", land="HU", lat=52.51, lon=13.45)
        assert (f.lat, f.lon) == (None, None)

    def test_richtige_koordinate_bleibt(self):
        f = fund("festivalsunited", "u", "Budapest Park",
                 stadt="Budapest", land="HU", lat=47.47, lon=19.09)
        assert (f.lat, f.lon) == (47.47, 19.09)

    def test_nullpunkt_ist_keine_koordinate(self):
        f = fund("festivalabroad", "u", "X", land="DE", lat=0.0, lon=0.0)
        assert (f.lat, f.lon) == (None, None)

    @pytest.mark.parametrize("roh", ["https://", "http://", "https:///kontakt", "None"])
    def test_eine_adresse_ohne_rechner_ist_keine(self, roh):
        """festivalplaner nennt als offizielle Seite mitunter nur „https://"."""
        assert fund("festivalplaner", "u", "X", webseite=roh).webseite == ""

    @pytest.mark.parametrize("echt", [
        "https://www.hurricane.de",
        "https://www.ticketmaster.dk/feature/copenhell/?camefrom=copenhelldk&language=en-us",
        "https://shop.example/de?tickets&farbe=blau%20wei%C3%9F&leer=",
        # Woher der Besuch kam, ist nicht, wohin er soll (Bunnycow)
        "https://shop.eventix.io/36/tickets?shop_code=x&original_referer=https%3A%2F%2Fwww.bunnycow.de%2F",
        "https://x.de/?u=ordner&url=/tickets",
    ])
    def test_eine_echte_adresse_bleibt(self, echt):
        """Zeichen für Zeichen, auch was hinter dem Fragezeichen steht."""
        assert fund("festivalplaner", "u", "X", webseite=echt).webseite == echt

    @pytest.mark.parametrize("roh,sauber", [
        ("https://www.muveszetekvolgye.hu/?gad_source=1&gad_campaignid=2&gbraid=0A&gclid=Cj",
         "https://www.muveszetekvolgye.hu/"),
        ("https://www.eventim-light.com/de/a/62/e/63?lang=de&fbclid=IwAR0ua2v97",
         "https://www.eventim-light.com/de/a/62/e/63?lang=de"),
        ("https://www.instagram.com/backsidefestival?igsh=MTlnYjRhajM0ZHZoNg==",
         "https://www.instagram.com/backsidefestival"),
        ("https://x.de/tickets?utm_source=wannafest&id=5&UTM_Medium=web#kasse",
         "https://x.de/tickets?id=5#kasse"),
        ("https://x.de/?mc_cid=1&mc_eid=2&msclkid=3", "https://x.de/"),
    ])
    def test_klickkennungen_fallen_weg(self, roh, sauber):
        """Sonst reichte die Seite die Kennung eines Fremden an jeden Besucher
        weiter: Die Quellen haben den Verweis aus ihrem eigenen Browser kopiert."""
        assert fund("wannafest", "u", "X", webseite=roh).webseite == sauber

    @pytest.mark.parametrize("roh,ziel", [
        # Griztronics At The Gorge, über das Partnernetz von Ticketmaster
        ("https://ticketmaster.evyy.net/c/13/26/42?u=https%3A%2F%2Fwww.ticketmaster.com%2Fgriz%2F26",
         "https://www.ticketmaster.com/griz/26"),
        # Open Classics Festival in Beskids
        ("https://l.facebook.com/l.php?u=https%3A%2F%2Fkarolrathausfoundation.org%2Fbeskids%2F"
         "%3Ffbclid%3DAb&h=AT1V8", "https://karolrathausfoundation.org/beskids/"),
        ("https://www.google.com/url?q=https://x.de/&sa=D", "https://x.de/"),
    ])
    def test_statt_einer_umleitung_ihr_ziel(self, roh, ziel):
        assert fund("festivalsunited", "u", "X", webseite=roh).webseite == ziel

    def test_eine_kaputte_adresse_kostet_nicht_den_fund(self):
        assert fund("festivalplaner", "u", "X", webseite="https://[www.x.de").webseite == ""


class TestEingefroren:
    def test_ein_fund_laesst_sich_nicht_nachtraeglich_aendern(self):
        f = fund("festivalticker", "u", "X")
        with pytest.raises(FrozenInstanceError):
            f.name = "Y"

    def test_ein_tippfehler_im_feldnamen_faellt_sofort_auf(self):
        """Beim Wörterbuch kam bei `.get()` still None zurück."""
        f = fund("festivalticker", "u", "X")
        with pytest.raises(AttributeError):
            _ = f.stdat

    def test_ein_unbekanntes_feld_laesst_sich_nicht_anlegen(self):
        with pytest.raises(TypeError):
            Fund(quelle="x", url="u", name="n", stdat="Kiel")


class TestFestival:
    def test_aus_einem_fund(self):
        f = fund("festivalticker", "u", "X", von=date(2026, 6, 1), stadt="Kiel",
                 land="DE")
        fest = Festival.aus_fund(f, rang=0)
        assert fest.name == "X" and fest.location == "Kiel, DE"

    def test_lineup_kommt_alphabetisch(self):
        fest = Festival(name="X")
        fest.bands = {"b": "Beatles", "a": "ABBA"}
        assert fest.lineup == ["ABBA", "Beatles"]

    def test_die_ausgelieferte_form_ist_eine_zusage(self):
        """data/festivals.json wird mitveröffentlicht — Namen und Reihenfolge
        der Felder bleiben, auch wenn intern anders gerechnet wird."""
        fest = Festival(name="X", jahr="2026", von=date(2026, 6, 1),
                        bis=date(2026, 6, 2), stadt="Kiel", land="DE")
        d = fest.als_json()
        assert list(d) == [
            "name", "year", "date_from", "date_to", "city", "country", "venue",
            "plz", "lat", "lon", "location", "price", "website", "genre",
            "visitors", "note", "cancelled", "sources", "price_start",
            "price_start_seit", "lineup", "lineup_count"]
        assert d["date_from"] == "01.06.2026"
        assert d["lineup_count"] == 0

    def test_ein_tippfehler_faellt_auch_hier_auf(self):
        fest = Festival(name="X")
        with pytest.raises(AttributeError):
            fest.stdat = "Kiel"


class TestGespeicherterBestand:
    """Ein Push baut die Seite aus dem Bestand des letzten Laufs. Eine neue
    Regel soll dort sofort gelten, nicht erst nach dem nächsten Montag."""

    @staticmethod
    def zurueck(**anders) -> Festival:
        d = Festival(name="X", jahr="2027", von=date(2027, 6, 1), stadt="Kiel", land="DE",
                     quellen={"festivalsunited": "https://fu/x"}).als_json()
        assert set(anders) <= set(d)
        return Festival.aus_json({**d, **anders})

    def test_er_geht_durch_den_trichter(self):
        f = self.zurueck(website="https://x.de/?utm_source=wannafest", lat=0, lon=0,
                         city="24103 Kiel")
        assert (f.webseite, f.lat, f.stadt, f.plz) == ("https://x.de/", None, "Kiel", "24103")

    def test_die_bahnwerbung_ist_kein_preis(self):
        """89 Festivals kosteten „ab 12,90 Eur": Auf festivalsunited wirbt die
        Bahn mit „schon ab 12,90 Euro"."""
        assert self.zurueck(price="ab 12,90 Eur").preis == ""

    def test_eine_andere_quelle_darf_12_90_kosten(self):
        assert self.zurueck(price="ab 12,90 Eur",
                            sources={"festivalhopper": "https://fh/x"}).preis == "ab 12,90 Eur"
        assert self.zurueck(price="VVK 12,90 - 19,90 €").preis == "VVK 12,90 - 19,90 €"

    @pytest.mark.parametrize("start,preis,bleibt", [
        ("VVK 89 €", "VVK 129 €", True),
        ("VVK ab 39,40 € - Tickets kaufen", "VVK 39,40 €", False),
        ("ab 12,90 Eur", "ab EUR 99,00", False),        # Mahlstrom Open Air
        ("ab EUR ,00", "VVK 80 CHF", False),
        ("", "VVK 80 CHF", False),
    ])
    def test_ein_startpreis_nur_bei_anderem_betrag(self, start, preis, bleibt):
        f = self.zurueck(price=preis, price_start=start, price_start_seit="2026-09-01")
        assert (f.preis_start, f.preis_start_seit) == ((start, "2026-09-01") if bleibt
                                                       else ("", ""))
