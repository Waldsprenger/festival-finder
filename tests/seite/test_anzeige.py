"""Was Filter, Trefferliste und Landkarte zeigen.

Vieles davon fällt auf Deutsch, am Rechner und mit guten Augen nicht auf: ein
Satz, den zwölf Sprachen nur deutsch bekamen, ein Land als Kürzel, ein
Hinweistext, der im Hintergrund verschwindet. Python kann die Skripte nicht
ausführen, aber was am Text der Dateien zu sehen ist, hält diese Datei fest.
"""

import re

from festivalfinder.pfade import SITE

from .test_aufbau import JS, SEITE
from .test_sprachdatei import texte

STIL = re.sub(r"/\*.*?\*/", "", (SITE / "style.css").read_text(encoding="utf-8"), flags=re.S)

#: Die Farben der Seite: Name -> „#rrggbb"
FARBEN = dict(re.findall(r"--(\w+):\s*(#[0-9a-f]{6});", STIL))


def regel(auswahl: str) -> str:
    """Was die Stildatei für genau diese Auswahl festlegt."""
    m = re.search(rf"(?m)^{re.escape(auswahl)} \{{(.*?)\}}", STIL, re.S)
    assert m, f"style.css: keine Regel für {auswahl}"
    return m.group(1)


def kontrast(a: str, b: str) -> float:
    """Kontrast zweier Farben nach WCAG, von 1 (gleich) bis 21."""
    def helligkeit(farbe: str) -> float:
        stufen = [int(farbe[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4 for s in stufen)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    dunkel, hell = sorted((helligkeit(a), helligkeit(b)))
    return (hell + 0.05) / (dunkel + 0.05)


class TestFarben:
    def test_text_und_feldraender_heben_sich_ab(self):
        """4,5:1 für Text, 3:1 für den Rand eines Eingabefelds. Der Rand hatte
        1,3:1: In der Sonne war nicht zu sehen, wo man tippen kann."""
        for grund in ("bg", "bg2", "panel"):
            for schrift in ("fg", "ruhig", "mut"):
                wert = kontrast(FARBEN[schrift], FARBEN[grund])
                assert wert >= 4.5, f"--{schrift} auf --{grund}: {wert:.2f}"
            wert = kontrast(FARBEN["feld"], FARBEN[grund])
            assert wert >= 3, f"--feld auf --{grund}: {wert:.2f}"
        knopf = re.search(r"#[0-9a-f]{6}", regel("button:hover")).group()
        assert kontrast("#ffffff", knopf) >= 4.5, "Schrift auf dem Knopf unter dem Zeiger"

    def test_was_zuruecktritt_bleibt_lesbar(self):
        """Deckkraft nimmt allem im Kasten den Kontrast, auch der Marke
        „Abgesagt" und der Kurzzeile, die sagt, was gerade gilt."""
        blass = [auswahl.strip() for auswahl, inhalt in re.findall(r"([^{}]+)\{([^{}]*)\}", STIL)
                 if re.search(r"\.(?:cancelled|erledigt|blass)\b", auswahl) and "opacity" in inhalt]
        assert not blass, f"mit Deckkraft statt Farbe: {blass}"

    def test_der_browser_weiss_dass_die_seite_dunkel_ist(self):
        """Sonst malt er das Kalendersymbol im Datumsfeld schwarz auf schwarz."""
        assert "color-scheme: dark" in regel(":root")


class TestKarte:
    def test_ein_finger_rollt_die_seite(self):
        """karte.js behandelt nur zwei Finger. Mit `touch-action: none` tat ein
        Finger über der Karte gar nichts, und die Seite wirkte eingefroren."""
        assert "touch-action: pan-x pan-y" in regel(".map-wrap canvas")

    def test_sie_bekommt_alle_treffer(self):
        """Mit den ersten 300 stand unter der Karte „300 Festivals im Bereich",
        wo 1.144 passten, und der Rand blieb leer."""
        aufruf = re.search(r"KARTE\.setzePins\(.*?\n    \S", JS["js/liste.js"], re.S).group()
        assert "slice(" not in aufruf and "treffer.length" in aufruf

    def test_vor_dem_sprung_zum_eintrag_sind_alle_hoehen_echt(self):
        """Karten außerhalb des Bildes haben nur eine geschätzte Höhe. Unterwegs
        schrumpften sie, und der Klick auf einen Punkt der Landkarte endete
        2.000 Pixel hinter dem Eintrag."""
        zeigen = re.search(r"function eintragZeigen\(.*?\n  \}", JS["js/liste.js"], re.S).group()
        klasse = re.search(r"classList\.add\('(\w+)'\)", zeigen)
        assert klasse and "content-visibility: visible" in regel(f".{klasse.group(1)} .fest")


class TestSprachen:
    def test_die_fusszeile_steht_nirgends_nur_auf_deutsch(self):
        """„Alle Angaben ohne Gewähr" lasen zwölf Sprachen auf Deutsch. Ohne
        Übersetzung stehen darf nur, was überall gleich heißt."""
        rest = re.search(r"<footer.*?</footer>", SEITE, re.S).group()
        rest = re.sub(r"<!--.*?-->", "", rest, flags=re.S)
        rest = re.sub(r'<(\w+)[^>]*\sdata-i18n="[^"]+"[^>]*>.*?</\1>', "", rest, flags=re.S)
        rest = re.sub(r'<a href="https://[^>]*>.*?</a>', "", rest, flags=re.S)       # Namen
        rest = re.sub(r"<[^>]+>|\(CC BY 4\.0\)|[\s,.]", "", rest)
        assert not rest, f"nur auf Deutsch: {rest}"

    def test_laender_stehen_ausgeschrieben(self):
        """„London, CA" ist Kanada und liest sich wie Kalifornien."""
        roh = [f"{name}: {zeile.strip()}" for name, inhalt in JS.items()
               for zeile in inhalt.splitlines()
               if re.search(r"(?:\[SPALTE\.LAND\]|\be\.l)\]\.filter\(", zeile)]
        assert not roh, f"Land als Kürzel: {roh}"

    def test_hinter_einem_kroatischen_datum_steht_kein_zweiter_punkt(self):
        """Es endet schon auf einen: „14. pro 2026." """
        doppelt = {k: v["hr"] for k, v in texte().items()
                   if re.search(r"\{(?:datum|von|bis|stand|liste)\}\.", v["hr"])
                   and not k.startswith("s4.")}             # dort ist {bis} ein Betrag
        assert not doppelt

    def test_polnisch_tschechisch_kroatisch_zaehlen_richtig(self):
        """Dort hängt das Hauptwort an der Zahl: „2 festiwale", aber „5
        festiwali". Ein Text kennt nur eine Form, also steht die Zahl hinter
        einem Doppelpunkt oder in Klammern: „festiwale: 2"."""
        immer_viele = {"bands.hintMin",             # alle Acts der Datenbank
                       "lists.full", "fav.full",    # feste Höchstzahlen
                       "bands.more"}                # „von 81 Treffern", nie weniger
        falsch = [f"{schluessel}/{sprache}: {werte[sprache]}"
                  for schluessel, werte in texte().items() for sprache in ("pl", "cs", "hr")
                  if schluessel.split(".")[0] in ("s5", "s6", "bands", "genre", "res", "map",
                                                  "lineupUnknown", "lists", "fav", "footer")
                  and schluessel not in immer_viele
                  and re.search(r"\{(?:n|f|a|rest)\} (?!z |od )\w", werte[sprache])]
        assert not falsch, "\n".join(falsch)


class TestZahlen:
    def test_hilfetexte_bekommen_ihre_zahlen(self):
        """Sonst stünde „{ohneTermin}" mit geschweiften Klammern auf der Seite.
        Zahlen trägt sprache.js nur in Texte und Titel ein."""
        tabelle = texte()
        gegeben = set(re.findall(r"^      (\w+): ", re.search(
            r"function hilfszahlen\(\) \{(.*?)\n  \}", JS["js/sprache.js"], re.S).group(1), re.M))
        assert "ohnePreis" in gegeben, "hilfszahlen() sieht anders aus als gedacht"
        offen = []
        for art, schluessel in re.findall(r'data-i18n(-\w+)?="([\w.]+)"', SEITE):
            if schluessel == "bands.placeholder":       # drei Bandnamen, setzt auswahl.js ein
                continue
            noetig = set(re.findall(r"\{(\w+)\}", tabelle[schluessel]["de"]))
            if noetig - (gegeben if art in ("", "-title") else set()):
                offen.append(f"{schluessel}{art}: {noetig}")
        assert not offen, f"niemand trägt sie ein: {offen}"

    def test_die_waehrungen_kommen_mit_den_daten(self):
        """Zwei feste Listen im Skript kannten neun Währungen. Ein Preis in
        einer zehnten stand unerkannt da, und wählen ließ sie sich nicht."""
        assert "D.kurse" in JS["js/zustand.js"] and "FF.D.kurse" in JS["js/text.js"]
        fest = re.compile(r"\bCHF\b.*\bSEK\b|\bSEK\b.*\bCHF\b")
        for name in ("js/zustand.js", "js/text.js"):
            zeilen = [z for z in JS[name].splitlines() if fest.search(z)]
            assert not zeilen, f"{name}: {zeilen}"

    def test_die_preisgrenze_schliesst_ihren_preis_ein(self):
        """60 £ stehen als 70,20 € in den Daten, die Grenze „bis 60 £" ergibt
        70,19999999999999 €: Jedes sechste Festival fiel bei seinem eigenen
        Preis heraus."""
        assert "wert <= nachEuro(p.bis, p.waehrung) + 0.01" in JS["js/zustand.js"]


class TestStehenbleiben:
    """Nach einem Klick baut liste.js Karten neu. Wo jemand gerade war, darf
    dabei nicht verloren gehen."""

    def test_ein_langes_lineup_bleibt_an_seiner_stelle(self):
        """Am Telefon rollt das Lineup in sich. Nach dem Antippen einer Band
        stand es wieder am Anfang, die Band war bei 556 Acts weit weg."""
        liste = JS["js/liste.js"]
        assert re.search(r"\.lineup \.all \{[^}]*overflow-y: auto", STIL), "rollt nicht mehr"
        gemerkt = liste.index("const gerollt = vorher ? vorher.closest('.all').scrollTop : 0;")
        neu_gebaut = liste.index("FF.bandUmschalten(b);")
        zurueck = liste.index("nachher.closest('.all').scrollTop = gerollt;")
        assert gemerkt < neu_gebaut < zurueck < liste.index("nachher.focus({ preventScroll: true });")

    def test_nach_weitere_anzeigen_geht_es_bei_den_neuen_karten_weiter(self):
        """Der Knopf verschwindet beim Klick. Wer mit der Tastatur blättert,
        stand danach wieder am Anfang der Seite."""
        klick = JS["js/liste.js"].split("t('res.showMore', { rest })")[1].split("li.append(btn);")[0]
        assert klick.index("const erster = treffer[gezeigt];") < klick.index("nachlegen();")
        assert "$(erster.eintragId).querySelector('button.merk').focus(" in klick

    def test_die_sortierung_ist_am_telefon_zu_lesen(self):
        """Neben Beschriftung, Fragezeichen und Kartenknopf blieb der Auswahl
        auf 360 Pixeln nur der Pfeil. Jetzt steht die Beschriftung darüber."""
        schmal = [inhalt for auswahl, inhalt in re.findall(r"(?m)^  (\.sort-row \w+) \{([^}]*)\}", STIL)
                  if auswahl in (".sort-row label", ".sort-row select")]
        assert any("flex: 1 0 100%" in x for x in schmal)
        assert any("flex: 1 1 11rem" in x for x in schmal)


def test_der_satz_ueber_der_liste_nennt_nur_was_filtert():
    """„Ja" beim Preis, aber keine Grenze: Es fiel nichts weg, und trotzdem
    stand da „Gefiltert wird nach Zeitraum und Preis"."""
    zeilen = JS["js/liste.js"].splitlines()
    for schluessel, noetig in (("critRadius", ("e.bis !== null", "!e.ohneKoordinate")),
                               ("critPrice", ("p.bis !== null", "!p.ohnePreis"))):
        zeile = next(z for z in zeilen if f"filter.{schluessel}" in z)
        assert all(n in zeile for n in noetig), zeile


def test_der_haken_fuer_unbekannte_lineups_bleibt_gemerkt():
    """Beim Merken, beim Auspacken und beim Öffnen einer Suche. Ältere Suchen
    kennen ihn nicht: Für sie gilt „aus", wie damals."""
    wunsch = JS["js/wunsch.js"]
    for stelle in ("ohneLineup: state.bands.ohneLineup", "ohneLineup: !!b.ohneLineup",
                   "state.bands.ohneLineup = f.bands.ohneLineup"):
        assert stelle in wunsch, stelle
