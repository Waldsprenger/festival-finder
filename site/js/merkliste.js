/* Die Merkliste: einzelne Festivals, gemerkt mit dem Stern an der Karte.

   Wie die gemerkten Suchen bleibt sie auf dem Gerät — im Anwendungsspeicher
   des Browsers, ohne Konto und ohne Server. Aufs zweite Gerät kommt sie über
   einen Link, in den Kalender über eine Datei, die hier entsteht.

   Gemerkt wird ein Festival mit Name, Termin und Stadt, nicht mit seiner
   Nummer: Die Zeilen in data.js vergibt der Bau bei jedem Lauf neu. Beim
   Laden sucht die Seite die Zeile wieder heraus — derselbe Name, dieselbe
   Stadt, der nächstliegende Termin. Verschiebt ein Festival seinen Termin,
   findet sie es trotzdem und zeigt den alten daneben, bis man ihn wegklickt. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { $, t, zahl, F, SPALTE, state } = FF;

  const SPEICHER = 'ff.merkliste.v1';
  //: So viele Festivals passen auf die Merkliste — und in einen Link
  const HOECHSTENS = 100;
  //: Liegt der Termin weiter weg, ist es eine andere Ausgabe desselben Festivals
  const AUSGABE_TAGE = 180;

  /* Die Einträge: { n: Name, v: Beginn, b: Ende, s: Stadt, l: Land } und, nur
     im Speicher der Seite, i: die Zeile in F — oder -1, wenn es sie nicht mehr
     gibt. Solche Einträge bleiben stehen, bis man sie herausnimmt: Vielleicht
     kennt der nächste Lauf das Festival wieder. `v` und `b` sind der Termin,
     den der Besucher kennt; steht in den Daten ein anderer, ist es verschoben. */
  let liste = [];
  let gemerkt = new Set();        // die Zeilen der Einträge, für den Stern
  let speicherFehlt = false;
  let meldung = null;             // () => Text, etwa nach einem geteilten Link
  let gezeichnetAb = null;        // der Wohnort, ab dem die Kilometer gelten

  const element = (tag, klasse, text) => {
    const el = document.createElement(tag);
    if (klasse) el.className = klasse;
    if (text !== undefined) el.textContent = text;
    return el;
  };

  /* ---------------- Ablage ---------------- */

  const tagOderLeer = (x) => (typeof x === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x) ? x : '');
  const kurz = (x, n) => (typeof x === 'string' ? x.slice(0, n) : '');

  /** Was aus dem Speicher oder einem Link kommt, in die erwartete Form. */
  const sauber = (e) => ({ n: kurz(e.n, 200), v: tagOderLeer(e.v), b: tagOderLeer(e.b),
                           s: kurz(e.s, 120), l: kurz(e.l, 8) });

  function lesen() {
    try {
      const roh = JSON.parse(localStorage.getItem(SPEICHER) || '[]');
      return Array.isArray(roh) ? roh.filter((e) => e && typeof e === 'object').map(sauber)
        .filter((e) => e.n) : [];
    } catch (_) {
      return [];
    }
  }

  /** Ohne Speicher (privates Fenster) gilt die Liste bis zum Schließen. */
  function sichern() {
    try {
      if (liste.length) {
        localStorage.setItem(SPEICHER, JSON.stringify(
          liste.map(({ n, v, b, s, l }) => ({ n, v, b, s, l }))));
      } else {
        localStorage.removeItem(SPEICHER);
      }
      speicherFehlt = false;
    } catch (_) {
      speicherFehlt = true;
    }
  }

  /** Steht die Liste nur in dieser Seite? Neu geladen, wäre sie weg. */
  const nurHier = () => speicherFehlt && liste.length > 0;

  /* ---------------- Wiederfinden ---------------- */

  const schluessel = FF.namensschluessel;

  const tage = (iso) => Date.parse(iso) / 864e5;

  /* Zwei Verzeichnisse, beide erst gebaut, wenn etwas wiederzufinden ist —
     ohne Merkliste nie. Meist stimmt der Name aufs Zeichen; das genaue
     Verzeichnis kostet kaum etwas. Das gefaltete formt alle Namen um, rund
     60 ms am Rechner: Es entsteht nur, wenn das genaue nichts findet. */
  const verzeichnisse = {};
  function verzeichnis(art, schluesselVon) {
    if (!verzeichnisse[art]) {
      const v = verzeichnisse[art] = new Map();
      F.forEach((row, i) => {
        const k = schluesselVon(row[SPALTE.NAME]);
        const da = v.get(k);
        if (da) da.push(i); else v.set(k, [i]);
      });
    }
    return verzeichnisse[art];
  }

  /** Die Zeile zu einem Eintrag, sonst -1. */
  function finden(e) {
    const genau = waehlen(e, verzeichnis('genau', String).get(e.n) || []);
    return genau >= 0 ? genau
      : waehlen(e, verzeichnis('gefaltet', schluessel).get(schluessel(e.n)) || []);
  }

  /** Unter gleichnamigen Zeilen die richtige.

      Die Stadt muss stimmen — außer der Termin trifft auf drei Tage genau:
      Dann ist es dasselbe Festival, nur mit anders geschriebener Stadt. Ein
      gleichnamiges Festival anderswo wird so nicht verwechselt. */
  function waehlen(e, kandidaten) {
    const stadt = FF.fold(e.s || '');
    let beste = -1, bester = Infinity;
    for (const i of kandidaten) {
      const row = F[i];
      const von = row[SPALTE.VON] || '';
      let abstand;
      if (e.v && von) {
        abstand = Math.abs(tage(e.v) - tage(von));
        if (abstand > AUSGABE_TAGE) continue;
      } else if (e.v || von) {
        // Erst jetzt mit Termin, oder nicht mehr: das Kommende vor dem Vergangenen
        abstand = AUSGABE_TAGE + (FF.vorbei(row) ? 1 : 0);
      } else {
        abstand = 0;
      }
      const gleicheStadt = !stadt || !row[SPALTE.STADT] || FF.fold(row[SPALTE.STADT]) === stadt;
      if (!gleicheStadt && !(e.v && von && abstand <= 3)) continue;
      const wert = abstand + (gleicheStadt ? 0 : 10);
      if (wert < bester) { beste = i; bester = wert; }
    }
    return beste;
  }

  /** Steht in den Daten ein anderer Termin als der, den der Besucher kennt?

      Vielleicht hat er danach schon Urlaub genommen oder die Kalenderdatei
      eingelesen. Keine Nachricht ist es, wenn Termin oder Ende erst jetzt
      bekannt werden, und wenn beides vorbei ist: Nach dem Fest berichtigt
      manche Quelle noch den letzten Tag. */
  function verschoben(e) {
    const row = F[e.i];
    const von = row[SPALTE.VON] || '', bis = row[SPALTE.BIS] || '';
    if (!e.v || (von === e.v && (bis === e.b || !bis || !e.b))) return false;
    return (e.b || e.v) >= FF.heute() || (!!von && !FF.vorbei(row));
  }

  /** Der Beginn laut Daten; was es dort nicht mehr gibt, behält den gemerkten. */
  const beginn = (e) => (e.i >= 0 ? F[e.i][SPALTE.VON] || '' : e.v);

  /** Den Eintrag nach seiner Zeile beschreiben; true, wenn sich etwas änderte.
      Einen verschobenen Termin legt erst der Besucher ab, mit „Verstanden". */
  function auffrischen(e, mitTermin = !verschoben(e)) {
    const row = F[e.i];
    const jetzt = { n: row[SPALTE.NAME], s: row[SPALTE.STADT] || '', l: row[SPALTE.LAND] || '' };
    if (mitTermin) { jetzt.v = row[SPALTE.VON] || ''; jetzt.b = row[SPALTE.BIS] || ''; }
    let anders = false;
    for (const [k, wert] of Object.entries(jetzt)) {
      if (e[k] !== wert) { e[k] = wert; anders = true; }
    }
    return anders;
  }

  /** Die Liste aus dem Speicher holen; true, wenn die Daten einen Eintrag
      geändert haben. Gesichert wird hier nicht, denn auch ein zweiter Tab
      ruft das auf: Hatte einer noch die Daten der Vorwoche, schrieb jeder
      seine Fassung zurück und weckte damit den anderen — tausendmal in der
      Sekunde, bis man einen schloss. */
  function laden() {
    let anders = false;
    liste = [];
    gemerkt = new Set();
    for (const e of lesen()) {
      e.i = finden(e);
      if (e.i >= 0) {
        // Zweimal dieselbe Zeile, etwa nach einer Terminverschiebung
        if (gemerkt.has(e.i)) { anders = true; continue; }
        gemerkt.add(e.i);
        if (auffrischen(e)) anders = true;
      }
      liste.push(e);
    }
    return anders;
  }

  /* ---------------- Merken und herausnehmen ---------------- */

  const hat = (i) => gemerkt.has(i);

  function umschalten(i) {
    meldung = null;
    const da = liste.findIndex((e) => e.i === i);
    if (da >= 0) {
      liste.splice(da, 1);
      gemerkt.delete(i);
    } else {
      if (liste.length >= HOECHSTENS) {
        alert(t('fav.full', { n: zahl(HOECHSTENS) }));
        return;
      }
      const e = { i };
      auffrischen(e);
      liste.push(e);
      gemerkt.add(i);
    }
    sichern();
    zeichnen();
  }

  /** „Verstanden": Ab jetzt gilt der neue Termin als bekannt. */
  function terminAblegen(e) {
    meldung = null;
    auffrischen(e, true);
    sichern();
    zeichnen();
  }

  /** Einen Eintrag ohne Zeile herausnehmen — der Stern dort kennt keine. */
  function entfernen(e) {
    meldung = null;
    liste = liste.filter((x) => x !== e);
    sichern();
    zeichnen();
  }

  /* ---------------- Teilen ----------------
     Nur Name, Beginn und Stadt reisen mit — genug zum Wiederfinden, und der
     Link bleibt kurz. Die Webadresse nimmt die Seite aus ihren eigenen Daten,
     nie aus dem Link. */

  function alsLink() {
    return location.origin + location.pathname + '#m='
      + FF.packen(liste.map((e) => [e.n, beginn(e), e.s || '']));
  }

  /** Ein geteilter Link kommt zur Merkliste dazu, er ersetzt sie nicht. */
  function geteiltesUebernehmen() {
    const treffer = (location.hash || '').match(/[#&]m=([A-Za-z0-9_-]+)/);
    if (!treffer) return;
    let geteilt;
    try {
      geteilt = FF.auspacken(treffer[1]);
    } catch (_) { /* beschädigter Link, kein Grund zum Absturz */ }
    // Dann bleibt er im Adressfeld, und wunsch.js sagt es
    if (!Array.isArray(geteilt)) return;
    history.replaceState(null, '', location.pathname + location.search);

    let dazu = 0, voll = false;
    for (const x of geteilt) {
      if (!Array.isArray(x)) continue;
      const e = sauber({ n: x[0], v: x[1], s: x[2] });
      if (!e.n) continue;
      e.i = finden(e);
      const schonDa = e.i >= 0 ? gemerkt.has(e.i)
        : liste.some((y) => y.i < 0 && y.n === e.n && y.v === e.v);
      if (schonDa) continue;
      if (liste.length >= HOECHSTENS) { voll = true; break; }
      if (e.i >= 0) { auffrischen(e, true); gemerkt.add(e.i); }
      liste.push(e);
      dazu++;
    }
    sichern();
    meldung = () => [dazu === 0 ? t('fav.takenNone') : dazu === 1 ? t('fav.takenOne')
                       : t('fav.taken', { n: zahl(dazu) }),
                     voll ? t('fav.full', { n: zahl(HOECHSTENS) }) : ''].join(' ').trim();
    zeichnen();
    if (liste.length) $('s-merkliste').scrollIntoView({ block: 'start' });
  }

  async function teilen(ev) {
    const link = alsLink();
    try {
      await navigator.clipboard.writeText(link);
      ev.target.textContent = t('lists.copied');
      setTimeout(() => { ev.target.textContent = t('lists.share'); }, 2000);
    } catch (_) {
      prompt(t('lists.share'), link);   // ohne Zwischenablage
    }
  }

  /* ---------------- Kalenderdatei ----------------
     iCalendar nach RFC 5545: ganztägige Termine, das Ende einen Tag nach dem
     letzten Festivaltag — DTEND zählt nicht mit. Zeilen enden auf CRLF und
     werden nach 75 Bytes umbrochen; Bytes, nicht Zeichen: Ein Umlaut zählt
     doppelt und darf nicht mitten durchgeschnitten werden. */

  /** In den Kalender kommt, was einen Termin hat, noch kommt und stattfindet. */
  const kalenderfaehig = (row) => !!row[SPALTE.VON] && !row[SPALTE.ABGESAGT] && !FF.vorbei(row);

  const zwei = (n) => String(n).padStart(2, '0');

  /** „2026-12-25" → „20261225", mit `plus` Tagen weiter. In UTC gerechnet,
      damit keine Zeitumstellung einen Tag verschluckt. */
  function tagWert(iso, plus = 0) {
    const [y, m, d] = iso.split('-').map(Number);
    const tag = new Date(Date.UTC(y, m - 1, d + plus));
    return `${tag.getUTCFullYear()}${zwei(tag.getUTCMonth() + 1)}${zwei(tag.getUTCDate())}`;
  }

  /** DTSTAMP: der Zeitpunkt des Exports, in UTC — so verlangt es die Norm. */
  function stempel(jetzt = new Date()) {
    return `${jetzt.getUTCFullYear()}${zwei(jetzt.getUTCMonth() + 1)}${zwei(jetzt.getUTCDate())}`
      + `T${zwei(jetzt.getUTCHours())}${zwei(jetzt.getUTCMinutes())}${zwei(jetzt.getUTCSeconds())}Z`;
  }

  /** Ein Textwert: Backslash, Semikolon, Komma und Zeilenumbruch geschützt. */
  const textwert = (s) => String(s).replace(/\\/g, '\\\\').replace(/;/g, '\\;')
    .replace(/,/g, '\\,').replace(/\r?\n/g, '\\n');

  const bytes = (zeichen) => {
    const c = zeichen.codePointAt(0);
    return c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4;
  };

  /** Eine Inhaltszeile, nach 75 Bytes umbrochen; die Folgezeile beginnt mit
      einem Leerzeichen, das beim Lesen wieder entfällt. */
  function falten(zeile) {
    const teile = [];
    let stueck = '', laenge = 0, grenze = 75;
    for (const zeichen of zeile) {
      const n = bytes(zeichen);
      if (laenge + n > grenze) {
        teile.push(stueck);
        stueck = ''; laenge = 0; grenze = 74;
      }
      stueck += zeichen; laenge += n;
    }
    teile.push(stueck);
    return teile.join('\r\n ');
  }

  /** Name, Stadt und Jahr — ohne den Tag, damit ein verschobener Termin
      denselben Eintrag trifft. */
  const ausgabe = (row) => [schluessel(row[SPALTE.NAME]), FF.fold(row[SPALTE.STADT] || ''),
                            (row[SPALTE.VON] || '').slice(0, 4)].join('|');

  /** Dieselbe Kennung bei jedem Export, damit der Kalender beim zweiten
      Einlesen ersetzt statt verdoppelt.

      Zweimal im Jahr am selben Ort: Die „Heavy Metal Fans" in Hagen treffen
      sich im September und im Oktober 2027, und der eine Termin verdrängte im
      Kalender den anderen. Deshalb hängt die zweite Ausgabe eines Jahres ihre
      Nummer an. Die erste nicht: Unter der Kennung ohne Nummer steht sie
      schon in Kalendern. */
  function kennung(i) {
    let quelle = ausgabe(F[i]);
    const imJahr = verzeichnis('gefaltet', schluessel).get(schluessel(F[i][SPALTE.NAME]))
      .filter((j) => ausgabe(F[j]) === quelle)
      .sort((x, y) => tage(F[x][SPALTE.VON]) - tage(F[y][SPALTE.VON]));
    if (imJahr[0] !== i) quelle += '|' + (imJahr.indexOf(i) + 1);
    let a = 0x811c9dc5, b = 0x9e3779b9;
    for (const zeichen of quelle) {
      const c = zeichen.codePointAt(0);
      a = Math.imul(a ^ c, 0x01000193) >>> 0;
      b = Math.imul(b ^ c, 0x5bd1e995) >>> 0;
    }
    return `${a.toString(16).padStart(8, '0')}${b.toString(16).padStart(8, '0')}@festival-finder`;
  }

  function termin(i, jetzt) {
    const row = F[i];
    const von = row[SPALTE.VON];
    const bis = row[SPALTE.BIS] && row[SPALTE.BIS] >= von ? row[SPALTE.BIS] : von;
    const ort = [row[SPALTE.ORT], row[SPALTE.STADT], FF.landname(row[SPALTE.LAND])]
      .filter(Boolean).join(', ');
    const web = /^https?:\/\/\S+$/.test(row[SPALTE.WEB] || '') ? row[SPALTE.WEB] : '';
    const zeilen = [
      'BEGIN:VEVENT',
      'UID:' + kennung(i),
      'DTSTAMP:' + jetzt,
      'DTSTART;VALUE=DATE:' + tagWert(von),
      'DTEND;VALUE=DATE:' + tagWert(bis, 1),
      'SUMMARY:' + textwert(row[SPALTE.NAME]),
    ];
    if (ort) zeilen.push('LOCATION:' + textwert(ort));
    if (row[SPALTE.LAT] != null) zeilen.push(`GEO:${row[SPALTE.LAT]};${row[SPALTE.LON]}`);
    if (web) zeilen.push('URL:' + web);
    zeilen.push('DESCRIPTION:' + textwert([t('fav.icsNote'), web].filter(Boolean).join('\n')),
                // Ein Festival auf der Liste ist ein Vorhaben, noch kein belegter Tag
                'TRANSP:TRANSPARENT',
                'END:VEVENT');
    return zeilen;
  }

  /** Die ganze Datei für die genannten Zeilen. */
  function kalender(zeilen) {
    const jetzt = stempel();
    const inhalt = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Festival Finder//Merkliste//DE',
                    'CALSCALE:GREGORIAN', 'METHOD:PUBLISH'];
    for (const i of zeilen) inhalt.push(...termin(i, jetzt));
    inhalt.push('END:VCALENDAR');
    return inhalt.map(falten).join('\r\n') + '\r\n';
  }

  /** Ein Dateiname, den jedes System annimmt. */
  const dateiname = (name) => String(name).normalize('NFC')
    .replace(/[\\/:*?"<>|\u0000-\u001f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 60)
    || 'festival';

  /** Die Datei entsteht hier und wird gespeichert; hochgeladen wird nichts. */
  function herunterladen(name, inhalt) {
    const url = URL.createObjectURL(new Blob([inhalt], { type: 'text/calendar;charset=utf-8' }));
    const a = element('a');
    a.href = url;
    a.download = name;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }

  /** „In den Kalender" für ein Festival: in der Merkliste ein Knopf, in der
      Karte einer, der aussieht wie die Links daneben. Darunter steht nach dem
      Klick, wie es weitergeht: Die Datei liegt bei den Downloads, und
      eingetragen ist noch nichts. */
  function kalenderknopf(i, klasse = 'ghost small') {
    const beides = element('div', 'kalender');
    const knopf = element('button', klasse, t('fav.calendar'));
    knopf.type = 'button';
    knopf.title = t('fav.calendarTitle');
    const danach = element('p', 'hint ok');
    danach.setAttribute('role', 'status');
    knopf.addEventListener('click', () => {
      herunterladen(dateiname(F[i][SPALTE.NAME]) + '.ics', kalender([i]));
      danach.textContent = t('fav.calendarDone');
    });
    beides.append(knopf, danach);
    return beides;
  }

  function alleInDenKalender() {
    const zeilen = liste.filter((e) => e.i >= 0 && kalenderfaehig(F[e.i]))
      .sort(reihenfolge).map((e) => e.i);
    if (!zeilen.length) return;
    herunterladen('festival-finder.ics', kalender(zeilen));
    meldung = () => t('fav.calendarDone');
    hinweisZeichnen();
  }

  /* ---------------- Anzeige ---------------- */

  /** Der Knopf beschreibt, was er tut: merken oder herausnehmen. */
  function sternSetzen(knopf, an, name) {
    knopf.classList.toggle('on', an);
    knopf.textContent = an ? '★' : '☆';
    knopf.title = t(an ? 'fav.remove' : 'fav.add', { name });
    knopf.setAttribute('aria-label', knopf.title);
  }

  /** Der Stern vor dem Namen einer Karte. */
  function stern(i) {
    const knopf = element('button', 'merk');
    knopf.type = 'button';
    knopf.dataset.i = i;
    sternSetzen(knopf, hat(i), F[i][SPALTE.NAME]);
    knopf.addEventListener('click', () => umschalten(i));
    return knopf;
  }

  /** Alle Sterne auf der Seite nachziehen — nach jeder Änderung, auch der
      aus der Merkliste heraus. */
  function sterneZeichnen() {
    for (const knopf of document.querySelectorAll('button.merk[data-i]')) {
      const i = Number(knopf.dataset.i);
      sternSetzen(knopf, hat(i), F[i][SPALTE.NAME]);
    }
  }

  /** Kommendes nach Datum, dann Kommendes ohne Termin, dann Vergangenes —
      das jüngste zuerst —, zuletzt, was es nicht mehr gibt. */
  function gruppe(e) {
    if (e.i < 0) return 3;
    const row = F[e.i];
    if (FF.vorbei(row)) return 2;
    return row[SPALTE.VON] ? 0 : 1;
  }

  function reihenfolge(a, b) {
    const ga = gruppe(a), gb = gruppe(b);
    if (ga !== gb) return ga - gb;
    const va = beginn(a), vb = beginn(b);
    const nachDatum = va < vb ? -1 : va > vb ? 1 : 0;
    return (ga === 2 ? -nachDatum : nachDatum) || FF.sammler().compare(a.n, b.n);
  }

  /** Der Termin, wie er beim Merken galt */
  const gemerkterTermin = (e) =>
    (e.v ? FF.datum(e.v) + (e.b && e.b !== e.v ? ' – ' + FF.datum(e.b) : '') : '');

  /** Unter dem neuen Termin der alte, bis man ihn wegklickt. */
  function alterTerminZeichnen(e) {
    const zeile = element('div', 'hint warn merk-alt', t('fav.before', { datum: gemerkterTermin(e) }));
    // Die Kalenderdatei weiß von der Verschiebung nichts
    if (kalenderfaehig(F[e.i])) zeile.append(' ' + t('fav.calendarAgain'));
    const knopf = element('button', 'ghost small', t('fav.understood'));
    knopf.type = 'button';
    knopf.addEventListener('click', () => terminAblegen(e));
    zeile.append(' ', knopf);
    return zeile;
  }

  function eintragZeichnen(e) {
    const row = e.i >= 0 ? F[e.i] : null;
    const li = element('li', !row || FF.vorbei(row) || row[SPALTE.ABGESAGT] ? 'blass' : '');

    let knopf;
    if (row) {
      knopf = stern(e.i);
    } else {
      knopf = element('button', 'merk');
      knopf.type = 'button';
      sternSetzen(knopf, true, e.n);
      knopf.addEventListener('click', () => entfernen(e));
    }

    const text = element('div', 'merk-text');
    const name = element('b');
    if (row && row[SPALTE.WEB]) {
      const a = element('a', '', row[SPALTE.NAME]);
      a.href = row[SPALTE.WEB]; a.target = '_blank'; a.rel = 'noopener';
      a.title = t('card.websiteTitle', { name: row[SPALTE.NAME] });
      name.append(a);
    } else {
      name.textContent = row ? row[SPALTE.NAME] : e.n;
    }
    text.append(name);
    const verlegt = !!row && !row[SPALTE.ABGESAGT] && verschoben(e);
    if (row && row[SPALTE.ABGESAGT]) {
      const flagge = element('span', 'flag', t('card.cancelled'));
      flagge.title = t('card.cancelledTitle');
      text.append(' ', flagge);
    } else if (row) {
      // Nur ein Tag mehr oder weniger am Ende ist noch keine Verschiebung
      if (verlegt && row[SPALTE.VON] !== e.v) text.append(' ', element('span', 'flag', t('fav.moved')));
      const neu = FF.neuheit(e.i);
      if (neu) text.append(' ', FF.neuMarke(neu));
    }

    const angaben = [];
    if (row) {
      angaben.push(FF.termin(row),
                   [row[SPALTE.STADT], FF.landname(row[SPALTE.LAND])].filter(Boolean).join(', '));
      const km = FF.entfernungVon(row);
      if (km != null) angaben.push(`${zahl(km)} km`);
      if (FF.vorbei(row)) angaben.push(t('fav.past'));
    } else {
      // Was es nicht mehr gibt, zeigt, was beim Merken galt
      angaben.push(gemerkterTermin(e), [e.s, FF.landname(e.l)].filter(Boolean).join(', '),
                   t('fav.gone'));
    }
    text.append(element('div', 'hint', angaben.filter(Boolean).join(' · ')));
    if (verlegt) text.append(alterTerminZeichnen(e));

    li.append(knopf, text);
    if (row && kalenderfaehig(row)) li.append(kalenderknopf(e.i));
    return li;
  }

  function hinweisZeichnen() {
    const hinweis = $('merkliste-hinweis');
    hinweis.className = 'hint' + (speicherFehlt ? ' warn' : meldung ? ' ok' : '');
    // Beides: Auch ohne Speicher soll man lesen, was ein Klick bewirkt hat
    hinweis.textContent = [speicherFehlt ? t('fav.noStore') : '', meldung ? meldung() : '']
      .join(' ').trim();
  }

  function zeichnen() {
    gezeichnetAb = state.home;
    sterneZeichnen();
    $('s-merkliste').hidden = !liste.length;
    if (!liste.length) return;

    const ziel = $('merkliste-eintraege');
    ziel.innerHTML = '';
    for (const e of [...liste].sort(reihenfolge)) ziel.append(eintragZeichnen(e));

    $('merkliste-stat').textContent = liste.length === 1 ? t('fav.statOne')
      : t('fav.stat', { n: zahl(liste.length) });
    $('merkliste-kalender').disabled = !liste.some((e) => e.i >= 0 && kalenderfaehig(F[e.i]));
    hinweisZeichnen();
  }

  /** Nach einem anderen Wohnort stimmen die Kilometer nicht mehr. */
  function nachziehen() {
    if (state.home !== gezeichnetAb) zeichnen();
  }

  /** Beim Laden: die Liste wiederfinden, einen geteilten Link übernehmen. */
  function start() {
    if (laden()) sichern();
    $('merkliste-kalender').addEventListener('click', alleInDenKalender);
    $('merkliste-teilen').addEventListener('click', teilen);
    // Auch später noch: Wer den Link antippt, während die App schon offen
    // ist, bekommt keinen Seitenaufbau — nur ein neues Adressfeld.
    window.addEventListener('hashchange', geteiltesUebernehmen);
    // In einem zweiten Tab gemerkt oder herausgenommen: hier nachziehen, und
    // nur lesen (warum, steht bei `laden`).
    window.addEventListener('storage', (ev) => {
      if (ev.key === SPEICHER) { laden(); zeichnen(); }
    });
    geteiltesUebernehmen();
    zeichnen();
  }

  Object.assign(FF, {
    merkliste: { start, zeichnen, nachziehen, stern, hat, umschalten, kalenderknopf,
                 kalenderfaehig, kalender, falten, alsLink, finden, nurHier, HOECHSTENS },
  });
})();
