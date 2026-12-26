"""Festivalorte über Nominatim (OpenStreetMap) — nur die Reste.

Gefragt wird ausschließlich, was das mitgebaute Ortsverzeichnis nicht hergibt:
Orte, für die weder eine Postleitzahl noch ein Eintrag ab 1.000 Einwohnern
vorliegt. Nominatim erlaubt eine Anfrage je Sekunde und verlangt eine
Kontaktangabe im User-Agent; jede vermiedene Anfrage ist deshalb eine Sekunde
Laufzeit und ein Stück Last weniger auf einem Gratisdienst.

Ergebnis: `data/geo.json` — {"stadt|land": {"lat":.., "lon":.., "display":..}}.
Die Datei ist zugleich Cache: Einmal aufgelöste Orte werden nie erneut gefragt.

Weist Nominatim ab, antwortet es nicht oder dauert es zu lange, hört der Schritt
auf. Was offen blieb, kommt beim nächsten Lauf dran: Ein Festival ohne Punkt auf
der Karte ist zu verschmerzen, eine Seite, die deshalb nicht hinausgeht, nicht.
"""

import sys
import time

import requests

from ..kern.festival import Festival
from ..kern.orte import land_code
from ..kern.text import fold
from ..pfade import DATA, lies_json, schreib_json

GEO = DATA / "geo.json"

#: Nominatim verlangt eine Kontaktangabe im User-Agent (Nutzungsrichtlinie)
UA = "FestivalFinder/1.0 (privates Projekt; Kontakt: waldsprenger@gmail.com)"
ENDPUNKT = "https://nominatim.openstreetmap.org/search"

#: „Verboten" und „zu viele Anfragen": Dann ist für diesen Lauf Schluss
ABSAGE = (403, 429)
#: Nach so vielen Orten hintereinander ohne Antwort ist der Dienst wohl nicht da
STUMM_HOECHSTENS = 5
#: Länger fragt kein Lauf, denn erst danach entsteht die Webseite. Bis Dezember
#: 2026 gab es keine Grenze: Hätte der Dienst geschwiegen, hätten hundert offene
#: Orte 107 Minuten gekostet.
MINUTEN_HOECHSTENS = 20


class Abgewiesen(Exception):
    """Nominatim will nicht weiter gefragt werden."""


def cc(country: str) -> str:
    """Ländercode klein geschrieben, wie Nominatim ihn erwartet.

    Bei mehrdeutigen Namen liefert Nominatim den weltweit bekanntesten Ort:
    „Newark" wurde New Jersey statt England, „Hille" wurde Hilla im Irak.
    Dagegen hilft das Land aus der Quelle — es steht bei fast jedem Festival
    und ist die genauere Angabe.
    """
    code = land_code(country)
    return code.lower() if len(code) == 2 else ""


def schluessel(stadt: str, land: str) -> str:
    return f"{stadt.strip()}|{land.strip()}"


def nachschlagen(sitzung: requests.Session, stadt: str,
                 land: str) -> tuple[dict | None, bool]:
    """Koordinaten — und ob der Dienst überhaupt geantwortet hat.

    Beides auseinanderzuhalten ist wichtig: „kennt den Ort nicht" darf in den
    Cache, „war gerade nicht erreichbar" nicht. Sonst schreibt ein einziger
    Ausfall hunderte Orte auf Dauer als unauffindbar fest.

    Das Land ist Bedingung, nicht Wunsch. Es stand einmal nur im ersten
    Versuch; scheiterte der, suchte der zweite weltweit — und Nominatim
    antwortete willig: Buenos Aires lag danach in Spanien, Mumbai in Madrid,
    Jakarta in Berlin und Santiago de Chile in Kiew. 145 Orte und 179
    Festivals standen so im falschen Land.

    Eine Absage ist kein Ausfall: Sie beendet das Fragen (`Abgewiesen`).
    """
    code = cc(land)
    if code:
        versuche = [{"city": stadt, "countrycodes": code},
                    {"q": stadt, "countrycodes": code}]
    else:
        versuche = [{"city": stadt}, {"q": stadt}]

    geantwortet = False
    for params in versuche:
        params |= {"format": "jsonv2", "limit": 1, "accept-language": "de",
                   "addressdetails": 1}
        try:
            r = sitzung.get(ENDPUNKT, params=params, timeout=30)
            time.sleep(1.1)
            if r.status_code in ABSAGE:
                raise Abgewiesen(f"HTTP {r.status_code}")
            if r.status_code != 200:
                continue
            geantwortet = True
            if not (hits := r.json()):
                continue
            h = hits[0]
            # Auch mit `countrycodes` gegengeprüft: Ein Treffer, der die
            # Bedingung nicht erfüllt, ist keiner — lieber kein Punkt als ein
            # falscher.
            gefunden = (h.get("address") or {}).get("country_code", "")
            if code and gefunden and gefunden.lower() != code:
                continue
            return {"lat": float(h["lat"]), "lon": float(h["lon"]),
                    "display": h.get("display_name", "")}, True
        except Abgewiesen:
            raise
        except Exception:
            time.sleep(2.0)
    return None, geantwortet


def offene_orte(festivals: list[Festival], geo: dict) -> tuple[list, int]:
    """Was weder im Cache noch im Ortsverzeichnis steht."""
    verortung = lies_json(DATA / "verortung.json", {}) or {}
    bekannte_plz = {(c, cc_) for c, _la, _lo, cc_ in verortung.get("plz", [])}
    bekannte_orte = {(fold(n), cc_) for n, _la, _lo, cc_ in verortung.get("orte", [])}

    offen: dict[str, tuple[str, str, str]] = {}
    lokal = 0
    for f in festivals:
        stadt = (f.stadt or "").strip()
        if not stadt:
            continue
        k = schluessel(stadt, f.land)
        if k in geo:
            continue
        land = land_code(f.land)
        code = (f.plz or "").strip().replace(" ", "")
        if (code and (code, land) in bekannte_plz) or (fold(stadt), land) in bekannte_orte:
            lokal += 1
            continue
        offen.setdefault(k, (k, stadt, f.land))
    return list(offen.values()), lokal


def auffuellen(festivals: list[Festival]) -> dict:
    """Die offenen Orte erfragen und in `data/geo.json` nachtragen."""
    geo = lies_json(GEO, {}) or {}
    todo, lokal = offene_orte(festivals, geo)
    print(f"{len(geo)} im Cache, {lokal} aus dem Ortsverzeichnis, {len(todo)} offen "
          f"(~{len(todo) * 1.2 / 60:.0f} min)", flush=True)

    sitzung = requests.Session()
    sitzung.headers.update({"User-Agent": UA, "Accept-Language": "de"})

    treffer = leer = stumm = stumm_in_folge = 0
    abgewiesen, schluss = False, ""
    ende = time.monotonic() + MINUTEN_HOECHSTENS * 60
    for i, (k, stadt, land) in enumerate(todo, 1):
        if time.monotonic() >= ende:
            schluss = f"Nach {MINUTEN_HOECHSTENS} Minuten ist Schluss"
            break
        try:
            res, geantwortet = nachschlagen(sitzung, stadt, land)
        except Abgewiesen as exc:
            abgewiesen, schluss = True, f"Nominatim weist ab ({exc})"
            break
        if res:
            geo[k], treffer = res, treffer + 1
        elif geantwortet:
            geo[k], leer = {}, leer + 1      # kennt den Ort wirklich nicht
        else:
            stumm += 1                       # nicht merken, nächste Woche wieder fragen
        if i % 50 == 0 or i == len(todo):
            schreib_json(GEO, geo)
            print(f"  {i}/{len(todo)}  gefunden {treffer}, ohne Treffer {leer}"
                  + (f", ohne Antwort {stumm}" if stumm else ""), flush=True)
        stumm_in_folge = 0 if geantwortet else stumm_in_folge + 1
        if stumm_in_folge == STUMM_HOECHSTENS:
            schluss = f"{STUMM_HOECHSTENS} Orte in Folge ohne Antwort"
            break

    schreib_json(GEO, geo)
    if (offen := len(todo) - treffer - leer):
        print(f"  ! {schluss + ': ' if schluss else ''}{offen} "
              f"{'Ort bleibt' if offen == 1 else 'Orte bleiben'} offen - "
              "beim nächsten Lauf erneut", file=sys.stderr)
    return {"im_cache": len(geo), "aus_verzeichnis": lokal, "offen": offen,
            "gefunden": treffer, "ohne_treffer": leer, "ohne_antwort": stumm,
            "abgewiesen": abgewiesen,
            "mit_koordinaten": sum(1 for v in geo.values() if v)}
