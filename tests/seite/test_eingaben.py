"""Was jemand eintippt: Ort, Datum, Grenzen. Und was die Seite daraus macht.

Python führt kein JavaScript aus. Hier steht deshalb nur, was sich am Text
festmachen lässt und schon einmal falsch war.
"""

import re

from festivalfinder.pfade import SITE

SEITE = (SITE / "index.html").read_text(encoding="utf-8")
STIL = (SITE / "style.css").read_text(encoding="utf-8")
#: Ohne Kommentare: Die nennen gern, was der Code gerade nicht mehr tut
JS = {p.name: re.sub(r"/\*.*?\*/|(?<!:)//[^\n]*", "", p.read_text(encoding="utf-8"), flags=re.S)
      for p in (SITE / "js").glob("*.js")}


def feld(name):
    """Das öffnende Tag des Elements mit dieser Kennung."""
    m = re.search(rf'<[a-z]+[^>]*\sid="{name}"[^>]*>', SEITE)
    assert m, f"#{name} fehlt in index.html"
    return m.group(0)


def rumpf(datei, name):
    """Was in einer Funktion steht: bis zur Klammer in derselben Einrückung."""
    m = re.search(rf"^( *)(?:async )?function {name}\(.*?\n(.*?)^\1\}}", JS[datei], re.S | re.M)
    assert m, f"{datei}: Funktion {name} fehlt"
    return m.group(2)


def text(schluessel):
    """Der deutsche Wortlaut eines Schlüssels."""
    return re.search(rf"'{re.escape(schluessel)}': \{{\s*de: '([^']*)'", JS["i18n.js"]).group(1)


class TestSprachwechsel:
    def test_meldungen_folgen_der_sprache(self):
        """Wer die Sprache wechselte, las „Earlier than 01.08.2025", und unter
        der Rückmeldung blieb der deutsche Satz stehen."""
        assert "FF.datum(" not in rumpf("start.js", "zeitRichten"), "das Datum steht fertig in der Meldung"
        assert "FF.datum(tag)" in rumpf("start.js", "datumsHinweis")
        wechsel = re.search(r"FF\.auswahlBauen\(\(\) => \{(.*?)\n    \}\);", JS["start.js"], re.S).group(1)
        assert "FF.oberflaeche.meldungZeichnen();" in wechsel
        assert "textContent" not in rumpf("oberflaeche.js", "rueckmeldung")


class TestZurueck:
    def test_der_browser_fuellt_keine_filter_zurueck(self):
        """Kommt jemand mit „Zurück" wieder und lädt der Browser die Seite dabei
        neu, setzt er die alten Eingaben in die Felder, ohne es zu melden. Da
        stand „bis 30.09.2027", gesucht wurde ohne Ende."""
        kette = SEITE[SEITE.index('data-schritt="zeit"'):SEITE.index('id="merken"')]
        felder = re.findall(r"<(?:input|select)[^>]*>", kette) + [feld("lang")]
        assert len(felder) == 18
        ohne = [f for f in felder if 'autocomplete="off"' not in f]
        assert not ohne, f"füllt der Browser selbst wieder aus: {ohne}"


class TestOrtssuche:
    def test_openstreetmap_erst_auf_knopfdruck(self):
        """Die Eingabe geht dabei an einen fremden Dienst. Früher fragte die
        Seite von selbst, auch wenn nur ihr eigenes Verzeichnis nicht ankam."""
        suche = JS["wohnort.js"]
        assert suche.count("nominatim(") == 1, "nominatim wird im Modul selbst aufgerufen"
        assert suche.count("fetch(") == 1, "noch eine Anfrage in wohnort.js"
        stellen = [z for name, inhalt in JS.items() if name != "wohnort.js"
                   for z in inhalt.splitlines() if "wohnortDraussen" in z]
        assert len(stellen) == 1 and "$('osm-suchen').addEventListener('click'" in stellen[0], stellen

    def test_inseln_heissen_nach_ihrem_groessten_ort(self):
        """Das Verzeichnis kennt Westerland, aber nicht Sylt. Wer „Sylt" eingab,
        bekam ohne Nachfrage ein Dorf in Bangladesch, 7.364 km entfernt."""
        tafel = re.search(r"const AUCH_GENANNT = \{(.*?)\n  \};", JS["wohnort.js"], re.S).group(1)
        for ort, insel in (("Westerland", "Sylt"), ("'Bergen auf Rügen'", "Rügen"),
                           ("'Wyk auf Föhr'", "Föhr"), ("Palma", "Mallorca"),
                           ("Amsterdam", "Holland"), ("Sitten", "Sion, Wallis")):
            assert f"{ort}: '{insel}" in tafel, insel

    def test_ein_verspaetetes_ergebnis_zaehlt_nicht(self):
        """Das große Verzeichnis lädt sekundenlang. Wer inzwischen „Hamburg"
        suchte, rechnete danach ab dem Ort davor."""
        start = JS["start.js"]
        assert re.search(r"await suchen\(eingabe\);\s*if \(nr !== suchNr\) return;", start)
        # Neue Eingabe und gemerkte Suche, „Ohne Wohnort weiter"
        assert "suchNr++" in rumpf("start.js", "ortRuht")
        assert "$('home').addEventListener('input', ortRuht)" in start
        assert "ortRuht()" in rumpf("start.js", "formularZeigen")
        ohne = re.search(r"\$\('ort-skip'\)\.addEventListener\('click', \(\) => \{(.*?)\n    \}\);",
                         start, re.S)
        assert "suchNr++" in ohne.group(1)

    def test_ein_aussetzer_gilt_nicht_fuer_immer(self):
        """Kam ein Verzeichnis nicht an, blieb es bis zum Neuladen der Seite
        weg, und jede Suche danach hieß „nicht gefunden"."""
        assert "if (!inhalt) geoVersprechen = null;" in rumpf("daten.js", "geo")
        assert "if (!inhalt) delete geladen[datei];" in rumpf("wohnort.js", "nachladen")


class TestDatum:
    def test_beim_tippen_bleibt_das_feld_in_ruhe(self):
        """Nach der ersten Ziffer des Jahres meldet der Browser den 08.08.0002.
        Wer da schon etwas ins Feld schreibt, nimmt dem Tippenden das Datum
        weg: Aus „bis 08.08.2027" wurde ein leeres Feld."""
        beim_tippen, danach = rumpf("start.js", "datumsfeld").split("'blur'")
        assert ".value =" not in beim_tippen
        assert "if (unfertig(el)) return;" in beim_tippen
        assert "zeitRichten(" in danach

    def test_die_hilfe_sagt_was_der_filter_tut(self):
        """Gezeigt wird, was in den Zeitraum hineinreicht. Die Texte sprachen
        von Festivals, die darin beginnen."""
        assert "hineinreichen" in text("date.help")
        for schluessel in ("date.from", "date.to"):
            assert not re.search("Start|eginn", text(schluessel)), text(schluessel)


class TestGrenzen:
    def test_zahlen_stehen_in_textfeldern(self):
        """Ein Feld vom Typ „number" las „1.000" als 1 und „1 000" als nichts,
        und das Skript erfuhr nicht einmal, was dastand."""
        for name in ("km-bis", "preis-bis"):
            assert 'type="text"' in feld(name), feld(name)
            assert 'inputmode="decimal"' in feld(name), "am Handy fehlt die Zifferntastatur"

    def test_unlesbares_steht_unter_dem_feld(self):
        """„-5" hob die Grenze auf, ohne dass es jemand erfuhr."""
        for name, meldung in (("km-bis", "km-hint"), ("preis-bis", "preis-fehler")):
            assert re.search(rf'aria-describedby="[^"]*\b{meldung}\b', feld(name)), feld(name)
            assert f"grenzeLesen($('{name}'), $('{meldung}')" in JS["start.js"]

    def test_ohne_wohnort_keine_entfernung(self):
        """Der Satz, der es erklärt, stand schon da, aber nichts zeigte ihn an:
        „bis 200 km" galt als Filter und filterte nichts."""
        kette = rumpf("kette.js", "zeichnen")
        assert "$('entfernung-ohne-ort').hidden = !!state.home" in kette
        assert re.search(r'data-wahl="entfernung"\]\[data-wert="ja"\]\'\)\.disabled = !state\.home', kette)


class TestFuehrung:
    def test_hinweise_werden_vorgelesen(self):
        """Ein Satz, der unter einem Feld auftaucht, ist für Vorleseprogramme
        sonst nicht da."""
        for name in ("home-status", "date-hint", "km-hint", "preis-fehler", "ansage"):
            assert 'role="status"' in feld(name), name

    def test_ob_die_seite_gleitet_sagt_der_stil(self):
        """`behavior: 'smooth'` im Skript gleitet auch bei denen, die sich
        Bewegung verbeten haben. Ohne die Angabe gilt `scroll-behavior`, und
        dafür steht die Ausnahme im Stil."""
        for name, inhalt in JS.items():
            assert "'smooth'" not in inhalt, name
        ausnahme = STIL.split("@media (prefers-reduced-motion: reduce)")[1]
        assert "scroll-behavior: auto" in ausnahme[:200]

    def test_ein_neuer_tag_faellt_auf(self):
        """Als App bleibt die Seite tagelang geladen: Am Sonntag galt noch als
        kommend, was am Freitag zu Ende ging. Die Antworten gehen beim
        Neuladen mit, liegen bleibt davon nichts."""
        assert "addEventListener('visibilitychange', neuerTag)" in JS["start.js"]
        neu_laden = rumpf("start.js", "neuerTag")
        assert "FF.heute() === heute" in neu_laden
        assert "location.reload()" in neu_laden
        assert "Storage" not in neu_laden
        assert "history.replaceState(null, '')" in rumpf("start.js", "uebergabeAnnehmen")
