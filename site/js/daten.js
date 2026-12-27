/* Die Daten und was sich unmittelbar aus ihnen ergibt.

   data.js setzt window.DATA; hier bekommt sie Namen für ihre Spalten und ein
   paar Register, die jede spätere Frage schnell beantworten. Alles Weitere
   hängt an FF — dem einen Namensraum, über den sich die Teile finden.

   Die Geodaten (Ortsverzeichnis, Postleitzahlen, Kartenumrisse) stehen in
   geo.js. Sie ändern sich fast nie und kommen erst nach dem ersten Bild —
   als geo.js?v=<Stand>, damit Browser und Service Worker sie behalten. */

window.FF = window.FF || {};

(() => {
  'use strict';

  const D = window.DATA;

  /* data.js ist mehrere Megabyte groß. Bleibt sie unterwegs hängen, sagt die
     Seite das, statt still leer zu bleiben. */
  if (!D || !Array.isArray(D.festivals)) {
    FF.keineDaten = true;
    const sagen = () => {
      const hinweis = document.createElement('p');
      hinweis.className = 'hint err';
      hinweis.style.margin = '2rem';
      hinweis.textContent = FF.t ? FF.t('app.noData')
        : 'Die Festivaldaten konnten nicht geladen werden. Bitte neu laden.';
      (document.querySelector('main') || document.body).prepend(hinweis);
    };
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', sagen);
    } else {
      sagen();
    }
    return;
  }

  /* Spaltennummern einer Festivalzeile — dieselbe Reihenfolge steht in
     festivalfinder/ausgabe/daten_js.py. Neue Spalten nur hinten: Neuer Code
     kann auf Daten vom letzten Lauf treffen, und dort fehlt die Spalte — sie
     heißt dann „keine Angabe" (`== null`). */
  const SPALTE = {
    NAME: 0, VON: 1, BIS: 2, STADT: 3, LAND: 4, ORT: 5,
    EUR: 6, PREIS: 7, WEB: 8, LAT: 9, LON: 10, LINEUP: 11,
    HINWEIS: 12, ABGESAGT: 13, GENRES: 14, PREIS_START: 15, BESUCHER: 16,
    EINZELN: 17,
  };

  const F = D.festivals;
  const BANDS = D.bands;
  const GENRES = D.genres || [];

  // Lineups als Set: „spielt Band X hier?" fällt beim Filtern ständig an
  const acts = F.map((r) => new Set(r[SPALTE.LINEUP]));
  /* „Cloudy b2b Ki/Ki" steht im Lineup als ein Auftritt und zählt einmal, auf
     der Karte und beim Vergleich zweier Festivals. Wer daran teilnimmt, steht in
     EINZELN: `sets` kennt auch ihn, damit die Bandsuche ihn findet. */
  const einzeln = (r) => r[SPALTE.EINZELN] || [];
  const sets = F.map((r, i) => (einzeln(r).length
    ? new Set([...r[SPALTE.LINEUP], ...einzeln(r)]) : acts[i]));

  // Wie oft jede Band und jedes Genre vorkommt — gezählt nur im gewählten
  // Zeitraum, von `FF.zaehlen()` in zustand.js, sobald er sich ändert.
  const bandFreq = new Int32Array(BANDS.length);
  const genreFreq = new Int32Array(GENRES.length);

  /* ---------------- Seit wann wir was kennen ----------------
     `D.neu` zählt in Tagen ab `beginn`. Tag 0 ist der Anfangsbestand und nie
     neu; ein Festival, das fehlt, war von Anfang an da. Gemerkte Suchen und
     die Marken an den Karten lesen dieselben Register. */
  const NEU = D.neu || { beginn: '', feste: [], bands: [] };
  const festSeit = new Map(NEU.feste);              // Zeile → Tag
  const bandSeit = new Map();                       // Zeile → [[Band, Tag], …]
  for (const [i, b, tag] of NEU.bands) {
    // Die Marke „Lineup +1" meint den Auftritt; NEU.bands nennt beide
    if (einzeln(F[i]).includes(b)) continue;
    if (!bandSeit.has(i)) bandSeit.set(i, []);
    bandSeit.get(i).push([b, tag]);
  }
  const TAG_MS = 86400000;
  const beginnMs = () => Date.parse(NEU.beginn + 'T00:00:00Z');

  /** Ein Datum als Tagesnummer seit dem Beginn der Aufzeichnung. Vor dem
      Beginn gibt es nichts zu melden: Was damals schon dastand, ist keine
      Neuigkeit, sondern der Anfangsbestand. */
  function tagNr(iso) {
    if (!NEU.beginn || !iso) return 0;
    return Math.max(0, Math.round((Date.parse(iso + 'T00:00:00Z') - beginnMs()) / TAG_MS));
  }

  /** Zurück: Tagesnummer → „2026-12-14". Gerechnet wird durchweg in UTC,
      Hin- und Rückweg, damit kein Tag verrutscht. */
  function tagIso(nr) {
    const d = new Date(beginnMs() + nr * TAG_MS);
    const zwei = (n) => String(n).padStart(2, '0');
    return `${d.getUTCFullYear()}-${zwei(d.getUTCMonth() + 1)}-${zwei(d.getUTCDate())}`;
  }

  /* ---------------- Geodaten ----------------
     Einmal angefordert, von allen geteilt. Als <script> statt fetch(), damit
     es auch per Doppelklick (file://) geht — dort kennt ein Dateipfad keinen
     Abfrageteil, deshalb notfalls ein zweiter Versuch ohne Kennung. Kommt gar
     nichts, gibt es null: Die Karte zeichnet dann ohne Umrisse, die
     Wohnortsuche sagt, dass ihr Verzeichnis fehlt. Gemerkt wird der
     Fehlschlag nicht, der nächste Aufruf lädt neu — ein kurzer Aussetzer
     beim Vorladen legte sonst die Suche bis zum Neuladen der Seite lahm. */
  let geoVersprechen = null;

  function geo() {
    if (window.GEO) return Promise.resolve(window.GEO);
    if (geoVersprechen) return geoVersprechen;
    const stand = (D.versionen || {}).geo;
    geoVersprechen = new Promise((fertig) => {
      const laden = (src, sonst) => {
        const s = document.createElement('script');
        s.src = src;
        s.onload = () => fertig(window.GEO || null);
        s.onerror = sonst;
        document.head.append(s);
      };
      const ohne = () => laden('geo.js', () => fertig(null));
      if (stand) laden(`geo.js?v=${stand}`, ohne); else ohne();
    }).then((inhalt) => {
      if (!inhalt) geoVersprechen = null;
      return inhalt;
    });
    return geoVersprechen;
  }

  Object.assign(FF, {
    D, F, BANDS, GENRES, SPALTE, acts, sets, bandFreq, genreFreq, geo,
    NEU, festSeit, bandSeit, tagNr, tagIso,
    $: (id) => document.getElementById(id),
  });
})();
