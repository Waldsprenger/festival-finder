"""Die Sprachdatei: Ein Tippfehler nimmt die ganze Seite mit.

Ein einziges nicht geschütztes Apostroph in einer Zeichenkette („Avrupa'nın")
beendet sie mitten im Satz — der Browser bricht die Datei ab, und statt der
Oberfläche stehen die Schlüsselnamen auf der Seite. Python kann kein JavaScript
ausführen, wohl aber die Form prüfen: Was hier nicht als Zeichenkette
durchgeht, geht auch dort nicht durch.
"""

import html
import re

from festivalfinder.pfade import BASE, SITE

JS = SITE / "js"
I18N = (JS / "i18n.js").read_text(encoding="utf-8")

#: 'so' oder "so", geschützte Zeichen eingeschlossen
KETTE = r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\""
#: de: 'Text' — Sprachkürzel und Wert
EINTRAG = re.compile(rf"\b([a-z]{{2}}):\s*({KETTE})")
#: 'app.tagline': { — Beginn eines Textblocks
BEGINN = re.compile(rf"^\s*({KETTE}):\s*\{{")

#: Alle Skripte der Seite, in der Reihenfolge aus index.html
SEITE = (SITE / "index.html").read_text(encoding="utf-8")
SKRIPTE = re.findall(r'<script[^>]+src="([^"]+)"', SEITE)


def zeilen() -> list[tuple[int, str, str]]:
    """Je Zeile: Nummer, der hier beginnende Schlüssel, der Rest der Zeile."""
    ohne_kommentare = re.sub(r"/\*.*?\*/", "", I18N, flags=re.S)
    heraus = []
    for nr, zeile in enumerate(ohne_kommentare.splitlines(), 1):
        beginn = BEGINN.match(zeile)
        if beginn:
            heraus.append((nr, beginn.group(1)[1:-1], zeile[beginn.end():]))
        elif re.match(r"^\s+[a-z]{2}:", zeile):
            heraus.append((nr, "", zeile))
    return heraus


def texte() -> dict[str, dict[str, str]]:
    """Die Tabelle TEXTE als Wörterbuch: Schlüssel → Sprache → Text."""
    tabelle: dict[str, dict[str, str]] = {}
    aktuell = ""
    for _nr, schluessel, rest in zeilen():
        if schluessel:
            aktuell = schluessel
            tabelle.setdefault(aktuell, {})
        if not aktuell:
            continue
        for sprache, wert in EINTRAG.findall(rest):
            tabelle[aktuell][sprache] = wert[1:-1]
    return tabelle


def sprachen() -> set[str]:
    block = I18N.split("SPRACHEN: {", 1)[1].split("},", 1)[0]
    return {s for s, _ in EINTRAG.findall(block)}


def quelltexte(mit_tabelle: bool = True) -> dict[str, str]:
    """Alle Skripte der Seite plus index.html, nach Namen.

    `mit_tabelle=False` lässt i18n.js weg. Für die Frage „ruft das jemand?"
    muss sie draußen bleiben: Dort steht jeder Schlüssel schon als Definition,
    und die Suche fände ihn immer — die Prüfung auf verwaiste Texte konnte
    deshalb nie anschlagen. Sie tat es auch nicht: Zwei Texte in zehn Sprachen
    standen darin, die niemand mehr rief.
    """
    dateien = {"index.html": SEITE}
    for pfad in SKRIPTE:
        if not mit_tabelle and pfad.endswith("i18n.js"):
            continue
        datei = SITE / pfad
        if datei.exists():
            dateien[pfad] = datei.read_text(encoding="utf-8")
    return dateien


def test_jede_zeile_bleibt_in_ihren_anfuehrungszeichen():
    """Nach Abzug der Einträge darf nur Beiwerk übrig bleiben.

    Endet eine Zeichenkette zu früh, bleibt der Rest des Satzes stehen — und
    genau daran ist der Fehler zu erkennen, ohne JavaScript auszuführen.
    """
    kaputt = [f"Zeile {nr}: {rest.strip()[:90]}"
              for nr, _schluessel, rest in zeilen()
              if not re.fullmatch(r"[\s,{}]*", EINTRAG.sub("", rest))]
    assert not kaputt, "Zeichenkette endet zu früh:\n" + "\n".join(kaputt)


def test_jeder_text_kennt_alle_sprachen():
    alle = sprachen()
    assert len(alle) == 13
    fehlt = {k: sorted(alle - set(v)) for k, v in texte().items() if alle - set(v)}
    assert not fehlt, f"unübersetzt: {fehlt}"


def test_platzhalter_stehen_in_jeder_sprache():
    """{n} in der deutschen Fassung heißt {n} in allen anderen."""
    abweichung = {}
    for schluessel, uebersetzt in texte().items():
        soll = set(re.findall(r"\{(\w+)\}", uebersetzt.get("de", "")))
        for sprache, wert in uebersetzt.items():
            if set(re.findall(r"\{(\w+)\}", wert)) != soll:
                abweichung[f"{schluessel}/{sprache}"] = wert
    assert not abweichung, f"Platzhalter passen nicht: {abweichung}"


def test_die_seite_ruft_nur_vorhandene_schluessel():
    """Ein fehlender Schlüssel steht als Rohtext auf der Seite."""
    vorhanden = set(texte())
    fehlt = set()
    for name, inhalt in quelltexte().items():
        for s in re.findall(r"\bt\(\s*'([\w.]+)'", inhalt):
            # t('genre.' + key) wird erst zur Laufzeit vollständig
            if not s.endswith(".") and s not in vorhanden:
                fehlt.add(f"{name}: {s}")
    assert not fehlt, f"unbekannte Textschlüssel: {fehlt}"


def test_auch_die_umwegigen_schluessel_gibt_es():
    """Nicht jeder Schlüssel steht direkt in t() — manche über eine Variable.

    Die Kartenbeschriftung wählt ihren Schlüssel je nach Zahl der Pins aus drei
    Möglichkeiten aus; keine davon fände die Prüfung darüber.
    """
    vorhanden = set(texte())
    raeume = {s.split(".", 1)[0] for s in vorhanden}
    fehlt = set()
    for name, inhalt in quelltexte().items():
        for s in re.findall(r"'([a-z][A-Za-z0-9]*\.[A-Za-z0-9.]+)'", inhalt):
            if s.split(".", 1)[0] in raeume and s not in vorhanden:
                fehlt.add(f"{name}: {s}")
    assert not fehlt, f"unbekannte Textschlüssel: {fehlt}"


def test_die_seite_steht_auf_deutsch_wie_die_tabelle():
    """Ohne Skript gilt, was in index.html steht — und das muss noch stimmen.

    Beim Umbau auf ein einziges Entfernungsfeld zog die Tabelle mit, die Seite
    nicht: Dort erklärte der Vortext weiter „zwei Felder statt eines Reglers".
    Mit Skript sieht das niemand, weil die Tabelle alles überschreibt; ohne
    Skript, beim Laden und für Suchmaschinen steht der alte Satz da.
    Texte mit Platzhaltern und leere Elemente füllt erst das Skript, die
    bleiben außen vor.
    """
    tabelle = texte()

    def glatt(s: str) -> str:
        s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\\'", "'")
        return re.sub(r"\s+", " ", s).strip()

    def deutsch(schluessel: str) -> str | None:
        de = tabelle.get(schluessel, {}).get("de")
        return None if de is None or "{" in de else glatt(de)

    abweichend = []
    for m in re.finditer(r'<(\w+)[^>]*?\sdata-i18n(?:-html)?="([\w.]+)"[^>]*>(.*?)</\1>',
                         SEITE, re.S):
        soll = deutsch(m.group(2))
        if soll is not None and glatt(m.group(3)) not in ("", soll):
            abweichend.append(f"{m.group(2)}: {glatt(m.group(3))!r}")
    for tag in re.findall(r"<[^>]+>", SEITE):
        for art, attr in (("title", "title"), ("aria", "aria-label"),
                          ("ph", "placeholder"), ("content", "content")):
            k = re.search(rf'data-i18n-{art}="([\w.]+)"', tag)
            v = re.search(rf'\s{attr}="([^"]*)"', tag)
            soll = deutsch(k.group(1)) if k and v else None
            if soll is not None and glatt(v.group(1)) != soll:
                abweichend.append(f"{k.group(1)} ({attr}): {glatt(v.group(1))!r}")
    assert not abweichend, "index.html weicht ab:\n" + "\n".join(abweichend)


def test_keine_verwaisten_texte():
    """Ein Text, den niemand ruft, ist Ballast — und beim Übersetzen Arbeit.

    Ohne die Tabelle selbst gesucht: In ihr steht jeder Schlüssel schon als
    Definition. Gerufen wird er als `t('x.y')` im Skript oder als
    `data-i18n="x.y"` in der Seite — beide Schreibweisen zählen.
    """
    alles = "\n".join(quelltexte(mit_tabelle=False).values())
    verwaist = sorted(k for k in texte()
                      if f"'{k}'" not in alles and f'"{k}"' not in alles
                      # t('genre.' + key) und t('sort.' + key) sind Familien
                      and not re.match(r"^(genre|sort)\.", k))
    assert not verwaist, f"nirgends verwendet: {verwaist}"


def test_das_readme_nennt_die_zahl_der_schluessel():
    """Wer übersetzt, plant nach dieser Zahl.

    Das README nannte 248 Schlüssel, als es längst 299 waren: Mit jeder neuen
    Funktion kamen Texte dazu, die Zahl blieb stehen.
    """
    readme = (BASE / "README.md").read_text(encoding="utf-8")
    zahl = len(texte())
    genau = re.search(r"\(site/js/i18n\.js\), ([\d.]+) Schlüssel", readme)
    assert genau, "das README nennt die Zahl der Schlüssel nicht mehr"
    assert int(genau.group(1).replace(".", "")) == zahl
    rund = re.search(r"`site/js/i18n\.js` \| rund ([\d.]+) Texte", readme)
    assert rund, "die Modultabelle nennt die Zahl der Texte nicht mehr"
    assert abs(int(rund.group(1).replace(".", "")) - zahl) <= zahl // 10
