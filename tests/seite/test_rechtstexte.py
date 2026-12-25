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

from festivalfinder.pfade import BASE, DATA, SITE

DATENSCHUTZ = (SITE / "datenschutz.html").read_text(encoding="utf-8")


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

    Die Verzeichnisse für die Wohnortsuche werden nicht mitversioniert; ohne sie
    lässt sich nur prüfen, dass der Text sie überhaupt erwähnt.
    """
    assert "nach" in DATENSCHUTZ and "Verzeichnis" in DATENSCHUTZ, \
        "das nachgeladene Verzeichnis kommt im Text nicht vor"

    wohnort_datei = DATA / "wohnort.json"
    if not wohnort_datei.exists():
        pytest.skip("wohnort.json liegt nicht vor (wird nicht mitversioniert)")

    wohnort = json.loads(wohnort_datei.read_text(encoding="utf-8"))
    plz_fern = wohnort.get("plz") or {}
    gebiete = sum(len(v) for v in plz_fern.values())

    genannt_laender = genannte_zahl(r"Postleitzahlen aus (\d+) Ländern")
    assert genannt_laender == len(plz_fern), \
        f"genannt {genannt_laender} Länder, wirklich {len(plz_fern)}"

    genannt_gebiete = genannte_zahl(r"zu rund ([\d.]+) Gebieten")
    assert nah_dran(genannt_gebiete, gebiete), f"genannt {genannt_gebiete}, wirklich {gebiete}"

    for muster, schluessel in ((r"sowie rund ([\d.]+)\s*\n?\s*Ortsnamen weltweit", "orte"),
                               (r"rund ([\d.]+)\s*\n?\s*Zweitnamen", "zweitnamen")):
        genannt, wirklich = genannte_zahl(muster), len(wohnort.get(schluessel) or [])
        assert nah_dran(genannt, wirklich), f"{schluessel}: genannt {genannt}, wirklich {wirklich}"


def test_kein_versprechen_von_nur_dach():
    """Der alte Satz darf nicht zurückkommen.

    „Postleitzahlen für Deutschland, Österreich und die Schweiz" ist richtig,
    solange danebensteht, dass es noch mehr gibt. Ohne diesen Zusatz wäre es
    wieder die alte, falsche Aussage.
    """
    abschnitt = DATENSCHUTZ.split("<h2>Ortssuche</h2>", 1)[1].split("<h2>", 1)[0]
    assert "weitere Postleitzahlen" in abschnitt, \
        "der Abschnitt nennt nur die DACH-Postleitzahlen"


#: Wo die Seite ihre Quellen nennt: Datei und womit der Absatz beginnt
NENNUNGEN = [("index.html", '<p class="src">Festival- und Lineup-Daten'),
             ("impressum.html", "<h2>Datenquellen und Urheberrecht</h2>")]


def genannt(datei: str, anfang: str, ruhend: bool) -> dict[str, bool]:
    """Welche der ruhenden oder der laufenden Quellen im Absatz stehen."""
    from festivalfinder.quellen import BAUPLAN
    seite = (SITE / datei).read_text(encoding="utf-8")
    absatz = seite.split(anfang, 1)[1].split("</p>", 1)[0]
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

    abschnitt = DATENSCHUTZ.split("<h2>Server-Logdateien</h2>", 1)[1].split("<h2>", 1)[0]
    abschnitt = " ".join(abschnitt.split())     # wo die Zeilen umbrechen, ist gleich
    for worte in ("GitHub Pages", "speichert GitHub Ihre IP-Adresse",
                  "github-general-privacy-statement"):
        assert worte in abschnitt, f"„{worte}“ fehlt im Abschnitt „Server-Logdateien“"

    dauer = DATENSCHUTZ.split("<h2>Speicherdauer</h2>", 1)[1].split("<h2>", 1)[0]
    assert "GitHub" in dauer, "die Speicherdauer verschweigt, was GitHub speichert"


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
    dauer = DATENSCHUTZ.split("<h2>Speicherdauer</h2>", 1)[1].split("<h2>", 1)[0]
    for schluessel in sorted(gefunden):
        assert schluessel in GERAETESPEICHER, \
            f"{schluessel} wird gespeichert, ist aber nicht beschrieben"
        abschnitt, wort = GERAETESPEICHER[schluessel]
        assert f"<h2>{abschnitt}</h2>" in DATENSCHUTZ, \
            f"{schluessel}: Abschnitt „{abschnitt}“ fehlt im Datenschutztext"
        assert wort in dauer, \
            f"die Speicherdauer verschweigt, dass {wort} den Tab überlebt"


def test_die_suche_nach_speicherschluesseln_findet_alle():
    """Die Prüfung oben taugt nur, wenn sie die Schlüssel auch findet."""
    assert speicherschluessel() == set(GERAETESPEICHER)
