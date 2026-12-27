/* Ähnliche Festivals: wo viele derselben Bands spielen.

   Der Browser rechnet es selbst aus den Lineups in data.js; nachgeladen wird
   nichts. Verglichen wird nur unter kommenden Festivals mit Termin. Vergangene
   Ausgaben bleiben 500 Tage im Bestand, lenken aber keine Suche nach vorn:
   Ein Festival, das vorbei ist, bekommt keine Vorschläge und ist keiner.
   Abgesagtes wird nicht vorgeschlagen; ein abgesagtes Festival bekommt
   welche, denn gerade dort sucht man Ersatz.

   Ähnlich heißt: mindestens drei gemeinsame Bands, und die machen mindestens
   ein Zehntel des kleineren Lineups aus — sonst teilten zwei große Festivals
   über ihre Headliner mit fast jedem anderen großen etwas. Gereiht wird nach
   dem Kosinusmaß, den gemeinsamen Bands geteilt durch die Wurzel aus dem
   Produkt beider Lineuplängen: Ein kleines Festival findet so zuerst
   seinesgleichen, nicht das größte, das zufällig vier seiner Bands bucht. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { t, zahl, F, BANDS, SPALTE, acts: sets } = FF;

  //: So viele Bands müssen zwei Festivals mindestens gemeinsam haben …
  const MINDESTENS = 3;
  //: … und so viel vom Lineup des kleineren
  const ANTEIL = 0.1;
  //: So viele Vorschläge je Festival
  const HOECHSTENS = 5;
  //: Gleicher Beginn auf einen Tag genau, fast dasselbe Lineup, keine 50 km
  //: auseinander: dasselbe Festival, zweimal im Bestand („2000 Trees" und
  //: „2000trees") — kein Vorschlag, und unter den Vorschlägen nur einmal.
  //: Rock am Ring und Rock im Park teilen alles außer dem Ort; die bleiben.
  const GLEICH_WERT = 0.8;
  const GLEICH_KM = 50;
  //: So viele gemeinsame Bands stehen da, die übrigen im Hinweistext
  const NAMEN = 8;

  const element = (tag, klasse, text) => {
    const el = document.createElement(tag);
    if (klasse) el.className = klasse;
    if (text !== undefined) el.textContent = text;
    return el;
  };

  /** Kommt das Festival noch, mit Termin und Lineup? */
  const kommend = (row) => !!row[SPALTE.VON] && !FF.vorbei(row) && row[SPALTE.LINEUP].length > 0;

  /* Band → Zeilen der kommenden, nicht abgesagten Festivals, die sie nennen.
     Erst gebaut, wenn die erste Karte fragt, und nur über die kommenden:
     gut tausend Festivals statt aller Zeilen. */
  let verzeichnis = null;
  const fertig = new Map();       // Zeile → Vorschläge, einmal gerechnet

  function aufbauen() {
    verzeichnis = new Map();
    F.forEach((row, i) => {
      if (!kommend(row) || row[SPALTE.ABGESAGT]) return;
      for (const b of sets[i]) {
        const da = verzeichnis.get(b);
        if (da) da.push(i); else verzeichnis.set(b, [i]);
      }
    });
  }

  const tage = (iso) => Date.parse(iso) / 864e5;

  /** Kosinusmaß zweier Lineups, wie oben beschrieben. */
  function kosinus(a, b) {
    const [klein, gross] = sets[a].size <= sets[b].size ? [sets[a], sets[b]] : [sets[b], sets[a]];
    let n = 0;
    for (const band of klein) if (gross.has(band)) n++;
    return n / Math.sqrt(sets[a].size * sets[b].size);
  }

  /** Zwei Zeilen am selben Ort, auf einen Tag genau zur selben Zeit?
      Ohne Koordinaten entscheidet die Stadt. */
  function beieinander(a, b) {
    if (Math.abs(tage(a[SPALTE.VON]) - tage(b[SPALTE.VON])) > 1) return false;
    if (a[SPALTE.LAT] != null && b[SPALTE.LAT] != null) {
      return FF.luftlinie(a[SPALTE.LAT], a[SPALTE.LON], b[SPALTE.LAT], b[SPALTE.LON]) < GLEICH_KM;
    }
    return FF.fold(a[SPALTE.STADT] || '') === FF.fold(b[SPALTE.STADT] || '');
  }

  /** Welche dieser Zeilen gehören zu einem Festival? Zeilen mit gleichem
      Namensschlüssel, und Zeilen, die beieinander liegen und fast dasselbe
      Lineup haben — und das weitergereicht: Führen zwei Quellen eine Tour
      unter zwei Schreibweisen, verbindet eine gemeinsame Station alle
      Stationen beider. Gibt je Zeile den Schlüssel ihrer Gruppe.

      Verglichen werden nur Zeilen, die auf einen Tag genau zugleich
      beginnen; die übrigen können nicht dasselbe sein. */
  function gruppieren(zeilen) {
    const schluessel = (j) => FF.namensschluessel(F[j][SPALTE.NAME]);
    const oben = new Map();                 // Schlüssel → Schlüssel, bis zur Wurzel
    const wurzel = (k) => { while (oben.get(k) !== k) k = oben.get(k); return k; };
    const nachTag = new Map();              // Tag → Zeilen, die dann beginnen
    for (const j of zeilen) {
      const k = schluessel(j);
      if (!oben.has(k)) oben.set(k, k);
      const tag = Math.round(tage(F[j][SPALTE.VON]));
      for (const nachbar of [tag - 1, tag, tag + 1]) {
        for (const x of nachTag.get(nachbar) || []) {
          if (!beieinander(F[x], F[j]) || kosinus(x, j) < GLEICH_WERT) continue;
          const a = wurzel(schluessel(x)), b = wurzel(k);
          if (a !== b) oben.set(b, a);
        }
      }
      if (!nachTag.has(tag)) nachTag.set(tag, []);
      nachTag.get(tag).push(j);
    }
    return (j) => wurzel(schluessel(j));
  }

  /** Bis zu fünf Vorschläge für die Zeile i, die ähnlichsten zuerst:
      [{ j: Zeile, wert: Kosinusmaß, gemeinsam: [Bandnummern] }].

      Eine andere Zeile desselben Festivals ist kein Vorschlag, und unter den
      Vorschlägen steht jedes Festival nur einmal. Von mehreren Zeilen eines
      Festivals — zwei Ausgaben, zwei Quellen, die Stationen einer Tour —
      bleibt die ähnlichste, bei Gleichstand die frühere; sonst füllte eine
      Tour mit fünf Stationen alle fünf Plätze. */
  function vorschlaege(i) {
    if (fertig.has(i)) return fertig.get(i);
    const row = F[i];
    const aus = [];
    if (kommend(row)) {
      if (!verzeichnis) aufbauen();
      const zaehler = new Map();
      for (const b of sets[i]) {
        for (const j of verzeichnis.get(b) || []) {
          if (j !== i) zaehler.set(j, (zaehler.get(j) || 0) + 1);
        }
      }
      const eigen = sets[i].size;
      const kandidaten = [];
      for (const [j, n] of zaehler) {
        const fremd = sets[j].size;
        if (n < MINDESTENS || n < ANTEIL * Math.min(eigen, fremd)) continue;
        kandidaten.push({ j, n, wert: n / Math.sqrt(eigen * fremd) });
      }
      const beginn = (j) => F[j][SPALTE.VON];
      kandidaten.sort((a, b) => b.wert - a.wert || b.n - a.n ||
        (beginn(a.j) < beginn(b.j) ? -1 : beginn(a.j) > beginn(b.j) ? 1 : a.j - b.j));

      const gruppe = gruppieren([i, ...kandidaten.map((k) => k.j)]);
      const vergeben = new Set([gruppe(i)]);
      for (const { j, wert } of kandidaten) {
        const g = gruppe(j);
        if (vergeben.has(g)) continue;
        vergeben.add(g);
        // Gereiht werden die Namen erst auf der Karte, in der Sprache, die
        // dann gilt
        aus.push({ j, wert, gemeinsam: [...sets[i]].filter((b) => sets[j].has(b)) });
        if (aus.length === HOECHSTENS) break;
      }
    }
    fertig.set(i, aus);
    return aus;
  }

  /* ---------------- Auf der Karte ---------------- */

  function eintrag({ j, gemeinsam }) {
    const row = F[j];
    const li = element('li');
    const text = element('div', 'aehnlich-text');

    const name = element('b');
    if (row[SPALTE.WEB]) {
      const a = element('a', '', row[SPALTE.NAME]);
      a.href = row[SPALTE.WEB]; a.target = '_blank'; a.rel = 'noopener';
      a.title = t('card.websiteTitle', { name: row[SPALTE.NAME] });
      name.append(a);
    } else {
      name.textContent = row[SPALTE.NAME];
    }
    text.append(name);

    const angaben = [FF.termin(row),
                     [row[SPALTE.STADT], FF.landname(row[SPALTE.LAND])].filter(Boolean).join(', ')];
    const km = FF.entfernungVon(row, undefined, j);
    if (km != null && !Number.isNaN(km)) angaben.push(`${zahl(km)} km`);
    text.append(element('div', 'hint', angaben.filter(Boolean).join(' · ')));

    const ordnung = FF.sammler();
    const namen = gemeinsam.map((b) => BANDS[b]).sort((a, b) => ordnung.compare(a, b));
    const bands = element('div', 'hint', t('similar.shared', {
      n: zahl(namen.length),
      bands: namen.slice(0, NAMEN).join(', ') + (namen.length > NAMEN ? ', …' : ''),
    }));
    if (namen.length > NAMEN) bands.title = namen.join(', ');
    text.append(bands);

    // Der Stern merkt den Vorschlag, wie an jeder Karte
    li.append(FF.merkliste.stern(j), text);
    return li;
  }

  /** Unter dem Lineup, zugeklappt, mit der Zahl der Vorschläge — ohne
      Vorschlag gar nichts. */
  function abschnitt(i) {
    const liste = vorschlaege(i);
    if (!liste.length) return null;
    const det = element('details', 'aehnlich');
    const kopf = element('summary', '', t('similar.title', { n: liste.length }));
    kopf.title = t('similar.titleTip');
    const ul = element('ul');
    for (const v of liste) ul.append(eintrag(v));
    det.append(kopf, ul);
    return det;
  }

  Object.assign(FF, { aehnlich: { vorschlaege, abschnitt, MINDESTENS, ANTEIL, HOECHSTENS } });
})();
