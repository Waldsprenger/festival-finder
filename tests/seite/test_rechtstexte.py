"""Die Datenschutzerklärung muss beschreiben, was die Seite wirklich tut.

Sie hat es eine Weile nicht getan: Dort stand, aufgelöst würden Postleitzahlen
„für Deutschland, Österreich und die Schweiz". Seit der weltweiten Erweiterung
kennt die Seite 55.385 Postleitzahlen aus 36 Ländern — die übrigen 33 kommen
aus dem Verzeichnis, das erst bei Bedarf nachgeladen wird. Auch die Zahl der
Ortsnamen war um ein Drittel zu klein.

Solche Sätze veralten still: Niemand liest die Rechtstexte, wenn er den
Scraper erweitert. Also prüft der Rechner mit.
"""

import json
import re

import pytest

from festivalfinder.ausgabe import pwa
from festivalfinder.pfade import BASE, DATA, SITE
from festivalfinder.werkzeug import gazetteer

DATENSCHUTZ = (SITE / "datenschutz.html").read_text(encoding="utf-8")
IMPRESSUM = (SITE / "impressum.html").read_text(encoding="utf-8")


def abschnitt(titel: str) -> str:
    """Ein Abschnitt des Datenschutztexts. Wo die Zeilen umbrechen, ist gleich."""
    teile = DATENSCHUTZ.split(f"<h2>{titel}</h2>", 1)
    assert len(teile) == 2, f"Abschnitt „{titel}“ fehlt im Datenschutztext"
    return " ".join(teile[1].split("<h2>", 1)[0].split())


def genannte_zahl(muster: str) -> int:
    """Eine „rund 16.700"-Angabe aus dem Text, als Zahl."""
    m = re.search(muster, DATENSCHUTZ)
    assert m, f"Angabe nicht gefunden: {muster}"
    return int(m.group(1).replace(".", "").replace(" ", ""))


def nah_dran(genannt: int, wirklich: int, toleranz: float = 0.1) -> bool:
    """Gerundete Angaben dürfen abweichen — aber nicht um Größenordnungen."""
    return abs(genannt - wirklich) <= max(1, wirklich * toleranz)


def test_die_genannten_postleitzahlen_gibt_es_auch():
    """Die mitgelieferte Tabelle deckt DE, AT und CH ab — und nur die."""
    plz = json.loads((DATA / "plz.json").read_text(encoding="utf-8"))
    laender = {eintrag[4] for eintrag in plz if eintrag[4]}
    assert laender == {"DE", "AT", "CH"}, f"mitgeliefert: {sorted(laender)}"

    genannt = genannte_zahl(r"rund ([\d.]+)\s+Postleitzahlen\s+für\s+Deutschland")
    assert nah_dran(genannt, len(plz)), f"genannt {genannt}, wirklich {len(plz)}"


def test_die_genannten_ortsnamen_gibt_es_auch():
    orte = json.loads((DATA / "gazetteer.json").read_text(encoding="utf-8"))
    genannt = genannte_zahl(r"sowie rund ([\d.]+)\s*\n?\s*Ortsnamen")
    assert nah_dran(genannt, len(orte)), f"genannt {genannt}, wirklich {len(orte)}"


def test_das_nachgeladene_verzeichnis_steht_im_text():
    """Was nachgeladen wird, gehört genannt — auch wenn es vom eigenen Server kommt.

    Das Verzeichnis selbst liegt nicht im Projekt, nur seine vier Zahlen. Bis
    Dezember 2026 fehlten auch die, und auf GitHub fiel dieser Test still aus.
    """
    wirklich = json.loads((DATA / "wohnort_zahlen.json").read_text(encoding="utf-8"))
    assert genannte_zahl(r"Postleitzahlen aus (\d+) Ländern") == wirklich.pop("laender")
    muster = {"gebiete": r"zu rund ([\d.]+) Gebieten",
              "orte": r"sowie rund ([\d.]+)\s+Ortsnamen weltweit",
              "zweitnamen": r"rund ([\d.]+)\s+Zweitnamen"}
    assert set(wirklich) == set(muster)
    for was, zahl in wirklich.items():
        genannt = genannte_zahl(muster[was])
        assert nah_dran(genannt, zahl), f"{was}: genannt {genannt}, wirklich {zahl}"


def test_die_kleine_datei_passt_zum_verzeichnis():
    """Zu prüfen nur dort, wo es gebaut wurde: am eigenen Rechner."""
    if not (datei := DATA / "wohnort.json").exists():
        pytest.skip("wohnort.json liegt nicht im Projekt")
    assert gazetteer.wohnort_zahlen(json.loads(datei.read_text(encoding="utf-8"))) == \
        json.loads((DATA / "wohnort_zahlen.json").read_text(encoding="utf-8"))


def test_kein_versprechen_von_nur_dach():
    """Der alte Satz darf nicht zurückkommen.

    „Postleitzahlen für Deutschland, Österreich und die Schweiz" ist richtig,
    solange danebensteht, dass es noch mehr gibt. Ohne diesen Zusatz wäre es
    wieder die alte, falsche Aussage.
    """
    assert "weitere Postleitzahlen" in abschnitt("Ortssuche"), \
        "der Abschnitt nennt nur die DACH-Postleitzahlen"


#: Wo die Seite ihre Quellen nennt: Datei und womit der Absatz beginnt
NENNUNGEN = [("index.html", '<p class="src"><span data-i18n="footer.data">'),
             ("impressum.html", "<h2>Datenquellen und Urheberrecht</h2>")]


def quellenabsatz(datei: str, anfang: str) -> str:
    """Der Absatz, in dem die Seite ihre Quellen nennt."""
    seite = (SITE / datei).read_text(encoding="utf-8")
    return seite.split(anfang, 1)[1].split("</p>", 1)[0]


def genannt(datei: str, anfang: str, ruhend: bool) -> dict[str, bool]:
    """Welche der ruhenden oder der laufenden Quellen im Absatz stehen."""
    from festivalfinder.quellen import BAUPLAN
    absatz = quellenabsatz(datei, anfang)
    # "festivalalarm" heisst im Netz "festival-alarm.com"
    return {b.name: b.name in absatz.replace("-", "")
            for b in BAUPLAN if bool(b.ruht) is ruhend}


@pytest.mark.parametrize("datei, anfang", NENNUNGEN)
def test_jede_laufende_quelle_steht_da(datei, anfang):
    """Auf der Seite muss stehen, woher die Daten kommen.

    Die Fussnote nannte lange acht, weil die vier weltweiten Quellen
    nachträglich dazukamen und niemand den Text mitzog; im Impressum blieb es
    bis Dezember 2026 dabei.
    """
    laufende = genannt(datei, anfang, ruhend=False)
    assert len(laufende) >= 8, f"nur {len(laufende)} laufende Quellen erkannt"
    assert not (fehlen := [n for n, da in laufende.items() if not da]), \
        f"in {datei} fehlen: {fehlen}"

    # Die Kartenpunkte schrieb das Impressum bis Januar 2027 allein
    # OpenStreetMap zu, obwohl die Hälfte aus GeoNames kommt
    punkte = re.search(r"Koordinaten\b.*?Verzeichnissen\.", quellenabsatz(datei, anfang), re.S)
    assert punkte, f"{datei} sagt nicht, woher die Kartenpunkte stammen"
    for worte in ("GeoNames</a> (CC BY 4.0", "© OpenStreetMap-Mitwirkende", "ODbL"):
        assert worte in punkte[0], f"bei den Kartenpunkten in {datei} fehlt „{worte}“"


@pytest.mark.parametrize("datei, anfang", NENNUNGEN)
def test_was_ruht_ist_keine_datenquelle(datei, anfang):
    """Von einer ruhenden Quelle steht nichts im Bestand. Vier warten noch auf
    die Zustimmung ihres Betreibers; festivalflyer gibt seit Herbst 2026 nichts
    mehr her und stand bis Weihnachten trotzdem da."""
    ruhende = genannt(datei, anfang, ruhend=True)
    assert not (da := [n for n, steht in ruhende.items() if steht]), \
        f"{datei} nennt ruhende Quellen: {da}"


def test_der_betreiber_des_servers_steht_im_text():
    """Wer die Seite ausliefert, bekommt die IP-Adresse jedes Besuchers.

    Der Text sprach bis Weihnachten 2026 nur von „einem Webserver", obwohl die
    Seite von Anfang an bei GitHub Pages liegt. Zieht sie um, muss er mit.
    """
    ablauf = (BASE / ".github" / "workflows" / "update.yml").read_text(encoding="utf-8")
    assert "actions/deploy-pages@" in ablauf, \
        "die Seite liegt nicht mehr bei GitHub Pages: Datenschutztext nachziehen"

    logdateien = abschnitt("Server-Logdateien")
    for worte in ("GitHub Pages", "speichert GitHub Ihre IP-Adresse",
                  "github-general-privacy-statement"):
        assert worte in logdateien, f"„{worte}“ fehlt im Abschnitt „Server-Logdateien“"

    assert "GitHub" in abschnitt("Speicherdauer"), \
        "die Speicherdauer verschweigt, was GitHub speichert"


#: Ein Kommentar im Skript, im Stil oder in der Seite. „/*" zählt nur nach einem
#: Zwischenraum, sonst risse 'image/*' alles bis zum nächsten Kommentarende mit.
#: Ein Zeilenkommentar muss allein stehen: „//" steckt auch in jeder Adresse.
KOMMENTAR = re.compile(r"(?<!\S)/\*.*?\*/|<!--.*?-->|^[ \t]*//[^\n]*", re.S | re.M)

#: Der Rechner in einer Adresse. Ohne Protokoll zählt „//" nur direkt nach
#: Anführungszeichen, Klammer oder Gleichheitszeichen, sonst träfe es auch
#: Kommentare. Ein leerer Name heißt: Das Skript setzt ihn erst beim Laufen ein.
ADRESSE = re.compile(r"""(?:(?:https?|wss?):|(?<=['"`(=]))//([^/\\'"`\s?#()<>]*)""", re.I)

#: Fremde Rechner, deren Adresse in einem Skript steht: Abschnitt im
#: Datenschutztext und das Wort, mit dem er sie nennt
FREMDE = {
    "nominatim.openstreetmap.org": ("Ortssuche", "Nominatim"),
    "www.google.com": ("Externe Links", "Google Maps"),
}


def rechner_in(text: str) -> set[str]:
    """Jeder Rechner, dessen Adresse im Text steht, Kommentare ausgenommen."""
    return set(ADRESSE.findall(KOMMENTAR.sub("", text)))


def fremde_rechner() -> set[str]:
    """Jeder fremde Rechner, den ein Skript, ein Stil, eine Seite oder der
    Service Worker nennt.

    Gewöhnliche Links zählen nicht: Dort geht nichts hin, bevor jemand klickt.
    Die Datendateien enthalten nur solche, und die Einzelseite ist aus denselben
    Teilen gebaut; beide bleiben deshalb außen vor.
    """
    texte = [pwa.SW]
    texte += [datei.read_text(encoding="utf-8")
              for datei in [*(SITE / "js").glob("*.js"), *SITE.glob("*.css")]]
    texte += [re.sub(r"<a\b[^>]*>", "", seite.read_text(encoding="utf-8"))
              for seite in SITE.glob("*.html") if seite.name != "artifact.html"]
    return set().union(*map(rechner_in, texte))


def test_uebliche_schreibweisen_einer_adresse_fallen_auf():
    """Die Prüfung unten taugt nur, wenn sie eine Adresse auch erkennt."""
    schreibweisen = [
        "fetch('https://x.de/a')", "fetch(`https://${rechner}/a`)",
        "fetch('https://' + rechner)", "navigator.sendBeacon(\"//x.de/a\")",
        "new WebSocket('wss://x.de/a')", "s.src = 'HTTPS://x.de/a.js'",
        "<script src=//x.de/a.js>", "<img srcset='https://x.de/a.png 2x'>",
        "<form action=\"https://x.de/a\">", "<p style=\"background:url(//x.de/a.png)\">",
        "@import 'https://x.de/a.css';", "src: url( https://x.de/a.woff2 )",
        "feld.accept = 'image/*';\nfetch('https://x.de/a');\n/* Kommentar */",
    ]
    assert not [s for s in schreibweisen if not rechner_in(s)]
    assert not rechner_in("/* https://x.de */\n  // https://x.de\n<!-- https://x.de -->")


def test_jeder_fremde_server_steht_im_text():
    """Wohin die Seite etwas schickt, gehört in den Datenschutztext.

    Bis Weihnachten 2026 lud sie das Zählskript von GoatCounter. Dass es von
    einem weiteren Rechner kam und bei jedem Besuch in den Gerätespeicher sah,
    stand nirgends — der Text versprach das Gegenteil. Seither zählt die Seite
    nicht mehr, und das steht dort auch.
    """
    assert fremde_rechner() == set(FREMDE), \
        "die Seite nennt andere Rechner als FREMDE (ein Kommentar hinter Code zählt mit)"
    for rechner, (titel, wort) in FREMDE.items():
        assert wort in abschnitt(titel), f"{rechner}: „{wort}“ fehlt unter „{titel}“"
    assert "keine Besuche gezählt" in abschnitt("Grundsatz: Verarbeitung im Browser")


def test_die_kopie_auf_dem_geraet_steht_im_text():
    """Der Service Worker legt beim ersten Besuch die ganze Seite ab, ohne zu
    fragen. Davon stand bis Weihnachten 2026 kein Wort im Text."""
    oberflaeche = (SITE / "js" / "oberflaeche.js").read_text(encoding="utf-8")
    assert "serviceWorker.register(" in KOMMENTAR.sub("", oberflaeche), \
        "kein Service Worker mehr: Abschnitt zur Kopie streichen"
    assert "ersten Besuch" in abschnitt("Kopie der Seite auf Ihrem Gerät")
    for titel in ("Grundsatz: Verarbeitung im Browser", "Speicherdauer"):
        assert "Kopie der Seite" in abschnitt(titel), f"„{titel}“ verschweigt die Kopie"


def test_die_speicherdauer_kennt_die_mails():
    """„Wir speichern keine personenbezogenen Daten" stand da, während jede
    Rückmeldung samt Absenderadresse in einem Postfach landet."""
    dauer = abschnitt("Speicherdauer")
    assert "Rückmeldeformular" in dauer and "Absenderadresse" in dauer
    assert "keine personenbezogenen Daten" not in dauer
    # Bei wem das Postfach liegt, stand bis Januar 2027 nicht dabei
    assert ("@gmail.com" in DATENSCHUTZ) == ("Google Ireland" in abschnitt("Rückmeldeformular")), \
        "das Postfach liegt woanders als im Abschnitt „Rückmeldeformular“ genannt"


#: Was die Seite im Gerätespeicher ablegt: Schlüssel → Abschnitt im
#: Datenschutztext und das Wort, mit dem die Speicherdauer es nennt
GERAETESPEICHER = {
    "ff.sprache": ("Gespeicherte Spracheinstellung", "Spracheinstellung"),
    "ff.listen.v1": ("Gemerkte Suchen", "gemerkten Suchen"),
    "ff.merkliste.v1": ("Merkliste und Kalenderdatei", "Merkliste"),
}


def speicherschluessel() -> set[str]:
    """Jeder Schlüssel, den ein Skript der Seite in den Gerätespeicher legt.

    Gesucht wird in allen Skripten, die `localStorage` anfassen, nach den
    Namen mit „ff."-Vorsatz — sie stehen als Konstante (`const SPEICHER =
    'ff.listen.v1'`), nicht im Aufruf selbst. Die frühere Suche nach
    `localStorage.setItem('…'` fand deshalb nie etwas und prüfte nichts.
    """
    gefunden = set()
    for datei in (SITE / "js").glob("*.js"):
        text = datei.read_text(encoding="utf-8")
        if "localStorage" in text:
            gefunden |= set(re.findall(r"'(ff\.[\w.]+)'", text))
    return gefunden


def test_der_lokale_speicher_steht_im_text():
    """Die Seite schreibt dreierlei in den Gerätespeicher: die Spracheinstellung,
    die gemerkten Suchen und die Merkliste. Alles gehört genannt — der Text
    sagte lange, mit dem Schließen des Tabs sei alles verworfen, und das
    stimmte dann nicht mehr. Ein neuer Schlüssel fällt hier auf, bis er im
    Text und in der Tabelle oben steht.
    """
    gefunden = speicherschluessel()
    assert gefunden, "kein Speicherschlüssel gefunden — Schreibweise geändert?"
    dauer = abschnitt("Speicherdauer")
    for schluessel in sorted(gefunden):
        assert schluessel in GERAETESPEICHER, \
            f"{schluessel} wird gespeichert, ist aber nicht beschrieben"
        titel, wort = GERAETESPEICHER[schluessel]
        assert abschnitt(titel), f"{schluessel}: „{titel}“ ist leer"
        assert wort in dauer, \
            f"die Speicherdauer verschweigt, dass {wort} den Tab überlebt"
    # „Bleiben, bis Sie sie löschen" gilt in Safari nicht
    for titel in ("Gemerkte Suchen", "Merkliste und Kalenderdatei", "Speicherdauer"):
        assert "Safari" in abschnitt(titel), f"„{titel}“ verschweigt, was Safari löscht"


def test_die_suche_nach_speicherschluesseln_findet_alle():
    """Die Prüfung oben taugt nur, wenn sie die Schlüssel auch findet."""
    assert speicherschluessel() == set(GERAETESPEICHER)


#: Was zu einer gemerkten Suche und zu einem gemerkten Festival auf dem Gerät
#: liegt: Feld im Skript → Wortlaut im Datenschutztext
ABGELEGT = {
    "Gemerkte Suchen": {
        "name": "Name", "filter": "den Filter", "gesehen": "ein Datum",
        "rueckstand": "wie viele Tage alt die Festivaldaten der Seite an diesem Tag waren",
        "zeit": "Zeitraum", "entfernung": "Entfernungsgrenzen", "preis": "Preisgrenzen",
        "groesse": "Größen", "bands": "Bands", "genre": "Genres", "home": "Ihren Wohnort",
        "lat": "seine Koordinaten", "lon": "seine Koordinaten", "land": "das Land",
        "label": "Straße und Hausnummer"},
    "Merkliste und Kalenderdatei": {
        "n": "dessen Namen", "v": "Termin, Stadt", "b": "Termin, Stadt",
        "s": "Stadt und Land", "l": "Stadt und Land"},
}


def skript(datei: str) -> str:
    """Ein Skript der Seite, ohne seine Kommentare."""
    return KOMMENTAR.sub("", (SITE / "js" / datei).read_text(encoding="utf-8"))


def felder(datei: str, davor: str) -> set[str]:
    """Die Feldnamen des Objekts, das im Skript auf dieses Muster folgt."""
    teile = re.split(davor + r"(?=\{)", skript(datei), flags=re.S)
    assert len(teile) == 2, \
        f"{datei}: „{davor}“ passt {len(teile) - 1}-mal statt einmal — Schreibweise geändert?"
    tiefe, namen = 0, [""]
    for zeichen in teile[1]:
        tiefe += (zeichen in "{[(") - (zeichen in "}])")
        if not tiefe:
            break
        if tiefe == 1 and zeichen == ",":
            namen.append("")
        elif tiefe == 1:
            namen[-1] += zeichen
    return {name.strip("{ \n").split(":")[0].rstrip() for name in namen} - {""}


def abgelegte_felder() -> dict[str, set[str]]:
    """Dieselben Felder, aus den Skripten gelesen: was beim Merken entsteht, was
    ein Link mitbringt und was die Seite später noch hineinschreibt. Zeitraum,
    Preis und die übrigen Teile des Filters zählen als Ganzes, nur der Wohnort
    wird aufgeschlüsselt."""
    suche = (felder("wunsch.js", r"listen\.unshift\(")
             | felder("wunsch.js", r"function ausLink\(\) \{.*?return ")
             | set(re.findall(r"\beintrag\.(\w+) = ", skript("wunsch.js")))
             | felder("wunsch.js", r"function einpacken\(\) \{\s*return ")
             | felder("wunsch.js", r"\bhome: state\.home && "))
    return {
        "Gemerkte Suchen": suche - {"v"},       # nur die Fassung des Formats
        "Merkliste und Kalenderdatei":
            felder("merkliste.js", r"liste\.map\(\(\{[^}]*\}\) => \("),
    }


def test_jedes_abgelegte_feld_steht_im_text():
    """Der Text zählt auf, was zu einer gemerkten Suche und zu einem gemerkten
    Festival auf dem Gerät liegt. Bis Weihnachten 2026 fehlten das Datum, seit
    dem die Seite Neues meldet, und die Hausnummer."""
    gefunden = abgelegte_felder()
    for titel, woerter in ABGELEGT.items():
        assert gefunden[titel] == set(woerter), \
            f"„{titel}“: andere Felder als in ABGELEGT — Tabelle und Datenschutztext nachziehen"
        for feld, wort in woerter.items():
            assert wort in abschnitt(titel), f"„{titel}“ verschweigt „{wort}“ ({feld})"


#: Was das Öffnen eines geteilten Links ablegt: Skript → der Aufruf darin, der
#: Abschnitt im Datenschutztext und was dort stehen muss
GETEILT = {
    "wunsch.js": ("uebernehmen(geteilt)", "Gemerkte Suchen",
                  ("Öffnen Sie selbst einen solchen Link", "ohne Rückfrage",
                   "Wohnort des Absenders", "der Tag des Öffnens", "mit demselben Namen")),
    "merkliste.js": ("sichern()", "Merkliste und Kalenderdatei",
                     ("Öffnen Sie selbst einen solchen Link", "ohne Rückfrage")),
}


def test_was_ein_geteilter_link_ablegt_steht_im_text():
    """Wer einen geteilten Link öffnet, hat die Suche oder die Festivals danach
    auf dem Gerät, ohne gefragt zu werden. Der Text sprach bis Weihnachten 2026
    nur vom eigenen Merken."""
    for datei, (aufruf, titel, woerter) in GETEILT.items():
        rumpf = re.search(r"function geteiltesUebernehmen\(\) \{(.*?)\n  \}", skript(datei), re.S)
        assert rumpf and aufruf in rumpf[1] and "confirm(" not in rumpf[1], \
            f"{datei} übernimmt geteilte Links jetzt anders: „{titel}“ nachziehen"
        for wort in woerter:
            assert wort in abschnitt(titel), f"„{titel}“ verschweigt „{wort}“"
    assert "l.name !== eintrag.name" in skript("wunsch.js"), \
        "eine eigene Suche gleichen Namens bleibt jetzt stehen: den Satz dazu streichen"
    assert "deren Link Sie geöffnet haben" in abschnitt("Grundsatz: Verarbeitung im Browser"), \
        "der Grundsatz verschweigt Suchen aus geteilten Links"


#: Was eine Anfrage an Nominatim mitschickt: Feld im Skript → Wortlaut unter
#: „Ortssuche“; ohne Wortlaut, was nur die Form der Antwort bestimmt
ANFRAGE = {"q": "der Suchbegriff", "'accept-language'": "eingestellte Sprache",
           "format": "", "limit": "", "addressdetails": ""}


def test_was_an_nominatim_geht_steht_im_text():
    """„Der Wert wird nicht übertragen", stand bis Weihnachten 2026 bei der
    Sprache. Mit jeder Anfrage an Nominatim ging sie aber hinaus."""
    assert felder("wohnort.js", r"new URLSearchParams\(") == set(ANFRAGE), \
        "die Anfrage schickt anderes mit als in ANFRAGE — Tabelle und Datenschutztext nachziehen"
    # Nichts wird nachgereicht: „felder" kommt nur beim Anlegen und beim Abschicken vor
    rumpf = re.search(r"async function nominatim\(q\) \{(.*?)\n  \}", skript("wohnort.js"), re.S)
    assert rumpf and "/search?' + felder," in rumpf[1] and rumpf[1].count("felder") == 2, \
        "die Anfrage entsteht anders als bisher — ANFRAGE und Datenschutztext prüfen"
    for feld, wort in ANFRAGE.items():
        assert wort in abschnitt("Ortssuche"), f"„Ortssuche“ verschweigt „{wort}“ ({feld})"
    for titel in ("Gespeicherte Spracheinstellung", "Speicherdauer"):
        assert "Nominatim" in abschnitt(titel), f"„{titel}“ verschweigt die Anfrage an Nominatim"
    assert "nicht übertragen" not in abschnitt("Gespeicherte Spracheinstellung")


def test_der_text_spricht_fuer_eine_person():
    """Verantwortlich ist eine Person. Der Text sprach mal von „uns", mal von
    „mir"; wer wollte, konnte sich fragen, wer noch mitliest."""
    for text in (DATENSCHUTZ, IMPRESSUM):
        assert not re.findall(r"\b(?:wir|uns|unser\w*)\b", text, re.I)


def test_wo_nichts_mitgehen_soll_bleibt_die_herkunft_aus():
    """Beim PayPal-Knopf gehen laut Text keine Daten über den Besucher mit, bei
    der Anreise nur der Ort des Festivals. Ohne „noreferrer" nennt der Browser
    dem Ziel die Seite, von der der Klick kommt."""
    seite = (SITE / "index.html").read_text(encoding="utf-8")
    knoepfe = re.findall(r"<a\b[^>]*paypal\.me[^>]*>", seite)
    anreise = re.findall(r"www\.google\.com/maps.{,200}", skript("liste.js"), re.S)
    assert knoepfe and anreise, "Link nicht gefunden — Schreibweise geändert?"
    assert not [link for link in knoepfe + anreise if "noreferrer" not in link]
