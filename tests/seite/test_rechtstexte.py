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

from festivalfinder.pfade import DATA, SITE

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


def laufende_quellen() -> list[str]:
    """Die Quellen, die mitlaufen. Eine ruhende muss nicht genannt sein: Die
    vier, die im Dezember 2026 ruhend dazukamen, haben noch nichts geliefert —
    sie als Datenquelle zu nennen, bevor ihr Betreiber zugestimmt hat, wäre
    schlicht falsch."""
    from festivalfinder.quellen import BAUPLAN
    namen = [b.name for b in BAUPLAN if not b.ruht]
    assert len(namen) >= 8, f"nur {len(namen)} laufende Quellen erkannt"
    return namen


def fehlende_quellen(text: str) -> list[str]:
    # "festivalalarm" heisst im Netz "festival-alarm.com", "festapp" "festapp.io"
    ohne_striche = text.replace("-", "")
    return [n for n in laufende_quellen() if n not in ohne_striche]


def test_die_quellen_der_fussnote_stimmen_mit_dem_scraper_ueberein():
    """Auf der Seite muss stehen, woher die Daten kommen — jede Quelle, die
    mitläuft.

    Die Fussnote nannte lange acht, weil die vier weltweiten Quellen
    nachträglich dazukamen und niemand den Text mitzog.
    """
    seite = (SITE / "index.html").read_text(encoding="utf-8")
    fuss = seite.split('<p class="src">Festival- und Lineup-Daten', 1)[1].split("</p>", 1)[0]
    assert not (fehlen := fehlende_quellen(fuss)), f"in der Fussnote fehlen: {fehlen}"


def test_das_impressum_nennt_dieselben_quellen():
    """Das Impressum nannte bis Dezember 2026 nur die ersten acht Quellen —
    derselbe Fehler wie in der Fussnote, nur dass ihn niemand prüfte."""
    impressum = (SITE / "impressum.html").read_text(encoding="utf-8")
    abschnitt = impressum.split("<h2>Datenquellen und Urheberrecht</h2>", 1)[1]
    abschnitt = abschnitt.split("</p>", 1)[0]
    assert not (fehlen := fehlende_quellen(abschnitt)), f"im Impressum fehlen: {fehlen}"


def test_der_lokale_speicher_steht_im_text():
    """Die Seite schreibt zweierlei in den Gerätespeicher: die Spracheinstellung
    und die gemerkten Suchen. Beides gehört genannt — der Text sagte lange, mit
    dem Schließen des Tabs sei alles verworfen, und das stimmte dann nicht mehr.
    """
    for schluessel in re.findall(r"localStorage\.setItem\('([\w.]+)'",
                                 (SITE / "js" / "wunsch.js").read_text(encoding="utf-8")):
        if schluessel.endswith(".probe"):
            continue
        assert "Gemerkte Suchen" in DATENSCHUTZ, \
            f"{schluessel} wird gespeichert, steht aber nicht im Datenschutztext"

    dauer = DATENSCHUTZ.split("<h2>Speicherdauer</h2>", 1)[1].split("<h2>", 1)[0]
    assert "gemerkten Suchen" in dauer, \
        "die Speicherdauer verschweigt, dass gemerkte Suchen den Tab überleben"
