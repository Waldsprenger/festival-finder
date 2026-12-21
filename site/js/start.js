/* Die Verdrahtung: was welcher Handgriff auslöst.

   Alles Übrige steht in den Modulen davor. Diese Datei kennt nur die Felder
   der Seite und ruft an, wer zuständig ist. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { $, t, zahl, state } = FF;
  const heute = FF.heute();

  /* ---------------- Schritt 1: Ort ----------------
     Was unter dem Ortsfeld steht, wird als Schlüssel samt Werten gemerkt,
     nicht als Text: Ein Sprachwechsel setzt alle Texte der Seite zurück, und
     danach stand hier wieder die Bitte, einen Ort einzugeben — grün, obwohl
     längst einer gewählt war. */

  let ortMeldung = { klasse: 'hint', teile: [['home.statusStart']] };

  function ortStatusZeigen() {
    const el = $('home-status');
    el.className = ortMeldung.klasse;
    el.textContent = ortMeldung.teile.map(([schluessel, werte]) => t(schluessel, werte)).join('');
  }

  function ortStatus(klasse, ...teile) {
    ortMeldung = { klasse, teile };
    ortStatusZeigen();
  }

  /** Ohne Wohnort misst keine Entfernung — das steht beim Umkreis, sobald
      dort eine Grenze steht. */
  function kmHinweis() {
    const el = $('km-hint');
    el.className = 'hint';
    el.textContent = state.home || state.entfernung.bis === null ? '' : t('s3.needHome');
  }

  async function ortSetzen() {
    const eingabe = $('home').value;
    if (!eingabe.trim()) {
      ortStatus('hint err', ['home.statusStart']);
      return;
    }
    ortStatus('hint', ['home.statusSearching']);

    const treffer = await FF.wohnortSuchen(eingabe);
    if (!treffer || treffer.notFound) {
      state.home = null;
      ortStatus('hint err', treffer && treffer.notFound
        ? ['home.statusPlzUnknown', { code: treffer.notFound }]
        : ['home.statusNotFound']);
      kmHinweis();
      FF.zeichnen();
      return;
    }

    state.home = treffer;
    const teile = [['home.statusActive', { ort: treffer.label }]];
    if (treffer.ambiguous) {
      teile.push(['home.ambiguousPlz', {
        laender: treffer.ambiguous.join(', '),
        beispiel: `${eingabe.trim().split(/\s+/)[0]} ${treffer.ambiguous[0]}`,
      }]);
    }
    if (treffer.ambiguousName) teile.push(['home.ambiguousName', { n: treffer.ambiguousName }]);
    ortStatus('hint ok', ...teile);
    kmHinweis();

    // Die Währung folgt dem Wohnort, solange niemand selbst gewählt hat.
    if (!state.preis.gewaehlt) {
      state.preis.waehrung = FF.waehrungFuerLand(treffer.land);
      $('preis-waehrung').value = state.preis.waehrung;
      preisHinweis();
    }
    KARTE.zentrieren();
    FF.beantworten('ort');
  }

  /* ---------------- Schritt 2: Zeitraum ---------------- */

  /** Erklärt, warum ein Datum zurückgezogen wurde, und warnt vor
      Zeiträumen in der Vergangenheit. */
  function datumsHinweis(zuFrueh) {
    const el = $('date-hint');
    const z = state.zeit;
    const vergangen = (z.von && z.von < heute) || (z.bis && z.bis < heute);
    if (zuFrueh) {
      el.className = 'hint err';
      el.textContent = t('date.tooEarly', { datum: FF.datum(z.minDate) });
    } else if (vergangen) {
      el.className = 'hint warn';
      el.textContent = t('date.past');
    } else {
      el.className = 'hint';
      el.textContent = '';
    }
  }

  /* ---------------- Schritt 4: Preis ---------------- */

  /** Was die Grenzen in Euro bedeuten — bei fremder Währung nicht offensichtlich. */
  function preisHinweis() {
    const el = $('preis-hint');
    const p = state.preis;
    if (p.waehrung === 'EUR' || p.bis === null) {
      el.className = 'hint';
      el.textContent = '';
      return;
    }
    el.className = 'hint';
    el.textContent = t('s4.inEuro', {
      bis: FF.nachEuro(p.bis).toLocaleString(FF.sprache(),
                                             { maximumFractionDigits: 0 }) + ' €' });
  }

  /* ---------------- Felder nach dem Zustand ----------------
     Eine gemerkte Suche stellt den Zustand ein, nicht die Felder. Ohne
     diesen Abgleich stand nach dem Öffnen im Preisfeld die vorige Eingabe,
     „Ja" war nicht gedrückt, und wer „Ändern" wählte, sah einen leeren
     Schritt, obwohl er filterte. */

  const FILTERFRAGEN = ['entfernung', 'preis', 'groesse', 'bands', 'genre'];

  function formularZeigen() {
    // Ausgeschrieben als $('…'), damit die Prüfung der Feldnamen sie sieht
    const feld = (el, wert) => { el.value = wert ?? ''; };
    const haken = (el, an) => { el.checked = !!an; };

    feld($('home'), state.home ? state.home.label : '');
    if (state.home) ortStatus('hint ok', ['home.statusActive', { ort: state.home.label }]);
    else ortStatus('hint', ['home.statusStart']);
    // Die Datumsfelder zeigen, was jetzt gilt, auch wenn der Beginn auf heute
    // gerückt ist — und begrenzen einander wie nach einer Eingabe. Nur dass
    // eine gemerkte Suche vor dem Anfang des Bestands liegen kann: Dann bleibt
    // der Anfang die Untergrenze, sonst böte ein Kalender keinen Tag mehr an.
    const z = state.zeit;
    feld($('from'), z.von);
    feld($('to'), z.bis);
    $('from').max = z.bis && !(z.minDate && z.bis < z.minDate) ? z.bis : '';
    $('to').min = (z.von && !(z.minDate && z.von < z.minDate) ? z.von : z.minDate) || '';
    haken($('date-unknown'), state.zeit.ohneTermin);
    haken($('show-cancelled'), state.zeit.abgesagte);
    feld($('km-bis'), state.entfernung.bis);
    haken($('geo-unknown'), state.entfernung.ohneKoordinate);
    feld($('preis-bis'), state.preis.bis);
    feld($('preis-waehrung'), state.preis.waehrung);
    haken($('price-unknown'), state.preis.ohnePreis);
    for (const box of document.querySelectorAll('#groessen input')) {
      box.checked = state.groesse.stufen.includes(box.value);
    }
    haken($('size-unknown'), state.groesse.ohneAngabe);
    haken($('genre-unknown'), state.genre.ohneGenre);

    // Ja oder Nein — und ob der Inhalt dazu offen ist, wie nach einem Klick
    for (const name of FILTERFRAGEN) {
      const an = !!state[name].an;
      document.getElementById(name + '-inhalt').hidden = !an;
      for (const btn of document.querySelectorAll(`[data-wahl="${name}"]`)) {
        btn.setAttribute('aria-pressed', String((btn.dataset.wert === 'ja') === an));
      }
    }
    kmHinweis();
    preisHinweis();
    datumsHinweis(false);
    // Die Bandtreffer auch: Ihre Zahlen gelten dem Zeitraum, und ihre Knöpfe
    // zeigen, wer schon gewählt ist. Das Neuzeichnen danach übersieht den
    // neuen Zeitraum, weil die Genres hier schon neu gezählt haben.
    FF.bandauswahlZeichnen();
    FF.bandtrefferZeichnen();
    FF.genresZeichnen();
  }

  Object.assign(FF, { formularZeigen });

  /* ---------------- Karte ----------------
     Sie kommt erst auf Wunsch: Sie zeigt das Ergebnis, nicht die Frage — und
     ein Canvas, das niemand ansieht, würde bei jeder Änderung mitgezeichnet.
     Die Umrisse stehen in geo.js; die Karte wartet beim ersten Öffnen darauf. */

  let karteGestartet = false;

  function karteUmschalten(an) {
    state.karte = an;
    $('karte-block').hidden = !an;
    const knopf = $('karte-schalter');
    knopf.setAttribute('aria-expanded', String(an));
    knopf.textContent = t(an ? 'map.hide' : 'map.show');
    knopf.title = t(an ? 'map.hideTitle' : 'map.showTitle');
    if (!an) return;
    FF.geo().then((geo) => {
      if (!karteGestartet) {
        karteStarten(geo || {});
        karteGestartet = true;
      }
      // Erst jetzt hat das Canvas eine Breite - vorher wäre es 0 Pixel breit.
      if (state.karte) KARTE.zeichnen();
    });
  }

  function karteStarten(geo) {
    KARTE.start({
      t,
      sprache: FF.sprache,
      wohnort: () => state.home,
      umkreisAktiv: () => state.entfernung.an && !!state.home,
      umkreisBis: () => state.entfernung.bis,
      datenRahmen: () => FF.D.dataBox || null,
      welt: geo.world || [],
      weltFein: geo.worldFine || [],
      fineBox: geo.fineBox || null,
      // Ein Klick auf einen Pin springt zum Eintrag - notfalls muss die Karte
      // dafuer erst nachgezeichnet werden.
      aufPinKlick: (eintragId) => {
        const eintrag = FF.eintragZeigen(eintragId);
        if (!eintrag) return;
        eintrag.scrollIntoView({ behavior: 'smooth', block: 'center' });
        eintrag.classList.add('flash');
        setTimeout(() => eintrag.classList.remove('flash'), 1600);
      },
    });
  }

  /* ---------------- Kleinkram ---------------- */

  // Wann gesammelt wurde. `generated` ist der Bau — ältere Daten kennen nur ihn.
  const datenstand = () => FF.stand(FF.D.stand || FF.D.generated, t);

  function datenstandZeigen() {
    // Gezählt wird, was noch bevorsteht oder keinen Termin hat. Vergangene
    // Ausgaben führt der Bestand 500 Tage lang mit, finden lassen sie sich
    // aber nur mit einem Zeitraum, der zurückreicht.
    const kommend = FF.F.filter((r) => !FF.vorbei(r));
    const acts = new Set();
    for (const r of kommend) for (const b of r[FF.SPALTE.LINEUP]) acts.add(b);
    $('build-info').textContent = t('footer.build', {
      stand: datenstand(),
      f: zahl(kommend.length),
      a: zahl(acts.size),
    });
    // Jede Quelle hat ihren eigenen Stand: Was eine Woche nicht zu holen
    // war, kommt aus dem Lauf davor.
    const quellen = FF.D.quellen || [];
    const el = $('quellen-stand');
    el.hidden = !quellen.length;
    el.textContent = quellen.length ? t('footer.sources', {
      liste: quellen.map(([name, tag]) => `${name} ${FF.datum(tag)}`).join(', '),
    }) : '';
  }

  /** Zahl aus einem Feld; leer heißt „keine Grenze". */
  function feldZahl(el) {
    const roh = el.value.trim();
    if (!roh) return null;
    const wert = Number(roh);
    return Number.isFinite(wert) && wert >= 0 ? wert : null;
  }

  /* ---------------- Verdrahtung ---------------- */

  function init() {
    // Untergrenze des Kalenders: Monatsanfang des frühesten Festivals im
    // Datenbestand. Voreingestellt bleibt heute, sofern das darin liegt.
    const minDate = FF.D.minDate || '';
    state.zeit.minDate = minDate;
    if (minDate) { $('from').min = minDate; $('to').min = minDate; }
    state.zeit.von = minDate && heute < minDate ? minDate : heute;
    $('from').value = state.zeit.von;

    // Währungen, für die ein Kurs vorliegt. Ohne Kurs wäre eine Grenze in
    // dieser Währung eine Zahl ohne Bedeutung.
    const wahl = $('preis-waehrung');
    for (const code of Object.keys(FF.KURSE).sort()) {
      const o = document.createElement('option');
      o.value = code;
      o.textContent = code;
      wahl.append(o);
    }
    wahl.value = state.preis.waehrung;

    // --- Schritt 1: Ort
    $('locate').addEventListener('click', ortSetzen);
    $('home').addEventListener('keydown', (e) => { if (e.key === 'Enter') ortSetzen(); });
    $('ort-skip').addEventListener('click', () => {
      state.home = null;
      ortStatus('hint', ['s1.sumNone']);
      kmHinweis();
      FF.beantworten('ort');
    });

    // --- Schritt 2: Zeitraum. Die Felder begrenzen sich gegenseitig, damit
    //     kein leerer Zeitraum entstehen kann.
    const klemme = (wert) => (state.zeit.minDate && wert && wert < state.zeit.minDate)
      ? state.zeit.minDate : wert;

    $('from').addEventListener('change', (e) => {
      const eingabe = e.target.value;
      e.target.value = klemme(eingabe);
      state.zeit.von = e.target.value;
      $('to').min = state.zeit.von || state.zeit.minDate || '';
      if (state.zeit.bis && state.zeit.von && state.zeit.bis < state.zeit.von) {
        state.zeit.bis = state.zeit.von;
        $('to').value = state.zeit.bis;
      }
      datumsHinweis(eingabe && eingabe !== e.target.value);
      FF.zeichnen();
    });

    $('to').addEventListener('change', (e) => {
      const eingabe = e.target.value;
      e.target.value = klemme(eingabe);
      state.zeit.bis = e.target.value;
      $('from').max = state.zeit.bis || '';
      if (state.zeit.von && state.zeit.bis && state.zeit.von > state.zeit.bis) {
        state.zeit.von = state.zeit.bis;
        $('from').value = state.zeit.von;
      }
      datumsHinweis(eingabe && eingabe !== e.target.value);
      FF.zeichnen();
    });

    $('date-unknown').addEventListener('change', (e) => {
      state.zeit.ohneTermin = e.target.checked; FF.zeichnen();
    });
    $('show-cancelled').addEventListener('change', (e) => {
      state.zeit.abgesagte = e.target.checked; FF.zeichnen();
    });

    // --- Ja/Nein aller Filterfragen
    for (const btn of document.querySelectorAll('[data-wahl]')) {
      btn.addEventListener('click', () => {
        FF.wahlSetzen(btn.dataset.wahl, btn.dataset.wert === 'ja');
      });
    }
    for (const btn of document.querySelectorAll('[data-weiter]')) {
      btn.addEventListener('click', () => FF.beantworten(btn.dataset.weiter));
    }

    // --- Schritt 3: Entfernung
    const kmLesen = () => {
      state.entfernung.bis = feldZahl($('km-bis'));
      kmHinweis();
      FF.zeichnen();
    };
    $('km-bis').addEventListener('input', kmLesen);
    $('geo-unknown').addEventListener('change', (e) => {
      state.entfernung.ohneKoordinate = e.target.checked; FF.zeichnen();
    });

    // --- Schritt 4: Preis
    const preisLesen = () => {
      state.preis.bis = feldZahl($('preis-bis'));
      preisHinweis();
      FF.zeichnen();
    };
    $('preis-bis').addEventListener('input', preisLesen);
    $('preis-waehrung').addEventListener('change', (e) => {
      state.preis.waehrung = e.target.value;
      state.preis.gewaehlt = true;      // ab jetzt nicht mehr vom Ort überschreiben
      preisHinweis();
      FF.zeichnen();
    });
    $('price-unknown').addEventListener('change', (e) => {
      state.preis.ohnePreis = e.target.checked; FF.zeichnen();
    });

    // --- Schritt 5: Größe. Die Stufen in der Reihenfolge der Seite.
    const groessen = document.querySelectorAll('#groessen input');
    for (const box of groessen) {
      box.addEventListener('change', () => {
        state.groesse.stufen = [...groessen].filter((b) => b.checked).map((b) => b.value);
        FF.zeichnen();
      });
    }
    $('size-unknown').addEventListener('change', (e) => {
      state.groesse.ohneAngabe = e.target.checked; FF.zeichnen();
    });

    // --- Schritt 6: Bands
    let sucheTimer = null;
    $('band-search').addEventListener('input', () => {
      clearTimeout(sucheTimer);
      sucheTimer = setTimeout(FF.bandtrefferZeichnen, 120);
    });
    $('clear-bands').addEventListener('click', () => {
      state.bands.auswahl.clear();
      FF.bandauswahlZeichnen(); FF.bandtrefferZeichnen(); FF.zeichnen();
    });

    // --- Schritt 7: Genre
    $('clear-genres').addEventListener('click', () => {
      state.genre.auswahl.clear(); FF.genresZeichnen(); FF.zeichnen();
    });
    $('genre-unknown').addEventListener('change', (e) => {
      state.genre.ohneGenre = e.target.checked; FF.zeichnen();
    });

    // --- Ergebnis
    $('sort').addEventListener('change', (e) => {
      state.sortierung = e.target.value;
      FF.zeichnen();
    });
    $('karte-schalter').addEventListener('click', () => karteUmschalten(!state.karte));

    // --- Sprache: alles neu zeichnen, was Text aus dem Skript enthält
    FF.auswahlBauen(() => {
      ortStatusZeigen();
      kmHinweis();
      preisHinweis();
      FF.bandtrefferZeichnen();
      FF.bandauswahlZeichnen();
      FF.genresZeichnen();
      karteUmschalten(state.karte);
      datenstandZeigen();
      datumsHinweis(false);
      FF.zeichnen();
      FF.wunsch.zeichnen();
      FF.merkliste.zeichnen();
    });

    datenstandZeigen();
    datumsHinweis(false);
    FF.oberflaeche.hilfe();
    FF.oberflaeche.pwa();
    FF.oberflaeche.zaehler();
    FF.oberflaeche.rueckmeldung(t, datenstand);
    FF.oberflaeche.rechtstexte(t);
    FF.bandtrefferZeichnen();
    FF.bandauswahlZeichnen();
    FF.genresZeichnen();
    // Vor der ersten Liste, damit die Sterne gleich stimmen
    FF.merkliste.start();
    FF.zeichnen();
    FF.wunsch.start();

    // Die Geodaten im Leerlauf vorladen: Bis jemand „Suchen" drückt oder die
    // Karte öffnet, sind sie meist da — und der erste Bildaufbau wartet nicht.
    (window.requestIdleCallback || ((f) => setTimeout(f, 300)))(() => FF.geo());
  }

  document.addEventListener('DOMContentLoaded', init);
})();
