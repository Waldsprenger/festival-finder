/* Die Treffer: Satz, Liste, Karten.

   Nur die ersten Treffer werden gezeichnet und auf Wunsch nachgelegt: Alle 300
   auf einmal ergaben am Telefon eine Seite von 109.000 Pixeln Höhe. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { $, t, zahl, state, BANDS, SPALTE } = FF;

  //: So viele Treffer bekommen überhaupt eine Karte
  const HOECHSTENS = 300;

  const stapel = () => (window.innerWidth < 620 ? 25 : 50);
  let treffer = [];
  let gezeigt = stapel();

  /* ---------------- Ein Durchgang ---------------- */

  function zeichnen() {
    // Ein anderer Zeitraum, andere Zahlen bei Bands und Genres
    if (FF.zaehlen()) {
      FF.genresZeichnen();
      FF.bandtrefferZeichnen();
    }
    const { rest, treffer: pool, gesamt } = FF.auswerten();
    FF.ketteZeichnen(rest, gesamt);
    FF.merkliste.nachziehen();
    FF.wunsch.nachziehen();
    if ($('s-ergebnis').hidden) return;

    // Was zu ordnen ist, ändert sich mit der Auswahl — die Liste also auch.
    sortierungZeichnen();
    statZeichnen(pool.length, gesamt);

    const bewertet = pool.map(FF.bewerten).sort(FF.vergleicher());
    $('result-stat').textContent = !bewertet.length ? t('res.none')
      : bewertet.length === 1 ? t('res.one')
      : t('res.many', { n: zahl(bewertet.length) });

    treffer = bewertet.slice(0, HOECHSTENS);
    treffer.forEach((s, n) => { s.eintragId = `fest-${n}`; });
    gezeigt = stapel();
    $('festival-list').innerHTML = '';
    nachlegen();

    if (bewertet.length > HOECHSTENS) {
      const li = document.createElement('li');
      li.className = 'empty';
      li.textContent = t('res.more', { n: zahl(bewertet.length - HOECHSTENS) });
      $('festival-list').append(li);
    }

    KARTE.setzePins(treffer
      .filter((s) => s.row[SPALTE.LAT] != null)
      .map((s) => ({
        lat: s.row[SPALTE.LAT], lon: s.row[SPALTE.LON], name: s.row[SPALTE.NAME],
        pct: s.pct, dist: s.dist, eintragId: s.eintragId, px: 0, py: 0,
      })));
    if (state.karte) KARTE.zeichnen();
  }

  /** „105 von 13.339 Festivals passen — gefiltert wird nach …" */
  function statZeichnen(n, gesamt) {
    const kriterien = [t('filter.critDate')];
    if (state.entfernung.an && state.home) kriterien.push(t('filter.critRadius'));
    if (state.preis.an) kriterien.push(t('filter.critPrice'));
    if (FF.nachGroesse(state) || (state.groesse.an && !state.groesse.ohneAngabe)) {
      kriterien.push(t('filter.critSize'));
    }
    if (state.bands.an && state.bands.auswahl.size) kriterien.push(t('filter.critBands'));
    if (state.genre.an && state.genre.auswahl.size) kriterien.push(t('filter.critGenre'));
    $('filter-stat').innerHTML = t('filter.stat', {
      n: zahl(n), gesamt: zahl(gesamt),
      kriterien: FF.aufzaehlen(kriterien, FF.sprache()),
    });
  }

  function sortierungZeichnen() {
    const wahl = $('sort');
    if (!wahl) return;
    wahl.innerHTML = '';
    for (const key of FF.sortierungen()) {
      const o = document.createElement('option');
      o.value = key;
      o.textContent = t('sort.' + key);
      wahl.append(o);
    }
    wahl.value = FF.sortierung();
  }

  function nachlegen() {
    const liste = $('festival-list');
    const bisher = liste.querySelectorAll('.fest').length;
    liste.querySelector('.mehr')?.remove();

    const frag = document.createDocumentFragment();
    for (let n = bisher; n < Math.min(gezeigt, treffer.length); n++) frag.append(karte(treffer[n]));
    liste.append(frag);

    if (gezeigt < treffer.length) {
      const li = document.createElement('li');
      li.className = 'mehr';
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ghost';
      btn.textContent = t('res.showMore', {
        n: Math.min(stapel(), treffer.length - gezeigt), rest: treffer.length - gezeigt,
      });
      btn.addEventListener('click', () => { gezeigt += stapel(); nachlegen(); });
      li.append(btn);
      liste.append(li);
    }
  }

  /** Sorgt dafür, dass ein Eintrag gezeichnet ist — etwa nach einem Klick auf
      einen Kartenpin, dessen Eintrag noch im Nachschub steckt. */
  function eintragZeigen(eintragId) {
    const stelle = treffer.findIndex((s) => s.eintragId === eintragId);
    if (stelle >= gezeigt) {
      gezeigt = Math.ceil((stelle + 1) / stapel()) * stapel();
      nachlegen();
    }
    return $(eintragId);
  }

  /* ---------------- Eine Karte ---------------- */

  function termin(row) {
    if (!row[SPALTE.VON]) return row[SPALTE.HINWEIS] || t('card.dateOpen');
    return row[SPALTE.BIS] && row[SPALTE.BIS] !== row[SPALTE.VON]
      ? `${FF.datum(row[SPALTE.VON])} – ${FF.datum(row[SPALTE.BIS])}`
      : FF.datum(row[SPALTE.VON]);
  }

  /** Preisangabe einer Karte — heutiger Stand, dahinter der Startpreis. */
  function preis(row) {
    const start = (row[SPALTE.PREIS_START] || '').trim();
    const seit = start ? ` (${t('card.priceStart')} ${start})` : '';
    if (row[SPALTE.EUR] === 0) return t('card.free') + seit;

    const roh = (row[SPALTE.PREIS] || '').trim();
    if (row[SPALTE.EUR] == null) return (roh || t('card.priceUnknown')) + seit;

    const eur = `${row[SPALTE.EUR].toLocaleString(FF.sprache(),
                                                  { minimumFractionDigits: 2 })} €`;
    // Fremde Währung: umgerechnet zeigen, den Originalpreis dahinter. Sonst den
    // Quelltext nur, wenn er mehr sagt als die Zahl selbst.
    if (FF.FREMDWAEHRUNG.test(roh)) return `${t('card.from')} ${eur} (${roh})` + seit;
    return (FF.preisZusatz(roh) ? roh : `${t('card.from')} ${eur}`) + seit;
  }

  const element = (tag, klasse, text) => {
    const el = document.createElement(tag);
    if (klasse) el.className = klasse;
    if (text !== undefined) el.textContent = text;
    return el;
  };

  function link(row, text) {
    const a = element('a', '', text);
    a.href = row[SPALTE.WEB]; a.target = '_blank'; a.rel = 'noopener';
    a.title = t('card.websiteTitle', { name: row[SPALTE.NAME] });
    return a;
  }

  function karte(s) {
    const li = element('li', 'fest' + (s.pct !== null && s.pct >= 50 ? ' top' : '') +
                             (s.row[SPALTE.ABGESAGT] ? ' cancelled' : ''));
    li.id = s.eintragId;
    li.append(kopf(s), fakten(s), treffernamen(s), lineup(s));
    const aehnlich = FF.aehnlich.abschnitt(s.i);
    if (aehnlich) li.append(aehnlich);
    return li;
  }

  function kopf(s) {
    const row = s.row;
    const head = element('div', 'fest-head');
    const kasten = element('div');
    if (row[SPALTE.ABGESAGT]) {
      const flagge = element('span', 'flag', t('card.cancelled'));
      flagge.title = t('card.cancelledTitle');
      kasten.append(flagge);
    }
    const neu = FF.neuheit(s.i);
    if (neu) kasten.append(neuMarke(neu));
    // Der Stern vor dem Namen: auf die Merkliste und wieder herunter
    const zeile = element('div', 'titelzeile');
    const h3 = element('h3');
    if (row[SPALTE.WEB]) h3.append(link(row, row[SPALTE.NAME]));
    else h3.textContent = row[SPALTE.NAME];
    zeile.append(FF.merkliste.stern(s.i), h3);
    kasten.append(zeile);
    head.append(kasten);

    if (s.pct !== null) {
      const p = element('div', 'pct', `${s.pct.toFixed(0)} %`);
      p.append(element('small', '', t('card.match')));
      head.append(p);
    }
    return head;
  }

  /** „Neu" oder „Lineup +3": was die letzten beiden Läufe gebracht haben.
      Der Hinweistext nennt das Datum und bei Bands die Namen. */
  function neuMarke(neu) {
    const marke = element('span', 'flag neu');
    if (neu.fest !== null) {
      marke.textContent = t('card.new');
      marke.title = t('card.newTitle', { datum: FF.datum(FF.tagIso(neu.fest)) });
      return marke;
    }
    const ab = Math.min(...neu.bands.map(([, tag]) => tag));
    const namen = neu.bands.map(([b]) => BANDS[b]).sort(FF.sammler().compare);
    marke.textContent = t('card.newBands', { n: zahl(namen.length) });
    marke.title = t('card.newBandsTitle', {
      datum: FF.datum(FF.tagIso(ab)),
      bands: namen.slice(0, 12).join(', ') + (namen.length > 12 ? ', …' : ''),
    });
    return marke;
  }

  function fakten(s) {
    const row = s.row;
    const ul = element('ul', 'facts');
    const platz = [row[SPALTE.ORT], row[SPALTE.STADT], row[SPALTE.LAND]].filter(Boolean).join(', ');
    const zeilen = [
      [t('card.date'), termin(row)],
      [t('card.price'), preis(row)],
      [t('card.place'), platz || t('card.unknownPlace')],
      [t('card.distance'), s.dist === null
        ? (state.home ? t('card.unknownPlace') : t('card.noHomeSet'))
        : `${zahl(s.dist)} km`],
    ];
    for (const [k, v] of zeilen) {
      const li = element('li');
      li.append(`${k}: `, element('b', '', v));
      ul.append(li);
    }

    // Die Größe nur, wo eine Quelle Besucher nennt — „unbekannt" stünde
    // sonst an mehr als jeder dritten Karte.
    const besucher = row[SPALTE.BESUCHER];
    if (besucher != null) {
      const li = element('li');
      li.title = t('card.sizeTitle');
      li.append(`${t('card.size')}: `, element('b', '', t('card.sizeValue', {
        stufe: FF.groessenname(FF.groessenstufe(besucher)), n: zahl(besucher),
      })));
      ul.append(li);
    }

    // Genre-Oberbegriffe des Festivals; die gewählten sind hervorgehoben.
    const genres = row[SPALTE.GENRES] || [];
    if (genres.length) {
      const li = element('li', 'genre-line');
      li.append(t('card.genre') + ': ');
      const getroffen = new Set(s.gHits);
      genres.forEach((g, n) => {
        li.append(element(getroffen.has(g) ? 'mark' : 'b', '', FF.genreName(g)));
        if (n < genres.length - 1) li.append(' · ');
      });
      ul.append(li);
    }

    if (row[SPALTE.WEB]) {
      const li = element('li');
      li.append(link(row, t('card.website')));
      ul.append(li);
    }

    // Die Entfernung ist Luftlinie; den Weg rechnet ein Routenplaner. Mit geht
    // nur das Ziel — den Start trägt man dort ein, der Wohnort bleibt hier.
    const ziel = anreiseziel(row);
    if (ziel && !row[SPALTE.ABGESAGT] && !FF.vorbei(row)) {
      const li = element('li');
      const a = element('a', '', t('card.route'));
      a.href = 'https://www.google.com/maps/dir/?api=1&destination=' + encodeURIComponent(ziel);
      a.target = '_blank'; a.rel = 'noopener noreferrer';
      a.title = t('card.routeTitle');
      li.append(a);
      ul.append(li);
    }

    if (FF.merkliste.kalenderfaehig(row)) {
      const li = element('li');
      li.append(FF.merkliste.kalenderknopf(s.i, 'linkartig'));
      ul.append(li);
    }
    return ul;
  }

  /** Die Koordinate, sonst Spielort und Stadt als Text — ohne Land: Wo die
      Koordinate fehlt, passt oft das Land nicht zur Stadt, und gerade daran
      scheiterte die Verortung („Val Thorens" unter Deutschland). */
  function anreiseziel(row) {
    if (row[SPALTE.LAT] != null) return `${row[SPALTE.LAT]},${row[SPALTE.LON]}`;
    return [row[SPALTE.ORT], row[SPALTE.STADT]].filter(Boolean).join(', ');
  }

  function treffernamen(s) {
    const p = element('p', 'hits');
    if (!s.hits.length) { p.hidden = true; return p; }
    const namen = s.hits.sort((a, b) => b[1] - a[1] ||
                                        FF.sammler().compare(BANDS[a[0]], BANDS[b[0]]));
    p.append(t('card.yourBands'));
    namen.forEach(([b, w], n) => {
      const span = element('span', 'hit' + (w === 2 ? ' dbl' : ''), BANDS[b]);
      span.title = t(w === 2 ? 'card.bandDouble' : 'card.bandSingle', { band: BANDS[b] });
      p.append(span);
      if (n < namen.length - 1) p.append(', ');
    });
    return p;
  }

  function lineup(s) {
    const row = s.row;
    const det = element('details', 'lineup');
    const kopfzeile = element('summary', '', t('card.lineup', { n: row[SPALTE.LINEUP].length }));
    kopfzeile.title = t('card.lineupTitle');
    const alle = element('div', 'all');
    const gewaehlt = new Set(s.hits.map((h) => h[0]));
    // Neu bestätigte Bands — bei einem ganz neuen Festival wäre es jede
    const neu = FF.neuheit(s.i);
    const neuSeit = new Map(neu && neu.fest === null ? neu.bands : []);
    const ordnung = FF.sammler();
    const namen = [...row[SPALTE.LINEUP]].sort((a, b) => ordnung.compare(BANDS[a], BANDS[b]));
    if (!namen.length) alle.textContent = t('card.noLineup');
    namen.forEach((b, k) => {
      const drin = gewaehlt.has(b);
      const knopf = element('button', 'band' + (drin ? ' on' : ''), BANDS[b]);
      knopf.type = 'button';
      knopf.dataset.band = b;
      knopf.setAttribute('aria-pressed', String(drin));
      knopf.title = t(drin ? 'card.bandOff' : 'card.bandOn', { band: BANDS[b] });
      if (neuSeit.has(b)) {
        knopf.append(' ', element('sup', 'neu', t('card.new')));
        knopf.title += ' ' + t('card.newBand', { datum: FF.datum(FF.tagIso(neuSeit.get(b))) });
      }
      alle.append(knopf);
      if (k < namen.length - 1) alle.append(' · ');
    });
    // Ein Lauscher je Lineup statt einer je Name: Große Festivals nennen
    // mehrere hundert Acts.
    alle.addEventListener('click', (ev) => {
      const knopf = ev.target.closest('button[data-band]');
      if (knopf) bandGeklickt(s, Number(knopf.dataset.band));
    });
    det.append(kopfzeile, alle);
    return det;
  }

  /** Ein Name im Lineup: Die Band kommt in die Suche oder wieder heraus.
      Dieselbe Karte steht danach an derselben Stelle, ihr Lineup offen — so
      lassen sich mehrere Bands nacheinander anklicken, während sich die Liste
      darum herum neu ordnet. */
  function bandGeklickt(s, b) {
    const vorher = $(s.eintragId);
    const oben = vorher ? vorher.getBoundingClientRect().top : null;
    FF.bandUmschalten(b);

    const neu = treffer.find((e) => e.i === s.i);
    const karteNeu = neu && eintragZeigen(neu.eintragId);
    if (!karteNeu) {
      // Ohne die Band passt das Festival nicht mehr: zum Anfang der Liste.
      $('s-ergebnis').scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
    karteNeu.querySelector('details.lineup').open = true;
    // Ohne Gleiten: Die Karte soll stehen bleiben, nicht hinfahren.
    if (oben !== null) {
      window.scrollBy({ top: karteNeu.getBoundingClientRect().top - oben, behavior: 'instant' });
    }
    karteNeu.querySelector(`button[data-band="${b}"]`)?.focus({ preventScroll: true });
  }

  Object.assign(FF, { zeichnen, eintragZeigen, sortierungZeichnen, termin, neuMarke });
})();
