"""Der Sammellauf: alle Quellen abklappern und zu einem Bestand bündeln.

Hier steht die Reihenfolge des Ganzen, nicht die Kunst des Einzelnen: Wie eine
Quelle ihre Seiten findet, steht in `quellen/`, wie aus Funden ein Festival
wird, in `bund/`.
"""

import concurrent.futures as cf
import sys
from dataclasses import dataclass, field
from datetime import date

from .bund.regeln import namen_verwandt
from .kern.festival import Festival
from .kern.fund import Fund
from .kern.text import festival_key
from .netz import Abrufer
from .quellen import Quelle, alle
from .werkzeug import chronik, schnappschuss
from .werkzeug.schnappschuss import Vorrat

#: Liefert eine Quelle wenigstens die Hälfte ihres letzten Standes, gilt ihr
#: „hier steht nichts" für eine Seite als Antwort. Darunter kann es auch eine
#: Sperrseite sein, die mit 200 kommt — dann behalten die Seiten ihren Stand.
VERLAESSLICH_AB = 0.5
#: Ebenso, wenn auf einmal mehr als dieser Anteil der Seiten verstummt, auf
#: denen beim letzten Mal ein kommendes Festival stand …
VERSTUMMT_BIS = 0.05
#: … und es mehr als so viele sind. Einzelne Seiten räumt eine Quelle immer ab.
VERSTUMMT_AB = 10
#: Stehen unter so vielen Adressen einer Quelle Funde gleichen Namens, ist es
#: wohl immer dieselbe Seite. Im Dezember 2026 waren es höchstens sieben
#: Festivals eines Namens (Bassmania bei festivalsunited).
EINHEITSNAME_AB = 10
#: So viele Festivals, deren Termin schon bekannt war, müssen heute wieder
#: gelesen sein, bevor fehlende Termine etwas sagen …
TERMINE_AB = 20
#: … und von so vielen davon muss der Termin noch dastehen
TERMINE_ANTEIL = 0.5
#: Fehlt mehr als dieser Anteil der Datensätze, war ein Abruf nicht vollständig
UNVOLLSTAENDIG_AB = 0.15


class Umgebaut(Exception):
    """Die Seiten kamen, aber ihr Leser findet das Wichtigste nicht mehr."""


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
    #: Quellenname → Detailseiten, die ankamen …
    seiten: dict[str, int] = field(default_factory=dict)
    #: … und davon die, auf denen kein Festival stand
    ohne_fund: dict[str, int] = field(default_factory=dict)
    #: Quellenname → bekannte Festivals, die ihre Übersicht nicht mehr nennt
    ungenannt: dict[str, int] = field(default_factory=dict)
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
    Eine halbe Seite zählt nicht als Antwort (`Quelle.ganz`).
    """
    funde: list[Fund] = []
    fertig = 0
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        auftraege = {pool.submit(netz.fetch, u, pruefen=quelle.ganz): u for u in urls}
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
                netz.nicht_vertrauen([url])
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
        try:
            gefunden = auftrag.result()
        except Exception as exc:
            # Die letzte Sicherung: Woran auch immer eine Quelle scheitert, die
            # Ergebnisse der übrigen gehen nicht mit verloren
            ergebnis.parsefehler[quelle.name] = ergebnis.parsefehler.get(quelle.name, 0) + 1
            netz.melde(f"{quelle.name}: Sammeln gescheitert: {type(exc).__name__}: {exc}")
            gefunden = []
        ergebnis.funde[quelle.name] = len(gefunden)
        alle_funde += gefunden

    print(f"Datensätze: {len(alle_funde)}", flush=True)
    return alle_funde, ergebnis


def vorbei(f: Fund, seit: int) -> bool:
    """Stammt der Fund aus einem Jahrgang, nach dem dieser Lauf nicht mehr fragt?

    Am ersten Montag im Januar springt `seit` weiter, und mehrere Quellen
    werden nach ihren Ausgaben des Vorjahrs nicht mehr gefragt. Die sind dann
    nicht ausgefallen: Sie zählen weder als vermisst noch als aus dem letzten
    Stand übernommen. Bis Weihnachten 2026 taten sie beides, und der Lauf hätte
    von Januar bis in den Herbst Störungen gemeldet, die keine sind. Im Bestand
    bleiben sie trotzdem, dafür sorgt `bund.lauf.vergangene_behalten`.
    """
    letzter = f.bis or f.von
    if letzter:
        return letzter.year < seit
    return f.jahr.isdigit() and int(f.jahr) < seit


def steht_bevor(f: Fund, heute: date) -> bool:
    """Kommt das Festival noch — oder hat es gar keinen Termin?"""
    return f.von is None or (f.bis or f.von) >= heute


def einheitsseiten(gefunden: list[Fund], vorrat: Vorrat) -> set[str]:
    """Adressen, unter denen überall dieselbe Seite steht statt eines Festivals.

    Stellt eine Quelle ihren Auftritt auf Wartung um, antwortet jede Adresse
    mit „200 OK" und derselben Überschrift. Macht ihr Leser daraus einen Fund,
    heißen 800 Festivals „Wartungsarbeiten", und der letzte gute Stand wäre
    damit überschrieben. Gezählt wurden bis Weihnachten 2026 nur die Funde, und
    deren Zahl stimmte ja.

    Entlastet ist ein häufiger Name, wenn die Quelle die Hälfte dieser Adressen
    schon beim letzten Mal so nannte: Ein „Oktoberfest" gibt es in vielen
    Städten.
    """
    bekannt = {f.url: f.name for f in vorrat.funde}
    gleiche: dict[str, list[Fund]] = {}
    for f in gefunden:
        gleiche.setdefault(f.name.casefold(), []).append(f)

    def hiess_schon_so(f: Fund) -> bool:
        damals = bekannt.get(f.url, "")
        return bool(damals) and (festival_key(damals) == festival_key(f.name)
                                 or namen_verwandt(damals, f.name))

    return {f.url for gruppe in gleiche.values()
            if len(gruppe) >= EINHEITSNAME_AB
            and 2 * sum(map(hiess_schon_so, gruppe)) < len(gruppe)
            for f in gruppe}


def termine_pruefen(gefunden: list[Fund], alt: list[Fund], heute: date) -> None:
    """Nennt die Quelle die Termine noch, die sie beim letzten Mal nannte?

    Schreibt sie ihr Datum anders, liefert der Leser jedes Festival weiter, nur
    ohne Termin. Die Zahl der Funde bleibt gleich, und die Festivals fielen
    lautlos aus jeder Suche. Verglichen wird Adresse für Adresse und nur, was
    noch bevorsteht: festivalabroad nimmt den Termin weg, sobald ein Fest
    vorüber ist.
    """
    hatten = {f.url for f in alt if f.von and steht_bevor(f, heute)}
    wieder = [f for f in gefunden if f.url in hatten]
    noch = sum(1 for f in wieder if f.von)
    if len(wieder) >= TERMINE_AB and noch < len(wieder) * TERMINE_ANTEIL:
        raise Umgebaut(f"von {len(wieder)} Festivals mit bekanntem Termin "
                       f"nennt die Quelle nur noch bei {noch} einen")


def _eine_quelle(netz: Abrufer, quelle: Quelle, seit: int, limit: int,
                 ergebnis: Ergebnis) -> list[Fund]:
    """Eine Quelle fragen und ergänzen, was sie heute nicht hergab."""
    name = quelle.name
    heute = date.today()
    vorrat = schnappschuss.vorrat(name)
    if vorrat.fehler:
        netz.melde(f"{name}: Ihr abgelegter Stand ist nicht lesbar und zählt "
                   f"nicht ({vorrat.fehler})")

    def tage_her(f: Fund) -> int:
        """Vor wie vielen Tagen die Quelle diesen Datensatz beantwortet hat."""
        tage = schnappschuss.alter_in_tagen(vorrat.datum(f))
        return tage if tage is not None else schnappschuss.HOECHSTALTER_TAGE + 1

    def jung_genug(f: Fund) -> bool:
        return tage_her(f) <= schnappschuss.HOECHSTALTER_TAGE

    #: Adressen, die die Übersicht heute nennt
    genannt: set[str] = set()

    def erlaubt(f: Fund) -> bool:
        """Gibt es die Seite noch, und darf sie gelesen werden? Nicht mehr gibt
        es sie nach einer 404 und wenn sie auf eine andere Seite umleitet, die
        die Quelle heute selbst nennt: Dann stünde ihr Festival doppelt da."""
        return (f.url not in netz.verschwunden and netz.umgezogen.get(f.url) not in genannt
                and not netz.verbietet(f.url))

    def traegt(f: Fund) -> bool:
        """Darf ein Datensatz einspringen, den die Quelle heute schuldig blieb?
        Nicht, wenn er zu alt ist oder aus einem Jahrgang, der gar nicht gefragt
        war."""
        return jung_genug(f) and not vorbei(f, seit) and erlaubt(f)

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
    # trotzdem — er ist zum Ausprobieren da —, und offline wird ohnehin niemand
    # gefragt: Dort sollen die gespeicherten Seiten neu gelesen werden.
    takt = 0 if limit or netz.offline else quelle.takt_tage
    #: Adresse → Datensatz, der so jung ist, dass seine Seite heute nicht dran ist
    im_takt = {f.url: f for f in vorrat.funde if 0 <= tage_her(f) < takt and erlaubt(f)}
    # Wer das Archiv holt (`--since 2006`), fragt nach Jahrgängen, die im Stand
    # nicht stehen. Der erspart ihm nur die Seiten dieser Woche.
    if im_takt and seit >= heute.year:
        faellig = sum(1 for f in vorrat.funde if not vorbei(f, seit) and tage_her(f) >= takt)
        if faellig <= UNVOLLSTAENDIG_AB * len(vorrat.funde):
            behalten = [f for f in vorrat.funde if jung_genug(f) and erlaubt(f)]
            ergebnis.takt[name] = ergebnis.stand[name] = vorrat.stand
            ergebnis.uebernommen[name] = len(behalten)
            zeile(f"  {name}: gefragt wird alle {quelle.takt_tage} Tage - "
                  f"Stand vom {vorrat.stand} mit {len(behalten)} Datensätzen")
            return behalten
        # Der letzte Abruf war nur ein halber. Dann ist heute dran, was damals
        # liegen blieb — sonst wartete es bis zum nächsten Takt.
        zeile(f"  {name}: Der letzte Abruf war unvollständig, "
              f"{faellig} Datensätze sind noch offen")

    beantwortet: set[str] = set()
    urls: list[str] = []
    try:
        if type(quelle).sammeldatei is not Quelle.sammeldatei:
            # Quellen mit einer Liste oder Datei haben keine Adressen je
            # Festival. Sie ist die ganze Antwort: Was darin fehlt, gibt es
            # dort nicht mehr.
            im_takt = {}
            gefunden = quelle.sammeldatei(netz, seit) or []
            zeile(f"  {name}: {len(gefunden)} Datensätze aus Liste oder Datei")
            if gefunden:
                beantwortet = {f.url for f in vorrat.funde}
        else:
            urls = quelle.adressen(netz, seit)
            zeile(f"  {name}: {len(urls)} Detailseiten")
            if limit:
                urls = urls[:limit]
            elif urls:
                # Was die Übersicht nicht mehr nennt, wird einzeln gefragt: Eine
                # 404 nimmt es sofort heraus, eine Seite, die es noch gibt,
                # bleibt. Ungefragt bliebe ein zurückgezogenes Festival bis zu
                # acht Wochen stehen. Nennt sie gar nichts, ist sie selbst
                # ausgefallen; dann springt der Stand ein.
                genannt.update(urls)
                ungenannt = sorted(f.url for f in vorrat.funde
                                   if f.url not in genannt and f.url not in im_takt
                                   and steht_bevor(f, heute) and traegt(f))
                if ungenannt:
                    ergebnis.ungenannt[name] = len(ungenannt)
                    zeile(f"  {name}: {len(ungenannt)} bekannte Festivals nennt die "
                          f"Übersicht nicht mehr, sie werden einzeln gefragt")
                urls = [u for u in urls if u not in im_takt] + ungenannt
            gefunden = [f for f in einlesen(netz, quelle, urls, ergebnis.parsefehler,
                                            beantwortet)
                        if netz.umgezogen.get(f.url) not in genannt]
            ergebnis.seiten[name] = len(beantwortet) + ergebnis.parsefehler.get(name, 0)
            ergebnis.ohne_fund[name] = len(beantwortet) - len(gefunden)
            if (falsch := einheitsseiten(gefunden, vorrat)):
                ergebnis.parsefehler[name] = ergebnis.parsefehler.get(name, 0) + len(falsch)
                titel = next(f.name for f in gefunden if f.url in falsch)
                netz.melde(f"{name}: {len(falsch)} Adressen zeigen dieselbe Seite "
                           f"(„{titel[:60]}“) - sie zählen nicht")
                gefunden = [f for f in gefunden if f.url not in falsch]
                beantwortet -= falsch
        termine_pruefen(gefunden, [f for f in vorrat.funde if jung_genug(f)], heute)
    except Exception as exc:
        # Hat eine Quelle ihre Übersicht umgebaut, scheitert ihr Leser schon
        # daran. Das kostet diese Quelle, nicht den Lauf: Ihr letzter Stand
        # springt ein, als hätte sie geschwiegen.
        ergebnis.parsefehler[name] = ergebnis.parsefehler.get(name, 0) + 1
        netz.melde(f"{name}: Lesen gescheitert: {type(exc).__name__}: {exc}")
        netz.nicht_vertrauen(urls)
        gefunden = []

    # Ein Teillauf ergänzt nichts — er wäre sonst so groß wie ein voller. Nur
    # wenn er gar nichts bekam, springt der Stand ein wie bisher.
    if limit and gefunden:
        ergebnis.frisch[name] = len(gefunden)
        ergebnis.stand[name] = heute.isoformat()
        return gefunden

    # Gemessen wird an dem, wonach dieser Lauf überhaupt fragt
    erwartet = sum(1 for f in vorrat.funde if not vorbei(f, seit) and f.url not in im_takt)
    neu = {f.url for f in gefunden}
    verstummt = [f.url for f in vorrat.funde if f.url in beantwortet and f.url not in neu
                 and steht_bevor(f, heute)]
    netz.nicht_vertrauen(verstummt)
    if (len(gefunden) >= VERLAESSLICH_AB * erwartet
            and len(verstummt) <= max(VERSTUMMT_AB, VERSTUMMT_BIS * erwartet)):
        neu |= beantwortet
    ruht_noch = [f for url, f in im_takt.items() if url not in neu]
    dazu = [f for f in vorrat.funde
            if f.url not in neu and f.url not in im_takt and traegt(f)]
    ergebnis.frisch[name] = len(gefunden)
    if dazu:
        ergebnis.uebernommen[name] = len(dazu)
        ergebnis.aeltester[name] = min(vorrat.datum(f) for f in dazu)

    if gefunden:
        # Ob die Quelle wirklich geantwortet hat, entscheidet über das Datum:
        # Kam jede Seite aus dem Zwischenspeicher, bleibt der alte Stand
        # stehen. Sonst hieße der Stand immer „heute".
        geantwortet = netz.hat_geholt(f.url for f in gefunden)
        alles = gefunden + ruht_noch + dazu
        try:
            if schnappschuss.schreiben(name, alles, frisch=geantwortet,
                                       gelesen={f.url: vorrat.datum(f)
                                                for f in ruht_noch + dazu}):
                groesse = schnappschuss.datei(name).stat().st_size / 1e6
                zeile(f"  Stand von {name} abgelegt ({groesse:.2f} MB, "
                      f"vom {schnappschuss.stand_von(name)})")
        except (OSError, ValueError) as exc:
            # Dann bleibt der vorige Stand liegen; verloren ist nur, dass der
            # nächste Lauf diesen hier kennt
            netz.melde(f"{name}: Stand nicht abgelegt: {type(exc).__name__}: {exc}")
        ergebnis.stand[name] = schnappschuss.stand_von(name)
        if dazu:
            zeile(f"  {name}: {len(dazu)} Datensätze aus früheren Läufen "
                  f"übernommen, der älteste vom {ergebnis.aeltester[name]}")
        return alles

    if dazu:
        ergebnis.mitgebracht[name] = ergebnis.stand[name] = vorrat.stand
        zeile(f"  {name} liefert nichts - Stand vom {vorrat.stand} "
              f"mit {len(dazu)} Datensätzen")
    elif vorrat.funde and not any(jung_genug(f) for f in vorrat.funde):
        ergebnis.verfallen[name] = vorrat.stand
        zeile(f"  {name} liefert nichts - und ihr Stand vom {vorrat.stand} ist "
              f"älter als {schnappschuss.HOECHSTALTER_TAGE} Tage")
    return ruht_noch + dazu
