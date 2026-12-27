/* Die Verdrahtung: was welcher Handgriff auslöst.

   Alles Übrige steht in den Modulen davor. Diese Datei kennt nur die Felder
   der Seite und ruft an, wer zuständig ist. */

(() => {
  'use strict';
  if (FF.keineDaten) return;

  const { $, t, zahl, state } = FF;
  const heute = FF.heute();

  /** Eine Zeile unter einem Feld. Geschrieben wird nur, was sich ändert:
      Vorleseprogramme sagen jeden neuen Text an, auch wenn es derselbe ist. */
  function melden(el, klasse, text) {
    el.className = klasse;
    if (el.textContent !== text) el.textContent = text;
  }

  /* ---------------- Schritt 1: Ort ----------------
     Was unter dem Ortsfeld steht, wird als Schlüssel samt Werten gemerkt,
     nicht als Text: Ein Sprachwechsel setzt alle Texte der Seite zurück, und
     danach stand hier wieder die Bitte, einen Ort einzugeben — grün, obwohl
     längst einer gewählt war. */

  let ortMeldung = { klasse: 'hint', schluessel: 'home.statusStart' };

  /** „Bernau (DE), nahe Freiburg": Der Name allein sagt bei kleinen Orten nicht, wo. */
  const ortName = ({ label, nahe }) => (nahe ? t('home.near', { ort: label, stadt: nahe }) : label);

  function ortStatusZeigen() {
    const { klasse, schluessel, ort, code, andere, draussen } = ortMeldung;
    melden($('home-status'), klasse, t(schluessel, { ort: ort ? ortName(ort) : '', code }));
    $('ort-wahl').hidden = !andere;
    $('ort-weiter').hidden = !andere;
    if (andere) {
      $('ort-frage').textContent = t(andere.length ? 'home.choose' : 'home.unsure');
      $('ort-knoepfe').replaceChildren(...andere.map((o) => {
        const knopf = document.createElement('button');
        knopf.type = 'button';
        knopf.className = 'ghost';
        knopf.textContent = ortName(o);
        knopf.addEventListener('click', () => {
          $('home').value = o.label;
          ortNehmen(o);
        });
        return knopf;
      }));
    }
    $('ort-draussen').hidden = !draussen;
  }

  function ortStatus(klasse, schluessel, mehr) {
    ortMeldung = { klasse, schluessel, ...mehr };
    ortStatusZeigen();
  }

  /* Jede Suche hat eine Nummer. Eine neue Eingabe, „Ohne Wohnort weiter" und
     eine geöffnete gemerkte Suche ziehen die nächste, und was unter einer
     alten Nummer ankommt, zählt nicht mehr. Das Verzeichnis kleiner Orte ist
     groß und lädt unterwegs mehrere Sekunden: Wer inzwischen „Hamburg"
     suchte, rechnete danach ab dem ersten Ort. */
  let suchNr = 0;

  /** Keine Suche läuft mehr, keine Frage ist offen: Da steht, was gilt. */
  function ortRuht() {
    suchNr++;
    if (state.home) ortStatus('hint ok', 'home.statusActive', { ort: state.home });
    else ortStatus('hint', 'home.statusStart');
  }

  /** Die Eingabe suchen: mit `FF.wohnortSuchen` hier auf dem Gerät oder, wenn
      jemand das eigens anklickt, mit `FF.wohnortDraussen` bei OpenStreetMap. */
  async function ortSuchen(suchen) {
    const nr = ++suchNr;
    const eingabe = $('home').value.trim();
    if (!eingabe) {
      ortStatus('hint err', 'home.statusStart');
      return;
    }
    ortStatus('hint', 'home.statusSearching');
    const treffer = await suchen(eingabe);
    if (nr !== suchNr) return;

    if (treffer && treffer.label) {
      ortNehmen(treffer);
      return;
    }
    state.home = null;
    if (!treffer) ortStatus('hint err', 'home.osmNone');
    else if (treffer.ladefehler) ortStatus('hint err', 'home.loadError');
    else {
      ortStatus('hint err', treffer.notFound ? 'home.statusPlzUnknown' : 'home.statusNotFound',
                { code: treffer.notFound, draussen: treffer.draussen });
    }
    FF.zeichnen();
    if (ortMeldung.draussen) $('ort-osm').focus();
  }

  /** Ein Ort gilt ab jetzt. Ist er nicht sicher, bleibt der Schritt offen und
      zeigt, was noch gemeint sein kann. Früher stand das als Satz da und war
      im selben Moment zugeklappt. Der Fokus geht zur Frage, das schließt am
      Handy die Tastatur, die sonst darüber läge. */
  function ortNehmen({ lat, lon, land, label, nahe, offen, andere }) {
    state.home = { lat, lon, land, label };
    ortStatus('hint ok', 'home.statusActive', { ort: { label, nahe }, andere: offen ? andere : null });

    // Die Währung folgt dem Wohnort, solange niemand selbst gewählt hat.
    if (!state.preis.gewaehlt) {
      state.preis.waehrung = FF.waehrungFuerLand(land);
      $('preis-waehrung').value = state.preis.waehrung;
      preisHinweis();
    }
    KARTE.zentrieren();
    if (!offen) {
      FF.beantworten('ort');
      return;
    }
    FF.zeichnen();
    $('ort-frage').focus();
  }

  /* ---------------- Schritt 2: Zeitraum ----------------
     Beim Tippen meldet der Browser jede Zwischenstufe, nach der ersten Ziffer
     des Jahres also den 08.08.0002. Das ist noch keine Eingabe. Wer hier schon
     etwas ins Feld zurückschreibt, nimmt dem Tippenden das Datum weg: Aus „bis
     08.08.2027" wurde ein leeres Feld, und der Beginn stand auf dem Anfang des
     Bestands. Gerichtet wird deshalb erst, wenn jemand das Feld verlässt. */

  //: Was dabei gerichtet wurde: [Schlüssel, Tag]
  let zeitMeldung = [];

  /** Erklärt, was gerichtet wurde, und warnt vor Zeiträumen in der
      Vergangenheit. Ohne Beginn zählt alles, was der Bestand noch führt. */
  function datumsHinweis() {
    const z = state.zeit;
    const saetze = zeitMeldung.map(([schluessel, tag]) => t(schluessel, { datum: FF.datum(tag) }));
    if (!z.von || z.von < heute || (z.bis && z.bis < heute)) saetze.push(t('date.past'));
    melden($('date-hint'), zeitMeldung.length ? 'hint err' : saetze.length ? 'hint warn' : 'hint',
           saetze.join(' '));
  }

  /** Die Felder begrenzen einander, damit der Kalender keinen leeren Zeitraum
      anbietet. Eine gemerkte Suche kann vor dem Anfang des Bestands liegen:
      Dann bleibt der Anfang die Untergrenze, sonst böte er keinen Tag mehr an. */
  function zeitGrenzen() {
    const z = state.zeit;
    const hoechstens = z.bis && !(z.minDate && z.bis < z.minDate) ? z.bis : '9999-12-31';
    const mindestens = (z.von && !(z.minDate && z.von < z.minDate) ? z.von : z.minDate) || '';
    if ($('from').max !== hoechstens) $('from').max = hoechstens;
    if ($('to').min !== mindestens) $('to').min = mindestens;
  }

  function zeitZeigen() {
    zeitGrenzen();
    datumsHinweis();
    FF.zeichnen();
  }

  /** Halb ausgefüllt, oder das Jahr steht erst zum Teil da. */
  const unfertig = (el) => el.validity.badInput || (!!el.value && el.value < '1900');

  function zeitRichten(el, name) {
    const z = state.zeit;
    const vorher = z[name];
    let tag = el.value;
    zeitMeldung = [];
    // „08.08.27": Das Jahr 27 meint niemand
    if (/^00\d\d-/.test(tag)) tag = '20' + tag.slice(2);
    if (el.validity.badInput || (tag && tag < '1900')) {
      tag = vorher;
      zeitMeldung.push(['date.unfinished']);
    }
    if (tag && z.minDate && tag < z.minDate) {
      tag = z.minDate;
      zeitMeldung.push(['date.tooEarly', tag]);
    }
    if (tag && (name === 'von' ? z.bis && z.bis < tag : z.von > tag)) {
      z.von = z.bis = tag;
      zeitMeldung.push(['date.moved', tag]);
    }
    z[name] = tag;
    // Hat alles gestimmt, bleibt die Seite, wie sie ist: Neu gezeichnet, wäre
    // der Knopf weg, auf den jemand vom Feld aus gerade klickt.
    if (!zeitMeldung.length && tag === vorher) return;
    $('from').value = z.von;
    $('to').value = z.bis;
    zeitZeigen();
  }

  function datumsfeld(el, name) {
    let geaendert = false;
    el.addEventListener('change', () => {
      geaendert = true;
      if (unfertig(el)) return;
      state.zeit[name] = el.value;
      zeitMeldung = [];
      zeitZeigen();
    });
    el.addEventListener('blur', () => {
      // Wer nur kurz in ein anderes Fenster wechselt, tippt danach weiter
      if (document.activeElement === el) return;
      if (geaendert || el.validity.badInput) zeitRichten(el, name);
      geaendert = false;
    });
  }

  /* ---------------- Zahlenfelder ----------------
     Tausend schreibt man „1.000", „1 000" oder „1'000". Ein Feld vom Typ
     „number" las daraus 1 oder gar nichts, und „-5" hob die Grenze auf, ohne
     dass es jemand erfuhr. */

  /** Eine getippte Zahl; null, wenn nichts dasteht, NaN, wenn es keine Zahl ab
      0 ist. Genau drei Ziffern hinter einem Trennzeichen sind Tausender,
      sonst sind es Nachkommastellen: „1.000" ist tausend, „99,90" nicht. */
  function zahlLesen(roh, einheiten) {
    let s = roh.trim();
    if (!s) return null;
    for (const e of einheiten) {
      const klein = s.toLowerCase();
      if (klein.endsWith(e.toLowerCase())) s = s.slice(0, -e.length);
      else if (klein.startsWith(e.toLowerCase())) s = s.slice(e.length);
    }
    // „150,-". Leerzeichen und Apostroph trennen immer Tausender.
    s = s.trim().replace(/[.,][-–]+$/, '').replace(/[\s'’]+(?=\d|$)/g, '');
    const gruppen = s.match(/^([1-9]\d{0,2}([.,])\d{3}(?:\2\d{3})*)(?:(?!\2)[.,](\d*))?$/);
    if (gruppen) return Number(gruppen[1].replace(/[.,]/g, '') + '.' + (gruppen[3] || '0'));
    return /^\d*[.,]?\d*$/.test(s) && /\d/.test(s) ? Number(s.replace(',', '.')) : NaN;
  }

  /** Die Grenze aus einem Feld. Was sich nicht lesen lässt, ist keine, und das
      steht dann darunter. */
  function grenzeLesen(el, meldung, einheiten) {
    const wert = zahlLesen(el.value, einheiten);
    const lesbar = !Number.isNaN(wert);
    el.setAttribute('aria-invalid', String(!lesbar));
    melden(meldung, 'hint err', lesbar ? '' : t('s.notNumber', { beispiel: zahl(1500) }));
    return lesbar ? wert : null;
  }

  const kmLesen = () => grenzeLesen($('km-bis'), $('km-hint'), ['km']);
  const preisLesen = () => {
    const { waehrung } = state.preis;
    return grenzeLesen($('preis-bis'), $('preis-fehler'),
                       [waehrung, FF.WAEHRUNG_ZEICHEN[waehrung]].filter(Boolean));
  };

  /** Eine Grenze, wie man sie in ein Feld tippt: ohne Tausenderpunkt. */
  const alsEingabe = (n) => (n === null ? '' : n.toLocaleString(FF.sprache(),
    { useGrouping: false, maximumFractionDigits: 2 }));

  /* ---------------- Schritt 4: Preis ---------------- */

  /** Was die Grenzen in Euro bedeuten — bei fremder Währung nicht offensichtlich. */
  function preisHinweis() {
    const p = state.preis;
    melden($('preis-hint'), 'hint', p.waehrung === 'EUR' || p.bis === null ? ''
      : t('s4.inEuro', { bis: FF.nachEuro(p.bis).toLocaleString(FF.sprache(),
                                                                { maximumFractionDigits: 0 }) + ' €' }));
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
    ortRuht();
    // Die Datumsfelder zeigen, was jetzt gilt, auch wenn der Beginn auf heute
    // gerückt ist — und begrenzen einander wie nach einer Eingabe.
    feld($('from'), state.zeit.von);
    feld($('to'), state.zeit.bis);
    zeitMeldung = [];
    zeitGrenzen();
    haken($('date-unknown'), state.zeit.ohneTermin);
    haken($('show-cancelled'), state.zeit.abgesagte);
    feld($('km-bis'), alsEingabe(state.entfernung.bis));
    haken($('geo-unknown'), state.entfernung.ohneKoordinate);
    feld($('preis-bis'), alsEingabe(state.preis.bis));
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
    kmLesen();
    preisLesen();
    preisHinweis();
    datumsHinweis();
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
        eintrag.scrollIntoView({ block: 'center' });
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

  /* ---------------- Ein neuer Tag ----------------
     Als App auf dem Handy bleibt die Seite tagelang geladen, und „heute" steht
     seit dem Laden fest: Am Sonntag galt noch als kommend, was am Freitag zu
     Ende ging, und die Daten vom letzten Lauf fehlten. Kommt jemand an einem
     anderen Tag zurück, lädt die Seite deshalb neu. Die Antworten reisen im
     Verlaufseintrag dieses Tabs mit und werden nach dem Laden dort gelöscht;
     gespeichert wird nichts. */

  const textfelder = () => [$('home'), $('band-search'), $('merk-name')];

  function neuerTag() {
    if (document.visibilityState !== 'visible' || FF.heute() === heute) return;
    // In einem fremden Rahmen ist das Neuladen nicht unsere Sache. Und ohne
    // Netz und ohne Offline-Kopie käme danach nur eine leere Seite.
    if (window.top !== window) return;
    if (!navigator.onLine && !(navigator.serviceWorker && navigator.serviceWorker.controller)) return;
    // Wer gerade schreibt, wird nicht unterbrochen.
    if ($('fb-text').value.trim() || $('fb-kontakt').value.trim()) return;
    if (unfertig($('from')) || unfertig($('to'))) return;
    // Ohne Browserspeicher steht die Merkliste nur in dieser Seite.
    if (FF.merkliste.nurHier()) return;
    if (textfelder().some((el) => el === document.activeElement && el.value.trim())) return;

    history.replaceState({ uebergabe: {
      filter: FF.wunsch.einpacken(),
      von: state.zeit.von === heute ? null : state.zeit.von,
      antwort: state.antwort, offen: state.offen, karte: state.karte,
      sortierung: state.sortierung, gewaehlt: state.preis.gewaehlt,
      texte: textfelder().map((el) => el.value),
    } }, '');
    location.reload();
  }

  /** Nach dem Neuladen geht es dort weiter, wo man war. Nur „ab heute" meint
      jetzt den neuen Tag. Liefert, ob es etwas zu übernehmen gab. */
  function uebergabeAnnehmen() {
    const { uebergabe } = history.state || {};
    if (!uebergabe) return false;
    history.replaceState(null, '');
    try {
      const { filter, von, antwort, offen, karte, sortierung, gewaehlt, texte } = uebergabe;
      FF.wunsch.anwenden({ filter });
      if (von !== null) state.zeit.von = von;
      state.preis.gewaehlt = gewaehlt;
      Object.assign(state, { antwort, offen, sortierung });
      formularZeigen();
      textfelder().forEach((el, i) => { el.value = texte[i]; });
      FF.bandtrefferZeichnen();
      if (karte) karteUmschalten(true);
      return true;
    } catch (_) {
      return false;                 // von einer älteren Fassung der Seite: dann eben von vorn
    }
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
    $('locate').addEventListener('click', () => ortSuchen(FF.wohnortSuchen));
    $('home').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') ortSuchen(FF.wohnortSuchen);
    });
    $('home').addEventListener('input', ortRuht);
    $('home').addEventListener('focus', () => FF.wohnortVorbereiten());
    $('osm-suchen').addEventListener('click', () => ortSuchen(FF.wohnortDraussen));
    $('ort-skip').addEventListener('click', () => {
      suchNr++;
      state.home = null;
      $('home').value = '';
      ortStatus('hint', 's1.sumNone');
      FF.beantworten('ort');
    });

    // --- Schritt 2: Zeitraum
    datumsfeld($('from'), 'von');
    datumsfeld($('to'), 'bis');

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
    $('km-bis').addEventListener('input', () => {
      state.entfernung.bis = kmLesen();
      FF.zeichnen();
    });
    $('geo-unknown').addEventListener('change', (e) => {
      state.entfernung.ohneKoordinate = e.target.checked; FF.zeichnen();
    });

    // --- Schritt 4: Preis
    const preisSetzen = () => {
      state.preis.bis = preisLesen();
      preisHinweis();
      FF.zeichnen();
    };
    $('preis-bis').addEventListener('input', preisSetzen);
    $('preis-waehrung').addEventListener('change', (e) => {
      state.preis.waehrung = e.target.value;
      state.preis.gewaehlt = true;      // ab jetzt nicht mehr vom Ort überschreiben
      preisSetzen();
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
      kmLesen();
      preisLesen();
      preisHinweis();
      FF.bandtrefferZeichnen();
      FF.bandauswahlZeichnen();
      FF.genresZeichnen();
      karteUmschalten(state.karte);
      datenstandZeigen();
      datumsHinweis();
      FF.oberflaeche.meldungZeichnen();
      FF.zeichnen();
      FF.wunsch.zeichnen();
      FF.merkliste.zeichnen();
    });

    datenstandZeigen();
    datumsHinweis();
    FF.oberflaeche.hilfe();
    FF.oberflaeche.pwa();
    FF.oberflaeche.rueckmeldung(t, datenstand);
    FF.oberflaeche.rechtstexte(t);
    FF.bandtrefferZeichnen();
    FF.bandauswahlZeichnen();
    FF.genresZeichnen();
    // Vor der ersten Liste, damit die Sterne gleich stimmen
    FF.merkliste.start();
    const weiter = uebergabeAnnehmen();
    document.addEventListener('visibilitychange', neuerTag);
    FF.zeichnen();
    FF.wunsch.start(weiter);

    // Die Geodaten im Leerlauf vorladen: Bis jemand „Suchen" drückt oder die
    // Karte öffnet, sind sie meist da — und der erste Bildaufbau wartet nicht.
    // Steht die Frage nach dem Ort noch an, rechnet auch die Suche schon vor.
    (window.requestIdleCallback || ((f) => setTimeout(f, 300)))(
      () => (state.antwort.ort ? FF.geo() : FF.wohnortVorbereiten()));
  }

  document.addEventListener('DOMContentLoaded', init);
})();
