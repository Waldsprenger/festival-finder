/* Lädt die Skripte der Seite in node und stellt ihnen eine Frage. Gerufen von
   test_filter.py: Herein kommt JSON, hinaus geht je Fall eine Antwort.

   Jeder Fall bekommt eine frisch geladene Seite, damit kein Filter nachwirkt.
   Einen Bildschirm gibt es hier nicht. Die Filter brauchen keinen; greift ein
   Skript schon beim Laden nach `document`, endet der Lauf mit einem Fehler. */

'use strict';

const vm = require('node:vm');

const { skripte, jetzt, frage, faelle } =
  JSON.parse(require('node:fs').readFileSync(0, 'utf8'));

const programme = skripte.map(([datei, text]) => new vm.Script(text, { filename: datei }));

// `new Date()` nennt den Tag, an dem die Tests spielen, nicht den wirklichen
const uhr = new vm.Script(`{
  const Uhr = Date, JETZT = Uhr.parse('${jetzt}');
  globalThis.Date = class extends Uhr {
    constructor(...wann) { super(...(wann.length ? wann : [JETZT])); }
    static now() { return JETZT; }
  };
}`);

/** Die Seite, wie sie nach dem Laden dasteht: ihr FF. */
function laden(daten) {
  const fenster = vm.createContext({ DATA: daten, navigator: { languages: ['de'] } });
  fenster.window = fenster;
  for (const programm of [uhr, ...programme]) programm.runInContext(fenster);
  return fenster.FF;
}

/** Stellt einen Filter ein. Was er nicht nennt, bleibt auf der Vorgabe der
    Seite. Map und Set kennt JSON nicht, dort kommen Listen an. */
function einstellen(state, { home = null, ...schritte }) {
  state.home = home;
  for (const [schritt, werte] of Object.entries(schritte)) {
    for (const [name, wert] of Object.entries(werte)) {
      // Sonst bliebe ein Tippfehler im Test ohne Wirkung und fiele nicht auf
      if (!(name in state[schritt])) throw new Error(`zustand.js kennt ${schritt}.${name} nicht`);
      state[schritt][name] = wert;
    }
  }
  state.bands.auswahl = new Map(state.bands.auswahl);
  state.genre.auswahl = new Set(state.genre.auswahl);
}

const FRAGEN = {
  /** Was die Liste zeigt und wie viele nach jedem Schritt übrig sind */
  auswerten({ daten, filter }) {
    const FF = laden(daten);
    einstellen(FF.state, filter);
    return FF.auswerten();
  },

  /** Bleibt das Festival stehen? Gefragt wird auf beiden Wegen: wie die Liste
      und wie eine gemerkte Suche, deren Filter nicht der eingestellte ist. */
  bleibt({ daten, filter }) {
    const FF = laden(daten), andere = laden(daten);
    einstellen(FF.state, filter);
    einstellen(andere.state, { home: { lat: -41, lon: 175 }, preis: { waehrung: 'GBP' } });
    return {
      liste: FF.auswerten().treffer.includes(0),
      gemerkt: andere.KETTE.every((schritt) => andere.PRUEFUNG[schritt](
        FF.state, andere.F[0], schritt === 'bands' ? 0 : undefined)),
    };
  },

  heute: ({ daten }) => laden(daten).heute(),

  falten({ daten, namen }) {
    const { fold } = laden(daten);
    return namen.map(fold);
  },
};

process.stdout.write(JSON.stringify(faelle.map(FRAGEN[frage])));
