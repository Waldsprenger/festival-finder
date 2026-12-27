"""Was nicht mehr auf der Seite erscheinen soll: `data/gesperrt.json`, von Hand gepflegt.

Meldet jemand, dass hinter einem Link inzwischen ein falscher Ticketshop steckt,
oder will ein Veranstalter seinen Eintrag gelöscht haben, genügt eine Zeile in
dieser Datei. Ohne sie brächte der nächste Montagslauf beides wieder: Die Quellen
führen es ja weiter.

* `rechner`: Rechnernamen, deren Links wegfallen, auch die mit einem Zusatz davor
  („tickets.beispiel.de" zu „beispiel.de"). Steht dahinter eine Seite
  („eventbrite.de/e/123"), gilt die Sperre nur für sie.
* `festivals`: der Name von der Karte, auf Wunsch mit `ort` und `jahr`.

Geändert wird die Datei auf der Webseite von GitHub, von jemandem, der JSON nicht
kennen muss. Ein vergessenes Komma darf weder den Lauf kosten noch die übrigen
Sperren: Lässt sich die Datei nicht im Ganzen lesen, zählt jede Zeile für sich.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from .kern.festival import Festival
from .kern.text import city_key, festival_key, festival_name
from .pfade import DATA

DATEI = DATA / "gesperrt.json"
#: Steht vor jeder Meldung, und daran erkennt das Issue sie wieder
NAME = "gesperrt.json"

#: Telefone setzen sie beim Tippen von selbst
_ANFUEHRUNG = re.compile("[„“”‟]")


def _zerlegt(adresse: str) -> tuple[str, str]:
    """„https://www.Beispiel.de/shop/" → („beispiel.de", „/shop")."""
    teile = urlsplit(adresse if "//" in adresse else f"//{adresse}")
    seite = teile.path.rstrip("/") + (f"?{teile.query}" if teile.query else "")
    return (teile.hostname or "").removeprefix("www."), seite


@dataclass
class Sperrliste:
    #: Rechnername und Seite; ohne Seite gilt der ganze Rechner
    adressen: list[tuple[str, str]] = field(default_factory=list)
    #: Schlüssel von Name und Ort, Jahr; leer heißt „egal"
    festivals: list[tuple[str, str, str]] = field(default_factory=list)
    #: Was sich nicht lesen ließ, als fertige Meldungen
    fehler: list[str] = field(default_factory=list)

    def link(self, adresse: str) -> bool:
        """Führt die Adresse dorthin, wohin keine mehr führen soll?"""
        rechner, seite = _zerlegt(adresse)
        return any((rechner == r or rechner.endswith(f".{r}"))
                   and seite.startswith(s) and seite[len(s):][:1] in ("", "/", "?", "&")
                   for r, s in self.adressen)

    def festival(self, f: Festival) -> bool:
        return any(festival_key(f.name) == name
                   and ort in ("", city_key(f.stadt), city_key(f.location))
                   and jahr in ("", f.jahr)
                   for name, ort, jahr in self.festivals)

    def anwenden(self, festivals: list[Festival]) -> list[Festival]:
        """Der Bestand ohne das Gesperrte."""
        if not (self.adressen or self.festivals):
            return festivals
        offen = [f for f in festivals if not self.festival(f)]
        links = 0
        for f in offen:
            if f.webseite and self.link(f.webseite):
                f.webseite = ""
                links += 1
        print(f"  Sperrliste: {len(festivals) - len(offen)} Festivals und "
              f"{links} Links ausgeblendet")
        return offen

    # ------------------------------------------------------------------ lesen

    def _dazu(self, abschnitt: str, eintrag) -> None:
        """Einen Eintrag übernehmen; ValueError sagt, was daran nicht stimmt."""
        if abschnitt == "rechner":
            rechner, seite = _zerlegt(eintrag.strip() if isinstance(eintrag, str) else "")
            if "." not in rechner or " " in rechner:
                raise ValueError("erwartet wird ein Rechnername wie „beispiel.de“")
            self.adressen.append((rechner, seite))
            return
        if isinstance(eintrag, str):
            eintrag = {"name": eintrag}
        if not isinstance(eintrag, dict):
            raise ValueError("erwartet wird ein Festival mit „name“")
        felder = {str(k).strip().casefold(): str(v).strip() for k, v in eintrag.items()}
        # „stadt" statt „ort" zu übergehen hieße, jedes „Blues Festival" zu sperren
        if set(felder) - {"name", "ort", "jahr"} or not felder.get("name"):
            raise ValueError("erlaubt sind „name“, „ort“ und „jahr“, und „name“ muss sein")
        self.festivals.append((festival_key(festival_name(felder["name"])),
                               city_key(felder.get("ort", "")), felder.get("jahr", "")))


def _zeilenweise(text: str):
    """(Abschnitt, Zeilennummer, Zeile) je Eintrag einer Datei, die kein JSON ist."""
    abschnitt = "festivals"
    for nr, zeile in enumerate(text.splitlines(), 1):
        zeile = _ANFUEHRUNG.sub('"', zeile).strip()
        if (kopf := re.match(r'"?(rechner|festivals)"?\s*:?', zeile, re.I)):
            abschnitt, zeile = kopf.group(1).lower(), zeile[kopf.end():]
        if (zeile := zeile.strip(" ,[]")).strip("{}"):
            yield abschnitt, nr, zeile


def lesen(datei: Path | None = None) -> Sperrliste:
    """Die Liste; leer, wenn es die Datei nicht gibt oder nichts darin steht."""
    liste = Sperrliste()
    datei = datei or DATEI
    if not datei.exists():
        return liste
    text = datei.read_text(encoding="utf-8-sig", errors="replace")
    if not text.strip():
        return liste

    def dazu(abschnitt, eintraege, wo) -> None:
        for eintrag in eintraege:
            try:
                liste._dazu(abschnitt, eintrag)
            except ValueError as exc:
                liste.fehler.append(f"{NAME}: {json.dumps(eintrag, ensure_ascii=False)}"
                                    f"{wo} gilt nicht, {exc}")

    try:
        inhalt = json.loads(text)
        if not isinstance(inhalt, dict):
            raise ValueError("die geschweifte Klammer am Anfang fehlt")
    except ValueError as exc:
        kaputt = getattr(exc, "lineno", 1)
        ganz = True
        for abschnitt, nr, zeile in _zeilenweise(text):
            try:
                eintraege = json.loads(f"[{zeile}]")
            except ValueError:
                ganz = False
                liste.fehler.append(
                    f"{NAME}: Zeile {nr} ist nicht lesbar und gilt nicht: {zeile} - meist "
                    f"fehlt ein Anführungszeichen oder eine Klammer. Die übrigen Sperren gelten")
                continue
            dazu(abschnitt, eintraege, f" in Zeile {nr}")
        if ganz:
            liste.fehler.append(
                f"{NAME}: In oder über Zeile {kaputt} stimmt etwas nicht, meist fehlt ein "
                f"Komma oder es steht eines zu viel. Die Sperren gelten trotzdem")
        return liste

    for schluessel, eintraege in inhalt.items():
        if (abschnitt := str(schluessel).strip().casefold()) in ("rechner", "festivals"):
            dazu(abschnitt, eintraege if isinstance(eintraege, list) else [eintraege], "")
        else:
            liste.fehler.append(f"{NAME}: Den Abschnitt „{schluessel}“ gibt es nicht, nur "
                                f"„rechner“ und „festivals“")
    return liste
