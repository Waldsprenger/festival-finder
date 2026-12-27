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

Ein neues Issue bekommt seinen Text gleich noch einmal als Kommentar: In der
Mail zur Zuweisung steht nur eine Zeile mit einem Link, Kommentare verschickt
GitHub im Wortlaut. Geschrieben sind sie deshalb für jemanden, der sie am Handy
liest und die Seite des Projekts nicht vor sich hat.

Die kurzen Läufe donnerstags und samstags melden sich genauso, aber in einem
eigenen Issue: Sie prüfen etwas anderes, und im selben schlösse der eine, was der
andere gerade geöffnet hat.

Ins Issue gehört nur, was öffentlich sein darf: In einem öffentlichen Projekt
liest es jeder. Und jeder darf kommentieren. Was schon gemeldet ist, liest der
Lauf deshalb nur aus seinen eigenen Texten (`eigene_texte`).
"""

import json
import re
from datetime import date, datetime, timezone

from ..pruefung import schluessel

MARKE = "fingerabdruck"
_FINGERABDRUCK = re.compile(rf"<!-- {MARKE}: ?(.*?) -->")
#: Unter diesem Namen schreibt der Lauf ins Issue
ABSENDER = "github-actions[bot]"

#: So vermerkt `gedaechtnis pruefen` in schritte.json, dass keines zurückkam
GEDAECHTNIS, FEHLT = "Gedächtnis", "fehlt"
#: Und so heißt dieses Problem im Fingerabdruck
OHNE = "gedaechtnis:fehlt"
#: Dasselbe, wenn es schon beim Wachhalten auffällt
SPEICHER = "speicher:fehlt"
#: Der Haken bei „Run workflow", mit dem ein Lauf trotzdem beginnt — wörtlich
#: wie in .github/workflows/update.yml, denn danach sucht, wer das liest
HAKEN = "Auch sammeln, wenn das Gedächtnis des letzten Laufs fehlt"
#: Der Haken, mit dem auch ein deutlich kleinerer Bestand hinausgeht
RUECKGANG = "Auch veröffentlichen, wenn deutlich weniger Festivals kommen"
#: So lange darf der letzte Sammellauf her sein. Nach einem Montag sind es am
#: Donnerstag drei Tage und am Samstag fünf, fällt einer aus, sind es zehn.
SAMMELN_HOECHSTENS = 8
#: Hält die Schranke den Bestand zurück, kommt alle vier Wochen eine Erinnerung.
#: Eine Mail kann untergehen, und der Lauf schweigt sonst, solange sich nichts ändert.
ERINNERN_WOCHEN = 4
#: GitHub schaltet Zeitpläne ab, wenn 60 Tage lang niemand ins Projekt schreibt.
#: Ob Commits des Laufs dabei zählen, sagt GitHub nicht; hier zählen sie nicht.
STILL_TAGE = 40
#: Steht im Issue und als Fehler am Lauf: Nach einem Push gibt es kein Issue
OHNE_GEDAECHTNIS = (
    "Das Gedächtnis des letzten Laufs kam nicht zurück. Veröffentlicht wurde "
    "deshalb nichts, und die Seite bleibt, wie sie ist.")
#: Was dann zu tun ist, nur im Issue. Das Wiederholen steht vorn, weil dabei kein
#: Haken zu sehen ist: Wer ihn setzt, während der Zwischenspeicher nur gerade
#: schweigt, verdeckt das gute Gedächtnis mit einem neuen. Darum auch der Tag
#: Abstand vor Schritt 3: Bei einer Störung könnte selbst die Liste leer aussehen.
ERST_WIEDERHOLEN = (
    "So geht es weiter, am besten heute oder morgen:\n"
    "1. Bei GitHub anmelden, unten das Protokoll des Laufs öffnen, oben rechts "
    "„Re-run jobs“ und „Re-run all jobs“ wählen und bestätigen. Oft hat nur der "
    "Zwischenspeicher von GitHub nicht geantwortet. ")
DANN_NACHSEHEN = (
    "2. Unten „Caches“ öffnen. Steht dort ein „festival-gedaechtnis-…“, ist noch "
    "nichts verloren: am nächsten Tag noch einmal Schritt 1. Hilft auch das nicht, "
    "gleich nachsehen lassen, woran es liegt, denn GitHub löscht es sieben Tage nach "
    "dem letzten Lauf, der es zurückholen konnte. Schritt 3 wäre hier falsch: Das "
    "neue Gedächtnis verdeckte das alte.\n"
    "3. Nur wenn dort auch am nächsten Tag keines steht, ist es verloren. Dann unter "
    "„Actions“ links „Wöchentliche Aktualisierung“ öffnen, „Run workflow“ wählen, den "
    f"Haken bei „{HAKEN}“ setzen und starten. Danach fehlen vergangene Festivals und "
    "alles, was nur festivalticker kannte, und Preisverlauf und Neuheiten beginnen "
    "von vorn.")
SO_GEHT_ES_WEITER = (
    ERST_WIEDERHOLEN + "Kommt der Lauf durch, meldet er "
    "das nach einigen Stunden hier. Scheitert er genauso, kommt keine neue Meldung. "
    "Deshalb nach zehn Minuten nachsehen: Ist er wieder rot, weiter mit 2.\n"
    + DANN_NACHSEHEN)
#: Donnerstags oder samstags ist noch Zeit bis zum nächsten Sammeln
OHNE_ZWISCHENSPEICHER = (
    "Das Gedächtnis des letzten Laufs kam nicht zurück oder lässt sich nicht lesen. "
    "Die Seite bleibt, wie sie ist, aber der nächste Montagslauf bräche ab. "
    + ERST_WIEDERHOLEN + "Das dauert ein paar Minuten. Wird der Lauf grün, ist "
    "alles gut, und diese Meldung schließt sich von selbst. Ist er wieder rot, "
    "weiter mit 2.\n" + DANN_NACHSEHEN)
#: Das Veröffentlichen ist ein eigener Auftrag nach dem Bauen. Die gebaute Seite
#: hebt GitHub einen Tag lang auf, so lange lässt es sich allein wiederholen.
NICHT_AUSGELIEFERT = (
    "Die neue Seite ist fertig, aber GitHub hat sie nicht veröffentlicht. Online "
    "steht noch die alte. So geht es weiter, am besten heute: Bei GitHub anmelden, "
    "unten das Protokoll des Laufs öffnen, oben rechts „Re-run jobs“ und „Re-run "
    "failed jobs“ wählen und bestätigen. Das wiederholt nur das Veröffentlichen und "
    "dauert ein paar Minuten. „Re-run all jobs“ wäre falsch, das sammelt stundenlang "
    "alles noch einmal. Klappt es, steht das kurz darauf hier, sonst bleibt es still. "
    "Ab morgen geht das nicht mehr: Dann kommt der neue Stand mit dem nächsten "
    "Montagslauf oder mit der nächsten Änderung am Projekt.")
#: Endet so jeder Kommentar, denn jeder geht als Mail hinaus. Was jemand darauf
#: antwortet, stellt GitHub unter seinem Namen ins Issue.
NICHT_ANTWORTEN = ("Bitte nicht auf die Mail antworten: Die Antwort stünde öffentlich "
                   "auf GitHub.")
#: Davor bei einem neuen Issue. Beide Texte stehen auf der Seite untereinander,
#: und ohne den Satz sähe das nach zwei Vorfällen aus.
NOCH_EINMAL = ("Dieser Kommentar wiederholt den Text des Issues, damit er auch in der "
               "Mail steht.")


def _tage_seit(zeitpunkt: str, jetzt: datetime | None) -> float | None:
    """Wie lange „2026-12-21T09:15+0100" her ist; None, wenn dort nichts Lesbares steht."""
    try:
        seit = datetime.fromisoformat(zeitpunkt)
        return ((jetzt or datetime.now(timezone.utc)) - seit).total_seconds() / 86400
    except (TypeError, ValueError):
        return None


def _zurueckgehalten(grund: str, datenstand: str, jetzt: datetime | None) -> tuple[str, str]:
    """Der Schlüssel wechselt alle vier Wochen: Ein neuer Fingerabdruck ist eine
    neue Nachricht. Sonst bliebe es bei der einen vom ersten Montag."""
    text = f"Zurückgehalten: {grund}"
    wochen = round((_tage_seit(datenstand, jetzt) or 0) / 7)
    if wochen < ERINNERN_WOCHEN:
        return "schranke", text
    return (f"schranke:{wochen // ERINNERN_WOCHEN * ERINNERN_WOCHEN}",
            f"{text}. Das geht seit {wochen} Wochen so, und so lange steht derselbe Stand "
            "online. Stimmt der Rückgang, zum Beispiel weil eine Quelle für immer weg "
            "ist, hilft ein Lauf von Hand: Bei GitHub anmelden, „Actions“ öffnen, links "
            "„Wöchentliche Aktualisierung“, dann „Run workflow“, den Haken bei "
            f"„{RUECKGANG}“ setzen und starten")


def probleme(lauf: dict, schritte: dict[str, str], status: str, *,
             ausliefern: str = "success", chronik: str = "success", datenstand: str = "",
             letzter_commit: str = "", jetzt: datetime | None = None) -> list[tuple[str, str]]:
    """(Schlüssel, Text) je Problem des Laufs, der sammeln sollte.

    `status`, `ausliefern` und `chronik` sind Ergebnisse, wie GitHub sie nennt:
    das Bauen, das Veröffentlichen und das Einreichen der Chronikzeile.
    `datenstand` sagt, wann der veröffentlichte Bestand gesammelt wurde,
    `letzter_commit`, wann zuletzt ein Mensch ins Projekt schrieb.
    """
    if schritte.get(GEDAECHTNIS) == FEHLT:
        return [(OHNE, f"{OHNE_GEDAECHTNIS} {SO_GEHT_ES_WEITER}")]
    raus: list[tuple[str, str]] = []
    if status == "success" and ausliefern != "success":
        raus.append(("ausliefern", NICHT_AUSGELIEFERT))
    gesammelt = schritte.get("Festivaldaten")
    if gesammelt is None and status == "success":
        # Ohne ihn weiß niemand, ob alles in Ordnung ist: Das Issue bleibt offen
        raus.append(("bericht:fehlt", "Der Lauf kam durch, aber sein Bericht kam hier nicht "
                                      "an. Ob etwas Hilfe braucht, steht nur im Protokoll"))
    elif gesammelt is None:
        raus.append(("lauf:abbruch", "Der Lauf kam nicht bis zum Ende des Sammelns "
                                     "- Näheres im Protokoll"))
    for name, ausgang in schritte.items():
        if ausgang == "fehler":
            folge = ". Die Seite hält das nicht auf" if status == "success" else ""
            raus.append((f"schritt:{name}", f"Schritt „{name}“ ist gescheitert{folge}"))
    if status != "success" and not raus:
        raus.append(("lauf:fehler", "Der Lauf ist gescheitert - Näheres im Protokoll"))
    # Der Bericht gilt nur, wenn ihn dieser Lauf geschrieben hat
    if gesammelt == "ok":
        if lauf.get("zurueckgehalten"):
            raus.append(_zurueckgehalten(lauf["zurueckgehalten"], datenstand, jetzt))
        raus += [(schluessel(w), w) for w in lauf.get("warnungen") or []]
    if chronik == "failure":
        raus.append(("chronik", "Die Monatszeile der Chronik ließ sich nicht ins Projekt "
                                "schreiben. Die Seite hält das nicht auf, und der nächste "
                                "Lauf versucht es noch einmal"))
    if (tage := _tage_seit(letzter_commit, jetzt)) is not None and tage >= STILL_TAGE:
        raus.append(("stillstand", (
            f"Seit {tage:.0f} Tagen hat niemand etwas im Projekt geändert. Nach 60 Tagen "
            "schaltet GitHub den wöchentlichen Lauf ab, und die Seite veraltet. Eine kleine "
            "Änderung genügt: Bei GitHub anmelden, im Projekt die Datei README.md öffnen, "
            "oben rechts auf den Stift klicken, ganz unten eine Leerzeile einfügen und "
            "zweimal „Commit changes“ wählen")))
    return raus


def probleme_beim_wachhalten(status: str, stand: str,
                             jetzt: datetime | None = None) -> list[tuple[str, str]]:
    """Dasselbe für den kurzen Lauf donnerstags und samstags.

    `stand` sagt, wann zuletzt ein Sammellauf sein Gedächtnis packte. Dass der vom
    Montag ausfiel, sieht sonst niemand: Verdrängt ihn bei GitHub ein anderer
    Lauf, solange er wartet, beginnt keiner seiner Schritte.
    """
    tage = _tage_seit(stand, jetzt)
    if status != "success" or tage is None:
        return [(SPEICHER, OHNE_ZWISCHENSPEICHER)]
    if tage <= SAMMELN_HOECHSTENS:
        return []
    return [("montag:ausgefallen", (
        f"Seit {tage:.0f} Tagen hat kein Lauf mehr gesammelt, und so lange zeigt die Seite "
        "denselben Stand. Gibt es schon eine Meldung zum wöchentlichen Lauf, zuerst die "
        "ansehen. Sonst ist der vom Montag ausgefallen, und einer von Hand holt ihn nach: "
        "Bei GitHub anmelden, „Actions“ öffnen, links „Wöchentliche Aktualisierung“, dann "
        "„Run workflow“, nichts umstellen und starten. Er dauert einige Stunden, und beim "
        "nächsten kurzen Lauf danach schließt sich diese Meldung von selbst"))]


def eigene_texte(antwort: str) -> str:
    """Was der Lauf selbst ins Issue geschrieben hat, vom Text bis zum letzten Kommentar.

    Sonst brächte ein Fremder ihn zum Schweigen: Ein Kommentar mit dem
    Fingerabdruck der nächsten Störung genügte, und wie der aussieht, steht
    öffentlich hier. `antwort` kommt von GitHub, erst das Issue und dann seine
    Kommentare, Seite für Seite: mehrere JSON-Dokumente hintereinander.
    """
    lesen, rest = json.JSONDecoder().raw_decode, antwort.strip()
    eintraege: list[dict] = []
    while rest:
        teil, ende = lesen(rest)
        eintraege += teil if isinstance(teil, list) else [teil]
        rest = rest[ende:].lstrip()
    return "\n".join(e.get("body") or "" for e in eintraege
                     if (e.get("user") or {}).get("login") == ABSENDER)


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


def text(liste: list[tuple[str, str]], lauf_url: str, heute: date | None = None,
         nachsatz: str = "") -> str:
    """Der Text der Meldung, mit dem Fingerabdruck am Ende."""
    tag = (heute or date.today()).strftime("%d.%m.%Y")
    if not liste:
        kopf = f"Wieder in Ordnung: Der Lauf vom {tag} kam ohne Meldung durch."
        zeilen = []
    else:
        kopf = f"**Lauf vom {tag}** - {len(liste)} " + ("Problem" if len(liste) == 1
                                                        else "Probleme")
        # Eingerückt gehören Folgezeilen zum selben Punkt
        zeilen = ["- " + t.replace("\n", "\n  ") for _, t in liste]
    teile = [kopf, "", *zeilen]
    if lauf_url:
        links = f"[Protokoll des Laufs]({lauf_url})"
        if {OHNE, SPEICHER} & {k for k, _ in liste}:
            # Schritt 2 braucht diese Seite; am Handy sucht man sie lange
            links += f" · [Caches]({lauf_url.split('/runs/')[0]}/caches)"
        teile += ["", links]
    if nachsatz:
        teile += ["", nachsatz]
    teile += ["", f"<!-- {MARKE}: {fingerabdruck(liste)} -->"]
    return "\n".join(teile) + "\n"


def kommentar(was: str, liste: list[tuple[str, str]], lauf_url: str,
              heute: date | None = None) -> str:
    """Derselbe Text als Kommentar, mit dem, was nur in der Mail zählt."""
    vorweg = f"{NOCH_EINMAL} " if was == "oeffnen" else ""
    return text(liste, lauf_url, heute, nachsatz=vorweg + NICHT_ANTWORTEN)


def titel(heute: date | None = None, kurz: bool = False) -> str:
    return (f"{'Kurzer' if kurz else 'Wöchentlicher'} Lauf: Probleme seit "
            f"{(heute or date.today()).strftime('%d.%m.%Y')}")
