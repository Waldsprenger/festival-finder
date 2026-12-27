"""Ein Einstieg für alles.

    python -m festivalfinder alles              der komplette Lauf
    python -m festivalfinder alles --frisch     jede Seite neu holen
    python -m festivalfinder alles --offline    nur aus dem Zwischenspeicher, keine Anfrage
    python -m festivalfinder sammeln            nur Daten sammeln
    python -m festivalfinder heimlauf           nur, was der Serverlauf nicht erreicht
    python -m festivalfinder heimlauf --einrichten   dasselbe einmal die Woche, von selbst
    python -m festivalfinder bauen              nur die Seite bauen
    python -m festivalfinder verzeichnis        Ortsverzeichnis erneuern
    python -m festivalfinder karte              Kartengrenzen erneuern
    python -m festivalfinder schrift            Schrift neu einbetten
    python -m festivalfinder symbole            App-Symbole neu zeichnen

Für den Lauf auf GitHub (nicht für zu Hause: das Packen räumt den Seitencache):

    python -m festivalfinder gedaechtnis packen|auspacken DATEI
    python -m festivalfinder gedaechtnis pruefen
    python -m festivalfinder meldung lauf|wachhalten --status success --ordner meldung
"""

import argparse
import re
import sys
import tarfile
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

from . import ausgabe, pruefung, sammeln, sperrliste
from .bund import lauf, webseiten
from .kern.festival import Festival, aus_bestand
from .kern.zeit import tage_her
from .netz import AUFHEBEN_TAGE, Abrufer, haus
from .pfade import BASE, CACHE, DATA, lies_json, schreib_json, schreib_text
from .quellen import alle
from .werkzeug import (chronik, gazetteer, gedaechtnis, geokodieren, heimlauf, meldung,
                       neuheiten, preisverlauf, schnappschuss, schriften, weltkarte)
from .werkzeug.schnappschuss import HOECHSTALTER_TAGE

#: Wann der veröffentlichte Bestand gesammelt wurde und wann jede Quelle zuletzt
#: geantwortet hat. Geschrieben nur zusammen mit `festivals.json`.
DATENSTAND = DATA / "datenstand.json"
#: Wie die Schritte von `alles` ausgingen — für den Lauf auf GitHub
SCHRITTE = DATA / "schritte.json"


def _zaehlen(fehlgeschlagen: list[str], mit_grund: bool) -> dict[str, int]:
    """Nicht ladbare Adressen je Rechner — mit Fehlerart, wenn gewünscht.

    Ein abgewiesener Zugriff (HTTPError 403) ist etwas anderes als eine
    Leitung, die nicht zustande kommt (ConnectionError, Timeout).
    """
    zaehler: dict[str, int] = {}
    for eintrag in fehlgeschlagen:
        adresse, _, art = eintrag.partition(" ")
        k = urlparse(adresse).netloc
        if mit_grund:
            k += " " + (art.strip("()") or "unbekannt")
        zaehler[k] = zaehler.get(k, 0) + 1
    return dict(sorted(zaehler.items(), key=lambda p: -p[1]))


def _zusammenfassen(meldungen: list[str], je_art: int = 3, hoechstens: int = 40) -> list[str]:
    """Die Meldungen für den Bericht: von jeder Art die ersten, vom Rest die Zahl.

    Bis Weihnachten 2026 kamen schlicht die ersten vierzig hinein. Am
    21. Dezember blieben bei einer einzigen Quelle vierzig Listen liegen, und
    was danach geschah, stand nirgends mehr.
    """
    arten: dict[str, list[str]] = {}
    for m in meldungen:
        art = re.sub(r"\d+", "#", re.sub(r"https?://([^/\s]+)\S*", r"\1", m))
        arten.setdefault(art, []).append(m)
    raus = []
    for gleiche in arten.values():
        raus += gleiche[:je_art]
        if (rest := len(gleiche) - je_art) > 0:
            raus.append(f"… und {rest} weitere dieser Art")
    if len(raus) > hoechstens:
        raus = [*raus[:hoechstens], f"… und {len(raus) - hoechstens} weitere Zeilen"]
    return raus


def adressen_abgeschalteter(bestand: list[dict], aktiv: set[str]) -> list[str]:
    """Die Seiten im Bestand, die von Quellen stammen, die nicht mehr laufen."""
    return [url for d in bestand
            for quelle, url in (d.get("sources") or {}).items()
            if quelle not in aktiv and url]


def abgeschaltete_haeuser(adressen: list[str]) -> set[str]:
    """Die Rechner, von denen keine laufende Quelle mehr liest: die der ruhenden
    Quellen und die hinter den Adressen entfernter."""
    return ({haus(q.startseite) for q in alle() if q.ruht} | {haus(u) for u in adressen}
            ) - {haus(q.startseite) for q in alle() if not q.ruht} - {""}


def _netz(args) -> Abrufer:
    return Abrufer(max_age_h=args.max_age, frisch=args.frisch, offline=args.offline,
                   frist_min=getattr(args, "frist", 0) or 0)


# --------------------------------------------------------------------------
# Sammeln
# --------------------------------------------------------------------------

def _bestand_aus(funde: list, bisher: list[dict], aktiv: set[str], heute: date,
                 seit: int) -> tuple[list[Festival], dict]:
    """Von den Funden zum Bestand, samt den vergangenen Ausgaben aus `bisher`.
    Zurück kommt dazu die Statistik der Bandnamen."""
    namen, bandstatistik, doppelt, kuerzel = lauf.vorbereiten(funde)
    if doppelt:
        print("  Kürzel als eigener Act im Programm, Alias bleibt aus: "
              + ", ".join(x.upper() for x in doppelt))
    festivals = lauf.zusammenfuehren(funde, namen, kuerzel, heute)

    # Vergangene Ausgaben bleiben 500 Tage, auch wenn keine Quelle sie mehr
    # führt; was davor endete, fällt heraus. Einträge ohne Termin bleiben — das
    # sind angekündigte Festivals —, es sei denn, ihr Name nennt ein
    # vergangenes Jahr: Ohne Termin stünden sie in jeder Suche nach vorn.
    grenze = lauf.untergrenze(heute, seit)
    vorher = len(festivals)
    festivals = [f for f in festivals
                 if (not f.von or (f.bis or f.von) >= grenze)
                 and not pruefung.gewesene_ausgabe(f, seit)]
    if vorher != len(festivals):
        print(f"  {vorher - len(festivals)} Einträge verworfen: vor dem "
              f"{grenze:%d.%m.%Y} zu Ende oder Jahrgang im Namen vorbei")
    if (behalten := lauf.vergangene_behalten(
            festivals, [Festival.aus_json(d) for d in bisher], heute, grenze, aktiv)):
        print(f"  {behalten} vergangene Ausgaben aus dem letzten Bestand behalten")
    if (ersetzt := webseiten.waehlen(festivals, funde)):
        print(f"  {ersetzt} offizielle Adressen mit altem Jahr durch bessere ersetzt")
    # Sonst brächte jeder Montagslauf zurück, was jemand herausgenommen hat
    return sperrliste.lesen().anwenden(festivals), bandstatistik


def _verlaeufe(festivals: list[Festival], funde: list, bisher: list[dict],
               aktiv: set[str]) -> tuple[dict, dict]:
    """Preis- und Neuheitenverlauf fortschreiben.

    War am letzten Bestand eine Quelle beteiligt, die nicht mehr läuft, geht
    vorher, was von ihr stammen kann: Sonst stünde ihr Preis noch lange als
    „zum Start" auf der Karte.
    """
    if (adressen := adressen_abgeschalteter(bisher, aktiv)):
        preisverlauf.vergessen(
            {f.kennung for f in aus_bestand(bisher) if not f.quellen.keys() <= aktiv}, aktiv)
        neuheiten.vergessen(festivals, abgeschaltete_haeuser(adressen))
    return preisverlauf.verfolgen(festivals, funde=funde), neuheiten.verfolgen(festivals)


def befehl_abgeschaltete(args) -> int:
    """Nach dem Abschalten einer Quelle gehen ihre Angaben mit dem nächsten Push.

    Am gespeicherten Bestand ist nicht zu sehen, wer in einem gemeinsamen
    Eintrag den Preis oder eine Band beigesteuert hat. Deshalb wird er aus den
    letzten Ständen der übrigen Quellen neu zusammengeführt, ohne eine einzige
    Anfrage. Ohne abgeschaltete Quelle im Bestand geschieht nichts.
    """
    bisher = lies_json(DATA / "festivals.json", []) or []
    aktiv = {q.name for q in alle() if not q.ruht}
    weg = {q for d in bisher for q in d.get("sources") or {}} - aktiv
    if not weg:
        print("Keine abgeschaltete Quelle im Bestand.")
        return 0

    heute = date.today()
    funde = []
    for q in alle():
        if q.name in aktiv:
            v = schnappschuss.vorrat(q.name)
            funde += [f for f in v.funde if tage_her(v.gelesen.get(f.url, v.stand),
                                                     heute.isoformat()) <= HOECHSTALTER_TAGE]
    festivals, _ = _bestand_aus(funde, bisher, aktiv, heute, args.since)
    if (grund := pruefung.schranke(festivals, bisher, aktiv=aktiv)):
        # Ein Stand fehlt oder ist verdorben. Dann lässt `_festivals_lesen` in
        # den gemeinsamen Einträgen alles weg, was von ihr stammen kann.
        print(f"  ! Nicht neu zusammengeführt: {grund}", file=sys.stderr)
        return 1
    _verlaeufe(festivals, funde, bisher, aktiv)
    ausgabe.dateien.bestand(festivals)
    stand = lies_json(DATENSTAND, {}) or {}
    schreib_json(DATENSTAND, {**stand, "festivals": len(festivals), "quellen": {
        q: tag for q, tag in (stand.get("quellen") or {}).items() if q in aktiv}})
    print(f"Ohne {', '.join(sorted(weg))} neu zusammengeführt: {len(festivals)} Festivals, "
          f"vorher {len(bisher)}")
    return 0


def befehl_sammeln(args) -> int:
    netz = _netz(args)
    t0 = time.time()
    if args.offline:
        print("Offline: nur der Zwischenspeicher, keine einzige Anfrage.", flush=True)
    elif args.frisch:
        print("Frischer Lauf: der Seitencache wird übergangen.", flush=True)

    funde, ergebnis = sammeln.funde_sammeln(netz, args.since, limit=args.limit)
    je_quelle: dict[str, list] = {}
    for f in funde:
        je_quelle.setdefault(f.quelle, []).append(f)
    heute = date.today()
    bisher = lies_json(DATA / "festivals.json", []) or []
    aktiv = {q.name for q in alle() if not q.ruht}
    festivals, bandstatistik = _bestand_aus(funde, bisher, aktiv, heute, args.since)
    # Seiten von Quellen, die ruhen oder entfernt sind, bleiben nicht im
    # Zwischenspeicher, bis seine Frist sie erreicht: Ihre Daten sollen gehen,
    # auch ihre Übersichten, deren Adressen in keinem Festival stehen.
    if not args.limit:
        adressen = adressen_abgeschalteter(bisher, aktiv)
        weg = netz.vergessen(adressen) + netz.haus_vergessen(abgeschaltete_haeuser(adressen))
        if weg:
            print(f"  {weg} gespeicherte Seiten abgeschalteter Quellen gelöscht")

    # Was vorbei ist, kommt teils aus älteren Beständen und wird nicht mehr
    # besser; gemeldet wird, was noch jemand sucht
    widersprueche = pruefung.stimmigkeit(
        [f for f in festivals if pruefung.kommend(f.von, f.bis, heute)])

    # Die Schranke steht vor allem, was Spuren hinterlässt: Ein Bestand, der
    # nicht hinausgeht, schreibt weder Preis- noch Neuheitenverlauf fort —
    # sonst gälten die fehlenden Festivals beim nächsten Lauf als neu.
    # Ein Teillauf misst sich an nichts; er ist zum Ausprobieren da.
    jetzt = datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M%z")
    zurueck = "" if args.limit or args.rueckgang_annehmen else pruefung.schranke(
        festivals, bisher, aktiv=aktiv)
    preise = neues = None
    if zurueck:
        print(f"  ! Zurückgehalten: {zurueck}", file=sys.stderr)
    else:
        preise, neues = _verlaeufe(festivals, funde, bisher, aktiv)
        ausgabe.dateien.bestand(festivals)
        schreib_json(DATENSTAND, {
            "stand": jetzt,
            "festivals": len(festivals),
            # Nur Quellen, die zum Bestand beitragen
            "quellen": {name: ergebnis.stand[name] for name, n in ergebnis.funde.items()
                        if n and ergebnis.stand.get(name)},
        })

    # Nur ein vollständiger Lauf misst sich am letzten — ein Teillauf liefert
    # naturgemäß weniger.
    warnungen = [f"{pruefung.WIDERSPRUCH}: {w}" for w in widersprueche]
    warnungen += [] if args.limit else [
        *pruefung.ausbeute(ergebnis.funde, len(festivals), ergebnis.mitgebracht,
                           ergebnis.verfallen, {q.name for q in alle() if q.angehalten},
                           zahlen={name: pruefung.kennzahlen(liste)
                                   for name, liste in je_quelle.items()},
                           seit=args.since, merken=not zurueck,
                           annehmen=args.rueckgang_annehmen),
        *pruefung.rueckgriffe(ergebnis)]
    for warnung in warnungen:
        print(f"  ! {warnung}", file=sys.stderr)
    # Sonst ruht eine Quelle weiter, die längst wieder liefern könnte
    for name, offen in ergebnis.geprueft.items():
        if offen:
            warnungen.append(f"{name}: ruht, gibt aber wieder Daten heraus")
            print(f"  ! {warnungen[-1]}", file=sys.stderr)

    # Der Zustand des Laufs geht mit auf die Webseite: Beim Lauf auf fremden
    # Servern kommt niemand an dessen Protokoll heran.
    bericht = {
        "stand": jetzt,
        # Datensätze je Quelle im Bestand, frisch gelesene und übernommene …
        "quellen": ergebnis.funde,
        # … davon in diesem Lauf gelesen …
        "frisch_gelesen": ergebnis.frisch,
        # … aus so vielen Detailseiten, davon ohne Festival oder nicht lesbar …
        "seiten": ergebnis.seiten,
        "ohne_fund": ergebnis.ohne_fund,
        "parsefehler": ergebnis.parsefehler,
        # … und so viele, die ihre Übersicht nicht mehr nennt, einzeln gefragt
        "ungenannt": ergebnis.ungenannt,
        # … und aus früheren Läufen übernommen, mit dem Datum des ältesten
        "uebernommen": ergebnis.uebernommen,
        "aeltester_uebernommen": ergebnis.aeltester,
        # Wann jede Quelle zuletzt geantwortet hat
        "stand_je_quelle": ergebnis.stand,
        "mitgebrachter_stand": ergebnis.mitgebracht,
        "verfallener_stand": ergebnis.verfallen,
        "nach_takt": ergebnis.takt,
        "ruhend": ergebnis.ruhend,
        "ruhend_geprueft": ergebnis.geprueft,
        "festivals": len(festivals),
        # Leer, wenn der Bestand hinausging; sonst der Grund, warum nicht
        "zurueckgehalten": zurueck,
        "warnungen": warnungen,
        "nicht_ladbar": len(netz.fehlgeschlagen),
        "nicht_ladbar_je_haus": _zaehlen(netz.fehlgeschlagen, False),
        "nicht_ladbar_grund": _zaehlen(netz.fehlgeschlagen, True),
        # Nicht neu geholt, weil unverändert: laut Sitemap oder Trefferliste
        # der Quelle, und laut Server (304)
        "bestaetigt_je_haus": dict(sorted(netz.bestaetigt.items())),
        "unveraendert_je_haus": dict(sorted(netz.unveraendert.items())),
        # Nicht gefragt: abgewiesen, nicht erreichbar, Frist um
        "nicht_gefragt": dict(sorted(netz.ausgelassen.items())),
        "robots_verboten": dict(sorted(netz.verboten.items())),
        "verschwunden": len(netz.verschwunden),
        "meldungen": _zusammenfassen(netz.meldungen),
    }
    schreib_json(DATA / "lauf.json", bericht)
    # Immer schreiben, auch leer: Sonst blieb nach einem fehlerfreien Lauf die
    # Liste des vorigen stehen und täuschte Ausfälle vor.
    schreib_text(DATA / "failed.txt", "\n".join(netz.fehlgeschlagen))

    acts = len({b for f in festivals for b in f.lineup})
    # Ein Strich je Monat, mitversioniert — nur aus einem Lauf, der die
    # Quellen wirklich gefragt hat und dessen Bestand hinausging.
    if not args.offline and not zurueck and chronik.nachtragen(bericht, acts):
        print(f"Chronik                  : Zeile für {bericht['stand'][:7]} angelegt")
    if preise and neues:
        print(f"Preise beobachtet        : {preise['beobachtet']}, "
              f"seit dem ersten Mal geändert: {preise['geändert']}")
        print(f"Seit dem letzten Lauf    : {neues['festivals']} Festivals, "
              f"{neues['bands']} bestätigte Bands ({neues['bekannt']} aufgezeichnet)")
    for name, n in ergebnis.uebernommen.items():
        print(f"Aus früheren Läufen      : {name} {n} von {ergebnis.funde.get(name, 0)}")
    print(f"\nFestivals gesamt        : {len(festivals)}")
    print(f"  aus mehreren Quellen  : {sum(1 for f in festivals if len(f.quellen) > 1)}")
    print(f"  mit Lineup            : {sum(1 for f in festivals if f.lineup)}")
    print(f"  abgesagt              : {sum(1 for f in festivals if f.abgesagt)}")
    print(f"Acts (normalisiert)     : {acts}")
    print(f"  Rohschreibweisen      : {bandstatistik['roh_schreibweisen']}, davon "
          f"{bandstatistik['vereinheitlicht']} auf eine Schreibweise vereinheitlicht")
    if ergebnis.parsefehler:
        print("Nicht lesbare Seiten: "
              + ", ".join(f"{q} {n}" for q, n in sorted(ergebnis.parsefehler.items())))
    if netz.fehlgeschlagen:
        print(f"Nicht ladbar: {len(netz.fehlgeschlagen)} Seiten (siehe data/failed.txt)")
    if netz.bestaetigt or netz.unveraendert:
        print(f"Unverändert, nicht neu geladen: {sum(netz.bestaetigt.values())} Seiten "
              f"laut Sitemap oder Liste, {sum(netz.unveraendert.values())} laut Server (304)")
    if args.frisch and not args.limit and not args.offline:
        # Alles Verlinkte wurde soeben geschrieben; was lange niemand
        # angefasst hat, ist verwaist. Die Seiten einer Quelle, die nur alle
        # vier Wochen dran ist, müssen bis dahin liegen bleiben — sonst käme
        # jede von ihnen neu, auch wenn sich nichts geändert hat.
        tage = AUFHEBEN_TAGE + max((q.takt_tage for q in alle() if not q.ruht), default=0)
        weg, mb = netz.aufraeumen(t0 - tage * 24 * 3600)
        print(f"Cache aufgeräumt: {weg} verwaiste Seiten gelöscht ({mb:.1f} MB)")
    print(f"Dauer: {time.time() - t0:.0f}s -> {DATA}")
    return 0


def befehl_heimlauf(args) -> int:
    """Nur die Quellen, die der Lauf auf GitHub nicht erreicht.

    Dieser Lauf holt sie von zu Hause und legt ihren Stand in
    `data/schnappschuss/` ab — mehr nicht: Bestand, Bericht und Seite baut der
    Serverlauf. Gelingt er nicht, bleibt der alte Stand unangetastet. Welche
    Quellen das sind, steht in `schnappschuss.MITGEBEN`; seit festivalticker
    angehalten ist, keine.

    Fehlercode 1, wenn eine der Quellen nichts geliefert hat, 2, wenn eine
    den Lauf abgewiesen hat (403). Mit `--einrichten` trägt er sich in die
    Windows-Aufgabenplanung ein; die ruft ihn mit `--woechentlich` in einer
    eigenen Kopie des Projekts (werkzeug/heimlauf.py).
    """
    if args.einrichten:
        return heimlauf.einrichten()
    if args.woechentlich:
        # Nur in der eigenen Kopie: Sie veröffentlicht von selbst, und im
        # Arbeitsordner gehört das niemandem als dem, der dort arbeitet
        if BASE.resolve() != heimlauf.KOPIE.resolve():
            print(f"--woechentlich läuft nur in {heimlauf.KOPIE} "
                  f"(einzurichten mit --einrichten)", file=sys.stderr)
            return 1
        return heimlauf.woechentlich(BASE)
    quellen = [q for q in alle() if q.name in schnappschuss.MITGEBEN]
    if not quellen:
        print("Zurzeit wird keine Quelle von zu Hause geholt")
        return 0
    netz = _netz(args)
    t0 = time.time()
    with heimlauf.wach():
        _funde, ergebnis = sammeln.funde_sammeln(netz, args.since, limit=args.limit,
                                                 quellen=quellen, pruefen=False)
    for q in quellen:
        print(f"{q.name}: {ergebnis.frisch.get(q.name, 0)} gelesen, "
              f"{ergebnis.uebernommen.get(q.name, 0)} aus früheren Läufen, "
              f"Stand {schnappschuss.stand_von(q.name) or '-'}")
    if netz.fehlgeschlagen:
        print(f"Nicht ladbar: {len(netz.fehlgeschlagen)} Seiten")
    print(f"Dauer: {time.time() - t0:.0f}s")
    if any(netz.weist_ab(q.startseite) for q in quellen):
        return heimlauf.ABGEWIESEN
    return 0 if all(ergebnis.frisch.get(q.name) for q in quellen) else 1


# --------------------------------------------------------------------------
# Bauen
# --------------------------------------------------------------------------

def _festivals_lesen():
    """Den zuletzt gesammelten Bestand einlesen — für die Bauschritte allein.

    Was nur Quellen kannten, die ruhen oder entfernt sind, bleibt draußen. War
    eine an einem gemeinsamen Eintrag beteiligt, bleiben davon Name, Tag und Ort,
    die auch die übrigen nennen; alles Weitere kann von ihr stammen. So weit
    kommt es nur, wenn sich der Bestand nicht ohne sie neu zusammenführen ließ
    (`befehl_abgeschaltete`). Ebenso wirkt so eine Sperre (sperrliste.py) gleich
    nach dem Eintragen.
    """
    aktiv = {q.name for q in alle() if not q.ruht}
    festivals = []
    for f in aus_bestand(lies_json(DATA / "festivals.json", []) or []):
        if f.quellen and not f.quellen.keys() & aktiv:
            continue
        if f.quellen.keys() - aktiv:
            f.quellen = {q: u for q, u in f.quellen.items() if q in aktiv}
            f.ort = f.plz = f.preis = f.preis_start = f.preis_start_seit = ""
            f.webseite = f.genre = f.besucher = f.hinweis = ""
            f.lat = f.lon = None
            f.bands = {}
        festivals.append(f)
    webseiten.waehlen(festivals)
    return sperrliste.lesen().anwenden(festivals)


def _melden(warnung: str) -> None:
    """Was beim Bauen auffällt und jemand erfahren soll.

    Es steht als Fehler am Lauf, denn nach einem Push gibt es kein Issue. Hat
    dieser Lauf gesammelt, kommt es auch in seinen Bericht, und daraus wird eines
    (werkzeug/meldung.py). Nach einem Push liegt dort noch der vom Montag.
    """
    print(f"::error::{warnung}", flush=True)
    if (lies_json(SCHRITTE, {}) or {}).get("Festivaldaten") == "ok":
        bericht = lies_json(DATA / "lauf.json", {}) or {}
        warnungen = bericht.get("warnungen") or []
        if warnung not in warnungen:
            schreib_json(DATA / "lauf.json", {**bericht, "warnungen": [*warnungen, warnung]})


def _ohne_bestand() -> int:
    print("data/festivals.json ist leer - erst sammeln.", file=sys.stderr)
    return 1


def befehl_webseite(args) -> int:
    """Alles, was veröffentlicht wird, und sonst nichts."""
    if not (festivals := _festivals_lesen()):
        return _ohne_bestand()
    for fehler in sperrliste.lesen().fehler:
        _melden(fehler)
    # Scheitern Ortsverzeichnis oder Karte, gilt ihr Ergebnis vom letzten Mal.
    # Gibt es keines - nach einem Neuanfang -, ginge eine Seite hinaus, die
    # Postleitzahlen nur noch aus DE/AT/CH kennt. Dann bleibt besser die alte.
    if (fehlt := [n for n in (*gazetteer.ERGEBNISSE, *weltkarte.ERGEBNISSE)
                  if not (DATA / n).exists()]):
        print(f"Es fehlt {', '.join(fehlt)} - erst verzeichnis und karte laufen lassen.",
              file=sys.stderr)
        return 1

    z = ausgabe.daten_js.bauen(festivals)
    print(f"data.js   ({z['data_js_mb']:.1f} MB)  geo.js ({z['geo_js_mb']:.1f} MB, "
          f"Stand {z['versionen']['geo']})  zum Nachladen: orte.js ({z['orte_js_mb']:.1f} MB), "
          f"plz.js ({z['plz_js_mb']:.1f} MB, {z['plz_laender']} Länder)")
    if z["ausgelassen"]:
        _melden(f"data.js: Wegen fehlerhafter Angaben nicht auf der Seite: "
                f"{len(z['ausgelassen'])} von {len(festivals)} Festivals, zuerst "
                f"{'; '.join(z['ausgelassen'][:5])}")
    print(f"  Koordinaten aus Postleitzahl: {z['aus_plz']}, aus dem Geo-Cache: "
          f"{z['aus_cache']}, aus dem Ortsverzeichnis: {z['aus_ortsverzeichnis']}, "
          f"aus der Quellseite: {z['aus_quelle']} (davon {z['berichtigt']}, weil die "
          f"anderen Angaben weit danebenlagen)")
    if z["ausserhalb"]:
        print(f"  ! {len(z['ausserhalb'])} Punkte liegen nicht in ihrem Land: "
              f"{', '.join(z['ausserhalb'][:10])}", file=sys.stderr)
    if z["cache_verworfen"]:
        print(f"  ! {z['cache_verworfen']} Geo-Cache-Eintraege lagen im falschen "
              f"Land und blieben unbenutzt", file=sys.stderr)
    print(f"  Festivals {z['festivals']} | mit Koordinaten {z['mit_koordinaten']} | "
          f"mit Preis in EUR {z['mit_preis']} | Acts {z['acts']} | "
          f"Orte {z['orte']} | PLZ {z['plz']}")
    print(f"  Genre zugeordnet {z['mit_genre']} | Bandkürzel {z['bandkuerzel']} | "
          f"Kalender ab {z['ab_datum'] or 'unbegrenzt'}")
    print(f"  Als neu vermerkt: {z['neue_festivals']} Festivals, "
          f"{z['neue_bands']} bestätigte Bands")

    z2 = ausgabe.pwa.bauen(z["versionen"])
    print(f"manifest.webmanifest, sw.js ({len(z2['vorrat'])} Dateien im Vorrat, "
          f"Hülle {z2['huelle']})")
    z2 = ausgabe.artefakt.bauen()
    print(f"artifact.html  ({z2['mb']:.2f} MB, {len(z2['skripte'])} Skripte)")
    return 0


def befehl_tabellen(args) -> int:
    """Die CSV-Tabellen und die Übersicht. Veröffentlicht werden sie nicht,
    deshalb kommen sie nach der Webseite: Bis Dezember 2026 entstanden sie davor,
    und ein Fehler hier hätte die Seite gekostet."""
    if not (festivals := _festivals_lesen()):
        return _ohne_bestand()
    ausgabe.dateien.tabellen(festivals)
    z = ausgabe.uebersicht.bauen(festivals)
    print(f"uebersicht.html  ({z['mb']:.1f} MB, {z['festivals']} Festivals)")
    return 0


def befehl_bauen(args) -> int:
    return befehl_webseite(args) or befehl_tabellen(args)


# --------------------------------------------------------------------------
# Werkzeuge
# --------------------------------------------------------------------------

def _neu_bauen(werkzeug, args) -> dict:
    """Ortsverzeichnis oder Kartengrenzen aus ihren Downloads bauen, die der Lauf
    sonst für immer behält. Hat jemand das Ergebnis im Projekt erneuert, gehen sie
    vorher: Aus ihnen entstünde wieder der alte Stand."""
    if gedaechtnis.downloads_veraltet(werkzeug.ERGEBNISSE):
        for datei in werkzeug.ORDNER.glob("*"):
            datei.unlink()
    zahlen = werkzeug.bauen(_netz(args))
    gedaechtnis.gebaut_merken(heimlauf.git_in(BASE), werkzeug.ERGEBNISSE)
    return zahlen


def befehl_verzeichnis(args) -> int:
    if (weg := gazetteer.aufraeumen()):
        print(f"  alte Downloads gelöscht: {', '.join(weg)}")
    if gazetteer.aktuell() and not args.frisch:
        print("Ortsverzeichnis aktuell - nichts zu tun.")
        return 0
    z = _neu_bauen(gazetteer, args)
    print(f"laender.json ({z['laender']}) | gazetteer.json ({z['orte_klein']} Orte) | "
          f"laender_rahmen.json ({z['rahmen']}) | plz.json ({z['plz_dach']})")
    print(f"verortung.json: {z['plz_welt']} Postleitzahlen, {z['orte_fein']} Orte")
    print(f"wohnort.json: Postleitzahlen aus {z['plz_laender']} Ländern, verdichtet auf "
          f"{z['plz_verdichtet']}; {z['zweitnamen']} Zweitnamen")
    return 0


def befehl_karte(args) -> int:
    if weltkarte.vorhanden() and not args.frisch:
        print("Kartengrenzen vorhanden - nichts zu tun.")
        return 0
    for name, z in _neu_bauen(weltkarte, args).items():
        print(f"{name:<16} {z['was']:<18} {z['mb']:>5.2f} MB, "
              f"{z['ringe']:>5} Ringe, {z['punkte']:>7} Punkte")
    return 0


def befehl_schrift(args) -> int:
    z = schriften.bauen()
    for name, kb in z["schriften"].items():
        print(f"  {name}: {kb:.0f} KB woff2")
    print(f"fonts.css  ({z['kb']:.0f} KB)")
    return 0


def befehl_symbole(args) -> int:
    for eintrag in ausgabe.pwa.symbole(neu=True):
        print(f"  {eintrag['src']}")
    return 0


def befehl_gedaechtnis(args) -> int:
    """gedaechtnis packen DATEI | gedaechtnis auspacken DATEI | gedaechtnis pruefen"""
    if args.ziel == ["pruefen"]:
        return _gedaechtnis_pruefen()
    if len(args.ziel) != 2 or args.ziel[0] not in ("packen", "auspacken"):
        print("Aufruf: gedaechtnis packen DATEI | gedaechtnis auspacken DATEI | "
              "gedaechtnis pruefen", file=sys.stderr)
        return 2
    was, datei = args.ziel[0], Path(args.ziel[1])
    if was == "packen":
        _spuren_tilgen()
        _alte_seiten_tilgen()
        z = gedaechtnis.packen(datei)
        print(f"Gedächtnis gepackt: {len(z['dateien'])} Dateien, Stand {z['stand']}, "
              f"{datei.stat().st_size / 1e6:.1f} MB")
        return 0
    if not datei.is_file():
        print(f"Kein Gedächtnis unter {datei} - es gilt, was da ist.")
        _spuren_tilgen()
        return 0
    try:
        ergebnis = gedaechtnis.auspacken(datei)
    except (OSError, EOFError, tarfile.TarError) as exc:
        print(f"Gedächtnis {datei} nicht lesbar: {exc}", file=sys.stderr)
        return 1
    for name, wie in ergebnis.items():
        print(f"  {name:<38} {wie}")
    for name in gedaechtnis.aus_dem_projekt(
            heimlauf.git_in(BASE), (*gazetteer.ERGEBNISSE, *weltkarte.ERGEBNISSE)):
        print(f"  {name:<38} aus dem Projekt, dort ist es neuer")
    _spuren_tilgen()
    return 1 if "unlesbar" in ergebnis.values() else 0


def _gedaechtnis_pruefen() -> int:
    """Kam das Gedächtnis des letzten Laufs zurück? Wenn nicht, endet der Lauf
    auf GitHub hier, bevor er sammelt oder baut.

    Maßstab ist das Inhaltsverzeichnis, das beim Auspacken liegen bleibt, nicht
    der Bestand: Bricht ein Neuanfang beim Sammeln ab, gibt es noch keinen, und
    der nächste Lauf soll trotzdem dort weitermachen.
    """
    if verzeichnis := lies_json(DATA / gedaechtnis.VERZEICHNIS):
        print(f"Gedächtnis vom {verzeichnis.get('stand', '?')} ist da")
        return 0
    # Damit das Issue sagen kann, woran es lag (werkzeug/meldung.py)
    schreib_json(SCHRITTE, {meldung.GEDAECHTNIS: meldung.FEHLT})
    # In einer Zeile: Was nach einem Umbruch käme, zeigte GitHub nicht an
    print(f"::error::{meldung.OHNE_GEDAECHTNIS} Zuerst diesen Lauf wiederholen "
          "(„Re-run jobs“). Hilft das nicht, steht im README unter „Das Gedächtnis "
          "des Laufs“, was zu tun ist.")
    return 1


def _spuren_tilgen() -> None:
    """Was noch von festapp, festivalnetworks und jambase stammen kann, geht —
    in beide Richtungen, wie der Stand ruhender Quellen (werkzeug/gedaechtnis.py)."""
    for name, anzahl in gedaechtnis.spuren_tilgen().items():
        was = (("Startpreis", "Startpreise") if name == "festivals.json"
               else ("Eintrag", "Einträge"))[anzahl != 1]
        print(f"  {name:<38} {anzahl} {was} getilgt, die von festapp, "
              f"festivalnetworks oder jambase stammen können")


def _alte_seiten_tilgen() -> None:
    """Vor dem Ablegen: Seiten im Zwischenspeicher, die seit dem ersten Lauf
    ohne festapp, festivalnetworks und jambase kein Lauf anfasste.

    Ihre Seiten löscht `sammeln` nur, soweit der alte Bestand sie nennt.
    Sitemaps, Feeds und Seiten ohne Festival erreicht erst das Aufräumen am
    Ende eines ganzen frischen Laufs; bricht der vorher ab, reisten sie im
    Zwischenspeicher weiter. Hier gehen sie in jedem Fall, und nur, was jenes
    Aufräumen ohnehin löschte: Was ein Lauf seitdem holte oder bestätigte, ist
    jünger. Beim Auspacken nicht — eine Seite von davor kann der Lauf, der
    gleich beginnt, noch als unverändert bestätigen.

    Nur der Lauf auf GitHub packt. Zu Hause ließe der Befehl vom Seitencache
    wenig übrig: Dort ist fast alles älter.
    """
    weg, mb = Abrufer(cache=CACHE, offline=True).aufraeumen(gedaechtnis.OHNE_DIE_DREI_AB)
    if weg:
        tag = date.fromisoformat(gedaechtnis.OHNE_DIE_DREI_SEIT)
        print(f"  {'cache/':<38} {weg} {'Seite' if weg == 1 else 'Seiten'} gelöscht, "
              f"die seit dem {tag:%d.%m.%Y} kein Lauf anfasste ({mb:.1f} MB)")


def befehl_meldung(args) -> int:
    """meldung lauf | meldung wachhalten: das Issue zum Lauf vorbereiten, also
    Aktion, Titel, Text und Kommentar in `--ordner`."""
    if (kurz := args.ziel == ["wachhalten"]):
        liste = meldung.probleme_beim_wachhalten(args.status, args.stand)
    elif args.ziel in ([], ["lauf"]):
        liste = meldung.probleme(
            lies_json(DATA / "lauf.json", {}) or {}, lies_json(SCHRITTE, {}) or {},
            args.status, ausliefern=args.ausliefern, chronik=args.chronik,
            datenstand=(lies_json(DATENSTAND, {}) or {}).get("stand", ""),
            letzter_commit=args.letzter_commit)
    else:
        print("Aufruf: meldung lauf | meldung wachhalten", file=sys.stderr)
        return 2
    ordner = Path(args.ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    vorher = (meldung.eigene_texte(Path(args.vorher).read_text(encoding="utf-8"))
              if args.vorher else "")
    was = meldung.aktion(liste, vorher, args.offen)
    schreib_text(ordner / "aktion", was)
    schreib_text(ordner / "titel", meldung.titel(kurz=kurz))
    schreib_text(ordner / "text.md", meldung.text(liste, args.lauf_url))
    schreib_text(ordner / "kommentar.md", meldung.kommentar(was, liste, args.lauf_url))
    print(was)
    return 0


def befehl_orte(args) -> int:
    if args.offline:
        print("Offline: Nominatim wird nicht gefragt.")
        return 0
    z = geokodieren.auffuellen(_festivals_lesen())
    print(f"fertig: {z['mit_koordinaten']}/{z['im_cache']} Orte mit Koordinaten")
    # Eine Absage soll jemand erfahren: Dann bleiben neue Orte ohne Punkt auf der
    # Karte, bis geklärt ist, warum. Schweigt der Dienst nur, genügt nächste Woche.
    return 1 if z["abgewiesen"] else 0


# --------------------------------------------------------------------------

#: Der komplette Lauf, in der Reihenfolge, in der die Schritte aufeinander
#: bauen. Schrift und Symbole liegen versioniert bei und gehören nicht dazu:
#: Jeder Lauf holte die Schrift sonst bei Google ab.
ALLES = [
    ("Festivaldaten", befehl_sammeln),
    ("Abgeschaltete Quellen", befehl_abgeschaltete),
    # Vor der Geokodierung: Was im Verzeichnis steht, fragt niemand bei Nominatim
    ("Ortsverzeichnis", befehl_verzeichnis),
    ("Ortskoordinaten", befehl_orte),
    ("Kartengrenzen", befehl_karte),
    ("Webseite", befehl_webseite),
    ("Tabellen", befehl_tabellen),
]
#: Ohne diese beiden gibt es nichts zu veröffentlichen
NOETIG = ("Festivaldaten", "Webseite")


def befehl_alles(args) -> int:
    # Ein Push ändert Code, keine Termine: Dann fällt nur das Sammeln weg.
    #
    # Wie jeder Schritt ausging, steht nach jedem Schritt in `schritte.json`.
    # Der Lauf auf GitHub legt sein Gedächtnis nur dann auch ins Release, wenn
    # das Sammeln durchkam; bricht er mittendrin ab, fehlt der Eintrag — und ein
    # alter gälte nicht, weil die Datei zu Beginn geleert wird.
    #
    # Gescheitert ist der Lauf nur, wenn einer der Schritte in `NOETIG`
    # scheitert, denn danach veröffentlicht GitHub nichts. Fällt ein anderer aus,
    # gilt sein Ergebnis vom letzten Mal, und eine Meldung reicht. Bis Dezember
    # 2026 hätte ein ausgefallener Download der Kartengrenzen genügt, damit
    # Stunden an Sammelarbeit eine Woche lang liegen bleiben.
    schritte: dict[str, str] = {}
    schreib_json(SCHRITTE, schritte)
    for name, funktion in ALLES:
        if args.ohne_sammeln and funktion is befehl_sammeln:
            schritte[name] = "ausgelassen"
            continue
        print(f"\n=== {name} " + "=" * (60 - len(name)), flush=True)
        t0 = time.time()
        try:
            code = funktion(args)
        except Exception as exc:
            # Ein Schritt, der scheitert, hält die übrigen nicht auf: Der
            # Bestand des letzten Laufs ist besser als kein Bestand.
            print(f"[{name}] FEHLER: {exc.__class__.__name__}: {exc}", file=sys.stderr)
            schritte[name] = "fehler"
            schreib_json(SCHRITTE, schritte)
            continue
        schritte[name] = "fehler" if code else "ok"
        schreib_json(SCHRITTE, schritte)
        print(f"[{name}] {'ok' if not code else 'FEHLER'} nach {time.time() - t0:.0f}s")
    # Auch in den veröffentlichten Bericht, aber nur in den dieses Laufs: Nach
    # einem Push liegt dort noch der vom Montag
    if schritte.get("Festivaldaten") == "ok" and (bericht := lies_json(DATA / "lauf.json")):
        schreib_json(DATA / "lauf.json", {**bericht, "schritte": schritte})
    return 1 if any(schritte.get(name) == "fehler" for name in NOETIG) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="festivalfinder", description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=0, help="nur N Detailseiten je Quelle")
    ap.add_argument("--max-age", type=float, default=24.0,
                    help="Cache-Alter in Stunden, ab dem neu geladen wird (0 = nie)")
    ap.add_argument("--frisch", action="store_true",
                    help="jede Seite neu abrufen und verwaisten Cache löschen")
    ap.add_argument("--offline", action="store_true",
                    help="nur aus dem Zwischenspeicher, keine einzige Anfrage")
    ap.add_argument("--since", type=int, default=date.today().year,
                    help="frühester Jahrgang, nach dem die Quellen gefragt werden; "
                         "2006 holt das komplette Archiv. Vergangenes behält der "
                         "Bestand ohnehin 500 Tage")
    ap.add_argument("--ohne-sammeln", action="store_true",
                    help="alles außer dem Sammellauf — für einen reinen Bauschritt")
    ap.add_argument("--frist", type=float, default=0,
                    help="nach so vielen Minuten nichts mehr abrufen, nur noch "
                         "den Zwischenspeicher lesen (0 = ohne Frist)")
    ap.add_argument("--rueckgang-annehmen", action="store_true",
                    help="den Bestand veröffentlichen, auch wenn er deutlich "
                         "kleiner ist als der letzte")
    ap.add_argument("--einrichten", action="store_true",
                    help="für heimlauf: eigene Kopie anlegen und die Aufgabe "
                         "in die Windows-Aufgabenplanung eintragen")
    ap.add_argument("--woechentlich", action="store_true",
                    help="für heimlauf: so ruft ihn die Aufgabe - nur, wenn er "
                         "fällig ist, und danach veröffentlichen")
    ap.add_argument("--protokoll", default="",
                    help="Ausgaben an diese Datei anhängen statt auf die Konsole")
    # Nur für `meldung`, das der Lauf auf GitHub aufruft
    ap.add_argument("--status", default="success", help="Ausgang des Laufs")
    ap.add_argument("--ausliefern", default="success", help="Ausgang des Veröffentlichens")
    ap.add_argument("--chronik", default="success", help="Ausgang der Chronikzeile")
    ap.add_argument("--letzter-commit", default="",
                    help="wann zuletzt ein Mensch ins Projekt schrieb")
    ap.add_argument("--stand", default="", help="für wachhalten: Stand des Gedächtnisses")
    ap.add_argument("--lauf-url", default="", help="Adresse des Protokolls")
    ap.add_argument("--vorher", default="",
                    help="Datei mit dem offenen Issue und seinen Kommentaren, wie "
                         "GitHub sie liefert (JSON)")
    ap.add_argument("--offen", action="store_true", help="ein Issue ist schon offen")
    ap.add_argument("--ordner", default="meldung", help="wohin Aktion, Titel, Text und Kommentar")
    befehle = {"alles": befehl_alles, "sammeln": befehl_sammeln,
               "heimlauf": befehl_heimlauf, "bauen": befehl_bauen,
               "verzeichnis": befehl_verzeichnis, "karte": befehl_karte,
               "schrift": befehl_schrift, "symbole": befehl_symbole, "orte": befehl_orte,
               "gedaechtnis": befehl_gedaechtnis, "meldung": befehl_meldung}
    ap.add_argument("befehl", nargs="?", default="alles", choices=list(befehle))
    ap.add_argument("ziel", nargs="*",
                    help="für gedaechtnis: packen|auspacken DATEI oder pruefen; "
                         "für meldung: lauf oder wachhalten")
    args = ap.parse_args(argv)
    if args.protokoll:
        heimlauf.protokoll_umleiten(Path(args.protokoll), drehen=args.woechentlich)
    return befehle[args.befehl](args)
