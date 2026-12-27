"""Wie der Lauf mit Antworten umgeht, die keine Seite sind.

Drei Fälle, drei verschiedene Antworten darauf:

* **403** — eine Absage. Kein zweiter Anlauf, und nach fünf Absagen bleibt
  der Rechner für den Rest des Laufs in Ruhe.
* **429** — „zu viele Anfragen", also unsere eigene Ungeduld. Der erste
  weltweite Lauf hat jambase 2.348 Seiten abverlangt und dafür 1.575-mal ein
  429 bekommen; nur 766 Seiten kamen an. Die richtige Antwort ist warten.
* **Netzfehler** — noch einmal versuchen, dann aufgeben und melden. Nach fünf
  Seiten in Folge ohne Leitung gilt der Rechner für den Lauf als unerreichbar.

Und einer, der gar keine Antwort braucht: der Mindestabstand je Rechner.
festivalticker hat nie um Ruhe gebeten, sondern gleich die Adresse gesperrt.
Dazu die robots.txt und die Frist des ganzen Laufs.

Jeder Test bekommt seinen eigenen Abrufer. Vorher stand der Zustand im Modul,
und jeder Test musste ihn von Hand leeren. Wer die Antworten einzeln vorgibt,
schaltet die robots.txt ab (`robots=False`) — sonst nähme sie die erste weg.
"""

import io
import threading
import time
from datetime import UTC, date, datetime, timedelta
from email.utils import format_datetime

import pytest
import requests

from festivalfinder.netz import (ABSTAND, ABSTAND_JE_HAUS, GEDULD_429, PAUSE_MAX,
                                 RUHIG_NACH, RUHIG_SCHRITT, SPERRE_AB, SPRUENGE_MAX,
                                 UEBERLASTET_AB, UNERREICHBAR_AB, Abrufer, haus)
from festivalfinder.netz.abrufer import (WARTEN_ANTWORT, WARTEN_VERBINDUNG, als_text,
                                         gewuenschte_pause)
from festivalfinder.quellen import alle
from festivalfinder.quellen.festileaks import listenseite


class Rumpf(io.BytesIO):
    """Der Inhalt einer Antwort, wie urllib3 ihn stückweise herausgibt."""

    def read1(self, menge=-1, decode_content=True):
        return super().read1(menge)


class Antwort:
    def __init__(self, status=200, text="<html>ok</html>", kopf=None):
        self.status_code = status
        self.headers = kopf or {}
        self.raw = Rumpf(text.encode("utf-8"))
        self.zu = 0

    def close(self):
        self.zu += 1

    def raise_for_status(self):
        """Wie requests es tut — der Klassenname landet im Bericht."""
        if self.status_code >= 400:
            fehler = requests.exceptions.HTTPError(f"HTTP {self.status_code}")
            fehler.response = self
            raise fehler


class Dienst:
    """Ein Server, der der Reihe nach antwortet — und mitzählt."""

    def __init__(self, *antworten):
        self.antworten = list(antworten)
        self.gefragt = 0

    def get(self, _url, **_kwargs):
        self.gefragt += 1
        return self.antworten.pop(0) if self.antworten else Antwort()


@pytest.fixture
def abrufer(tmp_path, monkeypatch):
    """Ein Abrufer mit eigenem Speicher und ohne echtes Warten."""
    monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep", lambda _s: None)
    return Abrufer(robots=False, cache=tmp_path, max_age_h=24.0)


def dienst(abrufer, *antworten):
    d = Dienst(*antworten)
    abrufer.session = lambda: d
    return d


class TestZuVieleAnfragen:
    def test_nach_dem_warten_kommt_die_seite(self, abrufer):
        d = dienst(abrufer, Antwort(429), Antwort(429), Antwort(200, "<p>da</p>"))
        assert abrufer.fetch("https://jambase.test/a") == "<p>da</p>"
        assert d.gefragt == 3
        assert abrufer.fehlgeschlagen == []

    def test_der_abstand_waechst_je_bitte_um_eine_sekunde(self, abrufer):
        dienst(abrufer, Antwort(429), Antwort(429), Antwort(200))
        abrufer.fetch("https://jambase.test/a")
        assert abrufer.abstand("https://jambase.test/") == ABSTAND + 2.0

    def test_retry_after_gilt_einmal(self, tmp_path, uhr):
        """Ein „Retry-After" ist eine Pause, kein Takt. Als Takt genommen,
        brauchten bei jambase 2.160 Seiten 3,6 Stunden statt einer."""
        abrufer = Abrufer(robots=False, cache=tmp_path)
        zeiten = []

        class Mitschrift(Dienst):
            def get(self, url, **k):
                zeiten.append(uhr.jetzt)
                return super().get(url, **k)

        abrufer.session = lambda d=Mitschrift(
            Antwort(429, kopf={"Retry-After": "6"})): d
        abrufer.fetch("https://jambase.test/a")
        abrufer.fetch("https://jambase.test/b")
        pause, danach = zeiten[1] - zeiten[0], zeiten[2] - zeiten[1]
        assert pause >= 6.0
        assert danach == abrufer.abstand("https://jambase.test/") == ABSTAND + 1.0

    def test_ein_schub_von_absagen_ist_eine_bitte(self, abrufer):
        """Vier Fäden fragen, alle vier werden abgewiesen: eine Bitte, nicht
        vier — sonst stünde der Abstand gleich bei vier Sekunden."""
        url = "https://jambase.test/a"
        abgeschickt = time.monotonic() - 1.0      # alle vor der ersten Absage los
        abrufer.langsamer_werden(url, Antwort(429), abgeschickt)
        for _ in range(3):
            abrufer.langsamer_werden(url, Antwort(429), abgeschickt)
        assert abrufer.abstand(url) == ABSTAND + 1.0

    def test_die_wartezeit_gilt_fuer_den_ganzen_rechner(self, abrufer):
        dienst(abrufer, Antwort(429), Antwort(200), Antwort(200))
        abrufer.fetch("https://jambase.test/a")
        assert abrufer.abstand("https://jambase.test/andere-seite") == ABSTAND + 1.0
        assert abrufer.abstand("https://woanders.test/seite") == ABSTAND

    def test_irgendwann_bleibt_die_seite_liegen(self, abrufer):
        d = dienst(abrufer, *[Antwort(429)] * 12)
        assert abrufer.fetch("https://jambase.test/a") is None
        assert d.gefragt == GEDULD_429 + 1
        assert abrufer.fehlgeschlagen == ["https://jambase.test/a (HTTPError 429)"]

    def test_die_bitte_steht_einmal_im_bericht(self, abrufer):
        dienst(abrufer, Antwort(429), Antwort(429), Antwort(200))
        abrufer.fetch("https://jambase.test/a")
        assert len(abrufer.meldungen) == 1
        assert "bittet um Ruhe" in abrufer.meldungen[0]

    def test_wer_beharrlich_bittet_bekommt_seine_ruhe(self, abrufer):
        """Vorher klopfte der Lauf an jeder weiteren Seite fünfmal an, bei
        2.000 Seiten zehntausendmal."""
        je_seite = GEDULD_429 + 1
        d = dienst(abrufer, *[Antwort(429)] * (je_seite * 20))
        for i in range(20):
            assert abrufer.fetch(f"https://jambase.test/{i}") is None
        assert d.gefragt == UEBERLASTET_AB * je_seite
        assert abrufer.ausgelassen == {"bittet um Ruhe": 20 - UEBERLASTET_AB}
        assert sum("bittet weiter um Ruhe" in m for m in abrufer.meldungen) == 1

    def test_eine_seite_dazwischen_setzt_die_zaehlung_zurueck(self, abrufer):
        block = [Antwort(429)] * (GEDULD_429 + 1)
        d = dienst(abrufer, *(block * (UEBERLASTET_AB - 1)), Antwort(200),
                   *(block * (UEBERLASTET_AB - 1)), Antwort(200, "<p>da</p>"))
        for i in range(2 * UEBERLASTET_AB - 1):
            abrufer.fetch(f"https://jambase.test/{i}")
        assert abrufer.fetch("https://jambase.test/zuletzt") == "<p>da</p>"
        assert d.antworten == []

    def test_eine_lange_pause_ist_ein_nein_fuer_heute(self, abrufer):
        """„Retry-After: 3600": Nach zwei Minuten wiederzukommen, hieße die
        Bitte zu übergehen. Andere Rechner trifft das nicht."""
        d = dienst(abrufer, Antwort(429, kopf={"Retry-After": "3600"}))
        assert abrufer.fetch("https://jambase.test/a") is None
        assert abrufer.fetch("https://jambase.test/b") is None
        assert d.gefragt == 1
        assert abrufer.meldungen == ["jambase.test bittet um 60 Minuten Ruhe (429) - "
                                     "keine weiteren Anfragen dorthin"]
        assert abrufer.fetch("https://woanders.test/a")

    def test_retry_after_gibt_es_auch_als_zeitpunkt(self, tmp_path, uhr):
        bald = format_datetime(datetime.now(UTC) + timedelta(seconds=30), usegmt=True)
        abrufer = Abrufer(robots=False, cache=tmp_path)
        dienst(abrufer, Antwort(429, kopf={"Retry-After": bald}))
        assert abrufer.fetch("https://jambase.test/a")
        assert 25 < sum(uhr.gewartet) <= 31

    @pytest.mark.parametrize("wert,sekunden", [
        ("7", 7), ("", 0), ("bald", 0), ("-5", 0), ("nan", 0), ("inf", 0),
        ("Mon, 01 Jan 2024 00:00:00 GMT", 0)])
    def test_was_sich_nicht_lesen_laesst_verlangt_nichts(self, wert, sekunden):
        assert gewuenschte_pause(Antwort(429, kopf={"Retry-After": wert})) == sekunden
        assert PAUSE_MAX > 7


FT = "https://www.festivalticker.de"


class Uhr:
    """Eine Uhr, die nur weitergeht, wenn jemand wartet."""

    def __init__(self):
        self.jetzt = 1000.0
        self.gewartet: list[float] = []

    def monotonic(self):
        return self.jetzt

    def sleep(self, s):
        self.gewartet.append(s)
        self.jetzt += s


@pytest.fixture
def uhr(monkeypatch):
    u = Uhr()
    monkeypatch.setattr("festivalfinder.netz.abrufer.time.monotonic", u.monotonic)
    monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep", u.sleep)
    return u


class TestAbstand:
    """Nicht jeder Rechner sagt, dass es ihm zu schnell geht.

    festivalticker sperrte im August 2026 die Adresse des eigenen Rechners —
    zu viele Anfragen in zu kurzer Zeit, gemeldet mit 403 statt 429. Vier
    Arbeitsfäden mit je 0,3 Sekunden Pause hatten die Seite mehrmals je
    Sekunde gefragt, rund 2.000 Seiten lang.
    """

    def test_festivalticker_wird_nie_dichter_gefragt_als_erlaubt(self, tmp_path, uhr):
        abrufer = Abrufer(robots=False, cache=tmp_path)
        zeiten = []

        class Mitschrift(Dienst):
            def get(self, url, **k):
                zeiten.append(uhr.jetzt)
                return super().get(url, **k)

        abrufer.session = lambda d=Mitschrift(): d
        for i in range(5):
            abrufer.fetch(f"{FT}/festival/{i}/")
        abstaende = [b - a for a, b in zip(zeiten, zeiten[1:])]
        assert abstaende and min(abstaende) >= ABSTAND_JE_HAUS["www.festivalticker.de"]

    def test_vier_faeden_machen_einen_rechner_nicht_schneller(self, tmp_path, monkeypatch):
        """Vier Fäden kommen im selben Augenblick an — jeder wartet auf
        seinen eigenen Zeitpunkt, keiner fragt gleichzeitig mit einem anderen."""
        abrufer = Abrufer(robots=False, cache=tmp_path)
        gewartet = []
        monkeypatch.setattr("festivalfinder.netz.abrufer.time.monotonic", lambda: 1000.0)
        monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep", gewartet.append)
        for i in range(4):
            abrufer._anstellen(f"{FT}/festival/{i}/")
        schritt = ABSTAND_JE_HAUS["www.festivalticker.de"]
        assert gewartet == [schritt, 2 * schritt, 3 * schritt]

    def test_andere_rechner_warten_nicht_mit(self, tmp_path, uhr):
        abrufer = Abrufer(robots=False, cache=tmp_path)
        abrufer._anstellen(f"{FT}/a/")
        abrufer._anstellen("https://jambase.test/a")
        assert uhr.gewartet == []

    def test_auch_die_weiterleitung_steht_an(self, tmp_path, uhr):
        """Je Festival fragt der Lauf festivalticker zweimal: nach der Seite
        und nach dem Ziel ihres Website-Links."""

        class Kopf(Dienst):
            def head(self, url, **k):
                self.gefragt += 1
                antwort = Antwort()
                antwort.url = "https://festival.test/"
                return antwort

        abrufer = Abrufer(robots=False, cache=tmp_path)
        abrufer.session = lambda d=Kopf(): d
        abrufer.fetch(f"{FT}/festival/1/")
        assert abrufer.endziel(f"{FT}/link/1", "festivalticker.de") == "https://festival.test/"
        assert uhr.gewartet == [ABSTAND_JE_HAUS["www.festivalticker.de"]]

    def test_kleine_verzeichnisse_hoechstens_einmal_je_sekunde(self, abrufer):
        """festivalplaner ist das Verzeichnis eines kleinen Verlags, festileaks
        das einer Gemeinschaft von Freiwilligen, und festivalfinder.eu bat am
        21. Dezember 2026 so beharrlich um Ruhe, dass 40 Trefferlisten liegen
        blieben."""
        for seite in ("https://www.festivalplaner.de/festival/1",
                      listenseite(date(2026, 12, 1), 2),
                      "https://www.festivalfinder.eu/find-festival-organisations/p2"):
            assert abrufer.abstand(seite) >= 1.0

    def test_schneller_gefragt_wird_nur_wer_eingetragen_ist(self, abrufer):
        """Die Anfragen an die Betreiber versprechen „höchstens eine Seite pro
        Sekunde". Bis Weihnachten 2026 galten für jede neue Quelle vier, bis
        jemand daran dachte."""
        assert abrufer.abstand("https://neue-quelle.test/festival/1") == ABSTAND >= 1.0
        bekannt = {haus(q.startseite) for q in alle()}
        assert set(ABSTAND_JE_HAUS) <= bekannt
        schnell = {h for h, sekunden in ABSTAND_JE_HAUS.items() if sekunden < 1.0}
        assert not schnell & {haus(q.startseite) for q in alle() if q.ruht or q.angehalten}

    def test_eine_bitte_um_ruhe_zaehlt_vom_festen_abstand_aus(self, abrufer):
        """jambase bat bei einer Sekunde um Ruhe. „Eine Sekunde Wartezeit"
        änderte dort nichts — so viel Abstand hatte es schon."""
        dienst(abrufer, Antwort(429), Antwort(200))
        abrufer.fetch(f"{FT}/a/")
        assert abrufer.abstand(f"{FT}/b/") == ABSTAND_JE_HAUS["www.festivalticker.de"] + 1.0


class TestAbgewiesen:
    def test_403_wird_nicht_wiederholt(self, abrufer):
        d = dienst(abrufer, *[Antwort(403)] * 5)
        assert abrufer.fetch("https://ft.test/a") is None
        assert d.gefragt == 1
        assert abrufer.fehlgeschlagen == ["https://ft.test/a (HTTPError 403)"]

    def test_nach_fuenf_absagen_ist_ruhe(self, abrufer):
        d = dienst(abrufer, *[Antwort(403)] * 20)
        for i in range(8):
            abrufer.fetch(f"https://ft.test/{i}")
        assert d.gefragt == SPERRE_AB
        assert abrufer.weist_ab("https://ft.test/noch-eine")

    def test_gespeicherte_seiten_kommen_weiter_aus_dem_speicher(self, abrufer):
        """Die Sperre gilt dem Fragen, nicht dem Lesen."""
        dienst(abrufer, Antwort(200, "<p>alt</p>"))
        abrufer.fetch("https://ft.test/a")
        for i in range(SPERRE_AB):
            abrufer.abweisung_vermerken(f"https://ft.test/{i}", 403)
        assert abrufer.weist_ab("https://ft.test/a")
        assert abrufer.fetch("https://ft.test/a") == "<p>alt</p>"


class TestNetzfehler:
    def test_zweiter_anlauf_hilft(self, abrufer):
        class Wackelig(Dienst):
            def get(self, url, **k):
                self.gefragt += 1
                if self.gefragt == 1:
                    raise ConnectionError("weg")
                return Antwort(200, "<p>doch</p>")

        abrufer.session = lambda d=Wackelig(): d
        assert abrufer.fetch("https://x.test/a") == "<p>doch</p>"
        assert abrufer.fehlgeschlagen == []

    def test_nach_drei_versuchen_gemeldet(self, abrufer):
        class Tot(Dienst):
            def get(self, url, **k):
                self.gefragt += 1
                raise ConnectionError("weg")

        d = Tot()
        abrufer.session = lambda: d
        assert abrufer.fetch("https://x.test/a") is None
        assert d.gefragt == 3
        assert abrufer.fehlgeschlagen == ["https://x.test/a (ConnectionError)"]

    def test_vierhundertvier_ist_kein_fehler(self, abrufer):
        d = dienst(abrufer, Antwort(404))
        assert abrufer.fetch("https://x.test/weg") is None
        assert d.gefragt == 1
        assert abrufer.fehlgeschlagen == []


class TestSpeicher:
    def test_eine_seite_wird_nur_einmal_geholt(self, abrufer):
        d = dienst(abrufer, Antwort(200, "<p>eins</p>"), Antwort(200, "<p>zwei</p>"))
        assert abrufer.fetch("https://x.test/a") == "<p>eins</p>"
        assert abrufer.fetch("https://x.test/a") == "<p>eins</p>"
        assert d.gefragt == 1

    def test_mit_frisch_wird_neu_geholt(self, tmp_path, monkeypatch):
        monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep", lambda _s: None)
        erst = Abrufer(robots=False, cache=tmp_path)
        dienst(erst, Antwort(200, "<p>alt</p>"))
        erst.fetch("https://x.test/a")

        frisch = Abrufer(robots=False, cache=tmp_path, frisch=True)
        dienst(frisch, Antwort(200, "<p>neu</p>"))
        assert frisch.fetch("https://x.test/a") == "<p>neu</p>"

    def test_er_weiss_was_wirklich_ueber_das_netz_kam(self, tmp_path, monkeypatch):
        """Ein Lauf aus dem Zwischenspeicher liefert dieselben Seiten und sieht
        von außen aus wie ein frischer. Wer daraus einen „Stand von heute"
        macht, datiert alte Daten neu — und die Alterswarnung verstummt."""
        monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep", lambda _s: None)
        erst = Abrufer(robots=False, cache=tmp_path)
        dienst(erst, Antwort(200, "<p>a</p>"))
        erst.fetch("https://x.test/a")
        assert erst.hat_geholt(["https://x.test/a"]) is True

        # Zweiter Lauf, alles von der Platte: nichts kam über das Netz
        wieder = Abrufer(robots=False, cache=tmp_path, max_age_h=0)
        d = dienst(wieder, Antwort(200, "<p>a</p>"))
        assert wieder.fetch("https://x.test/a") == "<p>a</p>"
        assert d.gefragt == 0
        assert wieder.hat_geholt(["https://x.test/a"]) is False

    def test_zwei_abrufer_teilen_sich_nichts(self, tmp_path, monkeypatch):
        """Der Kern des Umbaus: kein Zustand im Modul."""
        monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep", lambda _s: None)
        a, b = Abrufer(robots=False, cache=tmp_path), Abrufer(robots=False, cache=tmp_path)
        dienst(a, Antwort(403))
        a.fetch("https://x.test/a")
        assert a.fehlgeschlagen and not b.fehlgeschlagen


def bis_zum_ende(html: str) -> bool:
    return html.endswith("</html>")


class TestHalbeSeiten:
    """Am 1. Dezember 2026 nannten die Jahresseiten von festival-alarm im Lauf
    798 statt rund 1.400 Festivals, und der Bericht nannte keinen Fehler.
    Woran eine ganze Seite zu erkennen ist, weiß nur die Quelle; der Abrufer
    fragt nach und merkt sich nichts Halbes."""

    HALB = "<html><body><a href='/a'>A</a>"
    GANZ = "<html><body><a href='/a'>A</a></body></html>"

    def test_ein_zweiter_anlauf_holt_die_ganze_seite(self, abrufer):
        d = dienst(abrufer, Antwort(200, self.HALB), Antwort(200, self.GANZ))
        assert abrufer.fetch("https://x.test/a", pruefen=bis_zum_ende) == self.GANZ
        assert d.gefragt == 2
        assert abrufer.fehlgeschlagen == []

    def test_bleibt_sie_halb_wird_sie_vermerkt_und_nicht_gespeichert(self, abrufer):
        d = dienst(abrufer, *[Antwort(200, self.HALB)] * 3)
        assert abrufer.fetch("https://x.test/a", pruefen=bis_zum_ende) is None
        assert d.gefragt == 3
        assert abrufer.fehlgeschlagen == ["https://x.test/a (unvollständig)"]
        assert not abrufer._datei("https://x.test/a").exists()
        assert abrufer.geholt == {}

    def test_eine_halbe_seite_im_speicher_wird_neu_geholt(self, tmp_path, monkeypatch):
        """Gespeichert, bevor es die Prüfung gab — oder von einem Leser ohne sie.
        Sonst nähme sie ein zweiter Lauf am selben Tag ungefragt wieder."""
        monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep", lambda _s: None)
        erst = Abrufer(robots=False, cache=tmp_path)
        dienst(erst, Antwort(200, self.HALB))
        assert erst.fetch("https://x.test/a") == self.HALB

        wieder = Abrufer(robots=False, cache=tmp_path)
        d = dienst(wieder, Antwort(200, self.GANZ))
        assert wieder.fetch("https://x.test/a", pruefen=bis_zum_ende) == self.GANZ
        assert d.gefragt == 1
        assert wieder.fetch("https://x.test/a", pruefen=bis_zum_ende) == self.GANZ
        assert d.gefragt == 1

    def test_halbe_seiten_sind_keine_stoerung_der_leitung(self, abrufer):
        """Der Rechner antwortet ja. In Ruhe gelassen wird er dafür nicht."""
        dienst(abrufer, *[Antwort(200, self.HALB)] * (UNERREICHBAR_AB * 3))
        for i in range(UNERREICHBAR_AB):
            abrufer.fetch(f"https://alarm.test/{i}", pruefen=bis_zum_ende)
        assert not abrufer.unerreichbar("https://alarm.test/x")

    def test_ohne_pruefung_bleibt_alles_wie_es_war(self, abrufer):
        d = dienst(abrufer, Antwort(200, self.HALB))
        assert abrufer.fetch("https://x.test/a") == self.HALB
        assert d.gefragt == 1


class Umleitung(Antwort):
    def __init__(self, ziel, status=301):
        super().__init__(status, "", {"Location": ziel} if ziel else {})


class Mitleser(Dienst):
    """Merkt sich, welche Adressen gefragt wurden."""

    def __init__(self, *antworten):
        super().__init__(*antworten)
        self.adressen: list[str] = []

    def get(self, url, **k):
        assert k["allow_redirects"] is False and k["stream"] is True
        self.adressen.append(url)
        return super().get(url, **k)


class TestWeiterleitung:
    """Einer Weiterleitung folgte `requests` von selbst: ohne Abstand, ohne
    robots.txt, zu jedem Rechner der Welt — und was dort stand, lag danach als
    Seite der Quelle im Speicher."""

    A = "https://www.x.test/festival/a"

    def holen(self, abrufer, *antworten, url=A):
        d = Mitleser(*antworten)
        abrufer.session = lambda: d
        return abrufer.fetch(url), d

    def test_im_selben_auftritt_folgt_er_ihr(self, abrufer):
        seite, d = self.holen(abrufer, Umleitung("/festival/b"), Antwort(200, "<p>b</p>"))
        assert seite == "<p>b</p>"
        assert d.adressen == [self.A, "https://www.x.test/festival/b"]
        assert abrufer.umgezogen == {self.A: "https://www.x.test/festival/b"}
        assert abrufer.fetch(self.A) == "<p>b</p>" and len(d.adressen) == 2

    @pytest.mark.parametrize("ziel", ["https://x.test/b", "http://www.x.test/b",
                                      "https://cdn.x.test/b", "//www.x.test/b#oben"])
    def test_was_zum_selben_auftritt_gehoert(self, abrufer, ziel):
        assert self.holen(abrufer, Umleitung(ziel), Antwort(200, "<p>b</p>"))[0] == "<p>b</p>"

    @pytest.mark.parametrize("ziel", ["https://astropolis.test/", "https://boesex.test/b",
                                      "http://169.254.169.254/latest/meta-data/",
                                      "http://localhost:8080/", "ftp://www.x.test/b", ""])
    def test_woandershin_folgt_er_nicht(self, abrufer, ziel):
        seite, d = self.holen(abrufer, Umleitung(ziel), Antwort(200, "<p>fremd</p>"))
        assert seite is None and d.adressen == [self.A]
        assert len(abrufer.fehlgeschlagen) == 1 and not abrufer.verschwunden
        assert abrufer._lies(abrufer._datei(self.A)) is None

    def test_jeder_schritt_haelt_den_abstand(self, tmp_path, uhr):
        self.holen(Abrufer(robots=False, cache=tmp_path),
                   Umleitung("/b"), Umleitung("/c"), Antwort())
        assert uhr.gewartet == [ABSTAND, ABSTAND]

    def test_im_kreis_geht_er_nicht(self, abrufer):
        seite, d = self.holen(abrufer, *[Umleitung("/b")] * 20)
        assert seite is None and d.gefragt == SPRUENGE_MAX + 1
        assert abrufer.fehlgeschlagen == [f"{self.A} (zu viele Weiterleitungen)"]

    def test_fuer_immer_auf_die_startseite_heisst_es_gibt_sie_nicht_mehr(self, abrufer):
        assert self.holen(abrufer, Umleitung("https://www.x.test/"))[0] is None
        assert abrufer.verschwunden == {self.A} and abrufer.fehlgeschlagen == []

    def test_voruebergehend_dorthin_heisst_gerade_stimmt_etwas_nicht(self, abrufer):
        """Sonst kostete eine Wartungspause die Quelle ihren ganzen Stand."""
        assert self.holen(abrufer, Umleitung("/", 302))[0] is None
        assert not abrufer.verschwunden
        assert abrufer.fehlgeschlagen == [f"{self.A} (leitet auf die Startseite um)"]

    def test_auch_am_ziel_gilt_die_robots_txt(self, mit_robots):
        abrufer, haus_ = mit_robots(Antwort(200, "User-agent: *\nDisallow: /intern/"))
        haus_.antworten = [Umleitung("/intern/b")]
        assert abrufer.fetch(self.A) is None
        assert haus_.seiten == [self.A] and abrufer.verboten == {"www.x.test": 1}

    def test_die_robots_txt_selbst_darf_umziehen(self, mit_robots):
        """RFC 9309 verlangt, ihr zu folgen, auch zu einem anderen Rechner —
        aber nicht in ein fremdes Hausnetz."""
        abrufer, haus_ = mit_robots(Umleitung("https://zentrale.test/robots.txt"))
        assert abrufer.fetch(self.A) == "<html>ok</html>" or haus_.robots_gefragt > 1
        abrufer, haus_ = mit_robots(Umleitung("http://10.0.0.1/robots.txt"))
        assert abrufer.fetch(self.A + "2") is None and haus_.robots_gefragt == 1


class Tropf(Rumpf):
    """Ein Server, der alle zehn Sekunden ein Byte schickt."""

    def __init__(self, uhr):
        super().__init__(b"x" * 10_000)
        self.uhr = uhr

    def read1(self, menge=-1, decode_content=True):
        self.uhr.jetzt += 10
        return super().read1(1)


class TestGrenzen:
    """Die Wartezeit von `requests` gilt je Stück. Ein Byte alle zehn Sekunden
    hielt den Lauf auf, bis GitHub ihn nach sechs Stunden abbrach."""

    def troepfelnd(self, uhr):
        antwort = Antwort()
        antwort.raw = Tropf(uhr)
        return antwort

    def test_wer_troepfelt_wird_abgebrochen(self, tmp_path, uhr):
        abrufer = Abrufer(robots=False, cache=tmp_path)
        d = dienst(abrufer, *[self.troepfelnd(uhr) for _ in range(9)])
        beginn = uhr.jetzt
        assert abrufer.fetch("https://x.test/0") is None
        assert uhr.jetzt - beginn < 140 and d.gefragt == 1
        assert abrufer.fehlgeschlagen == ["https://x.test/0 (zu langsam)"]
        for i in range(1, 9):
            abrufer.fetch(f"https://x.test/{i}")
        assert d.gefragt == UNERREICHBAR_AB

    def test_nach_der_frist_wird_auch_nicht_weitergelesen(self, tmp_path, uhr):
        abrufer = Abrufer(robots=False, cache=tmp_path, frist_min=1)
        dienst(abrufer, self.troepfelnd(uhr))
        assert abrufer.fetch("https://x.test/a") is None
        assert abrufer.ausgelassen == {"Frist abgelaufen": 1} and not abrufer.fehlgeschlagen

    def test_eine_riesige_seite_kommt_nicht_in_den_speicher(self, abrufer, monkeypatch):
        monkeypatch.setattr("festivalfinder.netz.abrufer.GROESSE_MAX", 100_000)
        d = dienst(abrufer, Antwort(200, "x" * 100_001), Antwort(200, "x" * 100_000))
        assert abrufer.fetch("https://x.test/a") is None
        assert abrufer.fehlgeschlagen == ["https://x.test/a (zu groß)"] and d.gefragt == 1
        assert abrufer.fetch("https://x.test/b") == "x" * 100_000

    def test_jede_antwort_wird_geschlossen(self, abrufer):
        """Sonst bliebe bei jeder 404 eine Verbindung offen liegen."""
        antworten = [Antwort(404), Antwort(429), Umleitung("/b"), Antwort(500), Antwort()]
        dienst(abrufer, *antworten)
        abrufer.fetch("https://x.test/a")
        abrufer.fetch("https://x.test/b")
        assert [a.zu for a in antworten] == [1] * 5


class TestSchrift:
    def test_utf8_ist_die_regel(self):
        assert als_text("Fête de la Musique – Zürich".encode()) == "Fête de la Musique – Zürich"
        assert als_text(b"\xef\xbb\xbf<html>") == "<html>"

    def test_ein_abgeschnittener_umlaut_macht_keine_andere_schrift(self):
        roh = "Zürich, Köln, Fürth, Lübeck, Görlitz, Süd und weiter".encode()
        assert als_text(roh + "ü".encode()[:1]).startswith("Zürich, Köln, Fürth")

    def test_sonst_wird_geraten(self):
        text = "Größte Bühne für Künstler aus Österreich und der Schweiz, schöne Grüße " * 5
        assert "Bühne für Künstler" in als_text(text.encode("cp1252"))


class TestRuhigerWerden:
    """Eine Bitte um Ruhe beschreibt einen Augenblick, keinen Dauerzustand.

    Galt sie für den Rest des Laufs, stand jambase nach drei Schüben bei acht
    Sekunden je Seite — für 2.000 Seiten.
    """

    def test_nach_ruhigen_antworten_wird_der_abstand_kuerzer(self, abrufer):
        url = "https://jambase.test/a"
        dienst(abrufer, Antwort(429), Antwort(429))
        abrufer.fetch(url)                       # zwei Bitten, eine ruhige Antwort
        assert abrufer.abstand(url) == ABSTAND + 2.0
        for i in range(RUHIG_NACH):
            abrufer.fetch(f"https://jambase.test/{i}")
        assert abrufer.abstand(url) == ABSTAND + 2.0 - RUHIG_SCHRITT

    def test_ohne_neue_bitte_ist_er_bald_wieder_beim_festen_abstand(self, abrufer):
        url = "https://jambase.test/a"
        dienst(abrufer, Antwort(429))
        abrufer.fetch(url)
        for i in range(2 * RUHIG_NACH):
            abrufer.fetch(f"https://jambase.test/{i}")
        assert abrufer.abstand(url) == ABSTAND
        assert "jambase.test" not in abrufer.verzoegerung

    def test_eine_neue_bitte_faengt_von_vorn_an(self, abrufer):
        """Wer zwischendurch wieder um Ruhe bittet, bekommt keinen Rabatt."""
        url = "https://jambase.test/a"
        d = dienst(abrufer, Antwort(429))
        abrufer.fetch(url)
        for i in range(RUHIG_NACH - 2):
            abrufer.fetch(f"https://jambase.test/{i}")
        d.antworten = [Antwort(429)]
        abrufer.fetch("https://jambase.test/nochmal")
        for i in range(RUHIG_NACH - 2):
            abrufer.fetch(f"https://jambase.test/danach/{i}")
        assert abrufer.abstand(url) == ABSTAND + 2.0

    def test_der_feste_abstand_bleibt_die_untergrenze(self, abrufer):
        dienst(abrufer, Antwort(429))
        abrufer.fetch(f"{FT}/a/")
        for i in range(10 * RUHIG_NACH):
            abrufer.fetch(f"{FT}/{i}/")
        assert abrufer.abstand(f"{FT}/b/") == ABSTAND_JE_HAUS["www.festivalticker.de"]


class Tot(Dienst):
    """Ein Rechner, zu dem keine Verbindung zustande kommt."""

    def get(self, url, **k):
        self.gefragt += 1
        raise requests.exceptions.ConnectTimeout("keine Antwort")


class TestUnerreichbar:
    """festival-alarm nahm im Dezember 2026 keine Verbindung von GitHub an —
    und jede seiner 1.400 Seiten hing dreimal 45 Sekunden."""

    def test_nach_fuenf_seiten_ohne_leitung_ist_ruhe(self, abrufer):
        d = Tot()
        abrufer.session = lambda: d
        for i in range(UNERREICHBAR_AB + 3):
            assert abrufer.fetch(f"https://alarm.test/{i}") is None
        assert d.gefragt == UNERREICHBAR_AB * 3
        assert abrufer.unerreichbar("https://alarm.test/weitere")
        assert abrufer.ausgelassen == {"nicht erreichbar": 3}
        assert sum("nicht erreichbar" in m for m in abrufer.meldungen) == 1

    def test_eine_antwort_dazwischen_setzt_die_zaehlung_zurueck(self, abrufer):
        class Wechselhaft(Dienst):
            def get(self, url, **k):
                self.gefragt += 1
                if url.endswith("/gut"):
                    return Antwort(200)
                raise requests.exceptions.ConnectTimeout("keine Antwort")

        abrufer.session = lambda d=Wechselhaft(): d
        for runde in range(3):
            for i in range(UNERREICHBAR_AB - 1):
                abrufer.fetch(f"https://alarm.test/{runde}/{i}")
            abrufer.fetch(f"https://alarm.test/{runde}/gut")
        assert not abrufer.unerreichbar("https://alarm.test/x")

    def test_serverfehler_zaehlen_wie_keine_leitung(self, abrufer):
        dienst(abrufer, *[Antwort(503)] * (UNERREICHBAR_AB * 3))
        for i in range(UNERREICHBAR_AB):
            abrufer.fetch(f"https://alarm.test/{i}")
        assert abrufer.unerreichbar("https://alarm.test/x")

    def test_eine_fehlende_seite_ist_keine_stoerung(self, abrufer):
        dienst(abrufer, *[Antwort(404)] * 10)
        for i in range(UNERREICHBAR_AB + 1):
            abrufer.fetch(f"https://alarm.test/{i}")
        assert not abrufer.unerreichbar("https://alarm.test/x")

    def test_andere_rechner_bleiben_erreichbar(self, abrufer):
        abrufer.session = lambda d=Tot(): d
        for i in range(UNERREICHBAR_AB):
            abrufer.fetch(f"https://alarm.test/{i}")
        assert not abrufer.unerreichbar("https://hopper.test/a")

    def test_auf_die_verbindung_wird_kuerzer_gewartet_als_auf_die_antwort(self, abrufer):
        gefragt = {}

        class Merker(Dienst):
            def get(self, url, **k):
                gefragt.update(k)
                return super().get(url, **k)

        abrufer.session = lambda d=Merker(): d
        abrufer.fetch("https://x.test/a")
        assert gefragt["timeout"] == (WARTEN_VERBINDUNG, WARTEN_ANTWORT)
        assert WARTEN_VERBINDUNG < WARTEN_ANTWORT

    def test_was_es_nicht_mehr_gibt_wird_vermerkt(self, abrufer):
        """Damit der Stand früherer Läufe es nicht wieder hervorholt."""
        dienst(abrufer, Antwort(410))
        abrufer.fetch("https://x.test/weg")
        assert abrufer.verschwunden == {"https://x.test/weg"}


class TestFrist:
    """Zwischen November und Dezember 2026 brach jeder vierte Lauf nach sechs
    Stunden ab — und mit ihm alles, was er bis dahin gesammelt hatte."""

    def test_nach_der_frist_wird_nichts_mehr_gefragt(self, tmp_path, uhr):
        abrufer = Abrufer(robots=False, cache=tmp_path, frist_min=10)
        d = dienst(abrufer)
        assert abrufer.fetch("https://x.test/a")
        uhr.jetzt += 10 * 60
        assert abrufer.fetch("https://x.test/b") is None
        assert d.gefragt == 1
        assert abrufer.ausgelassen == {"Frist abgelaufen": 1}
        assert sum("Frist" in m for m in abrufer.meldungen) == 1

    def test_was_gespeichert_ist_kommt_weiter(self, tmp_path, uhr):
        abrufer = Abrufer(robots=False, cache=tmp_path, frist_min=10)
        dienst(abrufer, Antwort(200, "<p>da</p>"))
        abrufer.fetch("https://x.test/a")
        uhr.jetzt += 11 * 60
        assert abrufer.fetch("https://x.test/a") == "<p>da</p>"

    def test_ohne_frist_gibt_es_keine(self, tmp_path, uhr):
        abrufer = Abrufer(robots=False, cache=tmp_path)
        uhr.jetzt += 10 ** 6
        assert not abrufer.frist_um()

    def test_wer_ueber_die_frist_hinaus_wartet_fragt_nicht_mehr(self, tmp_path, uhr):
        abrufer = Abrufer(robots=False, cache=tmp_path, frist_min=1)
        d = dienst(abrufer)
        abrufer._naechste["x.test"] = uhr.jetzt + 120      # zwei Minuten anstehen
        assert abrufer.fetch("https://x.test/a") is None
        assert d.gefragt == 0


class TestLeitungen:
    def test_je_rechner_eigene_leitungen(self, abrufer):
        a = abrufer._leitung("https://a.test/1")
        assert a is abrufer._leitung("https://a.test/2")
        assert a is not abrufer._leitung("https://b.test/1")
        assert all(a.acquire(blocking=False) for _ in range(abrufer.je_haus))
        assert not a.acquire(blocking=False)

    def test_zwei_freie_leitungen_fragen_nicht_im_selben_augenblick(self, tmp_path):
        """Erst die Leitung, dann der Zeitpunkt. Andersherum warteten zwei
        Fäden mit fälligem Zeitpunkt auf eine Leitung — und fragten, als
        beide zugleich frei wurden, im selben Augenblick."""
        abrufer = Abrufer(robots=False, cache=tmp_path)
        tor, sperre, beginne = threading.Event(), threading.Lock(), []

        class Langsam(Dienst):
            def get(self, url, **k):
                with sperre:
                    beginne.append(time.monotonic())
                    zuerst = len(beginne) <= abrufer.je_haus
                if zuerst:
                    tor.wait(5)                  # hält beide Leitungen fest
                return Antwort()

        abrufer.session = lambda d=Langsam(): d
        faeden = [threading.Thread(target=abrufer.fetch, args=(f"https://x.test/{i}",))
                  for i in range(4)]
        for f in faeden:
            f.start()
        time.sleep(1.0)                          # alle stehen an
        tor.set()
        for f in faeden:
            f.join(10)
        assert len(beginne) == 4
        abstaende = [b - a for a, b in zip(beginne, beginne[1:])]
        assert min(abstaende) >= ABSTAND - 0.05


class Haus(Dienst):
    """Ein Server mit robots.txt; jede andere Seite antwortet mit 200."""

    def __init__(self, robots):
        super().__init__()
        self.robots = robots
        self.robots_gefragt = 0
        self.seiten: list[str] = []

    def get(self, url, **k):
        if url.endswith("/robots.txt"):
            self.robots_gefragt += 1
            if isinstance(self.robots, Exception):
                raise self.robots
            return self.robots
        self.seiten.append(url)
        return super().get(url, **k)

    def head(self, url, **k):
        self.seiten.append("HEAD " + url)
        antwort = Antwort()
        antwort.url = "https://festival.test/"
        return antwort


@pytest.fixture
def mit_robots(tmp_path, monkeypatch):
    """Ein Abrufer, der die robots.txt fragt — bei einem Server nach Wahl."""
    monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep", lambda _s: None)

    def bauen(robots):
        abrufer, haus = Abrufer(cache=tmp_path), Haus(robots)
        abrufer.session = lambda: haus
        return abrufer, haus
    return bauen


class TestRobots:
    """Entschieden im Dezember 2026: robots.txt gilt, in jedem Lauf neu gelesen,
    auch wenn es eine Quelle kostet."""

    REGELN = "User-agent: *\nDisallow: /privat/\n"

    def test_was_sie_verbietet_wird_nicht_gefragt(self, mit_robots):
        abrufer, haus = mit_robots(Antwort(200, self.REGELN))
        assert abrufer.fetch("https://x.test/privat/a") is None
        assert abrufer.fetch("https://x.test/offen/a")
        assert haus.seiten == ["https://x.test/offen/a"]
        assert abrufer.verboten == {"x.test": 1}
        assert abrufer.fehlgeschlagen == []
        assert abrufer.verbietet("https://x.test/privat/b")
        assert not abrufer.verbietet("https://x.test/offen/b")

    def test_sie_wird_einmal_je_lauf_gelesen(self, mit_robots):
        abrufer, haus = mit_robots(Antwort(200, self.REGELN))
        for i in range(5):
            abrufer.fetch(f"https://x.test/offen/{i}")
        assert haus.robots_gefragt == 1

    def test_gibt_es_keine_ist_alles_erlaubt(self, mit_robots):
        abrufer, _ = mit_robots(Antwort(404))
        assert abrufer.fetch("https://x.test/privat/a")
        assert not abrufer.verbietet("https://x.test/privat/a")

    @pytest.mark.parametrize("robots", [
        Antwort(500), Antwort(429), requests.exceptions.ConnectionError("weg")])
    def test_ist_sie_nicht_zu_bekommen_wird_nichts_gefragt(self, mit_robots, robots):
        """RFC 9309: Bei einem Server- oder Leitungsfehler gilt alles als verboten."""
        abrufer, haus = mit_robots(robots)
        assert abrufer.fetch("https://x.test/offen/a") is None
        assert haus.seiten == []
        assert any("robots.txt nicht zu bekommen" in m for m in abrufer.meldungen)
        # Verboten hat sie damit nichts: Der Stand früherer Läufe darf bleiben
        assert not abrufer.verbietet("https://x.test/offen/a")

    def test_crawl_delay_gilt_als_mindestabstand(self, mit_robots):
        abrufer, _ = mit_robots(Antwort(200, "User-agent: *\nCrawl-delay: 5\n"))
        abrufer.fetch("https://x.test/a")
        assert abrufer.abstand("https://x.test/b") == 5.0

    def test_auch_die_weiterleitung_fragt_sie(self, mit_robots):
        abrufer, haus = mit_robots(Antwort(200, "User-agent: *\nDisallow: /v/\n"))
        assert abrufer.endziel("https://x.test/v/123", "x.test") == ""
        assert haus.seiten == []

    def test_offline_wird_sie_nicht_gefragt(self, tmp_path):
        abrufer, haus = Abrufer(cache=tmp_path, offline=True), Haus(Antwort(200, self.REGELN))
        abrufer.session = lambda: haus
        assert abrufer.fetch("https://x.test/offen/a") is None
        assert not abrufer.verbietet("https://x.test/privat/a")
        assert haus.robots_gefragt == 0
