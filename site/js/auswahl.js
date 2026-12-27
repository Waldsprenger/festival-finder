/* Bands suchen und wählen, Genres anklicken.

   Die Bandsuche läuft bei jedem Buchstaben über alle Namen, gut 50.000. Das
   dauert nur wenige Millisekunden. Teuer ist das Falten davor (siehe text.js):
   am Rechner 0,2 Sekunden, auf einem schwachen Telefon rund eine. Deshalb
   geschieht es nicht beim Start, sondern wenn die Bandfrage an der Reihe ist. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { $, t, zahl, state, D, BANDS, GENRES, bandFreq, genreFreq, fold } = FF;

  //: So viele Bandtreffer stehen höchstens in der Liste
  const HOECHSTENS = 80;

  const gefaltet = [];            // die gefalteten Namen, von vorn aufgefüllt

  function falten(bis = BANDS.length) {
    while (gefaltet.length < bis) gefaltet.push(fold(BANDS[gefaltet.length]));
  }

  /** Faltet im Hintergrund, in Stücken von 40 Millisekunden: So lange merkt
      niemand, dass die Seite beschäftigt ist, und bis die ersten Buchstaben
      getippt sind, ist es meist fertig. */
  let faltet = false;
  function vorfalten() {
    if (faltet) return;
    faltet = true;
    const stueck = () => {
      const ende = performance.now() + 40;
      while (gefaltet.length < BANDS.length && performance.now() < ende) {
        falten(Math.min(gefaltet.length + 100, BANDS.length));
      }
      if (gefaltet.length < BANDS.length) setTimeout(stueck);
    };
    setTimeout(stueck);
  }

  /* Kürzel und Zweitschreibweisen: In den Daten steht der ausgeschriebene
     Name, gesucht wird aber auch nach der Abkürzung. „TBS" führt deshalb zu
     The Butcher Sisters — angezeigt wird immer der ausgeschriebene Name, mit
     dem Kürzel als Hinweis dahinter. */
  const ALIAS = (D.bandAlias || []).map(([text, i]) => [fold(text), text, i]);
  const aliasVonBand = new Map();
  for (const [, text, i] of ALIAS) {
    if (!aliasVonBand.has(i)) aliasVonBand.set(i, []);
    aliasVonBand.get(i).push(text);
  }

  const genreName = (i) => t('genre.' + GENRES[i]);

  /* ---------------- Beispiele im Suchfeld ----------------
     Drei Namen als Platzhalter, bei jedem Besuch andere. Ein fester Vorschlag
     liest sich schnell wie eine Empfehlung; drei wechselnde zeigen, wonach das
     Feld überhaupt fragt. Genommen wird nur, was auch im Bestand steht —
     sonst stünde dort ein Name, den die Suche selbst nicht findet. */

  const VORSCHLAEGE = ['Alexander Marcus', 'HGich.T', 'SSIO', 'Lorna Shore',
                       'Heaven Shall Burn', 'Rise Against', 'Iron Maiden',
                       'Bring Me The Horizon', 'Pendulum', 'Skrillex'];

  const beispiele = (() => {
    // Die verbindliche Schreibweise aus den Daten, nicht die von oben:
    // dort steht „Bring Me the Horizon", klein geschrieben.
    const gesucht = new Set(VORSCHLAEGE.map((n) => n.toLowerCase()));
    const da = BANDS.filter((n) => gesucht.has(n.toLowerCase()));
    for (let i = da.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [da[i], da[j]] = [da[j], da[i]];
    }
    return da.slice(0, 3);
  })();

  function platzhalterSetzen() {
    const feld = $('band-search');
    if (feld && beispiele.length) {
      feld.placeholder = t('bands.placeholder', { bands: beispiele.join(', ') });
    }
  }

  /* ---------------- Bandsuche ---------------- */

  /** Alle Bands zu einem Suchtext. Vorn steht, wer genau so heißt, dann wer so
      anfängt, dann wer ein Wort mit diesem Anfang im Namen hat, dann der Rest;
      innerhalb davon, wer auf den meisten Festivals spielt.

      Nach Festivals allein geordnet, waren kurze Namen nicht zu wählen:
      „The The" stand hinter 739 anderen, gezeigt werden 80. */
  function treffer(term) {
    falten();
    const KEINER = 4;
    const rang = new Uint8Array(BANDS.length).fill(KEINER);
    const pruefen = (name, i) => {
      const r = name === term ? 0
        // Ein Buchstabe steckt fast überall — er findet nur, wer so heißt
        : term.length < 2 || !name.includes(term) ? KEINER
        : name.startsWith(term) ? 1
        : name.includes(' ' + term) ? 2 : 3;
      if (r < rang[i]) rang[i] = r;
    };
    gefaltet.forEach(pruefen);
    for (const [kurz, , i] of ALIAS) pruefen(kurz, i);     // Kürzel zählen wie der Name

    const alle = [];
    rang.forEach((r, i) => { if (r < KEINER) alle.push(i); });
    return alle.sort((a, b) => rang[a] - rang[b] || bandFreq[b] - bandFreq[a]
                               || (gefaltet[a] < gefaltet[b] ? -1 : 1));
  }

  function bandtrefferZeichnen() {
    platzhalterSetzen();          // auch nach einem Sprachwechsel
    FF.zaehlen();                 // Zahlen für den gewählten Zeitraum
    const term = fold($('band-search').value.trim());
    const alle = term ? treffer(term) : [];
    $('band-hint').textContent = alle.length ? t('bands.hintHits', { n: zahl(alle.length) })
      : term.length < 2 ? t('bands.hintMin', { n: zahl(BANDS.length) })
      : t('bands.hintNone');
    $('band-results').replaceChildren(...alle.slice(0, HOECHSTENS).map(bandZeile));
    $('band-more').textContent = alle.length > HOECHSTENS
      ? t('bands.more', { m: HOECHSTENS, n: zahl(alle.length) }) : '';
  }

  function bandZeile(i) {
    const li = document.createElement('li');
    const label = document.createElement('span');
    label.textContent = BANDS[i];
    if (aliasVonBand.has(i)) {
      const kurz = document.createElement('span');
      kurz.className = 'alias';
      kurz.textContent = t('bands.alsoKnown', { kurz: aliasVonBand.get(i).join(', ') });
      label.append(kurz);
    }
    const anzahl = document.createElement('span');
    anzahl.className = 'cnt';
    anzahl.textContent = !bandFreq[i] ? t('bands.festival0')
      : bandFreq[i] === 1 ? t('bands.festival1')
      : t('bands.festivals', { n: bandFreq[i] });

    const btn = document.createElement('button');
    const gewaehlt = state.bands.auswahl.has(i);
    btn.textContent = gewaehlt ? t('bands.chosenBtn') : t('bands.choose');
    btn.disabled = gewaehlt;
    btn.className = gewaehlt ? 'ghost' : '';
    btn.title = t(gewaehlt ? 'bands.chosenTitle' : 'bands.chooseTitle',
                  { band: BANDS[i] });
    btn.addEventListener('click', () => {
      state.bands.auswahl.set(i, 1);
      // Feld leeren, damit sich die nächste Band ohne Umweg tippen lässt
      const feld = $('band-search');
      feld.value = '';
      feld.focus();
      bandtrefferZeichnen();
      bandauswahlZeichnen();
      FF.zeichnen();
    });

    const links = document.createElement('div');
    links.append(label, document.createTextNode(' '), anzahl);
    li.append(links, btn);
    return li;
  }

  /** Eine Band aus einem Lineup in die Suche nehmen oder wieder heraus. Wer
      dort auf einen Namen klickt, will die Band suchen: Steht die Bandfrage
      auf „Nein", springt sie auf „Ja". Eine Band, die noch aus der Zeit vor
      dem „Nein" in der Auswahl steht, gilt dann wieder, statt herauszufallen. */
  function bandUmschalten(i) {
    const bands = state.bands;
    if (bands.an && bands.auswahl.has(i)) bands.auswahl.delete(i);
    else if (!bands.auswahl.has(i)) bands.auswahl.set(i, 1);
    bandauswahlZeichnen();
    bandtrefferZeichnen();
    if (bands.an) FF.zeichnen();
    else FF.wahlSetzen('bands', true);     // zeichnet ebenfalls neu
  }

  /** Wie viele der bis hier übrigen Festivals kein bekanntes Lineup haben.
      Von drei Vierteln ist keines bekannt: Findet sich eine Band nicht, heißt
      das nicht, dass sie nirgends spielt. */
  function lineupZahl(n, gesamt) {
    if (state.bands.an || state.offen === 'bands') vorfalten();
    $('lineup-hint').textContent = n
      ? t('lineupUnknown.count', { n: zahl(n), gesamt: zahl(gesamt) }) : '';
  }

  $('lineup-unknown').addEventListener('change', (e) => {
    state.bands.ohneLineup = e.target.checked;
    FF.zeichnen();
  });

  function bandauswahlZeichnen() {
    $('lineup-unknown').checked = !!state.bands.ohneLineup;
    const liste = $('chosen-list');
    liste.innerHTML = '';
    $('chosen-count').textContent = state.bands.auswahl.size;

    if (!state.bands.auswahl.size) {
      const li = document.createElement('li');
      li.className = 'hint';
      li.textContent = t('bands.empty');
      liste.append(li);
      return;
    }

    const eintraege = [...state.bands.auswahl.entries()]
      .sort((a, b) => FF.sammler().compare(BANDS[a[0]], BANDS[b[0]]));

    for (const [i, gewicht] of eintraege) {
      const li = document.createElement('li');
      li.className = 'chip' + (gewicht === 2 ? ' double' : '');

      const name = document.createElement('span');
      name.textContent = BANDS[i];

      const w = document.createElement('button');
      w.className = 'w';
      w.textContent = gewicht === 2 ? '×2' : '×1';
      w.title = t(gewicht === 2 ? 'bands.weightDouble' : 'bands.weightSingle');
      w.addEventListener('click', () => {
        state.bands.auswahl.set(i, gewicht === 2 ? 1 : 2);
        FF.fokusHalten(liste, bandauswahlZeichnen); FF.zeichnen();
      });

      const x = document.createElement('button');
      x.className = 'x';
      x.textContent = '×';
      x.title = t('bands.remove');
      x.addEventListener('click', () => {
        state.bands.auswahl.delete(i);
        FF.fokusHalten(liste, bandauswahlZeichnen); bandtrefferZeichnen(); FF.zeichnen();
      });

      li.append(name, w, x);
      liste.append(li);
    }
  }

  /* ---------------- Genres ----------------
     Die Quellen schreiben das Genre als Freitext (1.544 Schreibweisen).
     kern/genres.py fasst das zu Oberbegriffen zusammen; hier stehen nur noch
     deren Spaltennummern. */

  function genresZeichnen() {
    const liste = $('genre-list');
    if (!liste) return;
    liste.innerHTML = '';
    FF.zaehlen();                 // Zahlen für den gewählten Zeitraum

    const reihe = GENRES.map((_, i) => i)
      .sort((a, b) => FF.sammler().compare(genreName(a), genreName(b)));

    const frag = document.createDocumentFragment();
    for (const i of reihe) {
      const li = document.createElement('li');
      const btn = document.createElement('button');
      const an = state.genre.auswahl.has(i);
      btn.className = 'genre-chip' + (an ? ' on' : '');
      btn.setAttribute('aria-pressed', an ? 'true' : 'false');
      btn.title = t(an ? 'genre.removeTitle' : 'genre.addTitle',
                    { genre: genreName(i) });
      const name = document.createElement('span');
      name.textContent = genreName(i);
      const anzahl = document.createElement('span');
      anzahl.className = 'cnt';
      anzahl.textContent = zahl(genreFreq[i]);
      btn.append(name, anzahl);
      btn.addEventListener('click', () => {
        if (state.genre.auswahl.has(i)) state.genre.auswahl.delete(i);
        else state.genre.auswahl.add(i);
        FF.fokusHalten(liste, genresZeichnen);
        FF.zeichnen();
      });
      li.append(btn);
      frag.append(li);
    }
    liste.append(frag);

    $('genre-hint').textContent = !state.genre.auswahl.size ? t('genre.empty')
      : state.genre.auswahl.size === 1 ? t('genre.chosen1')
      : t('genre.chosen', { n: state.genre.auswahl.size });
  }

  Object.assign(FF, { bandtrefferZeichnen, bandauswahlZeichnen, bandUmschalten, lineupZahl,
                      genresZeichnen, genreName, aliasVonBand, beispiele });
})();
