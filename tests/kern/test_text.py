"""Namen und Schlüssel.

Jeder Fall hier stand einmal falsch in den Daten — die Tests halten fest,
warum die Regel so aussieht, wie sie aussieht.
"""

import json

import pytest

from festivalfinder.kern.text import (FESTIVAL_ALIAS, Kuerzel, band_key, bandname,
                                      canonical_band, city_key, clean, einzelne,
                                      festival_key, festival_name, fold,
                                      genres_vereinen, jahr_im_namen, plz_und_stadt,
                                      besucherzahl, valid_band)


class TestFold:
    def test_umlaute_und_akzente_verschwinden(self):
        assert fold("Züri West") == fold("Zuri West") == "zuri west"
        assert fold("Björk") == "bjork"

    def test_nordische_buchstaben(self):
        # NFKD zerlegt diese nicht, ohne Ersatz fielen sie ersatzlos weg
        assert fold("Sørdfest") == "sordfest"
        assert fold("Aħna") == "ahna"
        assert fold("Straße") == "strasse"

    def test_artikel_am_anfang_faellt_weg(self):
        assert fold("The Butcher Sisters") == fold("Butcher Sisters")
        assert fold("Die Toten Hosen") == fold("Toten Hosen")

    def test_und_zeichen_vereinheitlicht(self):
        assert fold("Rock & Roll") == fold("Rock and Roll") == fold("Rock + Roll")

    def test_zusatz_am_ende_faellt_weg(self):
        assert fold("Powerwolf Live") == "powerwolf"
        assert fold("Deichkind DJ Set") == "deichkind"

    def test_andere_schriften_behalten_ihren_namen(self):
        # „[^a-z0-9]" ließ von kyrillischen Namen nichts übrig: Der Act galt
        # als namenlos und fiel aus jedem Lineup.
        assert fold("Мумий Тролль") == "мумии тролль"
        assert fold("Ελλάδα") == "ελλαδα"

    def test_griechischer_name_faellt_nicht_auf_band_zusammen(self):
        assert fold("Ελλάδα Band") != fold("Καλημέρα Band")

    @pytest.mark.parametrize("name,erwartet", [
        ("AC/DC", "ac dc"), ("Sigur Rós", "sigur ros"),
        ("Małgorzata", "malgorzata"), ("!!!", ""),
        ("Motörhead", "motorhead"), ("P!nk", "p nk"),
    ])
    def test_lateinische_namen_bleiben_wie_sie_waren(self, name, erwartet):
        assert fold(name) == erwartet

    def test_die_regeln_stehen_in_der_datei(self):
        """Sie reisen mit in die Webseite; ohne sie liefen beide auseinander."""
        from festivalfinder.kern.text import REGELN
        assert REGELN["verbinder"] and REGELN["artikel"] and REGELN["sonderzeichen"]


class TestEntschluesseln:
    """HTML-Ersatzschreibweisen aus Datenblättern.

    Im Fließtext nimmt der Parser sie einem ab, im JSON-Datenblatt nicht:
    „Shaq&#8217;s Fun House" und „Larry &amp; Joe" standen so auf 236 Karten.
    """

    @pytest.mark.parametrize("roh,erwartet", [
        ("Shaq&#8217;s Fun House", "Shaq’s Fun House"),
        ("Larry &amp; Joe", "Larry & Joe"),
        ("Moon Palace Golf &#038; Spa", "Moon Palace Golf & Spa"),
        ("VVV &#91;Trippin&#39;you&#93;", "VVV [Trippin'you]"),
        ("ganz normal", "ganz normal"),
        ("", ""),
    ])
    def test_entschluesselt(self, roh, erwartet):
        assert clean(roh) == erwartet

    def test_bandnamen_finden_dadurch_zusammen(self):
        assert band_key("Larry &amp; Joe") == band_key("Larry & Joe")

    def test_glaettet_umbrueche(self):
        assert clean("  Rock \n  am   Ring ") == "Rock am Ring"
        assert clean(None) == ""

    def test_ein_halbes_emoji_faellt_weg(self):
        """Kürzt eine Quelle einen Titel mitten im Emoji, steht im Datenblatt
        „\\ud83c". Damit ließ sich der ganze Bestand nicht mehr schreiben."""
        name = clean(json.loads('"Rock am See \\ud83c"'))
        assert name == "Rock am See"
        assert clean(json.loads('"Rock \\ud83c\\udfb8"')) == "Rock 🎸"

    @pytest.mark.parametrize("roh,erwartet", [
        ("Nata\x9aa Grujović", "Nataša Grujović"),
        ("Jelena Popr\x9ean", "Jelena Popržan"),
        ("Katastrophen\x96Kommando", "Katastrophen–Kommando"),
        ("Spencer Cullum\x92s Coin Collection", "Spencer Cullum’s Coin Collection"),
        ("Santa \x8aillere", "Santa Šillere"),
        ("unbelegt\x81", "unbelegt"),
    ])
    def test_windows_1252_als_iso_8859_1_gelesen(self, roh, erwartet):
        """Browser lesen beides gleich, der Abruf nicht: 76 Festivals trugen
        im Lauf vom 4. Oktober 2026 diesen Zeichensalat, meist im Lineup."""
        assert clean(roh) == erwartet

    @pytest.mark.parametrize("trenner", ["\xad", "&shy;"])
    def test_das_weiche_trennzeichen_faellt_ersatzlos_weg(self, trenner):
        """Fünfzehn Orchester standen so im Lineup, und die Suche nach
        „Bundesjugendorchester" fand nichts."""
        roh = trenner.join(("Bun", "des", "jugend", "or", "ches", "ter"))
        assert clean(roh) == "Bundesjugendorchester"
        assert fold(clean(roh)) == "bundesjugendorchester"

    def test_auch_wenn_es_als_umgedrehtes_ausrufezeichen_ankommt(self):
        """So liefert festivalticker 74 Namen auf der Seite des Reeperbahn
        Festivals. Am Wortanfang gehört das Zeichen dagegen zum Namen."""
        assert clean("Ab¡so¡lu¡te Treat") == "Absolute Treat"
        assert clean("Kelly McMi¡cha¡el") == "Kelly McMichael"
        assert clean("¡Pendejo!") == "¡Pendejo!"
        assert clean("Hola ¡Globalquerque!") == "Hola ¡Globalquerque!"


class TestBandKey:
    def test_getrennt_und_zusammen_ist_dieselbe_band(self):
        assert band_key("1000 Mods") == band_key("1000mods")

    def test_kurze_namen_bleiben_getrennt(self):
        # „B-One" und „Bone" sind zwei Bands; darum die Mindestlänge
        assert band_key("B-One") != band_key("Bone")

    def test_kuerzel_loest_sich_auf(self):
        """Die Tabelle ist ein Objekt — der Test braucht kein Modul zu ändern
        und muss danach nichts zurücknehmen."""
        kuerzel = Kuerzel({"TBS": "The Butcher Sisters"})
        assert kuerzel.band_key("TBS") == kuerzel.band_key("The Butcher Sisters")

    def test_eine_eigene_tabelle_faerbt_nicht_ab(self):
        Kuerzel({"XYZ": "Irgendeine Band"})
        assert band_key("XYZ") != band_key("Irgendeine Band")


class TestFestivalKey:
    def test_jahr_und_gattungswort_fallen_weg(self):
        assert festival_key("Wacken Open Air 2026") == "wacken"
        assert festival_key("Reload Festival") == "reload"

    def test_angehaengtes_gattungswort_faellt_auch_weg(self):
        # festivalticker schreibt „Reloadfestival" in einem Wort
        assert festival_key("Reloadfestival") == festival_key("Reload Festival")

    def test_kurzer_rumpf_bleibt_stehen(self):
        # aus „Festa" darf kein leerer Schlüssel werden
        assert festival_key("Festa") == "festa"

    def test_nie_leer(self):
        assert festival_key("Festival") != ""


class TestFestivalName:
    def test_ein_zweitname_wird_ersetzt(self):
        assert festival_name("Carnival of Cultures") == "Karneval der Kulturen"
        assert festival_name("Spoorpark Live") == "Live At Spoorpark", "so heißt es ab 2027"
        assert festival_name("Wacken Open Air") == "Wacken Open Air"

    def test_der_artikel_zaehlt(self):
        """„The Fest" ist ein Punkfestival in Florida und stand bis Weihnachten
        2026 als „DAS FEST Karlsruhe" auf der Seite."""
        assert festival_name("Das Fest") == "DAS FEST Karlsruhe"
        assert festival_name("The Fest") == "The Fest"

    def test_kein_zweitname_zeigt_auf_einen_anderen(self):
        """Ersetzt wird nur einmal: Stünde neben „A → B" auch „B → C", hieße
        dasselbe Fest je nach Quelle B oder C."""
        assert not {ziel.casefold() for ziel in FESTIVAL_ALIAS.values()} & set(FESTIVAL_ALIAS)


class TestJahrImNamen:
    @pytest.mark.parametrize("name, jahr", [
        ("NOS Alive 2026", "2026"), ("Total Music Meeting '91", ""), ("Festival 1000", ""),
        ("Rückblick 2019–2021", "2021"), ("", "")])
    def test_das_letzte_zaehlt(self, name, jahr):
        assert jahr_im_namen(name) == jahr


class TestCityKey:
    def test_postleitzahl_faellt_weg(self):
        assert city_key("55116 Mainz") == "mainz"

    def test_umlaut_wird_zum_grundbuchstaben(self):
        assert city_key("Zürich") == city_key("Zurich")

    def test_umschrift_wird_nicht_vereinheitlicht(self):
        # Verlockend, aber falsch: Das einzige Paar im Bestand, das sich nur in
        # dieser Umschrift unterscheidet, sind zwei verschiedene Orte.
        assert city_key("Neuenkirchen") != city_key("Neunkirchen")


class TestValidBand:
    @pytest.mark.parametrize("name", [
        "Powerwolf", "K.I.Z.", "AC/DC", "1000mods", "Die Ärzte",
        "Werden Wir Uns Wiedersehen",          # Satzwörter, aber kurz genug
        "Мумий Тролль",
    ])
    def test_echte_bandnamen(self, name):
        assert valid_band(name)

    @pytest.mark.parametrize("name", [
        "Wednesday", "Thursday", "Sun", "Wednesday 13", "Friday Night Posse", "Live",
        "Surprise Chef", "Secret Chiefs 3", "The Secret Guest List", "Janine Freitag",
        "Freitag der 13te", "Blauer Montag", "Uhrwerk", "12 Uhren", "More Than A Thousand",
        "Siehe Oben"])
    def test_bands_die_fast_wie_programm_klingen(self, name):
        """Englische Wochentage sind deshalb nicht gesperrt."""
        assert bandname(name) == name

    @pytest.mark.parametrize("kein_name", [
        "Freitag", "Freitag 23.", "Samstag – 01.08.2026", "Sonntag, 9. August",
        "10.7.: 16 bis 24 Uhr Sonntag", "11.7.: 15 bis 22 Uhr", "ab 18 Uhr",
        "To be announced", "TBA!", "Surprise", "Secret Act", "Special Guests",
        "Open Stage", "Programm 2026", "uvm.", "siehe auch BaDaBoom",
        "Read More", "Many More", "Local Support", "TBD soon", "Zum Line-up"])
    def test_was_der_zeitplan_ins_lineup_traegt(self, kein_name):
        assert bandname(kein_name) == "" and not valid_band(kein_name)

    @pytest.mark.parametrize("roh, name", [
        ("Kinderband uvm", "Kinderband"), ("Kinderband u.v.m.", "Kinderband"),
        ("19 Uhr Friffer Galore", "Friffer Galore"),
        ("Marie Diot und weitere siehe auch BaDaBoom", "Marie Diot")])
    def test_was_um_den_namen_herum_steht(self, roh, name):
        """Die Band bleibt, nur der Zusatz fällt weg."""
        assert bandname(roh) == name

    @pytest.mark.parametrize("kein_name", [
        "", "u.v.m.", "TBA", "line-up", "weitere", "-", "Popprijs",
        "26. 7.2026", "04.07.2026 Auch der zweite Festivaltag",
        "VVK 45 EUR", "Kategorie: Rock", "Camping ist möglich",
        "Das Festival findet in diesem Jahr zum ersten Mal statt",
        "x" * 100,
    ])
    def test_bruchstuecke_fallen_durch(self, kein_name):
        assert not valid_band(kein_name)


class TestEinzelne:
    """Wer bei „A b2b B" auftritt, soll auch allein zu finden sein."""

    @pytest.mark.parametrize("auftritt,namen", [
        ("Cloudy b2b Ki/Ki", ["Cloudy", "Ki/Ki"]),
        ("Anfisa Letyago B2B Héctor Oaks", ["Anfisa Letyago", "Héctor Oaks"]),
        ("Alarico b2b Chlär b2b Yanamaste", ["Alarico", "Chlär", "Yanamaste"]),
        ("Chapter V b3b Infliciton b3b Repeller", ["Chapter V", "Infliciton", "Repeller"]),
    ])
    def test_ein_gemeinsamer_auftritt(self, auftritt, namen):
        assert einzelne(auftritt) == namen

    @pytest.mark.parametrize("band", ["Abor & Tynna", "D-Sturb vs. Mish", "Eraserhead x Xiu Xiu",
                                      "Rödelheimer Trompetenduo BBB", "B2B"])
    def test_eine_band_bleibt_eine_band(self, band):
        assert einzelne(band) == []


class TestCanonicalBand:
    def test_haeufigste_schreibweise_gewinnt(self):
        assert canonical_band(["Powerwolf", "POWERWOLF", "Powerwolf"]) == "Powerwolf"

    def test_grossbuchstabe_am_anfang_schlaegt_kleinschreibung(self):
        assert canonical_band(["b.o.s.c.h.", "B.O.S.C.H."]) == "B.O.S.C.H."

    def test_bei_gleichstand_zaehlt_nicht_die_reihenfolge(self):
        """Sonst hieße die Band in jedem Lauf anders: Die Seiten kommen aus vier
        Fäden zurück."""
        for paar in (["dArtagnan", "Dartagnan"], ["Âme", "Ame"],
                     ["Kochkraft Durch Kma", "Kochkraft durch KMA"]):
            assert canonical_band(paar) == canonical_band(paar[::-1])


class TestGenresVereinen:
    def test_sammelt_statt_zu_ersetzen(self):
        assert genres_vereinen("Rock, Metal", "Punk") == "Rock, Metal, Punk"

    def test_doppelte_fallen_weg_ohne_ruecksicht_auf_grossschreibung(self):
        assert genres_vereinen("Rock", "rock, Punk") == "Rock, Punk"

    def test_eine_quelle_die_sich_selbst_wiederholt(self):
        assert genres_vereinen("Ska, Elektro, ska") == "Ska, Elektro"

    def test_leere_angaben_stoeren_nicht(self):
        assert genres_vereinen("", "Rock", "") == "Rock"


class TestPlzUndStadt:
    def test_postleitzahl_vor_dem_ortsnamen(self):
        assert plz_und_stadt("104 45 Athen", "") == ("Athen", "10445")
        assert plz_und_stadt("170 00 Prague", "") == ("Prague", "17000")

    @pytest.mark.parametrize("roh,ort,plz", [
        ("NL5991 Baarlo", "Baarlo", "5991"),         # ohne Strich nach dem Kürzel
        ("NL-5991 Baarlo", "Baarlo", "5991"),
        ("CA-92201 Indio", "Indio", "92201"),
        ("BN2 Brighton", "Brighton", "BN2"),         # hier gehören sie zum Code
        ("M17 1AB Manchester", "Manchester", "M171AB"),
        ("1012 AB Amsterdam", "Amsterdam", "1012AB"),
        ("Les 2 Alpes", "Les 2 Alpes", ""),
    ])
    def test_laenderkuerzel_vor_der_postleitzahl(self, roh, ort, plz):
        assert plz_und_stadt(roh, "") == (ort, plz)

    def test_ein_eszett_zwischen_ziffern_ist_eine_null(self):
        """Die beiden liegen auf der Tastatur nebeneinander."""
        assert plz_und_stadt("49ß74 Osnabrück", "") == ("Osnabrück", "49074")
        assert plz_und_stadt("668ß0 Nalbach", "") == ("Nalbach", "66800")
        assert plz_und_stadt("Osnabrück", "49ß74") == ("Osnabrück", "49074")
        assert plz_und_stadt("Straßburg", "") == ("Straßburg", "")

    def test_vorhandene_postleitzahl_gewinnt(self):
        assert plz_und_stadt("55116 Mainz", "55118") == ("Mainz", "55118")

    def test_ohne_postleitzahl_bleibt_alles(self):
        assert plz_und_stadt("Kiel", "24103") == ("Kiel", "24103")


class TestBesucherzahl:
    def test_eine_zahl_wird_uebernommen(self):
        assert besucherzahl("ca. 18.000") == "18000"

    def test_mehrere_zahlen_ergeben_nichts(self):
        """Früher blieben alle Ziffern übrig — auf manchen Seiten ergab das
        Zahlen mit 66 Stellen, zusammengeklebt aus Datumsangaben."""
        assert besucherzahl("2026 Besucher: 18.000 am 24.07.") == ""

    @pytest.mark.parametrize("roh", ["", "viele", "3", "99999999"])
    def test_unplausibles_faellt_weg(self, roh):
        assert besucherzahl(roh) == ""
