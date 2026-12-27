"""Zu jedem Festival eine Koordinate — in vier Rängen.

1. **Postleitzahl**: trifft den Zustellbereich und ist damit am genauesten. Die
   große Tabelle deckt 121 Länder ab; ohne sie bleibt es bei DE/AT/CH.
2. **Ortsname im Geo-Cache** (Nominatim), sofern schon einmal gefragt — und
   sofern die Adresse des Treffers nicht ein anderes Land nennt als gesucht.
3. **Ortsname im mitgebauten Ortsverzeichnis** — für alles, was der Cache noch
   nicht kennt. Das erspart die Nachfrage bei einem fremden Dienst.
4. **Der Punkt aus dem Datenblatt der Quellseite**, aber nur, wenn er im Rahmen
   seines Landes liegt: Bei 37 Einträgen lag er im falschen Land, Lugano
   landete in Buenos Aires, Basel in Berlin.

Das Land ist Bedingung: Nennt die Quelle eines, zählen nur Postleitzahlen und
Orte dieses Landes. Ohne diese Regel standen 93 Festivals im falschen, die
Leverkusener Jazztage in Südkorea und Rolling Loud Melbourne in England.

Und zwei von drei Angaben schlagen eine: Liegt der Punkt der Quellseite bei
einem Ort des genannten Namens und der gewählte weit daneben, gilt der Punkt
der Quellseite (siehe `_quelle_hat_recht`). Kennt die Quelle die Spielstätte,
gilt ihr Punkt immer vor dem bloßen Ortsnamen (`_spielstaette`).

Warum der Cache vor dem Ortsverzeichnis steht: Bei mehrdeutigen Namen wählen
beide verschieden — „Bernau" gibt es dreimal in Deutschland. Keiner hat
nachweislich recht, deshalb bleibt es bei der Antwort, die schon in den Daten
steht, statt bestehende Koordinaten ohne Grund zu verschieben.
"""

import math
from collections import Counter, defaultdict

from ..kern.festival import Festival
from ..kern.orte import GEHOERT_ZU, entfernung, land_code
from ..kern.text import fold

#: Zwei von drei, in Kilometern: So weit muss der gewählte Punkt neben dem der
#: Quellseite liegen und so nah dieser an einem gleichnamigen Ort.
WEIT_DANEBEN = 40
NAH_AM_ORT = 25
#: Gegen eine Postleitzahl strenger: Das Wudzdog Open Air spielt in Dornstadt
#: bei Auhausen, die Quellseite zeigt elf Kilometer neben das größere Dornstadt
#: bei Ulm. Wo die Postleitzahl wirklich irrte, waren es keine sieben.
NAH_TROTZ_PLZ = 10

#: festivalabroad nennt den Punkt der Spielstätte. Der von festivalsunited ist
#: oft ein Ersatz, die Mitte Deutschlands oder Basel für die ganze Schweiz.
KENNT_SPIELSTAETTE = "festivalabroad"
NUR_UNGEFAEHR = "festivalsunited"
#: Stimmt eine der beiden Zahlen so genau, in Grad, und die andere gar nicht,
#: ist sie vertippt: Rockaway Beach in Bognor Regis fehlt das Minus der Länge.
VERTIPPT = 0.02

#: Wo GeoNames nur den vorderen Teil der Postleitzahl führt („PO30 2DN" als
#: „PO30", „5991 XC" als „5991"), und wie viele Zeichen hinten fehlen.
PLZ_REST = {"GB": 3, "IE": 4, "CA": 3, "NL": 2}


def laender_rahmen(orte: list) -> dict[str, tuple[float, float, float, float]]:
    """Grobe Umrisse je Land aus dem Ortsverzeichnis: (lat0, lat1, lon0, lon1)."""
    rahmen: dict[str, list[float]] = {}
    for _name, lat, lon, cc in orte:
        if not cc:
            continue
        r = rahmen.setdefault(cc, [90.0, -90.0, 180.0, -180.0])
        r[0], r[1] = min(r[0], lat), max(r[1], lat)
        r[2], r[3] = min(r[2], lon), max(r[3], lon)
    return {cc: tuple(r) for cc, r in rahmen.items()}


def _widerspruch(code: str, anzeige: str | None) -> bool:
    """Nennt die Adresse des Geokodierers ein anderes Land als erwartet?

    Nur ein klarer Widerspruch zählt: Lässt sich das letzte Glied der Adresse
    keinem Kürzel zuordnen — Nominatim schreibt deutsch, und ein paar Namen
    kennt die Liste nicht —, bleibt es beim Erwarteten. Lieber einen falschen
    behalten als zehn richtige verwerfen. Und ein Gebiet, dessen Anschrift auf
    den Mutterstaat lautet, widerspricht ihm nicht: Chek Lap Kok liegt in
    Hongkong und die Adresse endet auf „China".
    """
    gefunden = land_code((anzeige or "").rsplit(",", 1)[-1])
    if len(gefunden) != 2 or gefunden == code:
        return False
    return GEHOERT_ZU.get(code) != gefunden


def platzhalter(festivals: list[Festival]) -> set[tuple[float, float]]:
    """Koordinaten, die für mehrere verschiedene Orte herhalten müssen.

    Die Quelle setzt bei unbekanntem Ort gern den Landesmittelpunkt ein —
    51.5/10.5 steht dreizehnmal da, quer durch Deutschland und die Schweiz. Ein
    echter Veranstaltungsort taucht zwar auch mehrfach auf, dann aber immer mit
    demselben Ortsnamen.
    """
    orte: dict[tuple[float, float], set[str]] = {}
    for f in festivals:
        if f.lat is None:
            continue
        orte.setdefault((round(f.lat, 4), round(f.lon, 4)), set()).add(
            (f.stadt or "").casefold())
    return {k for k, v in orte.items() if len(v) >= 3}


class Verorter:
    """Findet zu jedem Festival eine Koordinate und zählt mit, woher sie kam."""

    def __init__(self, festivals: list[Festival], geo: dict, verortung: dict,
                 gazetteer: list, plz: list, staatorte: list = ()):
        #: Woher die Punkte kamen: „plz", „cache", „ort" oder „quelle"
        self.herkunft: Counter[str] = Counter()
        #: So oft setzte sich die Quellseite gegen die ersten drei Ränge durch
        self.berichtigt = 0
        #: Cache-Einträge, deren Adresse ein anderes Land nannte
        self.verworfen = 0
        #: Festivals, deren Punkt nicht in ihrem Land liegt. Gemeldet, nicht
        #: verworfen: Im Outback steht auch ein richtiger Punkt weitab.
        self.ausserhalb: list[str] = []

        self._plz_tabellen(verortung.get("plz") or
                           [[c, la, lo, cc] for c, _o, la, lo, cc in plz])
        self._geo_tabellen(geo)

        # Ortsverzeichnis: gefaltete Namen, weil GeoNames „Zürich" schreibt und
        # die Quellen mal „Zurich", mal „Zuerich". Es führt je Name und Land nur
        # den größten Ort; `staatorte` bringt für die USA, Kanada und Australien
        # die übrigen, denn dort gibt es die meisten Namen mehrmals.
        orte = verortung.get("orte") or gazetteer
        self.nach_ort: dict[tuple[str, str], list[tuple]] = defaultdict(list)
        self.kacheln: dict[str, set[tuple[int, int]]] = defaultdict(set)
        for name, lat, lon, cc in orte:
            self.nach_ort[fold(name), cc].append((lat, lon))
            # Réunion zählt für RE und für Frankreich
            for land in (cc, GEHOERT_ZU.get(cc, cc)):
                self.kacheln[land].add((math.floor(lat), math.floor(lon)))
        for name, lat, lon, cc, *_ in staatorte:
            self.nach_ort[fold(name), cc].append((lat, lon))

        self.rahmen = laender_rahmen(orte)
        self.verdaechtig = platzhalter(festivals)

    def _plz_tabellen(self, tabelle) -> None:
        """Postleitzahl → Koordinate, einmal mit Land und einmal ohne.

        Der zweite Index fängt Einträge ohne Landesangabe ab, ohne dafür die
        ganze Tabelle zu durchlaufen; mehrdeutige Codes fallen dabei weg.
        """
        self.nach_plz: dict[tuple[str, str], tuple] = {}
        self.nur_plz: dict[str, tuple] = {}
        mehrdeutig: set[str] = set()
        for code, lat, lon, cc in tabelle:
            self.nach_plz.setdefault((code, cc), (lat, lon))
            if code in self.nur_plz and self.nur_plz[code][2] != cc:
                mehrdeutig.add(code)
            self.nur_plz.setdefault(code, (lat, lon, cc))
        for code in mehrdeutig:
            self.nur_plz.pop(code, None)

    def _geo_tabellen(self, geo: dict) -> None:
        """Der Geo-Cache liegt unter der ursprünglichen Landesschreibweise.

        „Wacken|Deutschland" — die Festivals tragen inzwischen das Kürzel. Ein
        normalisierter Index erspart das erneute Geokodieren. Alte Einträge
        ganz ohne Land („Melbourne|") zählen für das Land ihrer Adresse und für
        kein anderes: Dieses Melbourne liegt in Derbyshire.

        Geprüft wird er wie jede andere Herkunft auch — nur nicht am
        Landesrahmen: Der entsteht aus Ortsnamen und reicht nicht bis Réunion,
        Puerto Rico oder Spitzbergen. Es zählt, was der Geokodierer selbst über
        seinen Treffer sagt: Nennt seine Adresse ein anderes Land als der
        Schlüssel, gilt der Treffer nicht. Der Cache war die einzige der vier
        Herkünfte ganz ohne Prüfung — und trug Buenos Aires nach Spanien,
        Jakarta nach Berlin und Hongkong nach Paris.
        """
        self.cache_mit_land: dict[tuple[str, str], tuple] = {}
        self.cache_ohne_land: dict[str, tuple[tuple, str]] = {}
        nach_adresse: dict[tuple[str, str], tuple] = {}
        for schluessel, wert in geo.items():
            if not wert or wert.get("lat") is None:
                continue
            ort, _, land = schluessel.partition("|")
            ort, code = ort.strip().casefold(), land_code(land)
            punkt = (wert["lat"], wert["lon"])
            if code and _widerspruch(code, wert.get("display")):
                self.verworfen += 1
                continue
            if code:
                self.cache_mit_land.setdefault((ort, code), punkt)
            else:
                # Fehlt in der Quelle die Landesangabe, liefert sie der
                # Geokodierer als letztes Glied seiner Adresse mit
                # („..., Deutschland").
                code = land_code((wert.get("display") or "").rsplit(",", 1)[-1])
                nach_adresse.setdefault((ort, code), punkt)
            self.cache_ohne_land.setdefault(ort, (punkt, code))
        # Die Antwort auf die Frage mit Land geht vor
        self.cache_mit_land = nach_adresse | self.cache_mit_land

    def __call__(self, f: Festival) -> tuple[float | None, float | None, str]:
        """Koordinate und (gegebenenfalls ergänztes) Land eines Festivals."""
        stadt, code = f.stadt.strip(), (f.plz or "").replace(" ", "")
        herkunft, punkt, land = self._nachschlagen(stadt, f.land.strip(), code)

        if (quelle := self.quellkoordinate(f, land)):
            if not punkt:
                herkunft, punkt = "quelle", quelle
            elif (self._quelle_hat_recht(quelle, punkt, herkunft, stadt, land, code)
                  or not code and self._spielstaette(f, quelle, punkt)):
                self.berichtigt += entfernung(*quelle, *punkt) > WEIT_DANEBEN
                herkunft, punkt = "quelle", quelle
        if not punkt:
            return None, None, land

        self.herkunft[herkunft] += 1
        if not self.im_land(*punkt, land):
            self.ausserhalb.append(f"{f.name} ({stadt or '?'}, {land})")
        return *punkt, land

    def _nachschlagen(self, stadt: str, land: str, code: str):
        """Die ersten drei Ränge: Herkunft, Punkt und Land.

        Ohne Landesangabe genügt eine Postleitzahl, die es nur in einem Land
        gibt, oder der Ort, den der Geokodierer beim bloßen Namen nannte;
        beide bringen ihr Land mit.
        """
        if code:
            if (punkt := self.nach_plz.get((code, land))):
                return "plz", punkt, land
            if not land and code in self.nur_plz:
                lat, lon, land = self.nur_plz[code]
                return "plz", (lat, lon), land
        if not stadt:
            return "", None, land
        if not land and stadt.casefold() in self.cache_ohne_land:
            punkt, land = self.cache_ohne_land[stadt.casefold()]
            return "cache", punkt, land
        if (punkt := self.cache_mit_land.get((stadt.casefold(), land))):
            return "cache", punkt, land
        if (punkte := self.nach_ort.get((fold(stadt), land))):
            return "ort", punkte[0], land
        return "", None, land

    def _quelle_hat_recht(self, quelle: tuple, punkt: tuple, herkunft: str,
                          stadt: str, land: str, code: str) -> bool:
        """Zwei von drei: Quellseite und Ortsname gegen den gewählten Punkt.

        Die Postleitzahl ist mitunter die des Veranstalterbüros (Mallorca Live
        stand auf Ibiza), und einen Ortsnamen gibt es im selben Land oft
        mehrmals: Das Dublin Irish Festival ist in Ohio, das größte Dublin der
        USA in Kalifornien. Die Quellseite allein zählt nicht: Bei der Festung
        Königstein zeigt sie in den Taunus, und die Postleitzahl hat recht.

        Statt des Namens zeugt auch der vordere Teil der Postleitzahl: Das Isle
        of Wight Festival steht mit „Newport, PO30 2DN" da, und das größte
        Newport liegt in Wales.
        """
        if entfernung(*quelle, *punkt) <= WEIT_DANEBEN:
            return False
        nah = NAH_TROTZ_PLZ if herkunft == "plz" else NAH_AM_ORT
        # Den Geo-Cache nur fragen, wenn das Verzeichnis den Namen nicht kennt:
        # Auch er nahm bei „Königstein" den Taunus.
        zeugen = (list(self.nach_ort.get((fold(stadt), land), ()))
                  or [self.cache_mit_land.get((stadt.casefold(), land))])
        if land in PLZ_REST:
            zeugen.append(self.nach_plz.get((code[:-PLZ_REST[land]], land)))
        return any(z and entfernung(*quelle, *z) <= nah for z in zeugen)

    @staticmethod
    def _spielstaette(f: Festival, quelle: tuple, punkt: tuple) -> bool:
        """Kennt die Quellseite die Spielstätte, und der gewählte Punkt kam nur
        vom Ortsnamen?

        In der Nähe ist ihr Punkt der genauere: Das Winnipeg Folk Festival liegt
        31 Kilometer vor der Stadt. Weit daneben liegt meist der Ortsname, denn
        kleine Orte fehlen im Verzeichnis, und dann gewinnt der gleichnamige
        größere: Das Gorge Amphitheatre in George, Washington, lag in Iowa. Von
        170 solchen Festivals hatte bei neun von zehn die Quellseite recht.
        """
        if KENNT_SPIELSTAETTE not in f.quellen or NUR_UNGEFAEHR in f.quellen:
            return False
        return (entfernung(*quelle, *punkt) <= WEIT_DANEBEN
                or min(abs(quelle[0] - punkt[0]), abs(quelle[1] - punkt[1])) > VERTIPPT)

    def im_land(self, lat: float, lon: float, land: str) -> bool:
        """Kennt das Verzeichnis im Umkreis von ein, zwei Grad einen Ort dieses
        Landes? Feiner als der Rahmen, der bei den USA von Hawaii bis Maine
        reicht und halb Kanada und Mexiko einschließt."""
        kacheln = self.kacheln.get(land)
        return not kacheln or any(
            (math.floor(lat) + i, math.floor(lon) + j) in kacheln
            for i in (-1, 0, 1) for j in (-1, 0, 1))

    def im_rahmen(self, lat: float, lon: float, land: str) -> bool:
        """Liegt der Punkt im groben Umriss seines Landes?

        Ein Grad Zugabe, weil der Umriss aus Ortsnamen entsteht und an den
        Rändern ausfranst — Inseln und Exklaven sonst ausgeschlossen wären.
        Für ein Land ohne Umriss gilt die Frage als beantwortet.
        """
        r = self.rahmen.get(land)
        return not r or (r[0] - 1 <= lat <= r[1] + 1 and r[2] - 1 <= lon <= r[3] + 1)

    def quellkoordinate(self, f: Festival, land: str) -> tuple[float, float] | None:
        """Koordinate der Quellseite, sofern sie zum Land passt."""
        if f.lat is None or f.lon is None:
            return None
        if (round(f.lat, 4), round(f.lon, 4)) in self.verdaechtig:
            return None
        return (f.lat, f.lon) if self.im_rahmen(f.lat, f.lon, land) else None
