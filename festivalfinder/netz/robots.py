"""robots.txt so lesen, wie RFC 9309 es vorschreibt.

Pythons eigener Leser (`urllib.robotparser`) kennt weder `*` noch `$` in den
Pfaden und nimmt die erste passende Regel statt der längsten. „Disallow:
/festival/*" hielte er für einen Pfad, der wörtlich so heißt — und erlaubte
damit alles, was darunter liegt. Drei der Quellen schreiben solche Regeln
(Stand Dezember 2026). Keine davon trifft die Seiten, die der Lauf liest; das
soll aber ein Leser feststellen, der die Regeln versteht.

Was gilt:

* Die Gruppe mit dem eigenen Namen geht vor, sonst gilt „*". Mehrere Gruppen
  für denselben Namen werden zusammengelegt.
* Unter den passenden Regeln gewinnt die längste, bei gleicher Länge „Allow".
  `*` steht für beliebig viele Zeichen, ein `$` am Ende für das Ende des Pfads.
* Regel und Adresse werden vor dem Vergleich gleich geschrieben: „/münchen"
  und „/m%C3%BCnchen" sind derselbe Pfad.
* Ein leeres „Disallow:" verbietet nichts, und `/robots.txt` selbst ist immer
  erlaubt.
* `Crawl-delay` und `Request-rate` gelten als Mindestabstand zwischen zwei
  Anfragen. RFC 9309 kennt beide nicht; wer sie hinschreibt, meint sie aber.
"""

import re
from urllib.parse import quote, urlparse

#: Felder, die zu einer Gruppe gehören
_REGELFELDER = ("allow", "disallow", "crawl-delay", "request-rate")


#: Zeichen, die in einer Adresse nie kodiert sein müssen (RFC 3986)
_FREI = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def angeglichen(pfad: str) -> str:
    """Ein Pfad in der einen Schreibweise, in der verglichen wird (RFC 9309).

    Kodiert ist, was kodiert sein muss, und sonst nichts: „/m%C3%BCnchen" für
    „/münchen", „a" für „%61". `%2F` bleibt, denn es ist kein Schrägstrich.
    Eckige Klammern stehen in Regeln offen und kommen kodiert beim Server an.
    """
    pfad = re.sub(r"%([0-9A-Fa-f]{2})",
                  lambda m: (z if (z := chr(int(m.group(1), 16))) in _FREI
                             else m.group().upper()), pfad)
    return quote(pfad, safe="%/?#&=+:;,@!$'()*~")


def _muster(pfad: str) -> tuple[list[str], bool]:
    """„/festival/*/termin-melden" → die Stücke zwischen den Sternen, dazu, ob
    der Pfad danach zu Ende sein muss („$")."""
    ende = pfad.endswith("$")
    return (pfad[:-1] if ende else pfad).split("*"), ende


def _passt(muster: tuple[list[str], bool], pfad: str) -> bool:
    """Passt der Pfad? Jedes Stück wird so früh wie möglich gesucht.

    Als regulärer Ausdruck geschrieben, rechnete eine Regel mit neun Sternen an
    einem Pfad aus sechzig gleichen Buchstaben praktisch endlos.
    """
    (erstes, *weitere), ende = muster
    if not pfad.startswith(erstes):
        return False
    stelle = len(erstes)
    if not weitere:
        return not ende or stelle == len(pfad)
    for stueck in weitere[:-1]:
        if (gefunden := pfad.find(stueck, stelle)) < 0:
            return False
        stelle = gefunden + len(stueck)
    letztes = weitere[-1]
    if ende:
        return pfad.endswith(letztes) and len(pfad) - len(letztes) >= stelle
    return pfad.find(letztes, stelle) >= 0


def _sekunden(werte: dict[str, str]) -> float:
    """Der verlangte Abstand: Crawl-delay oder Request-rate, was strenger ist."""
    sekunden = 0.0
    try:
        sekunden = float(werte.get("crawl-delay", "") or 0)
    except ValueError:
        pass
    if (m := re.match(r"\s*(\d+)\s*/\s*(\d+)", werte.get("request-rate", ""))):
        anfragen, zeit = int(m.group(1)), int(m.group(2))
        if anfragen:
            sekunden = max(sekunden, zeit / anfragen)
    return max(sekunden, 0.0)


class Regeln:
    """Die Regeln einer robots.txt, die für einen bestimmten Abrufer gelten."""

    def __init__(self, text: str, name: str):
        gruppen: list[tuple[list[str], list[tuple[bool, str]], dict[str, str]]] = []
        im_kopf = False
        for zeile in text.splitlines():
            zeile = zeile.split("#", 1)[0].strip()
            if not zeile:
                continue
            feld, _, wert = zeile.partition(":")
            feld, wert = feld.strip().lower(), wert.strip()
            if feld == "user-agent":
                if not im_kopf:
                    gruppen.append(([], [], {}))
                gruppen[-1][0].append(wert.lower())
                im_kopf = True
                continue
            # Jede andere Zeile beendet die Reihe der Namen. Regeln vor dem
            # ersten Namen gehören zu keiner Gruppe und gelten nicht.
            im_kopf = False
            if feld not in _REGELFELDER or not gruppen:
                continue
            if feld in ("allow", "disallow"):
                if wert:
                    gruppen[-1][1].append((feld == "allow", wert))
            else:
                gruppen[-1][2][feld] = wert

        eigen = name.lower()
        passend = [g for g in gruppen if any(a.split("/")[0] == eigen for a in g[0])]
        if not passend:
            passend = [g for g in gruppen if "*" in g[0]]
        #: (erlaubt, angeglichener Pfad, Muster)
        self.regeln = [(erlaubt, pfad, _muster(pfad))
                       for g in passend for erlaubt, roh in g[1]
                       for pfad in (angeglichen(roh),)]
        werte: dict[str, str] = {}
        for g in passend:
            werte.update(g[2])
        #: Verlangter Mindestabstand in Sekunden; 0, wenn keiner verlangt ist
        self.abstand = _sekunden(werte)

    def erlaubt(self, url: str) -> bool:
        """Darf diese Adresse gefragt werden?"""
        teile = urlparse(url)
        pfad = angeglichen((teile.path or "/") + (f"?{teile.query}" if teile.query else ""))
        if pfad == "/robots.txt":
            return True
        bester: tuple[int, bool] | None = None
        for erlaubt, roh, muster in self.regeln:
            if _passt(muster, pfad):
                kandidat = (len(roh), erlaubt)
                # Länger gewinnt; bei gleicher Länge gewinnt „Allow" (True > False)
                if bester is None or kandidat > bester:
                    bester = kandidat
        return True if bester is None else bester[1]
