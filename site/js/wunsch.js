/* Gemerkte Suchen — und was seit dem letzten Besuch dazugekommen ist.

   Alles bleibt auf dem Gerät. Gespeichert wird im Anwendungsspeicher des
   Browsers, verglichen wird hier; nichts davon geht an einen Server, und es
   gibt kein Konto. Wer eine Suche aufs zweite Gerät bringen will, nimmt den
   Link: Der Filter steht darin.

   Bands werden als Namen gemerkt, nicht als Nummern. Die Nummern in data.js
   vergibt der Bau bei jedem Lauf neu, in der Reihenfolge des Auftretens — eine
   gemerkte 4711 meinte morgen eine andere Band. Genauso bei den Genres: dort
   steht der Schlüssel, nicht die Spaltennummer.

   `D.neu` bringt mit, seit wann wir welches Festival und welche Band kennen —
   ohne Rückblickgrenze. Wer nach vierzig Tagen wiederkommt, bekommt die
   Änderungen aus vierzig Tagen; wer nach einem halben Jahr, die aus einem
   halben Jahr. Geprüft wird damit über `FF.PRUEFUNG` — dieselben Regeln wie
   für die Liste, nur mit dem gemerkten Filter statt dem eingestellten. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { $, t, zahl, F, BANDS, GENRES, SPALTE, sets, state, PRUEFUNG } = FF;

  const SPEICHER = 'ff.listen.v1';
  //: So viele Suchen darf man merken — mehr verwaltet niemand
  const HOECHSTENS = 20;

  // Was unter „Diese Suche merken" und über den Treffern steht, als Funktion
  // statt als Text: So folgt es einem Sprachwechsel.
  let hinweis = null;             // { art, text: () => Text, link: true/false }
  let linkMeldung = null;         // { art, text: () => Text } nach einem geöffneten Link

  /* ---------------- Ablage ----------------
     Der Anwendungsspeicher kann fehlen: privates Fenster, abgeschaltet, voll.
     Dann gibt es eben keine gemerkten Suchen — die Seite läuft trotzdem, und
     statt des Merkens bietet sie den Link an. */

  function lesen() {
    try {
      const listen = JSON.parse(localStorage.getItem(SPEICHER) || '[]');
      // Was die Seite schreibt, hat immer einen Namen; anderes ist Schrott
      return Array.isArray(listen)
        ? listen.filter((l) => l && typeof l === 'object' && typeof l.name === 'string') : [];
    } catch (_) {
      return [];
    }
  }

  function schreiben(listen) {
    try {
      localStorage.setItem(SPEICHER, JSON.stringify(listen));
      return true;
    } catch (_) {
      return false;
    }
  }

  function verfuegbar() {
    try {
      localStorage.setItem(SPEICHER + '.probe', '1');
      localStorage.removeItem(SPEICHER + '.probe');
      return true;
    } catch (_) {
      return false;
    }
  }

  /* ---------------- Filter ein- und auspacken ---------------- */

  const bandNr = new Map(BANDS.map((n, i) => [n, i]));
  const genreNr = new Map(GENRES.map((k, i) => [k, i]));

  function einpacken() {
    return {
      v: 1,
      home: state.home && { lat: state.home.lat, lon: state.home.lon,
                            label: state.home.label, land: state.home.land },
      zeit: { von: state.zeit.von, bis: state.zeit.bis,
              ohneTermin: state.zeit.ohneTermin, abgesagte: state.zeit.abgesagte },
      entfernung: { an: state.entfernung.an, bis: state.entfernung.bis,
                    ohneKoordinate: state.entfernung.ohneKoordinate },
      preis: { an: state.preis.an, bis: state.preis.bis,
               waehrung: state.preis.waehrung, ohnePreis: state.preis.ohnePreis },
      groesse: { an: state.groesse.an, stufen: [...state.groesse.stufen],
                 ohneAngabe: state.groesse.ohneAngabe },
      bands: { an: state.bands.an, ohneLineup: state.bands.ohneLineup,
               namen: [...state.bands.auswahl].map(([i, w]) => [BANDS[i], w]) },
      genre: { an: state.genre.an, ohneGenre: state.genre.ohneGenre,
               keys: [...state.genre.auswahl].map((i) => GENRES[i]) },
    };
  }

  /* Ein geteilter Link kann von Hand gebaut sein und an jeder Stelle etwas
     anderes tragen als das, was `einpacken` schreibt. Was nicht passt, gilt
     als nicht angegeben — sonst stürzte die Seite beim Öffnen ab, und weil
     die Suche dann schon gemerkt ist, bei jedem Besuch wieder. Geprüft wird
     die Art, bevor ein Wert irgendwo hineingeht: Schon `KURSE[wert]` macht
     aus einem Objekt einen Text und kann dabei scheitern. */
  const teil = (x) => (x && typeof x === 'object' && !Array.isArray(x) ? x : {});
  const alsListe = (x) => (Array.isArray(x) ? x : []);
  const text = (x) => (typeof x === 'string' ? x : '');
  /** Ein Tag, den es gibt — „2027-02-30" zeigte das Datumsfeld leer an,
      während er filterte. */
  const gueltigerTag = (x) => {
    if (typeof x !== 'string' || !/^\d{4}-\d\d-\d\d$/.test(x)) return '';
    const d = new Date(x + 'T00:00:00Z');
    return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === x ? x : '';
  };
  const grenze = (x) => (typeof x === 'number' && Number.isFinite(x) && x >= 0 ? x : null);
  /** Koordinaten auf der Erde. Ein Längengrad von 1e300 hielt die Karte in
      einer Schleife fest, die ihn auf ±180° zurückrechnet. */
  const grad = (x, hoechstens) => (typeof x === 'number' && Math.abs(x) <= hoechstens);

  /** Die Nummer einer gemerkten Band. Die Schreibweise legt jeder Lauf neu
      fest: Aus „Idles" wurde „IDLES", aus „Queensrÿche" „Queensryche". Gefaltet
      wird erst, wenn ein Name so nicht dasteht; das dauert auf einem schwachen
      Telefon rund eine Sekunde. */
  let gefaltet = null;
  function bandFinden(name) {
    if (typeof name !== 'string' || bandNr.has(name)) return bandNr.get(name);
    if (!gefaltet) gefaltet = new Map(BANDS.map((n, i) => [FF.fold(n), i]));
    const kern = FF.fold(name);
    return kern ? gefaltet.get(kern) : undefined;
  }

  /** Ein gemerkter Filter in der Form, die `FF.PRUEFUNG` erwartet.

      Namen, die es nicht mehr gibt, fallen weg: Eine Band kann aus allen
      Quellen verschwinden. Bliebe ihre Nummer `undefined` stehen, träfe die
      Prüfung nie zu, und die Suche wäre stumm, ohne dass jemand sähe, warum.
      Wer fehlt, steht in `bands.weg`, damit die Seite es sagen kann. */
  function auspacken(roh) {
    const f = teil(roh);
    const ort = teil(f.home), z = teil(f.zeit), e = teil(f.entfernung), p = teil(f.preis);
    const g = teil(f.groesse), b = teil(f.bands), ge = teil(f.genre);

    const auswahl = new Map(), weg = [];
    for (const paar of alsListe(b.namen)) {
      const name = Array.isArray(paar) ? text(paar[0]) : '';
      const nr = bandFinden(name);
      if (nr !== undefined) auswahl.set(nr, paar[1] === 2 ? 2 : 1);
      else if (name) weg.push(name.slice(0, 60));
    }
    const genres = new Set();
    for (const key of alsListe(ge.keys)) {
      const nr = genreNr.get(key);
      if (nr !== undefined) genres.add(nr);
    }
    const stufen = alsListe(g.stufen);

    // Eine Suche, die in die Zukunft reicht, beginnt heute. Sonst zeigte sie
    // Monate nach dem Merken alles, was seither vorbei ist — der Bestand führt
    // Vergangenes 500 Tage lang. Liegt der ganze Zeitraum zurück, war das
    // Absicht und bleibt so.
    const zeit = { von: gueltigerTag(z.von), bis: gueltigerTag(z.bis),
                   ohneTermin: !!z.ohneTermin, abgesagte: !!z.abgesagte };
    const heute = FF.heute();
    if (zeit.von && zeit.von < heute && !(zeit.bis && zeit.bis < heute)) zeit.von = heute;
    return {
      home: grad(ort.lat, 90) && grad(ort.lon, 180)
        ? { lat: ort.lat, lon: ort.lon, land: text(ort.land) || undefined,
            label: text(ort.label) || `${ort.lat.toFixed(3)}, ${ort.lon.toFixed(3)}` }
        : null,
      zeit,
      entfernung: { an: !!e.an, bis: grenze(e.bis), ohneKoordinate: !!e.ohneKoordinate },
      // Eine Währung ohne Kurs wäre eine Grenze ohne Bedeutung
      preis: { an: !!p.an, bis: grenze(p.bis),
               waehrung: Object.prototype.hasOwnProperty.call(FF.KURSE, text(p.waehrung))
                 ? p.waehrung : 'EUR',
               ohnePreis: p.ohnePreis !== false },
      // Suchen von vor dem Größenfilter haben keinen: dann gilt jede Größe.
      // Die Stufen in der Reihenfolge der Seite, jede einmal.
      groesse: { an: !!g.an, stufen: FF.GROESSEN.filter((k) => stufen.includes(k)),
                 ohneAngabe: g.ohneAngabe !== false },
      // Suchen von vor diesem Haken zeigen wie bisher nur Festivals mit Lineup
      bands: { an: !!b.an, auswahl, weg, ohneLineup: !!b.ohneLineup },
      genre: { an: !!ge.an, auswahl: genres, ohneGenre: !!ge.ohneGenre },
    };
  }

  /** Eine gemerkte Suche wieder einstellen. Liefert die Bands, die der Bestand
      nicht mehr kennt: Ohne sie zeigt die Suche mehr, als sie soll. */
  function anwenden(eintrag) {
    const f = auspacken(eintrag.filter);
    state.home = f.home;
    Object.assign(state.zeit, f.zeit);
    Object.assign(state.entfernung, f.entfernung);
    Object.assign(state.preis, f.preis);
    // Eine Grenze gilt in ihrer Währung. Der nächste Wohnort machte sonst aus
    // „bis 1.500 kr" ein „bis 1.500 €".
    if (f.preis.bis !== null) state.preis.gewaehlt = true;
    Object.assign(state.groesse, f.groesse);
    state.bands.an = f.bands.an;
    state.bands.auswahl = f.bands.auswahl;
    state.bands.ohneLineup = f.bands.ohneLineup;
    state.genre.an = f.genre.an;
    state.genre.auswahl = f.genre.auswahl;
    state.genre.ohneGenre = f.genre.ohneGenre;
    // Alles beantwortet: Wer eine gemerkte Suche öffnet, will das Ergebnis
    // sehen und nicht sieben Fragen noch einmal durchklicken.
    for (const schritt of FF.KETTE) state.antwort[schritt] = true;
    state.offen = null;
    FF.formularZeigen();
    return f.bands.an ? f.bands.weg : [];
  }

  /** „Nicht mehr im Bestand: …" — oder nichts */
  const wegText = (weg) => (!weg.length ? '' : t('lists.bandsGone', {
    bands: weg.slice(0, 8).join(', ') + (weg.length > 8 ? ' …' : '') }));

  /* ---------------- Teilen ---------------- */

  /** Der Link trägt den ganzen Filter, auch den Wohnort. Ohne ihn fällt der
      Umkreis weg: Er hätte keinen Mittelpunkt mehr. */
  function alsLink(eintrag, ohneOrt = false) {
    const f = eintrag.filter;
    return location.origin + location.pathname + '#l=' + FF.packen({
      n: eintrag.name,
      f: !ohneOrt ? f
        : { ...f, home: null, entfernung: { ...f.entfernung, an: false, bis: null } },
    });
  }

  /** Eine geteilte Suche aus dem Adressfeld — oder nichts. */
  function ausLink() {
    const treffer = (location.hash || '').match(/[#&]l=([A-Za-z0-9_-]+)/);
    if (!treffer) return null;
    try {
      const kern = FF.auspacken(treffer[1]);
      if (!kern || !kern.f || typeof kern.f !== 'object' || Array.isArray(kern.f)) return null;
      return { name: String(kern.n || '').slice(0, 60) || t('lists.shared'),
               filter: kern.f, gesehen: FF.heute(), rueckstand: rueckstand() };
    } catch (_) {
      return null;                  // beschädigter Link, kein Grund zum Absturz
    }
  }

  /* ---------------- Was ist dazugekommen? ---------------- */

  // Seit wann wir was kennen: Register und Tagesrechnung stehen in daten.js,
  // weil auch die Karten ihre „neu"-Marken daraus lesen.
  const { NEU, tagNr } = FF;

  //: Der jüngste Lauf, den die geladenen Daten kennen, als Tagesnummer. Sie
  //: steht in beiden Registern hinten in jeder Zeile.
  const STAND = [...NEU.feste, ...NEU.bands]
    .reduce((bisher, zeile) => Math.max(bisher, zeile[zeile.length - 1]), 0);

  /* „Gelesen" heißt: Was in den geladenen Daten steht, kenne ich. Der Tag des
     Klicks sagt das allein nicht. Am Telefon zeigt der Service Worker oft
     zuerst noch die Daten der Vorwoche, und am Montag kommt der Lauf erst am
     Nachmittag. Wer dazwischen klickte, bekam den ganzen Lauf nie gemeldet, am
     21. Dezember 2026 waren das 834 Festivals. Deshalb steht neben dem Tag, um
     wie viele Tage die Daten ihm hinterherhinkten. */
  const rueckstand = () => tagNr(FF.heute()) - STAND;

  /** Bis zu welchem Lauf jemand Bescheid weiß. Was vor Weihnachten 2026
      gemerkt wurde, kennt nur den Tag und zählt weiter ab ihm. */
  const bekanntBis = (eintrag) => tagNr(eintrag.gesehen) - (Number(eintrag.rueckstand) || 0);

  /** Die Neuzugänge, auf die eine gemerkte Suche zutrifft.

      Die Bandregel ist hier eine andere als in der Liste, und das mit Absicht:
      Bei einem Festival, das schon vorher dastand, zählt nur, wer seither
      dazukam — sonst meldete Wacken jeden Tag aufs Neue dieselbe Band. Ein
      ganz neues Festival dagegen ist auch ohne Bandauswahl eine Meldung wert;
      es erfüllt ja die übrigen Bedingungen. */
  function treffer(eintrag) {
    const f = auspacken(eintrag.filter);
    const seit = bekanntBis(eintrag);
    const nachBands = f.bands.an && f.bands.auswahl.size;
    const raus = new Map();
    // Keine der gemerkten Bands steht mehr im Bestand: dann gibt es zu ihnen
    // auch nichts Neues. Sonst wäre plötzlich jedes neue Festival eine Meldung.
    if (f.bands.an && !f.bands.auswahl.size && f.bands.weg.length) return [];

    // Was vorbei ist, ist keine Neuigkeit mehr — auch dann nicht, wenn eine
    // Quelle nach dem Fest das ganze Lineup nachträgt.
    const passt = (i) => {
      const row = F[i];
      return !FF.vorbei(row) && PRUEFUNG.zeit(f, row) && PRUEFUNG.entfernung(f, row)
          && PRUEFUNG.preis(f, row) && PRUEFUNG.groesse(f, row) && PRUEFUNG.genre(f, row);
    };

    for (const [i, tag] of NEU.feste) {
      if (tag <= seit) continue;
      if (nachBands && !PRUEFUNG.bands(f, F[i], i)) continue;
      if (!passt(i)) continue;
      // Bei einem neuen Festival ist das ganze Lineup neu — genannt werden
      // die, wegen denen es hier steht.
      const meine = [...f.bands.auswahl.keys()]
        .filter((b) => sets[i].has(b)).map((b) => BANDS[b]);
      raus.set(i, { i, grund: 'neu', bands: meine });
    }

    if (nachBands) {
      for (const [i, b, tag] of NEU.bands) {
        if (tag <= seit || !f.bands.auswahl.has(b)) continue;
        const schon = raus.get(i);
        if (schon) continue;        // steht schon als ganz neues Festival da
        if (passt(i)) raus.set(i, { i, grund: 'lineup', bands: [] });
      }
      for (const [i, b, tag] of NEU.bands) {
        const e = raus.get(i);
        if (e && e.grund === 'lineup' && tag > seit && f.bands.auswahl.has(b)) {
          e.bands.push(BANDS[b]);
        }
      }
    }
    return [...raus.values()];
  }

  /* ---------------- Verwalten ---------------- */

  const alle = lesen;

  /** Kein Platz mehr für eine Suche dieses Namens? */
  const voll = (name) => lesen().filter((l) => l.name !== name).length >= HOECHSTENS;

  /** Warum eine Suche nicht gemerkt ist, als Schlüssel samt Werten */
  const warumNicht = (name) =>
    (voll(name) ? ['lists.full', { n: zahl(HOECHSTENS) }] : ['lists.noStore']);

  function merken(name) {
    const listen = lesen().filter((l) => l.name !== name);
    if (listen.length >= HOECHSTENS) return false;
    listen.unshift({ name, filter: einpacken(), gesehen: FF.heute(),
                     rueckstand: rueckstand() });
    return schreiben(listen);
  }

  function uebernehmen(eintrag) {
    const listen = lesen().filter((l) => l.name !== eintrag.name);
    if (listen.length >= HOECHSTENS) return false;
    listen.unshift(eintrag);
    return schreiben(listen);
  }

  function loeschen(name) {
    return schreiben(lesen().filter((l) => l.name !== name));
  }

  /** „Alles bis hier kenne ich" — der Ausgangspunkt fürs nächste Mal. */
  function gesehen(name) {
    const listen = lesen();
    const eintrag = listen.find((l) => l.name === name);
    if (!eintrag) return false;
    eintrag.gesehen = FF.heute();
    eintrag.rueckstand = rueckstand();
    return schreiben(listen);
  }

  /* ---------------- Anzeige ---------------- */

  function knopf(schluessel, tun) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'ghost small';
    b.textContent = t(schluessel);
    b.addEventListener('click', tun);
    return b;
  }

  /** Ein Neuzugang mit Termin und Ort — wer nachsieht, will beides mitlesen. */
  function neuzeile(e) {
    const row = F[e.i];
    const li = document.createElement('li');
    const name = document.createElement('b');
    name.textContent = row[SPALTE.NAME];
    const wo = [FF.termin(row),
                [row[SPALTE.STADT], FF.landname(row[SPALTE.LAND])].filter(Boolean).join(', ')]
      .filter(Boolean).join(' · ');
    const rest = document.createElement('span');
    rest.textContent = wo ? ' — ' + wo : '';
    li.append(name, rest);
    if (e.bands.length) {
      const bands = document.createElement('div');
      bands.className = 'hint';
      bands.textContent = t(e.grund === 'neu' ? 'lists.withBands' : 'lists.newBands',
                            { bands: e.bands.slice(0, 8).join(', ') });
      li.append(bands);
    }
    return li;
  }

  /** „Link kopieren" für eine Suche, dazu die Zeile, die sagt, was mitgeht.

      Im Link steht der Wohnort, bei einer Adresse samt Hausnummer. Wer ihn in
      eine Gruppe stellt, soll das vorher wissen; deshalb steht es schon da,
      bevor jemand klickt, und ein zweiter Knopf lässt den Wohnort weg. `holen`
      liefert die Suche erst beim Klick: Unter den Treffern ist es die, die
      gerade eingestellt ist. */
  function linkTeil(holen) {
    const ortIn = (eintrag) => (auspacken(eintrag.filter).home || {}).label;
    const ort = ortIn(holen());
    const zeile = document.createElement('p');
    zeile.className = 'hint';
    zeile.setAttribute('role', 'status');
    zeile.textContent = ort ? t('lists.linkHome', { ort }) : '';

    const kopierer = (schluessel, ohneOrt) => knopf(schluessel, async (ev) => {
      const eintrag = holen();
      const link = alsLink(eintrag, ohneOrt);
      try {
        await navigator.clipboard.writeText(link);
      } catch (_) {
        prompt(t(schluessel), link);   // ohne Zwischenablage
        return;
      }
      ev.target.textContent = t('lists.copied');
      setTimeout(() => { ev.target.textContent = t(schluessel); }, 2000);
      const drin = ortIn(eintrag);
      zeile.className = 'hint ok';
      zeile.textContent = [t('lists.copied') + '.',
        ohneOrt ? t('lists.linkNoHome') : drin ? t('lists.linkHome', { ort: drin }) : '',
      ].join(' ').trim();
    });
    const knoepfe = [kopierer('lists.share', false)];
    if (ort) knoepfe.push(kopierer('lists.shareNoHome', true));
    return { knoepfe, zeile };
  }

  function eintragZeichnen(l, neu) {
    const li = document.createElement('li');
    const kopf = document.createElement('div');
    kopf.className = 'wunsch-kopf';

    const name = document.createElement('b');
    name.textContent = l.name;
    kopf.append(name);

    if (neu.length) {
      const marke = document.createElement('span');
      marke.className = 'marke';
      marke.textContent = neu.length === 1 ? t('lists.newOne')
        : t('lists.newMany', { n: zahl(neu.length) });
      kopf.append(marke);
    }

    const teilen = linkTeil(() => l);
    const knoepfe = document.createElement('div');
    knoepfe.className = 'wunsch-knoepfe';
    knoepfe.append(
      knopf('lists.open', () => {
        // Der Satz über den Link gilt nicht mehr: Darunter steht eine andere Suche
        const weg = anwenden(l);
        linkMeldung = weg.length ? { art: 'warn', text: () => wegText(weg) } : null;
        hinweiseZeichnen();
        FF.zeichnen();
        FF.hin($('s-ergebnis'));
      }),
      ...teilen.knoepfe,
      knopf('lists.delete', () => {
        loeschen(l.name);
        zeichnen();
      }));
    kopf.append(knoepfe);
    li.append(kopf, teilen.zeile);

    if (neu.length) {
      const liste = document.createElement('ul');
      liste.className = 'wunsch-neu';
      for (const e of neu.slice(0, 25)) liste.append(neuzeile(e));
      li.append(liste, knopf('lists.read', () => {
        gesehen(l.name);
        zeichnen();
      }));
    }
    return li;
  }

  /** Die ganze Liste neu aufbauen, samt Kopfmeldung. */
  function zeichnen() {
    const listen = lesen();
    const abschnitt = $('s-wunsch');
    abschnitt.hidden = !listen.length;
    const ziel = $('wunsch-liste');
    ziel.innerHTML = '';

    let gesamt = 0;
    for (const l of listen) {
      // Eine beschädigte Suche reißt die übrigen nicht mit und lässt sich
      // weiter löschen
      let neu = [];
      try { neu = treffer(l); } catch (_) { /* dann ohne Neuigkeiten */ }
      gesamt += neu.length;
      ziel.append(eintragZeichnen(l, neu));
    }

    const kopf = $('wunsch-stat');
    kopf.textContent = !listen.length ? ''
      : gesamt === 0 ? t('lists.nothingNew')
      : gesamt === 1 ? t('lists.bannerOne')
      : t('lists.banner', { n: zahl(gesamt) });
    kopf.className = 'stat' + (gesamt ? ' ok' : '');
    merkenZeichnen();
    hinweiseZeichnen();
  }

  /** Die Meldungen über den Treffern und unter „Diese Suche merken". Geht das
      Merken nicht, stehen darunter die Knöpfe für den Link. */
  function hinweiseZeichnen() {
    for (const [id, m] of [['link-hinweis', linkMeldung], ['merk-hint', hinweis]]) {
      const el = $(id), neu = m ? m.text() : '';
      el.className = 'hint ' + (m ? m.art : '');
      // Nur bei Änderung: Ein Vorleseprogramm läse sie sonst jedes Mal vor
      if (el.textContent !== neu) el.textContent = neu;
    }
    const ziel = $('merk-link');
    ziel.innerHTML = '';
    if (!hinweis || !hinweis.link) return;
    const { knoepfe, zeile } = linkTeil(() => ({ name: $('merk-name').value.trim(),
                                                filter: einpacken() }));
    const reihe = document.createElement('div');
    reihe.className = 'wunsch-knoepfe';
    reihe.append(...knoepfe);
    ziel.append(reihe, zeile);
  }

  /** Nach einer anderen Einstellung ist auch der Link ein anderer, und nach
      einem anderen Wohnort stimmt der Satz über die Entfernungen nicht mehr. */
  function nachziehen() {
    if (linkMeldung || (hinweis && hinweis.link)) hinweiseZeichnen();
  }

  /** Der Knopf unter den Treffern: heißt „merken" oder „auffrischen". */
  function merkenZeichnen() {
    const feld = $('merk-name');
    if (!feld) return;
    const schon = lesen().some((l) => l.name === feld.value.trim());
    $('merk-speichern').textContent = t(schon ? 'lists.update' : 'lists.save');
  }

  function speichern() {
    const name = $('merk-name').value.trim();
    const geht = verfuegbar();      // ohne Speicher erst gar nicht nach dem Namen fragen
    if (geht && !name) {
      hinweis = { art: 'err', text: () => t('lists.needName') };
    } else if (geht && merken(name)) {
      hinweis = { art: 'ok', text: () => t('lists.saved', { name }) };
    } else {
      const grund = warumNicht(name);
      hinweis = { art: 'err', text: () => t(...grund) + ' ' + t('lists.linkInstead'), link: true };
    }
    zeichnen();
  }

  /** Beim Laden: eine geteilte Suche übernehmen, dann alles zeichnen. Nicht,
      wenn die Seite wegen eines neuen Tages neu lud (`weiter`): Ohne Speicher
      steht der Link noch im Adressfeld und nähme alles zurück, was seither
      daran geändert wurde. */
  function start(weiter) {
    $('merk-speichern').addEventListener('click', speichern);
    $('merk-name').addEventListener('input', merkenZeichnen);
    $('merk-name').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') speichern();
    });

    // Auch später noch: Wer den Link antippt, während die App schon offen
    // ist, bekommt keinen Seitenaufbau — nur ein neues Adressfeld.
    window.addEventListener('hashchange', geteiltesUebernehmen);
    if (!weiter) geteiltesUebernehmen();
    zeichnen();
  }

  /** Eine Suche aus dem Link einstellen, merken und sagen, was geschehen ist.
      Eingestellt wird sie auch ohne Speicher: Im privaten Fenster stand sonst
      die leere Startseite da, als wäre der Link kaputt. */
  function geteiltesUebernehmen() {
    const geteilt = ausLink();
    $('link-kaputt').hidden = !!geteilt || !linkKaputt();
    if (!geteilt) return;
    const { name } = geteilt;
    const schonDa = lesen().some((l) => l.name === name);
    const gemerkt = uebernehmen(geteilt);
    // Nicht gemerkt: Dann bleibt der Link im Adressfeld, und neu laden oder
    // ein Lesezeichen führt wieder hierher.
    if (gemerkt) history.replaceState(null, '', location.pathname + location.search);
    const weg = anwenden(geteilt);

    const folge = !gemerkt ? warumNicht(name)
      : [schonDa ? 'lists.linkReplaced' : 'lists.linkSaved'];
    const ort = state.home;
    linkMeldung = {
      art: gemerkt ? 'ok' : 'warn',
      text: () => [t('lists.linkOpened', { name }), t(...folge),
                   ort && state.home === ort ? t('lists.linkFrom', { ort: ort.label }) : '',
                   wegText(weg),
      ].filter(Boolean).join(' '),
    };
    FF.zeichnen();
    zeichnen();
    FF.hin($('s-ergebnis'));
  }

  /** Steht noch ein Link im Adressfeld, den niemand lesen konnte? Manche
      Programme schneiden lange Adressen ab, und mit 100 Festivals hat eine
      Merkliste fast 7.000 Zeichen. Ohne ein Wort dazu stünde nur die leere
      Startseite da. Links der Merkliste nimmt merkliste.js vorher heraus. */
  function linkKaputt() {
    if (!/[#&][lm]=/.test(location.hash || '')) return false;
    history.replaceState(null, '', location.pathname + location.search);
    window.scrollTo({ top: 0, behavior: 'instant' });
    return true;
  }

  Object.assign(FF, {
    wunsch: { start, zeichnen, nachziehen, alle, merken, loeschen, gesehen, einpacken,
              anwenden,
              alsLink, ausLink, treffer, tagNr, verfuegbar, NEU, HOECHSTENS },
  });
})();
