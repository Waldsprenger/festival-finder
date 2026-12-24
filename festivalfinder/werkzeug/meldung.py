"""Ein GitHub-Issue, wenn der Lauf Hilfe braucht — und nur dann.

Entschieden im Dezember 2026: Probleme kommen als Issue, und das erreicht
per Mail. Vorher stand jede Warnung im Bericht des Laufs, den niemand las:
festivalticker lieferte auf GitHub fast zwei Wochen lang nichts, und der
Bestand vom 1. Dezember 2026 ging mit einem Viertel weniger Festivals hinaus.

Eine Meldung je Problemlage, nicht je Lauf. Solange dieselben Probleme
bestehen, bleibt das Issue offen und still; kommt eines dazu oder fällt eines
weg, folgt ein Kommentar; ist alles behoben, schließt der Lauf das Issue
selbst. Ob sich etwas geändert hat, sagt der Fingerabdruck am Ende jeder
Meldung: die Schlüssel der Probleme, nicht ihr Wortlaut — „700 statt 1000
Funde" und „690 statt 1000 Funde" sind dasselbe Problem (`pruefung.schluessel`).

Alles, was im Issue steht, steht auch im veröffentlichten Laufbericht
(`daten/lauf.json`): Ein Issue in einem öffentlichen Projekt liest jeder.
"""

import re
from datetime import date

from ..pruefung import schluessel

MARKE = "fingerabdruck"
_FINGERABDRUCK = re.compile(rf"<!-- {MARKE}: ?(.*?) -->")


def probleme(lauf: dict, schritte: dict[str, str], status: str) -> list[tuple[str, str]]:
    """(Schlüssel, Text) je Problem des Laufs."""
    raus: list[tuple[str, str]] = []
    gesammelt = schritte.get("Festivaldaten")
    if gesammelt is None:
        raus.append(("lauf:abbruch", "Der Lauf kam nicht bis zum Ende des Sammelns "
                                     "- Näheres im Protokoll"))
    for name, ausgang in schritte.items():
        if ausgang == "fehler":
            raus.append((f"schritt:{name}", f"Schritt „{name}“ ist gescheitert"))
    if status != "success" and not raus:
        raus.append(("lauf:fehler", "Der Lauf ist gescheitert - Näheres im Protokoll"))
    # Der Bericht gilt nur, wenn ihn dieser Lauf geschrieben hat
    if gesammelt == "ok":
        if lauf.get("zurueckgehalten"):
            raus.append(("schranke", f"Zurückgehalten: {lauf['zurueckgehalten']}"))
        raus += [(schluessel(w), w) for w in lauf.get("warnungen") or []]
    return raus


def fingerabdruck(liste: list[tuple[str, str]]) -> str:
    return "|".join(sorted({k for k, _ in liste}))


def letzter_fingerabdruck(text: str) -> str:
    """Der Fingerabdruck der letzten Meldung im Issue; leer, wenn keiner da ist."""
    funde = _FINGERABDRUCK.findall(text or "")
    return funde[-1].strip() if funde else ""


def aktion(liste: list[tuple[str, str]], vorher: str, offen: bool) -> str:
    """oeffnen, kommentieren, schliessen oder nichts."""
    if not liste:
        return "schliessen" if offen else "nichts"
    if not offen:
        return "oeffnen"
    return "nichts" if fingerabdruck(liste) == letzter_fingerabdruck(vorher) else "kommentieren"


def text(liste: list[tuple[str, str]], lauf_url: str, heute: date | None = None) -> str:
    """Der Text der Meldung, mit dem Fingerabdruck am Ende."""
    tag = (heute or date.today()).strftime("%d.%m.%Y")
    if not liste:
        kopf = f"Wieder in Ordnung: Der Lauf vom {tag} kam ohne Meldung durch."
        zeilen = []
    else:
        kopf = f"**Lauf vom {tag}** - {len(liste)} " + ("Problem" if len(liste) == 1
                                                        else "Probleme")
        zeilen = [f"- {t}" for _, t in liste]
    teile = [kopf, "", *zeilen]
    if lauf_url:
        teile += ["", f"[Protokoll des Laufs]({lauf_url})"]
    teile += ["", f"<!-- {MARKE}: {fingerabdruck(liste)} -->"]
    return "\n".join(teile) + "\n"


def titel(heute: date | None = None) -> str:
    return f"Wöchentlicher Lauf: Probleme seit {(heute or date.today()).strftime('%d.%m.%Y')}"
