"""robots.txt so lesen, wie RFC 9309 es vorschreibt.

Pythons eigener Leser kennt weder `*` noch `$` und nimmt die erste passende
Regel statt der längsten. Drei der zwölf Quellen schreiben Muster wie
„Disallow: /festival/*/termin-melden" (Stand Dezember 2026).
"""

from festivalfinder.netz import ROBOTS_NAME, Regeln


def erlaubt(text: str, pfad: str) -> bool:
    return Regeln(text, ROBOTS_NAME).erlaubt("https://x.test" + pfad)


class TestMuster:
    def test_stern_steht_fuer_beliebig_viel(self):
        text = "User-agent: *\nDisallow: /festival/*/termin-melden\n"
        assert not erlaubt(text, "/festival/wacken/termin-melden")
        assert erlaubt(text, "/festival/wacken")

    def test_dollar_steht_fuer_das_ende(self):
        text = "User-agent: *\nDisallow: /*.pdf$\n"
        assert not erlaubt(text, "/flyer/a.pdf")
        assert erlaubt(text, "/flyer/a.pdf?seite=2")

    def test_der_anfang_genuegt(self):
        text = "User-agent: *\nDisallow: /privat\n"
        assert not erlaubt(text, "/privat/a")
        assert not erlaubt(text, "/privatsache")
        assert erlaubt(text, "/oeffentlich/privat")

    def test_die_abfrage_zaehlt_mit(self):
        text = "User-agent: *\nDisallow: /*?s=\n"
        assert not erlaubt(text, "/?s=wacken")
        assert erlaubt(text, "/suche")

    def test_sonderzeichen_im_pfad_sind_keine_muster(self):
        text = "User-agent: *\nDisallow: /a.b+c\n"
        assert not erlaubt(text, "/a.b+c/d")
        assert erlaubt(text, "/aXbbc/d")


class TestVorrang:
    def test_die_laengste_regel_gewinnt_nicht_die_erste(self):
        text = "User-agent: *\nDisallow: /festival/\nAllow: /festival/liste\n"
        assert erlaubt(text, "/festival/liste")
        assert not erlaubt(text, "/festival/wacken")

    def test_bei_gleicher_laenge_gewinnt_allow(self):
        assert erlaubt("User-agent: *\nDisallow: /a\nAllow: /a\n", "/a")

    def test_leeres_disallow_verbietet_nichts(self):
        assert erlaubt("User-agent: *\nDisallow:\n", "/alles")

    def test_die_robots_txt_selbst_ist_immer_erlaubt(self):
        assert erlaubt("User-agent: *\nDisallow: /\n", "/robots.txt")


class TestGruppen:
    def test_die_eigene_gruppe_geht_vor(self):
        text = ("User-agent: *\nDisallow: /\n\n"
                "User-agent: FestivalFinder\nDisallow: /privat/\n")
        assert erlaubt(text, "/festival/a")
        assert not erlaubt(text, "/privat/a")

    def test_sonst_gilt_der_stern(self):
        text = "User-agent: Googlebot\nDisallow: /\n\nUser-agent: *\nDisallow: /privat/\n"
        assert erlaubt(text, "/festival/a")
        assert not erlaubt(text, "/privat/a")

    def test_der_name_ohne_gross_und_klein(self):
        assert not erlaubt("User-agent: festivalfinder/2.0\nDisallow: /\n", "/a")

    def test_mehrere_namen_teilen_eine_gruppe(self):
        text = "User-agent: Googlebot\nUser-agent: FestivalFinder\nDisallow: /privat/\n"
        assert not erlaubt(text, "/privat/a")

    def test_gruppen_desselben_namens_gelten_zusammen(self):
        text = "User-agent: *\nDisallow: /a/\n\nUser-agent: *\nDisallow: /b/\n"
        assert not erlaubt(text, "/a/x")
        assert not erlaubt(text, "/b/x")

    def test_regeln_vor_dem_ersten_namen_gelten_nicht(self):
        assert erlaubt("Disallow: /\n", "/a")

    def test_ohne_passende_gruppe_ist_alles_erlaubt(self):
        assert erlaubt("User-agent: Googlebot\nDisallow: /\n", "/a")

    def test_kommentare_und_leerzeilen(self):
        text = "# Kopf\nUser-agent: * # alle\n\nDisallow: /privat/ # geheim\n"
        assert not erlaubt(text, "/privat/a")


class TestAbstand:
    def test_crawl_delay(self):
        assert Regeln("User-agent: *\nCrawl-delay: 4\n", ROBOTS_NAME).abstand == 4.0

    def test_request_rate(self):
        assert Regeln("User-agent: *\nRequest-rate: 1/10\n", ROBOTS_NAME).abstand == 10.0

    def test_das_strengere_gilt(self):
        text = "User-agent: *\nCrawl-delay: 2\nRequest-rate: 1/5\n"
        assert Regeln(text, ROBOTS_NAME).abstand == 5.0

    def test_unlesbares_verlangt_nichts(self):
        assert Regeln("User-agent: *\nCrawl-delay: bald\n", ROBOTS_NAME).abstand == 0.0

    def test_nur_aus_der_eigenen_gruppe(self):
        text = "User-agent: Googlebot\nCrawl-delay: 30\n\nUser-agent: *\nDisallow:\n"
        assert Regeln(text, ROBOTS_NAME).abstand == 0.0
