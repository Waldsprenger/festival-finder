"""festivalinfo.nl — die Festivalagenda der Niederlande und Belgiens.

Rund 2.000 Ausgaben für 2026 und 2027 (Sitemap, Dezember 2026), mit Termin,
Ort, Preis und Line-up. Das alles steht schon im Datenblatt der Monatsansicht
(schema.org), je Festival ein Block, und die Monatsansicht zeigt jeden Monat
ganz: im Juli 2026 257 Festivals auf einer Seite, ohne Blättern. Gelesen werden
deshalb 13 Monatsseiten statt rund 2.000 Festivalseiten. Die robots.txt
verlangt eine Sekunde Abstand; der Abrufer hält ihn von selbst ein.

Die offizielle Seite eines Festivals nennt die Monatsansicht nicht (`organizer`
ist leer), eine Spielstätte auch nicht: `location.name` wiederholt nur den
Namen des Festivals.

Die Quelle ruht, bis der Betreiber zustimmt. Sein Urheberrechtshinweis
verbietet, ohne vorherige ausdrückliche Zustimmung irgendetwas von der Seite
zu vervielfältigen, zu speichern oder zu veröffentlichen (geprüft im Dezember
2026). Bis dahin bekommt sie keine einzige Anfrage, auch keine Prüfung. Stimmt
er zu, genügt es, `ruht` zu leeren.
"""

from datetime import date

from ..kern import zeit
from ..kern.fund import Fund, fund
from ..kern.geld import KURSE, betrag
from ..kern.text import feld
from ..netz import Abrufer, erstes_objekt, json_ld_events
from .basis import Quelle, acts_aus_datenblatt, ohne_jahr

FI = "https://www.festivalinfo.nl"
#: Der laufende Monat und die zwölf danach
MONATE = 13


def monatsseite(jahr: int, monat: int) -> str:
    return f"{FI}/festivals/?type_select=maand&maand={monat:02d}&jaar={jahr}"


def monate(ab: date, anzahl: int = MONATE) -> list[tuple[int, int]]:
    """(Jahr, Monat) für `anzahl` Monate, beginnend mit dem von `ab`."""
    return [(ab.year + (ab.month - 1 + i) // 12, (ab.month - 1 + i) % 12 + 1)
            for i in range(anzahl)]


def ab_preis(angebote) -> str:
    """Der günstigste Preis der Angebote („ab EUR 13,75"); leer, wo keins
    einen nennt — bei zwei Dritteln der Festivals."""
    preise = []
    for a in angebote if isinstance(angebote, list) else [angebote]:
        if isinstance(a, dict) and (wert := betrag(feld(a.get("price")))):
            preise.append((wert, feld(a.get("priceCurrency")) or "EUR"))
    if not preise:
        return ""
    # Verglichen in Euro: 24 Pfund kosten mehr als 25 Euro
    wert, waehrung = min(preise, key=lambda p: p[0] * KURSE.get(p[1], 1))
    return f"ab {waehrung} " + f"{wert:.2f}".replace(".", ",")


class FestivalInfo(Quelle):
    name = "festivalinfo"
    startseite = FI
    zweck = "Niederlande und Belgien, mit Preisen und Line-up"
    ruht = ("ihr Urheberrechtshinweis verlangt für jede Nutzung eine vorherige "
            "Zustimmung, und die steht noch aus")

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        raise NotImplementedError("diese Quelle liest ihre Festivals aus der Monatsansicht")

    def sammeldatei(self, netz: Abrufer, seit: int) -> list[Fund]:
        return self.monate_lesen(netz, seit, date.today())

    def monate_lesen(self, netz: Abrufer, seit: int, heute: date) -> list[Fund]:
        """Die Festivals der Monatsseiten ab dem laufenden Monat.

        Fehlt eine Monatsseite, gilt der ganze Abruf als gescheitert: Was eine
        Sammelquelle liefert, ist ihre ganze Antwort, und die Festivals des
        fehlenden Monats fielen sonst aus dem Bestand. So springt der letzte
        Stand ein.
        """
        ab = max(date(heute.year, heute.month, 1), date(seit, 1, 1))
        funde: dict[str, Fund] = {}
        for jahr, monat in monate(ab):
            if not (html := netz.fetch(seite := monatsseite(jahr, monat))):
                netz.melde(f"Monatsseite nicht ladbar: {seite}")
                return []
            # Wer über zwei Monate geht, steht auf beiden Seiten
            for d in json_ld_events(html):
                if (f := self.festival(d)) and f.url not in funde:
                    funde[f.url] = f
        return list(funde.values())

    def festival(self, d: dict) -> Fund | None:
        """Ein Datenblatt der Monatsansicht als Fund."""
        url = feld(d.get("url")) or feld(d.get("@id"))
        roh = feld(d.get("name"))
        if not (url.startswith(FI) and (name := ohne_jahr(roh))):
            return None
        platz = erstes_objekt(d.get("location"))
        anschrift = erstes_objekt(platz.get("address"))
        spielstaette = feld(platz.get("name"))
        return fund(
            self.name, url, name,
            von=zeit.aus_iso(d.get("startDate")), bis=zeit.aus_iso(d.get("endDate")),
            stadt=feld(anschrift.get("addressLocality")),
            land=feld(anschrift.get("addressCountry")),
            ort="" if spielstaette.casefold() == roh.casefold() else spielstaette,
            preis=ab_preis(d.get("offers")),
            abgesagt="cancel" in feld(d.get("eventStatus")).lower(),
            lineup=acts_aus_datenblatt(d),
        )
