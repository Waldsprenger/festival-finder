"""Der Sammellauf: alle Quellen abklappern und zu einem Bestand bündeln.

Hier steht die Reihenfolge des Ganzen, nicht die Kunst des Einzelnen: Wie eine
Quelle ihre Seiten findet, steht in `quellen/`, wie aus Funden ein Festival
wird, in `bund/`.
"""

import concurrent.futures as cf
import sys
from dataclasses import dataclass, field
from datetime import date

from .kern.festival import Festival
from .kern.fund import Fund
from .netz import Abrufer
from .quellen import Quelle, alle
from .werkzeug import chronik, schnappschuss

#: Liefert eine Quelle wenigstens die Hälfte ihres letzten Standes, gilt ihr
#: „hier steht nichts" für eine Seite als Antwort. Darunter kann es auch eine
#: Sperrseite sein, die mit 200 kommt — dann behalten die Seiten ihren Stand.
VERLAESSLICH_AB = 0.5


@dataclass
class Ergebnis:
    """Was ein Sammellauf hinterlässt — Zahlen inbegriffen."""

    festivals: list[Festival] = field(default_factory=list)
    #: Quellenname → Datensätze im Bestand, frisch gelesene und übernommene
    funde: dict[str, int] = field(default_factory=dict)
    #: Quellenname → davon in diesem Lauf gelesen
    frisch: dict[str, int] = field(default_factory=dict)
    #: Quellenname → davon aus früheren Läufen übernommen
    uebernommen: dict[str, int] = field(default_factory=dict)
    #: Quellenname → Datum des ältesten übernommenen Datensatzes
    aeltester: dict[str, str] = field(default_factory=dict)
    #: Quellenname → Datum des Standes, falls die Quelle gar nichts lieferte
    mitgebracht: dict[str, str] = field(default_factory=dict)
    #: Quellenname → Datum des Standes, falls sie planmäßig nicht gefragt wurde
    takt: dict[str, str] = field(default_factory=dict)
    #: Quellenname → Datum des Standes, der zu alt war, um noch einzuspringen
    verfallen: dict[str, str] = field(default_factory=dict)
    #: Quellenname → wann sie zuletzt geantwortet hat
    stand: dict[str, str] = field(default_factory=dict)
    #: Quellenname → Grund, falls die Quelle ruht und nicht gefragt wurde
    ruhend: dict[str, str] = field(default_factory=dict)
    #: Ruhende Quelle → ob sie bei der Prüfung dieses Monats wieder offen war
    geprueft: dict[str, bool] = field(default_factory=dict)
    #: Quellenname → Seiten, an denen ihr Leser gescheitert ist
    parsefehler: dict[str, int] = field(default_factory=dict)
    #: Kürzel, die in diesem Bestand eine andere Band meinen
    kollisionen: list[str] = field(default_factory=list)
    bandstatistik: dict = field(default_factory=dict)


def zeile(text: str) -> None:
    """Eine Zeile ins Protokoll, in einem Stück.

    `print` schreibt Text und Zeilenumbruch getrennt. Seit alle Quellen
    zugleich sammeln, schob sich dazwischen die Zeile eines anderen Fadens:
    „festivalhopper: 801 Detailseiten  festivism: 5206 Detailseiten".
    """
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def einlesen(netz: Abrufer, quelle: Quelle, urls: list[str],
             parsefehler: dict[str, int],
             beantwortet: set[str] | None = None) -> list[Fund]:
    """Detailseiten einer Quelle parallel holen und auslesen.

    `beantwortet` sammelt die Seiten, die kamen und sich lesen ließen — auch
    die, auf denen nichts Brauchbares stand. Für sie gilt die Antwort von heute.
    """
    funde: list[Fund] = []
    fertig = 0
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        auftraege = {pool.submit(netz.fetch, u): u for u in urls}
        for auftrag in cf.as_completed(auftraege):
            url = auftraege[auftrag]
            fertig += 1
            if fertig % 100 == 0:
                zeile(f"  {quelle.name}: {fertig}/{len(urls)}")
            try:
                html = auftrag.result()
                if not html:
                    continue
                f = quelle.lesen(netz, url, html)
            except Exception as exc:
                # Ein Fehler kostet dieses Festival, nicht den Lauf. Gezählt
                # wird trotzdem: Stille Ausfälle sind die gefährlichsten.
                parsefehler[quelle.name] = parsefehler.get(quelle.name, 0) + 1
                netz.melde(f"Parsefehler {url}: {exc}")
                continue
            if beantwortet is not None:
                beantwortet.add(url)
            if f and f.name:
                funde.append(f)
    return funde


def ruhende_pruefen(netz: Abrufer, ruhende: list[Quelle], seit: int,
                    ergebnis: Ergebnis) -> None:
    """Einmal im Monat: Gibt eine ruhende Quelle wieder heraus, was sie sperrte?

    Was die Prüfung einbringt, fließt nicht in den Bestand. Sonst hätte er an
    einem Tag im Monat ein paar hundert Festivals mehr und am nächsten wieder
    nicht. Ob die Quelle wieder mitläuft, entscheidet ein Mensch.
    """
    for quelle in ruhende:
        try:
            offen = quelle.wieder_offen(netz, seit)
        except Exception as exc:
            # Gescheitert heißt nicht gesperrt — vermerkt wird dann nichts
            netz.melde(f"{quelle.name}: Prüfung gescheitert: {exc}")
            continue
        if offen is None:
            continue
        ergebnis.geprueft[quelle.name] = offen
        print(f"  {quelle.name} geprüft: "
              f"{'wieder offen' if offen else 'weiter gesperrt'}", flush=True)


def funde_sammeln(netz: Abrufer, seit: int, *, limit: int = 0,
                  quellen: list[Quelle] | None = None,
                  pruefen: bool | None = None) -> tuple[list[Fund], Ergebnis]:
    """Alle Quellen abklappern; gibt die Funde und die Begleitzahlen zurück.

    `pruefen` entscheidet, ob ruhende Quellen geprüft werden. Ohne Angabe
    geschieht das im ersten Lauf eines Monats — dem, der die Chronikzeile
    anlegt.
    """
    quellen = quellen if quellen is not None else alle()
    ergebnis = Ergebnis()
    alle_funde: list[Fund] = []

    print(f"Sammle Detail-Links ab Jahrgang {seit} ...", flush=True)
    # Eine ruhende Quelle wird nicht gefragt, weder nach Adressen noch nach
    # ihrer Datei. Sie zählt auch nicht mit: Ihre Null ist kein Einbruch,
    # sondern so gewollt — und stünde sonst in jedem Lauf als Warnung im Bericht.
    # Einzige Ausnahme ist die Prüfung einmal im Monat.
    ruhende = [q for q in quellen if q.ruht]
    for quelle in ruhende:
        ergebnis.ruhend[quelle.name] = quelle.ruht
        print(f"  {quelle.name} ruht: {quelle.ruht}", flush=True)
    if ruhende and (pruefen if pruefen is not None else not chronik.steht_schon()):
        ruhende_pruefen(netz, ruhende, seit, ergebnis)
    quellen = [q for q in quellen if not q.ruht]

    # Alle Quellen zugleich, jede in einem eigenen Faden. Nacheinander wartete
    # jede auf die vorige: festivalticker brauchte mit seinem Abstand von drei
    # Sekunden gut 100 Minuten, in denen die übrigen zehn Rechner nichts zu tun
    # hatten. Rücksicht kostet das keine — der Abstand gilt je Rechner, gleich
    # wie viele Quellen gerade unterwegs sind. Die Reihenfolge der Funde ist
    # egal: `bund.lauf` sortiert sie, bevor zusammengeführt wird.
    with cf.ThreadPoolExecutor(max_workers=max(1, len(quellen))) as pool:
        auftraege = [pool.submit(_eine_quelle, netz, q, seit, limit, ergebnis)
                     for q in quellen]
    # Eingetragen wird in der Reihenfolge der Quellen, nicht in der, in der
    # sie fertig wurden — sonst stünden sie in Bericht und Chronik jedes Mal
    # anders da.
    for quelle, auftrag in zip(quellen, auftraege):
        gefunden = auftrag.result()
        ergebnis.funde[quelle.name] = len(gefunden)
        alle_funde += gefunden

    print(f"Datensätze: {len(alle_funde)}", flush=True)
    return alle_funde, ergebnis


def _eine_quelle(netz: Abrufer, quelle: Quelle, seit: int, limit: int,
                 ergebnis: Ergebnis) -> list[Fund]:
    """Eine Quelle fragen und ergänzen, was sie heute nicht hergab."""
    name = quelle.name
    vorrat = schnappschuss.vorrat(name)

    def jung_genug(f: Fund) -> bool:
        tage = schnappschuss.alter_in_tagen(vorrat.datum(f))
        return tage is not None and tage <= schnappschuss.HOECHSTALTER_TAGE

    def traegt(f: Fund) -> bool:
        """Darf ein Datensatz aus einem früheren Lauf heute noch einspringen?

        Nicht, wenn er zu alt ist, wenn es seine Seite nicht mehr gibt (404)
        oder wenn die robots.txt sie heute verbietet.
        """
        return (jung_genug(f) and f.url not in netz.verschwunden
                and not netz.verbietet(f.url))

    # Angehalten: Zu sehen ist noch, was schon da ist. Gefragt wird niemand
    # mehr — auch nicht nach der robots.txt (`verbietet` holte sie) und auch
    # nicht in einem Teillauf.
    if quelle.angehalten:
        behalten = [f for f in vorrat.funde if jung_genug(f)]
        if behalten:
            ergebnis.takt[name] = ergebnis.stand[name] = vorrat.stand
            ergebnis.uebernommen[name] = len(behalten)
        elif vorrat.funde:
            ergebnis.verfallen[name] = vorrat.stand
        zeile(f"  {name} ist angehalten, {quelle.angehalten} - "
              f"Stand vom {vorrat.stand or '?'} mit {len(behalten)} Datensätzen")
        return behalten

    # Planmäßig nicht gefragt: Ihr Stand gilt noch. Ein Teillauf fragt
    # trotzdem — er ist zum Ausprobieren da.
    if quelle.takt_tage and not limit and vorrat.funde:
        tage = schnappschuss.alter_in_tagen(vorrat.stand)
        if tage is not None and tage < quelle.takt_tage:
            behalten = [f for f in vorrat.funde if traegt(f)]
            ergebnis.takt[name] = ergebnis.stand[name] = vorrat.stand
            ergebnis.uebernommen[name] = len(behalten)
            zeile(f"  {name}: gefragt wird alle {quelle.takt_tage} Tage - "
                  f"Stand vom {vorrat.stand} mit {len(behalten)} Datensätzen")
            return behalten

    beantwortet: set[str] = set()
    try:
        if type(quelle).sammeldatei is not Quelle.sammeldatei:
            # Quellen mit einer Liste oder Datei haben keine Adressen je
            # Festival. Sie ist die ganze Antwort: Was darin fehlt, gibt es
            # dort nicht mehr.
            gefunden = quelle.sammeldatei(netz, seit) or []
            zeile(f"  {name}: {len(gefunden)} Datensätze aus Liste oder Datei")
            if gefunden:
                beantwortet = {f.url for f in vorrat.funde}
        else:
            urls = quelle.adressen(netz, seit)
            zeile(f"  {name}: {len(urls)} Detailseiten")
            gefunden = einlesen(netz, quelle, urls[:limit] if limit else urls,
                                ergebnis.parsefehler, beantwortet)
    except Exception as exc:
        # Hat eine Quelle ihre Übersicht umgebaut, scheitert ihr Leser schon
        # daran. Das kostet diese Quelle, nicht den Lauf: Ihr letzter Stand
        # springt ein, als hätte sie geschwiegen.
        ergebnis.parsefehler[name] = ergebnis.parsefehler.get(name, 0) + 1
        netz.melde(f"{name}: Lesen gescheitert: {type(exc).__name__}: {exc}")
        gefunden = []

    # Ein Teillauf ergänzt nichts — er wäre sonst so groß wie ein voller. Nur
    # wenn er gar nichts bekam, springt der Stand ein wie bisher.
    if limit and gefunden:
        ergebnis.frisch[name] = len(gefunden)
        ergebnis.stand[name] = date.today().isoformat()
        return gefunden

    verlaesslich = len(gefunden) >= VERLAESSLICH_AB * len(vorrat.funde)
    neu = {f.url for f in gefunden} | (beantwortet if verlaesslich else set())
    dazu = [f for f in vorrat.funde if f.url not in neu and traegt(f)]
    ergebnis.frisch[name] = len(gefunden)
    if dazu:
        ergebnis.uebernommen[name] = len(dazu)
        ergebnis.aeltester[name] = min(vorrat.datum(f) for f in dazu)

    if gefunden:
        # Ob die Quelle wirklich geantwortet hat, entscheidet über das Datum:
        # Kam jede Seite aus dem Zwischenspeicher, bleibt der alte Stand
        # stehen. Sonst hieße der Stand immer „heute".
        geantwortet = netz.hat_geholt(f.url for f in gefunden)
        if schnappschuss.schreiben(name, gefunden + dazu, frisch=geantwortet,
                                   gelesen={f.url: vorrat.datum(f) for f in dazu}):
            groesse = schnappschuss.datei(name).stat().st_size / 1e6
            zeile(f"  Stand von {name} abgelegt ({groesse:.2f} MB, "
                  f"vom {schnappschuss.stand_von(name)})")
        ergebnis.stand[name] = schnappschuss.stand_von(name)
        if dazu:
            zeile(f"  {name}: {len(dazu)} Datensätze aus früheren Läufen "
                  f"übernommen, der älteste vom {ergebnis.aeltester[name]}")
        return gefunden + dazu

    if dazu:
        ergebnis.mitgebracht[name] = ergebnis.stand[name] = vorrat.stand
        zeile(f"  {name} liefert nichts - Stand vom {vorrat.stand} "
              f"mit {len(dazu)} Datensätzen")
    elif vorrat.funde:
        ergebnis.verfallen[name] = vorrat.stand
        zeile(f"  {name} liefert nichts - und ihr Stand vom {vorrat.stand} ist "
              f"älter als {schnappschuss.HOECHSTALTER_TAGE} Tage")
    return dazu
