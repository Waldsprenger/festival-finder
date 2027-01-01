# Festival-Übersicht weltweit

Fünfzehn Festivalverzeichnisse, zu einem weltweiten Bestand zusammengeführt, plus
eine statische Webseite, die daraus Schritt für Schritt nach Ort, Zeitraum,
Entfernung, Preis, Größe, Bands und Genre filtert. Ein Datenlauf hält beides aktuell,
ohne dass ein Rechner dafür laufen muss.

**Stand** nach dem Lauf vom 21. Dezember 2026: 13.950 Festivals in 132 Ländern,
50.810 Acts · [Änderungshistorie](https://github.com/Waldsprenger/festival-finder/commits/main)

```
   fünfzehn Quellen, neun davon im Bestand
        │  quellen/          je Quelle eine Datei: Adressen finden, Seite lesen
        ▼
   23.635 Funde              Fund: eingefrorener Datensatz mit festen Feldern
        │  bund/             neun Stufen gegen Dubletten
        ▼
   13.950 Festivals   →   data/festivals.json
        │  ausgabe/          Koordinaten, Preise, Genres, Zahlenreihen
        ▼
   site/data.js + geo.js  →  die Webseite
```

## Der Aufbau

Ein Paket mit einer Tür. Die Kernschicht kennt keine Dateien und kein Netz, die
Quellen kennen kein Zusammenführen, die Ausgabe kennt keine Quellen — was
zusammengehört, liegt beieinander, und was nichts miteinander zu tun hat, weiß
nichts voneinander.

| Modul | Aufgabe |
|---|---|
| `festivalfinder/pfade.py` | Pfade; JSON, Text und Bytes atomar schreiben |
| **`kern/`** | **die Regeln — ohne Ein- und Ausgabe** |
| `festivalfinder/kern/zeit.py` | jede Schreibweise der Quellen → ein `date` |
| `festivalfinder/kern/text.py` | Namen vereinheitlichen: Schlüssel, Bandnamen, Kürzel |
| `festivalfinder/kern/geld.py` | Preise lesen, prüfen, in Euro umrechnen |
| `festivalfinder/kern/orte.py` | Länder, Überseegebiete, Länderkästen, Koordinatenprüfung |
| `festivalfinder/kern/genres.py` | Genre-Freitext → 17 Oberbegriffe |
| `festivalfinder/kern/fund.py` | `Fund`: was eine Quelle liefert, samt Trichter |
| `festivalfinder/kern/festival.py` | `Festival`: was daraus wird, samt Ausgabeform |
| **`netz/`** | **Abruf** |
| `festivalfinder/netz/abrufer.py` | `Abrufer`: holen, zwischenspeichern, Abstand halten, 403 achten, 429 abwarten, Frist des Laufs |
| `festivalfinder/netz/robots.py` | robots.txt lesen, wie RFC 9309 es vorschreibt |
| `festivalfinder/netz/lesen.py` | Elementbaum, Sitemap, Datenblatt (schema.org) |
| **`quellen/`** | **eine Datei je Verzeichnis** |
| `festivalfinder/quellen/basis.py` | was alle Quellen gemeinsam haben |
| `festivalfinder/quellen/festivalticker.py` | dichteste Abdeckung für Deutschland; angehalten seit dem 24. Dezember 2026 |
| `festivalfinder/quellen/festivalsunited.py` | Lineups, Preise, Datenblatt je Seite |
| `festivalfinder/quellen/festivalalarm.py` | Spielstätte, Besucherzahl, Preise |
| `festivalfinder/quellen/festivalhopper.py` | deutschsprachig, mit Lineups |
| `festivalfinder/quellen/festivalplaner.py` | Deutschland und Nachbarn, mit Preis, Kapazität und Line-up |
| `festivalfinder/quellen/wannafest.py` | Elektronisches, Benelux |
| `festivalfinder/quellen/festivalinfo.py` | Niederlande und Belgien, aus der Monatsansicht; ruht bis zur Zustimmung |
| `festivalfinder/quellen/touslesfestivals.py` | Frankreich, mit Anschrift und Koordinaten; ruht bis zur Zustimmung |
| `festivalfinder/quellen/festivalflyer.py` | Großbritannien und Irland |
| `festivalfinder/quellen/festivalfinder_eu.py` | Klassik, Theater, Osteuropa |
| `festivalfinder/quellen/festileaks.py` | Niederlande, Belgien und die großen Festivals Europas, aus der Agendaliste |
| `festivalfinder/quellen/festivalabroad.py` | weltweit, mit Koordinaten und Genres |
| `festivalfinder/quellen/technoairlines.py` | Techno und Elektro weltweit; ruht bis zur Zustimmung |
| `festivalfinder/quellen/thatfestivalsite.py` | Australien und die großen Festivals weltweit; ruht bis zur Zustimmung |
| `festivalfinder/quellen/festivism.py` | Nachschlagewerk ohne Termine |
| **`bund/`** | **zusammenführen** |
| `festivalfinder/bund/bandnamen.py` | verbindliche Schreibweisen, Kürzelkollisionen |
| `festivalfinder/bund/regeln.py` | wann zwei Einträge dasselbe Fest meinen |
| `festivalfinder/bund/termine.py` | über den Zeitraum abstimmen; ein Fest oder zwei Ausgaben |
| `festivalfinder/bund/naehe.py` | ob zwei Ortsangaben denselben Ort meinen, notfalls nach der Karte |
| `festivalfinder/bund/stufen.py` | die neun Stufen |
| `festivalfinder/bund/lauf.py` | Reihenfolge festlegen, Stufen ausführen, Vergangenes behalten |
| `festivalfinder/bund/webseiten.py` | eine bessere offizielle Adresse, wenn die erste ein altes Jahr nennt |
| **`ausgabe/`** | **was der Lauf hinterlässt** |
| `festivalfinder/ausgabe/dateien.py` | `data/festivals.json` und drei CSV-Tabellen |
| `festivalfinder/ausgabe/verorten.py` | vier Ränge auf dem Weg zur Koordinate |
| `festivalfinder/ausgabe/daten_js.py` | → `site/data.js`, `site/geo.js`, `site/orte.js` und `site/plz.js` |
| `festivalfinder/ausgabe/seitenteile.py` | welche Dateien die Seite lädt — aus ihr selbst gelesen |
| `festivalfinder/ausgabe/uebersicht.py` | → `data/uebersicht.html`, Kontrolltabelle |
| `festivalfinder/ausgabe/pwa.py` | Manifest, App-Symbole, Service Worker |
| `festivalfinder/ausgabe/artefakt.py` | → `site/artifact.html`, alles in einer Datei |
| **`werkzeug/`** | **was seltener läuft** |
| `festivalfinder/werkzeug/gazetteer.py` | Ortsverzeichnisse aus GeoNames |
| `festivalfinder/werkzeug/weltkarte.py` | Kartenumrisse aus Natural Earth |
| `festivalfinder/werkzeug/geokodieren.py` | Ortskoordinaten von Nominatim → `data/geo.json` |
| `festivalfinder/werkzeug/schriften.py` | Display-Schrift als data-URI |
| `festivalfinder/werkzeug/preisverlauf.py` | was ein Ticket zuerst und was es heute kostet |
| `festivalfinder/werkzeug/neuheiten.py` | seit wann wir welches Festival und welche Band kennen |
| `festivalfinder/werkzeug/chronik.py` | ein Strich je Monat: Bestand und Quellenausbeute |
| `festivalfinder/werkzeug/schnappschuss.py` | der letzte gute Stand jeder Quelle, mit Datum je Datensatz |
| `festivalfinder/werkzeug/heimlauf.py` | festivalticker einmal die Woche von zu Hause: wann fällig, was veröffentlicht wird; steht seit dem 24. Dezember 2026 |
| `festivalfinder/werkzeug/gedaechtnis.py` | was der Serverlauf dem nächsten mitgibt, gepackt in eine Datei |
| `festivalfinder/werkzeug/meldung.py` | ein GitHub-Issue, wenn der Lauf Hilfe braucht |
| **oben** | |
| `festivalfinder/sammeln.py` | der Sammellauf über alle Quellen |
| `festivalfinder/pruefung.py` | Stimmigkeit, Einbruch gegenüber dem letzten Lauf, Schranke vor dem Veröffentlichen |
| `festivalfinder/sperrliste.py` | was laut `data/gesperrt.json` nicht mehr auf der Seite erscheinen soll |
| `festivalfinder/cli.py` | ein Einstiegspunkt für alles |
| `festivalfinder/__main__.py` | macht `python -m festivalfinder` möglich |

Und in `site/` die Seite selbst — reines HTML, CSS und JavaScript, kein
Bauschritt, keine Bibliothek. Die Reihenfolge in `index.html` ist verbindlich:
Der Service Worker und die gebündelte Einzelseite lesen genau diese Liste.

| Datei | Aufgabe |
|---|---|
| `site/index.html` | das Gerüst: sieben Schritte, Ergebnis, Rückmeldung, Fuß |
| `site/style.css` | Aussehen, inklusive der Regeln fürs Telefon |
| `site/js/i18n.js` | rund 340 Texte in dreizehn Sprachen |
| `site/js/daten.js` | `window.DATA`, Spaltennamen, abgeleitete Register, Geodaten nachladen |
| `site/js/text.js` | `fold` nach den Regeln aus `data/faltung.json`; Datum, Land und Preis in der Sprache der Seite |
| `site/js/sprache.js` | Übersetzen und Umschalten, Zahlen in Hilfetexten |
| `site/js/zustand.js` | was eingestellt ist, was daraus folgt, wie sortiert wird |
| `site/js/wohnort.js` | von einer Eingabe aus jedem Land — Postleitzahl, Ort, Adresse — zu einem Punkt auf der Erde |
| `site/js/karte.js` | die Landkarte auf Canvas: Umrisse, Bereich, Pins, Zoom |
| `site/js/kette.js` | die sieben Schritte: aufklappen, zusammenklappen, weiterreichen, Fokus und Ansagen |
| `site/js/auswahl.js` | Bandsuche und Genreauswahl |
| `site/js/liste.js` | Treffer: Satz, Sortierung, Karten |
| `site/js/wunsch.js` | gemerkte Suchen und was seit dem letzten Besuch dazukam |
| `site/js/merkliste.js` | einzelne Festivals merken, wiederfinden, teilen, als Kalenderdatei |
| `site/js/aehnlich.js` | ähnliche Festivals: kommende mit vielen derselben Bands |
| `site/js/oberflaeche.js` | Hilfetexte, Installation, Rückmeldung, Rechtstexte |
| `site/js/start.js` | die Verdrahtung |
| `site/data.js` | die Festivals, von `ausgabe/daten_js.py` bei jedem Lauf erzeugt |
| `site/geo.js` | Orte, Postleitzahlen, Kartenumrisse — ändern sich selten, bleiben im Speicher |
| `site/orte.js` | das große Ortsverzeichnis samt Zweitnamen und Bundesstaaten, nur bei Bedarf nachgeladen |
| `site/plz.js` | Postleitzahlen aus 117 Ländern, nur bei Bedarf nachgeladen |

## Selbst bauen

```bash
pip install -r requirements.txt
python -m festivalfinder alles
```

`requirements.txt` nennt jede Fassung fest, auch die der Pakete, die requests,
beautifulsoup4 und pillow selbst mitbringen. Bis zum 16. Dezember 2026 holte
jeder Lauf das jeweils Neueste; eine neue Fassung kommt jetzt erst in den
Lauf, wenn sie dort eingetragen ist und die Tests bestanden hat.

Ein vollständiger Lauf holt rund 24.000 Detailseiten. Alle Quellen sammeln
zugleich, jede in dem Abstand, den ihr Rechner verträgt (siehe „Am 22. August
2026: zu schnell gefragt"). Damit dauert der Lauf so lange wie seine langsamste
Quelle; nacheinander, wie bis zum 4. Oktober 2026, waren es acht Stunden.
Jede Seite landet gepackt unter `cache/`. Gefragt wird jede Quelle höchstens
einmal je Woche: Ein zweiter Lauf davor nimmt ihren abgelegten Stand und kommt
ohne einen einzigen Abruf aus, auch mit `--frisch`. Einzelne Schritte lassen
sich auch getrennt starten:

```bash
python -m festivalfinder sammeln --limit 20   # Testlauf mit wenigen Seiten
python -m festivalfinder sammeln --frisch     # neu abrufen, was sich geändert haben kann
python -m festivalfinder sammeln --since 2006 # das komplette Archiv
python -m festivalfinder alles --offline      # nur aus dem Zwischenspeicher, kein Abruf
python -m festivalfinder bauen                # nur die Webseite
python -m festivalfinder verzeichnis          # Ortsverzeichnis erneuern
python -m festivalfinder karte                # Kartengrenzen erneuern
python -m festivalfinder symbole              # App-Symbole neu zeichnen
python -m festivalfinder heimlauf             # was GitHub nicht erreicht; zurzeit nichts
python -m festivalfinder alles --frist 240    # nach vier Stunden nichts mehr abrufen
```

`--offline` nimmt jede Seite aus `cache/`, gleich wie alt, und fragt keinen
Rechner — weder die Quellen noch Nominatim. Damit lässt sich eine Änderung am
Code gegen genau dieselben Seiten prüfen, ohne die Quellen ein zweites Mal zu
belasten. Ortsverzeichnis und Kartengrenzen überspringt `alles` von selbst,
solange ihre Dateien vollständig da sind; nur mit `--frisch` baut es sie immer
neu, aus den vorhandenen Downloads. Die Schrift gehört nicht mehr zum
regelmäßigen Lauf, sie liegt fertig im Projekt.

Die Webseite braucht keinen Server; `site/index.html` lässt sich per
Doppelklick öffnen.

## Die Quellen

| Quelle | Weg zu den Adressen | Seiten (2026) |
|---|---|---:|
| festivism.com | Sitemap; ein Nachschlagewerk ohne Termine | 5.206 |
| festivalsunited.com | Sitemap je Jahrgang **und** alle Länderseiten | 3.235 |
| festivalabroad.com | Sitemap; Titel, wo das Datenblatt fehlt | 3.261 |
| festivalplaner.de | Sitemap, ohne vergangene Ausgaben und Testeinträge; seit Dezember 2026 | 2.667 |
| wannafest.com | `sitemaps/festivals-1.xml` | 2.113 |
| festivalfinder.eu | Trefferliste der European Festivals Association, geblättert | 2.072 |
| festivalticker.de | alle Listenseiten: Jahres-, Monats-, Länder- und Statusarchive; angehalten seit dem 24. Dezember 2026 | 1.971 |
| festival-alarm.com | Jahresseiten **und** die Regionsseiten je Land | 935 |
| festivalhopper.de | `sitemap-festivals.xml`, Jahrgang steht in der Adresse | 746 |
| festileaks.com | die Liste der Agenda, 20 Festivals je Seite; seit Dezember 2026 | 21 |
| festivalflyer.com | die Startseite, mehr ist nicht erreichbar; ruht seit Oktober 2026 | 12 |
| festivalinfo.nl | 13 Monatsseiten, je Festival ein Datenblatt; ruht bis zur Zustimmung | 13 |
| technoairlines.com | Festivalkarten der Sitemap, Jahrgang steht in der Adresse; ruht bis zur Zustimmung | 892 |
| touslesfestivals.com | die Agenda Seite für Seite, je Festival ein Datenblatt; ruht bis zur Zustimmung | rund 120 |
| thatfestivalsite.com | Sitemap ohne brauchbares Änderungsdatum, nur alle vier Wochen; ruht bis zur Zustimmung | 1.699 |

Wie viele Festivals jede Quelle zuletzt beigetragen hat, steht hier nicht, denn das
ändert sich mit jedem Lauf. Es steht im veröffentlichten Laufbericht
`/daten/lauf.json` unter `quellen`.

Die zweiten Wege sind nachgemessen, nicht geraten: Über die Länderseiten von
festivalsunited sind 30 Detailseiten erreichbar, die in der Sitemap fehlen —
darunter das Exit Festival in Novi Sad. Eine Quelle, die alles in einer Liste
oder Datei führt, liest `sammeldatei` auf einmal, statt jede Festivalseite
einzeln abzurufen (festivalinfo aus der Monatsansicht, festileaks aus der Liste
seiner Agenda).

Eine Quelle kann **ruhen**: `ruht` in ihrer Datei nennt den Grund, der Lauf
fragt sie nicht mehr, zählt ihre Null nicht als Einbruch und vermerkt sie in
Bericht und Chronik unter `ruhend`. Ihre Daten gehen mit, auch die alten, und
zwar schon mit dem nächsten Push: Er führt den Bestand aus den Ständen der
übrigen Quellen neu zusammen, ohne eine Anfrage („Wenn ein Betreiber Nein
sagt"). Vergangene Ausgaben, an denen sie beteiligt war, behält der Bestand
nicht, wenn keine andere sie mehr führt, und ihr letzter Stand reist nicht im
Gedächtnis des Laufs mit. Ihre gespeicherten Seiten
löscht der nächste Lauf sofort, auch Listen und Sitemaps: Im Kopf jeder Datei
steht, von welchem Rechner sie kommt. (Bei Dateien von vor dem 28. Dezember 2026
fehlt das; sie gehen mit dem Aufräumen, spätestens nach sechs Wochen.) In Fußnote
und Impressum steht sie nicht: Dort stehen nur Seiten, von denen Daten kommen.

Eine ruhende Quelle kann sich einmal im Monat prüfen lassen: Der erste Lauf
eines Monats, der also die Chronikzeile anlegt, fragt bei ihr nach
(`wieder_offen`). Das Ergebnis steht unter `ruhend_geprueft` in Bericht und
Chronik; ist sie wieder offen, steht zusätzlich eine Warnung dabei. In den
Bestand fließt das trotzdem nicht, sonst hätte er an einem Tag im Monat ein
paar hundert Festivals mehr und am nächsten wieder nicht. Ob die Quelle wieder
mitläuft, entscheidet ein Mensch: Dafür genügt es, `ruht` zu leeren.

Seit Oktober 2026 ruht auch **festivalflyer**, aus einem anderen Grund: Die
Startseite nennt nur noch zwei Festivals, ihr Datenblatt trägt kein Land mehr
und bei einem nicht einmal einen Ort; die Detailseiten stehen sogar noch auf
2023. Seit September stand deshalb in jedem Lauf „kein einziger Fund". Die
monatliche Prüfung sieht auf der Startseite nach, ob sie wieder ein kommendes
Festival mit Land nennt — eine Anfrage.

Im Dezember 2026 fielen drei Quellen ganz heraus, mit Leser, Testseiten und
Nennung in Fußnote und Impressum: Zwei Betreiber haben widersprochen, der
dritte gibt seine Daten nur über eine eigene Schnittstelle her. Welche es sind,
steht unten unter „Nicht erfasst". Was nur sie kannten, fehlt seither im
Bestand, vor allem Festivals in Frankreich, Spanien und den USA. Die Schranke
vor dem Veröffentlichen hält das nicht für einen Einbruch (siehe „Erst prüfen,
dann veröffentlichen").

Auch die Verläufe behalten nichts von ihnen. Festivals, die seit dem Lauf vom
21. Dezember 2026, dem ersten ohne sie, keine Quelle mehr nennt, gehen samt
Preis und Lineup, statt die üblichen zwei Monate zu warten; taucht eines davon
später bei einer laufenden Quelle auf, gilt es als neu. Preise, die zuerst in
ihrer Schreibweise und vor diesem Tag beobachtet wurden, gehen ebenso. Das
trifft auch festivalsunited, festivalalarm und festivalabroad, die Preise
genauso schreiben; dort beginnt die Beobachtung neu, und ein Startpreis in
Klammern verschwindet. Beides tilgt das Gedächtnis des Laufs beim Packen und
Auspacken, einmal: Was danach dazukommt, trägt ein späteres Datum. Seiten im
Zwischenspeicher, die seit dem 21. Dezember kein Lauf mehr geholt oder
bestätigt hat, darunter Sitemaps und Feeds der drei, gehen beim Packen, auch
wenn der Lauf vorher abbricht. Den alten Zwischenspeicher vom Dezember, der
noch Daten der drei trug, gibt es in diesem Projekt nicht: Es ist am
24. Dezember neu angelegt (siehe „Veröffentlichen").

Von Anfang an ruhen die Quellen, die im Dezember 2026 dazukamen und deren
Bedingungen für jede Nutzung eine vorherige Zustimmung verlangen. Ihre Leser
sind trotzdem fertig und geprüft; bis ein Betreiber zustimmt, bekommt seine
Quelle keine einzige Anfrage. Stimmt er zu, genügt es, `ruht` zu leeren und
die Quelle in Fußnote und Impressum aufzunehmen — beides prüfen die Tests.

- **festivalinfo.nl**, die Festivalagenda der Niederlande und Belgiens: Der
  Urheberrechtshinweis verlangt für jede Vervielfältigung eine vorherige
  Zustimmung. Gelesen würde die Monatsansicht, die jeden Monat ganz zeigt
  (Juli 2026: 257 Festivals auf einer Seite) — 13 Anfragen je Lauf statt rund
  2.000.
- **technoairlines.com**, rund 900 Techno- und Elektrofestivals weltweit, mit
  Spielstätte und offizieller Seite: Die Bedingungen verbieten jede Nutzung
  ohne vorherige schriftliche Erlaubnis. Gelesen würden die Festivalkarten der
  Sitemap samt `lastmod` — wichtig, weil jede Seite eine halbe Megabyte wiegt.
- **touslesfestivals.com**, die französische Festivalagenda, mit Anschrift,
  Koordinaten, offizieller Seite und Line-up: Die Mentions légales verbieten
  jede Vervielfältigung ohne vorherige schriftliche Erlaubnis. Gelesen würde
  die Agenda Seite für Seite (im Dezember 2026 rund 110 Festivals auf zwölf
  Seiten) und dann je Festival seine Seite.
- **thatfestivalsite.com**, rund 1.700 Festivals, vor allem aus Australien,
  mit Koordinaten: Die Bedingungen verbieten jede Verwertung ohne
  ausdrückliche Erlaubnis. Jede Seite wiegt anderthalb Megabyte, und die
  Sitemap sagt nicht, welche sich geändert hat. Gefragt würde deshalb
  höchstens alle vier Wochen, mit einer Sekunde Abstand.

Was jede Quelle beiträgt und wo ihre Fallen liegen, steht im Kopf ihres
Abschnitts in [quellen/](festivalfinder/quellen/). Sieben Beispiele:

- **festivalsunited** legt jeder Seite ein Datenblatt nach schema.org bei. Der
  Fließtext hat Vorrang — er beschreibt die dargestellte Ausgabe —, das
  Datenblatt füllt Lücken: Spielstätte, Postleitzahl, Koordinaten,
  Einstiegspreis, Absagestatus. Das brachte die fehlenden Spielstätten von
  2.438 auf 683 und verdoppelte fast die über Postleitzahl verorteten Festivals.
  Beim Termin ist es umgekehrt: Dort geht das Datenblatt vor, sofern es
  dieselbe Ausgabe meint. Im Fließtext stehen auch Kommentare mit Datum und
  Uhrzeit; zwei Festivals trugen so den Tag, an dem jemand etwas geschrieben
  hatte. Und als Preis zählt nur, was in einer Ticketzeile steht: Bei 94
  Festivals stand „ab 12,90 Eur", der Sparpreis aus einer Werbung der Bahn.
- **wannafest** führt weit überwiegend Clubabende: In einer Stichprobe von 400
  Einträgen waren 359 „Indoor". Übernommen wird nur, was sich als Festival zu
  erkennen gibt — am Namen oder daran, dass es draußen stattfindet. Als letzten
  Tag nennt die Seite den, an dem die Musik ausgeht, und sei es um 0:59 Uhr.
  Die Uhrzeit steht nur im Datenblatt; endet ein Fest vor 10 Uhr, zählt der Tag
  davor. Bis Dezember 2026 dauerten 724 von 1.138 Festivals einen Tag zu lang.
  Und jede Seite zeigt nur einen Tag, meist den letzten; die übrigen stehen
  darunter unter „Other days in this event". Wacken 2026 war deshalb eintägig,
  und 246 Festivals begannen zu spät. Auch das Line-up steht nur im Datenblatt:
  11.229 Auftritte bei 729 Festivals, die bis dahin niemand las.
- **festivalhopper** nennt erst die großen Namen einzeln und danach die übrigen
  mit Kommas. Verlinkt ist nur, wer dort eine eigene Karte hat. Bis Weihnachten
  2026 zählten allein diese Links, und von rund 15.000 bestätigten Auftritten
  kamen 8.900 an. Jetzt gilt die ganze Aufzählung, bis zu der Zahl, die davor
  steht („sind 63 Bands bestätigt"). Vor jedem Wert
  steht ein Bildzeichen („🌍 🇦🇹 Österreich"). Das Muster, das es überspringen
  sollte, fraß bis Dezember 2026 auch das Ö, und alle 38 Festivals in
  Österreich fielen weg.
- **festivalabroad** hat für 2.334 seiner 3.261 Feste kein Datenblatt: nämlich
  für die, deren nächster Termin noch aussteht („TBA — last edition: 8 Jul
  2026"). Name, Ort und Land stehen dort im Seitentitel; sie kommen terminlos
  mit. Schneidet der Titel das Land ab („United State…"), bleibt das Feld leer
  statt falsch. Aus der Anschrift streicht die Quelle nur die Ziffern: „AB
  Amsterdam", „Roma RM", und wo sie die Straße für den Ort hält, „Jamaica
  Street". Bis Dezember 2026 stand das so auf der Seite, bei gut 100 Festivals;
  jetzt fällt der Rest weg, und statt der Straße bleibt der Ort leer.
- **festivism** ist ein Nachschlagewerk: Es führt das Fest, nicht seine nächste
  Ausgabe, und nennt deshalb nie ein Datum. Seine 17 Veranstaltungen im Land
  „XW" sind Konzerte in Minecraft und Roblox — die gibt es wirklich, hinfahren
  kann man nicht.
- **festivalplaner** stammt zu neun Zehnteln aus einem Massenimport vom Mai
  2026. Darunter sind vergangene Ausgaben mit eigener Seite („lowlands-2016",
  348 Seiten, die der Lauf gar nicht erst holt), ein Testeintrag und leere
  Doppel wie „hurricane-2", das nur Name und Land trägt. Was weder Termin noch
  Ort nennt, wird übergangen. Die Sitemap nennt die Seiten ohne „www."; der
  Lauf fragt gleich unter der Adresse, auf die sonst jede Anfrage umgeleitet
  würde.
- **festileaks** ist die Agenda einer niederländischen Festivalgemeinde. Gelesen
  wird nur ihre Liste, denn die Seiten der Festivals beantwortet der Server mit
  404, obwohl sie im Browser zu sehen sind. Die Liste nennt Name, Termin und
  Ort, dazu **höchstens drei Acts** je Festival; vom Rest steht dort nur die Zahl
  („+294 meer"). Wo keine andere Quelle ein Line-up hat, bleibt es also bei
  dreien. Städte heißen niederländisch („Neurenberg") und werden übersetzt. Jede
  Seite sagt, wie viele Festivals es insgesamt sind; kommt eine nicht
  vollständig an, gilt der letzte gute Stand, ebenso, wenn mehr als zwanzig
  Festivals fehlen oder ohne Termin oder Ort ankommen. Die robots.txt gibt die
  Liste frei, und der Disclaimer verbietet das Auslesen nicht (geprüft im
  Dezember 2026). Widerspricht der Betreiber, fällt die Quelle heraus.

**Nicht erfasst** — geprüft wurden neunzehn weitere Adressen und im Dezember
2026 noch einmal dreißig, jede mit robots.txt und einem Blick auf ihren Aufbau;
sechzehn davon am 24. Dezember ein zweites Mal:

| Quelle | Grund |
|---|---|
| bandsintown.com | **403**; die Schnittstelle nur für Künstler und ihre Beauftragten, private Projekte sind ausgeschlossen |
| festicket.com | **403**, ClaudeBot in der robots.txt |
| musicfestivalwizard.com | **403** (Cloudflare) auf die Festivalliste; die robots.txt antwortet und verbietet sie nicht |
| songkick.com | **406**, weist die Anfrage ab; die Schnittstelle nur mit Vertrag und Lizenzgebühr, nicht für Hobbyprojekte |
| dice.fm | 22.209 Einzelveranstaltungen, überwiegend Clubabende und Musikquiz |
| festivalplaner.com, timeout.com | redaktionelle Beiträge, keine Datenbank |
| viberate.com | Auswertungen für die Musikbranche; die Bedingungen verbieten jedes automatische Auslesen ohne schriftliche Vereinbarung |
| findyourfest.com, musicworldwidedirectory.com | im Browser zusammengesetzt bzw. reine Linksammlung |
| tools4music.com | 79 Einträge, alle schon vorhanden |
| bachtrack.com, de.concerty.com | Liste wird im Browser zusammengesetzt |
| musicfestadvisor.com, festivalcalendars.com | Listenartikel statt Datenbank |
| concerty.com, openairguide.net, efestivals.co.uk, infoconcert.com | **403** (Cloudflare) |
| ra.co | **403** (DataDome); Programme laut Bedingungen nur mit vorheriger schriftlicher Erlaubnis |
| quicket.co.za | Ticketverkauf aller Art; die Startseite ist eine App-Hülle ohne Inhalt, die offizielle Schnittstelle verlangt eine Anmeldung und nennt keine Bedingungen |
| skiddle.com | Roboter laut Disclaimer verboten; die Schnittstelle nur auf Antrag, nichtkommerziell, mit Skiddles Logo und mit unveränderten Daten |
| edmtrain.com | eine Schnittstelle, deren Bedingungen das Mischen mit anderen Quellen verbieten und höchstens 24 Stunden alte Daten erlauben |
| howler.co.za | Bedingungen verbieten Roboter |
| pollstar.com, mixmag.asia | Nachrichten und Magazine, kein Verzeichnis |
| indiehoy.com | lesbar, aber eine Konzertagenda für Argentinien: Unter 164 Terminen stehen rund zehn Festivals, die meisten großen davon kennt der Bestand schon |
| festival-abroad.com, thatfestivalsite.com.au | gibt es nicht; gemeint waren festivalabroad.com und thatfestivalsite.com |
| festapp.io, festivalnetworks.com | die Betreiber haben im Dezember 2026 widersprochen; nicht wieder aufnehmen |
| jambase.com | Seiten laut Bedingungen nicht automatisch lesbar; die Schnittstelle nur, wenn ihre Daten in keiner Datei stehen, die jeder herunterladen kann (vom Betreiber bestätigt). Bei einer Seite ohne Server steht aber jede Angabe in `data.js`; deshalb bleibt die Quelle draußen |

Die Sperren werden nicht umgangen: Ein Cloudflare-Schutz ist eine Entscheidung
des Betreibers. Dasselbe galt für **festivalticker** — mit einer Besonderheit,
die lange niemand sah: Dem eigenen Rechner antwortete die Seite normal (200),
dem Lauf auf GitHub-Servern dagegen mit **403 auf jede einzelne
Listenseite**. Nach fünf Absagen fragt der Lauf einen Rechner für den Rest des
Durchgangs nicht weiter — 213 abgewiesene Anfragen je Lauf sind niemandem
gedient. Dass ein 403 von festivalticker auch heißen kann „ihr wart zu
schnell", zeigte sich erst im August am eigenen Rechner. Seit dem 24. Dezember
2026 fragt dort gar kein Lauf mehr (beides siehe unten).

### Weltweit statt nur Europa

Bis zuletzt hat der Lauf alles verworfen, was außerhalb Europas lag — an neun
Stellen: in sechs Lesern, beim Zusammenführen, in der Selbstprüfung und im
Geokodierer. An ihre Stelle ist die Frage getreten, die immer die eigentliche
war: **Ist das überhaupt ein Land?** Sie hält „Bayern" und „Region Hannover"
draußen, ohne einen Erdteil auszuschließen.

Dafür kennt `festivalfinder/kern/orte.py` jetzt alle 252 Staaten — die Liste
entsteht in `festivalfinder/werkzeug/gazetteer.py` aus der Länderdatei von GeoNames und liegt als
`data/laender.json` bei. Deutsche Namen stehen weiter von Hand darin, weil die
Quellen deutsch schreiben; die englischen kommen aus der Datei.

Allein diese Öffnung brachte **538 Festivals in 30 zusätzlichen Ländern**, die
die alten Quellen die ganze Zeit geliefert hatten und die weggeworfen wurden.

### Der letzte gute Stand jeder Quelle

Jede Quelle legt ab, was sie zuletzt geliefert hat:
`data/schnappschuss/<quelle>.json.gz`. Bis Dezember 2026 tat das nur
festivalticker, das dem Serverlauf mit 403 antwortet. Dann lieferte
festival-alarm an einem Tag 793 statt 1.391 Festivals und am nächsten gar
keine, und festivalfinder.eu fiel mit einem einzigen 429 auf der ersten
Listenseite ganz aus. Seither springt der Stand nicht erst ein, wenn eine
Quelle ganz schweigt, sondern Seite für Seite: Was heute nicht zu holen war —
Zeitüberschreitung, 429, Frist des Laufs —, behält den Datensatz vom letzten
Mal. Keine Sperre wird dabei umgangen; die Daten stammen aus Abrufen, die die
Seite selbst beantwortet hat.

Bei einer Quelle, die ihre Festivals nur in einer Liste nennt, geht das nicht
Seite für Seite: Fehlt eine einzige Seite der Agenda von festileaks, gilt der
Abruf als gescheitert, und der ganze letzte Stand springt ein. Sonst sähe es so
aus, als gäbe es die Festivals dieser Seite nicht mehr.

Am 21. Dezember 2026 bat festivalfinder.eu so beharrlich um Ruhe, dass 40
Trefferlisten liegen blieben; ihre 400 Festivals kamen aus dem Lauf vom
14. Dezember, und der Lauf meldete das, noch im Vorgängerprojekt, in einem
Issue. Seither fragt er dort höchstens einmal je Sekunde.

Sechs Regeln halten das ehrlich, alle durch Tests festgehalten:

* **Geschrieben** wird nur, was auch gefunden wurde. Ein Lauf mit null Funden
  lässt die Datei unangetastet — sonst löschte ausgerechnet der Lauf, der
  nichts erreicht, die letzte Abschrift. Teilläufe (`--limit`) schreiben nie
  und ergänzen nichts.
* **Datiert** wird je Datensatz: wann ihn die Quelle zuletzt beantwortet hat.
  Wer übernommen wird, behält sein altes Datum. Neu datiert wird nur, was die
  Quelle wirklich beantwortet hat: Ein Lauf, der jede Seite aus dem
  Zwischenspeicher nimmt, sieht von außen aus wie ein frischer und trug den
  Stand deshalb auf heute — zweimal geschehen, am 22. und 23. August 2026.
* **Acht Wochen** trägt ein Datensatz, dann fällt er heraus, auch wenn die
  Quelle bis heute schweigt (`HOECHSTALTER_TAGE`). Entschieden im Dezember
  2026; bis dahin galt ein Stand unbegrenzt.
* **Nicht wieder** kommt, was es nicht mehr gibt (404, 410), was die
  robots.txt heute verbietet und was die Quelle beantwortet hat, ohne dass ein
  Festival darauf stand. Letzteres nur, solange die Quelle wenigstens die
  Hälfte ihres Standes liefert und nicht auf einmal mehr als jedes zwanzigste
  kommende Festival verstummt ist — sonst ist eine Seite mit Status 200 eher
  eine Sperrseite als ein leeres Verzeichnis.
* **Einzeln gefragt** wird, was bekannt ist und noch bevorsteht, in der
  Übersicht der Quelle aber fehlt. Ein zurückgezogenes Festival verschwindet so
  beim nächsten Lauf und nicht erst nach acht Wochen; eines, das es noch gibt,
  bleibt. Nennt die Übersicht gar nichts, ist sie selbst ausgefallen, und der
  Stand springt ein. Fehlen mehr als 15 %, steht das im Bericht: Neue Festivals
  fände der Lauf dann nicht.
* **Gemeldet** wird jede Quelle außer festivalticker, die gar nicht
  geantwortet hat, und jede, bei der mehr als 15 % aus früheren Läufen kommen.
  Ab drei Wochen steht das Alter eines mitgebrachten Standes im Bericht, nach
  acht Wochen, dass er nicht mehr trägt. Als Einbruch zählt das Alter nicht:
  Der Maßstab für „ein Fünftel weniger als beim letzten Mal" fröre sonst auf
  dem höchsten je erreichten Wert ein.

Auf der Seite steht unter dem Datenstand klein, wann jede Quelle zuletzt
geantwortet hat (`data/datenstand.json`).

In der Versionsverwaltung liegt keiner dieser Stände: Sie gehören zum
Gedächtnis des Serverlaufs (siehe „Veröffentlichen"). Bis zum 24. Dezember 2026
war der von festivalticker die Ausnahme, weil nur ein Lauf von zu Hause ihn
auffrischen konnte.

**Höchstens einmal je Woche** fragt der Lauf eine Quelle (`takt_tage`, sechs
Tage). Bis Weihnachten 2026 stand das nur im Zeitplan: Jeder Lauf von Hand
fragte alle noch einmal, und dieses README riet sogar dazu. Jetzt gilt so lange
ihr Stand, und das ist keine Störung. Wer zwischen Mittwoch und Sonntag von Hand
sammelt, verschiebt damit den nächsten Abruf: Am Montag darauf sind keine sechs
Tage um, und gefragt wird erst eine Woche später. War der letzte Abruf nur
ein halber, etwa weil die Frist ablief, kommt dran, was damals liegen blieb,
und nur das. festivism wird sogar nur alle vier Wochen gefragt: rund 5.700
Seiten, die sich kaum ändern.

**Eine Antwort ist noch kein Festival.** Drei Störungen sähen aus wie ein
gelungener Lauf, weil jede Seite mit „200 OK" kommt:

* Unter zehn oder mehr Adressen steht dieselbe Seite, etwa ein Hinweis auf
  Wartungsarbeiten. Aus jeder würde ein Festival dieses Namens, und der gute
  Stand wäre überschrieben. Solche Funde zählen nicht. Ein „Oktoberfest" in
  zwölf Städten bleibt, wenn die Quelle diese Seiten schon beim letzten Mal so
  nannte.
* Die Festivals kommen, aber ohne Termin, weil die Quelle ihn anders schreibt.
  Trägt nicht einmal die Hälfte der kommenden Festivals ihren Termin noch, gilt
  der Leser als überholt, und der letzte Stand springt ein.
* Die abgelegte Datei selbst ist beschädigt. Das kostet diese Quelle ihren
  Stand, nicht den Lauf.

#### Am 22. August 2026: zu schnell gefragt

Am Abend davor war eine Aufgabe der Windows-Aufgabenplanung dazugekommen. Sie
sollte den Stand jeden Abend vom eigenen Rechner auffrischen und ihn
veröffentlichen, wenn er sich geändert hatte. Schon beim nächsten Start
beantwortete festivalticker auch von hier jede Anfrage mit 403, genau wie die
des Servers. Das sah aus wie eine Entscheidung gegen diesen Lauf; die Aufgabe
und die beiden Skripte dahinter wurden entfernt.

Es war eine Sperre der Adresse, und der Grund waren wir: zu viele Anfragen in
zu kurzer Zeit. Bis zu vier Arbeitsfäden fragten gleichzeitig, jeder nur 0,3
Sekunden nach seiner vorigen Antwort, rund 2.000 Seiten am Stück. Ein 429 als
Vorwarnung kam nie — festivalticker sperrt gleich. Auf eine Bitte um Ruhe zu
warten, wie es bei jambase hilft, konnte hier also nichts ausrichten.

Seither hält der Abrufer zu jedem Rechner einen **Mindestabstand** ein,
gezählt von Beginn zu Beginn und gleich, wie viele Fäden gerade fragen: im
Allgemeinen höchstens eine Anfrage je Sekunde, bei festivalticker eine alle drei
Sekunden. Sechs große Verzeichnisse antworten seit Monaten auf vier je Sekunde,
ohne um Ruhe zu bitten, und stehen dafür einzeln in `ABSTAND_JE_HAUS`
(`netz/abrufer.py`); mit einer Sekunde Abstand passten ihre 17.000 Seiten nicht
in die Frist des Laufs. Die Abfragen der
Weiterleitungen zu den Festivalseiten zählen mit, denn sie stehen ebenfalls
bei festivalticker. Ein voller Durchgang dort dauerte damit gut 100 Minuten
statt einiger Minuten — das war der Preis dafür, nicht wieder gesperrt zu
werden.

Am 3. Oktober 2026 antwortete festivalticker dem eigenen Rechner wieder, und
der vollständige Lauf vom 4. Oktober holte alle 2.185 Seiten im neuen Abstand,
ohne eine einzige Absage. Auffrischen konnte die abgelegte Datei weiterhin nur
ein Lauf von zu Hause; der Serverlauf bekam weiter 403 und las sie.

Die abgelegte Datei blieb als letzte Abschrift dessen, was die Quelle
beantwortet hatte: 2.185 Datensätze vom 4. Oktober 2026. Wann diese Daten
zu alt sind, um sie noch zu zeigen, war lange eine offene Frage; im Dezember
2026 fiel die Entscheidung: nach acht Wochen. Der Stand vom 4. Oktober trug
danach nicht mehr, und bis zum 24. Dezember nannte die Meldung des Laufs auch
den Befehl, der ihn auffrischte.
Allein von festivalticker kamen zu dem Zeitpunkt 15 der 5.594 kommenden
Festivals — die übrigen stehen auch in anderen Quellen.

Vom Aufräumen des Caches ist die Datei nicht betroffen: Das löscht nur Dateien
unter `cache/`, nur beim `--frisch`-Lauf und nur, was seit gut fünf Wochen
niemand angefasst hat. Die Stände liegen unter `data/schnappschuss/`, nicht im
Cache.

#### Im Dezember 2026: wieder von selbst, einmal die Woche

Dieser Heimlauf steht seit dem 24. Dezember 2026, siehe den nächsten Abschnitt.
So arbeitete er:

```bash
python -m festivalfinder heimlauf --einrichten
```

legt eine eigene Kopie des Projekts an (`festival-finder-heimlauf` im
Benutzerordner) und trägt in die Windows-Aufgabenplanung eine Aufgabe ein,
„Festival-Finder Heimlauf". Sie startet täglich um 20 Uhr, und das meiste
Mal tut sie fast nichts ([werkzeug/heimlauf.py](festivalfinder/werkzeug/heimlauf.py)):

* **Fällig** ist der Heimlauf, wenn der Stand von festivalticker eine Woche
  alt ist, an einem Samstag oder Sonntag schon ab vier Tagen. So liegt er
  meist am Samstagabend bereit, und der Serverlauf am Montag rechnet ihn
  ein. War der Rechner aus, holt der nächste Start das nach, an jedem Tag.
* **Ein Versuch am Tag**, auch wenn er abbricht. Weist festivalticker den
  Lauf ab (403), ruht die Quelle eine Woche. Die Sperre vom August hob sie
  erst nach sechs Wochen auf, jeder neue Anlauf hätte sie verlängern können.
  Was bis zur Absage gelesen war, wird trotzdem veröffentlicht: Jeder
  Datensatz trägt sein Datum, und neuer als der alte Stand ist es allemal.
* **Nach drei Stunden** fragt der Lauf nichts mehr und legt ab, was er hat.
  Nach vier bräche ihn die Aufgabenplanung ab, und mit ihm alles Gelesene.
* **In der eigenen Kopie**, nicht im Arbeitsordner: Sie holt vorher den
  veröffentlichten Stand des Projekts, rechnet also mit geprüftem Code, und
  sie committet und pusht nur die Datei von festivalticker. Woran im
  Arbeitsordner gerade gearbeitet wird, veröffentlicht sie nicht; dort
  verweigert `--woechentlich` den Dienst.
* **Mit „[skip ci]"** im Commit: Ein Push baut nur, er sammelt nicht. Ein Bau
  dazwischen zeigte nichts Neues.
* **Wach** hält der Lauf den Rechner, solange er dauert, gut zwei Stunden.
  Ausschalten lässt er sich trotzdem; dann versucht es der nächste Tag.

Was zuletzt geschah, steht in der Kopie unter `data/heimlauf.log`, der
Zustand (wann versucht, mit welchem Ausgang) in `data/heimlauf.json`. Fällt
der Heimlauf mehrere Wochen aus, merkt es der Serverlauf: Ab drei Wochen
steht das Alter des Standes in seiner Meldung. Entfernen lässt sich die
Aufgabe mit `schtasks /Delete /TN "Festival-Finder Heimlauf" /F`, die Kopie
danach von Hand.

#### Am 24. Dezember 2026: festivalticker angehalten

Auf Wunsch des Betreibers liest kein Lauf die Seiten von festivalticker mehr
aus. Angeboten ist stattdessen eine Schnittstelle
([api.festivalticker.de](https://api.festivalticker.de/)), die auch von
GitHub aus erreichbar ist; die Daten sollen dabei nicht öffentlich auf GitHub
liegen. Seitdem gilt:

* **Keine Anfrage mehr**, weder von zu Hause noch vom Serverlauf, auch nicht
  nach der robots.txt (`angehalten` in
  [quellen/basis.py](festivalfinder/quellen/basis.py)). Die Aufgabe in Windows
  startet weiter täglich, zieht den Code nach und hört dort auf.
* **Zu sehen bleibt der letzte Stand**, der vom 20. Dezember 2026, höchstens
  acht Wochen lang wie bei jeder Quelle. Festivals, die dann schon vorbei sind,
  bleiben länger: wie alle vergangenen Ausgaben 500 Tage, denn angehalten ist
  nicht abgeschaltet.
* **Im Projekt liegt kein Stand und keine Seite mehr davon**, auch nicht in
  älteren Commits (siehe „Am 24. Dezember 2026: das Projekt neu angelegt").
  Der Stand reist im Gedächtnis des Serverlaufs. Geblieben sind einzelne
  Festivals als Beispiele in Tests, Kommentaren und diesem README, Ortsnamen
  in `data/geo.json` und die Zahl der Funde je Monat in `data/chronik.jsonl`.

Sobald die Schnittstelle angeschlossen ist, fallen Heimlauf, Aufgabe und der
Leser der Webseiten weg.

#### festival-alarm: beim Serverlauf

festival-alarm bleibt beim Serverlauf. Am 12. und 13. Dezember 2026 war es von
GitHub aus nicht erreichbar, im zweiten Lauf vom 14. Dezember kamen alle 1.406
Detailseiten; seit Dezember erkennt der Leser halbe Jahresseiten, und der
letzte gute Stand springt ein. Erst wenn es wieder wochenlang ausbleibt, gehört
es in den Heimlauf.

#### Im Dezember 2026: Rücksicht, die wieder nachlässt

Zwischen November und Dezember 2026 brach jeder vierte Lauf nach sechs Stunden
ab, und mit ihm ging alles verloren, was er bis dahin gesammelt hatte. Drei
Ursachen, drei Antworten im Abrufer:

* **Eine Bitte um Ruhe galt für immer.** Jedes 429 verlängerte den Abstand um
  eine Sekunde, bis acht Sekunden je Seite, für den Rest des Laufs. Bei
  jambase machte das aus 2.000 Seiten mehr als vier Stunden. Jetzt wird der
  Abstand nach 25 ruhigen Antworten wieder um eine halbe Sekunde kürzer, bis
  hinunter zum festen Abstand.
* **Wer nicht antwortete, hielt alle auf.** festival-alarm nahm keine
  Verbindung von GitHub-Servern an, und jede Seite hing dreimal 45 Sekunden —
  auf einer von acht Leitungen, die sich alle Quellen teilten. Jetzt wartet
  der Abrufer zehn Sekunden auf die Verbindung, hat je Rechner zwei eigene
  Leitungen und lässt einen Rechner nach fünf Seiten in Folge ohne Antwort für
  den Rest des Laufs in Ruhe.
* **Nichts begrenzte den ganzen Lauf.** Jetzt gilt eine Frist (`--frist 240`
  auf GitHub): Danach wird nichts mehr abgerufen, und was fehlt, ergänzt der
  letzte gute Stand jeder Quelle.

Die Abnahmeprüfung zu Weihnachten fand vier weitere Lücken:

* **Eine Bitte um Ruhe, die nichts ändert.** Blieb es bei 429, klopfte der Lauf
  an jeder weiteren Seite noch fünfmal an, bei 2.000 Seiten zehntausendmal.
  Jetzt ist nach fünf Seiten in Folge Schluss für heute, und ebenso, wenn ein
  Rechner mehr als zwei Minuten Pause verlangt. Nennt er statt einer Dauer einen
  Zeitpunkt, versteht der Lauf auch das.
* **Weiterleitungen gingen überallhin**, ohne Abstand und an der robots.txt
  vorbei, und was am Ziel stand, galt als Seite der Quelle. Jetzt folgt der
  Lauf ihnen selbst, Schritt für Schritt, mit denselben Regeln und nur innerhalb
  desselben Auftritts. Führt eine Adresse für immer auf die Startseite, gibt es
  das Festival dort nicht mehr; führt sie zu einer anderen Seite, die die Quelle
  selbst nennt, steht es nicht doppelt da.
* **Eine tröpfelnde Antwort hielt den Lauf fest.** Die Wartezeit gilt je Stück;
  ein Byte alle paar Sekunden reichte, bis GitHub den Lauf nach sechs Stunden
  abbrach. Jetzt muss eine Seite nach zwei Minuten da sein und darf nicht größer
  sein als 20 MB.
* **Eine Wartungsseite blieb wochenlang im Speicher.** Kommt sie mit „200 OK"
  und führt die Sitemap das Festival weiter als unverändert, wurde sie nicht
  neu geholt. Seiten, die nichts hergaben, gelten nun nie als unverändert.

Und eine halbe Seite galt als ganze. Am 1. Dezember 2026 nannten die
Jahresseiten von festival-alarm im Lauf 798 statt rund 1.400 Festivals, am
Morgen des 14. Dezember die für 2027 kein einziges. Beide Male stand kein
Fehler im Bericht, nur der Einbruch der Funde. Vom eigenen Rechner aus kam
dieselbe Seite am selben Abend ganz, mit 467 Festivals. festival-alarm läuft
auf eZ Publish, einem PHP-System; bricht es mitten in einer Seite ab, kann die
Antwort trotzdem „200 OK" lauten. Seither kann eine Quelle dem Abrufer sagen,
woran eine ganze Seite zu erkennen ist (`pruefen`). Bei jeder Festivalseite ist
das ein `</html>` am Ende — alle 22.000 Seiten, die im Dezember 2026 im Speicher
lagen, haben es — und bei den Jahresseiten von festival-alarm, für dieses und das
nächste Jahr, dazu mindestens ein Festival. Eine halbe Seite fragt der Abrufer noch zweimal, speichert sie nicht
und vermerkt sie als „unvollständig". Fehlt eine dieser beiden Jahresseiten,
auch mit 404, steht das als „Liste nicht ladbar" im Bericht. Was dann fehlt,
kommt aus dem letzten guten Stand der Quelle; sind das mehr als 15 Prozent
ihrer Datensätze, meldet der Lauf es.

Dazu die **robots.txt**, entschieden im Dezember 2026: Sie wird in jedem Lauf
neu gelesen und gilt, auch wenn es eine Quelle kostet. Was sie verbietet, wird
nicht gefragt und kommt auch nicht aus dem Stand früherer Läufe zurück. Ist
sie wegen eines Server- oder Leitungsfehlers nicht zu bekommen, wird nach RFC
9309 gar nichts gefragt; gibt es keine, ist alles erlaubt. Gelesen wird sie
mit einem eigenen Leser (`netz/robots.py`): Pythons `urllib.robotparser` kennt
weder `*` noch `$` und nimmt die erste passende Regel statt der längsten. Stand
Dezember 2026 verbietet keine der Quellen eine Seite, die der Lauf liest.
Nicht gefragt wird sie für die Datendateien von GeoNames und Natural Earth und
für Nominatim. Deren robots.txt hält Suchmaschinen fern; wie die Dienste
genutzt werden dürfen, regeln ihre Nutzungsbedingungen, und an die hält sich
der Lauf. Die Browserkennung bleibt: Ohne sie antworten mehrere Quellen mit
403, und entschieden ist, so viele Quellen wie möglich zu erreichen.

#### Seit Dezember 2026: Was gleich blieb, wird nicht neu geholt

Ein frischer Lauf fragte jede Seite neu, auch wenn sich an ihr seit einer
Woche nichts geändert hatte. Jetzt bleibt liegen, was nachweislich gleich
blieb — auf zwei Wegen:

* **Der Stand der Quelle.** Eine Sitemap nennt zu jeder Seite ein `lastmod`.
  Im Vergleich Oktober–Dezember 2026 hatten bei festivalhopper 2.179 von 2.437
  Einträgen noch dasselbe, bei wannafest 2.708 von 2.893. Von 24 Stichproben
  mit gleichem `lastmod` lasen sich 22 gleich; bei den beiden anderen hatte
  sich nur das Preisfeld bzw. der Seitentitel geändert. festivalhopper,
  wannafest und festivalabroad reichen ihr `lastmod` an den Abrufer
  weiter, festivalfinder.eu den Eintrag seiner Trefferliste mit Name, Ort und
  nächstem Termin — eine Sitemap der Festivals hat es nicht. Gleicht der
  Stand dem beim letzten Abruf, kommt die Seite ohne Anfrage aus dem
  Speicher. Nicht dabei sind festivalsunited (im Oktober 552 von 31.125 Einträgen
  mit `lastmod`) und festivism (alle mit demselben Tag).
* **Die bedingte Anfrage.** festivalabroad schickt ein `ETag` oder
  `Last-Modified` mit und antwortete in einer Stichprobe auf `If-None-Match`
  bzw. `If-Modified-Since` mit „304 unverändert", ohne die Seite noch einmal
  zu schicken.

Ein `lastmod` übersieht, was eine Quelle am ganzen Auftritt ändert: wannafest
stellte bis Dezember 2026 seine Seitentitel um, und auf sechs geprüften Seiten
blieb das `lastmod` dabei, wie es war. Deshalb wird jede Seite nach vier bis
sechs Wochen doch neu gefragt, je Adresse fest verteilt, damit nicht alles in
derselben Woche abläuft. Was die robots.txt heute verbietet, kommt auch nicht
aus dem Speicher.

Stand und Merkmale stehen im Vermerk neben der Seite (`<sha1>.zettel.json`).
Jede Bestätigung fasst ihn an; daran sieht das Aufräumen, dass eine Seite, die
vor Wochen kam, noch in Gebrauch ist. Der Laufbericht zählt je Rechner, was
liegen blieb (`bestaetigt_je_haus`) und was der Server als unverändert meldete
(`unveraendert_je_haus`). Wirken kann das erst ab dem zweiten frischen Lauf:
Der erste schreibt die Vermerke.

Geplant war auch, den Lauf in einen Auftrag je Quelle aufzuteilen. Das
unterbleibt: Seit es die Frist und den letzten guten Stand je Quelle gibt,
endet ein Lauf rechtzeitig, und eine Quelle, die ausfällt, nimmt die anderen
nicht mit. Schneller würde er nur, wenn mehrere Server dieselbe Quelle
zugleich fragten — genau das Drängeln, das der Abstand verhindern soll.

## Vom Fund zum Festival

Jede Quelle liefert denselben Datensatz — Name, Zeitraum, Ort, Land,
Postleitzahl, Spielstätte, Preis, Genre, Besucherzahl, Kapazität, Webseite,
Absagestatus, Lineup. Danach wird zusammengeführt.

**Namen** laufen durch einen gemeinsamen Schlüssel: Kleinschreibung, Akzente
aufgelöst, `&`/`and` vereinheitlicht, führendes „The", Satzzeichen und
Jahreszahlen weg. Beim Festivalnamen fallen zusätzlich „Festival", „Fest" und
„Open Air" — auch angehängt: festivalticker führt das Reload Festival als
„Reloadfestival". Der Rumpf muss vier Zeichen behalten, sonst würde aus „Festa"
ein leerer Schlüssel.

**Bandnamen** gruppiert derselbe Schlüssel; je Gruppe gewinnt die häufigste
Schreibweise. Ein Großbuchstabe am Anfang hat Vorrang, sonst gewänne bei
Akronymen `b.o.s.c.h.` gegen `B.O.S.C.H.`. Bei 1.095 Bands kommen zwei
Schreibweisen gleich oft vor, „NAFT" und „Naft" je elfmal. Dann entscheidet
eine feste Reihenfolge und nicht, welche Seite zuerst zurückkam: Sonst hieße
die Band von Woche zu Woche anders.

Nicht alles, was im Lineup steht, ist eine Band. Gerät der Zeitplan hinein,
heißt es dort „Freitag 23.", „11.7.: 15 bis 22 Uhr", „Secret Act" oder „Open
Stage"; das fällt weg. Bei „19 Uhr Friffer Galore" und „Kinderband uvm" geht
nur der Zusatz, die Band bleibt. Englische Wochentage bleiben auch: Wednesday
und Thursday sind Bands. Und das weiche Trennzeichen, eine unsichtbare Marke
für den Zeilenumbruch, verschwindet ersatzlos. Mit ihm im Namen stand das
Bundesjugendorchester zwar im Lineup, aber keine Suche fand es. Dasselbe gilt
für das „¡" mitten im Wort, als das es bei festivalticker ankommt („Bern¡stein").

**Kürzel** stehen in [data/band_aliase.json](data/band_aliase.json) (TBS → The
Butcher Sisters, ADTR → A Day to Remember …) und wirken an zwei Stellen: Beim
Einlesen bekommt das Kürzel denselben Schlüssel wie der ausgeschriebene Name;
im Suchfeld der Seite findet es zusätzlich seine Band. Ein Kürzel kann aber
selbst ein Bandname sein. Entscheidend ist deshalb, ob beide Schreibweisen je
**auf demselben Festival** stehen: „TBS" und „The Butcher Sisters" teilen sich
drei Plakate — dieselbe Band. „LP" und Linkin Park teilen sich kein einziges —
das ist die Sängerin LP, ihre acht Einträge bleiben unangetastet. Geprüft wird
je Festival, nicht je Quellseite: Die Schreibweisen stehen oft auf den Seiten
verschiedener Quellen und treffen sich erst beim Zusammenführen.

**Zweitnamen.** Was kein Buchstabenvergleich findet, steht in
[data/festival_aliase.json](data/festival_aliase.json): „Carnival of Cultures"
ist der Berliner „Karneval der Kulturen", das „Danube Island Festival" das
Donauinselfest, „Spoorpark Live" heißt ab 2027 „Live At Spoorpark", und „Die
Schagernacht München" ist ein Tippfehler in genau dem Wort, das den Namen
ausmacht. Die Liste lässt sich ohne Codeänderung erweitern; der Name wird schon
beim Einlesen ersetzt, sodass alle Stufen und die Anzeige dieselbe Schreibweise
sehen. Auch der gespeicherte Stand einer Quelle und der alte Bestand gehen
hindurch, ein neuer Zweitname wirkt also sofort überall. Verglichen wird der
ganze Name samt Artikel: Bis
Weihnachten 2026 fiel der weg, und „The Fest", ein Punkfestival in Florida, stand
als „DAS FEST Karlsruhe" auf der Seite.

**Neun Stufen** führen die Einträge zusammen. Sie verlangen verschiedene
Quellen — dieselbe Quelle führt kein Festival zweimal, wohl aber zwei
gleichnamige an verschiedenen Orten. Ausgenommen sind nur Stufe 6, denn eine
Seite ohne Termin ist eine Übersicht und kein zweites Fest, und die Stufen 7
und 9, die dafür enger gefasst sind:

| Stufe | Kriterium | Fängt ab |
|---|---|---|
| 1 | Name + Jahr + Stadt exakt — außer es sind zwei Ausgaben eines Jahres, oder die Länder unterscheiden sich bei weit entferntem oder fehlendem Termin | den Normalfall; getrennt bleiben Bo-Mit-Rock im März und im September, „Bergenfest" (NO) und „Bergen Live" (NL) |
| 2 | eindeutige Quellenpaare zu Name + Jahr, Termine höchstens 14 Tage auseinander, kein anderes Land — außer bei derselben offiziellen Adresse | abweichende Ortsschreibweisen („Stemwede" / „Wehdem", „Kattowitz" / „Katowice") |
| 3 | gleicher Starttermin, dazu derselbe Name **oder** gleicher Ort und gemeinsamer Namensteil | „Kosmos Festival" gegen „Kosmos Festival Chemnitz" |
| 4 | überlappender Zeitraum + Ort **oder Spielstätte**, Name steckt im anderen, kein Beiprogramm („Road to", „Warm-up", „Afterparty"); bei gleichem Namen genügt derselbe Ort laut Karte | um einen Tag versetzte Termine (Neuborn Open Air), Gemeinde gegen Spielstätte (Thallichtenberg / Burg Lichtenberg), die I-Days in „Mailand" und in „Milan" |
| 5 | ähnliche Schreibweise (82 %), gleicher Ort, überlappender Zeitraum | „SonneMondSterne", „Elbriot", „Szigit" |
| 6 | eine Quelle ohne Termin, gleicher oder verwandter Name, gleicher Ort **oder dieselbe offizielle Adresse** — und die Ausgabe steht noch bevor | Ankündigungen und Übersichtsseiten ohne bestätigtes Datum |
| 7 | derselbe Namenskern, gleicher Ort, überlappender Termin — auch aus einer Quelle | „Glücksgefühle" und „Gluecksgefuehle" in Hockenheim; „Time Warp Festival" und „Time Warp Germany" in Mannheim |
| 8 | gleiche Koordinate, gleicher Tag, verwandter Name | „Hard Summer" und „HARD Summer Music Festival"; „BitterSweet" in Poznań und in Posen |
| 9 | dieselbe offizielle Adresse, gleicher erster Tag, verwandter Name, höchstens 15 km auseinander — auch aus einer Quelle | „Sea You" am Tunisee und „See You" in Freiburg; „Deichbrand Festival" in Nordholz und „Deichbrand Rockfestival am Meer" in Cuxhaven |

Die Stadt gehört ab Stufe 1 zum Schlüssel, sonst verschmölze das *Irish Spring
Festival* seine 30 Auftrittsorte zu einem Eintrag. Stufe 2 verzichtet auf den
Ortsvergleich — sie lebt davon, dass die Quellen den Ort verschieden genau
angeben — und prüft dafür den Termin: Ohne diese Frist verband sie das *Campus
Festival* in Dresden mit dem in Debrecen und das *Sommer im Park* in Vellmar
mit dem in Gera; eines der beiden verschwand jeweils aus der Liste. Seit
Weihnachten 2026 fragt sie auch nach dem Land: *Country To Country* läuft in
Rotterdam und einen Tag später in Berlin. An den Daten vom Oktober trennte das
elf Paare, jedes zu Recht — so hing das *Fest Jazz* aus der Bretagne am *Montreux
Jazz Festival*. Irrt sich eine Quelle beim Land, steht ein Fest dafür einmal zu
oft da; das ist das kleinere Übel. Schwerer als das Land wiegt nur dieselbe
offizielle Adresse: Das Kreuzfahrtfestival *70000 Tons Of Metal* legt in Florida
ab und auf den Bahamas an.

Der Starttermin schützt Stufe 3: „Winter Wutzrock" im Februar und „Wutzrock" im
August teilen Stadt und Namen, sind aber zwei Feste. Heißen zwei Einträge gleich
und beginnen am selben Tag, fragt sie weder nach Ort noch nach Land. In den
Daten vom Oktober betraf das zwei Paare aus zwei Ländern: Beim *Third Eye
Festival* in Berlin nennt eine Quelle die Niederlande, das *Yard Festival* in
Portugal und das in Stockholm sind dagegen wirklich zwei.

In Stufe 4 genügt ein Überlapp, dafür muss ein
Name vollständig im anderen stecken — ein gemeinsames Wort allein reicht nicht,
sonst träfen sich „METAStadt Open Air Wien" und „Afrika Tage Wien" über die
Stadt im Namen.

**Ohne Termin heißt: die nächste Ausgabe.** Eine Seite ohne Termin kündigt an,
was kommt, nicht, was war. Nennt sie ein Jahr, gehört sie in Stufe 6 zur
Ausgabe dieses Jahres und zu keiner anderen. Nennt sie keines, gehört sie zur
frühesten, die noch nicht vorbei ist. Steht die noch nicht im Bestand, bleibt
der Eintrag für sich: „Termin offen". Bis Weihnachten 2026 gewann der früheste
Termin überhaupt, und 1.358 solcher Seiten gingen in einem Fest auf, das vorbei
war. Von den Festen, die festivalsunited für 2027 schon ohne Tag ankündigt,
zeigte die Seite 32; jetzt sind es rund 490.

Erkannt wird die Ausgabe am verwandten Namen im selben Ort, sonst an derselben
offiziellen Adresse. festivism nennt aber nie eine Adresse und nur bei jedem
zweiten Eintrag eine Stadt. Dort zählt allein der Name, und nur, wenn er im
ganzen Land auf eine einzige Stadt zeigt. Zwei Schreibweisen gelten dabei als
eine Stadt: „Antwerp" und „Antwerpen", laut Karte auch „Lüttich" und „Liège".
Ein Ort, der zu keiner Ausgabe passt, zählt wie keiner: festivism nennt oft den
Bezirk oder den Bundesstaat, „Queensland" etwa für Woodford. Eine andere eigene
Adresse spricht dagegen, wenn im Land mehrere Feste so heißen: „Krach am Bach"
gibt es in Prölsdorf, in Schmiedeberg und in Beelen. Kündigen mehrere Seiten
dasselbe Fest ohne Termin an, werden sie nach denselben Regeln eins.

Was so für sich bleibt, ist oft karg. Stadt, Land, Postleitzahl, Spielstätte,
offizielle Adresse und Genre bekommt es deshalb von der jüngsten vergangenen
Ausgabe desselben Festes, soweit sie fehlen. Termin, Lineup, Preis und
Besucherzahl nie: Sonst fände eine Suche nach vorn, was vorbei ist. Eine Stadt
haben damit rund 2.670 statt 1.660 der Einträge ohne Termin, eine Adresse 860
statt 37.

Stufe 7 lässt auch zwei Einträge derselben Quelle zusammen und sichert sich
dafür am **Namenskern**.

**Der Namenskern** ist der Name ohne das, was zwei Quellen verschieden
handhaben: die Ausgabenummer („37. Fränkische Musiktage"), den Ort im Namen
(„Fränkische Musiktage Alzenau"), das Land („Time Warp Germany") und den
Unterschied zwischen „ü" und „ue" („Glücksgefühle" gegen „Gluecksgefuehle").
Alle vier standen doppelt in den Daten.

Er verzeiht aber nichts darüber hinaus. Ein zusätzliches Wort mit eigener
Bedeutung bleibt ein Unterschied: „Innings Festival" und „Extra Innings
Festival" laufen am selben Wochenende in Tempe und sind zwei Veranstaltungen. Eine
Ziffer ebenfalls: „ИОНОСФЕРА №15" und „№24" sind zwei Abende einer Reihe und zu
90 % dieselbe Zeichenkette — nennen beide Namen Zahlen und sind es andere,
gehören sie auseinander. Und der Ort fällt nur weg, wenn er auch der Ort des
Festivals ist, sonst verlöre „Rock am Ring" seinen Ring.

**Stufe 9 fragt die offizielle Adresse.** Was bis dahin doppelt blieb, führt
meist eine einzige Quelle unter zwei Namen, die keine andere Regel für gleich
hält. Dieselbe eigene Adresse und derselbe erste Tag bürgen dafür, dass es ein
Fest ist. Der Name muss trotzdem verwandt sein, und zwar in ganzen Wörtern: „La
Route du Rock Winter" ist eine andere Ausgabe als „La Route du Rock", und
„Homeground at De HangOut" findet nur dort statt. Und die Orte dürfen höchstens
15 km auseinanderliegen: Desertfest, Summer Sonic und das Fantasy Filmfest
laufen unter einer Adresse am selben Wochenende in mehreren Städten. Eine eigene
Adresse ist nur, was nicht vielen gehört — Facebook, Instagram, linktr.ee und
die Ticketshops zählen in keiner Stufe als gemeinsame Adresse.

Zwei Ausgaben desselben Festivals im selben Jahr (Heartbeatz im Juni und im
September) trennt weiterhin der Termin. Ein Fest über Silvester gehört dagegen
zu beiden Jahren und steht trotzdem nur einmal da.

**Wo der genaue Schlüssel zu viel verbindet.** Stufe 1 fragte bis Oktober 2026
nur nach Name, Jahr und Stadt. Das verband dreierlei, was nicht zusammengehört:

* **Zwei Ausgaben eines Jahres.** festivalsunited führt das Bassmania Festival
  in Münster fünfmal, festivalticker Bo-Mit-Rock im März und im September — je
  mit eigener Seite. Daraus wurde ein Eintrag mit dem frühesten Termin und der
  Adresse der zuletzt gelesenen Seite. Jetzt gilt: Nennt **eine Quelle selbst**
  zwei getrennte Termine, sind es zwei Ausgaben, auch an zwei Wochenenden
  hintereinander wie beim Mittelalterfest in Bückeburg. Tage, die aneinander
  anschließen, sind eine: Das Irish Heartbeat Festival in Eisleben hat je Abend
  eine eigene Seite. Zwei sind es auch, wenn **zwei Quellen gemeinsam** einen
  anderen Termin nennen als die übrigen: London Calling in Amsterdam gibt es im
  Mai und im Oktober, und jede Quelle führt nur eines davon. Nennt dagegen eine
  einzelne Quelle einen abweichenden Termin, irrt sie meist — festival-alarm
  datierte Elbjazz auf den Juni —, und es bleibt bei einem.
* **Zwei Länder.** „Bergenfest" in Norwegen und „Bergen Live" in den
  Niederlanden haben denselben Schlüssel. Und festivism führt „Edgefest" für
  Kanada, Neuseeland und die USA ohne Ort und Termin; aus allen dreien wurde
  einer, und „Africa Festival" in Würzburg verlinkte auf „Africa Live" im
  Senegal. Ein anderes Land trennt jetzt, wenn die Termine weit
  auseinanderliegen oder beide fehlen. Bei nahem Termin irrt eher eine Quelle
  beim Land: wannafest führt manches Hamburger Fest unter den Niederlanden.
* **Ein Beiprogramm** (Stufe 4). Die „Road To Bay Fest"-Reihe läuft vom 10.
  Juli bis zum 12. August und endet am ersten Tag des „Bay Fest"; ein Name
  steckt im anderen, die Zeiträume überlappen. Ein Name, der nur um „Road to",
  „Warm-up", „Pre-Party" oder „Afterparty" länger ist, gilt jetzt nicht mehr
  als derselbe. Ein späterer Beginn allein trennt dagegen nicht: Die
  Konzertreihe ICÓNICA in Sevilla beginnt bei drei Quellen am 29. Mai, am 1.
  und am 17. Juni und ist trotzdem eine.

Jedes der getrennten Feste führt auf seine eigene Seite. Weil sich die Einträge
Name, Jahr und Ort teilen, bekommen sie für Preisgeschichte und Neuzugänge einen
Zusatz zur Kennung — das Land oder den Termin. Der früheste behält die
bisherige.

Beim Verbinden füllt jede Quelle die Lücken der anderen, Genres werden
gesammelt statt ersetzt, und eine Absage aus einer Quelle genügt. Besucherzahl
und Kapazität bleiben auseinander: Ins Ulmer Zelt passen 1.000 Menschen, und
über den Sommer kommen 80.000. festivalsunited, festivalplaner und
festivalabroad nennen den Platz, die übrigen die Besucher. Die Besucherzahl geht
vor; die Kapazität steht nur da, wenn niemand Besucher nennt.

**Über den Zeitraum stimmen die Quellen ab.** Die eine zählt den Anreisetag mit,
die andere nennt nur den Haupttag, die dritte rechnet bis zum Morgen danach.
Früher spannte der Zeitraum vom frühesten Beginn bis zum spätesten Ende, und
damit gewann immer, wer sich nach außen irrte. Jetzt gilt für Beginn und Ende je
der Tag, den die meisten nennen, bei Gleichstand der Rang der Quelle.

* **Wer kein Ende nennt, stimmt darüber nicht mit ab.** „Ende unbekannt" ist
  etwas anderes als ein eintägiges Fest. Erst wenn niemand eines kennt, zählt
  der eine Tag.
* **wannafest zählt nur, wenn sonst niemand einen Termin nennt.** Es führt die
  Tage eines Festes einzeln und nicht immer alle. Bei 88 Festen, für die sich
  zwei andere Quellen einig sind, stimmte dort der Beginn 70-mal und das Ende
  79-mal; solange der Leser nur den gezeigten Tag nahm, 34- und 30-mal.
* **Ein vertipptes Ende fällt auf.** Dauert ein Fest über 31 Tage und nennen zwei
  Quellen oder eine andere Ausgabe höchstens 14, gilt die kürzere Dauer. „Rock im
  Feld" stand mit „20.08. bis 22.12." sonst in jeder Suche des Herbstes.

An den Funden vom Dezember 2026 änderte das den Zeitraum von rund 110
Festivals.

**Die offizielle Adresse** kommt von der Quelle, die im Rang vorn steht. Nennt sie
ein früheres Jahr als das des Festivals („wurzelfestival2022.reservix.de"), gilt
die einer anderen Quelle oder die einer anderen Ausgabe desselben Fests, sofern
eine bessere darunter ist. Aus jeder Adresse fallen Kennungen, an denen
Werbenetze einen Klick wiedererkennen (`fbclid`, `gclid`, `utm_…`), und von einer
Umleitung bleibt nur das Ziel: Der Link der *Griztronics* führte über ein
Partnernetz zu Ticketmaster, obwohl die Seite ohne Werbung läuft. Welche
Kennungen und welche Umleitungen, steht in `festivalfinder/kern/fund.py`.

**Was kein Land ist, fliegt raus** — „Bayern" und „Region Hannover" stehen
manchmal im Länderfeld. Die Prüfung fragt nicht mehr nach dem Erdteil, sondern
ob hinter der Angabe ein Staat steht: `data/laender.json` führt alle 252 mit
ISO-Kürzel, dazu kommen die deutschen Namen aus `festivalfinder/kern/orte.py`.
Eine unbekannte längere Angabe kostet nur das Länderfeld, nicht das Festival:
Ort und Koordinate bleiben.

### Finden alte und neue Quellen zusammen?

Vier neue Verzeichnisse in einen gewachsenen Bestand zu kippen, ist die Probe
aufs Exempel für die Stufen. Nachgezählt:

| | |
|---|---:|
| Festivals aus **alter und neuer** Quelle | 1.340 |
| nur aus neuen Quellen | 7.359 |
| nur aus alten Quellen | 4.736 |
| verdächtige Paare, die noch getrennt stehen | 13 |

Die häufigsten Begegnungen waren festivalsunited + festivalabroad (470) und
zwei Paare mit Quellen, die im Dezember 2026 herausfielen — die neuen Quellen
bestätigen also massenhaft Bestehendes, statt danebenzustehen.

**Die 13 Übriggebliebenen waren ein Fund.** Von 54 Paaren mit gleichem Namen
und deckungsgleichem Ort liegen 45 über neunzig Tage auseinander: verschiedene
Jahrgänge und echte Zweitausgaben, die getrennt bleiben müssen. Neun liegen
unter 25 Tagen und meinen dasselbe Fest — „Weeze" gegen „Airport Weeze",
„Brügge" gegen „Zeebrugge", „Athen" gegen „Athens", „Hockenheim" gegen
„Hockenheimring".

Der Grund: Stufe 2 verlangte, dass **jeder** Kandidat aus genau einer Quelle
stammt. Ausgerechnet dort, wo der Beweis am stärksten ist — fünf Quellen sagen
„Weeze", eine sagt „Airport Weeze" —, griff sie nicht. Jetzt zählt stattdessen,
dass keine Quelle zwei der Kandidaten führt.

Gegengeprüft an denselben 23.458 Funden, einmal mit der alten und einmal mit
der neuen Regel: **36 Festivals gehen zusammen**, darunter „Rock in Rio Lisboa"
mit „Rock In Rio Lisbon" und „Les Eurockéennes" mit „Les Eurockéennes de
Belfort". „Krach am Bach" bleibt vierfach, weil festivalticker drei der vier
Orte selbst führt — die Regel schützt genau diesen Fall.

Drei Paare blieben damals getrennt, jedes aus einem Grund, der die Regel nicht
aufweicht: Eine weitere Lockerung träfe auch die 45 Paare, die zwei Jahrgänge
oder zwei Ausgaben desselben Jahres sind — und die gehören auseinander. Seit
Weihnachten 2026 stehen auch diese drei nicht mehr doppelt da: Release Athens
erkennt Stufe 4 am gleichen Namen und an der Karte, „Nig Rock Festival" ist als
Zweitname von „Nigrock" eingetragen, und das Land Beyond Festival führt nur noch
eine Quelle.

An den 19.518 Funden vom Dezember 2026 noch einmal nachgezählt, vor und nach dem
Umbau: 71 Feste, die doppelt dastanden, sind jetzt eines, jedes einzeln
angesehen, und drei teilten sich zu Recht in zwei Ausgaben. Getrennt bleibt, was
nur ähnlich klingt.
Zwei echte Festivals zu einem zu machen, wiegt schwerer als eine übrige
Doppelung.

### Vergangenes bleibt 500 Tage

Bis Dezember 2026 schnitt der Lauf am Jahreswechsel: Er behielt nur Ausgaben
des laufenden Jahres, und am ersten Montag im Januar fiel der ganze
Vorjahrgang heraus. Seither bleibt eine Ausgabe nach ihrem letzten Tag 500
Tage im Bestand (`AUFBEWAHREN_TAGE` in `festivalfinder/bund/lauf.py`), auch
wenn keine Quelle sie mehr führt. Die Quellen räumen ein Fest ab, sobald es
vorbei ist, jede zu ihrer Zeit; dann übernimmt der Lauf den Eintrag aus dem
Bestand der Vorwoche. Gefragt werden die Quellen weiter nur nach dem laufenden
Jahrgang, die 500 Tage kosten also keinen einzigen Abruf. Am Bestand vom
Oktober durchgespielt, blieben am 4. Januar 2027 rund 5.700 vergangene
Ausgaben, die sonst herausgefallen wären.

Am ersten Montag im Januar nennen festival-alarm, festivalhopper und
festivalsunited deshalb viel weniger Festivals, festival-alarm rund 100 statt
1.000. Eine Störung ist das nicht: Was zu einem Jahrgang gehört, nach dem der
Lauf nicht mehr fragt, zählt weder als ausgefallen noch als übernommen, und die
Einbruchsmeldung vergleicht nur den neuen Jahrgang mit dem neuen. Ohne diese
Regel hätten alle drei von Januar bis in den Herbst als gestört im Issue
gestanden, und eine echte Störung wäre dahinter nicht zu sehen gewesen.

* **Nichts doppelt.** Steht dieselbe Ausgabe noch da, gilt der neue Eintrag —
  auch unter anderem Namen: Räumt die Quelle ab, die bisher den Namen gab,
  gibt ihn jetzt eine andere. Verlangt werden derselbe Termin auf zwei Wochen
  genau und dieselbe Quellseite, oder derselbe Ort und ein gleicher oder
  verwandter Name. Zwei Stadtfeste am selben Wochenende sind zwei Feste. Das
  Land darf abweichen, wenn Name, Ort und Tag gleich sind: Es wird mitunter
  berichtigt oder nachgetragen.
* **Kein Fest geht verloren.** Beschreibt eine Quellseite inzwischen die nächste
  Ausgabe, bleibt die vergangene trotzdem stehen. Und der Ort zählt auch bei
  gleichem Namen: Vorher blieb von den vierundzwanzig Stationen des Irish Folk
  Festivals eine übrig, und DAS FEST Karlsruhe verschwand hinter dem Unifest
  Karlsruhe. Nur ein verlegtes Fest geht: Nennt seine Seite in den zwei Wochen
  nach dem alten Termin einen anderen Tag im selben Jahr, hat es an dem alten
  nie stattgefunden. Und nennt eine Seite nachträglich einen zweiten Tag, der
  auch schon vorbei ist und den der Bestand nie kannte, war das ein überstimmter
  Termin und kein zweites Fest.
* **Und keine Angabe.** Im Januar führt von drei Verzeichnissen oft nur noch
  eines das alte Jahr. Das Fest steht dann noch da, aber Lineup und Preis
  kannte ein anderes. Nachgerechnet für den 4. Januar 2027 hätten 5.917
  vergangene Ausgaben 29.000 ihrer 52.000 Auftritte verloren. Was dem neuen
  Eintrag fehlt, bekommt er deshalb aus dem alten zurück, mit dem Verweis auf
  die Quelle. Kürzen dieselben Quellen ihr Lineup, haben sie es berichtigt, und
  das kürzere gilt.
* **Und keine Mehrheit.** Name, Termin und Ort einer vergangenen Ausgabe haben
  mehrere Quellen zusammen bestimmt. Räumt eine davon ab, bleibt es dabei: Sonst
  hätte im Januar die zuvor überstimmte Quelle 54 Feste nachträglich verlegt
  und 110 in eine andere Stadt gesetzt.
* **Nach den Regeln von heute.** Neue Zweitnamen gelten auch für alte Einträge,
  und was keine Band ist, fällt auch dort aus dem Lineup. Jede Band heißt dort
  so wie in den heutigen Funden, sonst stünde sie zweimal in der Bandsuche.
* **Nichts von ruhenden Quellen.** War an einem Eintrag eine Quelle beteiligt,
  die ruht oder entfernt ist, bleibt er nicht. Welche Angaben von ihr stammen,
  weiß der Bestand nicht mehr, und ruht eine Quelle, sollen ihre Daten gehen,
  auch die alten.
* **Nur Vergangenes.** Kommende Festivals trägt allein der Stand je Quelle,
  acht Wochen lang.

Auf der Seite erscheint eine vergangene Ausgabe nur, wenn der Zeitraum so weit
zurückreicht. Eine Suche nach vorn merkt von ihr nichts, auch an keiner Zahl:

* Wie viele Festivals eine Band oder ein Genre hat, zählt die Seite im
  gewählten Zeitraum. Über alle gezählt stand bei Powerwolf „7 Festivals",
  obwohl keines mehr bevorstand, und die Bandliste ordnete danach.
* „Noch 120 von 5.592 Festivals" zählt nur, was nicht schon vor dem Zeitraum
  vorbei war. Hilfetexte wie „Festivals ohne Preisangabe: 2.263" zählen im
  gewählten Zeitraum, die Fußzeile zählt, was bevorsteht oder keinen Termin hat.
* Eine gemerkte Suche, die in die Zukunft reicht, beginnt beim Öffnen heute.
  Als Neuigkeit meldet sie nie ein Fest, das vorbei ist — auch nicht, wenn eine
  Quelle nach dem Fest das ganze Lineup nachträgt. Liegt ihr ganzer Zeitraum
  zurück, war das Absicht und bleibt so.
* Der Kalender reicht so weit zurück wie das früheste Festivalende, nicht wie
  der früheste Beginn: Ein Eintrag, der laut Quelle vom Oktober 2022 bis
  August 2026 dauert, zog ihn sonst um vier Jahre zurück.

Der Preis dafür: `data.js` wird im Januar nicht mehr kleiner, sondern trägt
die vergangenen Ausgaben weiter mit.

## Genres

Die Quellen schreiben das Genre als Freitext — 1.544 verschiedene Angaben von
„Rock" bis „Psychedelic Minimal Techno". Danach sucht niemand, deshalb bildet
[kern/genres.py](festivalfinder/kern/genres.py) sie auf 17 Oberbegriffe ab, zweistufig: Erst die
Fälle, in denen ein Stichwort in die Irre führt („Hardcore Techno" ist kein
Punk, „Classic Rock" keine Klassik), dann die Stichwörter. Mehrere Treffer sind
Absicht: „Ska Punk" gehört zu Punk und zu Reggae/Ska. Bleibt nichts übrig, gilt
„Genreübergreifend" — sobald aber eine Richtung erkennbar ist, fällt die
Sammelkategorie weg.

**„Hardcore" ist zweideutig, und zwar nicht am Wort erkennbar.** In der
Bandmusik heißt es Hardcore Punk, in der Tanzmusik Gabber; die Quellen
schreiben beides gleich. Ein Stichwort reicht dafür nicht — es entscheidet
der Rest der Angabe. Nennt jemand ausdrücklich Punk, Oi! oder Metalcore, gilt
der Punk. Steht daneben harte Tanzmusik (Hardstyle, Frenchcore, Uptempo), oder
ist außer Elektronischem nichts genannt, gilt das Tempo. Ohne diese
Unterscheidung standen **60 reine Elektro-Festivals** unter „Punk & Hardcore",
darunter Defqon.1, Thunderdome, Tomorrowland Brasil und Masters of Hardcore:
Wer nach Punk suchte, bekam sie mitgeliefert.

Ein einzelnes elektronisches Wort kippt dabei nichts: Das StuStaCulum nennt
achtzehn Stile, siebzehn davon mit Band und eines „Deep House" — dort bleibt
der Hardcore der Punk.

**„Warehouse" ist kein House.** festivalabroad hängt an jedes Fest auch einen
Veranstaltungsstil, oft „Underground/Warehouse". Bis Dezember 2026 las das
Stichwort „house" darin Tanzmusik: Rund 140 kommende Rock-, Punk- und Folkfeste
standen unter „Elektro, Techno & Dance", darunter das Rockharz und das Rebellion
Festival.

## Koordinaten und Preise

Das Ortsverzeichnis ist zweimal fein aufgelöst, weil die beiden Zwecke
verschiedene Rücksichten kennen: Im Browser stehen DE/AT/CH vollständig, denn
dort zählt jedes Kilobyte. Beim Bauen kommen die Niederlande hinzu — wannafest
liefert über tausend niederländische Festivals, viele in Dörfern unter tausend
Einwohnern. Für Großbritannien lohnt es nicht: 3,6 MB Ortsdaten lösen 22
offene Fälle.

Verortet wird in vier Rängen:

1. **Postleitzahl** — trifft den Zustellbereich und ist damit am genauesten.
2. **Ortsname im Geo-Cache**, sofern Nominatim ihn schon einmal beantwortet
   hat — und sofern die Adresse des Treffers nicht ein anderes Land nennt als
   gesucht.
3. **Ortsname im Ortsverzeichnis** (`data/verortung.json`, die Welt ab 1.000
   Einwohnern) — für alles, was der Cache noch nicht kennt.
4. **Punkt aus dem Datenblatt** der Quellseite, aber nur, wenn er im Rahmen
   seines Landes liegt (Landesgrenzen aus dem Ortsverzeichnis, ein Grad
   Toleranz) und nicht als Platzhalter auffällt — erkennbar daran, dass
   dieselbe Koordinate für drei oder mehr verschiedene Orte herhalten muss. Bei
   37 Einträgen sitzt er im falschen Land: Lugano in Buenos Aires, Basel in
   Berlin, Andorra in Mexiko.

**Zwei von drei Angaben schlagen eine.** Die Postleitzahl ist mitunter die des
Veranstalterbüros: Mallorca Live stand auf Ibiza. Und viele Ortsnamen gibt es im
selben Land mehrmals: Das Dublin Irish Festival ist in Ohio, das größte Dublin
der USA in Kalifornien. Liegt der gewählte Punkt mehr als 40 Kilometer neben dem
der Quellseite und dieser höchstens 25 neben einem Ort des genannten Namens,
gilt deshalb die Quellseite. Gegen eine Postleitzahl müssen es zehn Kilometer
sein, sonst wäre das Wudzdog Open Air aus Dornstadt bei Auhausen nach Ulm
gerutscht, wo das größere Dornstadt liegt. Im Dezember 2026 rückte das 104
Festivals zurecht, darunter Jazzfest Gronau, Rock for People, Electric Picnic
und Isle of Wight. Die Quellseite allein genügt nicht: Bei der Festung
Königstein zeigt sie in den Taunus.

Eine Ausnahme gilt für festivalabroad, denn dort steht der Punkt der Spielstätte.
Fehlt die Postleitzahl, gilt er vor dem bloßen Ortsnamen. In der Nähe ist er der
genauere: Das Winnipeg Folk Festival liegt 31 Kilometer vor der Stadt, und bis
Dezember 2026 rechnete die Seite bei 1.871 Festivals ab der Stadtmitte. Weit
daneben liegt meist der Name: Das Gorge Amphitheatre steht bei George in
Washington; das Verzeichnis kennt nur ein George in Iowa, und vier Festivals
lagen 1.900 Kilometer daneben. Rund 160 solche liegen seither woanders. Von Hand
durchgesehen hatte bei neun von zehn die Quellseite recht, beim zehnten war auch
ihr Punkt falsch oder fraglich. Stimmt eine der beiden Zahlen genau
und die andere gar nicht, ist sie vertippt, und es bleibt beim Ortsnamen.

**Das Land ist Bedingung, nicht Wunsch.** Beim Geokodieren stand es einmal nur
im ersten von vier Versuchen; scheiterte der, suchte der zweite weltweit — und
Nominatim antwortete willig. Buenos Aires lag danach in Spanien, Mumbai in
Madrid, Jakarta in Berlin, Hongkong in Paris und Santiago de Chile in Kiew: 145
Orte, 179 Festivals. Jetzt geht das Länderkürzel bei jedem Versuch mit, jeder
Treffer wird gegen die Landesangabe seiner eigenen Adresse geprüft, und der
Cache wird beim Bauen noch einmal danach durchgesehen. Nicht am Landesrahmen —
der entsteht aus Ortsnamen und reicht nicht bis Réunion, Puerto Rico oder
Spitzbergen; und ein Gebiet, dessen Anschrift auf den Mutterstaat lautet
(Hongkong → China, Saint-Martin → Frankreich), widerspricht ihm nicht.

Beim Bauen gab es bis Dezember 2026 trotzdem einen Umweg ins Ausland: Fand sich
eine Postleitzahl nicht im genannten Land, nahm der Lauf dieselbe aus einem
anderen, und ein alter Cache-Eintrag ohne Land kam vor dem Ortsverzeichnis dran.
93 Festivals standen so im falschen Land: die Leverkusener Jazztage in Südkorea,
Rolling Loud Melbourne in England, das Camping Battleground Festival wegen eines
Zahlendrehers in der Postleitzahl in Mexiko. Nennt die Quelle ein Land, zählt
jetzt nur noch, was dort liegt; lieber kein Punkt als einer auf dem falschen
Erdteil. Jeder Lauf nennt im Protokoll die Punkte, die nicht in ihrem Land
liegen. Eine Handvoll ist normal: Im Outback und im Norden Kanadas ist der
nächste Ort des Verzeichnisses weit weg.

**Warum Postleitzahlen weltweit.** Ortsnamen sind mehrdeutig — „Bernau"
gibt es dreimal in Deutschland, und welches gemeint ist, weiß weder ein
Verzeichnis noch ein Suchdienst sicher. Eine Postleitzahl dagegen trifft genau
einen Zustellbereich. Bis vor Kurzem lagen nur die Postleitzahlen von DE/AT/CH
vor; seit die Tabelle die Welt abdeckt (1.080.715 Codes), bekommen **510
Festivals** statt eines geratenen Ortsmittelpunkts ihren Zustellbereich —
Median 1,9 km genauer, in 31 Fällen lag der Ortsname um mehr als 25 km daneben.

**Warum der Cache vor dem Verzeichnis steht.** Wo beide etwas wissen, sind sie
sich einig: Median 0,3 km Abstand, 90 % unter 2,3 km. In 4 % der Fälle wählen
sie verschiedene gleichnamige Orte, und keiner hat nachweislich recht. Deshalb
bleibt es bei der Antwort, die schon in den Daten steht, statt bestehende
Koordinaten ohne Grund zu verschieben.

**Was das spart.** Ein frischer Klon musste 4.816 Orte bei Nominatim erfragen —
bei einer erlaubten Anfrage je Sekunde rund 96 Minuten. Jetzt beantwortet das
Verzeichnis 5.058 Festivals selbst, es bleiben 323 Anfragen und sechs Minuten.
Im Alltag kommen ohnehin nur eine Handvoll neuer Orte dazu.

**Preise** sind Freitext in über zwanzig Währungen. Als Preis zählt nur eine
Zahl unmittelbar an einer Währung, sonst würde „VVK 199 € (Stufe 2)" als 2 €
gelesen. Spannen liefern den unteren Wert, „Spende" und „Zahl was du willst"
ergeben 0 € — ein solcher Nachsatz hinter einer Preisangabe hebt den Preis
dagegen nicht auf. Punkt und Komma können Tausender trennen oder Cent:
„1.250 €", „1250,00 €" und „1,250.00 €" sind derselbe Preis. Was es zur Karte
dazu gibt — Zeltplatz, Parken, Müllpfand —, ist nicht der Eintritt: „VVK 199 € |
Camping ab VVK 69 €" kostet 199 €. Bis Weihnachten 2026 las der Lauf höchstens
drei Ziffern vor dem Komma und nahm den Zeltplatz mit; „70.000 Tons of Metal"
kostete so 109 € statt gut 1.100, Hurricane und Southside 69 €.

**Die Kurse** stammen von der Europäischen Zentralbank, vom 24. Dezember 2026,
und stehen in [kern/geld.py](festivalfinder/kern/geld.py). Es sind Näherungen:
Sie dienen nur dem Preisregler und der Sortierung, und in einem Jahr verschiebt
sich ein Kurs selten um mehr als zehn Prozent. Einmal im Jahr lohnt es sich,
sie zu erneuern: Auf der Seite der EZB („Euro foreign exchange reference
rates") steht zu jedem Kürzel eine Zahl, so viel kostet ein Euro. Diese Zahlen
kommen unverändert in die Tabelle `JE_EURO`, der Tag in `KURSE_VOM`. Mehr
braucht es nicht, auch kein Test ändert sich. Eine weitere Währung ist eine
weitere Zeile; die Seite bietet sie dann von selbst für die Preisgrenze an.

Lässt sich ein Preis nicht umrechnen, steht er auf der Karte, wie die Quelle ihn
nennt, und gilt im Preisregler als unbekannt. Das trifft Währungen ohne Kurs
(„ab CLP 175000,00", früher 175 €) und Angaben, die umgerechnet unter einem Euro
liegen: „ab KRW 168,00" wären zwölf Cent, da fehlen Nullen.

Angezeigt wird der Quelltext nur dann, wenn er mehr sagt als die Zahl selbst:
„VVK 22,50 € | AK 24 €" nennt zwei Preise, „ab 59 Eur" nur den einen —
daraus wurde früher „ab 59 € (ab 59 Eur)", zweimal dasselbe. Umgerechnet
wird, was in fremder Währung dasteht („ab 168,38 € (VVK 158,85 CHF)"); der
umgerechnete Wert dient ohnehin vor allem dem Preisregler und der Sortierung.

**Tagesaktuelle Preise gibt es nicht — aber die Veränderung.** Die Quellen
nennen fast immer den Preis zum Verkaufsstart und schreiben ihn selten fort.
Von den Veranstalterseiten ist er nicht zu holen: Eine Stichprobe über 60
Festivals ergab, dass 23 % der Seiten das Auslesen in ihrer `robots.txt`
untersagen, und von 22 erreichbaren Ticket-Unterseiten enthielt **keine
einzige** einen lesbaren Preis — die Shops laden per JavaScript nach oder
liegen bei Ticketanbietern.

Was bleibt, ist die eigene Beobachtung: Der Lauf holt die Quellseiten jede Woche.
[werkzeug/preisverlauf.py](festivalfinder/werkzeug/preisverlauf.py) hält je Festival fest, was zuerst
dastand und was heute dasteht (`data/preis_verlauf.json`). Ändert eine Quelle
ihren Preis, zeigt die Karte den heutigen und dahinter in Klammern den ersten:
„VVK 129 € (zum Start: VVK 89 €)". Festivals, die aus den Quellen
verschwinden, fallen aus der Datei — sonst wüchse sie mit jedem Jahrgang.

Eine Änderung ist nur ein anderer Betrag in derselben Währung, und beide
Angaben müssen von derselben Quelle stammen. Dafür steht seit Weihnachten 2026
dabei, wer den Preis nennt. Übernimmt eine andere Quelle, beginnt die
Beobachtung neu, ohne Klammer. Vorher genügte ein anderer Wortlaut: Von 47
Startpreisen auf der Seite waren drei echt, der Rest hieß etwa „VVK 220 € (zum
Start: VVK ab 220,00 € - Tickets kaufen)".

## Die Webseite (`site/`)

Reines HTML und JavaScript, kein Server, keine Cookies, keine fremden Dateien.
Die Festivals stehen in `site/data.js` als Zahlenreihen: Bands und Genres nur
als Index, das drückt 13.950 Festivals mit 50.810 Acts auf 3,7 MB (1,4 MB über
die Leitung, weil GitHub Pages komprimiert).

**Was sich mit jedem Lauf ändert, und was nicht.** Bis Oktober 2026 standen auch
Ortsverzeichnis, Postleitzahlen und Kartenumrisse in `data.js` — 5,1 MB, die
sich fast nie ändern und trotzdem nach jedem nächtlichen Lauf neu geladen
wurden. Sie stehen jetzt in `site/geo.js?v=<Stand>`: Der Stand ist ein
Prüfwert über den Inhalt, und eine Datei mit Stand im Namen ändert sich nie.
Der Service Worker hält sie deshalb ohne Rückfrage vor; neu geladen wird erst,
wenn sich das Verzeichnis wirklich ändert. Die Seite zeichnet die Liste, bevor
`geo.js` da ist, und holt sie im Leerlauf nach — Karte und Wohnortsuche warten
darauf, die Liste nicht. Ist die Frage nach dem Ort noch offen, rechnet sie dabei
in kleinen Stücken vor, was die Suche braucht: Auf einem langsamen Handy dauerte
die erste Suche sonst drei Sekunden.

Der Code liegt in mehreren Teilen: `karte.js` zeichnet die Landkarte und kennt vom
Rest nur vier Handgriffe (`start`, `zeichnen`, `setzePins`, `zentrieren`), die
übrigen teilen sich `FF` als einzigen Namensraum. Deutsche Texte stehen ausschließlich in
`i18n.js` — auch die Hilfetexte hinter den Fragezeichen, die früher zusätzlich
im HTML standen und dort auseinanderliefen. Zahlen in diesen Texten kommen aus
den Daten (`Festivals ohne Preisangabe im gewählten Zeitraum: {ohnePreis}`),
damit sie nicht in dreizehn Sprachen veralten. Gezählt wird im gewählten
Zeitraum. Bis Weihnachten 2026 zählten sie den ganzen Bestand: „6.177 ohne
Preis" stand neben einem Haken, der 2.265 Festivals betraf.

**Schritte 1 bis 5 — Rahmen setzen.** Der Wohnort lässt sich aus jedem Land angeben —
so, wie man ihn dort schreibt: „97209 Veitshöchheim", „Austin, TX", „SW1A 1AA",
„〒100-0001 東京都千代田区", „Москва" oder eine ganze Adresse wie „1600
Pennsylvania Ave NW, Washington, DC 20500". Daraus rechnet die Seite jede
Entfernung.

[site/js/wohnort.js](site/js/wohnort.js) zerlegt die Eingabe zuerst: Was ist
Postleitzahl, was Ort, was Bundesstaat oder Land, was Straße und Hausnummer?
Postleitzahlen erkennt sie an ihrer Form — „100-0001" kann nur Japan sein,
„1100-148" nur Portugal, „M5V 3L9" nur Kanada —, Länder in jeder Sprache, die
der Browser kennt („Japan", „日本", „Deutschland", „USA"), und die Staaten der
USA, Kanadas und Australiens als Kürzel oder ausgeschrieben. In einer Straße
ist eine kurze Zahl die Hausnummer: „Avenida Paulista 1578" liegt nicht in
Sydney, obwohl es dort die Postleitzahl 1578 gibt. Dann sucht sie, von der
billigsten Stufe zur teuersten:

1. **Mitgeliefert** (`geo.js`): die Postleitzahlen von DE/AT/CH und alle Orte
   der Welt ab 15.000 Einwohnern, DE/AT/CH vollständig — 116.653 Stück. Wer
   „97209" eingibt, lädt nichts nach.
2. **Orte nachgeladen** (`orte.js`, 4,8 MB übertragen): 260.592 Orte ab 1.000
   Einwohnern, 114.338 Zweitnamen der Städte ab 100.000 („Warszawa", „Åbo",
   „Москва", „東京", „القاهرة") und 24.207 Orte der USA, Kanadas und
   Australiens mit ihrem Bundesstaat — es gibt 33 Springfields in den USA, und
   „Springfield, IL" meint keines in Missouri.
3. **Postleitzahlen nachgeladen** (`plz.js`, 2,2 MB übertragen): 117 Länder.
   GeoNames führt 1,08 Millionen Codes, Portugal jede Straße, Singapur jedes
   Haus; für einen Umkreis in Kilometern genügt das Viertel. Jedes Land wird
   deshalb als Präfixbaum verdichtet: Ein Präfix steht für alle Codes darunter,
   sobald sie höchstens fünf Kilometer von ihrem Mittel entfernt liegen —
   319.000 Einträge bleiben. Höchstens zwei Stellen dürfen dabei wegfallen;
   sonst läge Monaco ganz auf dem leeren Präfix, und jede fünfstellige Zahl
   der Welt wäre eine Postleitzahl in Monaco.
4. **OpenStreetMap** (Nominatim), aber nur auf Knopfdruck: Steht der Ort in
   keinem der drei Verzeichnisse, sagt die Seite das und bietet an, dort zu
   suchen. Erst der Klick schickt die Eingabe hin. In der Einzelseite ist diese
   Anfrage gesperrt, dort fehlt der Knopf.
5. Bleibt auch das ohne Treffer, sagt die Seite das — statt still den falschen
   Ort zu nehmen.

**Welcher Ort gemeint ist.** Viele Namen gibt es mehrfach, und kaum jemand
schreibt den ganzen: „Landau" ist meist Landau in der Pfalz, so heißt aber auch
ein kleiner Ort in Hessen. Dazu führt die mitgelieferte Liste Deutschland
vollständig, während GeoNames die großen Städte „Munich" und „Milan" nennt:
„München" ist dort auch ein Dorf in Brandenburg, „Mailand" ein Weiler im
Allgäu. Bis Dezember 2026 gewann der Ort, der genau so heißt. Von 305
Kurzformen, mit denen man im Alltag Orte ab 5.000 Einwohnern in DE/AT/CH nennt,
landeten 166 am falschen Ort, 91 davon ohne jeden Hinweis.

Jetzt bekommt jeder Ort, der passen kann, eine Wertung: seine Einwohnerzahl,
mal dem Land, mal der Art des Namens, mal der Schreibweise. Das eigene Land
zählt zehnfach. Ein Zweitname zählt halb, die übliche Kurzform einer Stadt voll
(„Marburg" für Marburg an der Lahn). Stimmen auch die Akzente, zählt das
zwanzigfach: „Åbo" ist Turku und nicht das „Abo" in Osttimor. „St." passt auf
Sankt und auf Saint, und „Hansestadt" oder „Ostseebad" darf fehlen. Falsch sind
damit noch 5 der 305, und keiner mehr still. Die 2.376 Zweitnamen, die wie ein
Ort der kleinen Liste lauten, liegen gleich in `geo.js`, damit „Mailand" nichts
nachlädt.

Ist es knapp, bleibt der Schritt offen: Der wahrscheinlichste Ort gilt schon,
und darunter stehen bis zu vier andere als Knöpfe, kleine mit einer Stadt in
der Nähe („Bernau (DE), nahe Freiburg"). Früher stand der Hinweis auf
gleichnamige Orte in einem Schritt, der im selben Moment zuklappte.

Kommt ein Verzeichnis nicht an, sagt die Seite auch das und lädt es beim
nächsten Versuch neu. Früher hieß es dann bis zum Neuladen der Seite „nicht
gefunden", und die Eingabe ging an Nominatim. Jede Suche hat außerdem eine
Nummer: `orte.js` lädt unterwegs mehrere Sekunden, und wer inzwischen einen
anderen Ort sucht oder ohne Wohnort weitergeht, bekommt den ersten nicht mehr
nachträglich gesetzt.

**Welches Land gemeint ist,** wenn es eine Postleitzahl mehrfach gibt („2000"
ist Unterzögersdorf, Sydney, Antwerpen, Kopenhagen-Frederiksberg …),
entscheidet ein genannter Ort in der Nähe, ein genanntes Land, ein Bundesstaat
oder Kanton („9000 SG"), sonst die Sprache und Region des Browsers — wer mit
„en-AU" surft, landet in Sydney —, zuletzt DE/AT/CH und dann das Land mit den
meisten Festivals. Die übrigen Länder stehen als Knöpfe darunter. Bis Oktober
2026 kannte die Seite
außerhalb Europas fast nur Ortsnamen ab 15.000 Einwohnern: Von 49 Eingaben aus
aller Welt löste sie 11 selbst auf, und drei landeten falsch — „1600
Pennsylvania Ave …, Washington" in Wien, „1012 AB Amsterdam" in Lausanne,
„2000" für Sydney in Niederösterreich. Jetzt sind es 48 ohne Nominatim; die
übrige, „C1002" in Buenos Aires, führt GeoNames nicht. Dazu Umkreis, Höchstpreis,
Größe und Zeitraum, jeweils mit Schalter „auch ohne Angabe zeigen", und einer
für abgesagte Festivals. Die Karte ist ein Canvas aus mitgelieferten
Vektorgrenzen — keine Kartenkacheln, also erfährt kein fremder Server, wo
jemand sucht.

**Der Zeitraum** zeigt, was in ihn hineinreicht, also auch ein Festival, das
schon am Tag davor begonnen hat. Beim Tippen lässt die Seite das Feld in Ruhe:
Nach der ersten Ziffer des Jahres meldet der Browser den 08.08.0002, und bis
Dezember 2026 machte die Seite daraus sofort einen gültigen Zeitraum. Wer „bis
08.08.2027" tippte, stand vor einem leeren Feld, und der Beginn war auf den
August 2025 gesprungen. Gerichtet wird jetzt erst, wenn man das Feld verlässt:
Aus dem Jahr 27 wird 2027, ein halbes Datum weicht dem vorigen, und liegt das
Ende vor dem Beginn, rückt der Beginn mit. Was gerichtet wurde, steht darunter.

**Kilometer und Preis** sind Textfelder mit eigenem Zahlenleser: „1.000",
„1 000" und „1'000" sind tausend, auch „99,90", „1,000.50" und „150 €" versteht
er. Genau drei Ziffern hinter einem einzelnen Trennzeichen sind Tausender. Das
Zahlenfeld des Browsers las „1.000" als 1. Was sich nicht lesen lässt, etwa
„-5", ist keine Grenze, und das steht dann darunter. Ohne Wohnort lässt sich
die Frage nach der Entfernung nicht mit „Ja" beantworten; bringt eine gemerkte
Suche eine Grenze mit, steht dabei, dass sie erst mit Wohnort gilt.

**Der Preis** ist der günstigste, den eine Quelle nennt. Die Grenze gibt man in
der Währung des Wohnorts an; zur Wahl steht jede, für die `data.js` einen Kurs
mitbringt. Verglichen wird in Euro, mit einem Cent Spielraum: 60 £ stehen als
70,20 € in den Daten, und die Grenze „bis 60 £" ergab 70,19999999999999 €. Bis
Weihnachten 2026 fielen deshalb 134 von 754 Festivals mit einem Preis in fremder
Währung heraus, sobald man genau ihren Preis als Grenze setzte.

**Die Größe** beantwortet „gemütlich oder riesig" in drei Stufen: klein bis
5.000 Besucher, mittel bis 20.000, groß darüber. Die Grenzen gelten
einschließlich, denn die Quellen nennen runde Zahlen, und sie stehen einmal in
`site/js/zustand.js`; die Beschriftungen in allen Sprachen lesen sie von dort.
Gezählt wird, wie eine Quelle es nennt — manche Veranstalter zählen einen Tag,
manche alle zusammen, und nennt niemand Besucher, steht da, wie viele Platz
haben —, also genügt die Zahl für eine Einordnung, nicht für mehr. Im Lauf vom 21. Dezember 2026 nannte eine Quelle sie für 78 % der
kommenden Festivals mit Termin, aber nur für 17 der 3.938 ohne Termin; von
denen mit Zahl waren 48 % klein, 34 % mittel und 18 % groß.
Mehrere Stufen dürfen zugleich gelten („klein oder mittel"). Festivals ohne
Zahl bleiben, solange man sie mitzeigen lässt, stehen dann aber hinter denen
mit passender Größe, in derselben Ordnung: Sonst sähe man vor lauter
„vielleicht" nicht, dass der Filter wirkt. Auf der Karte steht die Zahl, wo es
eine gibt („Größe: klein, ca. 3.000 Besucher"). In `data.js` ist sie die
17. Spalte; Daten vom letzten Lauf ohne diese Spalte heißen „keine Angabe".

**Schritte 6 und 7 — Bands und Genre.** Bandsuche mit Kürzelauflösung und Gewichtung
(×1/×2) oder Genrefilter über die 17 Oberbegriffe.
Bei einem gemeinsamen Auftritt wie „Cloudy b2b Ki/Ki" (auch „b3b" und mehr)
findet die Suche das Festival unter dem Auftritt und unter jedem der Namen. Bis
Dezember 2026 galt er nur als eigene Band, und wer Ki/Ki wählte, bekam die Time
Warp nicht zu sehen. Auf der Karte und unter „Ähnliche Festivals" bleibt es ein
Auftritt und zählt einmal; die einzelnen Namen stehen in `data.js` in einer
eigenen, der 18. Spalte. „vs", „x" und „&" trennt die Suche nicht: Sie kommen
auch in Bandnamen vor.

**Die Bandsuche** geht bei jedem Buchstaben über alle Bands. Vorn steht, wer
genau so heißt, dann wer so anfängt, dann wer ein Wort mit diesem Anfang im
Namen hat, dann der Rest; innerhalb davon, wer auf den meisten Festivals spielt.
Bis Weihnachten 2026 zählte allein die Zahl der Festivals, und gezeigt werden
höchstens 80 Bands: „The The" stand hinter 739 anderen und war nicht zu wählen,
ebenso 129 der 858 Bands, deren Name höchstens drei Zeichen hat. Gibt es mehr
als 80 Treffer, steht das darunter.

Um „Motörhead" auch unter „motorhead" zu finden, bringt die Seite alle Namen in
eine vergleichbare Form. Auf einem schwachen Telefon dauert das rund eine
Sekunde, und bis Weihnachten 2026 geschah es bei jedem Aufruf, auch für
Besucher, die nie eine Band suchen. Jetzt beginnt es in kleinen Stücken, sobald
die Bandfrage an der Reihe ist. Sind alle Dateien geladen, dauert es dort
seither zwei statt vier Sekunden bis zum ersten möglichen Klick (gemessen in
Edge, auf ein Sechstel gebremst).

**Ohne bekanntes Lineup** sind fast drei von vier Festivals, Ende Dezember 2026
3.068 der 4.192, die mit Termin bevorstehen. Ob eine Band dort spielt, weiß die
Seite nicht, und sie sagt es: im Bandschritt mit der Zahl für den gewählten
Zeitraum und noch einmal über den Treffern. Ein Haken zeigt diese Festivals mit,
hinter denen, auf denen eine der Bands sicher spielt. Bis Weihnachten 2026
fielen sie ohne ein Wort heraus, und wer seine Band nicht fand, musste glauben,
sie spiele nirgends. Beim Festival selbst steht „Kein Lineup bekannt" statt
„Noch kein Lineup veröffentlicht" und „Bekannte Acts (6)" statt „Komplettes
Lineup", denn mehr geben die Quellen nicht her.

**Danach — Treffer.** Sind Bands oder Genres gewählt, steht die
Übereinstimmung in Prozent an der Karte, und die höchste steht vorn. Sonst
beginnt die Liste mit dem nächstgelegenen Festival, ohne Wohnort mit dem
frühesten. Umstellen lässt sie sich auf Entfernung, Datum, Preis und „Neueste
zuerst"; was dafür keine Angabe hat, steht am Ende.

Was ein Filter nur durchlässt, weil eine Angabe fehlt, steht hinter allem, was
ihn sicher erfüllt. Das gilt für Preis, Größe, Bands und Genre. Beim Preis
standen beide bis Weihnachten 2026 durcheinander: Bei „Berlin, 300 km, bis 50 €"
nannten 11 der ersten 25 Karten gar keinen Preis, und der Filter wirkte kaputt.

Gezeichnet wird in Stapeln — 25 Karten am Telefon, 50 am Rechner; alle 300 auf
einmal ergaben eine Seite von 109.000 Pixeln Höhe. Weiter als bis zum 300.
Treffer blättert die Liste nicht. Wie viele fehlen, steht an ihrem Ende.

**Die Landkarte** zeigt alle Treffer, deren Ort bekannt ist. Bis Weihnachten 2026
waren es nur die ersten 300: Bei „Würzburg, 1.000 km" stand „300 Festivals im
Bereich", wo über 2.700 passten, und der Rand blieb leer. Festivals mit derselben
Koordinate sind ein Punkt mit ihrer Zahl, denn viele Quellen nennen nur die
Stadt: In London lagen 45 Pins aufeinander, und nur einer war zu treffen. Ein
Klick auf einen solchen Punkt zeigt sie unter der Karte zur Wahl, ein Klick auf
einen einzelnen führt zum Eintrag in der Liste. Bis Weihnachten 2026 rollte die
Seite dabei oft weit über ihn hinaus. Steht er hinter dem 300., kommt nur der
Stapel um ihn dazu („Treffer 4.151 bis 4.192"). Die ganze Liste bis dorthin
aufzuklappen dauert auf einem schwachen Telefon eine halbe Minute.

Am Telefon rollt ein Finger die Seite, auch über der Landkarte; zwei Finger
vergrößern und verschieben sie. Gewollt war das immer, aber bis Weihnachten 2026
tat ein Finger dort gar nichts.

**Von Frage zu Frage.** Nach jeder Antwort springt die Seite zur nächsten
Frage, und der Fokus steht auf deren Überschrift. So nennt ein Vorleseprogramm
die neue Frage, die Tastatur macht dort weiter, und am Handy klappt keine
Bildschirmtastatur auf. Wie viele Festivals übrig sind, wird nach einer kurzen
Pause angesagt, nicht nach jedem Tastendruck. Wer im System weniger Bewegung
eingestellt hat, sieht kein Gleiten. Passt am Ende nichts, nennt die Seite den
ersten Schritt, nach dem keins mehr übrig ist, und wie viele es davor noch
waren; ein Knopf öffnet genau diesen Schritt.

**Ein neuer Tag.** Als App auf dem Handy bleibt die Seite tagelang geladen.
Kommt sie an einem anderen Tag wieder nach vorn, lädt sie neu: Sonst galt am
Sonntag noch als kommend, was am Freitag zu Ende ging, und die Daten vom
letzten Lauf fehlten. Die Antworten gehen dabei im Verlaufseintrag des Tabs mit
und werden gleich danach dort gelöscht. Wer gerade etwas eintippt oder eine
Rückmeldung begonnen hat, wird nicht unterbrochen. Auch wessen Browser nichts
speichert, behält die Seite, solange etwas auf der Merkliste steht: Die gibt es
dann nur hier.

**Auf der Karte.** Jeder Name im Lineup ist ein Schalter: Ein Klick nimmt die
Band in die Suche auf, ein zweiter nimmt sie wieder heraus. Das steht sichtbar
über den Namen, denn einen Hinweis unter dem Mauszeiger gibt es am Telefon
nicht. Steht die Bandfrage auf „Nein", springt sie auf „Ja"; die Liste zeigt
dann, wo die Band sonst noch spielt. Die angeklickte Karte bleibt dabei, wo sie
auf dem Bildschirm stand, ihr Lineup offen — so lassen sich mehrere Bands
nacheinander übernehmen, während sich die Liste darum herum neu ordnet.

Die Entfernung auf der Karte ist Luftlinie. „Anreise planen" öffnet Google Maps
mit dem Festival als Ziel: mit seiner Koordinate, sonst mit Spielort und Stadt.
Das Land bleibt dann weg, weil es dort oft nicht zur Stadt passt — gerade daran
scheiterte die Verortung („Val Thorens" unter Deutschland). Den Start trägt man
dort selbst ein; der Wohnort, aus dem die Seite die
Entfernung rechnet, verlässt das Gerät nicht. Google Maps, weil es auch Bahn
und Bus rechnet und sich auf dem Telefon in der App öffnet. Bei abgesagten und
vergangenen Festivals fehlt der Link.

**Neu für alle.** Was die letzten beiden wöchentlichen Läufe gebracht haben,
trägt eine Marke: „neu" an einem Festival, das es vorher nicht gab, „Lineup +3"
an einem, bei dem Bands dazukamen. Der Hinweistext nennt Datum und Namen, und
im Lineup steht hinter jeder dieser Bands ein kleines „neu". „Neueste zuerst"
sortiert nach dem jüngsten Zugang. Vierzehn Tage, weil sieben verpassten, wer
nur alle zwei Wochen vorbeischaut; Vergangenes trägt nie eine Marke. Die
Angaben sind dieselben wie bei den gemerkten Suchen (`D.neu`, gelesen in
`site/js/daten.js`): Dort zählt, was seit dem letzten Besuch kam, hier, was in
den letzten vierzehn Tagen kam. Mit den Daten vom 14. Dezember 2026 trugen 723
kommende Festivals die Marke „neu" und 778 eine für neue Bands.

`festivalfinder/ausgabe/daten_js.py` prüft seine eigene Ausgabe, bevor sie in die Datei geht: 18
Spalten je Zeile, jede Bandnummer und jeder Genreindex innerhalb der Liste,
Koordinaten immer paarweise, Preise und Besucherzahlen im plausiblen Bereich, keine Zahl, die
der Browser nicht lesen kann. Ein Festival, an dem etwas nicht stimmt, fehlt auf
der Seite, und der Lauf meldet es als Issue. Ist es mehr als jedes hundertste,
liegt es nicht an den Daten, sondern am Programm: Dann bricht der Lauf ab, und
die veröffentlichte Seite bleibt beim letzten guten Stand. Bis Dezember 2026
galt das schon bei einem einzigen, und eine Koordinate, die keine Zahl war
(`NaN`), fiel gar nicht auf: Mit ihr wäre die Seite bei allen leer geblieben.

**Schnell laden, auch bei schlechtem Netz.** Die Daten stehen als
`window.DATA = JSON.parse('…')` in der Datei statt als JS-Objekt: Der Browser
liest JSON etwa doppelt so schnell wie gleichwertigen Quelltext (gemessen 64
statt 137 ms für 6 MB — auf dem Telefon entsprechend mehr). Der Service Worker
gibt dem Netz für `data.js` 2,5 Sekunden; danach zeigt er den gespeicherten
Stand und lädt im Hintergrund weiter, bis die neue Fassung im Speicher liegt,
statt am leeren Bildschirm zu warten. Gefragt wird dabei der Server, nicht der
Zwischenspeicher des Browsers: Der gab auf GitHub Pages zehn Minuten lang die
alte Fassung zurück, und bis Dezember 2026 durfte der Browser den Service
Worker nach der Frist beenden, sodass die neue nie ankam.
Dateien mit Stand im Namen (`geo.js?v=…`, `orte.js?v=…`) fragt er gar nicht
erst nach, und beim Wechsel auf einen neuen Stand räumt er den alten weg.

Seite, Stile und Skripte kommen nur als Ganzes. Bis Dezember 2026 liefen sie
denselben Weg wie die Festivaldaten, Datei für Datei: Nach einer Änderung am
Code kam neu, was das Netz binnen 2,5 Sekunden schaffte, der Rest alt aus dem
Speicher — und der Browser hielt Dateien zusätzlich bis zu zehn Minuten in alter
Fassung vor. Rief ein neues Skript eine Funktion, die das alte noch nicht
kannte, brach die Seite ab. Jetzt trägt der Speicher des Service Workers eine
Prüfsumme über alle diese Dateien im Namen (`festivalfinder/ausgabe/pwa.py`).
Ändert sich ein Byte, ändert sich `sw.js`; der Browser holt den neuen Service
Worker, der lädt die ganze Hülle in einen eigenen Speicher und übernimmt erst
dann. Bis dahin liefert der alte die alte Hülle, ebenfalls vollständig. Neuer
Code erscheint so beim zweiten Aufruf nach der Änderung statt beim ersten. Weil
`data.js` weiter mit Frist kommt, kann neuer Code auf Daten vom letzten Lauf
treffen und alter Code auf neue Daten: Spalten kommen deshalb nur hinten dazu,
und eine fehlende Spalte heißt „keine Angabe".

Kommt beim Erneuern auch nur ein Skript nicht an, übernimmt der neue Service
Worker gar nicht, und der Browser versucht es beim nächsten Besuch wieder. Bis
Weihnachten 2026 übernahm er trotzdem und löschte die alte Hülle: Wer die App
unterwegs öffnete und dabei kurz das Netz verlor, konnte sie danach ohne Netz
nicht mehr starten. Fehlen dürfen nur die großen Ortsdaten, die lädt die Seite
nach, sobald sie jemand braucht. Die Startseite springt nur noch ein, wenn ohne
Netz eine Seite fehlt; früher bekam der Browser sie auch anstelle eines
Skripts, und daran brach er ab.

Beim Laden der Hülle fragt der Service Worker den Server, ob sich eine Datei
geändert hat, und nimmt sonst, was der Browser schon hat. Beim ersten Besuch ist
das alles, denn die Seite hat es eben geladen. Vorher lud er jede Datei noch
einmal: 7,0 statt 3,5 MB (gemessen in Edge an einem Server, der wie GitHub Pages
antwortet). Geräumt werden nur die eigenen Speicher, zu erkennen am Namen
`festival-finder`: Unter `github.io` teilen sich alle Projekte eines Kontos
einen Rechnernamen und damit auch die Speicher.

Im Speicher liegen nur Dateien der Seite, nichts vom Besucher. Ein geteilter
Link trägt die Suche samt Wohnort hinter der Raute, und bis Weihnachten 2026
legte der Service Worker die Seite unter der vollen Adresse ab: Der Link blieb
auf dem Gerät liegen, und die Seite kam übers Netz statt mit der übrigen Hülle.
Jetzt zählt nur die Adresse ohne Raute und, beim Aufruf einer Seite, ohne
Abfrageteil.

Ortsverzeichnis und
Postleitzahlen werden auf drei Nachkommastellen gekürzt — 110 Meter genügen für
einen Wohnort, den ein Umkreisfilter in Kilometern auswertet.

Dazu: dreizehn Sprachen ([js/i18n.js](site/js/i18n.js), 338 Schlüssel), Hilfetexte an
jedem Regler, Installation als App mit Offline-Betrieb und Rückmeldung per
`mailto`. Besuche zählt die Seite nicht. Bis Weihnachten 2026 meldete sie jeden
Aufruf an GoatCounter; seither fragt sie nur noch einen fremden Server,
Nominatim, und auch den nur, wenn kein eigenes Verzeichnis den gesuchten Ort
kennt und jemand die Suche dort eigens anklickt. Ein Hilfetext steht immer ganz
im Bild: Wo unter dem Fragezeichen kein Platz ist, steht er darüber, auch neben
der Bildschirmtastatur. Ohne JavaScript tut kein Knopf etwas; dann sagt die
Seite auf Deutsch und Englisch, dass sie es braucht.

**Welche Sprachen.** Genau die Landessprachen der zwanzig Länder mit den
meisten Festivals (Oktober 2026: DE, US, GB, NL, FR, ES, AU, CH, CA, BE, IT,
AT, PL, CZ, FI, NO, SE, PT, BR, HR): Deutsch, Englisch, Französisch, Spanisch,
Italienisch, Niederländisch, Polnisch, Portugiesisch, Tschechisch, Finnisch,
Schwedisch, Norwegisch (Bokmål) und Kroatisch. Russisch und Türkisch sind dafür
entfallen — Russland steht mit 112 Festivals auf Platz 21, die Türkei weiter
hinten. Nicht dabei ist Rätoromanisch: Es ist Landessprache der Schweiz, aber
gesprochen von einem halben Prozent, das durchweg auch Deutsch kann. Beim
ersten Besuch geht die Seite die eingestellten Sprachen des Browsers der Reihe
nach durch und nimmt die erste, die sie kennt, sonst Englisch; Norwegisch
erkennt sie als „nb", „no" und „nn". Bis Weihnachten 2026 war Deutsch der
Rückfall, auch für Besucher aus Dänemark oder Japan. An der Auswahl steht eine
Weltkugel, damit sie auch findet, wer das Wort daneben nicht versteht. Wer
früher Russisch oder Türkisch gewählt hatte, bekommt ebenfalls die
Browsersprache. Die Adresssuche versteht Ländernamen weiter auch auf Russisch
und Türkisch.

**Datum, Länder, Preise** stehen in der Sprache der Seite. Der Monat ist
ausgeschrieben („5 Jan 2027"), nur auf Deutsch bleibt es bei 05.01.2027: Das
läse ein Besucher aus den USA als 1. Mai. Aus „London, CA" wurde „London,
Kanada", denn CA hält er für Kalifornien. Die Preistexte der Quellen sind
deutsch („VVK ab 62,40 € - Tickets kaufen"); in den anderen Sprachen stehen nur
Betrag und Währung da, der Wortlaut erscheint unter dem Mauszeiger. Datum,
Ländernamen und Geldbeträge schreibt der Browser, eigene Listen dafür gibt es
nicht. Die Uhrzeit des Datenstands gilt dort, wo der Besucher gerade ist. Wo auf
Polnisch, Tschechisch oder Kroatisch das Wort von der Zahl abhängt, steht die
Zahl hinter einem Doppelpunkt („festiwale: 2"). Deutsch bleiben der Titel der
installierten App und die Vorschau eines geteilten Links: Beides steht fest in
einer Datei, bevor jemand eine Sprache gewählt hat.

**Farben.** Die Seite ist dunkel und sagt das dem Browser, sonst zeichnet er das
Kalendersymbol im Datumsfeld schwarz auf schwarz. Text hat mindestens 4,5:1
Kontrast, der Rand eines Eingabefelds 3:1; `tests/seite/test_anzeige.py` rechnet
es aus den Farben der Stildatei nach. Was zurücktreten soll, etwa ein abgesagtes
Festival, bekommt eine ruhigere Farbe und keine Durchsichtigkeit: Die nähme auch
der Marke „Abgesagt" den Kontrast.

**Gemerkte Suchen.** Ein Filter lässt sich unter einem Namen ablegen; beim
nächsten Besuch steht darüber, was seither dazugekommen ist. Zwei Arten von
Neuigkeit zählen, und die zweite ist die interessantere: ein Festival, das es
gestern nicht gab — und eine Band, die bei einem längst bekannten Festival neu
bestätigt wurde. Wacken kennt jeder; interessant wird es, wenn dort Powerwolf
dazukommt. Sind mehrere Bands ausgewählt, genügt eine davon.

Alles bleibt auf dem Gerät. Gespeichert wird im lokalen Speicher des Browsers,
verglichen wird im Browser; es gibt kein Konto, keinen Server und keine
Anmeldung. Wer eine Suche auf ein zweites Gerät bringen will, nimmt den Link:
Der Filter steht darin, base64-verpackt hinter `#l=`. Suchen und Links von
vor dem Größenfilter gelten für jede Größe; solche von vor dem Haken für
unbekannte Lineups zeigen wie bisher nur Festivals, auf denen eine der Bands
sicher spielt.

Wie lange es dort bleibt, entscheidet der Browser. Safari auf iPhone und iPad
löscht, was eine Seite gespeichert hat, nach sieben Tagen ohne Besuch, die
gemerkten Suchen wie die Merkliste. Auf dem Home-Bildschirm gilt das nicht,
dort hat die Seite aber einen eigenen, anfangs leeren Speicher. Beides steht in
den Hilfetexten, samt Ausweg: den Link aufheben, bei der Merkliste auch die
Kalenderdatei. Eine Erlaubnis für dauerhaften Speicher fragt die Seite bewusst
nicht ab.

Im Link steht der ganze Filter, auch der Wohnort, bei einer Adresse samt
Hausnummer. Das sagt die Seite an jeder Suche mit Wohnort, bevor jemand klickt,
und nach dem Kopieren noch einmal. „Ohne Wohnort kopieren" lässt ihn weg und
mit ihm den Umkreis, der dann keinen Mittelpunkt mehr hätte.

Wer einen solchen Link öffnet, landet bei den Treffern. Darüber steht, wie die
Suche heißt, ob sie jetzt gemerkt ist oder eine eigene mit demselben Namen
ersetzt hat und ab wo die Entfernungen gelten. Bis Weihnachten 2026 stellte der
Link still alle sieben Schritte ein. Speichert der Browser nichts, etwa in
einem privaten Fenster, oder sind schon 20 Suchen gemerkt, gilt die Suche
trotzdem, und der Link bleibt im Adressfeld. Unter „Diese Suche merken" steht
dann „Link kopieren" für das, was gerade eingestellt ist. Vorher riet die Seite
zum Link, bot ihn dort aber nicht an.

Beim Öffnen stellt eine gemerkte Suche auch die Felder der Schritte wieder ein
(`FF.formularZeigen` in `site/js/start.js`): Eingaben, Haken, „Ja" oder „Nein",
die Grenzen der Datumsfelder, die Hinweise darunter und die Bandtreffer samt
ihren Zahlen für den neuen Zeitraum. Bis Dezember 2026 übernahm sie nur den
Zustand: Im Preisfeld stand die vorige Eingabe, „Ja" war nicht gedrückt, und
wer „Ändern" wählte, sah einen leeren Schritt, obwohl er filterte. Eine
Preisgrenze behält ihre Währung, auch wenn danach ein anderer Wohnort kommt.
Sonst wurde aus „bis 1.500 kr" ein „bis 1.500 €".

Ein geteilter Link kann von Hand gebaut sein. Was darin nicht die Form hat,
die die Seite selbst schreibt — eine Liste, wo eine stehen soll, ein Tag, den
es gibt, eine Zahl, Koordinaten auf der Erde, eine Währung mit Kurs —, gilt
als nicht angegeben. Früher brachte eine Größenstufe als Text statt als Liste
die Seite beim Öffnen zum Absturz, und weil die Suche dann schon gemerkt war,
bei jedem weiteren Besuch; ein Längengrad von 1e300 hielt die Karte in einer
Endlosschleife fest. Fällt eine gemerkte Suche trotzdem aus, bleiben die
übrigen stehen, und sie selbst lässt sich löschen. Kommt ein Link abgeschnitten
an, weil ein Programm lange Adressen kürzt, sagt die Seite es ganz oben.

**Ohne Rückblickgrenze.** Die Seite wird über den Winter oft aufgerufen, weil
dann die Lineups kommen, und im Frühling kaum. Wer nach vierzig Tagen
wiederkommt, bekommt die Änderungen aus vierzig Tagen; wer nach einem halben
Jahr wiederkommt, die aus einem halben Jahr. Möglich ist das, weil nicht
festgehalten wird, *was an welchem Tag passiert ist*, sondern *seit wann wir
etwas kennen*: je Festival ein Datum, je Band im Lineup ein Datum. Dieselbe
Auskunft, aber einmal je Sache statt einmal je Ereignis — und damit ohne
Zeitfenster, das irgendwann abläuft und Änderungen still verschluckt. Auf
iPhone und iPad gilt das nur für die Seite auf dem Home-Bildschirm, siehe oben.

„Gelesen" gilt für die Daten, die gerade geladen sind, nicht für den Tag. Am
Telefon zeigt der Service Worker oft zuerst den Stand der Vorwoche, und montags
kommt der Lauf erst am Nachmittag. Wer dazwischen „Als gelesen markieren"
drückte, bekam bis Weihnachten 2026 den ganzen Lauf nie gemeldet. Zu jeder
Suche steht deshalb neben dem Tag, um wie viele Tage die Daten ihm
hinterherhinkten.

Begrenzt wird trotzdem, nur an der richtigen Stelle: Ein Festival, das aus
allen Quellen verschwunden ist, fällt nach 60 Tagen heraus, eine Band, die im
Lineup fehlt, ebenso. Die Aufzeichnung
wächst deshalb nicht mit den Jahrgängen, sondern bleibt so groß wie der
Bestand.

Vier Entscheidungen, die dahinterstehen:

* **Bands als Namen, nicht als Nummern.** `band_nr()` vergibt die Indizes bei
  jedem Bau neu, in der Reihenfolge des Auftretens — eine gemerkte 4711 meinte
  morgen eine andere Band. Auch die Schreibweise kann wechseln („Idles",
  „IDLES"): Steht ein Name nicht mehr so da, gilt der gefaltete Vergleich.
  Namen, die aus allen Quellen verschwinden, fallen beim Auspacken weg, statt
  als `undefined` stehen zu bleiben und die Suche stumm zu machen; die Seite
  nennt sie über den Treffern.
* **Nur eine Prüfregel.** `FF.PRUEFUNG` bekommt den Filter als Argument, statt
  ihn sich aus `state` zu holen. Eine gemerkte Suche ist derselbe Filter, nur
  nicht der gerade eingestellte, und wird mit denselben Regeln geprüft — nicht
  mit einer zweiten Fassung, die irgendwann davonläuft.
* **Die Neuigkeiten reisen in `data.js` mit, nicht in einer eigenen Datei.**
  Sie zeigen mit Zeilen- und Bandnummern in `data.js` hinein, und die werden
  bei jedem Bau neu vergeben; zwei getrennte Dateien können aus zwei
  verschiedenen Läufen stammen. Genau das wäre der Normalfall gewesen, nicht
  die Ausnahme: Der Service Worker gibt dem Netz 2,5 Sekunden, und die
  Megabytes von `data.js` verlieren dieses Rennen auf dem Telefon fast immer, während
  eine kleine Nebendatei es gewinnt. In der installierten App hätte die
  Meldung damit meistens geschwiegen — ohne ein Wort dazu. In einer Datei kann
  das nicht passieren, und die gebündelte Einzelseite bekommt sie gratis mit.
* **Ein Lauf nach langer Pause urteilt nicht.** Die 60 Tage Geduld fragen „wie
  lange hat keine Quelle das mehr geliefert" — wurde zwei Monate lang gar
  nicht gesammelt, hat niemand gefragt. Ohne diese Ausnahme wäre nach einer
  Laufpause der ganze Bestand „neu". GitHub schaltet zeitgesteuerte Läufe nach
  60 Tagen ohne Aktivität im Projekt ab; die Pause ist keine Erfindung.

Was dazugekommen ist, rechnet der Lauf aus, nicht der Browser:
[werkzeug/neuheiten.py](festivalfinder/werkzeug/neuheiten.py) hält in
`data/bestand_verlauf.json` fest, seit wann es welches Festival gibt, auf
welchen Quellseiten es steht und seit wann welche Band in seinem Lineup. Beim
Bauen wird daraus `D.neu` — Tagesnummern ab dem Beginn der Aufzeichnung, nicht
Datumsangaben: Aus „2027-03-14" wird eine dreistellige Zahl.

Drei Regeln halten die Aufzeichnung ruhig:

* **Der erste Lauf meldet nichts.** Ohne Vergleichsstand wären alle 13.338
  Festivals neu. Der Tag, an dem sie begann, steht als `beginn` in der Datei,
  und was dieses Datum trägt, gilt dauerhaft als „schon immer da".
* **Was einen Lauf lang fehlt, ist nicht verschwunden.** Solange festivalticker
  den Serverlauf abwies, fehlten rund 800 Festivals; ohne Geduld wären sie bei
  der Rückkehr allesamt „neu" gewesen. Für eine Band im Lineup gilt dasselbe.
* **Ein anderer Name macht nichts neu.** Die Kennung eines Festivals besteht aus
  Name, Jahr und Ort, und davon ändert sich immer etwas: Fällt eine Quelle weg,
  gibt eine andere den Namen, aus „Lüttich" wird „Liège", aus „Termin offen" ein
  Tag. Findet der Lauf eine der alten Quellseiten wieder, im selben Jahr oder in
  offenem, ist es dasselbe Festival. Bands erkennt er am Schlüssel, nicht an der
  Schreibweise. Mitte Februar 2027 läuft der Stand von festivalticker aus. Ohne
  diese Regel wären an dem Tag 472 Festivals und 824 Bands „neu" gewesen, mit ihr
  im Probelauf keines und keine.

**Die Merkliste.** Der Stern vor dem Namen einer Karte setzt ein einzelnes
Festival auf eine Liste über den Schritten; ohne gemerktes Festival ist sie
nicht da. Gemerkt wird es mit Name, Termin, Stadt und Land, nicht mit seiner
Zeile — die vergibt der Bau bei jedem Lauf neu. Beim Laden sucht die Seite die
Zeile wieder heraus: derselbe Name, auch ohne Jahreszahl, dieselbe Stadt, der
nächstliegende Termin innerhalb eines halben Jahres. Eine anders geschriebene
Stadt gilt nur, wenn der Termin auf drei Tage genau stimmt; ein gleichnamiges
Festival anderswo wird so nicht verwechselt. Was kein Lauf mehr kennt, bleibt
mit „nicht mehr im Bestand" stehen, bis man es herausnimmt; Vergangenes rückt
ans Ende.

Verschiebt ein Festival seinen Termin, findet sie es trotzdem und zeigt beides:
den neuen Termin mit der Marke „verschoben" und darunter den alten, bis man
„Verstanden" klickt. Bis Weihnachten 2026 überschrieb sie den alten ohne ein
Wort, und wer danach schon Urlaub genommen hatte, merkte es nicht. Mehr
gespeichert wird dafür nichts: Im Gerätespeicher steht der Termin, den man
kennt, in `data.js` der, der gilt.

Auch sie bleibt auf dem Gerät (`ff.merkliste.v1` im lokalen Speicher, höchstens
100 Festivals). Ist die Seite in zwei Tabs offen, zieht der andere nach, ohne
selbst zu speichern. Sonst überschrieben sie einander endlos, sobald einer noch
die Daten der Vorwoche hat. Aufs zweite Gerät kommt sie über einen Link: hinter
`#m=` je Festival Name, Beginn und Stadt, und was er bringt, kommt zur Liste
dort dazu, statt sie zu ersetzen. In den Kalender kommt ein Festival über eine
Datei, die der Browser selbst zusammensetzt — einzeln an jeder Karte oder alle
gemerkten auf einmal: iCalendar nach RFC 5545, ganztägig, das Ende einen Tag
nach dem letzten Festivaltag, Zeilen nach 75 Bytes umbrochen. Eingetragen ist
damit noch nichts, deshalb steht nach dem Klick da, dass die Datei bei den
Downloads liegt und noch zu öffnen ist. Abgesagtes und Vergangenes kommt nicht
in die Datei.

Die Kennung jedes Termins entsteht aus Name, Stadt und Jahr, damit ein zweites
Einlesen ersetzt statt verdoppelt, auch nach einer Terminverschiebung. Findet
ein Festival im selben Jahr am selben Ort noch einmal statt, hängt die zweite
Ausgabe ihre Nummer an. Sonst hielte der Kalender beide für denselben Termin
und behielte nur einen, im Lauf vom 21. Dezember 2026 etwa bei den „Heavy Metal
Fans" in Hagen (September und Oktober 2027). Die erste Ausgabe behält die
Kennung, unter der sie schon in Kalendern steht.

**Ähnliche Festivals.** Unter dem Lineup einer Karte stehen, zugeklappt, bis
zu fünf Festivals, bei denen viele derselben Bands spielen — mit Termin, Ort,
Entfernung, den gemeinsamen Bands und dem Stern für die Merkliste. Der Browser
rechnet das selbst aus den Lineups in `data.js`, nachgeladen wird nichts.
Ähnlich heißt: mindestens drei gemeinsame Bands, und die machen mindestens ein
Zehntel des kleineren Lineups aus; sonst teilten zwei große Festivals über
ihre Headliner mit fast jedem anderen großen etwas. Gereiht wird nach dem
Kosinusmaß, den gemeinsamen Bands geteilt durch die Wurzel aus dem Produkt
beider Lineuplängen — ein kleines Festival findet so zuerst seinesgleichen,
nicht das größte, das zufällig vier seiner Bands bucht.

Verglichen wird nur unter kommenden Festivals mit Termin. Vergangene Ausgaben
bleiben 500 Tage im Bestand, lenken aber keine Suche nach vorn: Was vorbei
ist, bekommt keine Vorschläge und ist keiner. Abgesagtes wird nicht
vorgeschlagen, bekommt aber welche — gerade dort sucht man Ersatz. Eine
andere Zeile desselben Festivals ist kein Vorschlag: nicht bei gleichem Namen
ohne Jahreszahl, und nicht bei gleichem Beginn auf einen Tag, fast gleichem
Lineup und keinen 50 km Abstand („2000 Trees" und „2000trees" im Lauf vom
21. Dezember 2026). Nach denselben Regeln steht unter den Vorschlägen jedes
Festival nur einmal; sonst belegten zwei Ausgaben eines Festivals zwei Plätze
oder die Stationen einer Tour alle fünf. Die Regeln wirken weiter: Führen zwei
Quellen eine Tour unter zwei Schreibweisen, genügt eine gemeinsame Station,
und alle Stationen beider gelten als ein Festival. Rock am Ring und Rock im Park dagegen
teilen alles außer dem Ort und schlagen einander vor. Im Lauf vom 21. Dezember 2026 bekamen 425
der 1.135 kommenden Festivals mit Lineup mindestens einen Vorschlag.

**Die App bekommt dasselbe.** „App installieren" ist der übliche PWA-Weg —
dieselbe Seite, derselbe Service Worker. Gemerkte Suchen, Merkliste und
Neuigkeiten funktionieren dort genauso, auch offline: `data.js` liegt mitsamt
`D.neu` im Vorrat des Service Workers. Was im Browser schon gemerkt ist, steht
unter Android und am Rechner in Chrome und Edge auch in der App. Auf iPhone und
iPad beginnt sie leer, ebenso eine App, die Safari am Mac anlegt.

**Was es (noch) nicht gibt: Push und E-Mail.** Beides ginge, kostet aber sehr
Verschiedenes. Eine Push-Meldung darf inhaltsleer sein — der Service Worker
holt sich die Änderungen und gleicht sie hier ab, der Absender erfährt nie,
wonach jemand sucht. Dafür fehlt nur eine Stelle, die Abo-Endpunkte
entgegennimmt; GitHub kann das nicht, ein kleiner Worker anderswo schon. Eine
E-Mail dagegen muss fertig getextet verschickt werden: Der Abgleich müsste auf
einem Server passieren, und damit lägen Adresse und Bandauswahl dort. Das ist
kein technisches, sondern ein datenschutzrechtliches Vorhaben.

## Veröffentlichen

[GitHub Pages + Actions](.github/workflows/update.yml): Actions führt den
Datenlauf auf GitHub-Servern aus, Pages liefert das Ergebnis aus. Einmalig
unter **Settings → Pages → Source** *GitHub Actions* wählen.

| Wann | Was |
|---|---|
| montags 03:17 UTC | `alles --frisch --frist 240`: jede Seite neu abrufen, die sich geändert haben kann, danach verwaisten Cache löschen |
| donnerstags und samstags 03:17 UTC | nur den Zwischenspeicher zurückholen, damit GitHub ihn nicht löscht, und nachsehen, von wann das Gedächtnis darin ist |
| bei jedem Push auf `main` | `alles --ohne-sammeln`: aus dem Bestand des letzten Laufs neu erzeugen und veröffentlichen |
| von Hand unter *Actions* | wie montags, aber ohne die Quellen, die in dieser Woche schon geantwortet haben |

**Einmal die Woche**, seit Dezember 2026; bis dahin lief der Lauf jeden Tag.
Festivals ändern sich nicht täglich, die Quellen trugen aber jeden Tag
Tausende Abrufe, und zuletzt brach jeder vierte Lauf nach sechs Stunden ab —
mit allem, was er bis dahin gesammelt hatte. Jetzt fragt der Lauf ein Siebtel
so oft, und die Frist von vier Stunden sorgt dafür, dass er fertig wird: Danach
wird nichts mehr abgerufen, und was fehlt, ergänzt der letzte gute Stand jeder
Quelle.

Ein Push ändert Code, keine Termine — deshalb wird dabei nicht gesammelt. Das
erspart den Quellen einen Abruf je Commit; die Seite ist trotzdem gleich
nach dem Push auf dem neuen Stand. Möglich ist das, weil ein Sammellauf genau
ein Ergebnis hinterlässt — `data/festivals.json` — und alles Weitere daraus
abgeleitet wird: `data.js`, `geo.js`, `orte.js`, `plz.js`, die Einzelseite.
Fehlt der Bestand, bricht der Lauf ab, und die Seite bleibt, wie sie ist: Ein
Push fragt keine Quelle, auch nicht, wenn der Zwischenspeicher einmal nicht
antwortet. Gesammelt wird montags oder von Hand.

**Einer nach dem anderen.** Läuft schon ein Lauf, wartet der nächste: Ein Push
während des Sammelns baut danach mit dem neuen Bestand. Warten kann bei GitHub
aber nur einer, ein späterer verdrängt ihn. Kommen am Montagmorgen zwei Pushs kurz
nacheinander, kann so der Montagslauf ausfallen, ohne dass einer seiner Schritte
beginnt. Das bemerkt der kurze Lauf am Donnerstag: Ist das Gedächtnis älter als
acht Tage, hat seitdem niemand gesammelt, und er meldet sich.

Neu gefragt wird jede Seite, die sich geändert haben kann, weil die Quellen
still korrigieren: Ein verschobener Termin käme sonst erst an, wenn die Seite
ohnehin wieder abgerufen wird. Liegen bleiben darf nur, was die Quelle selbst
als unverändert ausweist, und auch das höchstens sechs Wochen (siehe „Seit
Dezember 2026: Was gleich blieb, wird nicht neu geholt"). Anschließend fallen
Cachedateien weg, die seit gut fünf Wochen niemand angefasst hat — sie gehören zu
Festivals, die es in den Quellen nicht mehr gibt. So lange muss die Frist sein:
festivism ist nur alle vier Wochen dran, und mit einer Woche waren seine 5.700
Seiten jedes Mal fort, ehe sie wieder gebraucht wurden. Eine Seite, die mit 404
antwortet, geht sofort. Was an diesem Tag nur nicht antwortete, trägt der letzte
gute Stand.

### Das Gedächtnis des Laufs

Was ein Lauf dem nächsten mitgibt — Bestand, Laufbericht, Stand je Quelle,
Preis- und Bestandsverlauf, Ortskoordinaten —, packt
[werkzeug/gedaechtnis.py](festivalfinder/werkzeug/gedaechtnis.py) in eine Datei
und legt sie mit den Seiten in den Zwischenspeicher von GitHub Actions. Zum
Herunterladen bietet GitHub ihn nicht an, anders als die Dateien eines Release:
Die kann in einem öffentlichen Projekt jeder holen, und die gesammelten Daten
sollen nur auf der Seite stehen (siehe unten).

Ganz verschlossen ist er nicht: Ein Pull Request von außen kann einen eigenen
Workflow mitbringen, und der dürfte ihn lesen. Bei jemandem, von dem hier noch
nichts übernommen wurde, startet er erst nach einer Freigabe durch den Besitzer
des Projekts. Fremde Workflows also ansehen, bevor man sie freigibt.

Beim Zurückholen wird zusammengeführt. Bis Dezember 2026 legte der
Zwischenspeicher seine Dateien einfach über die des Projekts, auch über neuere:

* Eine Datei aus dem Gedächtnis gilt nur, wenn es neuer ist als das, was schon
  da ist, oder wenn sie fehlt.
* Ortskoordinaten werden zusammengelegt; jede fehlende kostet eine Anfrage bei
  Nominatim.
* Beim Stand je Quelle gewinnt der jüngere. Den von festivalticker brachte bis
  zum 24. Dezember 2026 ein Lauf von zu Hause ins Projekt — der ältere aus dem
  Zwischenspeicher durfte ihn nicht schlagen.
* Ortsverzeichnis, Postleitzahlen und Kartengrenzen liegen einzeln im
  Zwischenspeicher, nicht im Archiv. Der Montagslauf baut sie neu, und der nächste
  Push übernimmt sie von ihm. Hat sie seit dem letzten Montag jemand im Projekt
  berichtigt, gilt sofort die Fassung aus dem Projekt. Am nächsten Montag lädt der
  Lauf dann auch die Grunddaten neu (GeoNames, Natural Earth), denn aus seinen
  alten Downloads entstünde wieder der alte Stand. Bis Dezember 2026 fehlte das:
  Eine berichtigte Datei wäre nach dem Push nicht angekommen.
* Aus dem Archiv kommt nur, was nach `data/` gehört, und nur, was sich lesen
  lässt. Eine halbe Datei bleibt draußen, und der Lauf endet.
* Was noch von den drei Quellen stammen kann, die im Dezember 2026 herausfielen,
  geht beim Auspacken wie beim Packen (`spuren_tilgen`, siehe „Die Quellen").
  Beim Packen gehen auch die Seiten, die seit dem 21. Dezember 2026 kein Lauf
  anfasste — darum gehört `gedaechtnis packen` auf GitHub und nicht nach Hause,
  wo fast der ganze Seitencache älter ist.

GitHub löscht, was im Zwischenspeicher sieben Tage lang niemand angefasst hat.
Bei einem Lauf je Woche wäre das zu knapp; deshalb holt ihn donnerstags und
samstags ein kurzer Lauf zurück, ohne eine einzige Anfrage bei den Quellen.
Zweimal, weil auch ein Montag ausfallen kann: Von Donnerstag zu Donnerstag wären
es genau sieben Tage. Kommt dabei nichts Lesbares zurück, schlägt er an. Bis
Dezember 2026 blieb er auch dann grün, und erst der nächste Montagslauf wäre
gescheitert. Ginge das Gedächtnis doch verloren, begännen Preis- und
Bestandsverlauf von vorn, vergangene Ausgaben, die keine Quelle mehr führt,
fehlten ganz, und für einen Lauf fehlte der Stand der Quellen, die gerade nicht
antworten. Der von festivalticker käme gar nicht wieder, denn dort fragt kein Lauf
mehr.

**Von selbst fängt deshalb kein Lauf von vorn an.** Kommt kein Gedächtnis zurück,
endet er, bevor er sammelt oder baut: Er veröffentlicht nichts und legt nichts ab.
Am Lauf steht dann ein Fehler, und wenn er sammeln sollte, erklärt ein Issue
Schritt für Schritt, was zu tun ist (siehe „Wenn der Lauf Hilfe braucht"). Bis zum
24. Dezember 2026 hätte ein Sammellauf stattdessen neu begonnen, und dafür hätte
genügt, dass der Zwischenspeicher einmal nicht antwortet. Die Schranke hätte ihn
nicht aufgehalten, denn ohne den alten Bestand fehlt ihr der Vergleich, und sein
neues Gedächtnis hätte das gute verdeckt: Zurückgeholt wird immer das jüngste.

1. **Wiederholen** (*Re-run jobs*), am selben oder am nächsten Tag. Meist genügt
   das. Der Lauf nimmt dabei den neuesten Code von `main`; nur die Schritte des
   Workflows sind noch die von damals. Scheitert er genauso, bleibt das Issue
   still: nach ein paar Minuten selbst nachsehen.
2. **Nachsehen.** Steht unter *Actions → Caches* noch ein `festival-gedaechtnis-…`
   und kommt trotzdem nicht zurück, fängt man nicht neu an, sondern sucht die
   Ursache. Das kann eine geänderte Pfadliste im Workflow sein: Unter einer
   anderen Liste findet GitHub den alten Eintrag nicht wieder. Es eilt, denn dann
   halten ihn auch die kurzen Läufe donnerstags und samstags nicht wach, und
   sieben Tage nach dem letzten Lauf, der ihn zurückholen konnte, ist er weg.
3. **Neu anfangen**, nur wenn dort auch am nächsten Tag keines steht und im Release
   keine Kopie liegt (siehe unten). Der Tag Abstand ist Vorsicht: Bei einer Störung
   könnte selbst die Liste leer aussehen. Man startet den Lauf dann von Hand mit dem
   Haken bei *Auch sammeln, wenn das Gedächtnis des letzten Laufs fehlt*. So beginnt
   auch der allererste Lauf in einem neuen Projekt.

Endet der Lauf auch beim zweiten Mal bei „Gedächtnis auspacken", ist der jüngste
Eintrag beschädigt. Der Haken hilft dann mit Absicht nicht, denn darunter liegt
womöglich noch ein heiler. Man löscht den jüngsten unter *Actions → Caches* und
wiederholt den Lauf. Genauso nimmt man einen verfrühten Neuanfang zurück. Beides
eilt: Wachgehalten wird immer nur der jüngste Eintrag, den älteren löscht GitHub
nach sieben Tagen.

Wer dem Verlust vorbeugen will, legt unter **Settings → Secrets and variables →
Actions** einen Schlüssel namens `GEDAECHTNIS_SCHLUESSEL` an. Dann legt jeder
Lauf, dessen Sammeln durchkam, das Gedächtnis zusätzlich **verschlüsselt** im
Release `gedaechtnis` ab (AES-256 über `openssl enc -pbkdf2`), den vorigen Stand
daneben, und holt es von dort dazu; es gilt jeweils der neuere Stand. Wer einen
verfrühten Neuanfang zurücknimmt, löscht deshalb auch dort die neue Kopie. Ohne
Schlüssel gibt es kein Release.

### Erst prüfen, dann veröffentlichen

Kommen in einem Lauf mehr als 15 % weniger Festivals als im veröffentlichten
Bestand — gezählt werden kommende und solche ohne Termin; vergangene zählen
nicht mit —, geht der neue Bestand nicht hinaus. Im alten Bestand zählt
dabei nicht mit, was allein Quellen kannten, die ruhen oder entfernt sind:
Dass eine Quelle ruht oder herausfällt, hat ein Mensch entschieden, und was
mit ihr wegfällt, soll nicht vom Spielraum für echte Störungen abgehen. Festivals
mit Termin zählen noch einmal für sich: Verlören mehrere Quellen nur ihre
Termine, bliebe die Summe gleich, und auf der Seite wären die Festivals trotzdem
nicht mehr zu finden, denn Terminlose zeigt sie erst auf Wunsch.

Die Seite bleibt beim letzten guten Stand, der Laufbericht nennt den Grund, und
der Lauf meldet sich (siehe unten). Ist der Rückgang echt, startet man den Lauf
von Hand mit *Auch veröffentlichen, wenn deutlich weniger Festivals kommen*. Die
Quellen fragt er dabei nicht noch einmal, und die neuen Zahlen gelten von da an
als Maßstab. Mit dem Bestand bleiben auch Preis- und Bestandsverlauf, Chronik und
Maßstab stehen: Ein Lauf, der nicht hinausgeht, soll nichts aufzeichnen, was die
Seite nie gezeigt hat.

### Wenn der Lauf Hilfe braucht

Steht im Bericht eine Warnung, ist ein Schritt gescheitert, der Bestand
zurückgehalten, das Gedächtnis nicht zurückgekommen oder die fertige Seite nicht
veröffentlicht, öffnet der Lauf ein Issue mit dem Label `lauf` und weist es dem
Besitzer des Projekts zu ([werkzeug/meldung.py](festivalfinder/werkzeug/meldung.py)).
Das gilt für Läufe, die sammeln sollten; scheitert ein Push, etwa weil das
Gedächtnis fehlt, steht es nur unter *Actions*. Die kurzen Läufe donnerstags und
samstags haben ein eigenes Issue mit dem Label `wachhalten`. Es geht auf, wenn der
Zwischenspeicher leer ist oder seit mehr als acht Tagen kein Lauf gesammelt hat.

Gemeldet wird in einem eigenen Auftrag, wenn alles andere fertig ist. Bis Dezember
2026 kam die Meldung vor dem Veröffentlichen: Scheiterte das, stand es nirgends,
und ein offenes Issue war da schon als erledigt geschlossen.

Erst die Zuweisung macht den Besitzer zum Beteiligten: Das erste Issue, im
Probelauf vom 14. Dezember 2026 noch im Vorgängerprojekt, gehörte niemandem und
erreichte niemanden, denn wer ein Projekt nicht beobachtet, hört von neuen Issues
nichts. Als Mail kommt es nur an, wenn in den GitHub-Einstellungen unter
*Notifications* bei *Participating, @mentions and custom* „Email" angehakt ist.
In der Mail zur Zuweisung steht nur eine Zeile mit einem Link, Kommentare
verschickt GitHub im Wortlaut. Ein neues Issue bekommt seinen Text deshalb eine
Minute später noch einmal als Kommentar: So steht schon in der Mail, was los ist,
und bei fehlendem Gedächtnis auch, was zu tun ist. Dafür darf in denselben
Einstellungen *Comments on issues and pull requests* nicht abgewählt sein. Auf
diese Mails antwortet man nicht: Die Antwort stünde öffentlich im Issue.

Es gibt ein Issue je Problemlage, nicht je Lauf: Solange dieselben Probleme
bestehen, bleibt es offen und still; ändert sich die Lage, folgt ein Kommentar;
ist alles behoben, schließt es der Lauf selbst. Was „dieselben Probleme" sind,
steht unsichtbar am Ende jeder Meldung — die Art jedes Problems, nicht seine
Zahlen: Ob wannafest 700 oder 690 statt 1.000 Funde liefert, ist dieselbe Lage.
Eine Ausnahme gibt es: Hält die Schranke den Bestand zurück, erinnert der Lauf alle
vier Wochen daran, denn so lange veraltet die Seite.

Gelesen wird dafür nur, was der Lauf selbst ins Issue schrieb. Kommentieren darf dort
jeder, und bis Dezember 2026 hätte ein fremder Kommentar mit der passenden Zeile die
nächste Meldung verhindert.

### Am 24. Dezember 2026: das Projekt neu angelegt

Der Betreiber von festivalticker und einer der beiden, die im Dezember
widersprachen (siehe „Nicht erfasst"), möchten ihre Daten nicht öffentlich auf
GitHub liegen haben. Im aktuellen Stand lagen ihre Seiten und Datenstände nicht
mehr, in älteren Commits schon, und die liefert GitHub unter ihrer Adresse auch
dann noch aus, wenn kein Zweig mehr zu ihnen führt. Seit dem 24. Dezember 2026
gibt es das Projekt deshalb neu, unter demselben Namen und derselben Adresse:

* **Der Verlauf kam mit**, ohne die Seiten und Datenstände der beiden. Es fehlen
  auch zwei Tests, die Angaben aus gelöschten Testseiten prüften, und deren
  Einträge im Verzeichnis der Testseiten. Vier Commits, die nichts als einen
  Stand von festivalticker brachten, entfielen; ab dem ersten Commit mit einer
  dieser Dateien haben alle eine neue Kennung.
* **Das Gedächtnis des Laufs kam mit.** Ein Zwischenspeicher gehört zu seinem
  Projekt und lässt sich nicht verschieben. Ein einmaliger Lauf im alten Projekt
  gab ihn bereinigt und verschlüsselt weiter. Öffnen konnte ihn nur der neue
  Lauf: Der private Schlüssel dafür entstand auf dessen Rechner und hat ihn nie
  verlassen.
* **Zurück blieben** die Liste der Läufe und die Issues bis dahin. Das alte
  Projekt ist gelöscht.

### Was den Zeitplan am Leben hält

GitHub schaltet zeitgesteuerte Läufe in öffentlichen Projekten ab, sobald 60
Tage lang **niemand ins Projekt geschrieben hat**. Die Läufe selbst zählen
dabei nicht: Ein Projekt kann täglich bauen und trotzdem als verlassen gelten.
Für diese Seite ist das keine graue Theorie: Vom 5. Oktober bis zum 14. Dezember
2026, siebzig Tage lang, schrieb nur die Chronik ins Projekt.

Dagegen steht die **Chronik**: Der Lauf trägt einmal im Monat eine Zeile in
[data/chronik.jsonl](data/chronik.jsonl) nach und schiebt sie ins Projekt.
Bestand, Acts, Funde je Quelle, die Warnungen des Tages. Sie ist für sich
nützlich — `lauf.json` beschreibt nur den letzten Lauf und wird jedes Mal
überschrieben, die Chronik ist die einzige Stelle zum Zurückschauen: Wie ist
der Bestand über die Jahre gewachsen, kam festivalticker je wieder? Dass ihr
Commit nebenbei den Zeitplan am Leben hält, ist die Folge davon und kein
Kunstgriff. Ein leerer Commit täte es technisch auch und wäre genau das: leer.

Drei Dinge, die dabei zu beachten sind:

* **Die Zeile hält die Seite nicht auf.** Eingereicht wird sie erst, wenn die neue
  Seite hochgeladen ist. Kam während des Laufs ein Commit dazu, weist GitHub sie ab;
  dann setzt der Lauf sie auf den neuen Stand und versucht es noch einmal. Klappt
  auch das nicht, steht es im Issue. Bis Dezember 2026 wäre in diesem Fall die ganze
  Seite nicht hinausgegangen.
* **Keine Schleife.** Der Workflow hört auch auf `push`. Ein Push mit dem
  `GITHUB_TOKEN` löst aber keinen Workflow aus — das verhindert GitHub, um
  genau diese Rekursion zu unterbinden. Wer das später auf einen persönlichen
  Token umstellt, baut sich eine.
* **Der Lauf prüft sich selbst.** Ob ein Commit der Actions-Kennung wirklich
  als „Aktivität" zählt, sagt GitHub nirgends verbindlich zu. Deshalb zählt der
  Lauf seine eigenen nicht mit: Er rechnet aus, wie lange der letzte Commit eines
  Menschen her ist, und ab 40 Tagen steht im Issue, was zu tun ist — eine kleine
  Änderung genügt. Bis Dezember 2026 zählte er die eigenen mit. Weil die Chronik
  jeden Monat schreibt, wären 40 Tage nie zusammengekommen, und gestanden hätte es
  nur in der Zusammenfassung des Laufs. GitHub kündigt die Abschaltung zwar auch
  per E-Mail an, aber die liest man leicht weg.

Was daran hängt, ist mehr als der Bestand einer Woche: Steht der Zeitplan,
fasst niemand mehr den Zwischenspeicher an, und nach sieben Tagen verschwindet
mit ihm das Gedächtnis des Laufs — auch die Aufzeichnung, seit wann wir welches
Festival kennen. Der erste Lauf danach bricht ab und meldet sich; neu angefangen
wird nur von Hand (siehe „Das Gedächtnis des Laufs"). `beginn` steht dann auf dem
Tag des Neuanfangs, es wird also nichts fälschlich als neu gemeldet, aber die Zeit
davor ist als Vergleichsmaßstab verloren, wenn nicht das verschlüsselte Release
einspringt.

Öffentlich ist neben der Seite nur `/daten/lauf.json`. Bis Dezember 2026 lagen
dort auch der ganze Bestand als `festivals.json`, die drei CSV-Tabellen und die
Kontrolltabelle `uebersicht.html`; entschieden wurde, dass die gesammelten
Daten nur noch auf der Seite selbst stehen. Am eigenen Rechner entstehen die
Tabellen weiter, unter `data/`.

`lauf.json` ist der Zustandsbericht des letzten Laufs: Funde je Quelle,
Festivals gesamt, Einbruchsmeldungen, nicht ladbare Seiten je Rechnername und
die Hinweise der Leser. Er steht dort, weil niemand das Protokoll eines fremden
Servers liest — und genau dort blieb im August 2026 eine Störung fast zwei
Wochen lang verborgen: **festivalticker lieferte beim Lauf auf GitHub-Servern
nichts**, vom eigenen Rechner aus dagegen 1.966 Festivals. Der Verdacht fiel
auf die Rechenzentrums-Adressen; die veröffentlichte Fassung hatte deshalb rund
800 Festivals weniger als ein Lauf zu Hause, bis der Lauf den Stand von zu
Hause mitbrachte.

Der Wächter schwieg dabei, weil eine Null als Maßstab unbrauchbar ist:
`0 < 0 * 0.8` ist falsch, also verglich er nichts mehr. Jetzt meldet er jede
Quelle, die gar nichts liefert — unabhängig davon, was sie früher lieferte. Der
Bericht nennt dazu die Fehlerart samt Statuscode (`www.festivalticker.de
HTTPError 403`), denn 403 ist etwas anderes als 429: das eine ist zu achten,
das andere wäre unsere eigene Ungeduld. Ganz sauber trennt das nicht —
festivalticker antwortet auch auf Ungeduld mit 403. Dagegen hilft nur der
Mindestabstand, bevor es so weit kommt. Nicht gemeldet wird nur eine angehaltene
Quelle, die schon im Lauf davor nichts mehr hatte, weil ihr Stand verfallen ist
oder das Gedächtnis neu begann: Von ihr kommt auch nichts mehr.

## Einen Link oder ein Festival herausnehmen

Die Links und Festivals kommen von selbst aus den Verzeichnissen, einzeln
geprüft hat sie niemand. Meldet jemand, dass hinter einem Link inzwischen ein
falscher Ticketshop steckt, oder will ein Veranstalter seinen Eintrag gelöscht
haben, genügt eine Zeile in [data/gesperrt.json](data/gesperrt.json). Dafür
braucht es nur die Webseite von GitHub:

1. [data/gesperrt.json](https://github.com/Waldsprenger/festival-finder/blob/main/data/gesperrt.json)
   öffnen und rechts oben auf den Stift klicken.
2. Zwischen die eckigen Klammern eine Zeile je Eintrag schreiben. Hinter jeder
   Zeile steht ein Komma, nur hinter der letzten vor der Klammer nicht. Ausgefüllt
   sieht die Datei zum Beispiel so aus:

   ```json
   {
     "rechner": [
       "falscher-ticketshop.de",
       "eventbrite.de/e/123456"
     ],
     "festivals": [
       {"name": "Beispielfest am See"},
       {"name": "Lange Nacht der Beispiele", "ort": "Kiel", "jahr": "2027"}
     ]
   }
   ```

3. Oben rechts auf *Commit changes…* klicken und im Fenster noch einmal auf
   *Commit changes*. Das baut die Seite neu, ohne zu sammeln.
4. Wenn der neue Lauf unter *Actions* einen grünen Haken hat, auf der Seite
   nachsehen.

Unter `rechner` fallen alle Links dorthin weg, auch die zu
„tickets.falscher-ticketshop.de"; das Festival selbst bleibt. Steht hinter dem
Rechnernamen noch eine Seite, wie bei Eventbrite, trifft es nur sie. Am
einfachsten ist es, den Link auf der Karte zu kopieren und ganz einzufügen.

Unter `festivals` verschwindet der ganze Eintrag. Der Name steht da wie auf der
Karte. `ort` und `jahr` dürfen fehlen, dann gilt die Sperre überall und für jedes
Jahr: Bei Namen, die es öfter gibt, gehört der Ort also dazu. Taucht das Festival
später unter einem anderen Namen wieder auf, kommt er als weitere Zeile dazu.

Eine Sperre gilt auch nach jedem Montagslauf, bis jemand die Zeile wieder
löscht. Danach kommt der Eintrag mit dem nächsten Montagslauf zurück, sofern ihn
noch eine Quelle führt.

**Die Datei ist öffentlich, auch jede frühere Fassung.** Wer sich gemeldet hat
und warum, gehört nicht hinein.

Ein Tippfehler hält den Lauf nicht auf. Fehlt nur ein Komma, gelten alle Zeilen
trotzdem; ist eine Zeile unlesbar, gelten die übrigen. In beiden Fällen steht es
als Fehler beim Lauf unter *Actions*, mit der Nummer der Zeile, und nach dem
Montagslauf auch als Issue ([sperrliste.py](festivalfinder/sperrliste.py)).

## Tests

```bash
pip install -r requirements.txt && python -m pytest tests -q
```

2.280 Tests in rund einer halben Minute, ohne Netz und ohne Datenbestand. Sie halten
fest, warum die Regeln so aussehen, wie sie aussehen — fast jeder Fall stand
einmal falsch in den Daten:

| Datei | prüft |
|---|---|
| `tests/kern/test_zeit.py` | jede Schreibweise der Quellen, und was kein Datum ist |
| `tests/kern/test_text.py` | Namen, Schlüssel, Bandnamen, Entschlüsseln, Zeichensalat |
| `tests/kern/test_geld.py` | Preise aus Freitext, Spannen, freier Eintritt, Währungen |
| `tests/kern/test_orte.py` | Länderschreibweisen, Koordinate gegen Land, nur endliche Zahlen, Entfernungen |
| `tests/kern/test_genres.py` | Freitext zu Oberbegriffen, samt Irreführern |
| `tests/kern/test_fund.py` | der Trichter — und was ein eingefrorener Datensatz zusagt |
| `tests/netz/test_abrufer.py` | Abstand je Rechner; 403, 429 und Netzfehler: was der Lauf daraus macht; Frist, robots.txt, Weiterleitungen, endlose und riesige Antworten |
| `tests/netz/test_leitung.py` | der Abrufer an einem echten kleinen Server auf demselben Rechner: gepackt, in Stücken, abgerissen, tröpfelnd |
| `tests/netz/test_lesen.py` | Datenblatt und Sitemap: jede Form, die vorkommt, was keine ist, und kaputter Text, an dem früher ein Suchmuster hängen blieb |
| `tests/netz/test_robots.py` | robots.txt nach RFC 9309: Sterne, Dollar, längste Regel, eigene Gruppe, angeglichene Schreibweise |
| `tests/netz/test_unveraendert.py` | was gleich blieb, bleibt liegen: Stand der Quelle, bedingte Anfrage (304), Frist von vier bis sechs Wochen, Aufräumen |
| `tests/quellen/test_korpus.py` | die Leser an eingefrorenen Seiten: Termin, Ort, Preis und Acts wie auf der Seite; aus einer kaputten wird kein Festival |
| `tests/quellen/test_eigenheiten.py` | was einzelne Quellen anders machen als alle anderen |
| `tests/bund/test_stufen.py` | die neun Stufen, jede mit ihrer Sicherung |
| `tests/bund/test_termine.py` | über den Zeitraum abstimmen, zwei Ausgaben eines Jahres, Feste über Silvester |
| `tests/bund/test_bandnamen.py` | Kürzel abschalten, ohne dass es abfärbt |
| `tests/bund/test_verluste.py` | beim Zusammenführen geht keine Quelladresse verloren |
| `tests/bund/test_webseiten.py` | eine Adresse mit altem Jahr nur, wenn keine Quelle und keine andere Ausgabe eine bessere kennt |
| `tests/bund/test_vergangen.py` | vergangene Ausgaben 500 Tage behalten: nichts doppelt, nichts verloren, nichts von ruhenden Quellen; was eine Ankündigung von ihnen bekommt und was nie |
| `tests/ausgabe/test_daten_js.py` | die Prüfung jeder Zahlenreihe vor dem Ausliefern; ein Fehler kostet nur das eine Festival |
| `tests/ausgabe/test_pwa.py` | der Service Worker: die Hülle nur als Ganzes, Prüfsumme über jedes Byte, kein geteilter Link im Speicher, fremde Speicher bleiben liegen |
| `tests/ausgabe/test_verorten.py` | vier Ränge auf dem Weg zur Koordinate, das Land als Bedingung, zwei von drei Angaben |
| `tests/seite/test_sprachdatei.py` | Anführungszeichen, dreizehn Sprachen, Platzhalter, Schlüssel |
| `tests/seite/test_aufbau.py` | Kette, Felder, Sortierung, Karte, Module, Faltung |
| `tests/seite/test_filter.py` | die Filter, ausgeführt statt nur gelesen: Zeitraum, Entfernung, Preis, Größe, Bands und Genre genau an der Grenze, mit und ohne Angabe; jeder Vergleich einmal vertauscht; die Zahlen je Schritt, der heutige Tag, Bandnamen |
| `tests/seite/test_eingaben.py` | Ortssuche, Datum, Zahlenfelder: was beim Tippen geschieht, was die Seite dazu sagt und wann sie OpenStreetMap fragt; Ansagen, Gleiten, neuer Tag |
| `tests/seite/test_merken.py` | Merkliste und gemerkte Suchen: ein zweiter Tab liest nur, Kilometer ab dem neuen Wohnort, Such-Link ohne Browserspeicher, Wohnort im Link, die im Datenschutztext genannten Knöpfe; dazu die Sprachwahl, der Hinweis ohne JavaScript und Hilfetexte, die im Bild bleiben |
| `tests/seite/test_anzeige.py` | was man sieht: Kontraste, Fußzeile in jeder Sprache, Länder ausgeschrieben, Einzahl und Mehrzahl, Zahlen in Hilfetexten, alle Treffer auf der Landkarte |
| `tests/seite/test_rechtstexte.py` | Datenschutz, Fußnote und Impressum gegen das, was die Seite wirklich tut: Daten und Quellen, fremde Server und was an sie geht, was auf dem Gerät bleibt, wer sie ausliefert |
| `tests/test_sammeln.py` | der Ablauf des Laufs: alle Quellen zugleich, Parsefehler, Schweigen, Zwischenspeicher, letzter guter Stand, Takt, Jahreswechsel, Antworten ohne Inhalt |
| `tests/test_sammelbefehl.py` | der Sammelbefehl als Ganzes mit erfundenen Quellen: vom Dezember in den Januar, eine Quelle wird abgeschaltet, zurückgehaltener Bestand, Bericht |
| `tests/test_pruefung.py` | Selbstprüfung, Einbruchsmeldung, langsamer Schwund, Schranke vor dem Veröffentlichen |
| `tests/test_sperrliste.py` | gesperrte Links und Festivals, und dass ein Tippfehler in der Liste keine Sperre aufhebt |
| `tests/test_werkzeug.py` | Preisgeschichte und der Stand je Quelle |
| `tests/test_heimlauf.py` | der wöchentliche Heimlauf: dass er zurzeit steht, Takt bis zum Samstag, Ruhe nach einer Absage, nur der Stand wird veröffentlicht, die Aufgabe |
| `tests/test_gedaechtnis.py` | das Gedächtnis des Serverlaufs: der neuere Stand gewinnt, auch ein berichtigtes Ortsverzeichnis im Projekt, nichts landet außerhalb von `data/`, was von den drei entfernten Quellen stammen kann, geht, ein gescheitertes Packen lässt das letzte liegen, und ohne Gedächtnis endet der Lauf |
| `tests/test_workflow.py` | der Ablauf auf GitHub: Zuerst laufen die Tests; das Gedächtnis wird geprüft, bevor gesammelt oder gebaut wird; fehlt es, legt der Lauf auch keines ab und meldet sich; was nebenbei scheitert, hält die Seite nicht auf; gemeldet wird erst nach dem Veröffentlichen |
| `tests/test_meldung.py` | ein Issue je Problemlage: öffnen, kommentieren, schließen; was die kurzen Läufe melden; fremde Kommentare zählen nicht |
| `tests/test_neuheiten.py` | seit wann wir was kennen — und wann das schweigt: anderer Name, andere Schreibweise, eine Quelle weniger |
| `tests/test_chronik.py` | genau eine Zeile je Monat, auch nach einer Pause |
| `tests/test_werkzeug_netz.py` | Ausfall des Kartendienstes ist kein „Ort unbekannt" und hält den Lauf nicht auf; Postleitzahlen der Welt verdichten |
| `tests/test_dateien.py` | JSON schreiben und lesen, auch bei Abbruch mittendrin |
| `tests/test_statisch.py` | pyflakes über den Quelltext — Namen, die erst zur Laufzeit auffielen |
| `tests/test_dokumentation.py` | das README gegen das Projekt, das es wirklich gibt |

Der Workflow führt sie vor jedem Datenlauf aus: Ein Fehler in der Logik soll
auffallen, bevor er sich in die veröffentlichten Daten schreibt.

**Die Filter laufen wirklich.** Python kann kein JavaScript ausführen; die
übrigen Tests zur Seite lesen deshalb nur den Text der Skripte. Für
`tests/seite/test_filter.py` führt node sie aus, ein Programm, das JavaScript
ohne Browser versteht. Es lädt dieselben Dateien wie die Seite und filtert
erfundene Festivals genau an der Grenze — gleicher Tag, genau der Preis, genau
die Kilometer, keine Angabe. Danach vertauscht der Test jeden Vergleich einmal
selbst, etwa `<` gegen `<=`. Ändert sich dadurch nichts, fehlt ein Grenzfall,
und der Test wird rot. Auf GitHub ist node vorinstalliert. Fehlt es am eigenen
Rechner, überspringt pytest diese Tests; fehlte es auf GitHub, hielte das den
Lauf an.

**An echten Seiten statt an Schnipseln.** Handgeschriebene Testschnipsel halten
fest, was gemeint war — nicht, was die Quellen schicken. Genau dort sassen die
letzten Fehler. In `tests/seiten/` liegen deshalb von jeder Quelle, die gelesen
wird, ein bis zwei echte Seiten, eingefroren und gepackt (zusammen 0,3 MB). Die
von festivalplaner und festileaks sind auf das gekürzt, was ihr Leser braucht.

Geprüft wird dreierlei:

- **Findet der Leser, was da steht?** `verzeichnis.json` nennt zu jeder Seite
  Termin, Stadt, Land, Preis, Zahl der Acts, einen Bandnamen, die Größe und ob
  es abgesagt ist, von der Seite selbst abgelesen. Verliert oder erfindet ein Leser
  eines davon, wird der Test rot.
- **Hält sich das Ergebnis an die Regeln,** die auch der Lauf anlegt?
- **Was macht der Leser aus einer kaputten Seite?** Jede kommt noch einmal leer,
  abgeschnitten, ohne Auszeichnung und als bloßer Satz. Ein Leser darf dann
  nichts finden — abstürzen oder etwas erfinden darf er nicht. Bricht die Seite
  erst hinter den Angaben ab, darf weniger dastehen, aber nichts anderes.

Die Listen von festivalinfo und festileaks tragen viele Festivals je Seite;
geprüft werden sie deshalb für sich, in `test_eigenheiten.py`.

**Fünf Probeseiten sind erfunden:** die von festivalinfo, technoairlines,
touslesfestivals, thatfestivalsite und festivalflyer. Der Aufbau ist der ihrer
Quelle, die Festivals und Bands darauf gibt es nicht. Diese Quellen ruhen. Vier
von ihnen verlangen für jede Nutzung eine Zustimmung; dann gehört auch keine
Kopie ihrer Seiten in ein öffentliches Projekt, und dem Leser genügt der Aufbau.
Kommt eine Zustimmung, gehört vor dem ersten Lauf eine echte Seite dazu, denn
von jeder Quelle, die gelesen wird, verlangt der Test eine; die Zustimmung sollte
das einschließen. Von festivalticker, das angehalten ist, liegt gar keine bei.

**Sagt ein Betreiber ab,** gehören auch seine Probeseiten weg: durch eine
erfundene ersetzen (in `verzeichnis.json` mit `"erfunden": true`) oder samt
Eintrag löschen. Der Testlauf erinnert daran, wird davon aber nicht rot. So
verschwinden die Einträge des Betreibers sofort von der Seite, auch wenn die
Probeseite noch einen Tag liegen bleibt.

## Wenn eine Quelle sich ändert

Ändert eine Seite ihren Aufbau, liefert ihr Leser stillschweigend weniger — in
der Gesamtliste fällt das kaum auf, weil die anderen weiter füllen. Der Lauf
vergleicht deshalb jede Quelle mit dem letzten Mal (`data/quellen_stand.json`)
und meldet, wenn eine um mehr als ein Fünftel einbricht.

Dazu vergleicht er mit den letzten drei Monaten, und zwar das, was nach dem
laufenden Monat noch kommt: Festivals, Termine, Line-ups und Preise. Von allein
wird das nicht weniger, denn angekündigt wird laufend dazu. Fehlt mehr als ein
Viertel, steht es im Bericht. So fällt auf, wenn eine Quelle ihre Preise anders
schreibt — die Zahl der Funde bleibt dabei gleich — oder wenn sie Woche für
Woche ein paar Prozent verliert, jedes Mal zu wenig für eine Meldung.

Ebenso gemeldet wird,
wie viele Detailseiten ein Leser gar nicht verarbeiten konnte: Ein einzelner
unerwarteter Wert kostet dieses Festival, nicht den Lauf — aber er soll
auffallen. Ein Preis wie „8.900.00" im Datenblatt hat auf diese Weise 26
Einträge gekostet, bis er auffiel. Und scheitert ein Leser schon an der
Übersicht seiner Quelle, springt deren letzter Stand ein; die übrigen Quellen
laufen weiter, und die Meldung sagt, dass die Seite vermutlich umgebaut wurde.

**Und der Lauf prüft sein eigenes Ergebnis.** Nicht „wie beim letzten Mal",
sondern „in sich stimmig": Passt das Jahr zum Termin, liegt das Ende nicht vor
dem Anfang, liegt jede Koordinate auf der Erde, zählt das Lineup richtig, ist die
Besucherzahl plausibel, steht im Preisfeld ein Preis, blieb eine Dublette
übrig? Jeder dieser Punkte war schon einmal falsch — zehn Koordinaten in Mexiko
und Buenos Aires, ein Jahrgang 2027 mit Termin im August 2026, eine
Besucherzahl mit 66 Stellen, „Pop Punk" als Preis, eine doppelte Nachtwacht.
Was die Prüfung an kommenden Festivals findet, steht als Warnung im Bericht und
damit im Issue; bis Weihnachten 2026 stand es nur im Protokoll, und das liest
niemand.

### Wenn ein Betreiber Nein sagt

Eine kurze Nachricht genügt, ohne Begründung; so steht es in den Anfragen.

1. In der Datei der Quelle unter `festivalfinder/quellen/` `ruht = "…"` setzen,
   mit Grund und Datum.
2. Ihren Namen aus Fußnote und Impressum nehmen. Bis dahin schlagen die Tests an.
3. Ihre Beispielseiten in `tests/seiten/` durch selbst geschriebene ersetzen.
   Auch daran erinnert der Testlauf.
4. Committen und pushen. Nach etwa zwei Minuten ist die Seite ohne ihre Daten:
   Festivals, die nur sie kannte, sind fort, und in gemeinsamen Einträgen
   stehen Preis, Bands, Besucherzahl und offizielle Adresse nur noch, wenn eine
   andere Quelle sie nennt (Schritt „Abgeschaltete Quellen"). Fehlt dafür der
   Stand einer anderen Quelle, bleiben von gemeinsamen Einträgen bis Montag nur
   Name, Tag und Ort, und der Lauf meldet es.
5. Den nächsten Montagslauf abwarten. Er löscht, was nie öffentlich war: ihren
   letzten Stand, ihre gespeicherten Seiten und ihre Angaben im Preis- und
   Neuheitenverlauf.
6. Dem Betreiber antworten, was geschehen ist und was bleibt.

Es bleiben die Zahl der Funde je Monat in `data/chronik.jsonl` und, in älteren
Fassungen des Projekts, ihre Beispielseiten. Soll auch das weg, hilft nur, was
unter „Am 24. Dezember 2026: das Projekt neu angelegt" steht.

### Die Prüfstelle für alle Quellen

Jeder Fund geht durch `fund()` in [kern/fund.py](festivalfinder/kern/fund.py) —
und damit durch dieselbe Plausibilitätsprüfung. Das ist Absicht: Was jeder Leser
einzeln beachten müsste, beachtet keiner zuverlässig.

| Feld | Regel | Anlass |
|---|---|---|
| Land | als Kürzel, und es muss ein Staat sein | sechs Leser lieferten `DE`, zwei „Deutschland" |
| Besucherzahl | genau eine Zahl, 10 bis 5 Mio. | ein Muster griff ins Leere und klebte Datumsziffern zu 66 Stellen zusammen |
| Preis | eine Zahl oder freier Eintritt | auf einer Seite stand „Preis: Pop Punk" |
| Ort | Postleitzahl gehört ins eigene Feld, ein „ß" darin ist eine Null | „104 45 Athen" und „49ß74 Osnabrück" fanden keine Karte |
| Spielstätte | keine Knopfbeschriftung | „Tickets Ticket" stand auf acht Karten |
| Koordinate | eine echte Zahl auf der Erde, nicht bei null Grad null | Buenos Aires für Lugano; 0/0 heißt „Feld leer" |
| Webseite | beginnt mit http und nennt einen Rechner; ohne Klickkennungen, statt einer Umleitung ihr Ziel | festivalplaner nannte als offizielle Seite nur „https://"; acht Links trugen die `fbclid` eines Fremden |

**Was die Prüfung ans Licht brachte:** `Besucher:[^0-9]*([\d.]+)` sprang über
ganze Absätze hinweg und holte die nächste Ziffer irgendwo auf der Seite. Auf
Seiten mit dem Wort „Besucherinformationen" ergab das Zahlen mit bis zu 66
Stellen. Das Muster fragt jetzt nur noch dicht am Wort.

## Was fehlt und warum

Feld für Feld gegen die zwischengespeicherten Quellseiten geprüft — bei jedem
fehlenden Wert wurde die Seite nach einem Beleg durchsucht:

| Feld | fehlt | steht doch auf der Seite |
|---|---:|---|
| Besucherzahl | 2.924 | 0 |
| Lineup | 2.750 | — die Quelle führt keins |
| Postleitzahl | 1.924 | 0 |
| Preis | 1.882 | 2 |
| Genre | 1.830 | 0 |
| Spielstätte | 940 | 129-mal nur der Festivalname selbst |
| Webseite | 363 | 0 — verlinkt sind nur Bildnachweise und Werbung |
| Termin | 292 | nur Termine *vergangener* Ausgaben |
| Ort | 247 | 16 |
| Land | 0 | — |

Die Quellen sind damit ausgeschöpft. Zwei Punkte sind erklärungsbedürftig: Die
Einträge ohne Termin nennen auf ihrer Seite sehr wohl ein Datum — das der
**letzten** Ausgabe. Der Scraper übernimmt es bewusst nicht, sondern vermerkt
es als Hinweis, sonst stünden vergangene Termine als kommende in der Liste. Und
die 129 unterdrückten Spielstätten tragen im Datenblatt nur den Festivalnamen,
sagen als Ortsangabe also nichts.

**Auch festivalabroads Ticketangaben helfen nicht.** Das Datenblatt führt ein
Feld `offers`, und der Leser holte es sich jahrelang ab, ohne es je zu
verwenden. Nachgezählt über alle 3.261 Seiten: 853 Angebote, und **kein
einziges** mit einem Preis — dort stehen nur Ticketshop, Verfügbarkeit und
Währung. Die tote Zeile ist raus.

Im Fließtext derselben Seiten stehen dagegen Preise, bei 228 von 3.261 Seiten.
Sie kommen aber zu 97 % von **Vivid Seats**, einem Wiederverkaufsmarkt: „Buy
General Admission Vivid Seats · from US$267" ist ein Angebot auf dem Zweitmarkt,
nicht die Kasse des Veranstalters. Das Preisfeld meint überall sonst den
günstigsten Einstiegspreis; eine Zweitmarktzahl darin würde den Preisfilter
ausschließen lassen, was an der Kasse viel weniger kostet, die Sortierung
verschieben und die Preisbeobachtung mit Marktschwankungen füllen. 159
Festivals bekämen dafür überhaupt erst einen Preis — gut ein Prozent. Der Preis
dafür ist zu hoch, also bleibt es bei „kein Preis".

**festivalfinder.eu nennt nur eine Preisklasse je Tag**, von „Free" bis „above
50 euro", und die übernimmt der Leser nicht. Von 2.103 gespeicherten Seiten
tragen 1.922 eine, 741 davon „Free". Ob das jemand so eingetragen hat oder ob es
eine Vorgabe ist, die stehen blieb, verrät die Seite nicht, und vergleichen
lässt es sich kaum: Nur 22 der Festivals haben aus einer anderen Quelle einen
Preis. „Eintritt frei" wäre bei Hunderten Festivals eine Behauptung ohne
Beleg, und eine Klasse je Tag ist kein Einstiegspreis.

**Die offiziellen Festivalseiten helfen nicht weiter.** Eine Stichprobe über
180 Festivals: Neun von zehn Veranstalterseiten bieten nichts Maschinenlesbares
an, und wo ein Datenblatt steht, widersprach es kein einziges Mal. Die
Datumsangaben im Fließtext meinen oft gar nicht das Festival, sondern
Vorverkaufsstarts, Nebenveranstaltungen oder Nachrichten. **Bei einer
Abweichung gilt deshalb der Bestand, nicht die Veranstalterseite.**

### Was der Weltmaßstab an Fehlern mitbrachte

Nach dem Umbau noch einmal alles durchgesehen — die acht bekannten Datenklassen
standen auf null, vier neue kamen zum Vorschein.

**Die Koordinate muss zum Land passen.** Solange nur Europa gesammelt wurde,
hielt der europäische Rahmen die groben Verwechslungen ab. Ohne ihn stand
Budapest Park in Berlin, das Kolibri Festival in Delaware und das LongLake
Festival Lugano wieder in Buenos Aires — 41 Fälle. An die Stelle des Rahmens
tritt die richtige Frage: Liegt der Punkt in dem Land, das die Quelle nennt?
Die Kästen dafür entstehen aus dem Ortsverzeichnis (`data/laender_rahmen.json`,
244 Länder) und sind bewusst weit: Las Palmas gehört zu Spanien, Funchal zu
Portugal.

Geprüft wird zweimal — bei jedem Fund und noch einmal nach dem Verschmelzen.
Denn Land und Koordinate können aus verschiedenen Quellen stammen: Eine nannte
Berlin ohne Land, eine andere Deutschland ohne Koordinate, und zusammen ergab
das Lollapalooza Berlin in Chicago.

**Nachschlagewerke führen auch, was gewesen ist.** 185 Einträge von festivism
tragen ein vergangenes Jahr im Namen — „Big Day Out 2000 Auckland", „Anders
Zorns Fiedelwettbewerb 1906". Ohne Termin sahen sie auf der Seite aus wie
offene Ankündigungen. Terminlos plus vergangenes Jahr im Namen heißt: gewesen.

**Gleicher Punkt, gleicher Tag.** Elf Paare standen nebeneinander, die
zusammengehören: „Hard Summer" und „HARD Summer Music Festival", „BitterSweet"
in Poznań und in Posen. Dafür gibt es jetzt Stufe 8 — die Koordinate ist dort
das stärkere Zeichen als der Name. Der Name muss trotzdem passen: In Attard auf
Malta liegen am 11. September zwei verschiedene Veranstaltungen auf demselben
Punkt. Sechs Paare fanden so zusammen, drei Abkürzungen stehen in der
Aliasliste (`ESNS`, `M3F`, `Das Fest`).

**Ersatzschreibweisen aus dem Datenblatt.** „Shaq&#8217;s Fun House",
„Larry &amp; Joe", „Moon Palace Golf &#038; Spa" — 236 Felder trugen
HTML-Ersatzschreibweisen. Im Fließtext nimmt der Parser sie einem ab, im
JSON-Datenblatt nicht. `clean()` löst sie jetzt auf, und `fold()` beginnt mit
`clean()`: Sonst wäre „Larry &amp; Joe" ein anderer Act als „Larry & Joe".

**Die Karte kannte die Datumsgrenze nicht.** Bei 180 Grad springt die Länge auf
-180; wer in Suva sitzt (178 Ost), hätte Honolulu 336 Grad entfernt gesehen
statt 24 — der Pin lag außerhalb des Bildes, während die Liste korrekt 5.090 km
anzeigte. Kein Randfall: Von 832 Festivals im Umkreis von 9.000 km um Suva
liegen 175 jenseits der Grenze. Die Entfernungen selbst stimmten immer, nur die
Projektion nicht.

**Und der schwerste Fund war ein Verhaltensfehler:** Das Zusammenführen hing
von der Reihenfolge der Funde ab. Zwei Läufe über dieselben 23.781 Funde
ergaben 15.483 und 15.512 Festivals — die Seiten kommen aus vier Fäden in
wechselnder Folge zurück, also hätte sich der Bestand täglich verändert, ohne
dass sich an den Quellen etwas ändert. Gegen die alte Fassung gemessen war der
Fehler schon vorher da (21 und 29 Abweichungen); mit acht Quellen fiel er nicht
auf, mit zwölf schon. Seitdem legt `zusammenfuehren()` die Reihenfolge selbst
fest, nach Rang und Adresse. Gemischte Eingabe, gleiches Ergebnis.

## Fehler, die besondere Umstände brauchen

Sechs Klassen, die sich weder im Protokoll noch beim Lesen zeigen — nur im
Vergleich, unter Zeitdruck, an Eingaben, die es so noch nicht gab, oder erst an
einem Tag, der noch nicht gekommen ist.

**„None" stand als Ortsname auf 2.490 Karten.** `str(blatt.get("city", ""))`
sieht sicher aus und ist es nicht: Steht der Schlüssel im Datenblatt und trägt
den Wert `null`, greift der Standardwert nicht — `str(None)` ergibt die
Zeichenkette „None". Sie stand als Ort in der Liste, in der Suche und auf der
Karte, in 123 Fällen als Postleitzahl und in 8 als anklickbare Webseite; der
Geokodierer fragte Nominatim in 111 Ländern nach einem Ort dieses Namens und
bekam Antworten — ein Hotel in Texas, ein Verkehrslandeplatz in Sachsen, eine
Adresse in Bangladesch für ein dänisches Festival. Es gibt jetzt `text.feld()`,
das `null` als leer liest, den Trichter, der eine Webseite ohne `http` verwirft,
und eine Selbstprüfung, die ein Nullwort in einem Textfeld meldet.

**Ein Datum, das nach UTC gerechnet wird, ist östlich davon das von gestern.**
`new Date().toISOString().slice(0,10)` liefert in Neuseeland zwölf Stunden lang
und in Deutschland zwischen Mitternacht und zwei Uhr den Vortag. Die
Voreinstellung „ab heute" zeigte dann Festivals, die gestern zu Ende gegangen
sind. `FF.heute()` liest jetzt Jahr, Monat und Tag nach der Uhr des Betrachters,
und ein Test sucht in den Skripten der Seite nach `toISOString`. Erlaubt ist es an
einer Stelle, die nur prüft, ob es einen Tag gibt (`gueltigerTag` in
`site/js/wunsch.js`).

**Ein Festival, das gerade läuft, verschwand.** Der Datumsfilter verglich nur
den Beginn; die Vorgabe lautet „ab heute". An einem beliebigen Tag fielen damit
rund hundert laufende Veranstaltungen aus der Liste — sie hatten gestern
angefangen. Jetzt zählt der Zeitraum: Ein Fest ist dabei, solange es noch nicht
vorbei ist. Dieselbe Regel beim Jahrgangsschnitt, sonst hätte der Neujahrstag
jedes Fest verworfen, das über Silvester läuft.

**Ein Ablaufplan als Bandliste legte den Lauf lahm.** Das Muster
`([^()]+?)\s*\(…\)` sucht in einem Text ohne Klammern von jeder Stelle aus bis
zum Ende: 1.000 Uhrzeiten kosteten 3 Sekunden, 4.000 schon 64, 10.000 über
sechs Minuten. Der Namensteil ist jetzt begrenzt, und ohne Klammer im Text
sucht das Muster gar nicht erst — aus 387 Sekunden werden 0,09.

**Kyrillische und griechische Namen gab es nicht.** `fold()` behielt nur
`[a-z0-9]`; von „Мумий Тролль" blieb nichts übrig, der Act galt als namenlos
und fiel aus jedem Lineup. Schlimmer noch: „Ελλάδα Band" schrumpfte auf „band"
und wäre mit jeder anderen so verkürzten Band zusammengefallen. Jetzt bleiben
Buchstaben aller Schriften stehen. Für lateinische Namen ändert sich nichts —
geprüft an allen 40.538 Bandnamen, 17 änderten ihren Schlüssel, jeder davon zum
Besseren.

**Zwei Faltungen, die auseinandergelaufen sind.** Dieselbe Aufgabe, zweimal
umgesetzt: `fold()` im Sammler bildete die Schlüssel, `fold()` im Browser
normalisierte die Suche. Bei jedem achten Bandnamen kamen sie zu
verschiedenen Ergebnissen — wer „2 Engel and Charlie" tippte, fand „2 Engel &
Charlie" nicht, obwohl die Daten beide für dieselbe Band halten. Die Regeln
stehen jetzt auf beiden Seiten gleich; nachgemessen im Browser: 0 Abweichungen
bei 40.538 Bandnamen und 2.781 Orten.

Dazu eine Stelle, die niemandem geschadet hat und trotzdem falsch war:
`alias_kollisionen()` schaltete Kürzel ab, indem es eine Tabelle im Modul
veränderte. Dieselbe Funktion `band_key` antwortete davor und danach
verschieden. Der Vorgang heisst jetzt `alias_abschalten()`, und vor jedem Test
wird die Tabelle zurückgesetzt — sonst hinge ein Testergebnis davon ab, welcher
Test vorher lief.

### Was der erste Serverlauf noch fand

**429 heisst „zu schnell" — und das ist unsere Schuld.** Der erste weltweite
Lauf auf GitHub-Servern verlangte jambase 2.348 Seiten in kurzer Folge ab und
bekam dafür **1.575-mal ein 429**; nur 766 Seiten kamen an. Kein fremdes
Verbot, sondern eigene Ungeduld — und die richtige Antwort darauf ist warten,
nicht lauter fragen.

Der Lauf merkt sich jetzt je Rechner eine Wartezeit. Sie beginnt bei null,
wächst mit jeder Bitte um Ruhe (oder auf den Wert, den ein `Retry-After`
nennt), gilt für alle weiteren Anfragen an denselben Rechner und ist bei acht
Sekunden gedeckelt. Eine Bitte um Ruhe zählt dabei **nicht** als Fehlversuch:
Sonst wären nach drei Bitten die drei regulären Versuche aufgebraucht und die
Seite fiele still heraus.

Nebenbei kam derselbe Lauf bei festivalticker durch: 1.971 Funde, kein
mitgebrachter Stand nötig. Von Dauer war das nicht. Noch am selben Tag
antwortete die Seite wieder mit 403, und für den Serverlauf blieb es dabei.

### Was der Lauf vom 4. Oktober 2026 fand

Der erste vollständige Lauf mit Mindestabstand dauerte **acht Stunden**. 110
Minuten davon gingen bewusst an festivalticker, 3,6 Stunden aber an einen
Fehler in der Bremse: jambase bat nach hundert Seiten einmal um Ruhe, und der
Abrufer nahm die genannte Wartezeit als Takt für den Rest des Laufs — die
übrigen 2.160 Seiten kamen im Abstand von genau sechs Sekunden. Eine
Einzelanfrage beantwortete jambase danach in 0,6 Sekunden. Seither ist ein
`Retry-After` eine Pause für den ganzen Rechner, einmal; der Abstand wächst je
Bitte um eine Sekunde, und vier zugleich abgewiesene Fäden zählen als eine
Bitte.

Und die Quellen warten nicht mehr aufeinander. Nacheinander hatten die übrigen
zehn Rechner während der 110 Minuten bei festivalticker nichts zu tun; jetzt
sammeln alle zugleich, jede in ihrem eigenen Abstand. Rücksicht kostet das
keine, der Abstand gilt je Rechner.

Dazu vier Fehler in den Daten:

* **festivalabroad** hat das Titelformat geändert: „4 Peaks Music Festival –
  Dates to Be Announced | Bend, Unit…". Bei allen 145 Festivals ohne Termin
  stand „Dates to Be Announced | Bend" als Ort in den Daten, fast immer ohne
  Land. Über den Ort findet ein terminloser Eintrag zu seinem datierten — 29
  fanden deshalb nicht zusammen, und 121 dieser Orte gingen als Anfrage an
  Nominatim. Der volle Ort steht im Verweis auf die Länderseite.
* **Zeichensalat** bei 76 Festivals, meist im Lineup: „Nata\x9aa" statt
  „Nataša". Seiten in Windows-1252, gelesen als ISO-8859-1 — Browser behandeln
  beides gleich, `clean()` jetzt auch.
* **Ende vor Anfang**: festivalabroad datierte das NorthSide Festival auf den
  12. bis 6. Juni. Welche Hälfte falsch ist, verrät der Eintrag nicht; ohne
  Termin findet er über Ort und Namen zu dem, den fünf andere Quellen auf den
  4. bis 6. Juni datieren. Vier weitere Funde hatten denselben Widerspruch,
  nur fiel er unter dem Termin anderer Quellen nicht auf.
* **festivalflyer** liefert nichts mehr und ruht (siehe „Die Quellen").

Beim Messen fiel noch Rechenzeit ab: Das Zusammenführen dauerte 15 Sekunden,
davon zwei Drittel für `fold` — 1,2 Millionen Aufrufe für 126.000 verschiedene
Namen. Mit gemerkten Ergebnissen sind es 5 Sekunden, Festival für Festival
dasselbe Ergebnis. Und jambase baut für den einen Verweis, den es von der
Seite braucht, nur noch die Verweise als Baum auf: 40 statt 61 Millisekunden
je Seite.

### Der Neuaufbau im Oktober 2026

Jedes Modul wurde neu geschrieben und gegen den alten Code geprüft, auf genau
denselben Seiten: Beide lasen offline dieselben 24.231 Funde aus dem
Zwischenspeicher, und jeder Unterschied im Ergebnis musste sich als behobener
Fehler erklären lassen. Gefunden hat das:

* **Postleitzahlen im Ort** in jeder Schreibweise, die nicht deutsch ist:
  „BN2 Brighton", „80-873 Gdańsk", „6060-133 Idanha-a-Nova", „1012 AB
  Amsterdam". Der Ort taugte so weder fürs Zusammenführen noch für die Karte.
* **„und weitere"** als Act in 302 Lineups, **Prosa als Künstlerliste** bei
  festival-alarm, eine Jahreszahl oder Wikidata-Kennung als Ort, 85
  festivalabroad-Einträge, deren „offizielle Seite" die eigene war, 1.054
  Adressen mit Zählparametern (`utm_…`), die Spielstätte als Wiederholung des
  Orts, Regionen mit Postleitzahl („QC H2X") statt Städten, „- 2026" im Namen.
* **Die Zusammenführung** — siehe „Wo der genaue Schlüssel zu viel verbindet".

Und schneller wurde, was nicht jeden Tag neu sein muss:

* **`data.js` von 9,8 auf 4,6 MB**, weil Orte und Karte in `geo.js` gezogen
  sind und dort im Speicher bleiben. Dazu fielen Felder weg, die die Seite
  nicht mehr las: die Erdteile und die Höchstwerte der Schieberegler, die es
  seit der Umstellung auf ein Eingabefeld nicht mehr gibt.
* **Unveränderte Schritte laufen nicht.** Ortsverzeichnis und Kartengrenzen
  werden nur gebaut, wenn ihre Dateien fehlen, und mit `--frisch`, also montags;
  Dateien werden nur geschrieben, wenn sich ihr Inhalt geändert hat, und
  App-Symbole nur gezeichnet, wenn es sie nicht gibt.
* **Die Seite rechnet einmal statt sechsmal**: Die Restzahl je Schritt kommt
  aus einem Durchlauf über alle Festivals, Entfernungen werden je Wohnort
  einmal gerechnet und gemerkt.

Gemessen und offen gelassen: Liest ein Lauf alles aus dem Zwischenspeicher,
dauert er gut sieben Minuten, und neun Zehntel davon gehen an den HTML-Parser
von Python (30 ms je Seite bei festivalsunited). Im vollen Lauf fällt das
nicht ins Gewicht: Er wartet vor allem auf die Abstände zwischen den Abrufen —
allein bei festivalticker waren es damals 110 Minuten —, und gelesen wird
nebenher. Das Paket `lxml` würde den Parser etwa dreimal so schnell machen, ist
aber eine zusätzliche Abhängigkeit und müsste gegen alle 24.231 Funde geprüft
werden; es ist deshalb nicht eingebaut.

### Was nachweislich in Ordnung ist

Nicht jede Prüfung findet etwas, und das ist auch ein Ergebnis. Nachgemessen
und ohne Befund:

| Frage | Messung |
|---|---|
| Verlieren vier Fäden Meldungen? | 4 × 500 Einträge → genau 2.000 |
| Merkt der Wächter einen Einbruch? | halbe Ausbeute → alle Quellen gemeldet |
| Stimmen Entfernungen über die Datumsgrenze? | Suva–Honolulu 5.090 km, Auckland–Santiago 9.670 km |
| Hält die Seite 13.500 Festivals aus? | 568 ms Laden, 646 ms für 8.375 Treffer, 63 MB Speicher |
| Passt die Preisvorgabe von 150 € noch? | Median 62,50 €, 82 % der Festivals mit Preis bleiben sichtbar |

## Wenn etwas mittendrin abbricht

Ein Lauf kann jederzeit enden: Stromausfall, geschlossener Deckel, ein
abgebrochener Prozess. Fünf Stellen sind darauf vorbereitet.

* **JSON wird erst daneben geschrieben und dann an seinen Platz gerückt.**
  Ohne das bliebe eine halbe Datei zurück — bei `preis_verlauf.json` wäre die
  ganze beobachtete Preisgeschichte weg, bei `geo.json` rund 2.000 einzeln
  erfragte Koordinaten.
* **Eine unlesbare Datei hält den Lauf nicht auf.** Sie wird als `.kaputt`
  beiseitegelegt, gemeldet und neu aufgebaut, statt jeden weiteren Lauf
  scheitern zu lassen, bis jemand sie von Hand löscht.
* **Was ein Lauf schon hatte, bleibt.** Jede Quelle legt ihren Stand ab,
  sobald sie fertig ist, und das Gedächtnis wird auch nach einem Fehlschlag
  gepackt. Bis Dezember 2026 war nach einem Abbruch alles verloren, was der
  Lauf bis dahin gesammelt hatte.
* **Ein Schritt nebenbei hält die Seite nicht auf.** Gescheitert ist ein Lauf
  nur, wenn das Sammeln oder der Bau der Webseite scheitert. Fallen
  Ortsverzeichnis, Ortskoordinaten, Kartengrenzen oder Tabellen aus, geht die
  Seite trotzdem hinaus, mit deren Ergebnis vom letzten Mal; gemeldet wird der
  Ausfall im Laufbericht, in der Zusammenfassung und im Issue. Bis Dezember 2026
  hätte ein gescheiterter Download der Kartengrenzen genügt, damit Stunden an
  Sammelarbeit eine Woche lang liegen bleiben. Gibt es ein solches Ergebnis noch
  gar nicht, etwa nach einem Neuanfang, bleibt die alte Seite stehen.
* **Der Lauf hat eine Frist.** Auf GitHub wird nach vier Stunden nichts mehr
  abgerufen; der Datenlauf darf 320 Minuten dauern, der ganze Auftrag 350.
  GitHub bricht nach sechs Stunden ab, und davor soll Zeit bleiben, zu sichern,
  zu melden und zu veröffentlichen. Der Kartendienst Nominatim ist davon
  ausgenommen, denn gefragt wird er erst nach dem Sammeln. Für ihn gilt seit
  Dezember 2026 eine eigene Grenze: höchstens 20 Minuten, und vorher ist Schluss,
  sobald er abweist (403 oder 429) oder fünf Orte in Folge ohne Antwort bleiben.
  Vorher hätten hundert offene Orte bei einem Ausfall 107 Minuten gekostet, und
  so lange hätte die Seite gewartet. Was offen bleibt, kommt im nächsten Lauf dran.

Dazu zwei Fälle, in denen ein Ausfall sonst dauerhaft würde: Ein Festival, das
in einem Lauf fehlt, behält seine Preisgeschichte noch zwei Monate — sonst
hätte der Tag, an dem eine Quelle schwieg, den Startpreis von 800 Festivals
vergessen. Diese zwei Monate zählen ab dem letzten Sehen, nicht ab der letzten
Preisänderung: Ein Preis, der ein halbes Jahr gleich bleibt, ist der Normalfall
— gälte sein Alter, fielen genau die Einträge zuerst heraus, die die Frist
schützen soll. Und ein Ort, den der Kartendienst gerade nicht beantwortet, gilt
nicht als „unbekannt": Nur eine echte Fehlanzeige kommt in den Cache, ein
Ausfall wird im nächsten Lauf erneut gefragt.

## Bekannte Grenzen

- **Die Seite wiegt beim ersten Besuch 3,5 MB** (gepackt; 10 MB roh): 1,4 MB
  Festivals, die mit jedem Lauf neu kommen, 1,9 MB Orte und Karte, die bleiben,
  und 0,2 MB für Seite, Stile und Skripte.
  Das ist der Preis dafür, dass alles ohne Server läuft: 13.950 Festivals,
  50.810 Acts, 116.653 Orte. Danach lädt ein Besuch nur noch die
  Festivaldatei; unterwegs beim ersten Mal ist es trotzdem viel.
- **Postleitzahlen kennt die Seite aus 120 Ländern**, so viele führt GeoNames.
  Für China, Nigeria, Ägypten, Saudi-Arabien und die übrigen gilt der
  Ortsname, für Brasilien und Argentinien nur der grobe Bereich: GeoNames
  führt dort je Stadt einen Code, nicht die Straßenzüge. Mehrdeutige reine
  Zahlen („06000" gibt es in acht Ländern) entscheidet die Sprache des
  Browsers, sonst das Alphabet — mit Hinweis auf die anderen. Die Einzelseite
  für claude.ai kennt nur DE/AT/CH und Orte ab 15.000 Einwohnern; die großen
  Verzeichnisse lägen dort nur unnötig im Gewicht.
- **3.938 Festivals haben keinen Termin.** Sie kommen aus festivism und aus
  den festivalabroad-Seiten, deren nächste Ausgabe noch nicht feststeht. Seit
  Weihnachten 2026 stehen dazu rund 1.000 Ankündigungen da, die bis dahin in
  vergangenen Ausgaben verschwanden, viele davon von festivalsunited für 2027.
  Voreingestellt sind sie ausgeblendet; der Schalter „Festivals ohne Termin
  mitzeigen" holt sie herein.
- **Kennt nur wannafest ein mehrtägiges Fest, fehlt mitunter ein Tag.** Die
  Quelle führt die Tage einzeln und nicht immer alle. Sobald eine zweite einen
  Termin nennt, gilt deren Angabe.
- **Lineups gibt es für 4.328 Festivals**, überwiegend aus festivalsunited und
  festivalhopper, seit Ende Dezember 2026 auch aus wannafest. Der Bandschritt
  sagt, von wie vielen der gerade übrigen keines bekannt ist. festivalabroad hat
  10.000 Künstlerseiten, die Auftritte nennen könnten — in einer Stichprobe von
  acht hatte genau eine einen Eintrag. 10.000 Abrufe für schätzungsweise 1.500
  Zeilen wären der Quelle gegenüber unverhältnismäßig.

- festivalticker zeigt für vergangene Jahrgänge nur je 40 Einträge; mehr gibt
  die Seite nicht her.
- Bei 250 Festivals nennt die Quelle nur die letzte Ausgabe, der nächste
  Termin ist offen. Das Feld `Hinweis` sagt das und nennt ihr Datum.
- Zwei festivalticker-Seiten reihen Bandnamen ohne jeden Trenner aneinander.
  Sie bleiben ohne Lineup: Eine Aufteilung nach Leerzeichen würde raten und aus
  „Nebula Allstars" die Band „Nebula" machen. Erfundene Bandnamen wären
  schlimmer als fehlende.
- Bei reinen Akronymen kann die Mehrheitsregel danebengreifen (`GANS` → `Gans`).
- Die Geokodierung fragt zuerst mit dem Land aus der Quelle. Fehlt es, sucht
  sie weltweit — und dann kann „Newark" in New Jersey statt in England landen.
  Das Ortsverzeichnis fängt den Normalfall vorher ab; offen bleiben nur wenige
  Orte je Lauf.
- Gibt es einen Ort im selben Land mehrmals und nennt die Quelle weder
  Postleitzahl noch Koordinate, steht das Festival im größten dieses Namens.
  Und bei 36 kommenden Festivals liegt der Punkt der Quellseite mehr als 40
  Kilometer neben dem gewählten, ohne dass eine dritte Angabe entscheidet; dort
  bleibt es beim gewählten.
- Bei 25 kommenden Festivals nennt die offizielle Adresse ein vergangenes Jahr,
  und eine bessere ist nicht bekannt. Sie bleibt stehen, weil die Karte sonst gar
  keine hätte.
- Ein kompletter Archivlauf (`--since 2006`) erzeugt über 23.000 Abrufe und
  eine Datei, die für die Veröffentlichung zu groß wird. Vergangene Jahrgänge
  filtert die Webseite ohnehin heraus.

## Quellen und Lizenzen der Fremddaten

Die Koordinaten der Festivals stammen gut zur Hälfte aus dem Orts- und
Postleitzahlenverzeichnis von [GeoNames](https://www.geonames.org) (CC BY 4.0,
verdichtet und gerundet), zu einem Viertel von
[OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL) und zu einem
Fünftel aus den Verzeichnissen selbst. Die Wohnortsuche nutzt GeoNames und fragt
OpenStreetMap nur, wenn dort nichts passt. Landesgrenzen von
[Natural Earth](https://www.naturalearthdata.com) (gemeinfrei), Schrift Anton
(SIL Open Font License 1.1). Festival- und Lineup-Daten stammen von den oben
genannten Verzeichnissen.
