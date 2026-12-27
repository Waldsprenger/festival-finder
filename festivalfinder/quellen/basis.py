"""Was alle Verzeichnisse gemeinsam haben.

Eine Quelle beantwortet zwei Fragen: Wie komme ich an ihre Detailseiten, und
wie lese ich eine davon? Was sie unterscheidet, steht in ihrer eigenen Datei;
was mehrere gleich tun, steht hier.
"""

import re

from ..kern.fund import Fund
from ..kern.text import clean, feld, valid_band
from ..netz import Abrufer


#: Länger ist keine Überschrift. Was danach kommt, ist eine kaputte Seite, und
#: die Suchmuster rechneten daran bis in den nächsten Tag.
UEBERSCHRIFT_MAX = 300


class Quelle:
    """Ein Verzeichnis: wo seine Seiten stehen und wie man sie liest."""

    #: Kurzname, wie er in den Daten und im Bericht auftaucht
    name: str = ""
    #: Startseite — steht in der Fußnote der Webseite
    startseite: str = ""
    #: Ein Satz dazu, wofür diese Quelle gut ist
    zweck: str = ""
    #: Warum diese Quelle gerade nicht gefragt wird — leer, solange sie
    #: mitläuft. Eine ruhende Quelle bekommt bis auf eine Prüfung im Monat
    #: (`wieder_offen`) keine Anfrage, gilt aber auch nicht als ausgefallen.
    ruht: str = ""
    #: Warum diese Quelle nicht mehr abgerufen wird, obwohl ihr letzter Stand
    #: noch zu sehen ist — leer, solange sie gefragt wird. Sie bekommt gar
    #: keine Anfrage, auch keine nach der robots.txt, und bleibt im Bestand,
    #: bis ihr Stand zu alt ist.
    angehalten: str = ""
    #: So viele Tage gilt ihr letzter Stand, bevor sie wieder gefragt wird. Die
    #: Vorgabe hält, was den Betreibern zugesagt ist: höchstens einmal je Woche,
    #: auch wenn jemand den Lauf von Hand noch einmal startet. Mehr steht bei
    #: Verzeichnissen, die sich kaum ändern und viele Seiten haben — jeder Abruf
    #: dort ist Last ohne Neuigkeit.
    takt_tage: int = 6

    def adressen(self, netz: Abrufer, seit: int) -> list[str]:
        """Die Detailseiten ab Jahrgang `seit`."""
        return []

    def ganz(self, html: str) -> bool:
        """Ist diese Detailseite ganz angekommen? Wenn nicht, wird sie noch
        zweimal gefragt und nicht gespeichert. Jede der 22.000 Seiten, die im
        Dezember 2026 im Speicher lagen, endet mit `</html>`."""
        return "</html" in html[-2000:].lower()

    def lesen(self, netz: Abrufer, url: str, html: str) -> Fund | None:
        """Eine Detailseite auswerten; None, wenn nichts Brauchbares dasteht."""
        raise NotImplementedError

    def sammeldatei(self, netz: Abrufer, seit: int) -> list[Fund] | None:
        """Quellen, die alles in einer Liste oder Datei führen, überschreiben das."""
        return None

    def wieder_offen(self, netz: Abrufer, seit: int) -> bool | None:
        """Gibt eine ruhende Quelle wieder heraus, was sie gesperrt hat?
        Mit so wenigen Anfragen wie möglich; None heißt: nicht prüfbar."""
        return None


# --------------------------------------------------------------------------
# Hilfen, die mehrere Leser brauchen
# --------------------------------------------------------------------------

_JAHR = re.compile(r"\b(20\d{2})\b")
#: „Wacken Open Air 2026", „Veerplas Festival - 2026"
_JAHR_HINTEN = re.compile(r"\s*(?:[-–|]\s*)?\b20\d{2}\b\s*$")


def jahr_aus(text: str) -> str:
    """Das erste Jahr 20xx im Text, sonst leer."""
    return m.group(1) if (m := _JAHR.search(text or "")) else ""


def ohne_jahr(name: str) -> str:
    """Der Name ohne angehängtes Jahr — bleibt nichts übrig, der ganze Name."""
    return _JAHR_HINTEN.sub("", name).strip() or name


def felder(flach: str, muster: dict[str, str],
           leer: re.Pattern | None = None) -> dict[str, str]:
    """Beschriftete Felder aus dem geglätteten Seitentext.

    Bei festival-alarm und festivalhopper stehen die Werte über mehrere Zeilen
    verteilt. Gelesen wird deshalb jedes Feld von seiner Beschriftung bis zur
    nächsten bekannten; leer gilt, was `leer` trifft.
    """
    raus: dict[str, str] = {}
    for schluessel, regel in muster.items():
        m = re.search(regel, flach, re.S)
        wert = clean(m.group(1)) if m else ""
        if wert and not (leer and leer.match(wert)):
            raus[schluessel] = wert
    return raus


def erster_link(s, *, ausser: str = "", text: str = "", titel: str = "",
                ziel_im_text: bool = False, weg: str = "") -> str:
    """Der erste externe Verweis einer Seite, der zu den Bedingungen passt.

    `ausser`: Teil der Adresse, der den Verweis ausschließt (die Quelle
    selbst). `text`/`titel`: Muster, die Beschriftung oder Titel treffen
    müssen. `ziel_im_text`: Die Beschriftung nennt die Adresse selbst
    („www.wacken.com"). `weg`: Adressen, die keine Festivalseite sind.
    """
    for a in s.find_all("a", href=True):
        ziel = a["href"].strip()
        if not ziel.startswith("http") or (ausser and ausser in ziel):
            continue
        if weg and re.search(weg, ziel, re.I):
            continue
        beschriftung = clean(a.get_text()).lower()
        if text and not (re.search(text, beschriftung, re.I)
                         or (titel and re.search(titel, clean(a.get("title", "")), re.I))):
            continue
        if ziel_im_text and beschriftung.replace("www.", "") not in ziel.lower():
            continue
        return ziel
    return ""


def acts_aus_datenblatt(d: dict) -> list[str]:
    """performer eines schema.org-Blocks: eine Liste, ein einzelnes Objekt
    oder Text — festivalinfo schreibt sein Line-up dorthin,
    touslesfestivals unter dem älteren Namen performers."""
    vertreter = d.get("performer") or d.get("performers") or []
    if not isinstance(vertreter, list):
        vertreter = [vertreter]
    namen = (feld(a.get("name") if isinstance(a, dict) else a) for a in vertreter)
    return [n for n in namen if valid_band(n)]
