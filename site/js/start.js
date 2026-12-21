/* Die Verdrahtung: was welcher Handgriff auslöst.

   Alles Übrige steht in den Modulen davor. Diese Datei kennt nur die Felder
   der Seite und ruft an, wer zuständig ist. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { $, t, zahl, state } = FF;
  const heute = FF.heute();

  /* ---------------- Schritt 1: Ort ---------------- */

  async function ortSetzen() {
    const status = $('home-status');
    const eingabe = $('home').value;
    if (!eingabe.trim()) {
      status.className = 'hint err';
      status.textContent = t('home.statusStart');
      return;
    }
    status.className = 'hint';
    status.textContent = t('home.statusSearching');

    const treffer = await FF.wohnortSuchen(eingabe);
    if (!treffer || treffer.notFound) {
      state.home = null;
      status.className = 'hint err';
      status.textContent = treffer && treffer.notFound
        ? t('home.statusPlzUnknown', { code: treffer.notFound })
        : t('home.statusNotFound');
      FF.zeichnen();
      return;
    }

    state.home = treffer;
    status.className = 'hint ok';
    status.textContent = t('home.statusActive', { ort: treffer.label })
      + (treffer.ambiguous
          ? t('home.ambiguousPlz', {
              laender: treffer.ambiguous.join(', '),
              beispiel: `${eingabe.trim().split(/\s+/)[0]} ${treffer.ambiguous[0]}`,
            })
          : '')
      + (treffer.ambiguousName
          ? t('home.ambiguousName', { n: treffer.ambiguousName }) : '');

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
      $('home-status').className = 'hint';
      $('home-status').textContent = t('s1.sumNone');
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
      const el = $('km-hint');
      el.className = 'hint';
      el.textContent = state.home ? '' : t('s3.needHome');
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

    // --- Schritt 5: Bands
    let sucheTimer = null;
    $('band-search').addEventListener('input', () => {
      clearTimeout(sucheTimer);
      sucheTimer = setTimeout(FF.bandtrefferZeichnen, 120);
    });
    $('clear-bands').addEventListener('click', () => {
      state.bands.auswahl.clear();
      FF.bandauswahlZeichnen(); FF.bandtrefferZeichnen(); FF.zeichnen();
    });

    // --- Schritt 6: Genre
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
