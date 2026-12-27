"""Preise: lesen, prüfen, vergleichen, umrechnen — an einer Stelle.

Fünf Fragen, fünf Funktionen:

* `ist_preis(text)` — steht da überhaupt ein Preis? Auf einer Seite stand
  „Preis: Pop Punk"; das Genre war ins Preisfeld gerutscht.
* `betrag(text)` — welche Zahl steht da? „8.900.00" ist 8900,00.
* `einstieg(text)` — was kostet der günstigste Einstieg, in der Währung der
  Quelle?
* `hat_sich_geaendert(start, jetzt)` — kostet es heute etwas anderes als am
  Anfang?
* `in_euro(text)` — dasselbe in Euro. Danach wird auf der Seite gefiltert und
  sortiert.
"""

import re

from .text import clean

#: Der Tag, von dem die Kurse stammen. Sie dürfen altern: In einem Jahr
#: verschiebt sich ein Kurs selten um mehr als zehn Prozent, und mehr
#: Genauigkeit geben die Preisangaben der Quellen nicht her.
KURSE_VOM = "2026-12-24"

#: Was ein Euro kostet, so wie es die Europäische Zentralbank veröffentlicht:
#: Zum Erneuern schreibt man ihre Tabelle ab (README, „Koordinaten und Preise").
JE_EURO = {
    "AUD": 1.6412, "BRL": 6.0418, "CAD": 1.5362, "CHF": 0.9249, "CNY": 7.1433,
    "CZK": 24.493, "DKK": 7.4748, "GBP": 0.83718, "HKD": 8.3825, "HUF": 365.58,
    "IDR": 19709.66, "ILS": 3.5323, "INR": 99.3505, "ISK": 135.80, "JPY": 173.21,
    "KRW": 1427.52, "MXN": 21.3220, "MYR": 4.4481, "NOK": 10.6640, "NZD": 1.9855,
    "PHP": 68.560, "PLN": 4.4243, "RON": 5.3489, "SEK": 11.2380, "SGD": 1.3894,
    "THB": 36.267, "TRY": 55.1905, "USD": 1.0695, "ZAR": 18.9841,
}

#: Dasselbe umgekehrt, Euro je Einheit — nur für Filter und Sortierung. Die
#: Seite bietet genau diese Währungen für die Preisgrenze an.
KURSE = {"EUR": 1.0, **{w: float(f"{1 / n:.4g}") for w, n in JE_EURO.items()}}

#: Welche Währung in welchem Land gilt — nur die mit Kurs. Eine Grenze in einer
#: Währung, die niemand umrechnen kann, wäre eine Zahl ohne Bedeutung.
WAEHRUNG_LAND = {
    "CH": "CHF", "LI": "CHF",
    "GB": "GBP", "GG": "GBP", "JE": "GBP", "IM": "GBP", "GI": "GBP",
    "US": "USD", "EC": "USD", "SV": "USD", "PA": "USD",
    "DK": "DKK", "GL": "DKK", "FO": "DKK",
    "SE": "SEK", "NO": "NOK", "SJ": "NOK", "IS": "ISK",
    "PL": "PLN", "CZ": "CZK", "HU": "HUF", "RO": "RON", "TR": "TRY",
    "CA": "CAD", "MX": "MXN", "BR": "BRL", "AU": "AUD", "NZ": "NZD",
    "JP": "JPY", "KR": "KRW", "CN": "CNY", "HK": "HKD", "SG": "SGD",
    "MY": "MYR", "TH": "THB", "PH": "PHP", "ID": "IDR", "IN": "INR",
    "IL": "ILS", "ZA": "ZAR",
}

#: Was statt des Kürzels dasteht: „VVK 145 £" sind keine 145 €, und Sweden Rock
#: nennt seinen Preis in „SKR"
_SCHREIBWEISEN = {"€": "EUR", "EURO": "EUR", "EUROS": "EUR", "£": "GBP", "PFUND": "GBP",
                  "SKR": "SEK"}

#: Die Währungen als Muster. Hinter einem Wort darf kein Buchstabe folgen,
#: sonst wären „10 Rondellkarten" rumänische Lei.
WAEHRUNG = "(?:€|£|(?:" + "|".join(
    [*KURSE, *(w for w in _SCHREIBWEISEN if w.isalpha())]) + r")(?![^\W\d_]))"

#: Eine Zahl mit allem, was Quellen zwischen ihre Ziffern setzen: „1.234,56",
#: „1,234.56", „1234", „1'200", „1 200", „109 ,90" — und dem Strich hinter
#: runden Beträgen („49,-"). Was davon Tausender trennt, sagt erst `_zahl`.
#: Ein Leerzeichen tut es nur in einer schlichten Zahl: „16.04.2027 120 €" sind
#: Tag und Preis, und „VVK1 150 €" ist die erste Verkaufsstufe.
ZAHL = (r"(?:(?<![^\W_])\d{1,3}(?:\s\d{3})+(?!\d)|(?<!\d)\d+)"
        r"(?:[.,'’]\d+| ,\d\d(?!\d))*(?:[.,]\s?[-–—]{1,2}(?!\s?\d))?")
_SPANNE = rf"{ZAHL}(?:\s*(?:-|–|bis)\s*{ZAHL})?"

#: Ein Preis: eine Zahl oder Spanne unmittelbar an einer Währung
_PREIS = re.compile(rf"{_SPANNE}\s*{WAEHRUNG}|{WAEHRUNG}\s*{_SPANNE}", re.I)
_WAEHRUNG = re.compile(WAEHRUNG, re.I)
_ZAHL = re.compile(ZAHL)

#: Ohne jede Währung („VVK 42,95 (Stufe 2)") zählt nur die schlichte Form. Bis
#: Weihnachten 2026 galt dann die erste Zahl als Euro, gleich wo sie stand: „ab
#: CLP 175000,00" kostete 175 €, „VVK-Start am 4.12." vier.
_OHNE_WAEHRUNG = re.compile(rf"\s*(?:(?:ab|VVK|AK|TK)\s+)*"
                            rf"(?!\d{{1,2}}\.\d{{1,2}}\.|20\d\d\b)({ZAHL})"
                            rf"(?:\s*(?:-|–|bis)\s*{ZAHL})?\s*(?:$|[(|])", re.I)

_ZIFFER_AB_EINS = re.compile(r"[1-9]")
_GRUPPENZEICHEN = re.compile(r"[\s'’]|[.,]\s?[-–—]+$")

#: Freier Eintritt ist eine Preisangabe, auch ohne Zahl — „Spende" und „zahl
#: was du willst" eingeschlossen.
KOSTENLOS = re.compile(r"kos?tenlos|gratis|freier eintritt|umsonst|frei\b|spende|"
                       r"zahl[,]?\s*was|pay what", re.I)

#: Was es zusätzlich zur Karte zu kaufen gibt, bis zum nächsten Strich. „VVK
#: 119 € | Camping VVK 15 €" kostet 119 €, nicht 15 — „mit Camping" dagegen ist
#: eine ganze Karte. In den Quellen steht auch „Camoing" und „Cmaping".
_NEBENKOSTEN = re.compile(r"(?<!mit )(?<!ohne )(?<!inkl\. )(?<!inklusive )"
                          r"\b(?:campi\w*|camper\w*|camoing|cmaping|zelte?n?|parken|"
                          r"(?:zelt|park)(?:platz|ticket)\w*|wohnmobil\w*|caravan\w*|"
                          r"shuttle\w*|\w*pfand)\b[^|]*", re.I)

#: Über diesem Betrag ist es kein Festivalticket mehr, sondern eine Zahl aus
#: einem anderen Feld.
OBERGRENZE = 5000
#: Darunter hat die Quelle Nullen verloren: „ab KRW 168,00" sind zwölf Cent,
#: gemeint waren wohl 168.000 Won. Dann lieber kein Betrag als ein falscher.
UNTERGRENZE = 1


#: Auf den Seiten von festivalsunited wirbt die Bahn mit „schon ab 12,90 Euro".
#: Bis Weihnachten 2026 galt das bei 94 Festivals als Ticketpreis. Der Leser ist
#: berichtigt, aber gespeicherte Stände tragen den Text noch — abgeschnitten, wie
#: ihn nur jener Leser hinterließ.
_BAHNWERBUNG = "ab 12,90 Eur"


def aus_bahnwerbung(preis: str, quellen=("festivalsunited",)) -> bool:
    """Stammt ein gespeicherter Preis aus der Anzeige der Bahn?"""
    return preis == _BAHNWERBUNG and "festivalsunited" in quellen


def ist_preis(roh: str) -> str:
    """Der Preistext, sofern es überhaupt einer ist; sonst leer.

    Eine Ziffer allein genügt nicht: „ab EUR ,00" ist ein leer gebliebenes
    Feld, keine Preisangabe.
    """
    text = clean(roh)
    return text if text and (_ZIFFER_AB_EINS.search(text) or KOSTENLOS.search(text)) else ""


def betrag(roh: str) -> float | None:
    """Die Zahl aus einer Preisangabe, etwa dem Preisfeld eines Datenblatts;
    None, wenn keine dasteht. „1690.00", aber auch „8.900.00" und „1.250"."""
    m = _ZAHL.search(roh or "")
    return _zahl(m[0]) if m else None


def _zahl(roh: str, hoechstens: float = float("inf")) -> float:
    """Eine Zahl, gleich in welcher Schreibweise.

    Das letzte Zeichen zwischen den Ziffern entscheidet: Folgen ihm genau drei
    Ziffern und steht kein anderes davor, trennt es Tausender („2.800 CZK",
    „1,250"), sonst die Nachkommastellen („1.650,00", „1,150.00", „49.50").
    Käme dabei mehr heraus als `hoechstens`, war es doch ein Komma: „67,920 -
    80,40 €" hat eine Null zu viel.
    """
    text = _GRUPPENZEICHEN.sub("", roh)
    stelle = max(text.rfind("."), text.rfind(","))
    if stelle < 0:
        return float(text)
    ganze, rest = re.sub(r"[.,]", "", text[:stelle]), text[stelle + 1:]
    komma, tausender = float(f"{ganze}.{rest}"), float(ganze + rest)
    if len(rest) != 3 or ("." in text and "," in text) or text.startswith("0"):
        return komma
    return tausender if tausender <= hoechstens else komma


def _preise(text: str) -> list[tuple[int, float, str]]:
    """Jeder Preis im Text als (Stelle, Betrag, Währung), Spannen mit beiden
    Enden.

    Nur Zahlen, die unmittelbar an einer Währung hängen — sonst würde „VVK 199
    EUR (Stufe 2)" als 2 EUR gelesen.
    """
    gefunden = []
    for m in _PREIS.finditer(text):
        kuerzel = _WAEHRUNG.search(m[0])[0].upper()
        waehrung = _SCHREIBWEISEN.get(kuerzel, kuerzel)
        hoechstens = OBERGRENZE / KURSE[waehrung]
        for zahl in _ZAHL.finditer(m[0]):
            wert = _zahl(zahl[0], hoechstens)
            if UNTERGRENZE <= wert * KURSE[waehrung] <= OBERGRENZE:
                gefunden.append((m.start(), wert, waehrung))
    return gefunden


def einstieg(text: str) -> tuple[float, str] | None:
    """Der günstigste Einstiegspreis als (Betrag, Währung); None, wenn er nicht
    zu ermitteln ist. Freier Eintritt ist (0, "EUR")."""
    text = _NEBENKOSTEN.sub("", text or "")
    preise = _preise(text)

    # Ein Gratis-Hinweis zählt nur vor der ersten Preisangabe: „Kostenlos bis
    # 39 EUR je Event" ist freier Eintritt, bei „VVK 45-172 EUR (Pay what you
    # can)" hebt der Nachsatz den Preis nicht auf.
    frei = KOSTENLOS.search(text)
    if frei and (not preise or frei.start() < preise[0][0]):
        return 0.0, "EUR"
    if preise:
        return min(((wert, w) for _stelle, wert, w in preise),
                   key=lambda p: p[0] * KURSE[p[1]])

    if (m := _OHNE_WAEHRUNG.match(text)) and \
            UNTERGRENZE <= (wert := _zahl(m[1], OBERGRENZE)) <= OBERGRENZE:
        return wert, "EUR"
    return None


def vergleichbar(a: tuple[float, str] | None, b: tuple[float, str] | None) -> bool:
    """Lassen sich zwei Einstiegspreise vergleichen? Nur in derselben Währung;
    freier Eintritt ist in jeder dasselbe."""
    return bool(a and b) and (a[1] == b[1] or 0 in (a[0], b[0]))


def hat_sich_geaendert(start: str, jetzt: str) -> bool:
    """Kostet der Einstieg heute etwas anderes als am Anfang?

    Gemessen am Betrag, nicht am Wortlaut: „VVK 220 €" und „VVK ab 220,00 € -
    Tickets kaufen" sind derselbe Preis. Lässt sich einer nicht lesen oder steht
    er in einer anderen Währung, weiß es niemand — das heißt nein. Ebenso, wenn
    nur etwas dazukam oder wegfiel: „VVK 59 €" gilt in „VVK 59 € | Samstag
    30 €" weiter.
    """
    if jetzt.startswith(f"{start} ") or start.startswith(f"{jetzt} "):
        return False
    a, b = einstieg(start), einstieg(jetzt)
    return vergleichbar(a, b) and a[0] != b[0]


def in_euro(text: str) -> float | None:
    """Günstigster Einstiegspreis in Euro; None, wenn nicht ermittelbar."""
    preis = einstieg(text)
    return round(preis[0] * KURSE[preis[1]], 2) if preis else None
