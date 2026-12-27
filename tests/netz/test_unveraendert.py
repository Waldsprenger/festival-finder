"""Was sich nicht geändert hat, wird nicht neu geholt.

Zwei Wege dahin. Die Quelle weist den Stand einer Seite aus — das `lastmod`
ihrer Sitemap, den Eintrag ihrer Trefferliste —, und er gleicht dem beim
letzten Abruf: Dann kommt die Seite ohne Anfrage aus dem Speicher, auch in
einem frischen Lauf, aber höchstens vier bis sechs Wochen lang. Oder der
Server gab ein `ETag` oder `Last-Modified` mit: Dann fragt der Abrufer
bedingt, und ein „304" heißt unverändert.

Im Vergleich Oktober–Dezember 2026 hatten bei festivalhopper 2.179 von 2.437
Einträgen der Sitemap noch dasselbe `lastmod`, bei wannafest 2.708 von 2.893.
Von 24 Stichproben mit gleichem `lastmod` lasen sich 22 gleich; bei den
beiden anderen hatte sich nur das Preisfeld bzw. der Seitentitel geändert.
festapp, festivalabroad und jambase antworteten auf eine bedingte Anfrage
mit 304.
"""

import gzip
import os
import time

import pytest

from festivalfinder.netz import (SPERRE_AB, VERTRAUEN_STREUUNG, VERTRAUEN_TAGE, Abrufer,
                                 sitemap_adressen, sitemap_staende, vertrauen_tage)
from festivalfinder.netz.abrufer import ZETTEL

from .test_abrufer import Antwort, Dienst, Haus

URL = "https://x.test/festival/a"
TAG = 86400


class Mitschrift(Dienst):
    """Ein Server, der der Reihe nach antwortet und sich jede Bitte merkt."""

    def __init__(self, *antworten):
        super().__init__(*antworten)
        self.kopf: list[dict] = []

    def get(self, url, **k):
        self.kopf.append(dict(k.get("headers") or {}))
        return super().get(url, **k)


@pytest.fixture
def lauf(tmp_path, monkeypatch):
    """Ein Lauf nach dem anderen auf demselben Speicher, jeder frisch."""
    monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep", lambda _s: None)

    def neuer(*antworten, stand=None, **kw):
        abrufer = Abrufer(**{"robots": False, "cache": tmp_path, "frisch": True, **kw})
        dienst = Mitschrift(*antworten)
        abrufer.session = lambda: dienst
        if stand:
            abrufer.staende_merken({URL: stand})
        return abrufer, dienst
    return neuer


def altern(pfad, tage: float) -> None:
    """Eine Datei so alt machen, als wäre sie vor `tage` Tagen geschrieben."""
    t = time.time() - tage * TAG
    os.utime(pfad, (t, t))


def ganz(html: str) -> bool:
    return html.endswith("</html>")


class TestStandDerQuelle:
    def test_gleicher_stand_kommt_ohne_anfrage(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        assert erst.fetch(URL) == "<p>v1</p>"

        wieder, dienst = lauf(Antwort(200, "<p>v2</p>"), stand="2026-04-17")
        assert wieder.fetch(URL) == "<p>v1</p>"
        assert dienst.gefragt == 0
        assert wieder.bestaetigt == {"x.test": 1}
        # Über das Netz kam nichts: Den Stand von heute begründet die Sitemap
        assert wieder.geholt == {}

    def test_neuer_stand_wird_geholt_und_gilt_danach(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)

        neu, dienst = lauf(Antwort(200, "<p>v2</p>"), stand="2026-12-14T06:01:40+02:00")
        assert neu.fetch(URL) == "<p>v2</p>"
        assert dienst.gefragt == 1
        assert neu.bestaetigt == {}

        danach, dienst = lauf(stand="2026-12-14T06:01:40+02:00")
        assert danach.fetch(URL) == "<p>v2</p>"
        assert dienst.gefragt == 0

    def test_ohne_stand_der_quelle_wird_geholt(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)

        ohne, dienst = lauf(Antwort(200, "<p>v2</p>"))
        assert ohne.fetch(URL) == "<p>v2</p>"
        assert dienst.gefragt == 1

    def test_vor_dem_ersten_vermerk_wird_geholt(self, lauf):
        """Was vor dieser Regel gespeichert wurde, trägt keinen Stand."""
        erst, _ = lauf(Antwort(200, "<p>v1</p>"))
        erst.fetch(URL)

        zweit, dienst = lauf(Antwort(200, "<p>v2</p>"), stand="2026-04-17")
        assert zweit.fetch(URL) == "<p>v2</p>"
        assert dienst.gefragt == 1

        dritt, dienst = lauf(stand="2026-04-17")
        assert dritt.fetch(URL) == "<p>v2</p>"
        assert dienst.gefragt == 0

    def test_nach_vier_bis_sechs_wochen_kommt_sie_doch_neu(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)

        altern(erst._datei(URL), vertrauen_tage(URL) - 1)
        knapp, dienst = lauf(stand="2026-04-17")
        assert knapp.fetch(URL) == "<p>v1</p>"
        assert dienst.gefragt == 0

        altern(erst._datei(URL), vertrauen_tage(URL))
        alt, dienst = lauf(Antwort(200, "<p>v2</p>"), stand="2026-04-17")
        assert alt.fetch(URL) == "<p>v2</p>"
        assert dienst.gefragt == 1

    def test_die_frist_ist_je_adresse_fest_und_gestreut(self):
        """Sonst liefe alles, was ein Lauf geholt hat, in derselben Woche ab."""
        tage = [vertrauen_tage(f"https://x.test/festival/{i}") for i in range(500)]
        assert VERTRAUEN_TAGE <= min(tage) and max(tage) <= VERTRAUEN_TAGE + VERTRAUEN_STREUUNG
        assert len(set(tage)) == VERTRAUEN_STREUUNG + 1
        assert vertrauen_tage(URL) == vertrauen_tage(URL)

    def test_eine_halbe_seite_im_speicher_gilt_nicht(self, lauf):
        erst, _ = lauf(Antwort(200, "<html>halb"), stand="2026-04-17")
        erst.fetch(URL)

        zweit, dienst = lauf(Antwort(200, "<html>ganz</html>"), stand="2026-04-17")
        assert zweit.fetch(URL, pruefen=ganz) == "<html>ganz</html>"
        assert dienst.gefragt == 1

    def test_fragen_muss_er_dafuer_nicht_duerfen(self, lauf):
        """Die Seite kommt aus dem Speicher; ob der Rechner gerade abweist,
        spielt dafür keine Rolle."""
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)

        abgewiesen, dienst = lauf(stand="2026-04-17")
        abgewiesen.abgewiesen["x.test"] = SPERRE_AB
        assert abgewiesen.fetch(URL) == "<p>v1</p>"
        assert dienst.gefragt == 0

    def test_was_die_robots_txt_heute_verbietet_kommt_nicht_aus_dem_speicher(
            self, lauf, tmp_path):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)

        heute = Abrufer(cache=tmp_path, frisch=True)
        haus = Haus(Antwort(200, "User-agent: *\nDisallow: /festival/\n"))
        heute.session = lambda: haus
        heute.staende_merken({URL: "2026-04-17"})
        assert heute.fetch(URL) is None
        assert haus.seiten == []
        assert heute.bestaetigt == {}

    def test_offline_bleibt_alles_wie_es_war(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)

        offline, dienst = lauf(stand="2026-12-14", offline=True)
        assert offline.fetch(URL) == "<p>v1</p>"
        assert dienst.gefragt == 0
        assert offline.bestaetigt == {}


class TestBedingteAnfrage:
    def test_mit_etag_wird_bedingt_gefragt_und_304_genommen(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>", {"ETag": 'W/"27kgm2"'}))
        erst.fetch(URL)

        zweit, dienst = lauf(Antwort(304, "", {"ETag": 'W/"27kgm2"'}))
        assert zweit.fetch(URL) == "<p>v1</p>"
        assert dienst.kopf == [{"If-None-Match": 'W/"27kgm2"'}]
        assert zweit.unveraendert == {"x.test": 1}
        # Ein 304 ist eine Antwort von heute
        assert zweit.geholt == {"x.test": 1}
        assert zweit.fehlgeschlagen == []

    def test_mit_last_modified_ebenso(self, lauf):
        stempel = "Mon, 07 Sep 2026 21:02:20 GMT"
        erst, _ = lauf(Antwort(200, "<p>v1</p>", {"Last-Modified": stempel}))
        erst.fetch(URL)

        zweit, dienst = lauf(Antwort(304))
        assert zweit.fetch(URL) == "<p>v1</p>"
        assert dienst.kopf == [{"If-Modified-Since": stempel}]

    def test_nach_304_gilt_die_seite_als_heute_geholt(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>", {"ETag": '"a"'}))
        erst.fetch(URL)
        altern(erst._datei(URL), 10)

        zweit, _ = lauf(Antwort(304))
        zweit.fetch(URL)
        assert time.time() - zweit._datei(URL).stat().st_mtime < 60

    def test_eine_neue_fassung_ersetzt_die_alte(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>", {"ETag": '"a"'}))
        erst.fetch(URL)

        zweit, _ = lauf(Antwort(200, "<p>v2</p>", {"ETag": '"b"'}))
        assert zweit.fetch(URL) == "<p>v2</p>"

        dritt, dienst = lauf(Antwort(304))
        assert dritt.fetch(URL) == "<p>v2</p>"
        assert dienst.kopf == [{"If-None-Match": '"b"'}]

    def test_ohne_merkmale_wird_unbedingt_gefragt(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"))
        erst.fetch(URL)
        assert not erst._zettel(URL).exists()

        zweit, dienst = lauf(Antwort(200, "<p>v2</p>"))
        assert zweit.fetch(URL) == "<p>v2</p>"
        assert dienst.kopf == [{}]

    def test_kommt_die_seite_ohne_merkmale_wieder_geht_der_alte_vermerk(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>", {"ETag": '"a"'}))
        erst.fetch(URL)

        zweit, _ = lauf(Antwort(200, "<p>v2</p>"))
        zweit.fetch(URL)
        assert not zweit._zettel(URL).exists()

    def test_ohne_gespeicherte_seite_wird_unbedingt_gefragt(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>", {"ETag": '"a"'}))
        erst.fetch(URL)
        erst._datei(URL).unlink()

        zweit, dienst = lauf(Antwort(200, "<p>v2</p>"))
        assert zweit.fetch(URL) == "<p>v2</p>"
        assert dienst.kopf == [{}]

    def test_eine_halbe_seite_wird_nicht_bestaetigt(self, lauf):
        """Sonst machte ein 304 eine halbe Seite zur gültigen."""
        erst, _ = lauf(Antwort(200, "<html>halb", {"ETag": '"a"'}))
        erst.fetch(URL)

        zweit, dienst = lauf(Antwort(200, "<html>ganz</html>"))
        assert zweit.fetch(URL, pruefen=ganz) == "<html>ganz</html>"
        assert dienst.kopf == [{}]

    def test_ein_304_ohne_gespeicherte_seite_wird_vermerkt(self, lauf):
        abrufer, _ = lauf(Antwort(304))
        assert abrufer.fetch(URL) is None
        assert abrufer.fehlgeschlagen == [f"{URL} (304 ohne gespeicherte Seite)"]

    def test_neuer_stand_aber_304_gilt_danach_als_bestaetigt(self, lauf):
        """Ein lastmod, das sich ohne neuen Inhalt bewegt, kostet eine
        bedingte Anfrage — und danach keine mehr."""
        erst, _ = lauf(Antwort(200, "<p>v1</p>", {"ETag": '"a"'}), stand="2026-04-17")
        erst.fetch(URL)

        zweit, dienst = lauf(Antwort(304), stand="2026-12-14")
        assert zweit.fetch(URL) == "<p>v1</p>"
        assert dienst.gefragt == 1

        dritt, dienst = lauf(stand="2026-12-14")
        assert dritt.fetch(URL) == "<p>v1</p>"
        assert dienst.gefragt == 0


class TestAufraeumen:
    """Nach einem frischen Lauf geht, was eine Woche niemand angefasst hat."""

    def test_eine_bestaetigte_seite_bleibt(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)
        altern(erst._datei(URL), 20)
        altern(erst._zettel(URL), 20)

        heute, _ = lauf(stand="2026-04-17")
        assert heute.fetch(URL) == "<p>v1</p>"
        heute.aufraeumen(time.time() - 7 * TAG)
        assert heute._datei(URL).exists() and heute._zettel(URL).exists()

    def test_eine_verwaiste_seite_geht_mit_ihrem_vermerk(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)
        altern(erst._datei(URL), 20)
        altern(erst._zettel(URL), 20)

        heute, _ = lauf()
        weg, _mb = heute.aufraeumen(time.time() - 7 * TAG)
        assert weg == 1
        assert not heute._datei(URL).exists() and not heute._zettel(URL).exists()

    def test_bleibt_die_sitemap_einmal_aus_bleibt_die_seite(self, lauf):
        """Ein Lauf ohne Sitemap fragt nichts an — eine Woche später ist sie
        wieder da, und die Seiten liegen noch."""
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)
        altern(erst._datei(URL), 20)
        altern(erst._zettel(URL), 3)

        heute, _ = lauf()
        heute.aufraeumen(time.time() - 7 * TAG)
        assert heute._datei(URL).exists()

    def test_ein_vermerk_ohne_seite_geht(self, lauf, tmp_path):
        verwaist = tmp_path / ("0" * 40 + ZETTEL)
        verwaist.write_text('{"stand": "2026-04-17"}', encoding="utf-8")
        abrufer, _ = lauf()
        abrufer.aufraeumen(time.time() - 7 * TAG)
        assert not verwaist.exists()

    def test_seiten_einer_abgeschalteten_quelle_gehen_sofort(self, lauf):
        """Im Dezember 2026 baten drei Betreiber, ihre Daten zu löschen. Die
        Frist von `aufraeumen` hätte ihre Seiten noch eine Woche behalten."""
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)
        assert erst.vergessen([URL, "https://nie.test/gespeichert"]) == 1
        assert not erst._datei(URL).exists() and not erst._zettel(URL).exists()

    def test_auch_ihre_listen_gehen(self, lauf):
        """festileaks besteht nur aus Listenseiten, und deren Adressen stehen
        in keinem Festival. Woher eine Seite kommt, steht in der Datei."""
        liste, andere = "https://liste.test/agenda?seite=2", "https://bleibt.test/a"
        abrufer, _ = lauf(Antwort(200, "<p>liste</p>", {"ETag": '"a"'}), Antwort(200, "<p>a</p>"))
        abrufer.fetch(liste)
        abrufer.fetch(andere)
        assert abrufer.haus_vergessen({"liste.test"}) == 1
        assert not abrufer._datei(liste).exists() and not abrufer._zettel(liste).exists()
        assert abrufer._lies(abrufer._datei(andere)) == "<p>a</p>"
        assert abrufer.haus_vergessen(set()) == 0

    def test_eine_alte_seite_ohne_herkunft_bleibt(self, lauf):
        abrufer, _ = lauf()
        abrufer._datei(URL).write_bytes(gzip.compress(b"<p>alt</p>"))
        assert abrufer.haus_vergessen({"x.test", ""}) == 0
        assert abrufer._lies(abrufer._datei(URL)) == "<p>alt</p>"

    def test_was_es_nicht_mehr_gibt_bleibt_auch_nicht_im_speicher(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>", {"ETag": '"a"'}))
        erst.fetch(URL)
        zweit, _ = lauf(Antwort(404))
        assert zweit.fetch(URL) is None
        assert not zweit._datei(URL).exists() and not zweit._zettel(URL).exists()

    def test_eine_seite_die_nichts_hergab_kommt_wirklich_neu(self, lauf):
        """Eine Wartungsseite mit „200 OK" bliebe sonst bis zu sechs Wochen im
        Speicher: Die Sitemap führt das Festival ja als unverändert."""
        erst, _ = lauf(Antwort(200, "<p>Wartung</p>"), stand="2026-04-17")
        erst.fetch(URL)
        erst.nicht_vertrauen([URL, "https://nie.test/gespeichert"])
        zweit, dienst = lauf(Antwort(200, "<p>Festival</p>"), stand="2026-04-17")
        assert zweit.fetch(URL) == "<p>Festival</p>" and dienst.gefragt == 1

    def test_eine_kaputte_datei_zaehlt_als_keine(self, lauf):
        abrufer, _ = lauf(Antwort(200, "<p>neu</p>"))
        roh = bytearray(gzip.compress(b"<p>alt</p>" * 500))
        roh[20:60] = b"\xff" * 40
        abrufer._datei(URL).write_bytes(bytes(roh))
        assert abrufer.fetch(URL) == "<p>neu</p>"

    def test_wohin_eine_seite_zog_weiss_auch_der_naechste_lauf(self, lauf):
        """Er bekommt sie womöglich ohne Anfrage aus dem Speicher."""
        erst, _ = lauf(Antwort(301, "", {"Location": "/festival/b"}),
                       Antwort(200, "<p>b</p>"), stand="2026-04-17")
        erst.fetch(URL)
        zweit, dienst = lauf(stand="2026-04-17")
        assert zweit.fetch(URL) == "<p>b</p>" and dienst.gefragt == 0
        assert zweit.umgezogen == erst.umgezogen == {URL: "https://x.test/festival/b"}

    def test_ein_kaputter_vermerk_zaehlt_als_keiner(self, lauf):
        erst, _ = lauf(Antwort(200, "<p>v1</p>"), stand="2026-04-17")
        erst.fetch(URL)
        erst._zettel(URL).write_text("{kaputt", encoding="utf-8")

        zweit, dienst = lauf(Antwort(200, "<p>v2</p>"), stand="2026-04-17")
        assert zweit.fetch(URL) == "<p>v2</p>"
        assert dienst.kopf == [{}]


class TestSitemapStaende:
    KARTE = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
  <url><loc>https://a.test/festival/eins-2026</loc><lastmod>2026-04-17</lastmod></url>
  <url>
    <loc>https://a.test/festival/zwei-2026</loc>
    <lastmod> 2026-10-03T19:06:48+00:00 </lastmod>
    <image:image><image:loc>https://a.test/bild.jpg</image:loc></image:image>
  </url>
  <url><loc>https://a.test/festival/drei-2027</loc></url>
</urlset>"""

    def test_lastmod_je_adresse(self):
        assert sitemap_staende(self.KARTE) == {
            "https://a.test/festival/eins-2026": "2026-04-17",
            "https://a.test/festival/zwei-2026": "2026-10-03T19:06:48+00:00",
            "https://a.test/festival/drei-2027": "",
        }

    def test_dieselben_adressen_wie_die_sitemap(self):
        """Sonst fände der Abrufer zu einer Adresse ihren Stand nicht."""
        assert list(sitemap_staende(self.KARTE)) == sitemap_adressen(self.KARTE)

    def test_inhaltsverzeichnis(self):
        index = ("<sitemapindex><sitemap><loc>https://a.test/karte-1.xml</loc>"
                 "<lastmod>2026-12-14T20:23:26+00:00</lastmod></sitemap></sitemapindex>")
        assert sitemap_staende(index) == {
            "https://a.test/karte-1.xml": "2026-12-14T20:23:26+00:00"}

    def test_ohne_sitemap_nichts(self):
        assert sitemap_staende(None) == {}
        assert sitemap_staende("<html>Wartung</html>") == {}

    def test_leere_staende_zaehlen_nicht(self, tmp_path):
        abrufer = Abrufer(robots=False, cache=tmp_path)
        abrufer.staende_merken(sitemap_staende(self.KARTE))
        assert "https://a.test/festival/drei-2027" not in abrufer.staende
        assert abrufer.staende["https://a.test/festival/eins-2026"] == "2026-04-17"
