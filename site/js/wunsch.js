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

  /* ---------------- Ablage ----------------
     Der Anwendungsspeicher kann fehlen: privates Fenster, abgeschaltet, voll.
     Dann gibt es eben keine gemerkten Suchen — die Seite läuft trotzdem. */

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

  /** Ein gemerkter Filter in der Form, die `FF.PRUEFUNG` erwartet.

      Namen, die es nicht mehr gibt, fallen weg: Eine Band kann aus allen
      Quellen verschwinden. Bliebe ihre Nummer `undefined` stehen, träfe die
      Prüfung nie zu, und die Suche wäre stumm, ohne dass jemand sähe, warum. */
  function auspacken(roh) {
    const f = teil(roh);
    const ort = teil(f.home), z = teil(f.zeit), e = teil(f.entfernung), p = teil(f.preis);
    const g = teil(f.groesse), b = teil(f.bands), ge = teil(f.genre);

    const auswahl = new Map();
    for (const paar of alsListe(b.namen)) {
      const nr = Array.isArray(paar) ? bandNr.get(paar[0]) : undefined;
      if (nr !== undefined) auswahl.set(nr, paar[1] === 2 ? 2 : 1);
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
      bands: { an: !!b.an, auswahl, ohneLineup: !!b.ohneLineup },
      genre: { an: !!ge.an, auswahl: genres, ohneGenre: !!ge.ohneGenre },
    };
  }

  /** Eine gemerkte Suche wieder einstellen. */
  function anwenden(eintrag) {
    const f = auspacken(eintrag.filter);
    state.home = f.home;
    Object.assign(state.zeit, f.zeit);
    Object.assign(state.entfernung, f.entfernung);
    Object.assign(state.preis, f.preis);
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
  }

  /* ---------------- Teilen ---------------- */

  function alsLink(eintrag) {
    return location.origin + location.pathname + '#l='
      + FF.packen({ n: eintrag.name, f: eintrag.filter });
  }

  /** Eine geteilte Suche aus dem Adressfeld — oder nichts. */
  function ausLink() {
    const treffer = (location.hash || '').match(/[#&]l=([A-Za-z0-9_-]+)/);
    if (!treffer) return null;
    try {
      const kern = FF.auspacken(treffer[1]);
      if (!kern || !kern.f || typeof kern.f !== 'object' || Array.isArray(kern.f)) return null;
      return { name: String(kern.n || '').slice(0, 60) || t('lists.shared'),
               filter: kern.f, gesehen: FF.heute() };
    } catch (_) {
      return null;                  // beschädigter Link, kein Grund zum Absturz
    }
  }

  /* ---------------- Was ist dazugekommen? ---------------- */

  // Seit wann wir was kennen: Register und Tagesrechnung stehen in daten.js,
  // weil auch die Karten ihre „neu"-Marken daraus lesen.
  const { NEU, tagNr } = FF;

  /** Die Neuzugänge, auf die eine gemerkte Suche zutrifft.

      Die Bandregel ist hier eine andere als in der Liste, und das mit Absicht:
      Bei einem Festival, das schon vorher dastand, zählt nur, wer seither
      dazukam — sonst meldete Wacken jeden Tag aufs Neue dieselbe Band. Ein
      ganz neues Festival dagegen ist auch ohne Bandauswahl eine Meldung wert;
      es erfüllt ja die übrigen Bedingungen. */
  function treffer(eintrag) {
    const f = auspacken(eintrag.filter);
    const seit = tagNr(eintrag.gesehen);
    const nachBands = f.bands.an && f.bands.auswahl.size;
    const raus = new Map();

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

  function merken(name) {
    const listen = lesen().filter((l) => l.name !== name);
    if (listen.length >= HOECHSTENS) return false;
    listen.unshift({ name, filter: einpacken(), gesehen: FF.heute() });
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

    const knoepfe = document.createElement('div');
    knoepfe.className = 'wunsch-knoepfe';
    knoepfe.append(
      knopf('lists.open', () => {
        anwenden(l);
        FF.zeichnen();
        $('s-ergebnis').scrollIntoView({ behavior: 'smooth', block: 'start' });
      }),
      knopf('lists.share', async (ev) => {
        try {
          await navigator.clipboard.writeText(alsLink(l));
          ev.target.textContent = t('lists.copied');
          setTimeout(() => { ev.target.textContent = t('lists.share'); }, 2000);
        } catch (_) {
          prompt(t('lists.share'), alsLink(l));   // ohne Zwischenablage
        }
      }),
      knopf('lists.delete', () => {
        loeschen(l.name);
        zeichnen();
      }));
    kopf.append(knoepfe);
    li.append(kopf);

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
  }

  /** Der Knopf unter den Treffern: heißt „merken" oder „auffrischen". */
  function merkenZeichnen() {
    const feld = $('merk-name');
    if (!feld) return;
    const schon = lesen().some((l) => l.name === feld.value.trim());
    $('merk-speichern').textContent = t(schon ? 'lists.update' : 'lists.save');
  }

  function speichern() {
    const hinweis = $('merk-hint');
    const name = $('merk-name').value.trim();
    if (!verfuegbar()) {
      hinweis.className = 'hint err';
      hinweis.textContent = t('lists.noStore');
      return;
    }
    if (!name) {
      hinweis.className = 'hint err';
      hinweis.textContent = t('lists.needName');
      return;
    }
    if (!merken(name)) {
      hinweis.className = 'hint err';
      hinweis.textContent = t('lists.full', { n: zahl(HOECHSTENS) });
      return;
    }
    hinweis.className = 'hint ok';
    hinweis.textContent = t('lists.saved', { name });
    zeichnen();
  }

  /** Beim Laden: eine geteilte Suche übernehmen, dann alles zeichnen. */
  function start() {
    $('merk-speichern').addEventListener('click', speichern);
    $('merk-name').addEventListener('input', merkenZeichnen);
    $('merk-name').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') speichern();
    });

    // Auch später noch: Wer den Link antippt, während die App schon offen
    // ist, bekommt keinen Seitenaufbau — nur ein neues Adressfeld.
    window.addEventListener('hashchange', geteiltesUebernehmen);
    geteiltesUebernehmen();
    zeichnen();
  }

  function geteiltesUebernehmen() {
    const geteilt = ausLink();
    if (!geteilt || !verfuegbar()) return;
    uebernehmen(geteilt);
    history.replaceState(null, '', location.pathname + location.search);
    anwenden(geteilt);
    FF.zeichnen();
    zeichnen();
  }

  Object.assign(FF, {
    wunsch: { start, zeichnen, alle, merken, loeschen, gesehen, anwenden,
              alsLink, ausLink, treffer, tagNr, verfuegbar, NEU, HOECHSTENS },
  });
})();
