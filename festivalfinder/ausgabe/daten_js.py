"""Was die Webseite braucht — in vier Dateien, nach Lebensdauer getrennt.

* `site/data.js` — die Festivals, Bands und Genres. Ändert sich mit jedem Lauf.
* `site/geo.js` — Ortsverzeichnis, Postleitzahlen und Kartenumrisse. Ändert
  sich fast nie und machte doch mehr als die Hälfte von `data.js` aus: Jeder
  Besucher lud nach jedem täglichen Lauf 5 MB Geodaten neu, die sich nicht
  geändert hatten. Jetzt trägt `data.js` nur die Kennung des Standes; die Seite
  holt `geo.js?v=<kennung>` nach dem ersten Bildaufbau, und Browser wie
  Service Worker behalten sie, bis sich die Kennung ändert.
* `site/orte.js` — das große Ortsverzeichnis samt Zweitnamen großer Städte
  („Warszawa", „東京"), nur bei Bedarf nachgeladen.
* `site/plz.js` — Postleitzahlen aus 117 Ländern, nur geladen, wenn jemand
  eine Postleitzahl außerhalb von DE/AT/CH eingibt.

Alle vier sind JS-Dateien statt JSON: Die Seite läuft so auch per Doppelklick
(file://), wo der Browser `fetch()` auf lokale Dateien blockiert.
"""

import hashlib
import json
import math
import sys
from datetime import date, datetime
from urllib.parse import urlparse

from ..kern import zeit
from ..kern.festival import Festival
from ..kern.genres import OBERBEGRIFFE, oberbegriffe
from ..kern.geld import KURSE, WAEHRUNG_LAND, in_euro
from ..kern.orte import FEINRAHMEN, ISO_CODES
from ..kern.text import REGELN, band_key, einzelne
from ..pfade import DATA, SITE, lies_json, schreib_text
from ..quellen import BAUPLAN
from ..werkzeug import neuheiten
from .verorten import Verorter

#: Spalten einer Festivalzeile — dieselbe Reihenfolge steht in site/js/daten.js
NAME, VON, BIS, ORT, LAND, VENUE, EURO, PREIS_TEXT, WEB, LAT, LON, \
    LINEUP, HINWEIS, ABGESAGT, GENRES, PREIS_START, BESUCHER, EINZELN = range(18)
SPALTEN = 18
#: Eine fehlerhafte Zeile bleibt weg. Ist es mehr als jede hundertste, liegt es
#: nicht an den Daten, und der Bau bricht ab: Dann bleibt die Seite, wie sie ist.
HOECHSTENS_FEHLERHAFT = 0.01


def datenrahmen(zeilen: list) -> list[float]:
    """Das Rechteck um alle Festivals mit Koordinate: lat0, lat1, lon0, lon1.

    Es bestimmt den Kartenausschnitt, solange kein Wohnort eingetragen ist.
    Nach außen gerundet: round(-46.4137, 2) läge nördlich des südlichsten
    Punktes, und die Karte schnitte ihn ab.
    """
    punkte = [(z[LAT], z[LON]) for z in zeilen if z[LAT] is not None]
    if not punkte:
        return list(FEINRAHMEN)
    lats, lons = [p[0] for p in punkte], [p[1] for p in punkte]
    ab = lambda w: math.floor(w * 100) / 100      # noqa: E731
    auf = lambda w: math.ceil(w * 100) / 100      # noqa: E731
    return [ab(min(lats)), auf(max(lats)), ab(min(lons)), auf(max(lons))]


def quellenstand(je_quelle: dict[str, str]) -> list[list[str]]:
    """Wann jede Quelle zuletzt geantwortet hat, so benannt wie in der Fußnote.

    {"festivalalarm": "2026-12-14"} → [["festival-alarm.com", "2026-12-14"]],
    in der Reihenfolge der Quellen. Seit ein Lauf verpasste Seiten aus
    früheren Läufen ergänzt, kann jede Quelle einen anderen Stand haben.
    """
    return [[urlparse(b.startseite).netloc.removeprefix("www."), je_quelle[b.name]]
            for b in BAUPLAN if je_quelle.get(b.name)]


def besucher(f: Festival) -> int | None:
    """Die Besucherzahl als Zahl, wo eine Quelle eine nennt — für den
    Größenfilter der Seite. Gezählt wie gemeldet: Manche Veranstalter nennen
    einen Tag, manche alle zusammen; für „klein, mittel, groß" reicht das.

    Was keine glaubhafte Zahl ist, wird keine Angabe statt eines Abbruchs:
    Der Bestand führt Ausgaben 500 Tage lang, auch solche aus der Zeit, als
    aus Datumsangaben noch 66-stellige „Besucherzahlen" wurden."""
    roh = f.besucher.strip()
    if not (roh.isascii() and roh.isdigit()):
        return None
    wert = int(roh)
    return wert if 10 <= wert <= 5_000_000 else None


def frueheste_monatsgrenze(zeilen: list) -> str:
    """Erster Tag des Monats, in dem das früheste Festival endet — die
    Untergrenze des Kalenders.

    Das Ende, nicht der Beginn: Die Seite zeigt ein Fest, solange es im
    gewählten Zeitraum noch läuft. Ein einziger Eintrag, der laut Quelle vier
    Jahre dauert, zog den Kalender sonst bis zu seinem Beginn zurück."""
    termine = [z[BIS] or z[VON] for z in zeilen if z[VON]]
    return min(termine)[:8] + "01" if termine else ""


def pruefe(z: list, bands: list, genres: list) -> None:
    """Eine Festivalzeile prüfen, bevor sie ausgeliefert wird.

    Die Seite liest jede Zeile über feste Spaltennummern und jede Band über
    ihren Index. Stimmt daran etwas nicht, bleibt sie still leer. Ebenso bei
    einem NaN: Python schreibt es, `JSON.parse` kennt es nicht, und mit der
    einen Zahl wäre die ganze Datei verloren.
    """
    if len(z) != SPALTEN:
        raise ValueError(f"{len(z)} statt {SPALTEN} Spalten")
    if not isinstance(z[NAME], str) or not z[NAME]:
        raise ValueError("ohne Namen")
    if any(not 0 <= b < len(bands) for b in (*z[LINEUP], *z[EINZELN])):
        raise ValueError("Bandnummer außerhalb der Liste")
    if any(not 0 <= g < len(genres) for g in z[GENRES]):
        raise ValueError("Genrenummer außerhalb der Liste")
    if (z[LAT] is None) != (z[LON] is None):
        raise ValueError("nur eine Koordinatenhälfte")
    if z[EURO] is not None and not 0 <= z[EURO] <= 5000:
        raise ValueError(f"Preis {z[EURO]} ist unplausibel")
    if z[BESUCHER] is not None and not 10 <= z[BESUCHER] <= 5_000_000:
        raise ValueError(f"{z[BESUCHER]} Besucher sind unplausibel")
    json.dumps(z, ensure_ascii=False, allow_nan=False).encode("utf-8")


def als_javascript(name: str, payload: dict) -> str:
    """Die Daten als JS-Datei — der Inhalt bleibt dabei JSON.

    Über JSON.parse liest der Browser das rund doppelt so schnell wie ein
    Objektliteral (64 statt 137 ms für 6 MB). Die Zeichenkette steht in
    einfachen Anführungszeichen, damit die doppelten des JSON bleiben dürfen.
    """
    text = json.dumps(payload, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":"))
    text = (text.replace("\\", "\\\\").replace("'", "\\'")
                # In der Einzelseite steht das Ganze in einem <script>. Ein
                # „</script" im Text würde es beenden, und nach „<!--<script"
                # endete es gar nicht mehr.
                .replace("<", "\\x3c")
                # Zeilentrenner sind in JSON erlaubt, in JS-Zeichenketten nicht
                .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))
    return f"window.{name} = JSON.parse('{text}');\n"


def schreiben_wenn_neu(name: str, inhalt: str) -> str:
    """Datei nur schreiben, wenn sich der Inhalt geändert hat; gibt die
    Kennung des Inhalts zurück. So bleibt eine unveränderte Datei auch
    dateisystemseitig dieselbe — und `?v=` zeigt auf denselben Stand."""
    kennung = hashlib.sha1(inhalt.encode("utf-8")).hexdigest()[:12]
    ziel = SITE / name
    if not ziel.exists() or ziel.read_text(encoding="utf-8") != inhalt:
        schreib_text(ziel, inhalt)
    return kennung


def gemeinsame_auftritte(festivals: list[Festival]) -> dict[str, list[str]]:
    """„Cloudy b2b Ki/Ki" → Cloudy, Ki/Ki: wer dahintersteckt, je Auftritt.

    Ohne das gilt das Paar als eigene Band: Wer Ki/Ki suchte, bekam die Time Warp
    nicht. Geschrieben wird jeder so, wie er allein im Bestand steht.
    """
    schreibweise = {band_key(b): b for f in festivals for b in f.lineup}
    return {b: [schreibweise.setdefault(band_key(n), n) for n in namen]
            for f in festivals for b in f.lineup if (namen := einzelne(b))}


def neuigkeiten(festivals: list[Festival], band_nr: dict[str, int],
                paare: dict[str, list[str]]) -> dict:
    """Seit wann wir was kennen — als Teil von `data.js`, nicht als eigene Datei.

    Die Angaben zeigen mit Zeilen- und Bandnummern in `data.js` hinein, die
    jeder Bau neu vergibt; zwei getrennte Dateien könnten aus zwei Läufen
    stammen. Nur, was es heute noch gibt. Die Daten sind Tagesnummern ab
    `beginn`: aus „2027-03-14" wird eine dreistellige Zahl.

    Mit einem gemeinsamen Auftritt kam auch jeder dazu, der daran teilnimmt —
    außer er stand schon da, allein oder in einem anderen.
    """
    zustand = neuheiten.lesen()
    if not (beginn := zustand["beginn"]):
        return {"beginn": "", "feste": [], "bands": []}
    tag0 = date.fromisoformat(beginn)
    nr = lambda datum: (date.fromisoformat(datum) - tag0).days   # noqa: E731

    feste, bands = [], []
    for n, f in enumerate(festivals):
        seit, dazu = neuheiten.zugaenge(zustand, f.kennung)
        if seit:
            feste.append([n, nr(seit)])
        schon = {x for b in f.lineup if b not in dazu for x in (b, *paare.get(b, ()))}
        for paar, datum in list(dazu.items()):
            for name in paare.get(paar, ()):
                if name not in schon:
                    dazu[name] = min(datum, dazu.get(name, datum))
        for name, datum in sorted(dazu.items()):
            if (b := band_nr.get(name)) is not None:
                bands.append([n, b, nr(datum)])
    return {"beginn": beginn, "feste": feste, "bands": bands}


def _orte(liste) -> list:
    """Name, Koordinate, Land — und, wo bekannt, Einwohner in Tausend."""
    return [[e[0], round(e[1], 3), round(e[2], 3), *e[3:5]] for e in liste]


def _staatorte(liste) -> list:
    """Orte mit Bundesstaat: „Springfield", …, „IL", Einwohner in Tausend."""
    return [[e[0], round(e[1], 3), round(e[2], 3), *e[3:6]] for e in liste]


def _plz(liste) -> list:
    return [[c, o, round(la, 3), round(lo, 3), cc] for c, o, la, lo, cc in liste]


def bauen(festivals: list[Festival]) -> dict:
    """site/data.js, geo.js, orte.js und plz.js; gibt die Kennzahlen zurück."""
    geo = lies_json(DATA / "geo.json", {})
    plz = lies_json(DATA / "plz.json", [])
    gazetteer = lies_json(DATA / "gazetteer.json", [])
    # Die große Verortungstabelle wird nicht mitversioniert; fehlt sie,
    # reichen die mitgelieferten Verzeichnisse (dann nur DE/AT/CH bei den PLZ).
    verortung = lies_json(DATA / "verortung.json", {})
    wohnort = lies_json(DATA / "wohnort.json", {})

    genre_keys = list(OBERBEGRIFFE)
    genre_ix = {k: n for n, k in enumerate(genre_keys)}
    bands: list[str] = []
    band_ix: dict[str, int] = {}

    def band_nr(name: str) -> int:
        if name not in band_ix:
            band_ix[name] = len(bands)
            bands.append(name)
        return band_ix[name]

    verorten = Verorter(festivals, geo, verortung, gazetteer, plz,
                        wohnort.get("staatorte_gross", []) + wohnort.get("staatorte", []))
    paare = gemeinsame_auftritte(festivals)
    zeilen: list[list] = []
    gebaut: list[Festival] = []          # zu jeder Zeile ihr Festival
    ausgelassen: list[str] = []
    for f in festivals:
        try:
            lat, lon, land = verorten(f)
            zeile = [
                f.name, zeit.iso(f.von), zeit.iso(f.bis), f.stadt.strip(), land, f.ort,
                in_euro(f.preis), f.preis, f.webseite, lat, lon,
                sorted(band_nr(b) for b in f.lineup),
                f.hinweis, 1 if f.abgesagt else 0,
                [genre_ix[k] for k in oberbegriffe(f.genre)],
                f.preis_start,
                besucher(f),
                # Wer nur in einem gemeinsamen Auftritt steht. In einer eigenen
                # Spalte, denn auf der Karte zählt der Auftritt, und zwar einmal
                sorted({band_nr(n) for b in f.lineup for n in paare.get(b, ())
                        if n not in f.lineup}),
            ]
            pruefe(zeile, bands, genre_keys)
        except Exception as exc:
            ausgelassen.append(f"{f.name!r}: {exc}")
            continue
        zeilen.append(zeile)
        gebaut.append(f)
    if len(ausgelassen) > HOECHSTENS_FEHLERHAFT * len(festivals):
        raise ValueError(f"{len(ausgelassen)} von {len(festivals)} Festivals sind "
                         f"fehlerhaft, zuerst {ausgelassen[0]}")

    # Geodaten: Wohnortsuche und Karte. Die veröffentlichte Fassung darf keine
    # fremden Dienste aufrufen, deshalb liegen sie bei.
    orte = gazetteer or [[k.split("|")[0], v["lat"], v["lon"], ""]
                         for k, v in geo.items() if v and v.get("lat") is not None]
    geo_js = als_javascript("GEO", {
        "places": _orte(wohnort.get("orte_klein") or orte),
        # Zweitnamen, die wie ein Ort oben lauten: „München" ist sonst ein Dorf
        "zweitnamen": _orte(wohnort.get("zweitnamen_klein", [])),
        "plz": _plz(plz),
        "world": lies_json(DATA / "welt_grob.json", []),
        "worldFine": lies_json(DATA / "welt_fein.json", []),
        # Ausschnitt, für den feine Umrisse vorliegen: lon0, lon1, lat0, lat1
        "fineBox": [FEINRAHMEN[2], FEINRAHMEN[3], FEINRAHMEN[0], FEINRAHMEN[1]],
        # Wie Postleitzahlen je Land aussehen („999-9999" → JP) und wo die
        # Bundesstaaten liegen — klein, und die Seite weiß damit, ob sie
        # plz.js überhaupt braucht.
        "plzFormen": wohnort.get("formen", {}),
        "verwaltung": wohnort.get("verwaltung", {}),
        "staatOrte": _staatorte(wohnort.get("staatorte_gross", [])),
    })
    welt_orte = wohnort.get("orte") or verortung.get("orte") or gazetteer
    welt_plz = wohnort.get("plz") or {}
    if not welt_plz:
        print("  ! wohnort.json fehlt - Postleitzahlen nur für DE/AT/CH",
              file=sys.stderr)
    orte_js = als_javascript("ORTE_WELT", {"orte": _orte(welt_orte),
                                           "zweitnamen": _orte(wohnort.get("zweitnamen", [])),
                                           "staatOrte": _staatorte(wohnort.get("staatorte", []))})
    plz_js = als_javascript("PLZ_WELT", welt_plz)

    # Kürzel und Zweitschreibweisen: In den Daten steht der ausgeschriebene
    # Name, die Suche braucht beide — sonst findet „TBS" nichts.
    aliase = lies_json(DATA / "band_aliase.json", {})
    alias_paare = [[kurz, band_ix[voll]] for kurz, voll in aliase.items()
                   if voll in band_ix and kurz.casefold() != voll.casefold()]

    datenstand = lies_json(DATA / "datenstand.json", {}) or {}
    payload = {
        # Wann gebaut wurde. Seit wöchentlich gesammelt wird, ist das nicht
        # mehr der Tag, an dem die Daten entstanden: Ein Push baut neu, ohne
        # zu sammeln, und ein zurückgehaltener Lauf ebenso.
        "generated": datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M%z"),
        # Wann gesammelt wurde, mit Uhrzeit — das steht auf der Seite
        "stand": datenstand.get("stand", ""),
        # [Anzeigename, Datum] je Quelle, die zum Bestand beiträgt
        "quellen": quellenstand(datenstand.get("quellen") or {}),
        "bands": bands,
        "bandAlias": alias_paare,
        "genres": genre_keys,
        "festivals": zeilen,
        # „1012 NL" (Land) von „1012 AB" (Postleitzahl) unterscheiden
        "laender": sorted(ISO_CODES),
        # Ausschnitt der Karte ohne Wohnort: lat0, lat1, lon0, lon1
        "dataBox": datenrahmen(zeilen),
        "minDate": frueheste_monatsgrenze(zeilen),
        # Preisgrenzen in der eigenen Währung; verglichen wird in Euro
        "kurse": dict(sorted(KURSE.items())),
        "waehrungLand": dict(sorted(WAEHRUNG_LAND.items())),
        # Die Faltungsregeln der Namenssuche, dieselben wie im Sammler
        "faltung": REGELN,
        "neu": neuigkeiten(gebaut, band_ix, paare),
        # Welcher Stand der Geodaten zu diesen Daten gehört
        "versionen": {"geo": schreiben_wenn_neu("geo.js", geo_js),
                      "orte": schreiben_wenn_neu("orte.js", orte_js),
                      "plz": schreiben_wenn_neu("plz.js", plz_js)},
    }
    schreib_text(SITE / "data.js", als_javascript("DATA", payload))

    return {
        "festivals": len(zeilen), "ausgelassen": ausgelassen,
        "neue_festivals": len(payload["neu"]["feste"]),
        "neue_bands": len(payload["neu"]["bands"]),
        "mit_koordinaten": verorten.herkunft.total(),
        "aus_plz": verorten.herkunft["plz"], "aus_cache": verorten.herkunft["cache"],
        "aus_ortsverzeichnis": verorten.herkunft["ort"],
        "aus_quelle": verorten.herkunft["quelle"],
        "berichtigt": verorten.berichtigt,
        "cache_verworfen": verorten.verworfen, "ausserhalb": verorten.ausserhalb,
        "mit_preis": sum(1 for z in zeilen if z[EURO] is not None),
        "mit_genre": sum(1 for z in zeilen if z[GENRES]),
        "mit_besucherzahl": sum(1 for z in zeilen if z[BESUCHER] is not None),
        "acts": len(bands), "orte": len(orte), "plz": len(plz),
        "welt_orte": len(welt_orte),
        "welt_plz": sum(len(v) for v in welt_plz.values()), "plz_laender": len(welt_plz),
        "bandkuerzel": len(alias_paare), "ab_datum": payload["minDate"],
        "versionen": payload["versionen"],
        "data_js_mb": (SITE / "data.js").stat().st_size / 1e6,
        "geo_js_mb": (SITE / "geo.js").stat().st_size / 1e6,
        "orte_js_mb": (SITE / "orte.js").stat().st_size / 1e6,
        "plz_js_mb": (SITE / "plz.js").stat().st_size / 1e6,
    }
