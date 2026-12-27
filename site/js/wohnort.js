/* Von einer Eingabe zu einem Punkt auf der Erde — aus jedem Land.

   Wer seinen Wohnort eingibt, schreibt ihn, wie man ihn dort schreibt:
   „97209 Veitshöchheim", „Austin, TX", „SW1A 1AA", „〒100-0001 東京都千代田区",
   „1600 Pennsylvania Ave NW, Washington, DC 20500". Die Eingabe wird deshalb
   zuerst zerlegt — Postleitzahl, Ort, Bundesstaat, Land; was übrig bleibt,
   ist Straße und Hausnummer und spielt für einen Umkreis in Kilometern keine
   Rolle. Dann wird sie gegen die Verzeichnisse gelegt:

   1. geo.js: Postleitzahlen und alle Orte von DE/AT/CH, sonst Orte ab 15.000
      Einwohnern.
   2. orte.js: Orte ab 1.000 Einwohnern, Zweitnamen großer Städte
      („Warszawa", „Москва", „東京").
   3. plz.js: Postleitzahlen aus 117 Ländern, auf fünf Kilometer verdichtet.

   Alle drei laufen im Browser; die Eingabe verlässt das Gerät dabei nicht.
   orte.js und plz.js werden nur geholt, wenn die Eingabe sie braucht — wer
   „97209" eingibt, lädt keine von beiden.

   Passt ein Name auf mehrere Orte, entscheidet eine Wertung (siehe
   „Ortsnamen"), und ist sie knapp, nennt das Ergebnis die anderen mit.

   Erst wenn nichts davon passt, hilft Nominatim. Von selbst fragt die Suche
   dort nicht: Die Eingabe geht dabei an OpenStreetMap, also fragt die Seite
   vorher und ruft dann `wohnortDraussen`. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { D, fold } = FF;

  /* ---------------- Nachladen ---------------- */

  /* Die gebündelte Einzelseite trägt geo.js in sich, die beiden großen
     Dateien nicht, und Anfragen nach draußen sind dort gesperrt. Zu erkennen
     ist sie an den Rechtstexten, die nur dort in der Seite selbst stehen. */
  const einzelseite = () => !!document.querySelector('section#impressum');

  const geladen = {};
  function nachladen(datei, name) {
    if (einzelseite()) return Promise.resolve(null);
    if (!geladen[datei]) {
      const stand = (D.versionen || {})[datei];
      geladen[datei] = new Promise((fertig) => {
        if (window[name]) return fertig(window[name]);
        const laden = (src, sonst) => {
          const s = document.createElement('script');
          s.src = src;
          s.onload = () => fertig(window[name] || null);
          s.onerror = sonst;
          document.head.append(s);
        };
        const ohne = () => laden(`${datei}.js`, () => fertig(null));
        if (stand) laden(`${datei}.js?v=${stand}`, ohne); else ohne();
      }).then((inhalt) => {
        // Ein Aussetzer im Netz gilt nicht für immer: Der nächste Versuch
        // lädt neu.
        if (!inhalt) delete geladen[datei];
        return inhalt;
      });
    }
    return geladen[datei];
  }
  const grossesVerzeichnis = () => nachladen('orte', 'ORTE_WELT');
  const plzDerWelt = () => nachladen('plz', 'PLZ_WELT');

  /* ---------------- Entfernung ---------------- */

  function km(a, b) {
    const r = Math.PI / 180;
    const h = Math.sin((b.lat - a.lat) * r / 2) ** 2
      + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin((b.lon - a.lon) * r / 2) ** 2;
    return 12742 * Math.asin(Math.min(1, Math.sqrt(h)));
  }

  /* ---------------- Länder ---------------- */

  const ISO = new Set(D.laender || []);

  /* Ländernamen in den Sprachen, in denen Adressen geschrieben werden. Der
     Browser kennt sie (Intl.DisplayNames) — mitgeliefert wird nichts. */
  const SPRACHEN = ['de', 'en', 'fr', 'es', 'it', 'nl', 'pl', 'pt', 'ru', 'tr', 'ja', 'zh',
    'ko', 'ar', 'sv', 'da', 'nb', 'fi', 'cs', 'sk', 'hu', 'ro', 'el', 'uk', 'he', 'hi', 'th',
    'vi', 'id', 'hr', 'sr', 'bg', 'sl', 'lt', 'lv', 'et', 'is', 'ca', 'fa', 'ms'];
  const LAND_NEBENNAMEN = {
    usa: 'US', 'u s a': 'US', 'u s': 'US', america: 'US', 'united states of america': 'US',
    uk: 'GB', 'u k': 'GB', 'great britain': 'GB', britain: 'GB', england: 'GB',
    scotland: 'GB', wales: 'GB', 'northern ireland': 'GB', holland: 'NL', uae: 'AE',
    'czech republic': 'CZ', turkey: 'TR', 'south korea': 'KR', korea: 'KR',
    'ivory coast': 'CI', burma: 'MM', vatican: 'VA', macedonia: 'MK', swaziland: 'SZ',
  };
  let landNamen = null;
  const sprachenOffen = [...SPRACHEN];
  /** Alle Ländernamen; mit `eine` nur ein Stück weiter, siehe `vorbereiten`. */
  function laenderNamen(eine = false) {
    const setze = (name, cc) => {
      const f = fold(name);
      if (f && !landNamen.has(f)) landNamen.set(f, cc);
    };
    if (!landNamen) {
      landNamen = new Map();
      for (const [name, cc] of Object.entries(LAND_NEBENNAMEN)) setze(name, cc);
    }
    while (sprachenOffen.length) {
      let namen;
      try { namen = new Intl.DisplayNames([sprachenOffen.shift()], { type: 'region' }); } catch (_) { continue; }
      for (const cc of ISO) {
        try { const n = namen.of(cc); if (n && n !== cc) setze(n, cc); } catch (_) { /* unbekannt */ }
      }
      if (eine) break;
    }
    return landNamen;
  }

  /* Fahrzeug- und Landeskennzeichen vor Postleitzahlen: „D-97209", „CH-8001". */
  const KENNZEICHEN = { D: 'DE', A: 'AT', F: 'FR', I: 'IT', L: 'LU', B: 'BE', S: 'SE', N: 'NO',
    P: 'PT', E: 'ES', H: 'HU', M: 'MT', FIN: 'FI', SLO: 'SI', EST: 'EE', IRL: 'IE', AND: 'AD',
    FL: 'LI', RSM: 'SM', RUS: 'RU', SRB: 'RS', MNE: 'ME', BIH: 'BA', USA: 'US' };
  const kennzeichen = (k) => KENNZEICHEN[k] || (ISO.has(k) ? k : '');

  /* Woher die Seite kommt, verrät der Browser: „en-US", „pt-BR". Ohne Region
     zählt die Sprache — außer Englisch, das in zu vielen Ländern zu Hause ist. */
  const SPRACHLAND = { de: 'DE', fr: 'FR', es: 'ES', it: 'IT', nl: 'NL', pl: 'PL', pt: 'PT',
    ru: 'RU', tr: 'TR', ja: 'JP', ko: 'KR', zh: 'CN', sv: 'SE', da: 'DK', nb: 'NO', nn: 'NO',
    no: 'NO', fi: 'FI', cs: 'CZ', sk: 'SK', hu: 'HU', ro: 'RO', el: 'GR', uk: 'UA', he: 'IL',
    bg: 'BG', hr: 'HR', sl: 'SI', lt: 'LT', lv: 'LV', et: 'EE', is: 'IS', th: 'TH', vi: 'VN',
    id: 'ID' };
  //: Von diesen Ländern kennt geo.js jeden Ort und jede Postleitzahl
  const DACH = ['DE', 'AT', 'CH'];
  function heimatLaender() {
    const liste = [];
    let deutsch = false;
    [...(navigator.languages || [navigator.language || '']), FF.sprache()].forEach((tag, i) => {
      const [sprache, ...rest] = String(tag || '').toLowerCase().split('-');
      // „en-US" steht als Ausweichsprache in fast jedem Browser. Etwas über
      // das Land verrät es nur an erster Stelle.
      if (i && sprache === 'en') return;
      const region = rest.find((t) => /^[a-z]{2}$/.test(t));
      const cc = region ? region.toUpperCase() : SPRACHLAND[sprache];
      if (cc && !liste.includes(cc)) liste.push(cc);
      deutsch = deutsch || sprache === 'de';
    });
    // Wer Deutsch liest, wohnt in einem von drei Ländern
    if (deutsch) for (const cc of DACH) if (!liste.includes(cc)) liste.push(cc);
    return liste;
  }

  /* Schweizer hängen den Kanton an: „Buchs SG", „Wil (SG)", „Baden AG". Als
     Landeskürzel gelesen läge das in Singapur und auf Antigua. */
  const KANTONE = new Set(('AG AI AR BE BL BS FR GE GL GR JU LU NE NW OW SG SH SO SZ TG TI UR '
    + 'VD VS ZG ZH').split(' '));
  /** Die Länder, die ein Kürzel aus zwei Buchstaben meinen kann. */
  const laenderZu = (kuerzel) => [ISO.has(kuerzel) ? kuerzel : '', KANTONE.has(kuerzel) ? 'CH' : '']
    .filter(Boolean);

  let festivalsJeLand = null;
  function festivalsIn(cc) {
    if (!festivalsJeLand) {
      festivalsJeLand = new Map();
      for (const r of FF.F) {
        const land = r[FF.SPALTE.LAND];
        festivalsJeLand.set(land, (festivalsJeLand.get(land) || 0) + 1);
      }
    }
    return festivalsJeLand.get(cc) || 0;
  }

  /** Wie nah liegt ein Land? Das eigene zählt zehnfach — das des Browsers und
      das des schon gesetzten Wohnorts —, weitere Heimatländer fünffach, die
      übrigen ein- bis dreifach, je nachdem, wie viele Festivals es dort gibt:
      Gemeint ist eher Valencia in Spanien als das in Venezuela. */
  function landWert(cc, heimat) {
    if (cc === heimat[0] || (FF.state.home && FF.state.home.land === cc)) return 10;
    if (heimat.includes(cc)) return 5;
    return 1 + Math.min(2, festivalsIn(cc) / 50);
  }

  /* ---------------- Bundesstaaten ---------------- */

  /** fold(Kürzel oder Name) → Bundesstaaten. „WA" ist Washington und
      Western Australia, „NT" das Northern Territory und die Northwest
      Territories — beide bleiben im Rennen, der Ort entscheidet. */
  let staatNamen = null;
  function staatenTabelle(geo) {
    if (staatNamen) return staatNamen;
    staatNamen = new Map();
    for (const [cc, staaten] of Object.entries(geo.verwaltung || {})) {
      for (const [kuerzel, [lat, lon, name]] of Object.entries(staaten)) {
        const eintrag = { cc, kuerzel, lat, lon, name };
        for (const schluessel of [`k:${kuerzel}`, `n:${fold(name)}`]) {
          if (!staatNamen.has(schluessel)) staatNamen.set(schluessel, []);
          staatNamen.get(schluessel).push(eintrag);
        }
      }
    }
    return staatNamen;
  }

  /* ---------------- Postleitzahlen erkennen ---------------- */

  const L = '(?<![\\p{L}\\p{N}])', R = '(?![\\p{L}\\p{N}])';
  const muster = (quelle) => new RegExp(L + quelle + R, 'gu');

  /* Ganze Postleitzahlen, deren Verzeichnis nur den vorderen Teil kennt: In
     Großbritannien, Kanada und Irland führt GeoNames den Bezirk, in den
     Niederlanden die Ziffern, in den USA die fünfstellige ZIP. */
  const SONDERFORMEN = [
    { re: muster('([A-Z]{1,2}\\d[A-Z\\d]?)\\s?\\d[A-Z]{2}'), laender: ['GB', 'IM', 'JE', 'GG'] },
    { re: muster('([A-Z]\\d[A-Z])\\s?\\d[A-Z]\\d'), laender: ['CA'] },
    { re: muster('([AC-FHKNPRTV-Y]\\d{2}|D6W)\\s?[0-9AC-FHKNPRTV-Y]{4}'), laender: ['IE'] },
    { re: muster('(\\d{5})[-\\s]\\d{4}'), laender: ['US', 'PR', 'GU', 'VI'] },
    { re: muster('[A-Z](\\d{4})[A-Z]{3}'), laender: ['AR'] },
    { re: muster('([A-Z]{3})\\s?\\d{4}'), laender: ['MT'] },
  ];
  // Vier Ziffern und zwei Buchstaben: „1012 AB" in den Niederlanden — oder
  // eine Postleitzahl mit Land oder Kanton, „1010 AT", „2000 AU", „9000 SG"
  const VIER_ZWEI = muster('(\\d{4})\\s?([A-Z]{2})');
  // Ziffern mit höchstens einem Trenner: „97209", „114 55", „100-0001", „01310-100"
  const ZIFFERN = muster('(\\d{2,7})(?:[-\\s](\\d{2,5}))?');
  // Mit Kennzeichen davor: „D-97209", „CH-8001", „LV-1050", „AD500"
  const MIT_KENNZEICHEN = muster('([A-Z]{1,3})-?\\s?(\\d{3,6})');
  // Ein Bezirk allein: „SW1A", „M5V", „D02"
  const BEZIRK = muster('([A-Z]{1,2}\\d[A-Z\\d]?)');

  const formVon = (code) => code.replace(/[A-Z]/g, 'A').replace(/\d/g, '9')
    .replace(/[\s.-]+/g, '-');
  // Gesetzt von `suchen`, sobald geo.js da ist
  let formenTabelle = {};
  const schluessel = (code) => code.replace(/[^0-9A-Z]/g, '');

  /** Alle Stellen eines Textstücks, die eine Postleitzahl sein könnten —
      und die Länder, die dabei genannt sind („2000 AU", „D-97209"). */
  function plzKandidaten(text, teil) {
    const gross = text.toUpperCase();
    const gefunden = [];
    const laender = [];
    const kuerzel = [];
    const dazu = (roh, code, nurIn, rang, index, formPruefen = false) => gefunden.push({
      roh: roh.trim(), schluessel: schluessel(code), form: formVon(code.trim()),
      laender: nurIn, rang, teil, index, formPruefen,
    });
    for (const { re, laender: nurIn } of SONDERFORMEN) {
      for (const m of gross.matchAll(re)) dazu(m[0], m[1], nurIn, 0, m.index);
    }
    for (const m of gross.matchAll(VIER_ZWEI)) {
      // „1052 Le Mont", „9434 Au": So schreibt man ein Wort, kein Kürzel
      if (/^\p{Lu}\p{Ll}$/u.test(text.slice(m.index, m.index + m[0].length).slice(-2))) continue;
      const moeglich = laenderZu(m[2]);
      if (moeglich.length) {
        laender.push(...moeglich);
        dazu(m[1], m[1], moeglich, 0, m.index, true);
      }
      dazu(m[0], m[1], ['NL'], 0, m.index);
    }
    for (const m of gross.matchAll(MIT_KENNZEICHEN)) {
      const cc = kennzeichen(m[1]);
      // „IN 46201" ist Indiana, keine indische Postleitzahl: Die Form muss passen
      if (cc) dazu(m[0], m[2], [cc], 0, m.index, true);
      // Das Kürzel davor ist ein Land oder ein Bundesstaat: „D-97209", „IL 62701"
      if (KENNZEICHEN[m[1]]) laender.push(KENNZEICHEN[m[1]]); else kuerzel.push(m[1]);
    }
    for (const m of gross.matchAll(ZIFFERN)) {
      dazu(m[0], m[0], null, 1, m.index);
      // „12 28013": vielleicht Hausnummer und Postleitzahl. Nicht aber
      // „01310-100" — das ist als Ganzes eine brasilianische Postleitzahl.
      if (m[2] && !(formenTabelle[formVon(m[0])] || []).length) {
        if (m[1].length >= 3) dazu(m[1], m[1], null, 2, m.index);
        if (m[2].length >= 3) dazu(m[2], m[2], null, 2, m.index + m[0].lastIndexOf(m[2]));
      }
    }
    for (const m of gross.matchAll(BEZIRK)) dazu(m[0], m[1], ['GB', 'IM', 'JE', 'GG', 'IE', 'CA'], 3, m.index);
    return { kandidaten: gefunden, laender, kuerzel };
  }

  /** Wo eine Postleitzahl liegt — in jedem Land, in dem es sie gibt. */
  function plzNachschlagen(k, geo, welt) {
    const formen = geo.plzFormen || {};
    let laender = k.laender || formen[k.form] || [];
    if (k.formPruefen) laender = laender.filter((cc) => (formen[k.form] || []).includes(cc));
    const treffer = [];
    for (const cc of laender) {
      if (cc === 'DE' || cc === 'AT' || cc === 'CH') {
        const p = (geo.plz || []).find((e) => e[0] === k.schluessel && e[4] === cc);
        if (p) treffer.push({ cc, lat: p[2], lon: p[3], ort: p[1], k });
        continue;
      }
      const tabelle = welt && welt[cc];
      if (!tabelle) continue;
      // Der längste bekannte Anfang: Verdichtet ist auf fünf Kilometer
      let p = null;
      for (let n = k.schluessel.length; !p && n >= Math.max(1, k.schluessel.length - 2); n--) {
        p = tabelle[k.schluessel.slice(0, n)];
      }
      // Brasilien führt nur je Stadt einen Code („01000-000" für São Paulo).
      // Passt die Form nur zu einem Land, genügt der ähnlichste Code dort.
      if (!p && laender.length === 1) p = aehnlichsterCode(tabelle, k.schluessel);
      if (p) treffer.push({ cc, lat: p[0], lon: p[1], ort: '', k });
    }
    return treffer;
  }

  /** Der Code mit dem längsten gemeinsamen Anfang, mindestens zwei Zeichen. */
  const sortiert = new WeakMap();
  function aehnlichsterCode(tabelle, code) {
    let schluessel = sortiert.get(tabelle);
    if (!schluessel) { schluessel = Object.keys(tabelle).sort(); sortiert.set(tabelle, schluessel); }
    let lo = 0, hi = schluessel.length;
    while (lo < hi) { const mitte = (lo + hi) >> 1; if (schluessel[mitte] < code) lo = mitte + 1; else hi = mitte; }
    const gemeinsam = (s) => { let n = 0; while (n < s.length && s[n] === code[n]) n++; return n; };
    const nachbarn = [schluessel[lo - 1], schluessel[lo]].filter(Boolean);
    const bester = nachbarn.sort((a, b) => gemeinsam(b) - gemeinsam(a))[0];
    return bester && gemeinsam(bester) >= 2 ? tabelle[bester] : null;
  }

  /* ---------------- Ortsnamen ----------------
     Einen Namen tragen oft viele Orte, und im Alltag schreibt kaum jemand den
     ganzen: „Landau" ist meist Landau in der Pfalz, so heißt aber auch ein
     kleiner Ort in Hessen, und „Straßburg" gibt es außer im Elsass auch im
     Odenwald. Deshalb gewinnt nicht der erste Treffer, sondern der höchste
     Wert:

       Einwohner in Tausend (mindestens 0,5)
       × Name     Hauptname 1, Zweitname 0,5, Kurzform siehe `kurzform`
       × Land     das eigene 10, weitere Heimatländer 5, andere 1 bis 3
       × Schrift  20, wenn auch die Akzente stimmen: Wer „Åbo" schreibt, meint
                  Turku und nicht das „Abo" in Osttimor. */

  // „St. Gallen" steht im Verzeichnis als „Sankt Gallen", „St. Étienne" als
  // „Saint-Étienne": Für den Vergleich ist alles ein „st".
  const mitSt = (s) => s.replace(/\b(?:sankt|saint|sainte|sint|ste)\b/g, 'st');
  const schluesselVon = (name) => mitSt(fold(name));
  /** Dieselben Buchstaben samt Akzenten. „ß" und „ss" gelten als gleich,
      Bindestrich und Leerzeichen auch. */
  const schreibweise = (name) => name.normalize('NFC').toLowerCase().replace(/ß/g, 'ss')
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

  // Amtliche Zusätze, die niemand mitspricht: „Hansestadt Stade", „Ostseebad
  // Binz", „Universitäts- und Hansestadt Greifswald", „Eisleben Lutherstadt"
  const ZUSATZ = 'hansestadt|lutherstadt|universit[aä]tsstadt|landeshauptstadt';
  const AMTLICH = new RegExp(`^(?:(?:universit[aä]ts [au]nd )?(?:${ZUSATZ})|stadt|gemeinde|heilbad`
    + `|(?:luft)?kurort|(?:ost|nord)?seebad) (?=\\S)| (?:${ZUSATZ})$`, 'g');
  const ohneAmtliches = (name) => name.replace(AMTLICH, '');

  // Dahinter steht nur noch die Lage: „Marburg an der Lahn", „Weil am Rhein".
  // Als letztes Wort eines Namens taugt keines davon.
  const BINDEWOERTER = new Set(('am im an in auf bei vor zu zum zur ob unter der die das den dem a b d '
    + 'i o u v de du des del della di da do dos of on upon by op aan sur sous les lez en aux sul nad pod')
    .split(' '));

  // In `staatOrte` steht der Bundesstaat vor den Einwohnern
  const staatVon = (e) => (typeof e[4] === 'string' ? e[4] : '');
  const einwohner = (e) => (staatVon(e) ? e[5] : e[4]) || 0;

  /** Was zählt ein Ort, von dessen Namen nur der Anfang dasteht? In DE/AT/CH
      lässt man bei Städten die Lage weg („Marburg") und sagt oft nur die
      vordere Hälfte („Villingen"), bei Dörfern seltener. Anderswo ist der
      volle Name der übliche: „Dana" ist nicht Dana Point. */
  function kurzform(e, naechstes) {
    if (!DACH.includes(e[3])) return 0.05;
    if (einwohner(e) < 5) return 0.2;
    return BINDEWOERTER.has(naechstes) ? 1 : 0.5;
  }

  /* Gefaltete Namen je Verzeichnis, einmal berechnet. `namen` führt vom ganzen
     Namen zu den Einträgen, `auch` von dem, was man stattdessen schreibt,
     `lange` vom ersten Wort zu den Namen aus mehreren Wörtern. */
  const verzeichnisse = new WeakMap();
  /** Das Register zu einem Verzeichnis; mit `stueck` nur so viele Einträge
      weiter, siehe `vorbereiten`. */
  function register(liste, stueck = liste.length) {
    let reg = verzeichnisse.get(liste);
    if (!reg) {
      reg = { bis: 0, namen: new Map(), auch: new Map(), lange: new Map() };
      verzeichnisse.set(liste, reg);
    }
    for (const ende = Math.min(liste.length, reg.bis + stueck); reg.bis < ende; reg.bis++) {
      eintragen(reg, liste[reg.bis]);
    }
    return reg;
  }

  function eintragen({ namen, auch, lange }, e) {
    const merke = (karte, name, wert) => {
      const da = karte.get(name);
      if (da) da.push(wert); else karte.set(name, [wert]);
      return !da;
    };
    const ganz = schluesselVon(e[0]);
    if (!ganz) return;
    const luecke = ganz.indexOf(' ');
    if (merke(namen, ganz, e) && luecke > 0) merke(lange, ganz.slice(0, luecke), ganz);
    const weitere = luecke > 0 ? [ohneAmtliches(ganz)] : [];
    // „Tuebingen": mit fremder Tastatur oder aus Gewohnheit umschrieben
    if (/[äöü]/i.test(e[0])) {
      weitere.push(schluesselVon(e[0].replace(/ä/gi, 'ae').replace(/ö/gi, 'oe').replace(/ü/gi, 'ue')));
    }
    // „Halle (Saale)", „Neukirch/Lausitz": dahinter steht die Gegend. Nur
    // außerhalb Deutschlands ist es ein zweiter Name: „Biel/Bienne".
    if (/[/(]/.test(e[0])) {
      const stuecke = e[0].split(/[/(]/);
      weitere.push(ohneAmtliches(schluesselVon(stuecke[0])));
      if (e[3] !== 'DE' && e[0].includes('/')) weitere.push(schluesselVon(stuecke[1]));
    }
    for (const name of new Set(weitere)) if (name && name !== ganz) merke(auch, name, [e, 1]);
    // „Kissingen" sagt mancher zu Bad Kissingen
    if (ganz.startsWith('bad ')) merke(auch, ganz.slice(4), [e, 0.25]);
  }

  /* Namen, die den Verzeichnissen fehlen. GeoNames-Zweitnamen kommen erst ab
     100.000 Einwohnern mit, und auch das nur in orte.js; Venedig, Luxemburg
     und Meran sind kleiner. Lage und Größe stehen in geo.js, hier nur, wie
     der Ort sonst noch heißt. */
  const AUCH_GENANNT = {
    DE: { Freiburg: 'Freiburg im Breisgau, Freiburg i. Br.', 'Mülheim': 'Mülheim an der Ruhr',
          Offenbach: 'Offenbach am Main',
          // Inseln nach ihrem größten Ort: „Sylt" landete in Bangladesch
          Westerland: 'Sylt', 'Bergen auf Rügen': 'Rügen', 'Wyk auf Föhr': 'Föhr', 'Wittdün': 'Amrum',
          Munich: 'Schwabing' },
    // Ohne diese beiden lag Holland in Michigan und das Wallis in Texas
    NL: { Amsterdam: 'Holland' },
    ES: { Palma: 'Mallorca, Majorca, Maiorca, Majorque, Majorka' },
    CH: { Sitten: 'Sion, Wallis, Valais', Fribourg: 'Freiburg', 'Neuchâtel': 'Neuenburg', 'Delémont': 'Delsberg' },
    IT: { Venice: 'Venedig, Venezia, Venise, Venecia, Veneza, Venetië, Wenecja, Benátky, Venetsia, Venecija',
          Merano: 'Meran', Bressanone: 'Brixen' },
    LU: { Luxembourg: 'Luxemburg, Luxemburgo, Lussemburgo, Luksemburg, Lucemburk' },
    BE: { Ostend: 'Ostende, Oostende', Mechelen: 'Mecheln, Malines' },
    FR: { Dunkirk: 'Dünkirchen, Dunkerque', Colmar: 'Kolmar', Nancy: 'Nanzig' },
    DK: { 'Sønderborg': 'Sonderburg', Haderslev: 'Hadersleben', Aabenraa: 'Apenrade' },
    CZ: { 'Karlovy Vary': 'Karlsbad', 'České Budějovice': 'Budweis', Olomouc: 'Olmütz',
          'Hradec Králové': 'Königgrätz' },
    HU: { Sopron: 'Ödenburg' },
    PL: { Lodz: 'Lodsch' },
    MD: { Chisinau: 'Kischinau' },
    SI: { Maribor: 'Marburg an der Drau' },
  };
  /** Aus einem Verzeichnis ein weiteres ableiten, einmal je geo.js. */
  const einmal = (bauen) => {
    const gebaut = new WeakMap();
    return (geo) => {
      if (!gebaut.has(geo)) gebaut.set(geo, bauen(geo, register(geo.places || []).namen));
      return gebaut.get(geo);
    };
  };
  const weitereNamen = einmal((geo, namen) => {
    const liste = [];
    for (const [cc, orte] of Object.entries(AUCH_GENANNT)) {
      for (const [haupt, andere] of Object.entries(orte)) {
        const e = (namen.get(schluesselVon(haupt)) || []).find((x) => x[3] === cc);
        if (e) for (const name of andere.split(', ')) liste.push([name, ...e.slice(1)]);
      }
    }
    return liste;
  });

  /* Von gleichnamigen Orten eines Landes führt geo.js nur den größten:
     Reichenbach gibt es viermal. Und Gemeinden aus lauter Dörfern fehlen ganz,
     Waldbronn etwa. Die Post kennt sie, mit „Buchs AG" und „Buchs SG" auch die
     Schweizer Doppelgänger. Wie groß sie sind, steht dort nicht: Gerechnet
     wird mit 3.000 Einwohnern, höchstens so vielen, wie der größte hat. Zum
     Unterscheiden kommt die Postleitzahl mit. */
  const postOrte = einmal((geo, namen) => {
    const liste = [];
    const bekannt = new Map();
    for (const [code, name, lat, lon, cc] of geo.plz || []) {
      const f = schluesselVon(name);
      if (!bekannt.has(cc + f)) {
        const da = (namen.get(f) || []).filter((e) => e[3] === cc);
        bekannt.set(cc + f, { ew: da.length ? Math.min(3, einwohner(da[0])) : 3,
                              lagen: da.map((e) => ({ lat: e[1], lon: e[2] })) });
      }
      const { ew, lagen } = bekannt.get(cc + f);
      if (lagen.some((p) => km(p, { lat, lon }) < 15)) continue;
      lagen.push({ lat, lon });
      liste.push([name, lat, lon, cc, ew, code]);
    }
    return liste;
  });

  /* Wörter, die allein keinen Ort nennen. Beim Kürzen bleibt nie nur ein
     solches übrig: „Bad Homburg" landete sonst in „Bad", 302 km entfernt. */
  const VORWOERTER = new Set(('bad sankt st gross grosse klein kleine neu neue neuen neues alt alte '
    + 'alten altes ober obere oberes unter untere unteres nieder hohen hoch mittel vorder hinter '
    + 'markt kloster stadt gemeinde insel dorf schloss kurort seebad ostseebad heilbad hansestadt '
    + 'lutherstadt san santa santo sant sao new old north south east west upper lower great little '
    + 'port fort mount mt lake cape point saint the los las les el la le lo den het ter grand grande '
    + 'petit petite mont monte val puerto villa ville vila nova novo nueva nuevo castel castello '
    + 'nowy nowa nowe stary stara stare nove novy velke velka mala male stora lilla norra sodra').split(' '));
  const nurVorwort = (woerter) => woerter.map(fold)
    .every((w) => VORWOERTER.has(w) || BINDEWOERTER.has(w));

  // Schriften ohne Leerzeichen zwischen den Wörtern: „東京都千代田区"
  const OHNE_LEERZEICHEN = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}\p{Script=Thai}]/u;

  /** Alle Orte, die mit `text` gemeint sein können, der höchste Wert zuerst.

      `listen` sind Verzeichnisse, jedes mit seinem Rang (1 für Hauptnamen,
      0,5 für Zweitnamen) und der Angabe, ob auch der Anfang eines Namens
      zählt. `zusatz` sind Wörter, die sonst noch dastanden: Bei „Neustadt
      Weinstraße" gewinnt unter allen Neustadts das, in dessen Namen die
      Weinstraße vorkommt. Mit `angefangen` zählen auch Namen, von denen erst
      der Anfang dasteht: „Veitshöch". */
  function ortskandidaten(text, listen, heimat, zusatz = [], angefangen = false) {
    const f = ohneAmtliches(schluesselVon(text));
    if (!f) return [];
    // „St." lässt offen, ob Sankt oder Saint gemeint ist; wer „Saint" tippt,
    // meint nicht Sankt Agnes in Kärnten
    const geschrieben = ohneAmtliches(schreibweise(text));
    const gleichen = /\bst\b/.test(geschrieben) ? mitSt : (s) => s;
    // Lage → Ort. Derselbe steht oft mehrfach da, unter Haupt- und Zweitnamen,
    // einmal mit und einmal ohne Bundesstaat: Einer bleibt.
    const orte = new Map();
    const dazu = (e, rang, art, genau) => {
      const staat = staatVon(e);
      const o = { name: e[0], lat: e[1], lon: e[2], cc: e[3], staat, code: (!staat && e[5]) || '',
                  ew: einwohner(e), genau, voll: false, fremd: false,
                  gleich: ` ${gleichen(schreibweise(e[0]))} `.includes(` ${gleichen(geschrieben)} `) };
      o.wert = Math.max(o.ew, 0.5) * rang * art * landWert(o.cc, heimat) * (o.gleich ? 20 : 1);
      if (zusatz.length) {
        const woerter = schluesselVon(o.name).split(' ');
        const passend = zusatz.filter((z) => woerter.some((w) => w.startsWith(z)
          || (w.length > 3 && z.startsWith(w)))).length;
        o.voll = passend === zusatz.length;
        // „Halle Westfalen" ist nicht Halle (Saale)
        o.fremd = !passend && woerter.length > f.split(' ').length;
        o.wert *= o.voll ? 100 : o.fremd ? 0.05 : 1 + 10 * passend / zusatz.length;
      }
      const lage = `${o.lat} ${o.lon}`;
      const da = orte.get(lage);
      if (da) {
        o.staat = da.staat = da.staat || o.staat;
        if (o.fremd !== da.fremd && !o.voll && !da.voll ? da.fremd : da.wert >= o.wert) return;
      }
      orte.set(lage, o);
    };
    for (const [liste, rang, auchAnfang] of listen) {
      const { namen, auch, lange } = register(liste);
      for (const e of namen.get(f) || []) dazu(e, rang, 1, true);
      for (const [e, art] of auch.get(f) || []) dazu(e, rang, art, art === 1);
      const anfang = `${f} `;
      // Nicht bei Zweitnamen: „Monaco di Baviera" ist München
      for (const name of (auchAnfang && lange.get(f.split(' ')[0])) || []) {
        if (!name.startsWith(anfang)) continue;
        const naechstes = name.slice(anfang.length).split(' ')[0];
        for (const e of namen.get(name)) dazu(e, rang, kurzform(e, naechstes), false);
      }
      if (!angefangen || f.length < 3) continue;
      for (const [name, eintraege] of namen) {
        if (name.startsWith(f) && name.length > f.length && name[f.length] !== ' ') {
          for (const e of eintraege) dazu(e, rang, 0.1, false);
        }
      }
    }
    if (!orte.size && OHNE_LEERZEICHEN.test(f)) {
      // Japanisch, Chinesisch, Koreanisch, Thai: Die Adresse beginnt mit dem
      // größten Gebiet — der längste bekannte Anfang ist der Ort.
      for (const wort of f.split(' ')) {
        for (let n = wort.length - 1; n >= 2; n--) {
          const anfang = ortskandidaten(wort.slice(0, n), listen, heimat);
          if (anfang.length) return anfang;
        }
      }
    }

    // Der Ort und sein gleichnamiger Kern gelten als einer. „San" beginnt
    // Tausende Namen, mehr als die besten 200 braucht niemand.
    const ergebnis = [];
    for (const o of [...orte.values()].sort((a, b) => b.wert - a.wert).slice(0, 200)) {
      if (!ergebnis.some((x) => x.cc === o.cc && km(x, o) < 5)) ergebnis.push(o);
    }
    return ergebnis;
  }

  //: Ist der Zweite so nah dran, fragt die Seite nach
  const KNAPP = 5;
  //: So viele andere Orte stehen zur Wahl
  const HOECHSTENS = 4;

  const bezeichnung = (o) => `${o.code ? o.code + ' ' : ''}${o.name}${o.staat ? ', ' + o.staat : ''} (${o.cc})`;

  /** Welcher Kandidat ist gemeint, und ist das sicher? Ein genanntes Land oder
      ein Bundesstaat sortiert die übrigen aus. */
  function entscheiden(orte, hinweise, gekuerzt) {
    const { laender, staaten, wortlaut } = hinweise;
    const imStaat = orte.filter((o) => staaten.some((s) => s.cc === o.cc && s.kuerzel === o.staat));
    const imLand = orte.filter((o) => laender.includes(o.cc));
    // Den Ort kennt niemand in diesem Bundesstaat: wenigstens das Land stimmt
    const nebenan = orte.filter((o) => staaten.some((s) => s.cc === o.cc));
    const auswahl = [imStaat, imLand, nebenan, orte].find((l) => l.length);
    // „Paris, TN (US)": Paris in Texas liegt zwar in den USA, gemeint ist es
    // nicht. „Toronto, CA" dagegen passt, das CA heißt hier Kanada.
    const passt = auswahl === imStaat || !(laender.length || staaten.length)
      || (auswahl === imLand && !staaten.some((s) => laender.includes(s.cc)));
    // Wer die eigene Beschriftung noch einmal eingibt, meint genau diesen Ort:
    // „Halle (DE)" liegt in Westfalen, nicht an der Saale.
    const selbst = auswahl.findIndex((o) => bezeichnung(o) === wortlaut);
    if (selbst > 0) auswahl.unshift(...auswahl.splice(selbst, 1));
    const [ort, zweiter] = auswahl;
    const genannt = new Set([bezeichnung(ort)]);
    const andere = [];
    for (const o of auswahl.slice(1)) {
      if (andere.length === HOECHSTENS || o.wert * 200 < ort.wert) break;
      if (genannt.has(bezeichnung(o))) continue;
      genannt.add(bezeichnung(o));
      andere.push(o);
    }
    // „Ludwigshafen" ist nur der Anfang von Ludwigshafen am Rhein. In DE/AT/CH
    // kennt geo.js jeden Ort: Heißt keiner sonst so, gibt es nichts zu fragen.
    const ganz = ort.genau || (!andere.length && DACH.includes(ort.cc));
    return {
      ort, kandidaten: orte, passt, gekuerzt: gekuerzt && !ort.voll, andere,
      sicher: passt && (gekuerzt ? ort.voll : ganz)
        && !(zweiter && zweiter.wert * KNAPP > ort.wert),
    };
  }

  /* ---------------- Zerlegen ---------------- */

  /* Woran man eine Straße erkennt, nachdem die Hausnummer schon als
     mögliche Postleitzahl herausgenommen ist: „1600 Pennsylvania Ave NW".
     Angehängt zählen nur die deutschen und nordischen Endungen
     („Hauptstraße", „Storgatan"); „St." fehlt, das ist meist Sankt. */
  const STRASSE = new RegExp('\\b(?:street|avenue|ave|road|rd|boulevard|blvd|drive|lane|'
    + 'highway|hwy|parkway|pkwy|calle|avenida|avda|rua|rue|chemin|via|viale|piazza|corso|'
    + 'ulica|ul|laan|straat|plein|utca|ulitsa|gate|vei|cesta|trg)\\b'
    + '|(?:strasse|str|weg|gasse|platz|allee|gatan|vagen|vej|gade|katu|tie|gata|veien|vegen)\\b', 'u');

  const HAUSNUMMER = /\d ?[a-z]? (\p{L}.*)$/u;

  /** Land oder Bundesstaat? Ein ganzes Stück oder seine letzten Wörter.
      Kürzel zählen am Ende nur in Großbuchstaben: „Austin TX", aber nicht
      das „de" in „Rio de Janeiro". */
  function hinweisVon(roh, ganz, geo) {
    const f = fold(roh);
    const gefunden = { laender: [], staaten: [] };
    const kurz = /^[A-Za-z]{2,3}$/.test(roh) && (ganz || roh === roh.toUpperCase());
    const land = laenderNamen().get(f);
    if (land) gefunden.laender.push(land);
    else if (kurz) gefunden.laender.push(...laenderZu(roh.toUpperCase()));
    const staaten = staatenTabelle(geo);
    gefunden.staaten.push(...(staaten.get(`n:${f}`) || []));
    if (kurz) gefunden.staaten.push(...(staaten.get(`k:${roh.toUpperCase()}`) || []));
    return gefunden.laender.length || gefunden.staaten.length ? gefunden : null;
  }

  /** Eine Eingabe in ihre Teile: Postleitzahlen, Ortsangaben, Hinweise.
      `listen` sind die Verzeichnisse, die schon geladen sind. */
  function zerlegen(eingabe, geo, listen) {
    const bekannt = (text) => listen.some(([liste]) => register(liste).namen.has(schluesselVon(text)));
    // „Neustadt an der Weinstraße" klingt nur wie eine Straße
    const klingtNachStrasse = (text) => STRASSE.test(fold(text)) && !bekannt(text);
    const istStrasse = (text) => /\d/.test(text) || klingtNachStrasse(text);
    const hinweise = { laender: [], staaten: [] };
    const merke = (h) => {
      for (const cc of h.laender) if (!hinweise.laender.includes(cc)) hinweise.laender.push(cc);
      hinweise.staaten.push(...h.staaten);
    };
    const stuecke = eingabe.split(/[,;\n]+/).map((s) => s.trim()).filter(Boolean);
    const plz = [];
    const orte = [];
    stuecke.forEach((stueck, nr) => {
      let { kandidaten, laender, kuerzel } = plzKandidaten(stueck, nr);
      for (const k of kuerzel) { const h = hinweisVon(k, true, geo); if (h) merke(h); }
      // In einer Straße ist eine kurze Zahl die Hausnummer — „Avenida Paulista
      // 1578" liegt nicht in Sydney —, ebenso die Zahl vorn („1600 Pennsylvania
      // Ave"), es sei denn, dahinter steht ihr Ort: „67433 Neustadt/Weinstr.".
      // Postleitzahlen stehen meist hinter einem Komma.
      if (klingtNachStrasse(stueck.replace(/\d+/g, ' ').trim())) {
        const woerter = fold(stueck).split(' ');
        const mitOrt = (k) => (geo.plz || []).some((p) => p[0] === k.schluessel
          && woerter.includes(fold(p[1]).split(' ')[0]));
        kandidaten = kandidaten.filter((k) => k.rang === 0 || k.rang === 3 || mitOrt(k)
          || (k.schluessel.length > 4 && !(k.index === 0 && /\d\s+\p{L}/u.test(stueck))));
      }
      plz.push(...kandidaten);
      merke({ laender, staaten: [] });
      // Postleitzahlen aus dem Text nehmen, der Rest ist Ort oder Straße
      let text = stueck;
      for (const k of kandidaten) {
        if (k.rang <= 1) text = text.replace(new RegExp(k.roh.replace(/[-\s]/g, '[-\\s]?'), 'i'), ' ');
      }
      text = text.replace(/〒/g, ' ').replace(/\s+/g, ' ').trim();
      if (!text) return;
      // „Paris, France", „75001 FR": ein Stück, das nur Land oder Staat nennt
      if (stuecke.length > 1 || kandidaten.length) {
        const h = hinweisVon(text, true, geo);
        if (h) { merke(h); orte.push({ text, nr, hinweis: true, plz: kandidaten.length > 0 }); return; }
      }
      // „Marienplatz 1 München": Hinter der Hausnummer steht der Ort
      if (istStrasse(text)) {
        const [, dahinter] = text.match(HAUSNUMMER) || stueck.match(HAUSNUMMER) || [];
        if (dahinter && !istStrasse(dahinter)) text = dahinter;
      }
      // Hinweise am Ende: „Sydney NSW", „Paris France", „Portland Maine".
      // Aber nicht, wenn ein Ort als Ganzes so heißt („Buchs AG", „New Egypt")
      // oder davor nur ein Vorwort steht.
      let woerter = text.split(' ');
      for (let ende = !bekannt(text); ende;) {
        ende = false;
        for (let n = Math.min(4, woerter.length - 1); n >= 1; n--) {
          const h = !nurVorwort(woerter.slice(0, -n)) && hinweisVon(woerter.slice(-n).join(' '), false, geo);
          if (h) { merke(h); woerter = woerter.slice(0, -n); ende = true; break; }
        }
      }
      text = woerter.join(' ');
      orte.push({ text, nr, strasse: istStrasse(text), plz: kandidaten.length > 0 });
    });
    // Der Ort steht meist neben der Postleitzahl, die Straße davor
    const reihe = (o) => (o.hinweis ? 3 : o.strasse ? 2 : o.plz ? 0 : 1);
    orte.sort((a, b) => reihe(a) - reihe(b) || a.nr - b.nr);
    return { plz, orte, hinweise };
  }

  /* ---------------- Suchen ---------------- */

  /** Den Ort zur Eingabe finden: erst ein Stück als Ganzes, dann ohne die
      letzten Wörter. Die weggelassenen helfen beim Auswählen. */
  function ortFinden(teile, hinweise, listen, heimat, angefangen) {
    const suche = (stuecke) => {
      // „Frankfurt, Oder", „Misato, Saitama": Das Komma kann zum Namen gehören
      const alles = stuecke.filter((o) => !o.strasse).sort((a, b) => a.nr - b.nr)
        .map((o) => o.text).join(' ');
      for (const text of new Set([alles, ...stuecke.map((o) => o.text)])) {
        const orte = ortskandidaten(text, listen, heimat);
        if (orte.length) return { text, ...entscheiden(orte, hinweise, false) };
      }
      if (angefangen && stuecke.length === 1 && !stuecke[0].strasse) {
        const orte = ortskandidaten(stuecke[0].text, listen, heimat, [], true);
        if (orte.length) return { text: stuecke[0].text, ...entscheiden(orte, hinweise, true) };
      }
      for (const teil of stuecke) {
        const woerter = teil.text.split(/[\s/-]+/).filter(Boolean);
        for (let n = woerter.length - 1; n >= 1 && !nurVorwort(woerter.slice(0, n)); n--) {
          if (BINDEWOERTER.has(fold(woerter[n - 1]))) continue;        // „Freiburg im"
          const text = woerter.slice(0, n).join(' ');
          const rest = fold(woerter.slice(n).join(' ')).split(' ').filter(Boolean);
          const zusatz = rest.filter((w) => !BINDEWOERTER.has(w));
          // In einer Straße steckt kein Ort, außer der Zusatz klingt nur so:
          // „Neustadt Weinstraße". Und außerhalb von DE/AT/CH wären eine
          // Kurzform und dazu ein unbekanntes Wort zweimal geraten.
          const orte = ortskandidaten(text, listen, heimat, zusatz.length ? zusatz : rest.slice(-1))
            .filter((o) => o.voll || (!teil.strasse && (o.genau || DACH.includes(o.cc))));
          if (orte.length) return { text, ...entscheiden(orte, hinweise, true) };
        }
      }
      return null;
    };
    // Was auch ein Land oder Staat sein kann, zuletzt: „Washington, DC"
    return suche(teile.filter((o) => !o.hinweis)) || suche(teile.filter((o) => o.hinweis));
  }

  /** Genügt, was geo.js weiß? Es kennt alle Orte in DE/AT/CH und anderswo die
      ab 15.000 Einwohnern; orte.js (4,8 MB) soll nur laden, wer es braucht. */
  function reicht(gefunden, heimat) {
    if (!gefunden || !gefunden.passt || gefunden.gekuerzt) return false;
    const { ort } = gefunden;
    const daheim = DACH.includes(heimat[0]) && DACH.includes(ort.cc);
    // „Landau" genügt, „Nizza" nicht: geo.js kennt nur Nizza Millefonti, einen
    // Stadtteil von Turin
    if (!ort.genau) return daheim && ort.ew >= 5;
    if (daheim && ort.gleich) return true;
    // Kann ein Ort, den nur orte.js kennt, noch mehr zählen? „Åre" steht in
    // geo.js nicht, wohl aber ein „Are".
    const fremd = Math.max(3, ...heimat.filter((cc) => !DACH.includes(cc)).map((cc) => landWert(cc, heimat)));
    return ort.wert > 15 * fremd * 20;
  }

  const alsWohnort = (o) => ({ lat: o.lat, lon: o.lon, land: o.cc, label: bezeichnung(o) });

  // geo.js nennt vier Städte englisch. Und Eisenzicken im Burgenland ist ein
  // Weiler, dem GeoNames 54.000 Einwohner zuschreibt.
  const STADTNAME = { Vienna: 'Wien', Munich: 'München', Nuremberg: 'Nürnberg', Geneva: 'Genève',
                      Eisenzicken: '' };

  /** Eine bekannte Stadt in der Nähe: die nächste ab 100.000 Einwohnern im
      Umkreis von 40 km, sonst die nächste ab 50.000. „Bernau (DE)" allein
      verrät nicht, ob das im Schwarzwald liegt oder am Chiemsee. */
  function stadtBei(o, geo) {
    if (o.ew >= 50) return '';
    let gross = null, naechste = null;
    for (const e of geo.places || []) {
      if (e[4] < 50) break;              // die Liste ist nach Einwohnern sortiert
      const name = STADTNAME[e[0]] ?? e[0];
      if (e[3] !== o.cc || !name) continue;
      const d = km(o, { lat: e[1], lon: e[2] });
      if (e[4] >= 100 && d < (gross ? gross.d : 40)) gross = { name, d };
      if (d < (naechste ? naechste.d : 100)) naechste = { name, d };
    }
    return (gross || naechste || { name: '' }).name;
  }

  /** Wie heißt die Gegend einer Postleitzahl? Der größte Ort in acht
      Kilometern — „Tokyo" statt des Viertels —, sonst der nächste in 25. */
  function ortBei(p, liste) {
    let naechster = null;
    for (const e of liste || []) {
      if (e[3] !== p.cc || Math.abs(e[1] - p.lat) > 0.3) continue;
      const d = km(p, { lat: e[1], lon: e[2] });
      if (d < 8) return e[0];            // die Liste ist nach Einwohnern sortiert
      if (d < 25 && (!naechster || d < naechster.d)) naechster = { name: e[0], d };
    }
    return naechster ? naechster.name : '';
  }

  /** Der Ort zur Eingabe: { lat, lon, land, label }, dazu `andere` Orte, die
      auch gemeint sein können, und `offen`, wenn der Treffer nicht sicher ist;
      dann steht bei kleinen Orten in `nahe` eine Stadt in der Nähe.

      Ohne Treffer: { ladefehler } — ein Verzeichnis kam nicht an, ein zweiter
      Versuch lohnt —, sonst { notFound } mit der erkannten Postleitzahl und
      `draussen`, wenn man bei OpenStreetMap weitersuchen kann. */
  async function suchen(eingabe) {
    const q = eingabe.trim();
    if (!q) return null;
    const geo = await FF.geo();
    if (!geo) return { ladefehler: true };
    formenTabelle = geo.plzFormen || {};
    // Das Land in Klammern gehört nicht zum Namen. So steht es in der eigenen
    // Beschriftung: „Springfield, IL (US)".
    const [, ohneLand, kuerzel] = q.match(/^(.*\S)\s*\(([A-Za-z]{2})\)$/) || [];
    const genannt = kuerzel ? laenderZu(kuerzel.toUpperCase()) : [];
    const heimat = heimatLaender();
    let fehlt = false;                 // ein Verzeichnis ließ sich nicht laden

    let listen = [[geo.staatOrte || [], 1, true], [geo.places || [], 1, true], [postOrte(geo), 1],
                  [geo.zweitnamen || [], 0.5], [weitereNamen(geo), 0.5]];
    let z, gefunden;
    const ortSuchen = (angefangen) => {
      z = zerlegen(genannt.length ? ohneLand : q, geo, listen);
      if (genannt.length) Object.assign(z.hinweise, { laender: genannt, wortlaut: q });
      // Was als Land oder Staat erkannt ist, kann trotzdem der Ort sein —
      // „Washington, DC", „New York, NY". Kürzel nur, wenn sonst nichts
      // dasteht: Das „AU" in „2000 AU" ist kein Ort, obwohl es in Österreich
      // Orte namens Au gibt.
      let teile = z.orte.filter((o) => !o.hinweis || o.text.length > 3);
      if (!teile.length && !z.plz.some((k) => k.rang <= 1)) teile = z.orte;
      gefunden = teile.length ? ortFinden(teile, z.hinweise, listen, heimat, angefangen) : null;
    };

    // Postleitzahl: in welchen Ländern es sie gibt, und welches gemeint ist
    const eingegeben = ` ${fold(q)} `;
    /** Passt der genannte Ort dazu? 2: Er heißt bei der Post genau so,
        1: Er liegt in der Nähe. „8501 Frauenfeld" ist der Thurgau, auch wenn
        es bei 8501 in der Steiermark einen Weiler gleichen Namens gibt. */
    const amOrt = (t) => (t.ort && eingegeben.includes(` ${fold(t.ort)} `) ? 2
      : gefunden && gefunden.kandidaten.some((o) => o.cc === t.cc && km(o, t) < 40) ? 1 : 0);
    const imOrtsland = (t) => !!gefunden && gefunden.kandidaten.some((o) => o.cc === t.cc);
    const plzSuchen = (welt) => {
      const rangVon = (cc) => { const i = vorzug().indexOf(cc); return i < 0 ? 999 : i; };
      // „1012 BE" ist für Niederländer Amsterdam, nicht Belgien
      const eigeneForm = (t) => t.cc === heimat[0] && !!t.k.laender && t.k.laender.length === 1;
      return z.plz.flatMap((k) => plzNachschlagen(k, geo, welt)).sort((a, b) =>
        (amOrt(b) - amOrt(a)) || (imOrtsland(b) - imOrtsland(a))
        || (eigeneForm(b) - eigeneForm(a)) || (a.k.rang - b.k.rang)
        || (rangVon(a.cc) - rangVon(b.cc)) || (b.k.teil - a.k.teil) || (b.k.index - a.k.index)
        || (landWert(b.cc, heimat) - landWert(a.cc, heimat))
        || (festivalsIn(b.cc) - festivalsIn(a.cc)));
    };
    // „BE" ist Belgien und der Kanton Bern. Schweizer meinen den Kanton
    const daheimZuerst = (a, b) => (b === heimat[0]) - (a === heimat[0]);
    const vorzug = () => [...[...z.hinweise.laender].sort(daheimZuerst),
                          ...z.hinweise.staaten.map((s) => s.cc), ...heimat, ...DACH];
    const eindeutig = (t) => {
      if (!t) return false;
      const [land, ...weitere] = z.hinweise.laender;
      return amOrt(t) > 0 || (land === t.cc && !weitere.length)
        || (!!t.k.laender && t.k.laender.length === 1);
    };

    // Beides zuerst im kleinen Verzeichnis, die großen nur bei Bedarf
    ortSuchen(false);
    let treffer = plzSuchen(null);
    if (z.orte.length && !eindeutig(treffer[0]) && !reicht(gefunden, heimat)) {
      const welt = await grossesVerzeichnis();
      if (welt) {
        listen = [...listen, [welt.staatOrte || [], 1, true], [welt.orte || [], 1, true],
                  [welt.zweitnamen || [], 0.5]];
        ortSuchen(true);
        treffer = plzSuchen(null);
      } else if (!einzelseite()) {
        fehlt = true;
        // Lieber noch einmal versuchen als still den falschen Ort nehmen
        if (gefunden && (!gefunden.passt || gefunden.gekuerzt || !gefunden.ort.genau)) gefunden = null;
      }
    }
    // Die Welttabelle nur, wenn DE/AT/CH nicht schon die gemeinte Antwort ist:
    // Wer in Würzburg „97209" eingibt, lädt keine zwei Megabyte Postleitzahlen.
    // Nur die Form „1012 AB" haben allein die Niederlande: Dort sieht sie nach,
    // auch wenn es eine 1012 in Lausanne gibt.
    const fremd = (cc) => !DACH.includes(cc);
    const auswaerts = z.plz.filter((k) => (k.laender || formenTabelle[k.form] || []).some(fremd));
    const zuerst = treffer.length ? vorzug().slice(0, vorzug().indexOf(treffer[0].cc)) : ['?'];
    if (!eindeutig(treffer[0]) && auswaerts.length
      && (zuerst.some(fremd) || auswaerts.some((k) => k.rang < treffer[0].k.rang))) {
      const welt = await plzDerWelt();
      if (welt) treffer = plzSuchen(welt);
      else if (!einzelseite()) { fehlt = true; treffer = []; }
    }

    // „34000 İstanbul": Kennt die Tabelle den Code nur aus anderen Ländern,
    // gilt der genannte Ort — die Postleitzahl war dann nicht zu finden.
    if (gefunden && !gefunden.gekuerzt && treffer.length
      && !eindeutig(treffer[0]) && !imOrtsland(treffer[0])) treffer = [];

    if (treffer.length) {
      const beschriften = (t) => {
        const ort = t.ort || (amOrt(t) && gefunden && gefunden.ort.cc === t.cc ? gefunden.ort.name : '')
          || ortBei(t, geo.places);
        return { lat: t.lat, lon: t.lon, land: t.cc,
                 label: `${t.k.roh}${ort ? ' ' + ort : ''} (${t.cc})` };
      };
      const t = treffer[0];
      // „1010" gibt es in Wien und in Lausanne. Wer nichts zum Land gesagt hat
      // und nicht im eigenen gelandet ist, soll wählen können. Bei „3000 BE"
      // geht es nur noch um Leuven oder Bern.
      const { laender } = z.hinweise;
      const sonst = eindeutig(t) || t.cc === heimat[0] ? []
        : treffer.filter((x, i) => x.k === t.k && x.cc !== t.cc
                                   && (!laender.includes(t.cc) || laender.includes(x.cc))
                                   && treffer.findIndex((y) => y.k === x.k && y.cc === x.cc) === i);
      const andere = sonst.slice(0, HOECHSTENS).map(beschriften);
      return { ...beschriften(t), offen: andere.length > 0, andere };
    }

    if (gefunden) {
      if (gefunden.sicher) return { ...alsWohnort(gefunden.ort), offen: false, andere: [] };
      const mitStadt = (o) => ({ ...alsWohnort(o), nahe: stadtBei(o, geo) });
      return { ...mitStadt(gefunden.ort), offen: true, andere: gefunden.andere.map(mitStadt) };
    }
    if (fehlt) return { ladefehler: true };
    // Kürzer als drei Zeichen ist keine: Die 17 in „Hofstatt 17" ist eine Hausnummer
    const plz = z.plz.find((k) => k.rang <= 1 && k.schluessel.length > 2);
    return { notFound: plz ? plz.roh : '', draussen: !einzelseite() };
  }

  /* Die 117.000 Namen aus geo.js in Häppchen vorrechnen, während jemand noch
     tippt. Auf einem schwachen Handy dauert das zusammen vier Sekunden, und
     die kämen sonst nach dem Druck auf „Suchen". */
  function* vorarbeit(geo) {
    const orte = geo.places || [];
    while (register(orte, 500).bis < orte.length) yield;
    // `fold` merkt sich, was es gefaltet hat
    for (const [n, p] of (geo.plz || []).entries()) { fold(p[1]); if (n % 500 === 0) yield; }
    postOrte(geo);
    weitereNamen(geo);
    while (sprachenOffen.length) { laenderNamen(true); yield; }
  }

  let vorbereitet = false;
  async function vorbereiten() {
    if (vorbereitet) return;
    vorbereitet = true;
    const geo = await FF.geo();
    if (!geo) { vorbereitet = false; return; }
    const arbeit = vorarbeit(geo);
    const imLeerlauf = window.requestIdleCallback || ((f) => setTimeout(f, 0));
    const weiter = (frist) => {
      let fertig;
      do fertig = arbeit.next().done; while (!fertig && frist && frist.timeRemaining() > 5);
      if (!fertig) imLeerlauf(weiter);
    };
    imLeerlauf(weiter);
  }

  /** Bei OpenStreetMap nachsehen — nur auf ausdrücklichen Wunsch. */
  async function nominatim(q) {
    const felder = new URLSearchParams({ format: 'jsonv2', limit: '1', addressdetails: '1',
                                         'accept-language': FF.sprache(), q });
    try {
      const res = await fetch('https://nominatim.openstreetmap.org/search?' + felder,
                              { headers: { Accept: 'application/json' } });
      const hits = res.ok ? await res.json() : [];
      if (!hits.length) return null;
      const land = ((hits[0].address || {}).country_code || '').toUpperCase();
      return {
        lat: parseFloat(hits[0].lat), lon: parseFloat(hits[0].lon), land,
        label: hits[0].display_name.split(',').slice(0, 2).join(',').trim()
          + (land ? ` (${land})` : ''),
        online: true,
      };
    } catch (_) {
      return null;                    // offline oder blockiert
    }
  }

  Object.assign(FF, { wohnortSuchen: suchen, wohnortDraussen: nominatim, wohnortVorbereiten: vorbereiten });
})();
