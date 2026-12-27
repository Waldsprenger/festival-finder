"""Welche offizielle Adresse gilt, wenn eine Quelle noch die von früher nennt."""

import pytest

from festivalfinder.bund.webseiten import veraltet, waehlen
from festivalfinder.kern.festival import Festival
from festivalfinder.kern.fund import fund


@pytest.mark.parametrize("adresse,jahr,erwartet", [
    ("https://wurzelfestival2022.reservix.de/events", "2027", True),
    ("https://www.eventbrite.com/e/spring-breakdown-festival-2023-tickets-1", "2027", True),
    ("https://www.kupfticket.com/events/garagenrock-2023", "2026", True),
    ("https://www.wacken.com/de/2027", "2027", False),
    ("https://rockimfeld.de/2025-2026/", "2026", False),            # eine Spielzeit
    ("https://2000trees.co.uk", "2027", False),                     # heißt so
    ("https://x.de/event/20231105", "2027", False),                 # eine Nummer
    ("https://x.de/tickets?vom=2023", "2027", False),
    ("https://www.hurricane.de", "2027", False),
    ("", "2027", False),
    ("https://garagenrock-2023.at", "", False),                     # ohne Jahrgang
])
def test_veraltet(adresse, jahr, erwartet):
    assert veraltet(adresse, jahr) is erwartet


class TestWaehlen:
    ALT, NEU = "https://garagenrock-2023.at", "https://garagenrock.at"

    def bestand(self, *seiten, jahr="2027"):
        """Ein Festival aus je einer Quelle zu jeder Adresse; die erste gilt."""
        funde = [fund(f"q{n}", f"https://q{n}.example/1", "Garagenrock", webseite=w)
                 for n, w in enumerate(seiten)]
        fest = Festival(name="Garagenrock", jahr=jahr, webseite=seiten[0],
                        quellen={f.quelle: f.url for f in funde})
        return fest, funde

    def test_die_andere_quelle_kennt_eine_bessere(self):
        fest, funde = self.bestand(self.ALT, "", "https://tickets.at/garagenrock-2025", self.NEU)
        assert waehlen([fest], funde) == 1
        assert fest.webseite == self.NEU

    @pytest.mark.parametrize("andere", [(), ("",), ("https://tickets.at/garagenrock-2025",)])
    def test_ohne_bessere_bleibt_die_alte(self, andere):
        fest, funde = self.bestand(self.ALT, *andere)
        assert waehlen([fest], funde) == 0
        assert fest.webseite == self.ALT

    def test_was_nicht_veraltet_ist_bleibt(self):
        """Der Rang der Quellen gilt weiter."""
        fest, funde = self.bestand("https://garagenrock.example/tickets", self.NEU)
        assert waehlen([fest], funde) == 0
        assert fest.webseite == "https://garagenrock.example/tickets"

    def test_eine_andere_ausgabe_auf_anderer_seite_zaehlt_nicht(self):
        fest, funde = self.bestand(self.ALT)
        fremd = fund("q1", "https://q1.example/anderes", "Garagenrock", webseite=self.NEU)
        assert waehlen([fest], [*funde, fremd]) == 0


class TestAndereAusgaben:
    """Beim Bauen aus dem gespeicherten Bestand gibt es keine Funde mehr. Zwölf
    Festivals bekamen ihre Adresse von der Ausgabe eines anderen Jahres."""

    ALT, NEU = "https://wurzelfestival2022.reservix.de/events", "https://www.wurzelfestival.de/"

    def ausgabe(self, jahr, webseite, *, stadt="Niedergörsdorf", land="DE"):
        return Festival(name="Zurück zu den Wurzeln Festival", jahr=jahr, stadt=stadt,
                        land=land, webseite=webseite, quellen={"q": f"https://q.example/{jahr}"})

    def test_die_vom_letzten_jahr(self):
        """Die Quellen nennen den Ort verschieden genau."""
        fest = self.ausgabe("2027", self.ALT)
        frueher = self.ausgabe("2026", self.NEU, stadt="Altes Lager Niedergörsdorf")
        assert waehlen([frueher, fest]) == 1
        assert fest.webseite == self.NEU

    def test_die_juengste_zuerst(self):
        fest = self.ausgabe("2027", self.ALT)
        waehlen([self.ausgabe("2025", "https://früher.example"), self.ausgabe("2026", self.NEU), fest])
        assert fest.webseite == self.NEU

    @pytest.mark.parametrize("anders", [
        {"stadt": "Leipzig"}, {"land": "AT"}, {"stadt": ""},
        {"webseite": "https://wurzelfestival.de/2026"}, {"webseite": ""}])
    def test_nur_dasselbe_fest_und_nur_eine_bessere(self, anders):
        fest = self.ausgabe("2027", self.ALT)
        frueher = self.ausgabe("2026", **{"webseite": self.NEU, **anders})
        assert waehlen([frueher, fest]) == 0
        assert fest.webseite == self.ALT
