"""Die Leser an echten Seiten, nicht an handgeschriebenen Schnipseln.

Die übrigen Tests halten fest, was gemeint ist. Diese hier halten fest, was die
Quellen tatsächlich schicken — dort saßen die letzten Fehler: eine Bandliste,
die Menüpunkte mitzählte, ein Preis mit zwei Punkten, eine Spielstätte namens
„Tickets Ticket".

In `tests/seiten/` liegen je laufender Quelle eine oder zwei eingefrorene Seiten
(gepackt, zusammen 0,3 MB); die von festivalplaner und festileaks sind gekürzt.
Sie ändern sich nicht mehr; ändert sich das Ergebnis, war es der Code.

Für ruhende Quellen liegen selbst geschriebene Seiten bei: der Aufbau wie bei
der Quelle, die Festivals erfunden. Wer jede Nutzung untersagt, dessen Seiten
gehören nicht in ein öffentliches Projekt.

`verzeichnis.json` nennt je Seite Quelle und Adresse, ob sie erfunden ist und
was auf ihr steht. Die Werte sind an der Seite selbst nachgelesen, nicht beim
Leser abgeschrieben.
"""

import json
import re
import warnings
from functools import lru_cache

import pytest

from festivalfinder.kern.geld import betrag, in_euro
from festivalfinder.kern.orte import ist_land
from festivalfinder.kern.text import KNOPFBESCHRIFTUNG, valid_band
from festivalfinder.quellen import alle

from ..conftest import KAPUTT, SEITEN, StillerAbrufer, seite

VERZEICHNIS = json.loads((SEITEN / "verzeichnis.json").read_text(encoding="utf-8"))
#: Die Listen (festivalinfo, festileaks) tragen viele Festivals je Seite;
#: geprüft werden sie in test_eigenheiten.py.
EINZELN = sorted(datei for datei, e in VERZEICHNIS.items() if not e.get("liste"))
LESER = {q.name: q for q in alle()}

#: Zeichen, die man nicht sieht und die trotzdem jeden Vergleich verderben
UNSICHTBAR = re.compile("[\xa0​-‏  ﻿\x00-\x08\x0b-\x1f]")


def aus(datei: str, html: str):
    """Was der Leser der Quelle aus dieser Fassung der Seite macht."""
    eintrag = VERZEICHNIS[datei]
    return LESER[eintrag["quelle"]].lesen(StillerAbrufer(), eintrag["url"], html)


@lru_cache(maxsize=None)
def lesen(datei: str):
    return aus(datei, seite(datei))


@pytest.fixture(scope="module", params=EINZELN)
def gelesen(request):
    f = lesen(request.param)
    assert f is not None, f"{request.param}: keine Daten aus einer ganzen Seite"
    return f


def test_jede_laufende_quelle_hat_eine_echte_probe():
    """Ob ein Leser zur Seite passt, zeigt nur eine echte."""
    echt = {e["quelle"] for e in VERZEICHNIS.values() if not e.get("erfunden")}
    ruhend = {n for n, q in LESER.items() if q.ruht or q.angehalten}
    fehlt = set(LESER) - ruhend - echt
    assert not fehlt, f"ohne echte Probe: {fehlt}"
    # Eine Erinnerung, kein Fehler: Verlangt ein Betreiber, dass Schluss ist,
    # genügt `ruht` oder `angehalten`, und der nächste Lauf lässt seine Einträge
    # weg. Ein roter Test hielte genau diesen Lauf auf.
    if echt & ruhend:
        warnings.warn("Diese Quellen ruhen, ihre echten Probeseiten liegen noch in "
                      f"tests/seiten: {', '.join(sorted(echt & ruhend))}", stacklevel=1)


def test_jede_probeseite_steht_im_verzeichnis():
    """Und die erfundenen sagen es auch selbst, für alle, die sie auspacken."""
    assert {p.name for p in SEITEN.glob("*.html.gz")} == set(VERZEICHNIS)
    for datei, eintrag in VERZEICHNIS.items():
        assert ("<!-- Erfunden:" in seite(datei)) == bool(eintrag.get("erfunden")), datei


def kernwerte(f, band: str | None) -> dict:
    """Woran man ein Festival erkennt. None heißt: Das nennt die Seite nicht."""
    return {
        "name": f.name,
        "von": str(f.von) if f.von else None,
        "bis": str(f.bis) if f.bis else None,
        "stadt": f.stadt or None,
        "land": f.land or None,
        "preis": in_euro(f.preis),
        # „BLVTH" und „Blvth" sind ein Act; das Zusammenführen macht daraus einen
        "acts": len({a.casefold() for a in f.lineup}),
        "band": band if band in f.lineup else None,
        # Manche Seiten nennen Besucher, andere, wie viele hineinpassen
        "groesse": int(f.besucher or getattr(f, "kapazitaet", "") or 0) or None,
        "abgesagt": f.abgesagt,
    }


@pytest.mark.parametrize("datei", EINZELN)
def test_der_leser_findet_was_auf_der_seite_steht(datei):
    """Bis Dezember 2026 fragten die Tests hier nur nach der Form. Ein Leser, der
    Termin, Preis und Lineup verlor, bestand sie alle, bei jeder Seite."""
    eintrag = VERZEICHNIS[datei]
    erwartet = eintrag["erwartet"]
    werte = kernwerte(lesen(datei), erwartet["band"])
    assert {k: werte[k] for k in erwartet} == erwartet
    ohne_soll = set(werte) - set(erwartet)
    assert not ohne_soll or eintrag.get("hinweis"), f"ohne Sollwert, ohne Grund: {ohne_soll}"


@pytest.mark.parametrize("fassung", KAPUTT)
@pytest.mark.parametrize("datei", EINZELN)
def test_aus_einer_kaputten_seite_wird_kein_festival(datei, fassung):
    assert aus(datei, KAPUTT[fassung](seite(datei))) is None


@pytest.mark.parametrize("prozent", (25, 50, 75))
@pytest.mark.parametrize("datei", EINZELN)
def test_was_fehlt_wird_nicht_erfunden(datei, prozent):
    """Bricht eine Seite erst nach dem Datenblatt ab, darf ein Festival daraus
    werden, nur kein anderes. Der letzte Name kann mitten im Wort enden."""
    html, ganz = seite(datei), lesen(datei)
    f = aus(datei, html[:len(html) * prozent // 100])
    if f is None:
        return
    for feld in ("name", "von", "bis", "stadt", "land", "ort", "preis", "besucher",
                 "webseite", "abgesagt"):
        wert = getattr(f, feld)
        assert not wert or wert == getattr(ganz, feld), feld
    assert set(f.lineup[:-1]) <= set(ganz.lineup)


class TestJederFund:
    def test_name_ist_sauber(self, gelesen):
        name = gelesen.name
        assert name.strip() == name and name
        assert not re.match(r"^\d+\.\s", name), "Zählnummer im Namen"
        assert not re.search(r"\b(19|20)\d{2}$", name), "Jahr im Namen"
        assert not UNSICHTBAR.search(name), "unsichtbares Zeichen im Namen"

    def test_land_ist_ein_land(self, gelesen):
        assert not gelesen.land or ist_land(gelesen.land)

    def test_termin_ist_ein_datum_oder_keiner(self, gelesen):
        if gelesen.von and gelesen.bis:
            assert gelesen.bis >= gelesen.von, "Ende vor Anfang"

    def test_jahr_passt_zum_termin(self, gelesen):
        if gelesen.von:
            assert gelesen.jahr == str(gelesen.von.year)

    def test_preis_nennt_eine_zahl_oder_freien_eintritt(self, gelesen):
        if gelesen.preis:
            assert re.search(r"[1-9]", gelesen.preis) or \
                re.search(r"(?i)frei|kostenlos|gratis", gelesen.preis)

    def test_besucherzahl_ist_plausibel(self, gelesen):
        if gelesen.besucher:
            assert gelesen.besucher.isdigit()
            assert 10 <= int(gelesen.besucher) <= 5_000_000

    def test_spielstaette_ist_keine_knopfbeschriftung(self, gelesen):
        assert not gelesen.ort or not KNOPFBESCHRIFTUNG.match(gelesen.ort)

    def test_koordinate_ist_vollstaendig_oder_gar_nicht(self, gelesen):
        assert (gelesen.lat is None) == (gelesen.lon is None)

    def test_jeder_act_ist_ein_bandname(self, gelesen):
        for act in gelesen.lineup:
            assert valid_band(act), f"kein Bandname: {act!r}"

    def test_kein_act_steht_zweimal(self, gelesen):
        assert len(set(gelesen.lineup)) == len(gelesen.lineup)

    def test_webseite_ist_eine_adresse(self, gelesen):
        assert not gelesen.webseite or gelesen.webseite.startswith("http")


def test_preise_der_echten_seiten_sind_lesbar():
    """„8.900.00" hat float() einmal eine Ausnahme entlockt — und der Aufrufer
    verwarf daraufhin das ganze Festival."""
    for datei in EINZELN:
        f = lesen(datei)
        if f and f.preis and re.search(r"\d", f.preis):
            assert betrag(f.preis) is not None or "frei" in f.preis.lower()
