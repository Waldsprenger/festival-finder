/* Die Kette: eine Frage nach der anderen.

   Sieben Schritte bauen sich nacheinander auf. Jeder beantwortete klappt zu
   einer Zeile zusammen, bevor der nächste erscheint — sieben offene Panels
   übereinander wären dieselbe lange Seite, nur langsamer aufgedeckt. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { $, t, zahl, state, KETTE } = FF;

  const sektion = (name) => document.querySelector(`[data-schritt="${name}"]`);

  /** „klein", „mittel", „groß" in der geltenden Sprache — für die Kurzzeile
      und die Karten. */
  const STUFENTEXT = { klein: 'size.klein', mittel: 'size.mittel', gross: 'size.gross' };
  const groessenname = (stufe) => t(STUFENTEXT[stufe]);

  /** Kurzfassung eines beantworteten Schritts — was gerade gilt. */
  function zusammenfassung(name) {
    const aus = (text) => ({ text, aktiv: false });
    const an = (text) => ({ text, aktiv: true });
    switch (name) {
      case 'ort':
        return state.home ? an(state.home.label) : aus(t('s1.sumNone'));
      case 'zeit': {
        const z = state.zeit;
        if (z.von && z.bis) return an(t('s2.sum', { von: FF.datum(z.von), bis: FF.datum(z.bis) }));
        if (z.von) return an(t('s2.sumFrom', { von: FF.datum(z.von) }));
        if (z.bis) return an(t('s2.sumTo', { bis: FF.datum(z.bis) }));
        return aus(t('s2.sumAll'));
      }
      case 'entfernung': {
        const e = state.entfernung;
        if (!e.an) return aus(t('s3.sumOff'));
        const bis = e.bis === null ? '∞' : zahl(e.bis);
        // Ohne Wohnort filtert die Grenze nichts. Sie bleibt stehen und gilt
        // wieder, sobald einer da ist.
        return state.home ? an(t('s3.sum', { bis })) : aus(t('s3.sumNoHome', { bis }));
      }
      case 'preis': {
        const p = state.preis;
        if (!p.an) return aus(t('s4.sumOff'));
        const w = FF.WAEHRUNG_ZEICHEN[p.waehrung] || p.waehrung;
        return an(t('s4.sum', { bis: p.bis === null ? '∞' : zahl(p.bis), w }));
      }
      case 'groesse': {
        const g = state.groesse;
        if (!g.an) return aus(t('size.sumOff'));
        if (!g.stufen.length) return an(t(g.ohneAngabe ? 'size.sumAny' : 'size.sumKnown'));
        return an(FF.aufzaehlen(g.stufen.map(groessenname), FF.sprache(), true));
      }
      case 'bands': {
        const n = state.bands.auswahl.size;
        if (!state.bands.an) return aus(t('s5.sumOff'));
        return an(n === 1 ? t('s5.sum1') : t('s5.sum', { n: zahl(n) }));
      }
      case 'genre': {
        const n = state.genre.auswahl.size;
        if (!state.genre.an) return aus(t('s6.sumOff'));
        return an(n === 1 ? t('s6.sum1') : t('s6.sum', { n: zahl(n) }));
      }
      default:
        return aus('');
    }
  }

  /** Zu einem Abschnitt springen. Der Fokus kommt auf die Überschrift: Der
      gedrückte Knopf ist mit seinem Schritt zugeklappt, Vorleseprogramme
      nennen so die neue Frage, und in einem Textfeld ginge am Handy die
      Tastatur auf. Ob die Seite dabei gleitet, sagt `scroll-behavior` im Stil;
      `behavior: 'smooth'` überginge, wer sich Bewegung verbeten hat. */
  function hin(ziel) {
    const titel = ziel.querySelector('h2');
    titel.tabIndex = -1;
    titel.focus({ preventScroll: true });
    ziel.scrollIntoView({ block: 'start' });
  }

  /** Einen Schritt aufklappen, auch einen beantworteten. */
  function oeffnen(name) {
    state.offen = name;
    FF.zeichnen();
    hin(sektion(name));
  }

  /** Eine Knopfliste neu bauen, ohne dass der gerade gedrückte Knopf den Fokus
      verliert: Wer mit der Tastatur mehrere Genres wählt, stand sonst nach
      jedem wieder am Anfang der Seite. */
  function fokusHalten(liste, bauen) {
    const knoepfe = () => [...liste.querySelectorAll('button')];
    const nr = knoepfe().indexOf(document.activeElement);
    bauen();
    if (nr < 0) return;
    const neu = knoepfe();
    if (!neu.length) liste.tabIndex = -1;
    (neu[nr] || neu[neu.length - 1] || liste).focus({ preventScroll: true });
  }

  /** Die Kurzzeile eines zusammengeklappten Schritts, samt „Ändern". */
  function kurzzeile(sec, name) {
    let kurz = sec.querySelector('.kurz');
    if (!kurz) {
      kurz = document.createElement('div');
      kurz.className = 'kurz';
      const text = document.createElement('span');
      const knopf = document.createElement('button');
      knopf.type = 'button';
      knopf.className = 'ghost small';
      knopf.addEventListener('click', () => oeffnen(name));
      kurz.append(text, knopf);
      sec.querySelector('h2').append(kurz);
    }
    const { text, aktiv } = zusammenfassung(name);
    const [feld, knopf] = kurz.children;
    feld.textContent = text;
    feld.className = 'kurz-text' + (aktiv ? '' : ' aus');
    knopf.textContent = t('s.change');
    knopf.title = t('s.changeTitle');
    return kurz;
  }

  /** Kein Treffer: Woran liegt es? Am ersten Schritt, nach dem nichts mehr
      übrig ist. Die danach zu lockern, brächte nichts zurück. */
  function ohneTrefferZeichnen(rest) {
    const nr = KETTE.findIndex((name) => !rest[name]);
    // -1: Es gibt Treffer. 0: Der Bestand selbst ist leer.
    $('ohne-treffer').hidden = nr < 1;
    if (nr < 1) return;
    $('ohne-treffer-grund').textContent = t('res.noneStep', {
      nr: nr + 1, kurz: zusammenfassung(KETTE[nr]).text, n: zahl(rest[KETTE[nr - 1]]),
    });
    const knopf = $('ohne-treffer-knopf');
    knopf.textContent = t('res.changeStep', { nr: nr + 1 });
    knopf.onclick = () => oeffnen(KETTE[nr]);
  }

  /** Sagt Vorleseprogrammen, wie viele Festivals übrig sind: im Ergebnis oder
      unter dem offenen Schritt. Erst nach einer Pause, sonst kämen beim Tippen
      von „150" drei Zahlen. Beim Laden der Seite gibt es noch nichts zu melden. */
  let ansageUhr = null, angesagt = null;
  function ansagen() {
    clearTimeout(ansageUhr);
    ansageUhr = setTimeout(() => {
      const orte = $('s-ergebnis').hidden ? [sektion(state.offen)?.querySelector('[data-rest]')]
        : [$('result-stat'), !$('ohne-treffer').hidden && $('ohne-treffer-grund')];
      const text = orte.filter(Boolean).map((el) => el.textContent).join(' ');
      if (angesagt !== null && text !== angesagt) $('ansage').textContent = text;
      angesagt = text;
    }, 800);
  }

  /** Baut die Kette neu auf: was sichtbar ist, was offen, was zugeklappt.
      `rest` sagt je Schritt, wie viele Festivals ihn überstehen, `gesamt`,
      wie viele überhaupt im Blick sind — ohne das, was vor dem Zeitraum
      vorbei war. */
  function zeichnen(rest, gesamt) {
    let davorBeantwortet = true;
    for (const name of KETTE) {
      const sec = sektion(name);
      const beantwortet = !!state.antwort[name];
      sec.hidden = !davorBeantwortet;
      // Aufgeklappt ist, was offen gewählt wurde — und alles Unbeantwortete,
      // damit nie ein Schritt ohne Inhalt dasteht.
      const offen = name === state.offen || !beantwortet;
      sec.classList.toggle('erledigt', !offen);
      sec.classList.toggle('dran', offen && davorBeantwortet && !beantwortet);
      sec.querySelector('.koerper').hidden = !offen;
      kurzzeile(sec, name).hidden = offen;

      const feld = sec.querySelector('[data-rest]');
      if (feld && !sec.hidden) {
        feld.innerHTML = t('s.rest', { n: '<b>' + zahl(rest[name]) + '</b>',
                                      gesamt: zahl(gesamt) });
      }
      davorBeantwortet = davorBeantwortet && beantwortet;
    }
    // Ohne Wohnort misst keine Entfernung: „Ja" geht dann nicht, und darüber
    // steht, warum.
    $('entfernung-ohne-ort').hidden = !!state.home;
    document.querySelector('[data-wahl="entfernung"][data-wert="ja"]').disabled = !state.home;

    $('s-ergebnis').hidden = !KETTE.every((n) => state.antwort[n]);
    ohneTrefferZeichnen(rest);
    ansagen();
  }

  /** Eine Frage ist beantwortet: den nächsten offenen Schritt aufklappen. */
  function beantworten(name) {
    // Eine langsame Ortssuche kommt an, während jemand schon einen anderen
    // Schritt ausfüllt: Der bleibt offen.
    if (state.antwort[name] && state.offen !== name) {
      FF.zeichnen();
      return;
    }
    state.antwort[name] = true;
    const naechster = KETTE.find((n) => !state.antwort[n]);
    state.offen = naechster || null;
    FF.zeichnen();
    const ziel = naechster ? sektion(naechster) : $('s-ergebnis');
    if (ziel && !ziel.hidden) hin(ziel);
  }

  /** Ja oder Nein auf eine der Filterfragen. */
  function wahlSetzen(name, an) {
    state[name].an = an;
    const inhalt = $(name + '-inhalt');
    if (inhalt) inhalt.hidden = !an;
    for (const btn of document.querySelectorAll(`[data-wahl="${name}"]`)) {
      btn.setAttribute('aria-pressed', String((btn.dataset.wert === 'ja') === an));
    }
    if (state.antwort[name]) {
      FF.zeichnen();
    } else if (an) {
      // „Ja" beantwortet die Frage auch — der Inhalt bleibt aber offen, damit
      // man ihn gleich ausfüllen kann.
      state.antwort[name] = true;
      state.offen = name;
      FF.zeichnen();
    } else {
      beantworten(name);
    }
  }

  Object.assign(FF, { ketteZeichnen: zeichnen, beantworten, wahlSetzen, sektion, groessenname,
                      hin, fokusHalten });
})();
