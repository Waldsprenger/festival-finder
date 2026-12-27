/* Die Treffer: Satz, Liste, Karten.

   Nur die ersten Treffer werden gezeichnet und auf Wunsch nachgelegt: Alle 300
   auf einmal ergaben am Telefon eine Seite von 109.000 Pixeln Höhe. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { $, t, zahl, state, BANDS, SPALTE } = FF;

  //: So viele Treffer lassen sich vom Anfang an aufblättern
  const HOECHSTENS = 300;

  const stapel = () => (window.innerWidth < 620 ? 25 : 50);
  let treffer = [];
  let gezeigt = stapel();
  let fern = null;                // Beginn des Stapels, zu dem die Landkarte führte
  let schluss = [];               // was unter den aufgeblätterten Karten steht

  /* ---------------- Ein Durchgang ---------------- */

  function zeichnen() {
    // Ein anderer Zeitraum, andere Zahlen bei Bands und Genres
    if (FF.zaehlen()) {
      FF.genresZeichnen();
      FF.bandtrefferZeichnen();
    }
    FF.zahlenEintragen();
    const { rest, treffer: pool, gesamt, ohneLineup, dazu } = FF.auswerten();
    FF.ketteZeichnen(rest, gesamt);
    FF.lineupZahl(ohneLineup, rest.groesse);     // die Größe ist die Frage davor
    FF.merkliste.nachziehen();
    FF.wunsch.nachziehen();
    if ($('s-ergebnis').hidden) return;

    // Was zu ordnen ist, ändert sich mit der Auswahl — die Liste also auch.
    sortierungZeichnen();
    statZeichnen(pool.length, gesamt, dazu);

    treffer = pool.map(FF.bewerten).sort(FF.vergleicher());
    treffer.forEach((s, n) => { s.eintragId = `fest-${n}`; });
    $('result-stat').textContent = !treffer.length ? t('res.none')
      : treffer.length === 1 ? t('res.one')
      : t('res.many', { n: zahl(treffer.length) });

    gezeigt = stapel();
    fern = null;
    $('festival-list').innerHTML = '';
    $('festival-list').classList.remove('vermessen');
    nachlegen();

    // Alle Treffer, nicht nur die aufgeblätterten: Mit den ersten 300 wirkte
    // die Landkarte jenseits davon leer.
    KARTE.setzePins(treffer
      .filter((s) => s.row[SPALTE.LAT] != null)
      .map((s) => ({
        lat: s.row[SPALTE.LAT], lon: s.row[SPALTE.LON], name: s.row[SPALTE.NAME],
        ort: s.row[SPALTE.STADT] || s.row[SPALTE.ORT] || FF.landname(s.row[SPALTE.LAND]),
        termin: () => termin(s.row),
        pct: s.pct, dist: s.dist, eintragId: s.eintragId,
      })), treffer.length);
    if (state.karte) KARTE.zeichnen();
  }

  /** „Passende Festivals: 105 von 13.339. Gefiltert wird nach …" — und beim
      Bandfilter, wie viele weitere vielleicht passen: Ohne bekanntes Lineup
      weiß es niemand. */
  function statZeichnen(n, gesamt, dazu) {
    const kriterien = [t('filter.critDate')];
    // „Ja" ohne Grenze lässt alles durch und wird nicht genannt, es sei denn,
    // der Haken für Festivals ohne Angabe ist aus.
    const e = state.entfernung, p = state.preis;
    if (e.an && state.home && (e.bis !== null || !e.ohneKoordinate)) kriterien.push(t('filter.critRadius'));
    if (p.an && (p.bis !== null || !p.ohnePreis)) kriterien.push(t('filter.critPrice'));
    if (FF.nachGroesse(state) || (state.groesse.an && !state.groesse.ohneAngabe)) {
      kriterien.push(t('filter.critSize'));
    }
    if (FF.nachBands(state)) kriterien.push(t('filter.critBands'));
    if (state.genre.an && state.genre.auswahl.size) kriterien.push(t('filter.critGenre'));
    $('filter-stat').innerHTML = t('filter.stat', {
      n: zahl(n), gesamt: zahl(gesamt),
      kriterien: FF.aufzaehlen(kriterien, FF.sprache()),
    }) + (dazu ? ' ' + t('lineupUnknown.rest', { n: zahl(dazu) }) : '');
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

  /** Zeichnet die Karten bis `gezeigt`. Knopf, ferner Stapel und Schlusssatz
      rücken dabei ans Ende: Der Satz blieb früher stehen, wo er war, und nach
      dem ersten Nachlegen hieß es mitten in der Liste, der Rest sei verborgen. */
  function nachlegen() {
    const liste = $('festival-list');
    for (const li of schluss) li.remove();
    schluss = [];
    const frag = document.createDocumentFragment();
    for (const s of treffer.slice(liste.children.length, gezeigt)) frag.append(karte(s));

    const rest = Math.min(treffer.length, HOECHSTENS) - gezeigt;
    if (rest > 0) {
      const li = element('li', 'mehr');
      const btn = element('button', 'ghost', t('res.showMore', { rest }));
      btn.type = 'button';
      btn.addEventListener('click', () => {
        const erster = treffer[gezeigt];
        gezeigt = Math.min(HOECHSTENS, gezeigt + stapel());
        nachlegen();
        // Der gedrückte Knopf ist weg. Die Tastatur macht bei der ersten neuen
        // Karte weiter, sonst stünde sie wieder am Anfang der Seite.
        $(erster.eintragId).querySelector('button.merk').focus({ preventScroll: true });
      });
      li.append(btn);
      schluss.push(li);
    }
    let verborgen = treffer.length - HOECHSTENS;
    if (fern !== null) {
      const stueck = treffer.slice(fern, fern + stapel());
      verborgen -= stueck.length;
      schluss.push(element('li', 'empty', t('res.range', {
        von: zahl(fern + 1), bis: zahl(fern + stueck.length) })), ...stueck.map(karte));
    }
    if (verborgen > 0) schluss.push(element('li', 'empty', t('res.more', { n: zahl(verborgen) })));
    liste.append(frag, ...schluss);
  }

  /** Sorgt dafür, dass ein Eintrag gezeichnet ist — etwa nach einem Klick auf
      einen Kartenpin, dessen Eintrag noch im Nachschub steckt. Liegt er hinter
      der Höchstzahl, kommt nur der Stapel um ihn herum dazu: Die Liste bis zum
      4.000. Eintrag aufzuklappen dauert auf einem Telefon viele Sekunden.

      Wer ihn holt, rollt gleich hin. Karten außerhalb des Bildes haben bis
      dahin nur eine geschätzte Höhe (style.css) und schrumpften unterwegs: Ein
      Klick auf den Punkt des 21. Treffers endete 2.000 Pixel dahinter. Deshalb
      bekommen vorher alle ihre echte. */
  function eintragZeigen(eintragId) {
    const stelle = treffer.findIndex((s) => s.eintragId === eintragId);
    if (stelle >= 0 && !$(eintragId)) {
      if (stelle < HOECHSTENS) gezeigt = Math.ceil((stelle + 1) / stapel()) * stapel();
      else fern = Math.floor(stelle / stapel()) * stapel();
      nachlegen();
    }
    $('festival-list').classList.add('vermessen');
    return $(eintragId);
  }

  /* ---------------- Eine Karte ---------------- */

  function termin(row) {
    if (!row[SPALTE.VON]) {
      // Der Hinweis der Daten ist deutsch geschrieben („Termin offen; letzte
      // gefundene Ausgabe 12.06.2025"). Gebraucht wird daraus nur das Datum.
      const m = /(\d\d)\.(\d\d)\.(\d{4})/.exec(row[SPALTE.HINWEIS] || '');
      return m ? t('card.dateLast', { datum: FF.datum(`${m[3]}-${m[2]}-${m[1]}`) })
               : t('card.dateOpen');
    }
    return row[SPALTE.BIS] && row[SPALTE.BIS] !== row[SPALTE.VON]
      ? `${FF.datum(row[SPALTE.VON])} – ${FF.datum(row[SPALTE.BIS])}`
      : FF.datum(row[SPALTE.VON]);
  }

  /** Preisangabe einer Karte: heutiger Stand, dahinter der Startpreis.

      Die Quellen schreiben deutsch: „VVK ab 62,40 € - Tickets kaufen". Auf
      Deutsch bleibt der Wortlaut stehen, wo er mehr sagt als die Zahl. In den
      anderen Sprachen stehen Betrag und Währung da, der Wortlaut im Titel. */
  function preis(row) {
    const deutsch = FF.sprache() === 'de';
    const eur = row[SPALTE.EUR];
    const roh = (row[SPALTE.PREIS] || '').trim();
    const start = (row[SPALTE.PREIS_START] || '').trim();
    const [zuerst] = deutsch ? [] : FF.preise(start);
    const seit = start ? ` (${t('card.priceStart')} ${
      zuerst ? FF.geld(zuerst.betrag, zuerst.waehrung) : start})` : '';
    if (eur === 0) return { text: t('card.free') + seit };
    if (eur == null) return { text: (roh || t('card.priceUnknown')) + seit };

    let text = `${t('card.from')} ${FF.geld(eur)}`;
    const fremd = FF.preise(roh).filter((p) => p.waehrung !== 'EUR');
    if (deutsch) {
      // Fremde Währung: umgerechnet zeigen, den Originalpreis dahinter
      if (fremd.length) text += ` (${roh})`;
      else if (FF.preisZusatz(roh)) text = roh;
      return { text: text + seit };
    }
    // Von mehreren Beträgen der, aus dem der Eurobetrag gerechnet wurde
    const original = fremd.find((p) =>
      Math.abs(FF.nachEuro(p.betrag, p.waehrung) - eur) <= 0.02 * eur);
    if (original) text += ` (${FF.geld(original.betrag, original.waehrung)})`;
    return { text: text + seit, wortlaut: [roh, start].filter(Boolean).join(' · ') };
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
    const platz = [row[SPALTE.ORT], row[SPALTE.STADT], FF.landname(row[SPALTE.LAND])]
      .filter(Boolean).join(', ');
    const kosten = preis(row);
    const zeilen = [
      [t('card.date'), termin(row)],
      [t('card.price'), kosten.text, kosten.wortlaut],
      [t('card.place'), platz || t('card.unknownPlace')],
      [t('card.distance'), s.dist === null
        ? (state.home ? t('card.unknownPlace') : t('card.noHomeSet'))
        : `${zahl(s.dist)} km`],
    ];
    for (const [k, v, titel] of zeilen) {
      const li = element('li');
      if (titel) li.title = titel;
      li.append(`${k}: `, element('b', '', v));
      ul.append(li);
    }

    // Die Größe nur, wo eine Quelle Besucher nennt — „unbekannt" stünde
    // sonst an jeder vierten Karte.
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
    const acts = s.row[SPALTE.LINEUP];
    if (!acts.length) return element('p', 'hint', t('card.noLineup'));
    const det = element('details', 'lineup');
    const kopfzeile = element('summary', '', t('card.lineup', { n: zahl(acts.length) }));
    kopfzeile.title = t('card.lineupTitle');
    const alle = element('div', 'all');
    const gewaehlt = new Set(s.hits.map((h) => h[0]));
    // Neu bestätigte Bands — bei einem ganz neuen Festival wäre es jede
    const neu = FF.neuheit(s.i);
    const neuSeit = new Map(neu && neu.fest === null ? neu.bands : []);
    const ordnung = FF.sammler();
    const namen = [...acts].sort((a, b) => ordnung.compare(BANDS[a], BANDS[b]));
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
    // Ein Tipp stellt die Suche um — das steht deshalb sichtbar darüber und
    // nicht nur im title, den am Telefon niemand sieht.
    det.append(kopfzeile, element('p', 'hint', t('card.bandHint')), alle);
    return det;
  }

  /** Ein Name im Lineup: Die Band kommt in die Suche oder wieder heraus.
      Derselbe Name steht danach an derselben Stelle, das Lineup offen — so
      lassen sich mehrere Bands nacheinander anklicken, während sich die Liste
      darum herum neu ordnet. Am Telefon rollt ein langes Lineup in sich
      (style.css); neu gebaut, stünde es wieder am Anfang, und die eben
      angetippte Band wäre bei 500 Acts nicht mehr zu sehen. */
  function bandGeklickt(s, b) {
    const name = (karte) => karte?.querySelector(`button[data-band="${b}"]`);
    const vorher = name($(s.eintragId));
    const oben = vorher ? vorher.getBoundingClientRect().top : null;
    const gerollt = vorher ? vorher.closest('.all').scrollTop : 0;
    FF.bandUmschalten(b);

    const neu = treffer.find((e) => e.i === s.i);
    const karteNeu = neu && eintragZeigen(neu.eintragId);
    if (!karteNeu) {
      // Ohne die Band passt das Festival nicht mehr: zum Anfang der Liste.
      FF.hin($('s-ergebnis'));
      return;
    }
    karteNeu.querySelector('details.lineup').open = true;
    const nachher = name(karteNeu);
    nachher.closest('.all').scrollTop = gerollt;
    // Ohne Gleiten: Der Name soll stehen bleiben, nicht hinfahren.
    if (oben !== null) {
      window.scrollBy({ top: nachher.getBoundingClientRect().top - oben, behavior: 'instant' });
    }
    nachher.focus({ preventScroll: true });
  }

  Object.assign(FF, { zeichnen, eintragZeigen, sortierungZeichnen, termin, neuMarke });
})();
