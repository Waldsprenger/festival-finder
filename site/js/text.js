/* Namen zusammenfassen und Angaben darstellen.

   `fold` muss genauso arbeiten wie `fold()` im Sammler, sonst findet die Suche
   nicht, was in den Daten steht. Beide hatten früher ihre eigene Tabelle und
   sind auseinandergelaufen: bei 5.172 von 40.538 Bandnamen. Wer „2 Engel and
   Charlie" tippte, fand „2 Engel & Charlie" nicht.

   Jetzt steht die Tabelle in data/faltung.json, reist in data.js mit und wird
   hier gelesen. Auseinanderlaufen können sie nicht mehr. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const regeln = FF.D.faltung || {};
  const SONDERZEICHEN = regeln.sonderzeichen || [];
  const ERSATZ = regeln.ersatz || [];
  const VERBINDER = new RegExp('\\b(' + (regeln.verbinder || []).join('|') + ')\\b', 'g');
  const ARTIKEL = new RegExp('^(' + (regeln.artikel || []).join('|') + ') ');
  const ZUSATZ = new RegExp(' (' + (regeln.zusatz || []).join('|') + ')$');

  const gemerkt = new Map();

  /** Aggressiver Schlüssel für den Namensvergleich. */
  function fold(s) {
    let v = gemerkt.get(s);
    if (v !== undefined) return v;
    v = String(s).toLowerCase();
    // Reines ASCII trägt weder Akzente noch Sonderbuchstaben. Das sind 19 von
    // 20 Bandnamen, und so falten sich alle in weniger als der halben Zeit.
    if (/[^\x00-\x7f]/.test(v)) {
      v = v.normalize('NFKD').replace(/\p{M}+/gu, '');
      for (const [a, b] of SONDERZEICHEN) v = v.split(a).join(b);
    }
    for (const [a, b] of ERSATZ) v = v.split(a).join(b);
    v = v.replace(VERBINDER, ' and ')
         .replace(/[^\p{L}\p{N}]+/gu, ' ')
         .replace(/\s+/g, ' ').trim()
         .replace(ARTIKEL, '')
         .replace(ZUSATZ, '');
    gemerkt.set(s, v);
    return v;
  }

  /* ---------------- Darstellung ---------------- */

  /** Was `bauen` für die geltende Sprache liefert, einmal je Sprache gebaut.
      Formatierer sind teuer anzulegen, und eine Trefferliste braucht sie für
      jede Zeile. */
  function jeSprache(bauen) {
    const fertig = new Map();
    return () => {
      const sprache = FF.sprache();
      if (!fertig.has(sprache)) fertig.set(sprache, bauen(sprache));
      return fertig.get(sprache);
    };
  }

  const zwei = (n) => String(n).padStart(2, '0');

  /** Der Kalendertag eines Zeitpunkts, nach der Uhr des Betrachters */
  const kalendertag = (d) =>
    `${d.getFullYear()}-${zwei(d.getMonth() + 1)}-${zwei(d.getDate())}`;

  /** Das heutige Datum als „2026-08-19" — nach der Uhr des Betrachters.

      `new Date().toISOString()` rechnet nach UTC um und liefert oestlich
      davon den halben Tag lang das Datum von gestern: In Neuseeland (UTC+12)
      zwoelf Stunden lang, in Deutschland zwischen Mitternacht und zwei. Die
      Voreinstellung „ab heute" zeigte dann Festivals, die gestern zu Ende
      gegangen sind. */
  function heute() {
    return kalendertag(new Date());
  }

  /* Der Monat ausgeschrieben, denn „05.01.2027" ist für einen Leser aus den USA
     der 1. Mai. Gerechnet in UTC: Ein Festivaltag hat keine Uhrzeit, und
     westlich von Greenwich stünde sonst der Vortag da. */
  const tagesform = jeSprache((sprache) => new Intl.DateTimeFormat(
    sprache === 'en' ? 'en-GB' : sprache,
    { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }));

  /** „2026-08-19" → „19.08.2026", in den anderen Sprachen „19 Aug 2026" */
  function datum(iso) {
    if (!iso) return '';
    const tag = new Date(iso + 'T00:00:00Z');
    // Aus einem geteilten Link kann hier auch Unsinn ankommen
    if (Number.isNaN(tag.getTime())) return iso;
    if (FF.sprache() !== 'de') return tagesform().format(tag);
    const [y, m, d] = iso.split('-');
    return `${d}.${m}.${y}`;
  }

  /** Datenstand mit Uhrzeit: „21.12.2026 um 15:45 Uhr".

      Der Lauf schreibt Weltzeit („2026-12-21T14:45+0000"); gezeigt wird sie
      nach der Uhr des Betrachters. Den Doppelpunkt im Zeitversatz verlangt
      der Standard, und Safari besteht darauf. */
  function stand(stempel, t) {
    if (!stempel) return t('stand.unknown');
    if (!stempel.includes('T')) return datum(stempel);
    const d = new Date(stempel.replace(/([+-]\d\d)(\d\d)$/, '$1:$2'));
    if (Number.isNaN(d.getTime())) return stempel;
    return t('stand.at', { datum: datum(kalendertag(d)),
                           zeit: `${zwei(d.getHours())}:${zwei(d.getMinutes())}` });
  }

  const laendernamen = jeSprache((sprache) => new Intl.DisplayNames([sprache], { type: 'region' }));

  /** „CA" → „Kanada". „London, CA" liest sich sonst wie Kalifornien.
      Kennt der Browser den Namen nicht, bleibt das Kürzel. */
  function landname(kuerzel) {
    try { return laendernamen().of(kuerzel); } catch (_) { return kuerzel; }
  }

  /* ---------------- Preise ---------------- */

  const geldformen = jeSprache(() => new Map());

  /** Ein Betrag, wie man ihn in der geltenden Sprache schreibt: „70,20 €",
      „€70.20", „60,00 £GB" */
  function geld(betrag, waehrung = 'EUR') {
    const formen = geldformen();
    if (!formen.has(waehrung)) {
      // „pt" allein liest der Browser als Brasilien und schriebe „€ 70,20"
      const sprache = FF.sprache() === 'pt' ? 'pt-PT' : FF.sprache();
      formen.set(waehrung, new Intl.NumberFormat(sprache,
                                                 { style: 'currency', currency: waehrung }));
    }
    return formen.get(waehrung).format(betrag);
  }

  /* Die Quellen schreiben „VVK 75 CHF (Stufe 1)" oder „ab GBP 60,00". Betrag
     und Währung werden herausgelesen wie in kern/geld.py: nur Zahlen, die
     unmittelbar an einer Währung hängen. Welche Kürzel es gibt, sagen die
     Kurse in data.js — eine Liste an zwei Stellen liefe auseinander. */
  const SCHREIBWEISE = { '€': 'EUR', EURO: 'EUR', EUROS: 'EUR',
                         '£': 'GBP', PFUND: 'GBP', $: 'USD', SKR: 'SEK' };
  const PREIS = (() => {
    const zahl = "\\d(?:[\\d.,'’]*\\d)?";
    const woerter = Object.keys({ EUR: 1, ...FF.D.kurse, ...SCHREIBWEISE })
      .filter((w) => /^[A-Z]+$/.test(w));
    const waehrung = `[€£$]|(?:${woerter.join('|')})(?!\\p{L})`;
    return new RegExp(`(${zahl})(?:\\s*[-–]\\s*${zahl})?\\s*(${waehrung})`
                      + `|(${waehrung})\\s*(${zahl})`, 'giu');
  })();

  /** „1.234,56", „1,234.56", „2.800": Das letzte Zeichen entscheidet. Vor
      genau drei Ziffern trennt es Tausender, sonst die Nachkommastellen. */
  function alsZahl(roh) {
    const text = roh.replace(/['’]/g, '');
    const stelle = Math.max(text.lastIndexOf('.'), text.lastIndexOf(','));
    if (stelle < 0) return Number(text);
    const ganze = text.slice(0, stelle).replace(/[.,]/g, ''), rest = text.slice(stelle + 1);
    const tausender = rest.length === 3 && !(text.includes('.') && text.includes(','));
    return Number(tausender ? ganze + rest : `${ganze}.${rest}`);
  }

  /** Die Preise eines Quelltexts der Reihe nach: [{ betrag, waehrung }].
      Von einer Spanne zählt der Anfang. */
  const preise = (roh) => [...roh.matchAll(PREIS)].map((m) => {
    const w = (m[2] || m[3]).toUpperCase();
    return { betrag: alsZahl(m[1] || m[4]), waehrung: SCHREIBWEISE[w] || w };
  });

  /** Was bleibt vom Preistext, wenn Betrag, Währung und „ab" weg sind?

      „ab 12,90 Eur" sagt nichts, was die Zahl nicht schon sagt — angezeigt
      wurde daraus „ab 12,90 € (ab 12,90 Eur)", zweimal dasselbe. „VVK 22,50 €
      | AK 24 €" dagegen trägt zwei Preise und gehört im Wortlaut auf die
      Karte. */
  function preisZusatz(roh) {
    return roh
      .replace(/\d+(?:[.,]\d+)?/g, ' ')
      .replace(/€|\bEUR\b|\bab\b|\bfrom\b/gi, ' ')
      .replace(/[^\p{L}]+/gu, ' ')
      .trim();
  }

  /** „Zeitraum, Entfernung und Preis" — in der Sprache, die gerade gilt.
      Mit `oder` als Wahl: „klein oder mittel". */
  function aufzaehlen(teile, sprache, oder = false) {
    try {
      return new Intl.ListFormat(sprache, { style: 'long',
                                            type: oder ? 'disjunction' : 'conjunction' })
        .format(teile);
    } catch (_) {
      return teile.join(', ');   // aeltere Browser bekommen die Kommafassung
    }
  }

  /** Alphabetische Ordnung in der geltenden Sprache.
      `a.localeCompare(b, sprache)` baut sie bei jedem Vergleich neu, und eine
      Trefferliste vergleicht Tausende Namen. */
  const sammler = jeSprache((sprache) => new Intl.Collator(sprache));

  /* ---------------- Für einen Link ----------------
     Gemerkte Suchen und Merkliste reisen im Adressfeld: als JSON, base64 in
     der Form, die eine Adresse unverändert durchlässt (- und _ statt + und /,
     ohne =). Auspacken wirft bei beschädigten Links — wer es ruft, fängt. */

  const packen = (wert) => btoa(unescape(encodeURIComponent(JSON.stringify(wert))))
    .replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const auspacken = (s) => JSON.parse(decodeURIComponent(escape(
    atob(s.replace(/-/g, '+').replace(/_/g, '/')))));

  /** Ein Festivalname ohne Jahreszahl: „Rockharz 2027" und „Rockharz" sind
      dasselbe. Für die Merkliste und die ähnlichen Festivals. */
  const namensschluessel = (name) => fold(name || '')
    .replace(/\b(?:19|20)\d\d\b/g, ' ').replace(/\s+/g, ' ').trim();

  Object.assign(FF, { fold, heute, datum, stand, landname, geld, preise, preisZusatz,
                      aufzaehlen, sammler, packen, auspacken, namensschluessel });
})();
