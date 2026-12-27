/* Dreizehn Sprachen, eine Funktion.

   Die Texte stehen in i18n.js. Fehlt eine Übersetzung, greift Deutsch; die
   Seite bleibt damit auch bei unvollständiger Sprachdatei benutzbar. */

(() => {
  'use strict';

  // Auch ohne Festivaldaten: Die Meldung darüber braucht die Sprache
  const I18N = window.I18N || { SPRACHEN: { de: 'Deutsch' }, TEXTE: {} };
  const SPEICHER = 'ff.sprache';

  function startSprache() {
    try {
      const gemerkt = localStorage.getItem(SPEICHER);
      if (gemerkt && I18N.SPRACHEN[gemerkt]) return gemerkt;
    } catch (_) { /* Speicher gesperrt - dann eben die Browsersprache */ }
    // Alle eingestellten Sprachen der Reihe nach. Norwegisch meldet sich als
    // „nb", „no" oder „nn" — alle lesen Bokmål. Verglichen wird das ganze
    // Kürzel: „fil" (Filipino) begann wie „fi" und bekam Finnisch.
    const GLEICH = { no: 'nb', nn: 'nb' };
    for (const wunsch of [...(navigator.languages || []), navigator.language]) {
      const kurz = String(wunsch).split('-')[0].toLowerCase();
      if (I18N.SPRACHEN[GLEICH[kurz] || kurz]) return GLEICH[kurz] || kurz;
    }
    // Wer Dänisch oder Japanisch eingestellt hat, kommt mit Englisch weiter
    return 'en';
  }

  let sprache = startSprache();

  /** Übersetzt einen Schlüssel und ersetzt {platzhalter}. */
  function t(schluessel, werte) {
    const eintrag = I18N.TEXTE[schluessel];
    let text = eintrag ? (eintrag[sprache] ?? eintrag.de ?? '') : schluessel;
    if (werte) {
      for (const [k, v] of Object.entries(werte)) {
        text = text.split('{' + k + '}').join(String(v));
      }
    }
    return text;
  }

  const zahl = (n) => Number(n).toLocaleString(sprache);

  /** Zahlen, die in Hilfetexten vorkommen — aus den Daten statt aus dem Text.

      Eine Zahl im Hilfetext veraltet still: „rund 450 Festivals ohne Preis"
      stand in zehn Sprachen da, während es längst dreimal so viele waren.
      Gezählt wird im gewählten Zeitraum: „6.177 ohne Preis" stimmte für den
      ganzen Bestand, der Haken daneben betraf aber nur 2.265. */
  function hilfszahlen() {
    const { SPALTE, state } = FF;
    const F = FF.F.filter((r) => FF.PRUEFUNG.zeit(state, r));
    const wieViele = (liste, passt) => zahl(liste.filter(passt).length);
    return {
      gesamt: zahl(F.length),
      ohnePreis: wieViele(F, (r) => r[SPALTE.EUR] === null),
      ohneGenre: wieViele(F, (r) => !(r[SPALTE.GENRES] || []).length),
      ohneGroesse: wieViele(F, (r) => r[SPALTE.BESUCHER] == null),
      // Ohne Termin gibt es keinen Zeitraum — das zählt über alle
      ohneTermin: wieViele(FF.F, (r) => !r[SPALTE.VON]
                                        && (!r[SPALTE.ABGESAGT] || state.zeit.abgesagte)),
      // Die Grenzen der Größenstufen stehen einmal, in zustand.js
      klein: zahl(FF.GROESSE.klein),
      mittel: zahl(FF.GROESSE.mittel),
    };
  }

  const setzen = (attribut, wie) => {
    for (const el of document.querySelectorAll(`[${attribut}]`)) {
      wie(el, el.getAttribute(attribut));
    }
  };

  let zahlenFuer = null;        // der Zeitraum, für den die Zahlen dastehen

  /** Trägt die Zahlen in die Hilfetexte ein, sobald der Zeitraum ein anderer
      ist. Angefasst werden nur Texte, in denen eine Zahl steht. */
  function zahlenEintragen() {
    const zeitraum = FF.zeitraum();
    if (zeitraum === zahlenFuer) return;
    zahlenFuer = zeitraum;
    const zahlen = hilfszahlen();
    const mitZahl = (attribut, wie) => setzen(attribut, (el, k) => {
      if (t(k).includes('{')) wie(el, t(k, zahlen));
    });
    mitZahl('data-i18n', (el, text) => { el.textContent = text; });
    mitZahl('data-i18n-title', (el, text) => { el.title = text; });
  }

  /** Trägt alle ausgezeichneten Texte im Dokument neu ein. */
  function anwenden() {
    document.documentElement.lang = sprache;
    setzen('data-i18n', (el, k) => { el.textContent = t(k); });
    setzen('data-i18n-html', (el, k) => { el.innerHTML = t(k); });
    setzen('data-i18n-title', (el, k) => { el.title = t(k); });
    setzen('data-i18n-ph', (el, k) => { el.placeholder = t(k); });
    setzen('data-i18n-aria', (el, k) => { el.setAttribute('aria-label', t(k)); });
    setzen('data-i18n-content', (el, k) => { el.content = t(k); });
    zahlenFuer = null;
    zahlenEintragen();

    const titel = t('html.title');
    if (titel) document.title = titel;

    // Rechtstexte bleiben auf Deutsch - der Hinweis erscheint nur, wenn nötig
    const hinweis = FF.$('legal-note');
    if (hinweis) hinweis.hidden = !t('legal.germanOnly');
  }

  /** Baut die Sprachauswahl; `beiWechsel` zeichnet neu, was Text enthält. */
  function auswahlBauen(beiWechsel) {
    const wahl = FF.$('lang');
    if (!wahl) return;
    for (const [code, name] of Object.entries(I18N.SPRACHEN)) {
      const o = document.createElement('option');
      o.value = code;
      o.textContent = name;
      wahl.append(o);
    }
    wahl.value = sprache;
    wahl.addEventListener('change', () => {
      sprache = wahl.value;
      try { localStorage.setItem(SPEICHER, sprache); } catch (_) { /* egal */ }
      anwenden();
      beiWechsel();
    });
    anwenden();
  }

  Object.assign(FF, {
    t, zahl, anwenden, auswahlBauen, zahlenEintragen,
    sprache: () => sprache,
  });
})();
