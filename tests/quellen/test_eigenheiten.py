"""Die Eigenheiten einzelner Quellen.

festivalabroad führt Feste, deren nächster Termin noch aussteht, ohne
Datenblatt; festivism kennt Konzerte in Minecraft; wannafest listet
überwiegend Clubabende; festivalticker reiht Bandnamen ohne Trennzeichen;
festivalhopper stellt einen Ticketkasten hinter den Preis; festivalfinder.eu
nennt mehrere Spielorte und bei eintägigen Festivals nur einen Tag. Jede dieser Eigenheiten stand einmal
falsch in den Daten.

festivalplaner kam im Dezember 2026 dazu, mit vergangenen Ausgaben unter
eigener Adresse, leeren Doppeln und Adressen mit zwei Schemata. Die stehen hier,
bevor sie in den Daten stehen. Wer zugleich dazukam, aber ruht, bis sein
Betreiber zustimmt, liest hier trotzdem schon: festivalinfo, technoairlines,
touslesfestivals und thatfestivalsite, an Seiten mit erfundenen Festivals
(test_korpus.py). festileaks folgte an Weihnachten: eine Liste auf
Niederländisch, Seite für Seite.
"""

import json
import re
import time
from datetime import date

import pytest

from festivalfinder.kern.orte import ist_land
from festivalfinder.kern.text import valid_band
from festivalfinder.quellen import alle
from festivalfinder.quellen.festileaks import listenseite, termin
from festivalfinder.quellen.festivalabroad import ort_aus
from festivalfinder.quellen.festivalinfo import monate, monatsseite
from festivalfinder.quellen.festivalticker import bands as ft_bands
from festivalfinder.quellen.thatfestivalsite import acts as tfs_acts
from festivalfinder.quellen.thatfestivalsite import seitendaten, tag
from festivalfinder.quellen.wannafest import land_und_ort

from ..conftest import KAPUTT, StillerAbrufer, seite

LESER = {q.name: q for q in alle()}


@pytest.fixture
def netz():
    return StillerAbrufer()


class TestFestivalabroad:
    def test_datenblatt_wird_vollstaendig_gelesen(self, netz):
        f = LESER["festivalabroad"].lesen(
            netz, "https://www.festivalabroad.com/festivals/jazztage-dresden",
            seite("festivalabroad_1.html.gz"))
        assert f.name == "Jazztage Dresden"
        assert (f.von, f.bis) == (date(2026, 1, 16), date(2026, 10, 17))
        assert (f.stadt, f.land) == ("Dresden", "DE")
        assert f.ort == "Weingut Zimmerling"
        assert (round(f.lat, 3), round(f.lon, 3)) == (51.049, 13.856)
        assert f.webseite == "https://www.jazztage-dresden.de"
        assert (f.kapazitaet, f.besucher) == ("18000", "")
        assert "Jazz" in f.genre

    @pytest.mark.parametrize("angabe,land,ort", [
        ("Dresden, Germany", "DE", "Dresden"),
        # Reste der Postleitzahl, der Provinz, des Kantons, des Bundesstaats
        ("AB Amsterdam, Netherlands", "NL", "Amsterdam"),
        ("AK 's-Hertogenbosch, Netherlands", "NL", "'s-Hertogenbosch"),
        ("KD Afferden Gld, Netherlands", "NL", "Afferden Gld"),
        ("AD Andorra la Vella, Andorra", "AD", "Andorra la Vella"),
        ("Reggio Emilia RE, Italy", "IT", "Reggio Emilia"),
        ("Steinhausen ZG, Switzerland", "CH", "Steinhausen"),
        ("London E LN, United Kingdom", "GB", "London"),
        ("Waltham Abbey EN AB, United Kingdom", "GB", "Waltham Abbey"),
        ("Attard ATD, Malta", "MT", "Attard"), ("Kobenhavn K, Denmark", "DK", "Kobenhavn"),
        ("Launceston TAS, Australia", "Australia", "Launceston"),
        ("Singapore 018947, Singapore", "SG", "Singapore"),
        # Kein Ort mehr übrig
        ("BH ND, United Kingdom", "GB", ""), ("D YC, Ireland", "IE", ""), ("PG, Italy", "IT", ""),
        ("Rue Ravenstein, Belgium", "BE", ""), ("Jamaica Street, United Kingdom", "GB", ""),
        ("ul. Mickiewicza, Poland", "PL", ""), ("Glemmtaler Landesstrasse, Austria", "AT", ""),
        ("Allatkerti krt. -, Hungary", "HU", ""), ("Galileistraat, Netherlands", "NL", ""),
        ("90 min. from Vienna, Austria", "AT", ""), ("Unnamed Road, Turkey", "TR", ""),
        # So heißen die Orte
        ("A Coruña, Spain", "ES", "A Coruña"), ("Les 2 Alpes, France", "FR", "Les 2 Alpes"),
        ("NYC, USA", "US", "NYC"), ("Viareggio, Italy", "IT", "Viareggio"),
        ("Neustadt an der Weinstrasse, Germany", "DE", "Neustadt an der Weinstrasse"),
        ("Adwick le Street, United Kingdom", "GB", "Adwick le Street"),
        ("St Andrews, United Kingdom", "GB", "St Andrews"), ("", "", ""),
    ])
    def test_reste_der_anschrift_sind_kein_ort(self, angabe, land, ort):
        """Aus der Anschrift streicht die Quelle nur die Ziffern. Auf der Seite
        stand deshalb „BW Amsterdam", „Roma RM" oder „Jamaica Street"."""
        assert ort_aus(angabe, land) == ort

    def test_ohne_datenblatt_zaehlt_der_titel(self, netz):
        """„2000trees – Gloucestershire, United Kingdom 2027": Der Termin steht
        noch nicht fest, alles andere schon."""
        html = ("<html><head><title>2000trees – Gloucestershire, United Kingdom"
                " 2027</title></head><body>TBA – last edition: 8 Jul 2026</body></html>")
        f = LESER["festivalabroad"].lesen(
            netz, "https://www.festivalabroad.com/festivals/2000trees", html)
        assert f.name == "2000trees"
        assert (f.stadt, f.land) == ("Gloucestershire", "GB")
        assert f.von is None

    def test_abgeschnittener_titel_erfindet_kein_land(self, netz):
        """Lange Titel schneidet die Seite mit Auslassungszeichen ab: aus
        „United States" wird „United State…"."""
        html = ("<html><head><title>Songwriters – Santa Rosa Beach, United State…"
                "</title></head><body></body></html>")
        f = LESER["festivalabroad"].lesen(
            netz, "https://www.festivalabroad.com/festivals/x", html)
        assert f.stadt == "Santa Rosa Beach"
        assert f.land == ""

    def test_der_ort_steht_nicht_hinter_dem_hinweis_auf_den_termin(self, netz):
        """Seit 2026: „… – Dates to Be Announced | Bend, Unit…". Der volle Ort
        steht im Verweis auf die Länderseite."""
        html = ("<html><head><title>4 Peaks Music Festival – Dates to Be Announced"
                " | Bend, Unit…</title></head><body><h1>4 Peaks Music Festival</h1>"
                '<span><a href="/festivals-in-united-states">Bend, United States</a>'
                "</span></body></html>")
        f = LESER["festivalabroad"].lesen(
            netz, "https://www.festivalabroad.com/festivals/4-peaks", html)
        assert f.name == "4 Peaks Music Festival"
        assert (f.stadt, f.land) == ("Bend", "US")

    def test_ohne_verweis_hilft_der_titel(self, netz):
        html = ("<html><head><title>Ability Fest – Dates to Be Announced | "
                "Melbourne, Australia</title></head><body></body></html>")
        f = LESER["festivalabroad"].lesen(
            netz, "https://www.festivalabroad.com/festivals/ability", html)
        assert (f.stadt, f.land) == ("Melbourne", "AU")

    def test_ohne_titel_kein_datensatz(self, netz):
        assert LESER["festivalabroad"].lesen(
            netz, "https://www.festivalabroad.com/festivals/x",
            "<html><body>nichts</body></html>") is None


FA = "https://www.festival-alarm.com"


def jahresseite(jahr: int, *feste: str, ende: str = "</body></html>") -> str:
    """Eine Jahresseite von festival-alarm, auf das Nötige gekürzt."""
    return ("<html><body>"
            + "".join(f'<a href="/Festivals-{jahr}/{f}">{f}</a>' for f in feste)
            + ende)


class TestFestivalAlarm:
    """Am 14. Dezember 2026 nannte die Jahresseite 2027 im Lauf kein einziges
    Festival, und 467 fehlten — ohne eine Zeile im Bericht. Ob sie halb kam
    oder gar nicht, ist nicht mehr zu klären. Beides zählt jetzt nicht und
    wird gemeldet."""

    def adressen(self, netz):
        return LESER["festivalalarm"].adressen(netz, 2026)

    def test_ganze_jahresseiten_liefern_alles(self, netz):
        netz.seiten = {f"{FA}/Festivals-2026": jahresseite(2026, "a", "b"),
                       f"{FA}/Festivals-2027": jahresseite(2027, "c")}
        assert self.adressen(netz) == [f"{FA}/Festivals-2026/a", f"{FA}/Festivals-2026/b",
                                       f"{FA}/Festivals-2027/c"]
        assert netz.meldungen == []

    def test_eine_abgebrochene_jahresseite_zaehlt_nicht(self, netz):
        """Was sie nennt, kann ein Bruchteil sein. Das Fehlende kommt aus dem
        letzten guten Stand, und das geht nur, wenn sie gar nicht zählt."""
        netz.seiten = {f"{FA}/Festivals-2026": jahresseite(2026, "a", ende="<div>"),
                       f"{FA}/Festivals-2027": jahresseite(2027, "c")}
        assert self.adressen(netz) == [f"{FA}/Festivals-2027/c"]
        assert netz.meldungen == [f"Liste nicht ladbar: {FA}/Festivals-2026"]

    def test_eine_ganze_jahresseite_ohne_festival_zaehlt_auch_nicht(self, netz):
        """Für dieses und das nächste Jahr stehen immer Festivals dort."""
        netz.seiten = {f"{FA}/Festivals-2026": jahresseite(2026, "a"),
                       f"{FA}/Festivals-2027": jahresseite(2027)}
        assert self.adressen(netz) == [f"{FA}/Festivals-2026/a"]
        assert netz.meldungen == [f"Liste nicht ladbar: {FA}/Festivals-2027"]

    def test_spaetere_jahre_duerfen_leer_sein_oder_fehlen(self, netz):
        """2028 nannte im Dezember 2026 vier Festivals, 2029 gab es noch nicht."""
        netz.seiten = {f"{FA}/Festivals-2026": jahresseite(2026, "a"),
                       f"{FA}/Festivals-2027": jahresseite(2027, "c"),
                       f"{FA}/Festivals-2028": jahresseite(2028)}
        assert len(self.adressen(netz)) == 2
        assert netz.meldungen == []

    def test_fehlt_die_seite_des_naechsten_jahres_wird_das_gemeldet(self, netz):
        """Für 2028 gab es im Dezember 2026 schon eine Seite. Antwortet die für
        das nächste Jahr mit 404, stimmt etwas nicht."""
        netz.seiten = {f"{FA}/Festivals-2026": jahresseite(2026, "a")}
        netz.verschwunden.add(f"{FA}/Festivals-2027")
        assert self.adressen(netz) == [f"{FA}/Festivals-2026/a"]
        assert netz.meldungen == [
            f"Liste nicht ladbar: {FA}/Festivals-2027 (gibt es nicht)"]

    def test_regionsseiten_muessen_auch_ganz_sein(self, netz):
        region = f"{FA}/festival/region/Deutschland/2026/DE"
        netz.seiten = {
            f"{FA}/Festivals-2026": jahresseite(
                2026, "a", ende='<a href="/festival/region/Deutschland/2026/DE">DE</a>'
                               "</body></html>"),
            f"{FA}/Festivals-2027": jahresseite(2027, "c"),
            region: jahresseite(2026, "b", ende="")}
        assert f"{FA}/Festivals-2026/b" not in self.adressen(netz)
        netz.seiten[region] = jahresseite(2026, "b")
        assert f"{FA}/Festivals-2026/b" in self.adressen(netz)

    @staticmethod
    def lesen(netz, titel: str, rumpf: str = "Zahlen und Fakten Stadt: 04567 Kitzscher "
                                             "Land: Deutschland Veranstaltungsplatz", blatt=None):
        """Eine Festivalseite, auf Titel, Felder und Datenblatt gekürzt."""
        daten = f'<script type="application/ld+json">{json.dumps(blatt)}</script>' if blatt else ""
        return LESER["festivalalarm"].lesen(
            netz, f"{FA}/Festivals-2027/x",
            f"<html><head></head><body><h1>{titel}</h1>{daten}<p>{rumpf}</p></body></html>")

    @pytest.mark.parametrize("titel, von, bis", [
        ("Rockharz 07.07. - 10.07.2027", (2027, 7, 7), (2027, 7, 10)),
        ("Hai in den Mai 30.04.2027", (2027, 4, 30), (2027, 4, 30)),
        # Das Jahr hinten gehört zum Ende. Bis Dezember 2026 kam ein Festival
        # über Silvester ohne Termin heraus.
        ("Silvester Open Air 30.12. - 01.01.2027", (2026, 12, 30), (2027, 1, 1)),
    ])
    def test_der_termin_aus_dem_titel(self, netz, titel, von, bis):
        f = self.lesen(netz, titel)
        assert (f.von, f.bis) == (date(*von), date(*bis))
        assert not re.search(r"\d", f.name)

    def test_ohne_termin_im_titel_hilft_das_datenblatt(self, netz):
        f = self.lesen(netz, "Rockharz", blatt={
            "@type": "Event", "startDate": "2027-07-07", "endDate": "2027-07-10"})
        assert (f.von, f.bis) == (date(2027, 7, 7), date(2027, 7, 10))

    def test_abgesagt(self, netz):
        """So steht es auf elf Seiten vom Oktober 2026; gelesen wurde es nicht."""
        felder_ = "Das Festival ist abgesagt! Zahlen und Fakten Stadt: Verden Land: Deutschland"
        assert self.lesen(netz, "Verenden Metalfestival 08.08.2026", felder_).abgesagt
        assert not self.lesen(netz, "Verenden Metalfestival 08.08.2026").abgesagt

    def test_ein_wartungshinweis_ist_kein_festival(self, netz):
        """Er kommt mit „200 OK" und einer Überschrift. Bis Dezember 2026 wurde
        daraus ein Festival, und es ersetzte das echte."""
        assert self.lesen(netz, "Wartungsarbeiten", "Wir sind gleich wieder da.") is None


class TestFestivism:
    def test_die_spielwelt_zaehlt_nicht(self, netz):
        """„XW" steht bei dieser Quelle für Konzerte in Minecraft und Roblox.
        Die gibt es wirklich — hinfahren kann man nicht."""
        html = ('<script type="application/ld+json">{"@type":"Event",'
                '"name":"Block Party","location":{"address":'
                '{"addressCountry":"XW","addressLocality":"Minecraft"}}}</script>')
        assert LESER["festivism"].lesen(netz, "https://www.festivism.com/festivals/x",
                                        html) is None

    def test_online_zaehlt_auch_nicht(self, netz):
        html = ('<script type="application/ld+json">{"@type":"Event",'
                '"name":"Stream Fest","eventAttendanceMode":'
                '"https://schema.org/OnlineEventAttendanceMode",'
                '"location":{"address":{"addressCountry":"DE"}}}</script>')
        assert LESER["festivism"].lesen(netz, "https://www.festivism.com/festivals/x",
                                        html) is None

    def test_ein_echtes_fest_kommt_durch(self, netz):
        f = LESER["festivism"].lesen(netz, "https://www.festivism.com/festivals/x",
                                     seite("festivism_1.html.gz"))
        assert f is not None and f.name and f.von is None


FI_HEUTE = date(2026, 12, 15)


def fi_monate(abweichend: dict[str, str] | None = None) -> dict[str, str]:
    """Die 13 Monatsseiten ab Dezember 2026: im Dezember die Probe mit vier
    Datenblättern, sonst leere Seiten."""
    seiten = {monatsseite(j, m): "<html><body></body></html>" for j, m in monate(FI_HEUTE)}
    seiten[monatsseite(2026, 12)] = seite("festivalinfo_monat.html.gz")
    seiten.update(abweichend or {})
    return seiten


def fi_datenblatt(name: str, **mehr: str) -> str:
    """Ein Datenblatt der Monatsansicht, auf das Nötige gekürzt."""
    felder = {"@type": "Festival", "name": name, "startDate": "2026-12-12",
              "url": "https://www.festivalinfo.nl/festival/1/X/2026/",
              "location": {"@type": "Place", "name": name, "address": {
                  "addressLocality": "Utrecht", "addressCountry": "NL"}}, **mehr}
    return f'<script type="application/ld+json">{json.dumps(felder)}</script>'


class TestFestivalinfo:
    """Die Quelle ruht, bis ihr Betreiber zustimmt. Dass sie dann richtig
    liest, steht trotzdem schon fest."""

    @staticmethod
    def lesen(netz, seit: int = 2026):
        return LESER["festivalinfo"].monate_lesen(netz, seit, FI_HEUTE)

    def test_die_monatsansicht(self):
        funde = {f.name: f for f in self.lesen(StillerAbrufer(fi_monate()))}
        assert set(funde) == {"Verzonnen Kerstpop", "Voorbeeldweek", "Nacht van Nergens",
                              "Denkbeeldig Feest"}
        f = funde["Voorbeeldweek"]
        assert (f.von, f.bis) == (date(2026, 12, 5), date(2026, 12, 13))
        assert (f.stadt, f.land) == ("Bedachterdam", "NL")
        assert f.lineup == ("De Voorbeelden", "Proefballon", "Niemand & Co", "Testbeeld")
        assert f.preis == "", "Angebote ohne Preis sind keine Preisangabe"
        assert funde["Nacht van Nergens"].preis == "ab EUR 53,50"
        assert funde["Denkbeeldig Feest"].land == "BE"
        assert [f.name for f in funde.values() if f.abgesagt] == ["Denkbeeldig Feest"]

    @pytest.mark.parametrize("fassung", KAPUTT)
    def test_aus_einer_kaputten_liste_wird_kein_festival(self, fassung):
        html = KAPUTT[fassung](seite("festivalinfo_monat.html.gz"))
        assert self.lesen(StillerAbrufer(fi_monate({monatsseite(2026, 12): html}))) == []

    def test_jeder_fund_ist_sauber(self):
        """Was die echten Seiten der übrigen Quellen bestehen müssen
        (test_korpus.py), gilt auch hier."""
        for f in self.lesen(StillerAbrufer(fi_monate())):
            assert f.name == f.name.strip() and not re.search(r"\b20\d\d$", f.name)
            assert ist_land(f.land) and f.stadt
            assert f.von and f.bis >= f.von and f.jahr == str(f.von.year)
            assert all(valid_band(a) for a in f.lineup)
            assert not f.webseite, "festivalinfo nennt keine offizielle Seite"

    def test_der_festivalname_ist_keine_spielstaette(self):
        funde = {f.name: f for f in self.lesen(StillerAbrufer(fi_monate()))}
        assert funde["Verzonnen Kerstpop"].ort == ""

    def test_das_jahr_faellt_aus_dem_namen(self):
        html = fi_datenblatt("Popronde Utrecht 2026")
        (f,) = self.lesen(StillerAbrufer(fi_monate({monatsseite(2026, 12): html})))
        assert (f.name, f.ort) == ("Popronde Utrecht", "")

    def test_der_guenstigste_preis(self):
        html = fi_datenblatt("X", offers=[{"price": "37.50", "priceCurrency": "EUR"},
                                          {"price": "13.75", "priceCurrency": "EUR"},
                                          {"priceCurrency": "EUR"}])
        (f,) = self.lesen(StillerAbrufer(fi_monate({monatsseite(2026, 12): html})))
        assert f.preis == "ab EUR 13,75"

    def test_der_guenstigste_in_euro(self):
        """24 Pfund sind mehr als 25 Euro, nicht weniger."""
        html = fi_datenblatt("X", offers=[{"price": "24", "priceCurrency": "GBP"},
                                          {"price": "25", "priceCurrency": "EUR"}])
        (f,) = self.lesen(StillerAbrufer(fi_monate({monatsseite(2026, 12): html})))
        assert f.preis == "ab EUR 25,00"

    def test_abgesagt(self):
        html = fi_datenblatt("X", eventStatus="https://schema.org/EventCancelled")
        (f,) = self.lesen(StillerAbrufer(fi_monate({monatsseite(2026, 12): html})))
        assert f.abgesagt

    def test_dreizehn_monate_ab_dem_laufenden(self):
        netz = StillerAbrufer(fi_monate())
        self.lesen(netz)
        assert netz.gefragt == [monatsseite(j, m) for j, m in monate(FI_HEUTE)]
        assert (netz.gefragt[0], netz.gefragt[-1]) == \
            (monatsseite(2026, 12), monatsseite(2027, 12))

    def test_monate_ueber_den_jahreswechsel(self):
        assert monate(date(2026, 11, 30), 3) == [(2026, 11), (2026, 12), (2027, 1)]

    def test_ein_spaeteres_startjahr(self):
        netz = StillerAbrufer()
        self.lesen(netz, seit=2028)
        assert netz.gefragt == [monatsseite(2028, 1)]

    def test_wer_zwei_monate_dauert_steht_einmal_da(self):
        doppelt = fi_monate({monatsseite(2027, 1): seite("festivalinfo_monat.html.gz")})
        assert len(self.lesen(StillerAbrufer(doppelt))) == 4

    def test_ein_fehlender_monat_laesst_den_stand_stehen(self):
        """Eine Sammelquelle liefert ihre ganze Antwort; fehlte ein Monat, fielen
        seine Festivals aus dem Bestand, statt dass der letzte Stand einspringt."""
        seiten = fi_monate()
        del seiten[monatsseite(2027, 3)]
        netz = StillerAbrufer(seiten)
        assert self.lesen(netz) == []
        assert any("nicht ladbar" in m for m in netz.meldungen)

    def test_ruht_ohne_jede_anfrage(self):
        netz = StillerAbrufer()
        assert LESER["festivalinfo"].ruht
        assert LESER["festivalinfo"].wieder_offen(netz, 2026) is None
        assert not netz.gefragt


FL_HEUTE = date(2026, 12, 25)


def fl_seite(nr: int) -> str:
    """Die Adresse einer Listenseite, gefragt am ersten Weihnachtstag 2026."""
    return listenseite(date(2026, 12, 1), nr)


def fl_eintrag(titel: str = "X", tage: str = "10 juni 2027", ort: str = "Utrecht, Nederland",
               flagge: str = "nl Nederland", pfad: str = "/festival/x/2027/",
               lineup: str = "") -> str:
    """Ein Eintrag der Agendaliste, auf das Nötige gekürzt."""
    kuerzel, _, land = flagge.partition(" ")
    bild = f'<img alt="{land}" src="/media/flags/{kuerzel}.png">' if flagge else ""
    return ('<div class="festivals-list-item">'
            f'<a class="festival-item article" href="{pfad}">'
            f'<span class="festival-title">{titel} </span>'
            f'<span class="festival-date"> {tage} </span>'
            f'<span class="festival-location"><div class="flag">{bild}</div>'
            f'<span>{ort}</span></span></a><div class="line-up-names">{lineup}</div></div>')


def fl_liste(*eintraege: str, gesamt: int | None = None) -> str:
    """Eine Seite der Agendaliste mit der Zählung, die sie selbst mitbringt."""
    zahl = len(eintraege) if gesamt is None else gesamt
    return "".join(eintraege) + f'<input type="hidden" id="totalres-val" value="{zahl}">'


def fl_feste(ab: int, bis: int) -> list[str]:
    """Fortlaufend benannte Einträge, jeder mit eigener Adresse."""
    return [fl_eintrag(f"Fest {i}", pfad=f"/festival/fest-{i}/2027/") for i in range(ab, bis)]


def fl_agenda(anzahl: int) -> dict[str, str]:
    """So viele Festivals, zu je 20 auf die Seiten der Agenda verteilt."""
    return {fl_seite(i // 20 + 1): fl_liste(*fl_feste(i, min(i + 20, anzahl)), gesamt=anzahl)
            for i in range(0, anzahl, 20)}


class TestFestileaks:
    @staticmethod
    def lesen(seiten: dict[str, str] | StillerAbrufer, seit: int = 2026):
        netz = seiten if isinstance(seiten, StillerAbrufer) else StillerAbrufer(seiten)
        return LESER["festileaks"].liste_lesen(netz, seit, FL_HEUTE)

    def eintrag(self, **felder):
        """Was der Leser aus einem einzelnen Eintrag macht."""
        (f,) = self.lesen({fl_seite(1): fl_liste(fl_eintrag(**felder))})
        return f

    def test_die_agendaliste(self):
        funde = {f.name: f for f in self.lesen({fl_seite(1): seite("festileaks_liste.html.gz")})}
        assert set(funde) == {
            "Strandopening", "All Day Long ZeeZout Special", "Pitfest", "Rock im Park",
            "Bergenfest", "Heartland Festival", "Festival De Nimes", "Festival De Achtertuin"}
        f = funde["Rock im Park"]
        assert (f.von, f.bis) == (date(2027, 6, 4), date(2027, 6, 6))
        assert (f.stadt, f.land) == ("Nürnberg", "DE"), "dort steht „Neurenberg“"
        assert f.lineup == ("Bring Me the Horizon", "Evanescence", "Parkway Drive")
        assert f.url == "https://festileaks.com/festival/rock-im-park/2027/"
        assert (funde["Bergenfest"].stadt, funde["Bergenfest"].land) == ("Bergen", "NO")
        assert funde["Pitfest"].lineup == (), "die Bitte um ein Line-up ist kein Act"

    @pytest.mark.parametrize("fassung", KAPUTT)
    def test_aus_einer_kaputten_liste_wird_kein_festival(self, fassung):
        assert self.lesen({fl_seite(1): KAPUTT[fassung](seite("festileaks_liste.html.gz"))}) == []

    def test_jeder_fund_ist_sauber(self):
        """Was die echten Seiten der übrigen Quellen bestehen müssen
        (test_korpus.py), gilt auch hier."""
        for f in self.lesen({fl_seite(1): seite("festileaks_liste.html.gz")}):
            assert f.name == f.name.strip() and not re.search(r"\b20\d\d$", f.name)
            assert not f.land or ist_land(f.land)
            assert not re.search(r"[(),]", f.stadt)
            assert f.von and f.bis >= f.von and f.jahr == str(f.von.year)
            assert all(valid_band(a) for a in f.lineup)
            assert not (f.preis or f.ort or f.webseite), "das nennt die Liste nicht"
            assert not f.abgesagt

    @pytest.mark.parametrize("text, von, bis", [
        ("31 december 2026", (2026, 12, 31), (2026, 12, 31)),
        ("13-16 januari 2027", (2027, 1, 13), (2027, 1, 16)),
        ("31 maart - 4 april 2027", (2027, 3, 31), (2027, 4, 4)),
        ("29 april – 1 mei 2027", (2027, 4, 29), (2027, 5, 1)),
        ("30 december - 2 januari 2027", (2026, 12, 30), (2027, 1, 2)),
        ("30 december 2026 - 2 januari 2027", (2026, 12, 30), (2027, 1, 2)),
        ("13 juni - 11 september 2027", (2027, 6, 13), (2027, 9, 11)),
    ])
    def test_termine(self, text, von, bis):
        assert termin(text) == (date(*von), date(*bis))

    @pytest.mark.parametrize("text", [
        "", "Datum onbekend", "juni 2027", "31 februari 2027",
        "25 juli - 10 juni 2027", "16-13 januari 2027", "x - 10 juni 2027"])
    def test_was_kein_termin_ist(self, text):
        """„25 juli - 10 juni" ist verschrieben und kein Fest über elf Monate."""
        assert termin(text) == (None, None)

    def test_ohne_termin_bleibt_die_ausgabe(self):
        """Sie steht hinten im Pfad — „strandopening-2026" ist nur der Name, unter
        dem die Seite einmal angelegt wurde."""
        f = self.eintrag(tage="", pfad="/festival/strandopening-2026/2027/")
        assert (f.von, f.jahr) == (None, "2027")
        assert f.hinweis == "Termin noch nicht veröffentlicht"

    @pytest.mark.parametrize("ort, flagge, stadt, land", [
        ("Groningen, Nederland", "nl Nederland", "Groningen", "NL"),
        ("Bergen (NO), Noorwegen", "no Noorwegen", "Bergen", "NO"),
        ("Chicago, Illinois, Verenigde Staten", "us Verenigde Staten", "Chicago", "US"),
        ("Denemarken", "dk Denemarken", "", "DK"),
        ("Nijmegen", "", "Nijmegen", ""),
        ("", "", "", ""),
        ("Parijs, Frankrijk", "fr Frankrijk", "Paris", "FR"),
        ("Den Bosch, Nederland", "nl Nederland", "'s-Hertogenbosch", "NL"),
        ("Luik, België", "be België", "Lüttich", "BE"),
        ("Liège, België", "be België", "Lüttich", "BE"),
    ])
    def test_ort_und_land(self, ort, flagge, stadt, land):
        f = self.eintrag(ort=ort, flagge=flagge)
        assert (f.stadt, f.land) == (stadt, land)

    @pytest.mark.parametrize("marke, abgesagt", [
        ("Uitverkocht", False), ("Featured", False), ("Cancelled", True)])
    def test_die_marke_gehoert_nicht_zum_namen(self, marke, abgesagt):
        f = self.eintrag(titel=f'Pitfest <span class="label festival-status">{marke}</span>')
        assert (f.name, f.abgesagt) == ("Pitfest", abgesagt)

    def test_die_zahl_der_uebrigen_acts_ist_kein_act(self):
        f = self.eintrag(lineup='<a href="/artist/toto/">Toto</a>, <a href="/artist/sch/">SCH</a>'
                                ' <span class="line-up-more">+294 meer</span>')
        assert f.lineup == ("Toto", "SCH")

    def test_eine_preisverleihung_ist_kein_act(self):
        """Beim Eurosonic Noorderslag steht sie dort unter den Acts."""
        f = self.eintrag(lineup='<a href="/artist/toto/">Toto</a>, '
                                '<a href="/artist/popprijs/">Popprijs</a>')
        assert f.lineup == ("Toto",)

    def test_alle_seiten_bis_zur_letzten(self):
        netz = StillerAbrufer(fl_agenda(45))
        assert len(self.lesen(netz)) == 45
        assert netz.gefragt == [fl_seite(1), fl_seite(2), fl_seite(3)]
        assert not netz.meldungen

    def test_keine_seite_hinter_einer_vollen_letzten(self):
        netz = StillerAbrufer(fl_agenda(40))
        assert len(self.lesen(netz)) == 40
        assert netz.gefragt == [fl_seite(1), fl_seite(2)]

    def test_eine_fehlende_seite_laesst_den_stand_stehen(self):
        """Eine Sammelquelle liefert ihre ganze Antwort: Die Festivals der
        fehlenden Seite fielen sonst aus dem Bestand."""
        seiten = fl_agenda(45)
        del seiten[fl_seite(2)]
        netz = StillerAbrufer(seiten)
        assert self.lesen(netz) == []
        assert len(netz.meldungen) == 1 and "Agendaseite 2" in netz.meldungen[0]

    @pytest.mark.parametrize("html", [
        fl_liste(fl_eintrag(), gesamt=45), fl_liste(), "<html><body>Onderhoud</body></html>"])
    def test_eine_halbe_seite_zaehlt_nicht(self, html):
        """Ihre eigene Zählung verrät es. Auch eine leere Liste ist keine
        Antwort: Kommende Festivals stehen dort immer."""
        netz = StillerAbrufer({**fl_agenda(45), fl_seite(1): html})
        assert self.lesen(netz) == []
        assert "nicht vollständig" in netz.meldungen[0]

    def test_wer_auf_die_naechste_seite_rueckt_steht_einmal_da(self):
        """Kommt während des Lesens ein Festival dazu, schiebt es die übrigen
        weiter: Das letzte der ersten Seite steht dann auch auf der zweiten."""
        netz = StillerAbrufer({**fl_agenda(21), fl_seite(2): fl_liste(*fl_feste(19, 21), gesamt=22)})
        assert len(self.lesen(netz)) == 21
        assert netz.meldungen == ["21 von 22 Festivals der Agenda gelesen: https://festileaks.com"]

    def test_was_auf_eine_gelesene_seite_rueckt_wird_vermisst(self):
        """Fällt währenddessen eines weg, rücken die übrigen vor: Das erste der
        zweiten Seite steht dann auf der ersten, und die ist schon gelesen."""
        netz = StillerAbrufer({**fl_agenda(41), fl_seite(2): fl_liste(*fl_feste(21, 41), gesamt=40)})
        assert "Fest 20" not in {f.name for f in self.lesen(netz)}
        assert netz.meldungen == ["40 von 41 Festivals der Agenda gelesen: https://festileaks.com"]

    @pytest.mark.parametrize("unlesbar", [
        '<div class="festivals-list-item"><span class="festival-title">Y</span></div>',
        fl_eintrag("Y", pfad="//[y/2027/")])
    def test_ein_unlesbarer_eintrag_kostet_nur_sich_selbst(self, unlesbar):
        """Der eine hat keine Adresse, an der des anderen scheitert der Leser."""
        netz = StillerAbrufer({fl_seite(1): fl_liste(fl_eintrag("Pitfest"), unlesbar)})
        assert [f.name for f in self.lesen(netz)] == ["Pitfest"]
        assert netz.meldungen[-1].startswith("1 von 2 Festivals der Agenda gelesen")

    @pytest.mark.parametrize("klasse", ["festival-title", "festival-date", "festival-location"])
    def test_nach_einem_umbau_gilt_die_liste_nicht(self, klasse):
        """Sonst überschriebe sie den guten Stand mit Festivals ohne Termin oder
        Ort, und keine Meldung verriete es: Ihre Zahl stimmte ja."""
        seiten = {adresse: html.replace(f'"{klasse}"', '"umbenannt"')
                  for adresse, html in fl_agenda(45).items()}
        with pytest.raises(ValueError, match="nur 0 von 45 Festivals der Agenda"):
            self.lesen(seiten)

    @pytest.mark.parametrize("ohne", [{"tage": ""}, {"ort": "", "flagge": ""}])
    def test_ein_paar_ohne_termin_oder_ort_sind_kein_umbau(self, ohne, monkeypatch):
        """Zwei von 408 hatten im Dezember 2026 keinen Ort."""
        monkeypatch.setattr("festivalfinder.quellen.festileaks.LUECKEN", 2)

        def mit(anzahl: int) -> dict[str, str]:
            luecken = [fl_eintrag(pfad=f"/festival/luecke-{i}/2027/", **ohne)
                       for i in range(anzahl)]
            return {fl_seite(1): fl_liste(*luecken, *fl_feste(anzahl, 5))}

        assert len(self.lesen(mit(2))) == 5
        with pytest.raises(ValueError, match="nur 2 von 5"):
            self.lesen(mit(3))

    def test_eine_unmoegliche_zahl_beendet_die_runde(self, monkeypatch):
        monkeypatch.setattr("festivalfinder.quellen.festileaks.HOECHSTENS", 2)
        netz = StillerAbrufer(fl_agenda(45))
        assert self.lesen(netz) == []
        assert len(netz.gefragt) == 2
        assert "das kann nicht stimmen" in netz.meldungen[0]

    def test_gefragt_wird_ab_dem_monatsersten_ohne_grenzen(self):
        """Mit den Grenzen der Regler für Preis und Größe fehlten im Dezember
        2026 vier Festivals."""
        adresse = fl_seite(1)
        assert "event_startdate=2026-12-01&event_enddate=2028-12-31&" in adresse
        assert "&weekender=true&soldout=true&cancelled=true&" in adresse
        assert not re.search("ticketprice|cap_", adresse)
        netz = StillerAbrufer()
        self.lesen(netz, seit=2028)
        assert netz.gefragt == [listenseite(date(2028, 1, 1), 1)]


TA = "https://www.technoairlines.com/festival/electric-island-toronto-on-canada-2027"


def ta_seite(name: str, ort: str = "Toronto, ON", land: str = "Canada", **mehr) -> str:
    """Ein Datenblatt von technoairlines, wie im Dezember 2026."""
    felder = {"@context": "https://schema.org", "@type": "MusicEvent", "name": name,
              "startDate": "2027-08-06", "endDate": "2027-08-07",
              "location": {"@type": "Place", "name": "Fort York", "address": {
                  "addressLocality": ort, "addressCountry": land}}, **mehr}
    return f'<script type="application/ld+json">{json.dumps(felder)}</script>'


class TestTechnoairlines:
    """Ruht, bis der Betreiber zustimmt; gelesen würde dann so."""

    def lesen(self, netz, html: str):
        return LESER["technoairlines"].lesen(netz, TA, html)

    def test_das_datenblatt(self, netz):
        f = self.lesen(netz, seite("technoairlines_1.html.gz"))
        assert f.name == "Sample Island"
        assert (f.von, f.bis) == (date(2027, 8, 6), date(2027, 8, 7))
        assert (f.stadt, f.land, f.ort) == ("Nowhereville", "CA", "The Placeholder Grounds")
        assert f.webseite == "https://sample-island.example.org/", "nicht der Ticketshop"

    def test_eine_klammer_ohne_ort_bleibt(self, netz):
        f = self.lesen(netz, ta_seite("Awakenings (Day 1) 2027", "Hilvarenbeek",
                                      "Netherlands"))
        assert (f.name, f.land) == ("Awakenings (Day 1)", "NL")

    def test_der_ort_ohne_land_in_der_klammer(self, netz):
        f = self.lesen(netz, ta_seite("Magic Mountain (Zermatt) 2026", "Zermatt",
                                      "Switzerland"))
        assert (f.name, f.stadt, f.land) == ("Magic Mountain", "Zermatt", "CH")

    def test_landesteile_werden_zum_staat(self, netz):
        f = self.lesen(netz, ta_seite("Riverside (Glasgow, Scotland) 2027", "Glasgow",
                                      "Scotland"))
        assert (f.name, f.land) == ("Riverside", "GB")

    def test_die_eigene_seite_ist_nicht_die_offizielle(self, netz):
        html = ta_seite("X (Toronto, ON, Canada) 2027", organizer={
            "@type": "Organization", "url": "https://www.technoairlines.com/x"})
        assert self.lesen(netz, html).webseite == ""

    def test_abgesagt(self, netz):
        html = ta_seite("X 2027", eventStatus="https://schema.org/EventCancelled")
        assert self.lesen(netz, html).abgesagt

    def test_ruht_ohne_jede_anfrage(self, netz):
        assert LESER["technoairlines"].ruht
        assert LESER["technoairlines"].wieder_offen(netz, 2026) is None
        assert not netz.gefragt


TLF = "https://www.touslesfestivals.com"


def tlf_agenda(*slugs: str, naechste: int | None = None) -> str:
    """Eine Agendaseite von touslesfestivals, wie im Dezember 2026: Menü,
    Einträge und im Kopf der Verweis auf die nächste Seite."""
    kopf = (f'<link rel="next" href="{TLF}/agenda/liste?page={naechste}">'
            if naechste else "")
    menue = "".join(f'<a href="{TLF}/{s}">{s}</a>' for s in ("actualites", "rss", "a-propos"))
    eintraege = "".join(f'<li class="agenda-full-item"><a href="{TLF}/{s}" '
                        f'class="agenda-full-link"><div class="event-title">{s}</div></a></li>'
                        for s in slugs)
    return f"<html><head>{kopf}</head><body>{menue}<ul>{eintraege}</ul></body></html>"


def tlf_seite(**felder) -> str:
    """Ein Festival-Datenblatt von touslesfestivals."""
    blatt = {"@context": "https://schema.org", "@type": "Festival",
             "name": "Festival Panoramas - 2027", "startDate": "2027-04-14T00:00:00+02:00",
             "endDate": "2027-04-17T00:00:00+02:00", **felder}
    return f'<script type="application/ld+json">{json.dumps(blatt)}</script>'


class TestTouslesfestivals:
    """Ruht, bis der Betreiber zustimmt; gelesen würde dann so."""

    def lesen(self, netz, html: str):
        return LESER["touslesfestivals"].lesen(netz, f"{TLF}/festival-panoramas", html)

    def test_das_datenblatt(self, netz):
        f = self.lesen(netz, seite("touslesfestivals_1.html.gz"))
        assert f.name == "Festival Exemple", "ohne „- 2027“"
        assert (f.von, f.bis) == (date(2027, 4, 14), date(2027, 4, 17))
        assert (f.stadt, f.plz, f.land) == ("Nullepart-sur-Mer", "29999", "FR")
        assert f.ort == "SPÉCIMEN - Parc des Exemples"
        assert (f.lat, f.lon) == (48.512345, -3.712345)
        assert f.webseite == "http://festival-exemple.example.org/"
        assert f.lineup == ("Faux Texte", "Lorem Ipsum", "Dj Exemple", "Dj Personne")

    def test_ein_termin_ueber_jahre_ist_keiner(self, netz):
        """„Le Lavoir Electrique" stand vom 5. Juli 2025 bis zum 5. Juli 2028
        in der Agenda."""
        f = self.lesen(netz, tlf_seite(name="Le Lavoir Electrique",
                                       startDate="2025-07-05T00:00:00+02:00",
                                       endDate="2028-07-05T00:00:00+02:00"))
        assert (f.name, f.von, f.bis) == ("Le Lavoir Electrique", None, None)

    def test_ein_langer_sommer_bleibt(self, netz):
        f = self.lesen(netz, tlf_seite(startDate="2027-06-01T00:00:00+02:00",
                                       endDate="2027-09-15T00:00:00+02:00"))
        assert (f.von, f.bis) == (date(2027, 6, 1), date(2027, 9, 15))

    def test_die_eigene_seite_ist_nicht_die_offizielle(self, netz):
        html = tlf_seite(organizer={"@type": "Organization",
                                    "url": f"{TLF}/festival-panoramas"})
        assert self.lesen(netz, html).webseite == ""

    def test_abgesagt(self, netz):
        html = tlf_seite(eventStatus="https://schema.org/EventCancelled")
        assert self.lesen(netz, html).abgesagt

    def test_die_agenda_bis_zur_letzten_seite(self):
        netz = StillerAbrufer({
            f"{TLF}/agenda/liste": tlf_agenda("africolor", "paye-ton-noel", naechste=2),
            f"{TLF}/agenda/liste?page=2": tlf_agenda("musilac", naechste=3),
            f"{TLF}/agenda/liste?page=3": tlf_agenda("green-river-valley")})
        assert LESER["touslesfestivals"].adressen(netz, 2026) == [
            f"{TLF}/{s}" for s in ("africolor", "green-river-valley", "musilac",
                                   "paye-ton-noel")], "ohne Menü und Artikel"
        assert len(netz.gefragt) == 3, "keine Seite hinter der letzten"

    def test_eine_fehlende_seite_beendet_die_runde(self):
        """Was dahinter stand, hält der letzte Stand."""
        netz = StillerAbrufer({f"{TLF}/agenda/liste": tlf_agenda("africolor", naechste=2)})
        assert LESER["touslesfestivals"].adressen(netz, 2026) == [f"{TLF}/africolor"]
        assert any("nicht ladbar" in m for m in netz.meldungen)

    def test_eine_seite_ohne_eintraege_wird_gemeldet(self):
        """Dann hat sich eher der Aufbau geändert, als dass die Agenda leer wäre."""
        netz = StillerAbrufer({f"{TLF}/agenda/liste": tlf_agenda(naechste=2)})
        assert LESER["touslesfestivals"].adressen(netz, 2026) == []
        assert any("ohne Festivals" in m for m in netz.meldungen)
        assert len(netz.gefragt) == 1

    def test_ein_kreis_endet(self):
        netz = StillerAbrufer({
            f"{TLF}/agenda/liste": tlf_agenda("africolor", naechste=2),
            f"{TLF}/agenda/liste?page=2": tlf_agenda("musilac", naechste=2)})
        assert len(LESER["touslesfestivals"].adressen(netz, 2026)) == 2
        assert len(netz.gefragt) == 2

    def test_ruht_ohne_jede_anfrage(self, netz):
        assert LESER["touslesfestivals"].ruht
        assert LESER["touslesfestivals"].wieder_offen(netz, 2026) is None
        assert not netz.gefragt


TFS = "https://www.thatfestivalsite.com"


def tfs_seite(**festival) -> str:
    """Eine Seite von thatfestivalsite: die Daten stehen in `__NEXT_DATA__`."""
    felder = {"festivalName": "Glastonbury", "location": "Somerset, England",
              "country": "United Kingdom", "nextDate": "2027-06-22T14:00:00.000Z",
              "isActive": True, "latitude": 51.159085, "longitude": -2.5834795,
              "festivalYears": [], **festival}
    daten = {"props": {"pageProps": {"festival": felder}}}
    return f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(daten)}</script>'


def tfs_ausgabe(beginn: str, ende: str, ort: str, **mehr) -> dict:
    return {"startDate": beginn, "endDate": ende, "location": f"{ort}, Pilton",
            "shortLocation": "Pilton", "status": "Active", **mehr}


class TestThatfestivalsite:
    """Ruht, bis der Betreiber zustimmt; gelesen würde dann so."""

    def lesen(self, netz, html: str):
        return LESER["thatfestivalsite"].lesen(netz, f"{TFS}/festival/Glastonbury", html)

    def test_das_datenblatt(self, netz):
        f = self.lesen(netz, seite("thatfestivalsite_1.html.gz"))
        assert f.name == "Mockaroo Bay"
        assert (f.von, f.bis) == (date(2026, 12, 4), date(2026, 12, 6)), "Sydney, nicht UTC"
        assert (f.stadt, f.land, f.ort) == ("Nowhere Bay", "AU", "Placeholder Wharf")
        assert (f.lat, f.lon) == (-33.512345, 151.312345)
        assert f.lineup == (), "für 2026 steht erst das Plakat da"

    @pytest.mark.parametrize("stempel,tag_", [
        ("2026-12-03T13:00:00.000Z", date(2026, 12, 4)),   # Mitternacht in Sydney, Sommerzeit
        ("2027-06-22T14:00:00.000Z", date(2027, 6, 23)),   # … und Winterzeit
        ("2023-06-10T00:00:00.000Z", date(2023, 6, 10)),   # ältere Einträge: Mitternacht UTC
        (None, None), ("bald", None),
    ])
    def test_der_tag_in_sydney(self, stempel, tag_):
        assert tag(stempel) == tag_

    def test_das_line_up_ohne_abgesagte(self):
        blatt = seitendaten(seite("thatfestivalsite_1.html.gz"))
        ausgabe_2025 = blatt["festivalYears"][0]["festivalEvents"][0]
        assert tfs_acts(ausgabe_2025) == ["The Placeholders", "Lorem Ipsum", "Dummy Text."], \
            "ohne Null Pointer, abgesagt"

    def test_ohne_kuenstlerseite_zaehlt_der_name_der_zeile(self):
        ausgabe = {"lineups": [{"status": "Active", "artist": None, "artistName": "Fontaines D.C."},
                               {"status": "Active", "artist": None, "artistName": None}]}
        assert tfs_acts(ausgabe) == ["Fontaines D.C."]

    def test_die_naechste_ausgabe(self, netz):
        jahre = [{"festivalYear": 2025, "festivalEvents": [tfs_ausgabe(
                     "2025-06-24T14:00:00.000Z", "2025-06-28T14:00:00.000Z", "Worthy Farm")]},
                 {"festivalYear": 2027, "festivalEvents": [tfs_ausgabe(
                     "2027-06-22T14:00:00.000Z", "2027-06-26T14:00:00.000Z", "Worthy Farm",
                     capacity=210000, lineups=[{"status": "Active",
                                                "artist": {"artistName": "Pulp"}}])]}]
        f = self.lesen(netz, tfs_seite(festivalYears=jahre))
        assert (f.von, f.bis) == (date(2027, 6, 23), date(2027, 6, 27))
        assert (f.stadt, f.ort, f.land) == ("Pilton", "Worthy Farm", "GB")
        assert (f.kapazitaet, f.besucher, f.lineup) == ("210000", "", ("Pulp",))

    def test_ohne_passende_ausgabe_zaehlt_das_festival(self, netz):
        f = self.lesen(netz, tfs_seite())
        assert (f.von, f.bis, f.stadt, f.ort) == (date(2027, 6, 23), None, "Somerset", "")
        assert (f.lat, f.lon) == (51.159085, -2.5834795)

    def test_abgesagt(self, netz):
        jahre = [{"festivalYear": 2027, "festivalEvents": [tfs_ausgabe(
            "2027-06-22T14:00:00.000Z", "2027-06-26T14:00:00.000Z", "Worthy Farm",
            status="Cancelled")]}]
        assert self.lesen(netz, tfs_seite(festivalYears=jahre)).abgesagt

    def test_wer_nicht_mehr_stattfindet_faellt_weg(self, netz):
        assert self.lesen(netz, tfs_seite(isActive=False)) is None

    def test_eine_seite_ohne_daten(self, netz):
        assert self.lesen(netz, "<html><body>Wartung</body></html>") is None
        assert self.lesen(netz, '<script id="__NEXT_DATA__">{kaputt</script>') is None

    def test_die_sitemap_gleich_unter_www(self):
        sitemap = f"{TFS}/server-sitemap/festivals.xml"
        netz = StillerAbrufer({sitemap: karte(
            ("https://thatfestivalsite.com/festival/Clockenflap", "2026-12-15T20:04:23.022Z"),
            ("https://thatfestivalsite.com/festival/Melt!%20Festival", "2026-12-15T20:04:23.022Z"),
            ("https://thatfestivalsite.com/article/DRIFT", "2026-12-15T20:04:23.022Z"))})
        assert LESER["thatfestivalsite"].adressen(netz, 2026) == [
            f"{TFS}/festival/Clockenflap", f"{TFS}/festival/Melt!%20Festival"]
        assert netz.gefragt == [sitemap]
        assert not netz.staende, "jede Adresse trägt den Augenblick, in dem die Sitemap entstand"

    def test_ruht_und_fragt_hoechstens_alle_vier_wochen(self, netz):
        assert LESER["thatfestivalsite"].ruht
        assert LESER["thatfestivalsite"].takt_tage >= 28
        assert LESER["thatfestivalsite"].wieder_offen(netz, 2026) is None
        assert not netz.gefragt


def startseite(*orte: str) -> str:
    """Eine festivalflyer-Startseite mit je einem Datenblatt je Ort."""
    return "".join(
        '<script type="application/ld+json">{"@type":"Event","name":"Fest",'
        f'"startDate":"2027-8-25","location":[{{"@type":"Place","name":"{ort}"}}]}}'
        "</script>" for ort in orte)


class TestFestivalflyer:
    """Die Quelle ruht: Die Startseite nennt nur noch Festivals ohne Land."""

    START = "https://festivalflyer.com/"

    def test_ohne_land_bleibt_sie_zu(self, netz):
        """So sieht die Startseite seit September 2026 aus."""
        netz.seiten[self.START] = startseite("Queens Hall", "Damyns Hall Aerodrome")
        netz.geholt["festivalflyer.com"] = 1
        assert LESER["festivalflyer"].wieder_offen(netz, 2026) is False

    def test_mit_land_ist_sie_wieder_offen(self, netz):
        netz.seiten[self.START] = startseite(
            "Fernhill Farm, Cheddar Road, BS40 6LD Compton Martin, United Kingdom")
        netz.geholt["festivalflyer.com"] = 1
        assert LESER["festivalflyer"].wieder_offen(netz, 2026) is True

    def test_vergangene_termine_zaehlen_nicht(self, netz):
        netz.seiten[self.START] = startseite("Farm, BS40 6LD Compton, United Kingdom")
        netz.geholt["festivalflyer.com"] = 1
        assert LESER["festivalflyer"].wieder_offen(netz, 2030) is False

    def test_aus_dem_zwischenspeicher_zaehlt_nichts(self, netz):
        netz.seiten[self.START] = startseite("Farm, BS40 6LD Compton, United Kingdom")
        assert LESER["festivalflyer"].wieder_offen(netz, 2026) is None


class TestWannafest:
    def test_land_vor_der_spielstaette(self):
        """„Austria Festivalterrein Salzburgring": erst das Land, dann der Platz."""
        assert land_und_ort("Austria Festivalterrein Salzburgring") == \
            ("AT", "Festivalterrein Salzburgring")

    def test_mehrwortige_laender(self):
        assert land_und_ort("United Kingdom Somewhere")[0] == "GB"

    def test_clubabend_ohne_festivalwort_faellt_durch(self, netz):
        html = ("<html><head><title>Bootshaus DJ Contest - WannaFest</title></head>"
                "<body>Date August 19, 2026 Location Köln, Germany Bootshaus "
                "Place Type Indoor</body></html>")
        assert LESER["wannafest"].lesen(netz, "https://wannafest.com/festivals/x",
                                        html) is None

    def test_draussen_genuegt_auch_ohne_festivalwort(self, netz):
        html = ("<html><head><title>Bootshaus Sommer - WannaFest</title></head>"
                "<body>Date August 19, 2026 Location Köln, Germany Bootshaus "
                "Place Type Outdoor</body></html>")
        f = LESER["wannafest"].lesen(netz, "https://wannafest.com/festivals/x", html)
        assert f is not None and f.stadt == "Köln"

    @staticmethod
    def name_aus(titel: str, netz) -> str:
        html = (f"<html><head><title>{titel}</title></head>"
                "<body>Date June 27, 2026 to June 28, 2026 Location Wommelgem, Belgium "
                "Fort Wommelgem Place Type Outdoor</body></html>")
        f = LESER["wannafest"].lesen(netz, "https://wannafest.com/festivals/x", html)
        return f.name if f else ""

    @pytest.mark.parametrize("titel, name", [
        # So im Dezember 2026, und der Name gleicht dem im Datenblatt der Seite
        ("Fort Fiesta Festival – 27–28 Jun 2026, Wommelgem | WannaFest",
         "Fort Fiesta Festival"),
        ("Sunny Side Up Festival – 31 Jul 2027, Den Hoorn | WannaFest",
         "Sunny Side Up Festival"),
        ("050 LIVE – 10 Oct 2026, Groningen | WannaFest", "050 LIVE"),
        ("10 Jaar Het Syndicaat – 21 Nov 2026, Amsterdam | WannaFest",
         "10 Jaar Het Syndicaat"),
        # Über den Jahreswechsel, ohne Ort, mit Gedankenstrich im Namen
        ("Silvester Open Air – 31 Dec 2026–1 Jan 2027, Köln | WannaFest",
         "Silvester Open Air"),
        ("Fort Fiesta Festival – 27 Jun 2026 | WannaFest", "Fort Fiesta Festival"),
        ("Awakenings – Easter Special – 5 Apr 2026, Amsterdam | WannaFest",
         "Awakenings – Easter Special"),
        # Wie bis Oktober 2026
        ("Veerplas Festival - 2026 - WannaFest", "Veerplas Festival"),
        ("Fort Fiesta Festival - WannaFest", "Fort Fiesta Festival"),
    ])
    def test_termin_und_ort_im_titel_gehoeren_nicht_zum_namen(self, netz, titel, name):
        assert self.name_aus(titel, netz) == name

    @staticmethod
    def lesen(netz, tage: str, unten: str = "", **blatt):
        daten = json.dumps({"@graph": [{"@type": "Festival", **blatt}]})
        return LESER["wannafest"].lesen(netz, "https://wannafest.com/festivals/x", (
            f"<html><head><title>X Festival - WannaFest</title></head><body>"
            f'<script type="application/ld+json">{daten}</script>Date {tage} '
            f"Location Göttingen, Germany Kiessee Place Type Outdoor {unten}</body></html>"))

    @pytest.mark.parametrize("tage, ende, bis", [
        # Von 16 Uhr bis kurz vor eins: ein Tag, nicht zwei
        ("June 27, 2026 to June 28, 2026", "2026-06-28T00:59:00+02:00", (2026, 6, 27)),
        ("June 26, 2026 to June 29, 2026", "2026-06-29T05:59:00+02:00", (2026, 6, 28)),
        ("June 27, 2026 to June 28, 2026", "2026-06-28T23:00:00+02:00", (2026, 6, 28)),
        ("June 27, 2026", "2026-06-27T02:00:00+02:00", (2026, 6, 27)),
        ("June 27, 2026 to June 28, 2026", "2026-06-28", (2026, 6, 28)),
    ])
    def test_die_nacht_gehoert_zum_tag_davor(self, netz, tage, ende, bis):
        """Bis Dezember 2026 dauerten 724 von 1.138 Festivals einen Tag zu lang."""
        f = self.lesen(netz, tage, endDate=ende)
        assert (f.bis or f.von) == date(*bis)

    @pytest.mark.parametrize("weitere, von, bis", [
        # Wacken 2026: Die Seite zeigt den letzten Tag, die ersten drei stehen darunter
        ("July 29, 2026 · 17:30 Wacken View July 30, 2026 · 16:30 Wacken View "
         "July 31, 2026 · 14:00 Wacken View", (2026, 7, 29), (2026, 8, 1)),
        # Manche zeigt den ersten
        ("August 2, 2026 · 12:00 Den Haag View August 3, 2026 · 12:00 Den Haag View",
         (2026, 8, 1), (2026, 8, 3)),
        # Ein Tag fehlt in der Aufzählung, und die Reihenfolge ist egal
        ("July 31, 2026 · 12:00 Clisson View July 29, 2026 · 12:00 Clisson View",
         (2026, 7, 29), (2026, 8, 1)),
        # Vier Wochen früher ist ein anderes Fest, vier Tage früher auch
        ("July 4, 2026 · 12:00 Hamme View", (2026, 8, 1), (2026, 8, 1)),
        ("July 28, 2026 · 12:00 Hamme View", (2026, 8, 1), (2026, 8, 1)),
    ])
    def test_die_uebrigen_tage_stehen_weiter_unten(self, netz, weitere, von, bis):
        """Bis Dezember 2026 war Wacken bei wannafest eintägig."""
        f = self.lesen(netz, "August 1, 2026 · 13:00 to August 2, 2026 · 03:59",
                       endDate="2026-08-02T03:59:59+02:00",
                       unten=f"Other days in this event {weitere} Line-up")
        assert (f.von, f.bis or f.von) == (date(*von), date(*bis))

    def test_das_lineup_steht_im_datenblatt(self, netz):
        """Bis Dezember 2026 las es niemand, bei 730 Festivals."""
        f = self.lesen(netz, "June 27, 2026", performer=[
            {"@type": "Person", "name": "Amelie Lens"}, {"@type": "Person", "name": "tba"},
            {"@type": "Person", "name": "¥ØU$UK€ ¥UK1MAT$U"}])
        assert f.lineup == ("Amelie Lens", "¥ØU$UK€ ¥UK1MAT$U")
        assert self.lesen(netz, "June 27, 2026").lineup == ()

    def test_abgesagt(self, netz):
        tage = "June 27, 2026"
        assert self.lesen(netz, tage, eventStatus="https://schema.org/EventCancelled").abgesagt
        assert not self.lesen(netz, tage, eventStatus="https://schema.org/EventScheduled").abgesagt


def hopper_seite(tickets: str = "", kasten: str = "", *,
                 tage: str = "18.06.2027 (Fr) - 20.06.2027 (So)", kopf: str = "",
                 region: str = "Baden-Württemberg , 🇩🇪 Deutschland",
                 blatt: dict | None = None) -> str:
    """Eine Festivalseite von festivalhopper, im Aufbau vom Dezember 2026:
    erst die Feldliste, dann bei manchen Festivals ein Ticketkasten. `kopf` ist
    die Datumszeile unter dem Titel, `blatt` das Datenblatt der Seite."""
    felder_ = (("Region", region),
               ("Festivalort", "78579 Neuhausen ob Eck, Flugplatz"),
               ("Besucher", "50000 Besucher erwartet"), ("Tickets", tickets))
    daten = f'<script type="application/ld+json">{json.dumps(blatt)}</script>' if blatt else ""
    return (f"<html><body><h1>Southside Festival 2027</h1>{daten}"
            f'<p><strong class="date">{kopf}</strong></p><p>{tage}</p><dl>'
            + "".join(f'<dt title="{t}"><span class="desktop-text">{t}: </span>'
                      f'<span class="mobile-emoji">🎟️ </span></dt><dd>{w}</dd>'
                      for t, w in felder_)
            + f"</dl>{kasten}<h2>Infos zum <b>Southside Festival 2027</b></h2>"
            "</body></html>")


class TestFestivalhopper:
    URL = "https://www.festivalhopper.de/festival/southside-festival-2027"

    def preis(self, netz, tickets: str, kasten: str = "") -> str:
        return LESER["festivalhopper"].lesen(netz, self.URL, hopper_seite(tickets, kasten)).preis

    def test_ticketkasten_gehoert_nicht_zum_preis(self, netz):
        """Im Fließtext gelesen hieß der Preis bei 28 von 762 Festivals etwa
        „Festivalticket ca. 239€+VVK Southside Festival Tickets bestellen"."""
        kasten = ('<div class="block bggelb"><a href="/click/ticket/20114" '
                  'class="ticketlink">Southside Festival Tickets bestellen</a></div>')
        assert self.preis(netz, "Festivalticket ca. 239&euro;+VVK", kasten) == \
            "Festivalticket ca. 239€+VVK"

    def test_konzerte_bei_adticket_sind_kein_festivalpreis(self, netz):
        kasten = ('<div class="block bggelb"><strong>"STIMMEN 2027" Tickets bei '
                  "ADticket</strong><ul><li><b>04.07.2027</b> Jan Delay &amp; Disko No. 1 "
                  '&gt; <a href="/click/adticket/2630788">Ticket 74.00&euro;</a></li></ul></div>')
        assert self.preis(netz, "noch kein Preis bekannt", kasten) == ""

    def test_freier_eintritt_ist_ein_preis(self, netz):
        """Bis Dezember 2026 fiel er weg, weil der Leser eine Ziffer verlangte."""
        assert self.preis(netz, "das Festival ist kostenlos !") == "Kostenlos"

    def lesen(self, netz, **mehr):
        return LESER["festivalhopper"].lesen(netz, self.URL, hopper_seite(**mehr))

    @pytest.mark.parametrize("satz, dahinter, namen", [
        # Groß die Zugpferde, dann mit Kommas die übrigen. Verlinkt ist nur, wer
        # eine Karte hat
        ("sind <b>5 Bands</b> bestätigt",
         "<br/> <strong>{Atreyu}</strong><strong>{Tyler, The Creator}</strong><br/> <br/> "
         "{Edguy}, Adovany, Bill Dítě<br/> weitere Bands in Vorbereitung... <br/><br/>"
         'Fehlen Bands? Dann <a href="/x">Bands melden</a>!',
         ("Atreyu", "Tyler, The Creator", "Edguy", "Adovany", "Bill Dítě")),
        ("ist <b>eine Band</b> bestätigt",
         "<br/> {Wizo} <br/>weitere Bands in Vorbereitung...", ("Wizo",)),
        # Was keine Band ist, zählt mit und fällt danach heraus
        ("sind <b>3 Bands</b> bestätigt", "<br/> Adovany, uvm., {Edguy} <br/> weitere Bands",
         ("Adovany", "Edguy")),
        # Der Satz fehlt: Es bleiben die Karten, nicht das Menü
        ("treten auf", "<br/> {Atreyu}, Adovany", ("Atreyu",)),
    ])
    def test_auch_bands_ohne_eigene_karte(self, netz, satz, dahinter, namen):
        """Bis Dezember 2026 fehlten 6.129 von 15.079 bestätigten Auftritten."""
        karten = re.sub(r"\{(.*?)\}", r'<a href="/bands/karten/x.php">\1</a>', dahinter)
        f = self.lesen(netz, kasten='<ul><li><a href="/bands/a-z/">Bands A-Z</a></li></ul>'
                                    f"<p>Für das <b>Southside 2027</b> {satz}:{karten}</p>")
        assert f.lineup == namen

    def test_die_bands_eines_anderen_festivals_zaehlen_nicht(self, netz):
        """Unten auf der Seite von Full Force 2026 steht eine Meldung über Summer
        Breeze: „50 Bands bestätigt. Die Vorfreude steigt …"."""
        f = self.lesen(netz, kasten='<ul><li><a href="/bands/karten/x.php">Atreyu</a></li></ul>'
                                    "<p>Schon 50 Bands bestätigt. Dabei: Edguy, Adovany</p>")
        assert f.lineup == ("Atreyu",)

    def test_oesterreich_beginnt_mit_einem_umlaut(self, netz):
        """Das Muster, das Bildzeichen überspringen sollte, fraß auch das Ö. Aus
        „sterreich" wurde kein Land, und Nova Rock, Donauinselfest und 36
        weitere Festivals fielen in jedem Lauf weg."""
        f = self.lesen(netz, region="🇦🇹 Österreich")
        assert (f.name, f.land, f.stadt) == ("Southside Festival", "AT", "Neuhausen ob Eck, Flugplatz")

    def test_ein_unbekanntes_land_kostet_nicht_das_festival(self, netz):
        f = self.lesen(netz, region="Bayern")
        assert (f.land, f.von) == ("", date(2027, 6, 18))

    def test_die_besucherzahl_hinter_dem_bildzeichen(self, netz):
        assert self.lesen(netz).besucher == "50000"

    def test_eintaegig(self, netz):
        """125 von 762 Festivals standen ohne Grund ohne Termin da."""
        f = self.lesen(netz, tage="31.07.2027 (Sa)")
        assert (f.von, f.bis or f.von, f.hinweis) == (date(2027, 7, 31), date(2027, 7, 31), "")

    def test_ohne_termin_im_text_hilft_das_datenblatt(self, netz):
        f = self.lesen(netz, tage="im Sommer", blatt={
            "@type": "Festival", "startDate": "2027-06-18", "endDate": "2027-06-20"})
        assert (f.von, f.bis) == (date(2027, 6, 18), date(2027, 6, 20))

    def test_ohne_termin_steht_das_dabei(self, netz):
        f = self.lesen(netz, tage="im Sommer")
        assert (f.von, f.bis, f.jahr) == (None, None, "2027")
        assert f.hinweis == "Termin noch nicht veröffentlicht"

    @pytest.mark.parametrize("mehr", [
        {"kopf": "<del>18. Juni 2027</del> - Termin wurde abgesagt!"},
        {"blatt": {"@type": "Festival", "eventStatus": "https://schema.org/EventCancelled"}}])
    def test_abgesagt(self, netz, mehr):
        assert self.lesen(netz, **mehr).abgesagt

    def test_eine_absage_im_fliesstext_gilt_nicht(self, netz):
        """Dort geht es um frühere Jahre."""
        assert not self.lesen(netz, kasten="<p>2020 wurde das Festival abgesagt.</p>",
                              kopf="18. Juni 2027 - noch 173 Tage...").abgesagt

    def test_ein_wartungshinweis_ist_kein_festival(self, netz):
        assert LESER["festivalhopper"].lesen(
            netz, self.URL, "<html><body><h1>Wartungsarbeiten</h1></body></html>") is None


FU = "https://www.festivalsunited.com/festivals"


def united_seite(*zeilen: str, titel: str = "Pinot And Rock 2027", kommentare: str = "",
                 blatt: str = "", bahn: bool = True) -> str:
    """Eine Festivalseite von festivalsunited, auf das gekürzt, was hier zählt:
    Zeilen im Fließtext, die Werbung der Bahn bei der Anreise, die Kommentare."""
    werbung = ("<p>Bei unserem Partner <a>Deutsche Bahn</a> gibt's günstige Tickets - z.B. für "
               "eine einfache Fahrt im Super Sparpreis Young für alle unter 27 schon ab 12,90 "
               "Euro.</p>") if bahn else ""
    return (f"<html><head>{blatt}</head><body><h1>{titel}</h1>"
            + "".join(f"<p>{z}</p>" for z in zeilen)
            + f'{werbung}<a>Hinweis zu unseren Daten</a><section id="community">{kommentare}'
              "</section></body></html>")


def united_blatt(von: str, bis: str) -> str:
    return ('<script type="application/ld+json"> {"@type":"Festival", '
            f'"startDate":"{von}", "endDate":"{bis}"}}</script>')


class TestFestivalsunited:
    def lesen(self, netz, *zeilen: str, **mehr):
        return LESER["festivalsunited"].lesen(netz, f"{FU}/pinot-and-rock",
                                              united_seite(*zeilen, **mehr))

    def test_die_werbung_der_bahn_ist_kein_eintrittspreis(self, netz):
        """94 Festivals ohne eigenen Preis kosteten so „ab 12,90 Eur"."""
        assert self.lesen(netz).preis == ""

    @pytest.mark.parametrize("zeile, preis", [
        ("ab EUR 18,02", "ab EUR 18,02"),
        ("Festival-Tickets ab EUR 20,00", "ab EUR 20,00"),
        ("Tickets ab 85,00 EUR", "ab 85,00 EUR"),
        # Vom letzten Jahr, für dieses steht noch keiner fest
        ("Bei der letzten Ausgabe kosteten die Festival-Tickets ab EUR 77,50.", ""),
    ])
    def test_der_eintrittspreis(self, netz, zeile, preis):
        assert self.lesen(netz, zeile).preis == preis

    def test_ein_kommentar_ist_kein_termin(self, netz):
        """„28.02.2026 01:06 Uhr" ist der Zeitpunkt, zu dem jemand schrieb. Ab
        Januar hätte jeder Kommentar von 2027 einen Termin erfunden."""
        f = self.lesen(netz, kommentare="<p>festivalfan hat kommentiert 12.01.2027 18:06</p>")
        assert (f.von, f.hinweis) == (None, "Termin noch nicht veröffentlicht")

    @pytest.mark.parametrize("zeile, von, bis", [
        ("17.07 - 19.07.2027", (2027, 7, 17), (2027, 7, 19)),
        ("17.07. - 19.07.2027", (2027, 7, 17), (2027, 7, 19)),
        ("17.07.2027 - 19.07.2027", (2027, 7, 17), (2027, 7, 19)),
        ("17.07.2027", (2027, 7, 17), (2027, 7, 17)),
    ])
    def test_der_termin_im_text(self, netz, zeile, von, bis):
        """Die kurze Form las sich bis Dezember 2026 als ein einziger Tag, der
        letzte."""
        f = self.lesen(netz, zeile)
        assert (f.von, f.bis) == (date(*von), date(*bis))

    def test_das_datenblatt_geht_vor(self, netz):
        f = self.lesen(netz, "18.07.2027", blatt=united_blatt("2027-07-16", "2027-07-18"))
        assert (f.von, f.bis) == (date(2027, 7, 16), date(2027, 7, 18))

    def test_ein_datenblatt_der_letzten_ausgabe_zaehlt_nicht(self, netz):
        """Steht 2027 noch nicht fest, nennt es den Termin von 2026."""
        f = self.lesen(netz, "01.07.2026", blatt=united_blatt("2026-07-01", "2026-07-03"))
        assert (f.von, f.jahr) == (None, "2027")
        assert f.hinweis == "Termin offen; letzte gefundene Ausgabe 01.07.2026"

    def test_ein_wartungshinweis_ist_kein_festival(self, netz):
        assert LESER["festivalsunited"].lesen(
            netz, f"{FU}/x", "<html><body><h1>Wartungsarbeiten</h1></body></html>") is None


FP = "https://www.festivalplaner.de/festivals"


def fp_seite(datenblatt: str, kaesten: str = "") -> str:
    """Eine Festivalseite von festivalplaner.de, im Aufbau vom Dezember 2026."""
    return ('<html><body><main><script type="application/ld+json">'
            f'{{"@context":"https://schema.org","@type":"MusicEvent",{datenblatt}}}'
            f'</script><div class="facts-location-row">{kaesten}</div></main></body></html>')


def fp_website(eintrag: str) -> str:
    """Der Kasten „Location" mit nichts als der offiziellen Seite."""
    return (f'<div class="location-box"><dl><dt>Website</dt><dd>{eintrag}</dd></dl></div>')


#: Ein Datenblatt mit Termin und Ort, wie das der Seite enzland-festival
FP_ENZLAND = ('"name":"Enzland Festival 2027","startDate":"2027-06-25",'
              '"endDate":"2027-06-26","location":{"@type":"Place","name":"Mühlacker",'
              '"address":{"addressLocality":"Mühlacker","addressCountry":"Deutschland"}}')


class TestFestivalplaner:
    def lesen(self, netz, html: str, pfad: str = "enzland-festival"):
        return LESER["festivalplaner"].lesen(netz, f"{FP}/{pfad}", html)

    def test_datenblatt_und_kaesten(self, netz):
        f = self.lesen(netz, seite("festivalplaner_1.html.gz"), "hurricane")
        assert f.name == "Hurricane"
        assert (f.von, f.bis) == (date(2027, 6, 18), date(2027, 6, 20))
        assert (f.stadt, f.land) == ("Scheeßel", "DE")
        assert (f.preis, f.kapazitaet) == ("199 Euro", "78001")
        assert f.webseite == "https://www.hurricane.de"
        assert f.lineup[:2] == ("Muse", "Phoebe Bridgers") and len(f.lineup) > 40

    def test_ausland_mit_ungefaehrem_preis(self, netz):
        f = self.lesen(netz, seite("festivalplaner_2.html.gz"), "roskilde")
        assert (f.name, f.stadt, f.land) == ("Roskilde", "Roskilde", "DK")
        assert (f.preis, f.kapazitaet) == ("ca. 348 Euro", "100000")

    def test_jedes_jahr_faellt_aus_dem_namen(self, netz):
        """So steht es im Datenblatt der Seite lowlands-2016."""
        f = self.lesen(netz, fp_seite(
            '"name":"Lowlands 2016 2016","startDate":"2016-08-19","location":'
            '{"address":{"addressLocality":"Biddinghuisen","addressCountry":"Niederlande"}}'),
            "lowlands-2016")
        assert (f.name, f.land) == ("Lowlands", "NL")

    def test_ein_leeres_geruest_ist_kein_festival(self, netz):
        """hurricane-2 trägt nur Name und Land: ein Doppel aus dem Massenimport,
        das sonst als zweites, termin- und ortloses Hurricane dastünde."""
        html = fp_seite('"name":"Hurricane","location":{"address":'
                        '{"addressCountry":"Deutschland"}}')
        assert self.lesen(netz, html, "hurricane-2") is None

    def test_doppeltes_schema_in_der_webseite(self, netz):
        f = self.lesen(netz, fp_seite(FP_ENZLAND, fp_website(
            '<a href="https://https://www.enzland.de/">https://www.enzland.de</a>')))
        assert f.webseite == "https://www.enzland.de/"

    def test_adresse_ohne_schema(self, netz):
        f = self.lesen(netz, fp_seite(FP_ENZLAND, fp_website("www.enzland.de")))
        assert f.webseite == "https://www.enzland.de"

    def test_ohne_kaesten_genuegt_das_datenblatt(self, netz):
        f = self.lesen(netz, fp_seite(FP_ENZLAND))
        assert (f.name, f.von, f.stadt, f.land) == \
            ("Enzland Festival", date(2027, 6, 25), "Mühlacker", "DE")
        assert not (f.preis or f.webseite or f.lineup)

    def test_abgesagt(self, netz):
        f = self.lesen(netz, fp_seite(
            FP_ENZLAND + ',"eventStatus":"https://schema.org/EventCancelled"'))
        assert f.abgesagt


FF_SEITE = "https://www.festivalfinder.eu/find-festival-organisations/mooi-weer-spelen"


def ff_seite(termin: str, *orte: str) -> str:
    """Eine Festivalseite von festivalfinder.eu, im Aufbau vom Oktober 2026:
    oben der nächste Termin mit jedem Spielort, unten frühere Ausgaben."""
    spielorte = "".join('<i class="text--green icon icon--location-on"></i>'
                        f'<span class="u-mr-xsm">{o}</span>' for o in orte)
    return ("<html><head><title>Mooi Weer Spelen - European Festivals Association"
            '</title></head><body><div class="spacer"><h1>Mooi Weer Spelen</h1></div>'
            '<div class="spacer spacer--xsm text--heavy"><div class="spacer">'
            f'<i class="text--green icon icon--calendar"></i> {termin} </div>{spielorte}'
            '</div><a href="https://mooiweerspelen.nl" class="btn btn--ext">Visit website</a>'
            '<ul><li><a class="link link--ext" href="https://www.festivalfinder.eu/festivals/x">'
            "Mooi Weer Spelen [18 Jun 2021 - 20 Jun 2021]</a></li></ul></body></html>")


class TestFestivalfinderEu:
    @staticmethod
    def lesen(netz, html: str):
        return LESER["festivalfinder"].lesen(netz, FF_SEITE, html)

    def test_eintaegig(self, netz):
        """Bis Dezember 2026 fiel jedes eintägige Festival durch, 67 von 2.103."""
        f = self.lesen(netz, ff_seite("05 Sep 2027", "Delft, Netherlands"))
        assert (f.von, f.bis, f.stadt, f.land) == \
            (date(2027, 9, 5), date(2027, 9, 5), "Delft", "NL")

    def test_september_mit_vier_buchstaben(self, netz):
        """So steht er seit Dezember 2026 da; im Oktober hieß es noch „Sep"."""
        f = self.lesen(netz, ff_seite("05 Sept 2027", "Delft, Netherlands"))
        assert (f.von, f.bis) == (date(2027, 9, 5), date(2027, 9, 5))
        f = self.lesen(netz, ff_seite("28 Sept 2026 - 02 Oct 2026", "Delft, Netherlands"))
        assert (f.von, f.bis) == (date(2026, 9, 28), date(2026, 10, 2))

    def test_fruehere_ausgaben_zaehlen_nicht(self, netz):
        f = self.lesen(netz, ff_seite("07 Oct 2026 - 11 Oct 2026", "Thessaloniki, Greece"))
        assert (f.von, f.bis, f.stadt, f.land) == \
            (date(2026, 10, 7), date(2026, 10, 11), "Thessaloniki", "GR")

    def test_bei_mehreren_spielorten_zaehlt_der_erste(self, netz):
        """Daran scheiterten 412 mehrtägige Festivals."""
        f = self.lesen(netz, ff_seite("04 Nov 2026 - 28 Nov 2026", "Barcelona, Spain",
                                      "Barcelona, Spain", "Brussels, Belgium"))
        assert (f.stadt, f.land) == ("Barcelona", "ES")

    def test_region_zwischen_stadt_und_land(self, netz):
        f = self.lesen(netz, ff_seite("10 Jul 2026 - 12 Jul 2026",
                                      "Holt, Norfolk, United Kingdom"))
        assert (f.stadt, f.land) == ("Holt", "GB")

    def test_ohne_spielort_kein_fund(self, netz):
        assert self.lesen(netz, ff_seite("05 Sep 2027")) is None


class TestFestivaltickerBands:
    def test_komma_trennt(self):
        assert ft_bands("Powerwolf, Amon Amarth") == ["Powerwolf", "Amon Amarth"]

    def test_klammer_hinter_jedem_namen_trennt_auch(self):
        assert ft_bands("Powerwolf (Metal) Amon Amarth (Death)") == \
            ["Powerwolf", "Amon Amarth"]

    def test_ablaufplan_mit_uhrzeiten(self):
        assert ft_bands("17:30 Powerwolf 19:45 Amon Amarth") == \
            ["Powerwolf", "Amon Amarth"]

    def test_ohne_trenner_wird_nicht_geraten(self):
        """Eine Aufteilung nach Leerzeichen machte aus „Nebula Allstars" die
        Band „Nebula" — lieber kein Lineup als ein erfundenes."""
        assert ft_bands("Deep Purple Manfred Mann's Earth Band") == []

    def test_ein_kurzer_block_gilt_als_ein_act(self):
        assert ft_bands("Nebula Allstars") == ["Nebula Allstars"]

    def test_der_rest_hinter_der_liste_faellt_weg(self):
        assert ft_bands("Powerwolf, Amon Amarth Kommentare zu: irgendwas") == \
            ["Powerwolf", "Amon Amarth"]


def karte(*eintraege: tuple[str, str]) -> str:
    """Eine Sitemap: (Adresse, lastmod) je Eintrag; leeres lastmod fehlt."""
    return ("<urlset>" + "".join(
        f"<url><loc>{a}</loc>" + (f"<lastmod>{s}</lastmod>" if s else "") + "</url>"
        for a, s in eintraege) + "</urlset>")


def verzeichnis_(*karten_: tuple[str, str]) -> str:
    return ("<sitemapindex>" + "".join(
        f"<sitemap><loc>{a}</loc><lastmod>{s}</lastmod></sitemap>" for a, s in karten_)
        + "</sitemapindex>")


FF_LISTE = ("https://www.festivalfinder.eu/find-festival-organisations"
            "?query&country&daterange&artDisciplines%5B0%5D=music")


def trefferkarte(pfad: str, name: str, ort: str, termin: str = "") -> str:
    """Ein Eintrag der Trefferliste von festivalfinder.eu, wie im Dezember 2026."""
    naechste = (f'<div class="spacer spacer--xxs"><span class="text--italic">'
                f"\n  Next edition: {termin}\n</span></div>") if termin else ""
    return (f'<div class="grid__item">\n<a href="/find-festival-organisations/{pfad}"\n'
            f'   class="card card--link">\n<div class="card__img"><img src="/files/x.jpg" '
            f'alt="x.jpg"><div class="copywrite">&copy; Jemand</div></div>\n'
            f'<div class="card__main card__block"><h3 class="card__title">{name}</h3>'
            f'<div class="card__meta spacer"><div class="card__body"><span><strong>\n'
            f"  {ort}\n</strong></span></div>{naechste}</div></div>\n</a>\n</div>")


def ff_liste(seite: int) -> str:
    """Seite `seite` der Trefferliste; die erste trägt keine Nummer im Pfad."""
    return FF_LISTE if seite == 1 else FF_LISTE.replace(
        "organisations?", f"organisations/p{seite}?")


def ff_treffer(*pfade: str) -> str:
    return ("<html><body>" + "".join(trefferkarte(p, p.upper(), "Ghent, Belgium")
                                     for p in pfade) + "</body></html>")


class TestFestivalfinderBlaettern:
    """Die Trefferliste von festivalfinder.eu hat rund 200 Seiten; hinter der
    letzten zeigt sie wieder die letzte. Bis Dezember 2026 endete das Blättern
    an der ersten Seite, die nicht kam."""

    FF = "https://www.festivalfinder.eu/find-festival-organisations"

    def test_bis_nichts_neues_mehr_kommt(self):
        netz = StillerAbrufer({ff_liste(1): ff_treffer("a", "b"),
                               ff_liste(2): ff_treffer("c"), ff_liste(3): ff_treffer("c")})
        assert sorted(LESER["festivalfinder"].adressen(netz, 2026)) == [
            f"{self.FF}/a", f"{self.FF}/b", f"{self.FF}/c"]
        assert netz.gefragt == [ff_liste(1), ff_liste(2), ff_liste(3)]
        assert netz.meldungen == []

    def test_eine_fehlende_seite_kostet_nur_ihre_eintraege(self):
        """Ihre Festivals bleiben mit dem Stand des letzten Laufs im Bestand."""
        netz = StillerAbrufer({ff_liste(1): ff_treffer("a"),
                               ff_liste(3): ff_treffer("c"), ff_liste(4): ff_treffer("c")})
        assert sorted(LESER["festivalfinder"].adressen(netz, 2026)) == [
            f"{self.FF}/a", f"{self.FF}/c"]
        assert netz.meldungen == [f"Trefferliste nicht ladbar: {ff_liste(2)}"]

    def test_eine_fehlerseite_ist_nicht_das_ende_der_liste(self):
        """Sie kommt mit „200 OK" und nennt kein Festival. Bis Dezember 2026
        endete das Blättern dort, ohne Meldung: 32 statt 2.103 Adressen."""
        netz = StillerAbrufer({ff_liste(1): ff_treffer("a"),
                               ff_liste(2): "<html><h1>We could not find it</h1></html>",
                               ff_liste(3): ff_treffer("c"), ff_liste(4): ff_treffer("c")})
        assert sorted(LESER["festivalfinder"].adressen(netz, 2026)) == [
            f"{self.FF}/a", f"{self.FF}/c"]
        assert netz.meldungen == [f"Trefferliste nicht ladbar: {ff_liste(2)}"]

    def test_nach_drei_fehlenden_seiten_in_folge_ist_schluss(self):
        netz = StillerAbrufer({ff_liste(1): ff_treffer("a"), ff_liste(5): ff_treffer("e")})
        assert LESER["festivalfinder"].adressen(netz, 2026) == [f"{self.FF}/a"]
        assert netz.gefragt == [ff_liste(s) for s in range(1, 5)]
        assert len(netz.meldungen) == 3

    def test_eine_seite_die_es_nicht_gibt_ist_das_ende(self):
        netz = StillerAbrufer({ff_liste(1): ff_treffer("a")})
        netz.verschwunden.add(ff_liste(2))
        assert LESER["festivalfinder"].adressen(netz, 2026) == [f"{self.FF}/a"]
        assert netz.gefragt == [ff_liste(1), ff_liste(2)]
        assert netz.meldungen == []


class TestStandDerQuellen:
    """Wo eine Quelle den Stand ihrer Seiten verrät, reicht sie ihn an den
    Abrufer weiter; gleicht er dem beim letzten Abruf, wird die Seite nicht
    neu geholt (tests/netz/test_unveraendert.py)."""

    def test_festivalhopper(self):
        fh = "https://www.festivalhopper.de"
        netz = StillerAbrufer({f"{fh}/sitemap-festivals.xml": karte(
            (f"{fh}/festival/summer-breeze-2027", "2026-11-02"),
            (f"{fh}/festival/vergangen-2019", "2019-05-16"))})
        assert LESER["festivalhopper"].adressen(netz, 2026) == [
            f"{fh}/festival/summer-breeze-2027"]
        assert netz.staende[f"{fh}/festival/summer-breeze-2027"] == "2026-11-02"

    def test_wannafest_unter_dem_namen_statt_der_serveradresse(self):
        netz = StillerAbrufer({"https://wannafest.com/sitemaps/festivals-1.xml": karte(
            ("http://203.0.113.7/festivals/awakenings", "2026-10-24T06:01:20+02:00"))})
        assert LESER["wannafest"].adressen(netz, 2026) == [
            "https://wannafest.com/festivals/awakenings"]
        assert netz.staende == {
            "https://wannafest.com/festivals/awakenings": "2026-10-24T06:01:20+02:00"}

    def test_festivalabroad(self):
        fb = "https://www.festivalabroad.com"
        netz = StillerAbrufer({
            f"{fb}/sitemap.xml": verzeichnis_((f"{fb}/sitemap-festivals.xml", "")),
            f"{fb}/sitemap-festivals.xml": karte(
                (f"{fb}/festivals/kiesgrube-open-air", "2026-08-28"))})
        assert LESER["festivalabroad"].adressen(netz, 2026) == [
            f"{fb}/festivals/kiesgrube-open-air"]
        assert netz.staende == {f"{fb}/festivals/kiesgrube-open-air": "2026-08-28"}

    def test_festivalfinder_nimmt_den_eintrag_der_trefferliste(self):
        ff = "https://www.festivalfinder.eu/find-festival-organisations"
        netz = StillerAbrufer({FF_LISTE: (
            "<html><body>2 festivals found."
            + trefferkarte("thessaloniki-fringe-festival-thessfringe-3",
                           "Thessaloniki Fringe Festival (ThessFringe)",
                           "Thessaloniki, Greece", "07 Oct 2026 - 11 Oct 2026")
            + trefferkarte("amok", "AMOK", "Bruges, Belgium")
            + "</body></html>")})
        assert sorted(LESER["festivalfinder"].adressen(netz, 2026)) == [
            f"{ff}/amok", f"{ff}/thessaloniki-fringe-festival-thessfringe-3"]
        stand = netz.staende[f"{ff}/thessaloniki-fringe-festival-thessfringe-3"]
        assert "Thessaloniki, Greece" in stand
        assert "Next edition: 07 Oct 2026 - 11 Oct 2026" in stand
        assert "Next edition" not in netz.staende[f"{ff}/amok"]

    def test_festivalfinder_ein_neuer_termin_ist_ein_neuer_stand(self):
        alt = trefferkarte("amok", "AMOK", "Bruges, Belgium")
        neu = trefferkarte("amok", "AMOK", "Bruges, Belgium", "03 Oct 2027 - 11 Oct 2027")
        staende = []
        for liste in (alt, neu):
            netz = StillerAbrufer({FF_LISTE: f"<html><body>{liste}</body></html>"})
            LESER["festivalfinder"].adressen(netz, 2026)
            staende.append(netz.staende[
                "https://www.festivalfinder.eu/find-festival-organisations/amok"])
        assert staende[0] != staende[1]

    def test_festivalplaner_unter_www_und_ohne_altlasten(self):
        """Die Sitemap nennt die Seiten ohne „www." — jede Anfrage dorthin
        würde umgeleitet. Vergangene Ausgaben mit eigener Seite und
        Testeinträge werden gar nicht erst geholt."""
        alt = "https://festivalplaner.de"
        netz = StillerAbrufer({"https://www.festivalplaner.de/sitemap.xml": karte(
            (f"{alt}/festivals/hurricane", "2026-10-29T11:27:45.380Z"),
            (f"{alt}/festivals/primavera-sound-2027", "2026-10-05T09:12:00.000Z"),
            (f"{alt}/festivals/lowlands-2016", "2026-05-28T12:29:14.430Z"),
            (f"{alt}/festivals/test-festival-002", "2026-05-28T12:29:14.430Z"),
            (f"{alt}/news/hurricane-2027", "2026-12-01T08:00:00.000Z"))})
        assert LESER["festivalplaner"].adressen(netz, 2026) == [
            f"{FP}/hurricane", f"{FP}/primavera-sound-2027"]
        assert netz.staende == {f"{FP}/hurricane": "2026-10-29T11:27:45.380Z",
                                f"{FP}/primavera-sound-2027": "2026-10-05T09:12:00.000Z"}
        assert netz.gefragt == ["https://www.festivalplaner.de/sitemap.xml"]

    def test_technoairlines_nur_die_festivalkarten(self):
        ta = "https://www.technoairlines.com"
        karte1 = f"{ta}/festival-sitemap1.xml"
        netz = StillerAbrufer({
            f"{ta}/sitemap_index.xml": verzeichnis_(
                (f"{ta}/post-sitemap1.xml", "2026-12-15T11:59:43+00:00"),
                (karte1, "2026-12-15T09:27:53+00:00"),
                (f"{ta}/clubs-sitemap1.xml", "2026-12-14T15:55:33+00:00")),
            karte1: karte(
                (f"{ta}/techno-festivals", "2026-12-15T09:27:53+00:00"),
                (f"{ta}/festival/electric-island-toronto-on-canada-2027",
                 "2026-12-01T10:00:00+00:00"),
                (f"{ta}/festival/dekmantel-amsterdam-netherlands-2025",
                 "2025-11-02T10:00:00+00:00"),
                (f"{ta}/festival/epizode-phu-quoc-vietnam", "2026-10-03T10:00:00+00:00"))})
        assert LESER["technoairlines"].adressen(netz, 2026) == [
            f"{ta}/festival/electric-island-toronto-on-canada-2027",
            f"{ta}/festival/epizode-phu-quoc-vietnam"]
        assert netz.staende[f"{ta}/festival/electric-island-toronto-on-canada-2027"] == \
            "2026-12-01T10:00:00+00:00"
        assert netz.staende[karte1] == "2026-12-15T09:27:53+00:00"
        # Artikel und Clubs werden nicht geholt
        assert netz.gefragt == [f"{ta}/sitemap_index.xml", karte1]


@pytest.mark.parametrize("name", ["festivalsunited", "festivalalarm"])
def test_eine_endlose_ueberschrift_haelt_den_lauf_nicht_auf(name):
    """Eine kaputte Seite mit 100 KB Überschrift: Die Suchmuster für Termine
    rechneten daran, und solange arbeitete kein anderer Faden."""
    leser = next(q for q in alle() if q.name == name)
    for stueck in ("01.01. - ", "1", " ", "(2027 "):
        html = "<html><h1>Fest " + stueck * (100_000 // len(stueck)) + "</h1></html>"
        beginn = time.perf_counter()
        leser.lesen(StillerAbrufer(), leser.startseite + "/festivals/fest", html)
        assert time.perf_counter() - beginn < 2.0, stueck
