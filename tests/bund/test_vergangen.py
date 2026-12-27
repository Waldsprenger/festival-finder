"""Vergangene Ausgaben bleiben 500 Tage im Bestand.

Die Quellen räumen ein Fest ab, sobald es vorbei ist, jede zu ihrer Zeit. Der
Lauf übernimmt deshalb aus dem letzten Bestand, was vorbei ist und keine
Quelle mehr führt. Dabei darf nichts doppelt dastehen und nichts von einer
Quelle bleiben, die inzwischen ruht.

Mit den vergangenen Ausgaben zur Hand ergänzt er danach, was einer Ankündigung
ohne Termin fehlt.
"""

from datetime import date

import pytest

from festivalfinder.bund.lauf import (AUFBEWAHREN_TAGE, untergrenze,
                                      vergangene_behalten)
from festivalfinder.kern.festival import Festival, aus_bestand

HEUTE = date(2027, 1, 4)              # der erste Montagslauf 2027
GRENZE = untergrenze(HEUTE, 2027)
AKTIV = {"festivalticker", "festivalalarm"}


def fest(name, von, bis=None, *, stadt="Kiel", land="DE", quellen=("festivalticker",),
         seite="", **rest):
    return Festival(name=name, jahr=str(von.year), von=von, bis=bis or von,
                    stadt=stadt, land=land,
                    quellen={q: f"https://{q}.example/{seite or name}" for q in quellen}, **rest)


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


    def test_jede_station_einer_tournee_bleibt(self):
        """Das Irish Folk Festival spielt an zwei Dutzend Orten. Solange der Name
        allein zählte, verdrängte die eine Station, die eine Quelle noch führte,
        alle anderen."""
        orte = ("Bonn", "Köln", "Jena", "Ulm")
        alt = [fest("Irish Folk Festival", date(2026, 10, 9 + n), stadt=ort, seite=ort)
               for n, ort in enumerate(orte)]
        neu = [fest("Irish Folk Festival", date(2026, 10, 9), stadt="Bonn", seite="Bonn")]
        n, festivals = behalten(neu, alt)
        assert n == 3 and {f.stadt for f in festivals} == set(orte)

    def test_ein_kleines_nachbarfest_verdraengt_kein_grosses(self):
        alt = [fest("DAS FEST Karlsruhe", date(2026, 7, 23), date(2026, 7, 26),
                    stadt="Karlsruhe")]
        neu = [fest("Unifest Karlsruhe", date(2026, 7, 10), stadt="Karlsruhe")]
        assert behalten(neu, alt)[0] == 1

    def test_ein_neuer_zweitname_verdoppelt_nichts(self):
        """festivalabroad führt das Fest auf zwei Seiten. Zusammengelegt steht
        davon nur eine da, und die andere kam aus dem alten Bestand zurück."""
        alt = [fest("Holland Blues Festival", date(2026, 6, 19), stadt="Grolloo", land="NL")]
        neu = [fest("Holland International Blues Festival", date(2026, 6, 19), stadt="Grolloo",
                    land="NL")]
        assert behalten(neu, alt)[0] == 0

    def test_zwei_alte_eintraege_werden_nach_einem_neuen_zweitnamen_einer(self):
        """Führt keine Quelle das Fest mehr, kämen sonst beide zurück."""
        alt = [fest(name, date(2026, 7, 2), stadt="Lublin", land="PL")
               for name in ("Different Sounds Festival", "Inne Brzmienia")]
        n, festivals = behalten([], alt)
        assert (n, [f.name for f in festivals]) == (1, ["Inne Brzmienia"])

    @pytest.mark.parametrize("land", ["DE", ""])
    def test_ein_berichtigtes_land_macht_kein_zweites_fest(self, land):
        alt = [fest("Beispielfest", date(2026, 6, 12), stadt="Salzburg", land=land,
                    quellen=("festivalalarm",))]
        neu = [fest("Beispielfest", date(2026, 6, 12), stadt="Salzburg", land="AT")]
        assert behalten(neu, alt)[0] == 0

    def test_kurzfristig_verschoben_heisst_nicht_stattgefunden(self):
        """Dieselbe Seite nennt in der Woche des Termins einen neuen im selben
        Jahr: Der alte fand nie statt."""
        alt = [fest("Beispielfest", date(2027, 1, 2))]
        neu = [fest("Beispielfest", date(2027, 9, 18))]
        n, [einzig] = behalten(neu, alt)
        assert n == 0 and einzig.zusatz == ""

    def test_dieselbe_seite_beschreibt_das_naechste_jahr(self):
        """Die vergangene Ausgabe bleibt, auch wenn ihre Seite jetzt die von
        2027 zeigt, mit Termin oder ohne."""
        alt = [fest("Wacken Open Air", date(2026, 7, 29), stadt="Wacken", seite="wacken"),
               fest("Rockharz", date(2026, 7, 1), stadt="Ballenstedt", seite="rockharz")]
        neu = [fest("Wacken Open Air", date(2027, 7, 28), stadt="Wacken", seite="wacken"),
               Festival(name="Rockharz", jahr="2027",
                        quellen={"festivalticker": "https://festivalticker.example/rockharz"})]
        n, festivals = behalten(neu, alt)
        assert n == 2
        assert sorted(f.jahr for f in festivals) == ["2026", "2026", "2027", "2027"]
        assert len({f.kennung for f in festivals}) == 4

    def test_das_zweite_wochenende_ersetzt_nicht_das_erste(self):
        """In Bückeburg liegen beide eine Woche auseinander. Räumt die Quelle
        das erste ab, ist das zweite kein Beleg dafür, dass es noch dasteht."""
        alt = [fest("Spectaculum", date(2026, 7, 25), date(2026, 7, 26), seite="1"),
               fest("Spectaculum", date(2026, 8, 1), date(2026, 8, 2), seite="2")]
        neu = [fest("Spectaculum", date(2026, 8, 1), date(2026, 8, 2), seite="2")]
        n, festivals = behalten(neu, alt)
        assert n == 1 and [f.von.day for f in festivals] == [25, 1]

    def test_ein_alter_hinweis_geht(self):
        """364 vergangene Ausgaben standen mit Termin da und zugleich mit
        „Termin offen", weil die Ankündigung des nächsten Jahres in ihnen
        aufgegangen war."""
        alt = [fest("Beispielfest", date(2026, 6, 12),
                    hinweis="Termin offen; letzte gefundene Ausgabe 2026"),
               fest("Anderes Fest", date(2026, 6, 13), hinweis="Ausverkauft")]
        assert [f.hinweis for f in behalten([], alt)[1]] == ["", "Ausverkauft"]

    def test_eine_band_heisst_auch_im_alten_lineup_wie_heute(self):
        """Fällt das alte Jahr aus den Funden, kippt die Mehrheit der
        Schreibweisen. Die Seite führte dieselbe Band dann zweimal, einmal mit
        den vergangenen und einmal mit den kommenden Festen. LP bleibt LP."""
        alt = [fest("Kieler Woche", date(2026, 6, 20),
                    bands={b: b for b in ("Deborah De Luca", "LP", "Nur Damals")})]
        neu = [fest("Rockharz", date(2027, 7, 1),
                    bands={b: b for b in ("Deborah de Luca", "Linkin Park")})]
        assert behalten(neu, alt)[1][0].lineup == ["Deborah de Luca", "LP", "Nur Damals"]

    def test_eine_einzelne_quelle_verlegt_kein_vergangenes_fest(self):
        """Im Januar räumt eine Quelle ihr 2026 ab, und die verbliebene war
        überstimmt: Yard zog so von Portugal nach Schweden, und Release Athens
        dauerte statt zwei Monaten fünf Tage."""
        alt = [fest("Release Athens", date(2026, 6, 1), date(2026, 7, 31), stadt="Athen",
                    land="GR", quellen=("festivalticker", "festivalalarm"))]
        neu = [fest("Release Athens", date(2026, 6, 1), date(2026, 6, 5), stadt="Palaio Faliro",
                    land="GR", quellen=("festivalalarm",), preis="ab 50 €")]
        n, [einzig] = behalten(neu, alt)
        assert (n, einzig.stadt, einzig.bis) == (0, "Athen", date(2026, 7, 31))
        assert einzig.preis == "ab 50 €"             # was vorher fehlte, kommt dazu

    def test_ein_ueberstimmter_termin_wird_kein_zweites_fest(self):
        """North Sea Jazz war im Juli. Eine Quelle nannte den November und stand
        allein, bis die anderen im Januar ihr 2026 abräumten."""
        alt = [fest("North Sea Jazz", date(2026, 7, 10), date(2026, 7, 12), stadt="Rotterdam",
                    land="NL", quellen=("festivalticker", "festivalalarm"))]
        neu = [fest("North Sea Jazz", date(2026, 11, 14), stadt="Rotterdam", land="NL",
                    quellen=("festivalalarm",))]
        n, [einzig] = behalten(neu, alt)
        assert (n, einzig.von, einzig.bis) == (0, date(2026, 7, 10), date(2026, 7, 12))

    def test_die_zweite_ausgabe_desselben_jahres_bleibt_eine_zweite(self):
        """Bo-Mit-Rock im März und im September, beide vorbei und beide bekannt."""
        alt = [fest("Bo-Mit-Rock", date(2026, 3, 7)), fest("Bo-Mit-Rock", date(2026, 9, 12))]
        neu = [fest("Bo-Mit-Rock", date(2026, 9, 12))]
        n, festivals = behalten(neu, alt)
        assert n == 1 and [f.von.month for f in festivals] == [3, 9]

    def test_ein_verzeichnis_ohne_termine_haelt_keinen_alten_termin_fest(self):
        """festivism nennt nie einen Tag. Steht seine Seite jetzt für sich,
        gilt der berichtigte Termin der übrigen: SXSW begann am 12. März."""
        alt = [fest("SXSW", date(2026, 3, 10), stadt="Austin", land="US",
                    quellen=("festivalticker", "festivism"))]
        neu = [fest("SXSW", date(2026, 3, 12), stadt="Austin", land="US")]
        festivals = list(neu)
        vergangene_behalten(festivals, alt, HEUTE, GRENZE, AKTIV | {"festivism"})
        [einzig] = festivals
        assert einzig.von == date(2026, 3, 12) and "festivism" in einzig.quellen

    def test_dieselben_quellen_duerfen_sich_berichtigen(self):
        alt = [fest("Kieler Woche", date(2026, 6, 20), date(2026, 6, 28))]
        neu = [fest("Kieler Woche", date(2026, 6, 21), date(2026, 6, 28))]
        assert behalten(neu, alt)[1][0].von == date(2026, 6, 21)


class TestAusFrueherenLernen:
    """Einer Ankündigung ohne Termin fehlt meist noch mehr. Was sich von Jahr
    zu Jahr kaum ändert, weiß die letzte Ausgabe."""

    ALT = dict(stadt="Hockenheim", ort="Hockenheimring", plz="68766", genre="Pop",
               webseite="https://gluecksgefuehle-festival.de")

    def offen(self, name="Glücksgefühle Festival", **rest):
        return Festival(name=name, quellen={"festivalalarm": "https://x.example/1"},
                        **{"land": "DE", **rest})

    def test_ort_adresse_und_genre(self):
        alt = [fest("Glücksgefühle Festival", date(2025, 9, 11), stadt="Hockenheim",
                    genre="Schlager"),
               fest("Glücksgefühle Festival", date(2026, 9, 3), **self.ALT)]
        _, festivals = behalten([self.offen(jahr="2027")], alt)
        offen = festivals[-1]
        assert {k: getattr(offen, k) for k in self.ALT} == self.ALT

    def test_nichts_was_nur_fuer_damals_galt(self):
        """Eine Suche nach vorn fände sonst, was vorbei ist."""
        alt = fest("Glücksgefühle Festival", date(2026, 9, 3), **self.ALT, preis="VVK 99 €",
                   besucher="200000", hinweis="Ausverkauft", bands={"ghost": "Ghost"},
                   abgesagt=True)
        offen = behalten([self.offen()], [alt])[1][-1]
        assert offen.stadt == "Hockenheim"
        assert (offen.von, offen.preis, offen.besucher, offen.hinweis, offen.lineup,
                offen.abgesagt) == (None, "", "", "", [], False)

    def test_was_die_ankuendigung_nennt_gilt(self):
        """Zieht das Fest um, passt die alte Spielstätte nicht mehr."""
        alt = [fest("Glücksgefühle Festival", date(2026, 9, 3), **self.ALT)]
        offen = behalten([self.offen(stadt="Mannheim", genre="Schlager")], alt)[1][-1]
        assert (offen.stadt, offen.ort, offen.plz, offen.genre) == (
            "Mannheim", "", "", "Schlager")

    def test_aus_mehreren_staedten_keine(self):
        alt = [fest("Irish Folk Festival", date(2026, 10, 9), stadt="Bonn"),
               fest("Irish Folk Festival", date(2026, 10, 10), stadt="Jena")]
        assert behalten([self.offen("Irish Folk Festival")], alt)[1][-1].stadt == ""

    def test_eine_kommende_ausgabe_verraet_nichts(self):
        """Sie ist nicht dieselbe wie die ohne Termin, sonst stünden sie nicht
        nebeneinander."""
        neu = [fest("Glücksgefühle Festival", date(2027, 9, 2), **self.ALT),
               self.offen(jahr="2028")]
        assert behalten(neu, [])[1][-1].stadt == ""


class TestRueckweg:
    def test_was_hinausging_kommt_genauso_zurueck(self):
        f = fest("Wacken Open Air", date(2026, 7, 29), date(2026, 8, 1), stadt="Wacken")
        f.bands = {"powerwolf": "Powerwolf", "saltatio": "Saltatio Mortis"}
        f.preis, f.besucher, f.lat, f.lon = "333 €", "85000", 54.02, 9.37
        zurueck = Festival.aus_json(f.als_json())
        assert zurueck.als_json() == f.als_json()
        assert zurueck.kennung == f.kennung

    def test_die_zweite_ausgabe_behaelt_ihre_kennung(self):
        """Ihr Zusatz steht nicht in der ausgelieferten Form. Ohne ihn zeigte
        die Seite bei der zweiten die Neuigkeiten der ersten."""
        _, hinaus = behalten([fest("Bo-Mit-Rock", date(2026, 9, 12), seite="2")],
                             [fest("Bo-Mit-Rock", date(2026, 3, 7), seite="1")])
        zurueck = aus_bestand([f.als_json() for f in hinaus])
        assert [f.kennung for f in zurueck] == [f.kennung for f in hinaus]
        assert len({f.kennung for f in zurueck}) == 2
