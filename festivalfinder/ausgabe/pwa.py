"""Macht die Seite installierbar (Progressive Web App).

Manifest, App-Symbole und Service Worker. Damit lässt sich die Seite unter
Android und iOS auf den Startbildschirm legen; sie startet dann ohne
Browserleiste, und die Daten liegen offline vor. Wirksam nur bei eigener
Auslieferung über HTTPS — in der eingebetteten Einzelseite sperrt die
Sicherheitsrichtlinie den Service Worker.

Die Symbole liegen versioniert in `site/icons/`; gezeichnet werden sie nur,
wenn eines fehlt. Pillow braucht deshalb nur, wer sie neu zeichnen will.
"""

import hashlib
import json
from pathlib import Path

from ..pfade import SITE, schreib_text
from .seitenteile import vorrat

ICONS = SITE / "icons"
GROESSEN = [192, 512]

ROT = (226, 35, 26)
GELB = (255, 183, 3)
DUNKEL = (11, 11, 13)


def symbol(px: int, maskierbar: bool):
    """Blitz auf dunklem Grund — dasselbe Zeichen wie im Seitenkopf."""
    from PIL import Image, ImageDraw

    bild = Image.new("RGBA", (px, px), DUNKEL + (255,))
    d = ImageDraw.Draw(bild)
    # Bei maskierbaren Symbolen schneiden die Systeme außen rund 10 % weg
    rand = px * (0.18 if maskierbar else 0.10)
    innen = px - 2 * rand
    d.ellipse([rand * 0.55, rand * 0.55, px - rand * 0.55, px - rand * 0.55],
              outline=ROT, width=max(2, int(px * 0.035)))
    punkte = [(0.56, 0.06), (0.24, 0.54), (0.45, 0.54), (0.36, 0.94),
              (0.74, 0.42), (0.52, 0.42), (0.62, 0.06)]
    d.polygon([(rand + x * innen, rand + y * innen) for x, y in punkte], fill=GELB)
    return bild


def symbole(neu: bool = False) -> list[dict]:
    """Die Symbole fürs Manifest; gezeichnet wird nur, was fehlt (oder alle mit `neu`)."""
    ICONS.mkdir(parents=True, exist_ok=True)
    eintraege = []
    for px in GROESSEN:
        for maskierbar in (False, True):
            name = f"icon-{px}{'-maskable' if maskierbar else ''}.png"
            if neu or not (ICONS / name).exists():
                symbol(px, maskierbar).save(ICONS / name, optimize=True)
            eintraege.append({"src": f"icons/{name}", "sizes": f"{px}x{px}",
                              "type": "image/png",
                              "purpose": "maskable" if maskierbar else "any"})
    return eintraege


#: Die Festivaldaten: als einzige Datei der Seite erst übers Netz
DATEN = ["./data.js"]

# Drei Arten von Dateien, drei Wege:
#
# * Mit Kennung (`geo.js?v=…`): Der Inhalt ändert sich nie, nur die Kennung.
#   Also aus dem Speicher, ohne Netz. Das sind die Geodaten — vorher lud jeder
#   Besucher sie nach jedem täglichen Lauf neu, weil der ganze Speicher am
#   Datenstand hing.
# * Die Festivaldaten (`data.js`): erst das Netz, damit neue Festivals
#   ankommen, aber mit Frist. Im schlechten Mobilfunknetz erscheint nach 2,5
#   Sekunden der gespeicherte Stand, während der Abruf im Hintergrund
#   weiterläuft.
# * Die Hülle — Seite, Stile, Skripte, Rechtstexte: nur als Ganzes. Bis
#   Dezember 2026 lief sie den Weg der Festivaldaten, Datei für Datei. Nach
#   einer Änderung am Code kam dann, was das Netz binnen 2,5 Sekunden schaffte,
#   neu und der Rest alt aus dem Speicher; der Browser selbst hielt Dateien
#   außerdem bis zu zehn Minuten in alter Fassung vor. Rief ein neues Skript
#   eine Funktion, die es im alten noch nicht gab, brach die Seite ab. Jetzt
#   steht im Namen des Speichers eine Prüfsumme über die ganze Hülle: Ändert
#   sich ein Byte, kommt ein neuer Service Worker, lädt sie vollständig in
#   einen eigenen Speicher und übernimmt erst dann. Bis dahin gilt die alte,
#   auch sie vollständig. Kommt eine Datei nicht an, übernimmt er gar nicht.
#
# Der Service Worker selbst ändert sich also mit der Dateiliste und mit dem
# Code — nicht mit dem Datenstand.
SW = """/* erzeugt von festivalfinder/ausgabe/pwa.py */
const CACHE = 'festival-finder-__HUELLE__';
const VORRAT = __VORRAT__;
// Nur bei Bedarf geholt (Ortsverzeichnis, Postleitzahlen der Welt) — aber
// beim Aufräumen behalten, solange ihr Stand gilt.
const NACHLADEN = __NACHLADEN__;
const DATEN = __DATEN__;
const FRIST = 2500;
const adresse = (url) => new URL(url, self.location).href;
const versioniert = (url) => new URL(url, self.location).searchParams.has('v');
const IST_DATEN = new Set(DATEN.map(adresse));
// Seite, Stile, Skripte: kommen nur zusammen, aus diesem einen Speicher
const HUELLE = new Set(VORRAT.filter((u) => !versioniert(u)).map(adresse)
  .filter((u) => !IST_DATEN.has(u)));

// Alles oder nichts: Kommt eine Datei der Hülle nicht an, scheitert die
// Installation. Dann liefert der bisherige Service Worker seine vollständige
// Hülle weiter aus, und der Browser versucht es beim nächsten Besuch noch
// einmal. Bis Weihnachten 2026 übernahm auch eine lückenhafte: Riss unterwegs
// ein einziges Skript ab, startete die App danach nicht mehr.
async function huelleLaden() {
  const c = await caches.open(CACHE);
  for (const url of [...VORRAT, ...NACHLADEN]) {
    try {
      // Was sich unter seiner Adresse nie ändert, und die Festivaldaten, die
      // ohnehin zuerst übers Netz gehen, kommen aus dem bisherigen Speicher
      // mit, statt Megabytes neu zu laden.
      const bisher = (versioniert(url) || IST_DATEN.has(adresse(url))) && await caches.match(url);
      if (bisher) await c.put(url, bisher);
      // Zum Nachladen erst, wenn jemand sie braucht. Alles andere fragt beim
      // Server nach, denn der Browser hielte eine geänderte Datei noch
      // minutenlang in alter Fassung bereit. Ist nichts neu, nimmt er bei 304,
      // was er schon hat: Beim ersten Besuch hat die Seite alles eben geladen,
      // und mit 'reload' kamen alle 3,5 MB noch ein zweites Mal.
      else if (!NACHLADEN.includes(url)) await c.add(new Request(url, { cache: 'no-cache' }));
    } catch (grund) {
      // Nur die großen Ortsdaten sind verzichtbar: Sie kommen, wenn sie
      // jemand braucht, und die Seite läuft auch ohne sie.
      if (!versioniert(url)) throw grund;
    }
  }
}

self.addEventListener('install', (e) => {
  e.waitUntil(huelleLaden().then(() => self.skipWaiting()));
});

// Die Adresse github.io/festival-finder/ teilt sich den Rechnernamen mit jedem
// anderen Projekt des Kontos, und damit auch die Speicher. Geräumt werden nur
// eigene; bis Mitte Dezember 2026 hieß der eine schlicht 'festival-finder'.
const eigener = (name) => /^festival-finder(-|$)/.test(name);

self.addEventListener('activate', (e) => {
  const behalten = new Set([...VORRAT, ...NACHLADEN].map((u) => new URL(u, self.location).href));
  e.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (eigener(name) && name !== CACHE) await caches.delete(name);
    }
    const c = await caches.open(CACHE);
    for (const anfrage of await c.keys()) {
      // Abgelöste Stände der versionierten Dateien räumen
      if (versioniert(anfrage.url) && !behalten.has(anfrage.url)) await c.delete(anfrage);
    }
    await self.clients.claim();
  })());
});

// Unter welcher Adresse etwas im Speicher liegt. Was hinter der Raute steht,
// gehört nicht dazu: Dort trägt ein geteilter Link die Suche samt Wohnort. Bis
// Weihnachten 2026 blieb er so im Speicher liegen, und die Seite kam übers Netz
// statt mit der übrigen Hülle. Beim Aufruf einer Seite fällt auch der
// Abfrageteil weg: Sie liest ihn nicht, und andere hängen dort Kennungen an.
function ablage(anfrage) {
  const url = new URL(anfrage.url);
  url.hash = '';
  if (anfrage.mode === 'navigate') url.search = '';
  return url.href;
}

async function ausliefern(anfrage, nebenher) {
  const speicher = await caches.open(CACHE);
  const ort = ablage(anfrage);
  const abgelegt = await speicher.match(ort);
  // Versioniertes ändert sich nie, die Hülle nur mit einem neuen Service Worker
  if (abgelegt && (versioniert(ort) || HUELLE.has(ort))) return abgelegt;
  // Am Zwischenspeicher des Browsers vorbei: GitHub Pages erlaubt ihm zehn
  // Minuten, und so lange käme sonst die alte data.js zurück. Ist nichts neu,
  // antwortet der Server knapp mit 304.
  const ausDemNetz = fetch(anfrage, { cache: 'no-cache' }).then(async (res) => {
    if (res && res.ok) await speicher.put(ort, res.clone()).catch(() => {});
    return res;
  });
  // Nach der Frist läuft der Abruf weiter und legt ab, was kommt — der
  // Service Worker bleibt dafür wach, bis er fertig ist.
  nebenher(ausDemNetz.catch(() => {}));
  // Eine Seite, die nicht im Speicher liegt, ersetzt ohne Netz die Startseite.
  // Ein Skript nie: An „<!doctype html>" bricht der Browser es ab, und er
  // behält die falsche Datei noch, wenn das Netz längst wieder da ist.
  if (!abgelegt) {
    return anfrage.mode === 'navigate'
      ? ausDemNetz.catch(() => speicher.match('./index.html')) : ausDemNetz;
  }
  return Promise.race([
    ausDemNetz.catch(() => abgelegt),
    new Promise((fertig) => setTimeout(() => fertig(abgelegt), FRIST)),
  ]);
}

// Nur eigene Dateien: Fremde Server fragt die Seite nur bei der Ortssuche, und
// da steht die Eingabe in der Adresse - die gehört nicht in den Speicher.
self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  if (new URL(e.request.url).origin !== self.location.origin) return;
  // Bis Dezember 2026 hielt waitUntil nur bis zur Antwort, also höchstens bis
  // zur Frist: Danach durfte der Browser den Service Worker beenden, und die
  // neue data.js kam nie im Speicher an.
  let nebenher;
  e.waitUntil(new Promise((fertig) => { nebenher = fertig; }));
  const antwort = ausliefern(e.request, nebenher);
  antwort.finally(() => nebenher()).catch(() => {});   // ohne Abruf: nichts abzuwarten
  e.respondWith(antwort);
});
"""


def bauen(versionen: dict[str, str] | None = None) -> dict:
    """Manifest und Service Worker schreiben, fehlende Symbole zeichnen."""
    manifest = {
        "name": "Festival Finder — Lineup-Abgleich weltweit",
        "short_name": "Festival Finder",
        "description": "Festivals weltweit finden: Wohnort, Zeitraum, "
                       "Entfernung, Preis, Größe, Bands, Genre.",
        "start_url": "./index.html",
        "scope": "./",
        "display": "standalone",
        "orientation": "any",
        "background_color": "#0b0b0d",
        "theme_color": "#e2231a",
        "lang": "de",
        "categories": ["music", "travel", "events"],
        "icons": symbole(),
    }
    schreib_text(SITE / "manifest.webmanifest",
                 json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    versionen = versionen or {}
    liste = vorrat()
    if versionen.get("geo"):
        liste.append(f"./geo.js?v={versionen['geo']}")
    nachladen = [f"./{name}.js?v={versionen[name]}" for name in ("orte", "plz")
                 if versionen.get(name)]
    huelle = kennung([SITE / d for d in huellendateien(liste)])
    schreib_text(SITE / "sw.js", service_worker(liste, nachladen, huelle))
    return {"vorrat": liste, "nachladen": nachladen, "huelle": huelle}


def huellendateien(liste: list[str]) -> list[str]:
    """Die Dateien der Hülle: alles im Vorrat außer den Festivaldaten und den
    Dateien mit Stand im Namen. `./` ist `index.html` und zählt einmal."""
    return [u[2:] for u in liste
            if u.startswith("./") and u != "./" and "?" not in u and u not in DATEN]


def kennung(dateien: list[Path]) -> str:
    """Prüfsumme über Namen und Inhalt der Dateien, in ihrer Reihenfolge.
    Eine fehlende Datei zählt als leer — der Bau soll an ihr nicht scheitern,
    die Seite merkt es ohnehin."""
    summe = hashlib.sha1()
    for datei in dateien:
        summe.update(datei.name.encode() + b"\0")
        summe.update((datei.read_bytes() if datei.exists() else b"") + b"\0")
    return summe.hexdigest()[:12]


def service_worker(liste: list[str], nachladen: list[str], huelle: str) -> str:
    return (SW.replace("__HUELLE__", huelle)
              .replace("__VORRAT__", json.dumps(liste, indent=1))
              .replace("__NACHLADEN__", json.dumps(nachladen, indent=1))
              .replace("__DATEN__", json.dumps(DATEN)))
