"""Merkliste, gemerkte Suchen, Sprache und Hilfe: was ohne Browser zu prüfen ist.

Wie sich die Seite verhält, zeigt nur ein Browser. Hier stehen die Stellen, an
denen ein harmlos aussehender Handgriff einen alten Fehler zurückholt.
"""

import re

from .test_aufbau import SEITE
from .test_rechtstexte import DATENSCHUTZ, skript
from .test_sprachdatei import texte


def rumpf(datei: str, beginn: str) -> str:
    """Was in den geschweiften Klammern steht, die mit `beginn` aufgehen."""
    teile = skript(datei).split(beginn)
    assert len(teile) == 2, f"{datei}: „{beginn}“ kommt {len(teile) - 1}-mal vor"
    tiefe = 1
    for n, zeichen in enumerate(teile[1]):
        tiefe += (zeichen == "{") - (zeichen == "}")
        if not tiefe:
            return teile[1][:n]
    raise AssertionError(f"{datei}: „{beginn}“ geht nicht zu")


class TestMerkliste:
    def test_ein_zweiter_tab_liest_nur(self):
        """Kannten zwei Tabs verschiedene Termine, schrieb jeder seine Fassung
        zurück und weckte damit den anderen: über 13.000 Ereignisse in drei
        Sekunden, bis man einen schloss."""
        lauscher = rumpf("merkliste.js", "addEventListener('storage', (ev) => {")
        assert "laden();" in lauscher
        assert "sichern(" not in lauscher + rumpf("merkliste.js", "function laden() {")

    def test_nach_einem_anderen_wohnort_stimmen_die_kilometer(self):
        """Die Merkliste nannte weiter die Entfernung vom vorigen Ort. Neu
        gezeichnet wird vor dem frühen Ausstieg: Solange noch Fragen offen sind,
        gibt es keine Trefferliste, aber schon eine Merkliste."""
        zeichnen = rumpf("liste.js", "function zeichnen() {")
        assert 0 < zeichnen.find("FF.merkliste.nachziehen();") < zeichnen.find("return;")


class TestNeuerTag:
    def test_ohne_speicher_bleibt_die_merkliste(self):
        """Am nächsten Tag lädt die Seite neu. Im privaten Fenster war die
        Merkliste danach leer, obwohl die Seite versprach, sie gelte, solange
        sie offen ist."""
        assert "if (FF.merkliste.nurHier()) return;" in rumpf("start.js", "function neuerTag() {")
        assert "nurHier = () => speicherFehlt && liste.length > 0;" in skript("merkliste.js")

    def test_ein_link_im_adressfeld_gilt_nicht_noch_einmal(self):
        """Ohne Speicher bleibt der Such-Link im Adressfeld. Nach dem Neuladen
        ersetzte er alles, was man an der Suche geändert hatte."""
        assert "FF.wunsch.start(weiter);" in rumpf("start.js", "function init() {")
        assert "if (!weiter) geteiltesUebernehmen();" in rumpf("wunsch.js", "function start(weiter) {")


class TestGemerkteSuchen:
    def test_gelesen_meint_die_geladenen_daten(self):
        """Wer „gelesen" klickte, bevor der Lauf vom Montag auf dem Gerät war,
        bekam ihn nie gemeldet: 834 neue Festivals am 21. Dezember 2026."""
        # Merken, Link öffnen und „gelesen": überall steht beides zusammen
        tage = re.findall(r"\bgesehen(?:: | = )FF\.heute\(\)(.{0,60})", skript("wunsch.js"), re.S)
        assert len(tage) == 3 and all("rueckstand" in danach for danach in tage)
        assert "const seit = bekanntBis(eintrag);" in rumpf("wunsch.js", "function treffer(eintrag) {")

    def test_eine_andere_schreibweise_ist_dieselbe_band(self):
        """Aus „Idles" wurde „IDLES", und die gemerkte Suche zeigte alle 1.481
        Festivals mit Lineup statt der mit dieser Band."""
        assert "FF.fold(name)" in rumpf("wunsch.js", "function bandFinden(name) {")
        assert "bandFinden(name)" in rumpf("wunsch.js", "function auspacken(roh) {")

    def test_eine_verschwundene_band_wird_genannt(self):
        treffer = rumpf("wunsch.js", "function treffer(eintrag) {")
        assert "!f.bands.auswahl.size && f.bands.weg.length) return [];" in treffer
        assert skript("wunsch.js").count("wegText(weg)") == 2, "beim Öffnen und beim Such-Link"

    def test_ein_link_gilt_auch_ohne_speicher(self):
        """Im privaten Fenster brach das Öffnen ab, bevor der Filter galt. Da
        stand dann die leere Startseite, als wäre der Link kaputt."""
        oeffnen = rumpf("wunsch.js", "function geteiltesUebernehmen() {")
        assert "anwenden(geteilt);" in oeffnen and "verfuegbar()" not in oeffnen
        assert "linkMeldung = {" in oeffnen, "die Seite sagt nicht, was der Link getan hat"
        assert "if (gemerkt) history.replaceState(" in oeffnen, \
            "nicht gemerkt: Der Link muss im Adressfeld stehen bleiben"

    def test_ein_abgeschnittener_link_wird_genannt(self):
        """Manche Programme kürzen lange Adressen. Wer so einen Link öffnete,
        sah ohne ein Wort die leere Startseite."""
        uebernehmen = rumpf("wunsch.js", "function geteiltesUebernehmen() {")
        assert "$('link-kaputt').hidden = !!geteilt || !linkKaputt();" in uebernehmen
        assert "/[#&][lm]=/" in rumpf("wunsch.js", "function linkKaputt() {")
        # Vor der ersten Frage: Die Trefferliste gibt es da noch nicht
        assert 0 < SEITE.index('id="link-kaputt"') < SEITE.index('id="s-ort"')
        # Die Merkliste liest ihren Link zuerst. Was sie nicht versteht, lässt
        # sie im Adressfeld stehen.
        merkliste = rumpf("merkliste.js", "function geteiltesUebernehmen() {")
        assert (merkliste.index("if (!Array.isArray(geteilt)) return;")
                < merkliste.index("history.replaceState("))

    def test_statt_des_merkens_gibt_es_den_link(self):
        """Die Seite riet zum Link und bot ihn dort nicht an."""
        unten = rumpf("wunsch.js", "function hinweiseZeichnen() {")
        assert "linkTeil(" in unten and "filter: einpacken()" in unten

    def test_der_wohnort_steht_vor_dem_kopieren_da(self):
        """Im Link steht der Wohnort, bei einer Adresse samt Hausnummer."""
        teilen = rumpf("wunsch.js", "function linkTeil(holen) {")
        assert 0 < teilen.find("lists.linkHome") < teilen.find("writeText(")
        ohne = rumpf("wunsch.js", "function alsLink(eintrag, ohneOrt = false) {")
        assert "home: null" in ohne and "an: false, bis: null" in ohne

    def test_eine_preisgrenze_behaelt_ihre_waehrung(self):
        """Der nächste Wohnort machte aus „bis 1.500 kr" ein „bis 1.500 €"."""
        assert "state.preis.gewaehlt = true" in rumpf("wunsch.js", "function anwenden(eintrag) {")

    def test_die_meldung_folgt_der_sprache(self):
        """„Gemerkt als …" blieb nach einem Sprachwechsel deutsch stehen."""
        assert "textContent" not in rumpf("wunsch.js", "function speichern() {")


class TestKopfUndHilfe:
    def test_unbekannte_browsersprachen_bekommen_englisch(self):
        """Dänische und japanische Browser bekamen Deutsch, und Filipino („fil")
        bekam Finnisch, weil nur die ersten zwei Buchstaben zählten."""
        start = rumpf("sprache.js", "function startSprache() {")
        assert "navigator.languages" in start and start.rstrip().endswith("return 'en';")
        assert "slice(" not in start, "verglichen wird das ganze Kürzel vor dem Bindestrich"
        assert "FF.t('app.noData')" in skript("daten.js"), \
            "die Meldung ohne Daten sucht sich ihre Sprache wieder selbst"

    def test_ohne_javascript_sagt_die_seite_was_fehlt(self):
        """Jeder Knopf hängt an einem Skript. Ohne Skripte stand die Seite da,
        als wäre sie kaputt."""
        hinweis = re.search(r"<noscript>(.*?)</noscript>", SEITE, re.S)
        assert hinweis and hinweis[1].count("JavaScript") == 2 and '<span lang="en">' in hinweis[1]

    def test_ein_hilfetext_bleibt_im_bild(self):
        """Am unteren Rand ragte er hinaus, und jedes Rollen schloss ihn. Am
        Telefon führt aber nur das Fragezeichen zum Text."""
        hilfe = rumpf("oberflaeche.js", "function hilfe() {")
        assert "box.offsetHeight" in hilfe and "window.visualViewport" in hilfe
        assert not re.search(r"'(scroll|resize)', schliessen", hilfe)


def test_die_knoepfe_aus_dem_datenschutztext_gibt_es():
    """Der Text nennt drei Knöpfe beim Namen. Wer einen umbenennt, macht den
    Text falsch."""
    for wort, schluessel in {"Löschen": "lists.delete", "Link kopieren": "lists.share",
                             "In den Kalender": "fav.calendar"}.items():
        assert f"„{wort}“" in DATENSCHUTZ, f"„{wort}“ steht nicht mehr im Text"
        assert texte()[schluessel]["de"].startswith(wort), \
            f"{schluessel} heißt nicht mehr „{wort}“: Datenschutztext nachziehen"
