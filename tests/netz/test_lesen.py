"""Was maschinenlesbar in einer Seite steckt: Datenblatt und Sitemap."""

import time

import pytest

from festivalfinder.netz import json_ld_events, sitemap_staende


def blatt(inhalt: str) -> str:
    return f'<html><script type="application/ld+json">{inhalt}</script></html>'


class TestKaputterText:
    """Die Zeit wächst mit der Länge des Textes, nicht mit ihrem Quadrat. Neben
    einem Suchmuster arbeitet kein anderer Faden: 32.000 Leerzeichen hinter
    einem offenen `<lastmod>` hielten alle Quellen an, bis GitHub abbrach."""

    @pytest.mark.parametrize("lesen,text", [
        (sitemap_staende, "<url><loc>https://x.test/a</loc><lastmod>" + " " * 200_000),
        (sitemap_staende, "<url>" * 60_000),
        (sitemap_staende, "<url><loc>https://x.test/a</loc><lastmod>" * 5_000),
        (json_ld_events, "<script application/ld" * 20_000),
        (json_ld_events, '<script type="application/ld+json">' * 10_000),
        (json_ld_events, blatt("[" * 200_000))],
        ids=["lastmod", "url", "loc", "script", "blatt", "klammern"])
    def test_er_haelt_den_lauf_nicht_auf(self, lesen, text):
        beginn = time.perf_counter()
        lesen(text)
        assert time.perf_counter() - beginn < 1.0

    def test_leerzeichen_um_das_datum_stoeren_nicht(self):
        assert sitemap_staende("<url>\n<loc>https://x.test/a</loc>\n<lastmod>\n "
                               "2026-12-01 </lastmod></url>") == {"https://x.test/a": "2026-12-01"}


class TestDatenblatt:
    @pytest.mark.parametrize("inhalt", [
        '{"@type": "Festival", "name": "X"}',
        '[{"@type": "Event", "name": "X"}]',
        '{"@graph": [{"@type": "Organization"}, {"@type": "MusicEvent", "name": "X"}]}',
        # Die Art als Liste
        '{"@type": ["Event", "Festival"], "name": "X"}',
    ])
    def test_jede_form_wird_gefunden(self, inhalt):
        assert [d["name"] for d in json_ld_events(blatt(inhalt))] == ["X"]

    def test_ein_zeilenumbruch_im_text_macht_es_nicht_unlesbar(self):
        """In JSON ist er verboten. Ein strenger Leser verwarf das ganze Blatt,
        und das Festival stand ohne Termin da, ohne eine Meldung."""
        (d,) = json_ld_events(blatt('{"@type": "Event", "name": "X", "description": "a\nb"}'))
        assert d["description"] == "a\nb"

    @pytest.mark.parametrize("inhalt", ["", "{", "[1, null, \"x\"]", '{"@type": "WebPage"}',
                                        '{"name": "ohne Art"}'])
    def test_was_keine_veranstaltung_ist(self, inhalt):
        assert json_ld_events(blatt(inhalt)) == []
