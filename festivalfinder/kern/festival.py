"""Ein Festival: was aus den Funden mehrerer Quellen wird.

Anders als ein `Fund` ist ein Festival veränderlich — beim Zusammenführen
wächst es, indem es sich aus einem zweiten Fund ergänzt. Es ist trotzdem ein
Datensatz mit festen Feldern (`slots=True`): Ein Tippfehler wirft, statt still
ein neues Feld anzulegen, das dann niemand ausliest.

Die ausgelieferte Form steht in `als_json()`. Ihre Feldnamen sind englisch und
bleiben es: `data/festivals.json` ist das Gedächtnis des Laufs, und ein
Umbau muss den Bestand der Vorwoche weiter lesen können.
"""

from dataclasses import dataclass, field
from datetime import date

from . import geld, zeit
from .fund import Fund, fund
from .text import city_key, festival_key


@dataclass(slots=True)
class Festival:
    """Eine Veranstaltung, wie sie am Ende auf der Seite steht."""

    name: str
    jahr: str = ""
    von: date | None = None
    bis: date | None = None
    stadt: str = ""
    land: str = ""
    ort: str = ""                                   # Spielstätte
    plz: str = ""
    lat: float | None = None
    lon: float | None = None
    preis: str = ""
    webseite: str = ""
    genre: str = ""
    besucher: str = ""
    hinweis: str = ""
    abgesagt: bool = False
    #: Quellenname → Adresse der Seite, von der es stammt
    quellen: dict[str, str] = field(default_factory=dict)
    #: Bandschlüssel → verbindliche Schreibweise
    bands: dict[str, str] = field(default_factory=dict)
    #: Rang der besten beteiligten Quelle; entscheidet, wessen Name gewinnt
    rang: int = 99
    #: Von `werkzeug.preisverlauf` gefüllt, sobald sich ein Preis geändert hat
    preis_start: str = ""
    preis_start_seit: str = ""
    #: Unterscheidet Festivals, die sich Name, Jahr und Ort teilen (`kennung`)
    zusatz: str = ""

    @classmethod
    def aus_fund(cls, f: Fund, rang: int) -> "Festival":
        return cls(
            name=f.name, jahr=f.jahr, von=f.von, bis=f.bis,
            stadt=f.stadt, land=f.land, ort=f.ort, plz=f.plz,
            lat=f.lat, lon=f.lon, preis=f.preis, webseite=f.webseite,
            genre=f.genre, besucher=f.besucher, hinweis=f.hinweis,
            abgesagt=f.abgesagt, rang=rang,
        )

    @property
    def kennung(self) -> str:
        """Dasselbe Festival über Läufe hinweg wiedererkennen.

        Nicht die Zeilennummer und nicht der Name: Die Nummer verschiebt sich
        bei jedem Lauf, und der Name schwankt zwischen den Quellen. Der
        Schlüssel aus Name, Jahrgang und Ort überlebt beides — die
        Preisgeschichte und das Tagebuch der Neuzugänge hängen daran.

        Zwei Ausgaben eines Jahres oder zwei gleichnamige Feste in zwei Ländern
        teilen sich diesen Schlüssel; sie trennt der `zusatz`.
        """
        grund = f"{festival_key(self.name)}|{self.jahr}|{city_key(self.stadt)}"
        return f"{grund}|{self.zusatz}" if self.zusatz else grund

    @property
    def lineup(self) -> list[str]:
        """Die Acts, alphabetisch — so stehen sie auf der Karte."""
        return sorted(set(self.bands.values()), key=str.casefold)

    @property
    def location(self) -> str:
        """„Kiel, DE" — Ort und Land in einem Feld, für Liste und Suche."""
        return ", ".join(x for x in (self.stadt, self.land) if x)

    def als_json(self) -> dict:
        """Die ausgelieferte Form. Reihenfolge und Namen sind eine Zusage."""
        lineup = self.lineup
        return {
            "name": self.name,
            "year": self.jahr,
            "date_from": zeit.deutsch(self.von),
            "date_to": zeit.deutsch(self.bis),
            "city": self.stadt,
            "country": self.land,
            "venue": self.ort,
            "plz": self.plz,
            "lat": self.lat,
            "lon": self.lon,
            "location": self.location,
            "price": self.preis,
            "website": self.webseite,
            "genre": self.genre,
            "visitors": self.besucher,
            "note": self.hinweis,
            "cancelled": self.abgesagt,
            "sources": self.quellen,
            "price_start": self.preis_start,
            "price_start_seit": self.preis_start_seit,
            "lineup": lineup,
            "lineup_count": len(lineup),
        }

    @classmethod
    def aus_json(cls, d: dict) -> "Festival":
        """Zurück aus der ausgelieferten Form: für die Bauschritte und für die
        vergangenen Ausgaben, die der nächste Lauf aus dem Bestand übernimmt.

        Auch das geht durch den Trichter (`fund`): Ein Push baut aus dem Bestand
        des letzten Laufs, und der ist womöglich älter als eine Regel, die jetzt
        gilt. Ebenso geht ein Startpreis, der keiner ist.
        """
        quellen = dict(d["sources"])
        preis = "" if geld.aus_bahnwerbung(d["price"], quellen) else d["price"]
        f = cls.aus_fund(fund(
            "", "", d["name"], jahr=d["year"],
            von=zeit.aus_deutsch(d["date_from"]), bis=zeit.aus_deutsch(d["date_to"]),
            stadt=d["city"], land=d["country"], ort=d["venue"], plz=d["plz"],
            lat=d["lat"], lon=d["lon"], preis=preis, webseite=d["website"],
            genre=d["genre"], besucher=d["visitors"], hinweis=d["note"],
            abgesagt=d["cancelled"]), rang=99)
        f.quellen = quellen
        f.bands = {b: b for b in d["lineup"]}
        start = d["price_start"]
        if geld.hat_sich_geaendert(start, f.preis) and not geld.aus_bahnwerbung(start):
            f.preis_start, f.preis_start_seit = start, d["price_start_seit"]
        return f
