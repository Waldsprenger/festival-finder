"""Die Filter der Seite, wirklich ausgeführt.

Bis Januar 2027 suchten alle Tests zur Seite nur nach Textstellen im Skript.
Wäre in zustand.js aus einem `<` ein `<=` geworden, hätte jedes Festival
gefehlt, das am gewählten Starttag endet. Kein Test hätte es gemerkt, und der
Montagslauf hätte es veröffentlicht.

Hier lädt node dieselben Dateien wie der Browser (ausfuehren.js). Auf GitHub ist
es vorinstalliert. Fehlt es am eigenen Rechner, fallen diese Tests dort aus.
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from festivalfinder.ausgabe import daten_js
from festivalfinder.ausgabe.seitenteile import skripte
from festivalfinder.kern.text import REGELN, fold

from .test_aufbau import JS

NODE = shutil.which("node")
AUSFUEHREN = Path(__file__).with_name("ausfuehren.js")

#: Der Tag, an dem die Tests spielen. In Berlin ist es halb eins nachts, nach
#: Weltzeit also noch der Tag davor.
HEUTE, JETZT = "2027-06-10", "2027-06-09T22:30:00Z"

ZUSTAND = "js/zustand.js"
#: Was die Seite bis zu den Filtern lädt, in ihrer Reihenfolge. Die Festivals
#: kommen aus dem Test statt aus data.js.
GELADEN = [s for s in skripte()[:skripte().index(ZUSTAND) + 1] if s != "data.js"]

BANDS = ["Amon", "Blind", "Cloudy", "Cloudy b2b Ki/Ki", "Ki/Ki"]
GENRES = ["metal", "techno", "jazz"]
#: Damit sind 60 £ für den Rechner 70,19999999999999 €, in den Daten stehen 70,20
KURSE = {"EUR": 1, "GBP": 1.17}


def test_auf_github_fehlt_node_nicht():
    """Überspringen hieße dort: ungeprüft veröffentlichen."""
    assert NODE or not os.environ.get("GITHUB_ACTIONS"), (
        "node fehlt auf GitHub, die Filter der Seite blieben ungeprüft. Abhilfe: in "
        "update.yml vor dem Schritt „Tests“ einen mit actions/setup-node einfügen")


def fragen(frage: str, faelle: list[dict], *, jetzt: str = JETZT,
           zone: str = "Europe/Berlin", zustand: str = JS[ZUSTAND]) -> list:
    """Je Fall eine Antwort aus ausfuehren.js."""
    if not NODE:
        pytest.skip("node ist hier nicht installiert")
    texte = {**JS, ZUSTAND: zustand}
    faelle = [{**fall, "daten": {"festivals": fall.get("festivals", []), "bands": BANDS,
                                 "genres": GENRES, "kurse": KURSE, "faltung": REGELN}}
              for fall in faelle]
    lauf = subprocess.run(
        [NODE, str(AUSFUEHREN)], capture_output=True, encoding="utf-8", timeout=60,
        env={**os.environ, "TZ": zone},
        input=json.dumps({"skripte": [[s, texte[s]] for s in GELADEN], "jetzt": jetzt,
                          "frage": frage, "faelle": faelle}))
    assert lauf.returncode == 0, f"node bricht ab:\n{lauf.stderr}"
    return json.loads(lauf.stdout)


def fest(**angaben) -> list:
    """Eine Festivalzeile, wie sie in data.js steht. Was nicht genannt ist,
    fehlt, bis auf den Termin: Der ist heute."""
    werte = {"NAME": "Fest", "VON": HEUTE, "BIS": "", "ORT": "", "LAND": "", "VENUE": "",
             "EURO": None, "PREIS_TEXT": "", "WEB": "", "LAT": None, "LON": None,
             "LINEUP": [], "HINWEIS": "", "ABGESAGT": 0, "GENRES": [], "PREIS_START": "",
             "BESUCHER": None, "EINZELN": []}
    werte |= {name.upper(): wert for name, wert in angaben.items()}
    zeile = [werte[name] for name in sorted(werte, key=lambda n: getattr(daten_js, n))]
    daten_js.pruefe(zeile, BANDS, GENRES)
    return zeile


# Je Schritt sein Filter, mit „Ja" beantwortet und so benannt wie in zustand.js

def zeit(von="", bis="", **haken) -> dict:
    return {"zeit": {"von": von, "bis": bis, **haken}}


def umkreis(bis, um=(50, 10), **mehr) -> dict:
    return {"home": um and {"lat": um[0], "lon": um[1]},
            "entfernung": {"an": True, "bis": bis, **mehr}}


def preis(bis, **mehr) -> dict:
    return {"preis": {"an": True, "bis": bis, **mehr}}


def groesse(*stufen, **mehr) -> dict:
    return {"groesse": {"an": True, "stufen": stufen, **mehr}}


def bands(*nummern, **mehr) -> dict:
    return {"bands": {"an": True, "auswahl": [[n, 1] for n in nummern], **mehr}}


def genre(*nummern, **mehr) -> dict:
    return {"genre": {"an": True, "auswahl": nummern, **mehr}}


#: Was der Fall zeigt, der Filter, das Festival und ob es stehen bleibt
GRENZFAELLE = [
    # Am Beginn des Zeitraums zählt, wann das Fest endet: Was noch läuft, ist
    # noch zu erreichen
    ("endet am Tag davor", zeit(HEUTE), fest(von="2027-06-08", bis="2027-06-09"), False),
    ("endet am ersten Tag", zeit(HEUTE), fest(von="2027-06-08", bis=HEUTE), True),
    ("nur ein Tag, der davor", zeit(HEUTE), fest(von="2027-06-09"), False),
    ("nur ein Tag, der erste", zeit(HEUTE), fest(von=HEUTE), True),
    ("endet vor einem spaeteren Beginn", zeit("2027-07-01"), fest(bis="2027-06-30"), False),
    ("endet am spaeteren Beginn", zeit("2027-07-01"), fest(bis="2027-07-01"), True),
    ("ohne Beginn auch Vergangenes", zeit(), fest(von="2026-08-01"), True),
    # An seinem Ende zählt, wann es beginnt
    ("beginnt am letzten Tag", zeit(bis="2027-06-20"), fest(von="2027-06-20"), True),
    ("beginnt am Tag danach", zeit(bis="2027-06-20"), fest(von="2027-06-21"), False),
    ("laenger als der Zeitraum", zeit("2027-06-12", "2027-06-13"), fest(bis="2027-06-30"), True),
    ("ohne Termin", zeit(HEUTE, ohneTermin=False), fest(von=""), False),
    ("ohne Termin, mit Haken", zeit(HEUTE, "2027-06-20", ohneTermin=True), fest(von=""), True),
    ("zu spaet, mit Haken", zeit(bis="2027-06-20", ohneTermin=True), fest(von="2027-06-21"), False),
    ("abgesagt", zeit(HEUTE, abgesagte=False), fest(abgesagt=1), False),
    ("abgesagt, mit Haken", zeit(HEUTE, abgesagte=True), fest(abgesagt=1), True),
    ("abgesagt und ohne Termin", zeit(ohneTermin=True), fest(von="", abgesagt=1), False),

    # Von 50 auf 51 Grad Nord sind es 111 km. Auf dem 60. Breitengrad liegen
    # erst zwei Längengrade so weit auseinander.
    ("genau die Kilometergrenze", umkreis(111), fest(lat=51, lon=10), True),
    ("ein Kilometer zu weit", umkreis(110), fest(lat=51, lon=10), False),
    ("genau die Grenze nach Osten", umkreis(111, (60, 10)), fest(lat=60, lon=12), True),
    ("nach Osten zu weit", umkreis(110, (60, 10)), fest(lat=60, lon=12), False),
    ("ueber die Datumsgrenze", umkreis(111, (0, 179.5)), fest(lat=0, lon=-179.5), True),
    ("null Kilometer, am Wohnort", umkreis(0), fest(lat=50, lon=10), True),
    ("null Kilometer, woanders", umkreis(0), fest(lat=51, lon=10), False),
    ("Umkreis ohne Zahl", umkreis(None), fest(lat=-34, lon=151), True),
    ("Umkreis ohne Wohnort", umkreis(10, None), fest(lat=51, lon=10), True),
    ("Umkreis mit Nein", umkreis(10, an=False), fest(lat=51, lon=10), True),
    ("ohne Koordinate", umkreis(111, ohneKoordinate=False), fest(), False),
    ("ohne Koordinate, mit Haken", umkreis(111, ohneKoordinate=True), fest(), True),
    ("zu weit, mit Haken", umkreis(110, ohneKoordinate=True), fest(lat=51, lon=10), False),

    # Der eine Cent Spielraum gilt dem Umrechnen und gehört noch dazu
    ("genau die Preisgrenze", preis(50), fest(euro=50), True),
    ("ein Cent darueber", preis(50), fest(euro=50.01), True),
    ("zwei Cent darueber", preis(50), fest(euro=50.02), False),
    ("genau 60 Pfund", preis(60, waehrung="GBP"), fest(euro=70.2), True),
    ("mehr als 60 Pfund", preis(60, waehrung="GBP"), fest(euro=70.22), False),
    ("null Euro, kostenlos", preis(0), fest(euro=0), True),
    ("null Euro, mit Eintritt", preis(0), fest(euro=5), False),
    ("Preis ohne Zahl", preis(None), fest(euro=900), True),
    ("Preis mit Nein", preis(50, an=False), fest(euro=900), True),
    ("ohne Preis", preis(50, ohnePreis=False), fest(), False),
    ("ohne Preis, mit Haken", preis(50, ohnePreis=True), fest(), True),
    ("zu teuer, mit Haken", preis(50, ohnePreis=True), fest(euro=900), False),

    ("klein bis 5000", groesse("klein"), fest(besucher=5000), True),
    ("5001 sind nicht klein", groesse("klein"), fest(besucher=5001), False),
    ("5000 sind nicht mittel", groesse("mittel"), fest(besucher=5000), False),
    ("mittel ab 5001", groesse("mittel"), fest(besucher=5001), True),
    ("mittel bis 20000", groesse("mittel"), fest(besucher=20000), True),
    ("20001 sind nicht mittel", groesse("mittel"), fest(besucher=20001), False),
    ("20000 sind nicht gross", groesse("gross"), fest(besucher=20000), False),
    ("gross ab 20001", groesse("gross"), fest(besucher=20001), True),
    ("eine von zwei Stufen", groesse("klein", "gross"), fest(besucher=300), True),
    ("zwischen zwei Stufen", groesse("klein", "gross"), fest(besucher=9000), False),
    ("Groesse ohne Stufe", groesse(), fest(besucher=300), True),
    ("Groesse mit Nein", groesse("klein", an=False), fest(besucher=90000), True),
    ("ohne Besucherzahl", groesse("klein", ohneAngabe=False), fest(), False),
    ("ohne Besucherzahl, mit Haken", groesse("klein", ohneAngabe=True), fest(), True),
    ("zu gross, mit Haken", groesse("klein", ohneAngabe=True), fest(besucher=90000), False),

    # Gezählt wird ab 0: Auch die erste Band und das erste Genre gelten
    ("die Band spielt", bands(0), fest(lineup=[0, 1]), True),
    ("eine von zwei Bands genuegt", bands(1, 2), fest(lineup=[0, 2]), True),
    ("keine der Bands", bands(0), fest(lineup=[1, 2]), False),
    ("im gemeinsamen Auftritt", bands(4), fest(lineup=[3], einzeln=[2, 4]), True),
    ("Bands ohne Auswahl", bands(), fest(), True),
    ("Bands mit Nein", bands(0, an=False), fest(lineup=[1]), True),
    ("ohne Lineup", bands(0, ohneLineup=False), fest(), False),
    ("ohne Lineup, mit Haken", bands(0, ohneLineup=True), fest(), True),
    ("keine der Bands, mit Haken", bands(0, ohneLineup=True), fest(lineup=[1]), False),

    ("das Genre passt", genre(0), fest(genres=[0, 1]), True),
    ("eines von zwei Genres genuegt", genre(1, 2), fest(genres=[0, 2]), True),
    ("keines der Genres", genre(0), fest(genres=[1]), False),
    ("Genre ohne Auswahl", genre(), fest(), True),
    ("Genre mit Nein", genre(0, an=False), fest(genres=[1]), True),
    ("ohne Genre", genre(0, ohneGenre=False), fest(), False),
    ("ohne Genre, mit Haken", genre(0, ohneGenre=True), fest(), True),
    ("keines der Genres, mit Haken", genre(0, ohneGenre=True), fest(genres=[1]), False),
]


def grenzfaelle(zustand: str = JS[ZUSTAND]) -> list[dict]:
    """Alle auf einmal: node zu starten dauert länger, als sie zu prüfen."""
    return fragen("bleibt", [{"filter": suche, "festivals": [festival]}
                             for _, suche, festival, _ in GRENZFAELLE], zustand=zustand)


@pytest.fixture(scope="module")
def antworten():
    return grenzfaelle()


@pytest.mark.parametrize("nr", range(len(GRENZFAELLE)), ids=[name for name, *_ in GRENZFAELLE])
def test_grenzfall(antworten, nr):
    """In der Liste und in einer gemerkten Suche gilt dieselbe Regel."""
    *_, bleibt = GRENZFAELLE[nr]
    assert antworten[nr] == {"liste": bleibt, "gemerkt": bleibt}


def vergleiche() -> list[re.Match]:
    """Jedes `<`, `<=`, `>` und `>=`, das in zustand.js über ein Festival entscheidet."""
    stellen = []
    for name in ("groessenstufe", "nachBands", "nachGenre", "PRUEFUNG", "vorbei"):
        block = re.search(rf"^  (?:function|const) {name}\b.*\n(?:(?: {{4}}.*)?\n)*", JS[ZUSTAND], re.M)
        assert block, f"zustand.js: {name} fehlt"
        stellen += re.compile(r"(?<= )[<>]=?(?= )").finditer(JS[ZUSTAND], *block.span())
    return stellen


def test_ein_vertauschter_vergleich_faellt_auf(antworten):
    """Die Gegenprobe: Jeder Vergleich wird einmal vertauscht, `<` gegen `<=`
    und `>` gegen `>=`. Ändert sich dadurch keine Antwort, fehlt oben ein Fall."""
    unbemerkt = []
    for m in vergleiche():
        davor, zeichen, danach = JS[ZUSTAND][:m.start()], m.group(), JS[ZUSTAND][m.end():]
        vertauscht = zeichen[0] if zeichen.endswith("=") else zeichen + "="
        if grenzfaelle(davor + vertauscht + danach) == antworten:
            unbemerkt.append(davor.splitlines()[-1] + zeichen + danach.splitlines()[0])
    assert not unbemerkt, "kein Grenzfall für:\n" + "\n".join(unbemerkt)


def test_jeder_schritt_nimmt_heraus_was_nicht_passt():
    """Die Zahlen an den Schritten und über der Liste. Je Schritt scheitert ein
    Fest, an den Bands drei: Auf einem spielt keine, von zweien weiß es niemand."""
    passt = {"lat": 50, "lon": 10, "euro": 20, "besucher": 300, "lineup": [0], "genres": [0]}
    feste = [fest(**passt | anders) for anders in (
        {"von": "2027-06-09"},                      # gestern vorbei, zählt nirgends mit
        {"von": "2027-06-21"}, {"lat": 52}, {"euro": 80}, {"besucher": 9000},
        {"lineup": [1]}, {"lineup": []}, {"lineup": [], "genres": [1]},
        {"genres": [1]}, {})]
    suche = (zeit(HEUTE, "2027-06-20") | umkreis(111) | preis(50) | groesse("klein")
             | bands(0) | genre(0))
    ohne, mit = fragen("auswerten", [{"festivals": feste, "filter": s} for s in (
        suche, suche | bands(0, ohneLineup=True))])
    rest = {"ort": 9, "zeit": 8, "entfernung": 7, "preis": 6, "groesse": 5}
    assert ohne == {"rest": {**rest, "bands": 2, "genre": 1}, "treffer": [9],
                    "gesamt": 9, "ohneLineup": 2, "dazu": 1}
    # Mit dem Haken stehen die beiden in der Liste, soweit das Genre passt
    assert mit == {"rest": {**rest, "bands": 4, "genre": 2}, "treffer": [6, 9],
                   "gesamt": 9, "ohneLineup": 2, "dazu": 0}


def test_was_vorbei_ist_zaehlt_nicht_mit():
    """Der Bestand führt Vergangenes 500 Tage lang, und eine Suche nach vorn
    soll es an keiner Zahl merken. Beginnt der Zeitraum erst später, ist das
    ein Filter wie jeder andere: Was bis dahin läuft, zählt zur Gesamtzahl."""
    feste = [fest(von=tag) for tag in (
        "2027-06-01", "2027-06-09", HEUTE, "2027-06-30", "2027-07-10", "")]
    erwartet = {HEUTE: (4, 3), "2027-07-01": (4, 1), "2027-06-09": (5, 4), "": (6, 5)}
    zahlen = fragen("auswerten", [{"festivals": feste, "filter": zeit(von)} for von in erwartet])
    assert {von: (z["gesamt"], z["rest"]["zeit"]) for von, z in zip(erwartet, zahlen)} == erwartet


@pytest.mark.parametrize("zone, jetzt, tag", [
    ("Europe/Berlin", "2027-06-09T22:30:00Z", "2027-06-10"),          # halb eins nachts
    ("Pacific/Auckland", "2026-12-31T20:00:00Z", "2027-01-01"),       # neun Uhr morgens
    ("America/Los_Angeles", "2027-01-05T03:00:00Z", "2027-01-04"),    # sieben Uhr abends
])
def test_heute_gilt_die_uhr_des_betrachters(zone, jetzt, tag):
    """Nach Weltzeit gerechnet, stand in Deutschland bis zwei Uhr nachts noch
    da, was gestern zu Ende ging."""
    assert fragen("heute", [{}], jetzt=jetzt, zone=zone) == [tag]


def test_namen_falten_sich_wie_im_sammler():
    """Die Tabelle dafür reist mit den Daten, der Ablauf steht zweimal da: in
    text.js und in kern/text.py. Als beide auseinanderliefen, fand „2 Engel and
    Charlie" die Band „2 Engel & Charlie" nicht."""
    namen = ["2 Engel & Charlie", "2 Engel and Charlie", "Rock + Roll", "Simon feat. Garfunkel",
             "The The", "Die Ärzte", "Powerwolf Live", "Deichkind DJ Set", "Motörhead", "Straße",
             "Aħna", "Małgorzata", "Guns N’ Roses", "AC/DC", "Cloudy b2b Ki/Ki", "HGich.T",
             "Мумий Тролль", "Ελλάδα Band", "東京事変", "!!!"]
    (gefaltet,) = fragen("falten", [{"namen": namen}])
    assert dict(zip(namen, gefaltet)) == {name: fold(name) for name in namen}
