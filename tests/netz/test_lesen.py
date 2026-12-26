"""Was maschinenlesbar in einer Seite steckt: Datenblatt und Sitemap."""

import pytest

from festivalfinder.netz import json_ld_events


def blatt(inhalt: str) -> str:
    return f'<html><script type="application/ld+json">{inhalt}</script></html>'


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
