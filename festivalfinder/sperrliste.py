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

from .bund.regeln import ort_deckt_sich
from .kern.festival import Festival
from .kern.text import city_key, festival_key, festival_name
from .pfade import DATA

DATEI = DATA / "gesperrt.json"
#: Steht vor jeder Meldung, und daran erkennt das Issue sie wieder
NAME = "gesperrt.json"

ABSCHNITTE = ("rechner", "festivals")
_KOPF = re.compile(r'[{\s]*"?(rechner|festivals)"?\s*(?::|\[|$)', re.I)
#: Was das Telefon beim Tippen von selbst setzt oder beim Kopieren mitkommt
_TIPPHILFE = str.maketrans("„“”‟\u00a0", '"""" ')


def _zerlegt(adresse: str) -> tuple[str, str]:
    """„https://www.Beispiel.de/shop/" → („beispiel.de", „/shop").

    „wünnstock.de" wird zu „xn--wnnstock-65a.de": So kopieren es manche Browser.
    """
    teile = urlsplit(adresse if "//" in adresse else f"//{adresse}")
    rechner = (teile.hostname or "").removeprefix("www.").strip(".")
    try:
        rechner = rechner.encode("idna").decode()
    except UnicodeError:
        pass                    # dann eben, wie er dasteht
    return rechner, teile.path.rstrip("/") + (f"?{teile.query}" if teile.query else "")


@dataclass
class Sperrliste:
    #: Rechnername und Seite; ohne Seite gilt der ganze Rechner
    adressen: list[tuple[str, str]] = field(default_factory=list)
    #: Schlüssel des Namens, der Orte, das Jahr; leer heißt „egal"
    festivals: list[tuple[str, list[str], str]] = field(default_factory=list)
    #: Was nicht gilt oder sich nur mit Mühe lesen ließ, als fertige Meldungen
    fehler: list[str] = field(default_factory=list)

    def link(self, adresse: str) -> bool:
        """Führt die Adresse dorthin, wohin keine mehr führen soll?"""
        rechner, seite = _zerlegt(adresse)
        return any((rechner == r or rechner.endswith(f".{r}"))
                   and (seite == s or seite.startswith((f"{s}/", f"{s}?", f"{s}&")))
                   for r, s in self.adressen)

    def festival(self, f: Festival) -> bool:
        hier = city_key(f.stadt or f.ort)
        return any(festival_key(f.name) == name and jahr in ("", f.jahr)
                   and (not orte or any(ort_deckt_sich(o, hier) for o in orte))
                   for name, orte, jahr in self.festivals)

    def anwenden(self, festivals: list[Festival]) -> list[Festival]:
        """Der Bestand ohne das Gesperrte."""
        offen = [f for f in festivals if not self.festival(f)]
        links = [f for f in offen if f.webseite and self.link(f.webseite)]
        for f in links:
            f.webseite = ""
        if self.adressen or self.festivals:
            print(f"  Gesperrt laut {NAME}: {len(festivals) - len(offen)} Festivals, "
                  f"{len(links)} Links")
        return offen

    def _dazu(self, abschnitt: str, eintrag) -> None:
        """Einen Eintrag übernehmen; ValueError sagt, was daran nicht stimmt."""
        if abschnitt == "rechner":
            rechner, seite = _zerlegt(eintrag.strip() if isinstance(eintrag, str) else "")
            if not re.fullmatch(r"[\w-]+(\.[\w-]+)+", rechner):
                raise ValueError("erwartet wird ein Rechnername wie „beispiel.de“")
            self.adressen.append((rechner, seite))
            return
        if isinstance(eintrag, str):
            eintrag = {"name": eintrag}
        if not isinstance(eintrag, dict):
            raise ValueError("erwartet wird ein Festival mit „name“")
        felder = {k.strip().casefold(): str(v or "").strip() for k, v in eintrag.items()}
        # „stadt" statt „ort" zu übergehen hieße, jedes „Blues Festival" zu sperren
        if fremd := set(felder) - {"name", "ort", "jahr"}:
            raise ValueError(f"„{min(fremd)}“ gibt es nicht, nur „name“, „ort“ und „jahr“")
        if not (name := festival_key(festival_name(felder.get("name", "")))):
            raise ValueError("der „name“ fehlt")
        if not re.fullmatch(r"(20\d\d)?", jahr := felder.get("jahr", "")):
            raise ValueError("„jahr“ ist eine Zahl wie 2027")
        # Auch „Maimarkthalle, Mannheim, DE", wie es auf der Karte steht
        orte = [o for teil in felder.get("ort", "").split(",") if (o := city_key(teil))]
        self.festivals.append((name, orte, jahr))


def _einmalig(paare: list[tuple]) -> dict:
    """Von zwei Abschnitten „rechner" nähme json stillschweigend nur den zweiten."""
    aus = {}
    for name, wert in paare:
        if name in aus:
            raise ValueError(f"„{name}“ steht doppelt da")
        aus[name] = wert
    return aus


def _im_ganzen(text: str) -> list[tuple]:
    """(Abschnitt, Eintrag, wo) je Eintrag; ValueError, wenn es kein JSON ist."""
    inhalt = json.loads(text, object_pairs_hook=_einmalig)
    if not isinstance(inhalt, dict):
        raise ValueError("die geschweifte Klammer am Anfang fehlt")
    return [(abschnitt.strip().casefold(), eintrag, "")
            for abschnitt, eintraege in inhalt.items()
            for eintrag in (eintraege if isinstance(eintraege, list) else [eintraege])]


def _zeilenweise(text: str, fehler: list[str]) -> list[tuple]:
    """Dasselbe für eine Datei, die kein JSON ist: jede Zeile für sich."""
    aus, abschnitt = [], ""
    for nr, zeile in enumerate(text.translate(_TIPPHILFE).splitlines(), 1):
        if kopf := _KOPF.match(zeile):
            abschnitt, zeile = kopf[1].lower(), zeile[kopf.end():]
        if not (zeile := zeile.strip(" \t,[]")).strip("{}"):
            continue
        try:
            aus += [(abschnitt, eintrag, f" in Zeile {nr}") for eintrag in json.loads(f"[{zeile}]")]
        except ValueError:
            fehler.append(f"{NAME}: Zeile {nr} ist nicht lesbar und gilt nicht: {zeile} "
                          f"(meist fehlt ein Anführungszeichen oder eine Klammer)")
    return aus


def lesen(datei: Path | None = None) -> Sperrliste:
    """Die Liste; leer, wenn es die Datei nicht gibt oder nichts darin steht."""
    liste = Sperrliste()
    datei = datei or DATEI
    text = datei.read_text(encoding="utf-8-sig", errors="replace") if datei.exists() else ""
    if not text.strip():
        return liste
    kaputt = ""
    try:
        eintraege = _im_ganzen(text)
    except ValueError as exc:
        eintraege = _zeilenweise(text, liste.fehler)
        kaputt = (f"in oder über Zeile {exc.lineno} stimmt etwas nicht, meist fehlt ein Komma "
                  f"oder es steht eines zu viel"
                  if isinstance(exc, json.JSONDecodeError) else str(exc))
    for abschnitt, eintrag, wo in eintraege:
        try:
            if abschnitt not in ABSCHNITTE:
                raise ValueError(f"den Abschnitt „{abschnitt}“ gibt es nicht, nur "
                                 f"„rechner“ und „festivals“")
            liste._dazu(abschnitt, eintrag)
        except ValueError as exc:
            liste.fehler.append(f"{NAME}: {json.dumps(eintrag, ensure_ascii=False)}{wo} "
                                f"gilt nicht, {exc}")
    if kaputt and not liste.fehler:
        liste.fehler.append(f"{NAME}: Die Sperren gelten, aber {kaputt}")
    return liste
