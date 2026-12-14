"""robots.txt so lesen, wie RFC 9309 es vorschreibt.

Pythons eigener Leser (`urllib.robotparser`) kennt weder `*` noch `$` in den
Pfaden und nimmt die erste passende Regel statt der längsten. „Disallow:
/festival/*" hielte er für einen Pfad, der wörtlich so heißt — und erlaubte
damit alles, was darunter liegt. Drei der zwölf Quellen schreiben solche Regeln
(Stand Dezember 2026). Keine davon trifft die Seiten, die der Lauf liest; das
soll aber ein Leser feststellen, der die Regeln versteht.

Was gilt:

* Die Gruppe mit dem eigenen Namen geht vor, sonst gilt „*". Mehrere Gruppen
  für denselben Namen werden zusammengelegt.
* Unter den passenden Regeln gewinnt die längste, bei gleicher Länge „Allow".
  `*` steht für beliebig viele Zeichen, ein `$` am Ende für das Ende des Pfads.
* Ein leeres „Disallow:" verbietet nichts, und `/robots.txt` selbst ist immer
  erlaubt.
* `Crawl-delay` und `Request-rate` gelten als Mindestabstand zwischen zwei
  Anfragen. RFC 9309 kennt beide nicht; wer sie hinschreibt, meint sie aber.
"""

import re
from urllib.parse import urlparse

#: Felder, die zu einer Gruppe gehören
_REGELFELDER = ("allow", "disallow", "crawl-delay", "request-rate")


def _muster(pfad: str) -> re.Pattern:
    """„/festival/*/termin-melden" → regulärer Ausdruck, verankert am Anfang."""
    ende = pfad.endswith("$")
    teile = (pfad[:-1] if ende else pfad).split("*")
    return re.compile(".*".join(re.escape(t) for t in teile) + ("$" if ende else ""))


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
        #: (erlaubt, Pfad wie geschrieben, Muster)
        self.regeln = [(erlaubt, pfad, _muster(pfad))
                       for g in passend for erlaubt, pfad in g[1]]
        werte: dict[str, str] = {}
        for g in passend:
            werte.update(g[2])
        #: Verlangter Mindestabstand in Sekunden; 0, wenn keiner verlangt ist
        self.abstand = _sekunden(werte)

    def erlaubt(self, url: str) -> bool:
        """Darf diese Adresse gefragt werden?"""
        teile = urlparse(url)
        pfad = (teile.path or "/") + (f"?{teile.query}" if teile.query else "")
        if pfad == "/robots.txt":
            return True
        bester: tuple[int, bool] | None = None
        for erlaubt, roh, muster in self.regeln:
            if muster.match(pfad):
                kandidat = (len(roh), erlaubt)
                # Länger gewinnt; bei gleicher Länge gewinnt „Allow" (True > False)
                if bester is None or kandidat > bester:
                    bester = kandidat
        return True if bester is None else bester[1]
