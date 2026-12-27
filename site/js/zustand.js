/* Was eingestellt ist — und was daraus folgt.

   Je Schritt ein Block. `an` sagt, ob dieser Schritt filtert; `antwort`, ob
   die Frage beantwortet ist. Eine unbeantwortete Frage sperrt die nächste,
   eine mit „Nein" beantwortete nicht.

   Dazu je Schritt eine Prüfung. `auswerten()` geht die Festivals einmal durch
   und zählt dabei, wie viele nach jedem Schritt übrig sind — früher lief
   dafür je sichtbarem Schritt ein eigener Durchgang über alle Festivals, bei
   jedem Tastendruck sechs. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { D, F, SPALTE, sets } = FF;

  const KETTE = ['ort', 'zeit', 'entfernung', 'preis', 'groesse', 'bands', 'genre'];

  const state = {
    antwort: {},                 // schritt -> true, sobald beantwortet
    offen: 'ort',                // welcher Schritt gerade aufgeklappt ist

    home: null,                  // {lat, lon, label, land}
    zeit: { von: '', bis: '', minDate: '', ohneTermin: false, abgesagte: false },
    // Nur eine Obergrenze, kein Bereich: „ab 300 km" sucht niemand.
    entfernung: { an: false, bis: null, ohneKoordinate: false },
    preis: { an: false, bis: null, waehrung: 'EUR', gewaehlt: false, ohnePreis: true },
    groesse: { an: false, stufen: [], ohneAngabe: true },     // stufen: 'klein' …
    bands: { an: false, auswahl: new Map() },   // bandIndex -> Gewicht (1 oder 2)
    genre: { an: false, auswahl: new Set(), ohneGenre: false },

    karte: false,
    sortierung: null,            // null = noch nicht gewählt, es gilt die Vorgabe
  };

  /* ---------------- Währung ----------------
     Grenzen in der eigenen Währung; verglichen wird in Euro, denn die Daten
     führen einen umgerechneten Eurobetrag. */

  const KURSE = D.kurse || { EUR: 1 };
  const ZEICHEN = { EUR: '€', CHF: 'CHF', GBP: '£', USD: '$', DKK: 'kr.',
                    SEK: 'kr', NOK: 'kr', PLN: 'zł', CZK: 'Kč', HUF: 'Ft' };

  const nachEuro = (betrag, waehrung) =>
    betrag * (KURSE[waehrung || state.preis.waehrung] || 1);

  function waehrungFuerLand(land) {
    const gefunden = (D.waehrungLand || {})[land];
    return gefunden && KURSE[gefunden] ? gefunden : 'EUR';
  }

  /* ---------------- Größe ----------------
     Drei Stufen nach der Besucherzahl, die eine Quelle nennt — „gemütlich
     oder riesig", nicht mehr: Manche Veranstalter zählen einen Tag, manche
     alle zusammen. Die Grenzen gelten einschließlich, denn die Quellen nennen
     runde Zahlen: 5.000 Besucher sind klein, 20.000 mittel. */

  //: Höchstens so viele Besucher hat ein kleines, ein mittleres Festival
  const GROESSE = { klein: 5000, mittel: 20000 };
  const GROESSEN = ['klein', 'mittel', 'gross'];

  /** 'klein', 'mittel', 'gross' — oder null ohne Besucherzahl. Daten vom
      letzten Lauf kennen die Spalte noch nicht; dann steht dort nichts. */
  function groessenstufe(besucher) {
    if (besucher == null) return null;
    if (besucher <= GROESSE.klein) return 'klein';
    return besucher <= GROESSE.mittel ? 'mittel' : 'gross';
  }

  /** Filtert die Größe überhaupt? Ohne gewählte Stufe nicht — dann wirkt
      höchstens der Haken für Festivals ohne Angabe. */
  const nachGroesse = (s) => !!(s.groesse && s.groesse.an && s.groesse.stufen.length);

  /* ---------------- Entfernung ----------------
     Für den eingestellten Wohnort einmal je Festival gerechnet und gemerkt:
     Jede Änderung an Preis oder Genre zeichnete sonst 13.000 Luftlinien neu. */

  function luftlinie(aLat, aLon, bLat, bLon) {
    const R = 6371, rad = Math.PI / 180;
    const dLat = (bLat - aLat) * rad, dLon = (bLon - aLon) * rad;
    const s = Math.sin(dLat / 2) ** 2 +
      Math.cos(aLat * rad) * Math.cos(bLat * rad) * Math.sin(dLon / 2) ** 2;
    return Math.round(2 * R * Math.asin(Math.sqrt(s)));
  }

  const abstaende = new Float64Array(F.length);
  let abstaendeFuer = null;

  function entfernungVon(row, heim, i) {
    const h = heim === undefined ? state.home : heim;
    if (!h || row[SPALTE.LAT] == null) return null;
    if (i == null || h !== state.home) {
      return luftlinie(h.lat, h.lon, row[SPALTE.LAT], row[SPALTE.LON]);
    }
    if (abstaendeFuer !== h) {
      for (let k = 0; k < F.length; k++) {
        const r = F[k];
        abstaende[k] = r[SPALTE.LAT] == null ? NaN
          : luftlinie(h.lat, h.lon, r[SPALTE.LAT], r[SPALTE.LON]);
      }
      abstaendeFuer = h;
    }
    return abstaende[i];
  }

  /* ---------------- Prüfungen je Schritt ----------------
     Jede bekommt den Filter als erstes Argument, statt ihn aus `state` zu
     holen: Eine gemerkte Suche ist derselbe Filter, nur nicht der gerade
     eingestellte, und wird mit denselben Regeln geprüft. */

  const PRUEFUNG = {
    // Der Wohnort filtert nicht, er misst nur.
    ort: () => true,

    zeit(s, row) {
      if (row[SPALTE.ABGESAGT] && !s.zeit.abgesagte) return false;
      if (!row[SPALTE.VON]) return s.zeit.ohneTermin;
      // Der Zeitraum zählt, nicht der Beginn: Wer gestern anfing und bis
      // Sonntag läuft, ist heute noch zu erreichen.
      if (s.zeit.von && (row[SPALTE.BIS] || row[SPALTE.VON]) < s.zeit.von) return false;
      return !(s.zeit.bis && row[SPALTE.VON] > s.zeit.bis);
    },

    entfernung(s, row, i) {
      const e = s.entfernung;
      if (!e.an || !s.home) return true;
      const d = entfernungVon(row, s.home, i);
      if (d === null) return e.ohneKoordinate;
      return e.bis === null || d <= e.bis;
    },

    preis(s, row) {
      const p = s.preis;
      if (!p.an) return true;
      const wert = row[SPALTE.EUR];
      if (wert === null) return p.ohnePreis;
      return p.bis === null || wert <= nachEuro(p.bis, p.waehrung);
    },

    // Wie beim Preis: Ohne Besucherzahl bleibt ein Festival, wenn man es
    // mitzeigen lässt — in der Liste steht es dann hinter denen mit Zahl.
    groesse(s, row) {
      const g = s.groesse;
      if (!g || !g.an) return true;
      const stufe = groessenstufe(row[SPALTE.BESUCHER]);
      if (stufe === null) return g.ohneAngabe;
      return !g.stufen.length || g.stufen.includes(stufe);
    },

    // Eine ausgewählte Band genügt: Wer fünf nennt, sucht jedes Festival, auf
    // dem eine davon spielt — nicht das eine, auf dem alle fünf spielen.
    bands(s, row, i) {
      if (!s.bands.an || !s.bands.auswahl.size) return true;
      const drin = i == null ? new Set(row[SPALTE.LINEUP] || []) : sets[i];
      for (const b of s.bands.auswahl.keys()) if (drin.has(b)) return true;
      return false;
    },

    genre(s, row) {
      if (!s.genre.an || !s.genre.auswahl.size) return true;
      const eigene = row[SPALTE.GENRES] || [];
      if (!eigene.length) return s.genre.ohneGenre;
      return eigene.some((g) => s.genre.auswahl.has(g));
    },
  };

  const PRUEFUNGEN = KETTE.map((n) => PRUEFUNG[n]);

  /* ---------------- Was vorbei ist ----------------
     Der Bestand führt vergangene Ausgaben 500 Tage lang. Zu sehen sind sie nur,
     wenn der Zeitraum so weit zurückreicht; eine Suche nach vorn soll von
     ihnen nichts merken, auch an keiner Zahl. Über alle gezählt, stünde bei
     einer Band „12 Festivals", von denen acht vorbei sind, und die Bandliste
     ordnete nach Festen, die keine Suche nach vorn mehr findet. */

  const HEUTE = FF.heute();

  /** Ist das Fest vor `tag` zu Ende gegangen? Ohne Termin nie. */
  const vorbei = (row, tag = HEUTE) =>
    !!row[SPALTE.VON] && (row[SPALTE.BIS] || row[SPALTE.VON]) < tag;

  /** Zählt das Fest überhaupt mit? Nicht, wenn es vor dem Beginn des
      Zeitraums vorbei war — oder vor heute, wenn der Zeitraum erst später
      beginnt: Ein späterer Beginn ist ein Filter wie jeder andere. */
  function imBlick(row) {
    const von = state.zeit.von;
    return !von || !vorbei(row, von < HEUTE ? von : HEUTE);
  }

  /** Wie oft jede Band und jedes Genre im gewählten Zeitraum vorkommt.
      Gezählt wird neu, sobald sich der Zeitraum ändert; die Antwort sagt, ob
      das geschah. */
  /* „Neu" für alle: was die letzten beiden wöchentlichen Läufe gebracht haben,
     als Marke an der Karte und für „Neueste zuerst". Sieben Tage verpassten,
     wer nur alle zwei Wochen vorbeischaut. Vergangenes trägt keine Marke —
     auch dann nicht, wenn eine Quelle es nach dem Fest erst nachträgt. */
  //: So viele Tage gilt ein Festival oder eine Band im Lineup als neu
  const NEU_TAGE = 14;
  const NEU_AB = Math.max(0, FF.tagNr(HEUTE) - NEU_TAGE);

  /** Was an Festival i neu ist: es selbst ({fest: Tag}) oder Bands im
      Lineup ({bands: [[Band, Tag], …]}) — sonst null. */
  function neuheit(i) {
    if (!FF.NEU.beginn || vorbei(F[i])) return null;
    const fest = FF.festSeit.get(i);
    if (fest > NEU_AB) return { fest, bands: [] };
    const bands = (FF.bandSeit.get(i) || []).filter(([, tag]) => tag > NEU_AB);
    return bands.length ? { fest: null, bands } : null;
  }

  /** Der jüngste Zugang eines Festivals: es selbst oder eine Band im Lineup. */
  function zuletzt(i) {
    let tag = FF.festSeit.get(i) || 0;
    for (const [, t] of FF.bandSeit.get(i) || []) if (t > tag) tag = t;
    return tag;
  }

  const { bandFreq, genreFreq } = FF;
  let gezaehltFuer = null;

  function zaehlen() {
    const z = state.zeit;
    const fuer = [z.von, z.bis, z.ohneTermin, z.abgesagte].join('|');
    if (fuer === gezaehltFuer) return false;
    gezaehltFuer = fuer;
    bandFreq.fill(0);
    genreFreq.fill(0);
    for (const [i, r] of F.entries()) {
      if (!PRUEFUNG.zeit(state, r)) continue;
      for (const b of sets[i]) bandFreq[b]++;
      for (const g of (r[SPALTE.GENRES] || [])) genreFreq[g]++;
    }
    return true;
  }

  /** Ein Durchgang: wie viele im Blick sind und nach jedem Schritt übrig
      bleiben, und welche Zeilen alle überstehen. */
  function auswerten() {
    const rest = new Array(KETTE.length).fill(0);
    const treffer = [];
    let gesamt = 0;
    for (let i = 0; i < F.length; i++) {
      if (!imBlick(F[i])) continue;
      gesamt++;
      let k = 0;
      while (k < PRUEFUNGEN.length && PRUEFUNGEN[k](state, F[i], i)) rest[k++]++;
      if (k === PRUEFUNGEN.length) treffer.push(i);
    }
    return { rest: Object.fromEntries(KETTE.map((n, k) => [n, rest[k]])), treffer, gesamt };
  }

  /* ---------------- Bewertung ----------------
     Bands und Genre dürfen zugleich gelten; die Übereinstimmung ist das
     Mittel beider Anteile, sonst zählte eine Auswahl für die Reihenfolge nicht. */

  function bewerten(i) {
    const row = F[i];
    const eintrag = { i, row, pct: null, hits: [], gHits: [], dist: entfernungVon(row, state.home, i) };
    const anteile = [];

    if (state.bands.an && state.bands.auswahl.size) {
      let gesamt = 0, gewicht = 0;
      for (const [b, w] of state.bands.auswahl) {
        gesamt += w;
        if (sets[i].has(b)) { gewicht += w; eintrag.hits.push([b, w]); }
      }
      anteile.push((gewicht / gesamt) * 100);
    }

    if (state.genre.an && state.genre.auswahl.size) {
      for (const g of (row[SPALTE.GENRES] || [])) {
        if (state.genre.auswahl.has(g)) eintrag.gHits.push(g);
      }
      // Ein Festival ohne Genreangabe, nur durch „mitzeigen" hier, bekommt
      // keinen Anteil und steht damit hinten.
      if (eintrag.gHits.length) {
        anteile.push((eintrag.gHits.length / state.genre.auswahl.size) * 100);
      }
    }

    if (anteile.length) eintrag.pct = anteile.reduce((a, b) => a + b, 0) / anteile.length;
    return eintrag;
  }

  /* ---------------- Sortierung ----------------
     Angeboten wird nur, was ordnen kann: ohne Band- oder Genreauswahl keine
     Übereinstimmung, ohne Wohnort keine Entfernung. */

  const gewichtet = () => (state.bands.an && state.bands.auswahl.size) ||
                          (state.genre.an && state.genre.auswahl.size);

  function sortierungen() {
    const liste = [];
    if (gewichtet()) liste.push('match');
    if (state.home) liste.push('distance');
    liste.push('date', 'price');
    if (FF.NEU.beginn) liste.push('new');
    return liste;
  }

  /** Die eigene Wahl, sonst die erste mögliche. Die Vorgabe wandert mit:
      Kam nach der Datumssortierung eine Band dazu, ordnete die Liste sonst
      weiter nach Termin, während die Prozentzahl danebenstand. */
  function sortierung() {
    const erlaubt = sortierungen();
    return (state.sortierung && erlaubt.includes(state.sortierung))
      ? state.sortierung : erlaubt[0];
  }

  // Fehlende Angaben ans Ende: Ohne Preis ist ein Festival nicht das
  // günstigste, ohne Termin nicht das nächste.
  const km = (e) => e.dist ?? Infinity;
  const eur = (e) => e.row[SPALTE.EUR] ?? Infinity;
  const tag = (e) => e.row[SPALTE.VON] || '9999-99-99';
  const pct = (e) => (e.pct === null ? -1 : e.pct);
  const seit = (e) => (e.seit ??= zuletzt(e.i));

  const ohneGroesse = (e) => (e.row[SPALTE.BESUCHER] == null ? 1 : 0);

  /** Nach Größe gefiltert, steht vorn, was die gewählte Größe sicher hat;
      Festivals ohne Besucherzahl folgen in derselben Ordnung. Sonst sähe
      man vor lauter „vielleicht" nicht, dass der Filter wirkt — mehr als
      jedes dritte Festival nennt keine Zahl. */
  function vergleicher() {
    const ordnung = grundordnung();
    return nachGroesse(state)
      ? (a, b) => ohneGroesse(a) - ohneGroesse(b) || ordnung(a, b)
      : ordnung;
  }

  function grundordnung() {
    const ordnung = FF.sammler();
    const name = (a, b) => ordnung.compare(a.row[SPALTE.NAME], b.row[SPALTE.NAME]);
    const datum = (a, b) => (tag(a) < tag(b) ? -1 : tag(a) > tag(b) ? 1 : 0);
    switch (sortierung()) {
      case 'distance':
        return (a, b) => km(a) - km(b) || datum(a, b) || eur(a) - eur(b) || name(a, b);
      case 'price':
        return (a, b) => eur(a) - eur(b) || km(a) - km(b) || datum(a, b) || name(a, b);
      case 'date':
        return (a, b) => datum(a, b) || km(a) - km(b) || eur(a) - eur(b) || name(a, b);
      case 'new':
        return (a, b) => seit(b) - seit(a) || datum(a, b) || km(a) - km(b) || name(a, b);
      default:                                   // 'match'
        return (a, b) => pct(b) - pct(a) || km(a) - km(b) || datum(a, b) ||
                         eur(a) - eur(b) || name(a, b);
    }
  }

  Object.assign(FF, {
    state, KETTE, PRUEFUNG, auswerten, bewerten, vorbei, zaehlen, neuheit,
    sortierungen, sortierung, vergleicher, gewichtet,
    entfernungVon, luftlinie, nachEuro, waehrungFuerLand, WAEHRUNG_ZEICHEN: ZEICHEN, KURSE,
    groessenstufe, nachGroesse, GROESSE, GROESSEN,
  });
})();
