/* Die Karte: Umrisse, Suchbereich, Pins — auf Canvas selbst gezeichnet.

   Kartenkacheln fremder Server sind in der veröffentlichten Fassung durch die
   Sicherheitsrichtlinie blockiert, und eine eigene Zeichnung verrät niemandem,
   wo jemand sucht. Die Umrisse liegen als Vektorringe in data.js.

   Nach außen gibt es vier Handgriffe:
     KARTE.start(einstellungen)  einmalig verdrahten
     KARTE.zeichnen()            neu zeichnen
     KARTE.setzePins(liste, n)   Treffer anzeigen ([{lat, lon, name, ort, termin, pct, dist,
                                 eintragId}]), n Treffer sind es mit denen ohne Koordinate
     KARTE.zentrieren()          Ausschnitt wieder am Wohnort ausrichten           */

window.KARTE = (() => {
  'use strict';

  const ZOOM_MAX = 60;

  //: Halbe Höhe der Erde in Kilometern (Pol zu Pol sind 20.036 km).
  //: Weiter herauszuzoomen ergibt kein Bild mehr, sondern nur noch Rand.
  const WELT_HALB_KM = 10018;
  const KM_JE_GRAD = 111.32;

  // Am Finger gibt es kein Mausrad; der Hinweis unter der Karte richtet sich
  // danach, womit die Seite gerade bedient wird.
  const tippgeraet = window.matchMedia('(pointer: coarse)').matches;

  const karte = {
    canvas: null, ctx: null, view: null, hover: -1,
    zoom: 1, center: null, drag: null, moved: false,
    //: ein Punkt je Ort: {lat, lon, pins: […], gelb}; hover zählt darin
    punkte: [], anzahl: 0, ohneOrt: 0,
  };

  //: das fertige Bild ohne den Zeiger — fährt die Maus über die Karte, wird
  //: nur dieses Bild neu aufgelegt statt Tausender Umrisse und Punkte
  const ebene = document.createElement('canvas');

  //: wird von start() gefüllt: Texte, Wohnort, Bereich, Umrisse, Klickziel
  let cfg = null;

  /* ---------------- Projektion ---------------- */

  // Umschließendes Rechteck je Polygonring, einmal berechnet und gemerkt
  const rahmen = new WeakMap();
  function ringRahmen(ring) {
    let r = rahmen.get(ring);
    if (r) return r;
    let lon0 = Infinity, lon1 = -Infinity, lat0 = Infinity, lat1 = -Infinity;
    for (const [lon, lat] of ring) {
      if (lon < lon0) lon0 = lon;
      if (lon > lon1) lon1 = lon;
      if (lat < lat0) lat0 = lat;
      if (lat > lat1) lat1 = lat;
    }
    r = { lon0, lon1, lat0, lat1, mitte: (lon0 + lon1) / 2 };
    rahmen.set(ring, r);
    return r;
  }

  /** Längenunterschied über die Datumsgrenze hinweg: immer der kurze Weg.

      Bei 180 Grad springt die Länge auf -180. Wer in Suva sitzt (178 Ost),
      hätte Honolulu (158 West) sonst 336 Grad entfernt statt 24 — der Pin
      läge weit außerhalb des Bildes, obwohl er in der Liste 5.090 km
      entfernt steht. */
  function lonAbstand(lon, mitteLon) {
    let d = lon - mitteLon;
    while (d > 180) d -= 360;
    while (d < -180) d += 360;
    return d;
  }

  const aufsRund = (lon) => {
    let l = lon;
    while (l > 180) l -= 360;
    while (l < -180) l += 360;
    return l;
  };

  /* Mittabstandstreue Zylinderprojektion, an der Bildmitte ausgerichtet.

     Wichtig: `x` rechnet die Länge ohne Umbruch um. Früher faltete sie jeden
     Punkt auf den kurzen Weg zur Bildmitte — bei einem Polygonring, der die
     Datumsgrenze überquert, sprangen dadurch zwei benachbarte Punkte von der
     einen Bildkante zur anderen, und quer über die Karte lief ein Strich.
     Verschoben wird jetzt der ganze Ring auf einmal, nicht der einzelne
     Punkt. */
  function sicht(mitteLat, mitteLon, spanneKm, w, h) {
    const kmProGradLon = KM_JE_GRAD * Math.cos(mitteLat * Math.PI / 180);
    const halbKmY = spanneKm, halbKmX = spanneKm * (w / h);
    const sx = (w / 2) / halbKmX, sy = (h / 2) / halbKmY;
    return {
      w, h,
      x: (lon) => w / 2 + (lon - mitteLon) * kmProGradLon * sx,
      y: (lat) => h / 2 - (lat - mitteLat) * KM_JE_GRAD * sy,
      lon: (px) => mitteLon + (px - w / 2) / (kmProGradLon * sx),
      lat: (py) => mitteLat - (py - h / 2) / (KM_JE_GRAD * sy),
      kmZuPxY: (km) => km * sy,
      //: Punkte auf dem kurzen Weg zur Bildmitte — für Pins und Wohnort
      xKurz: (lon) => w / 2 + lonAbstand(lon, mitteLon) * kmProGradLon * sx,
    };
  }

  /* Ohne Wohnort zeigt die Karte, wo die Daten liegen. Früher stand dort fest
     Mitteleuropa; seit die Sammlung weltweit ist, käme das einer Karte gleich,
     die neun Zehntel ihres Inhalts verschweigt. */
  const datenRahmen = () => (cfg.datenRahmen && cfg.datenRahmen()) || null;

  /** Sichtbare Höhe in Kilometern ohne Zoom: um den Wohnort der Bereich,
      sonst der ganze Datenbestand. */
  function grundspanne() {
    const wohnort = cfg.wohnort();
    if (wohnort && cfg.umkreisAktiv()) {
      const bis = cfg.umkreisBis();
      if (bis) return Math.max(30, bis * 1.35);
    }
    if (wohnort) return 2100;
    const box = datenRahmen();
    // 111 km je Breitengrad, ein Zehntel Rand
    return box ? Math.max(2100, (box[1] - box[0]) * KM_JE_GRAD * 1.1) : 2100;
  }

  /** Die tatsächlich gezeigte Höhe: nie mehr als die ganze Erde.

      Ohne diese Grenze reichte der kleinste Zoom bis 105.000 km halber Höhe —
      das Fünffache des Erddurchmessers. Zu sehen war dann eine
      briefmarkengroße Welt inmitten von Nichts, und weil die Projektion
      Breitengrade jenseits der Pole weiterrechnet, zogen die Umrisse
      Schlieren. */
  function spanne() {
    return Math.min(WELT_HALB_KM, grundspanne() / karte.zoom);
  }

  /** Weiter herauszoomen als bis zur ganzen Erde bringt nichts.

      Die Untergrenze haengt davon ab, wie gross der Ausschnitt ohne Zoom
      schon ist: Bei einem Bereich von 250 km ist mehr Weg zurueckzulegen als
      bei einer Weltansicht. */
  const zoomMin = () => Math.min(1, grundspanne() / WELT_HALB_KM);

  function mittelpunkt() {
    if (karte.center) return karte.center;
    const wohnort = cfg.wohnort();
    if (wohnort) return { lat: wohnort.lat, lon: wohnort.lon };
    const box = datenRahmen();
    return box ? { lat: (box[0] + box[1]) / 2, lon: (box[2] + box[3]) / 2 }
               : { lat: 52.5, lon: 12.0 };
  }

  /** Der Mittelpunkt, so weit verschoben, dass die Pole im Bild bleiben.

      Sonst schiebt ein Zug nach unten die Karte ins Leere und man sieht
      Umrisse, die es unterhalb des Südpols nicht gibt. */
  function mittelpunktImBild(spanneKm) {
    const m = mittelpunkt();
    const halbGrad = spanneKm / KM_JE_GRAD;
    const grenze = Math.max(0, 90 - halbGrad);
    return { lat: Math.max(-grenze, Math.min(grenze, m.lat)), lon: aufsRund(m.lon) };
  }

  /* ---------------- Zeichnen ---------------- */

  function zeichnen() {
    const cv = karte.canvas;
    if (!cv || !cv.clientWidth) return;
    const ctx = ebene.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    const w = cv.clientWidth;
    // Am Telefon ist das Bild schmal und hoch: Ein 16:7-Streifen wäre dort
    // 120 Pixel hoch und zeigte vom Bereich nichts Brauchbares.
    const h = Math.round(w * (w < 520 ? 0.95 : w < 760 ? 0.65 : 0.44));
    const breite = Math.round(w * dpr), hoehe = Math.round(h * dpr);
    if (ebene.width !== breite || ebene.height !== hoehe) {
      cv.width = ebene.width = breite;
      cv.height = ebene.height = hoehe;
      cv.style.height = h + 'px';
      stempel.clear();
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const sichtbar = spanne();
    const m = mittelpunktImBild(sichtbar);
    const v = sicht(m.lat, m.lon, sichtbar, w, h);
    karte.view = v;

    ctx.fillStyle = '#080b10';                 // Wasser
    ctx.fillRect(0, 0, w, h);

    umrisseZeichnen(ctx, v, m, w, h, sichtbar);
    bereichZeichnen(ctx, v);
    wohnortZeichnen(ctx, v);
    punkteZeichnen(ctx, v, dpr);
    massstab(ctx, v, h, sichtbar);
    zeigerZeichnen();
  }

  /** Legt das fertige Bild auf, darüber den Punkt unter dem Zeiger größer. */
  function zeigerZeichnen() {
    const { ctx, canvas } = karte;
    const dpr = window.devicePixelRatio || 1;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(ebene, 0, 0, canvas.width, canvas.height);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (karte.hover >= 0) abstempeln(ctx, karte.punkte[karte.hover], dpr, true);
    beschriftung();
  }

  /** Land und Küstenlinien.

      Jeder Ring wird als Ganzes verschoben, damit er zusammenhängend bleibt —
      und bei weiter Sicht mehrfach gezeichnet, weil die Erde sich wiederholt.
      Ringe außerhalb des Ausschnitts bleiben liegen: Die Weltkarte hat rund
      90.000 Punkte, beim Hineinzoomen liegt das meiste davon weit weg. */
  function umrisseZeichnen(ctx, v, m, w, h, sichtbar) {
    const fenster = {
      lon0: v.lon(-40), lon1: v.lon(w + 40),
      lat0: v.lat(h + 40), lat1: v.lat(-40),
    };

    // Nah dran die feinen Umrisse, sonst die grobe Weltkarte: In der
    // Weltansicht kostet jeder Punkt Zeichenzeit, in der Nahansicht fiele
    // jede Vereinfachung als Kante auf.
    const box = cfg.fineBox;
    const nah = sichtbar <= 1200;
    const imFeinen = box && fenster.lon0 >= box[0] && fenster.lon1 <= box[1]
                         && fenster.lat0 >= box[2] && fenster.lat1 <= box[3];
    const umrisse = (nah && imFeinen && cfg.weltFein && cfg.weltFein.length)
      ? cfg.weltFein : (cfg.welt || []);

    ctx.beginPath();
    for (const ring of umrisse) {
      const r = ringRahmen(ring);
      if (r.lat1 < fenster.lat0 || r.lat0 > fenster.lat1) continue;
      // Grundversatz: den Ring auf die Erdumrundung schieben, die der
      // Bildmitte am nächsten liegt.
      const basis = -360 * Math.round((r.mitte - m.lon) / 360);
      for (const zusatz of [-360, 0, 360]) {
        const versatz = basis + zusatz;
        if (r.lon1 + versatz < fenster.lon0 || r.lon0 + versatz > fenster.lon1) continue;
        let begonnen = false;
        for (const [lon, lat] of ring) {
          const px = v.x(lon + versatz), py = v.y(lat);
          if (!begonnen) { ctx.moveTo(px, py); begonnen = true; } else ctx.lineTo(px, py);
        }
        ctx.closePath();
      }
    }
    ctx.fillStyle = '#39424f';                 // Land, deutlich heller als Wasser
    ctx.fill('evenodd');
    ctx.strokeStyle = '#7d8899';               // Küstenlinie
    ctx.lineWidth = 0.9;
    ctx.stroke();
  }

  /** Der Suchbereich als Ring: von der inneren bis zur äußeren Grenze.

      Die Projektion ist in beiden Achsen maßstabsgleich, ein Bildschirmkreis
      entspricht also einer echten Luftlinie. */
  function bereichZeichnen(ctx, v) {
    const wohnort = cfg.wohnort();
    if (!wohnort || !cfg.umkreisAktiv()) return;
    const bis = cfg.umkreisBis();
    const hx = v.xKurz(wohnort.lon), hy = v.y(wohnort.lat);
    const aussen = bis === null || bis === undefined ? null : v.kmZuPxY(bis);
    // Ein Kreis, der zwanzigmal so gross ist wie das Bild, kostet nur Zeit.
    const zuGross = (r) => r > 20 * (v.w + v.h);

    if (aussen !== null && !zuGross(aussen)) {
      ctx.beginPath();
      ctx.ellipse(hx, hy, aussen, aussen, 0, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(226,35,26,.16)';
      ctx.fill();
    }

    ctx.strokeStyle = '#ff3b30';
    ctx.lineWidth = 2.2;
    ctx.setLineDash([6, 5]);
    for (const r of [aussen]) {
      if (!r || zuGross(r)) continue;
      ctx.beginPath();
      ctx.ellipse(hx, hy, r, r, 0, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.setLineDash([]);
  }

  function punkteZeichnen(ctx, v, dpr) {
    for (const p of karte.punkte) {
      p.px = v.xKurz(p.lon);
      p.py = v.y(p.lat);
      if (p.px > -12 && p.px < v.w + 12 && p.py > -12 && p.py < v.h + 12) {
        abstempeln(ctx, p, dpr, false);
      }
    }
  }

  /* Jede Sorte Punkt wird einmal gemalt und dann abgestempelt, auf ganze
     Bildpunkte: 3.000 Kreise einzeln zu ziehen dauert viermal so lange, und
     beim Verschieben fällt das für jedes Bild an. */
  const stempel = new Map();

  function abstempeln(ctx, punkt, dpr, gross) {
    const n = punkt.pins.length;
    const sorte = `${n}|${punkt.gelb}|${gross}`;
    if (!stempel.has(sorte)) stempel.set(sorte, stempelMalen(n, punkt.gelb, gross, dpr));
    const bild = stempel.get(sorte), breite = bild.width / dpr;
    ctx.drawImage(bild, Math.round((punkt.px - breite / 2) * dpr) / dpr,
                  Math.round((punkt.py - breite / 2) * dpr) / dpr, breite, breite);
  }

  /** Ein Punkt; liegen mehrere Festivals dort, größer und mit ihrer Zahl. */
  function stempelMalen(n, gelb, gross, dpr) {
    const radius = (n > 1 ? 7.5 : 4.5) + (gross ? 2.5 : 0);
    const bild = document.createElement('canvas');
    bild.width = bild.height = Math.ceil((radius + 1) * 2 * dpr);
    const ctx = bild.getContext('2d'), mitte = bild.width / 2;
    ctx.beginPath();
    ctx.arc(mitte, mitte, radius * dpr, 0, Math.PI * 2);
    ctx.fillStyle = gelb ? '#ffb703' : '#f2f0ec';
    ctx.fill();
    ctx.lineWidth = 1.6 * dpr;
    ctx.strokeStyle = '#0b0b0d';
    ctx.stroke();
    if (n > 1) {
      ctx.fillStyle = '#0b0b0d';
      ctx.font = `700 ${(n > 99 ? 7 : 9) * dpr}px system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(n, mitte, mitte + 0.5 * dpr);
    }
    return bild;
  }

  /** Wohnort als Kreuz, unter den Punkten: In der eigenen Stadt liegt oft
      einer genau darauf, und das Kreuz verdeckte dessen Zahl. Die Arme sind
      lang genug, um darunter hervorzusehen. */
  function wohnortZeichnen(ctx, v) {
    const wohnort = cfg.wohnort();
    if (!wohnort) return;
    const hx = v.xKurz(wohnort.lon), hy = v.y(wohnort.lat);
    ctx.strokeStyle = '#6ec36e';
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.moveTo(hx - 14, hy); ctx.lineTo(hx + 14, hy);
    ctx.moveTo(hx, hy - 14); ctx.lineTo(hx, hy + 14);
    ctx.stroke();
  }

  /** Maßstabsbalken, passend zum sichtbaren Ausschnitt. */
  function massstab(ctx, v, h, sichtbar) {
    const schritt = sichtbar >= 4000 ? 2000 : sichtbar >= 800 ? 500
                  : sichtbar >= 300 ? 100 : sichtbar >= 80 ? 25
                  : sichtbar >= 25 ? 10 : 2;
    ctx.strokeStyle = '#f2f0ec';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(14, h - 16); ctx.lineTo(14 + v.kmZuPxY(schritt), h - 16);
    ctx.stroke();
    ctx.fillStyle = '#f2f0ec';
    ctx.font = '11px system-ui, sans-serif';
    ctx.fillText(`${schritt} km`, 14, h - 22);
  }

  /** „bis 200 km" — die eingestellte Obergrenze. */
  function bereichText() {
    const bis = cfg.umkreisBis();
    return bis === null || bis === undefined ? ''
      : cfg.t('map.rangeTo', { bis: Number(bis).toLocaleString(cfg.sprache()) });
  }

  /** Text unter der Karte: was gerade zu sehen ist. */
  function beschriftung() {
    const cap = document.getElementById('map-caption');
    if (!cap) return;
    const t = cfg.t;
    const zahl = (n) => n.toLocaleString(cfg.sprache());
    if (karte.hover >= 0) {
      const { pins } = karte.punkte[karte.hover];
      const [pin] = pins;
      if (pins.length > 1) {
        cap.textContent = t('map.here', { ort: pin.ort, n: zahl(pins.length) });
        return;
      }
      const angaben = [];
      if (pin.pct !== null) angaben.push(`${pin.pct.toFixed(0)} % ${t('card.match')}`);
      if (pin.dist !== null) angaben.push(`${zahl(pin.dist)} km`);
      cap.textContent = [pin.name, angaben.join(', ')].filter(Boolean).join(' — ');
      return;
    }
    // Ohne Entfernungsfilter wäre „im Umkreis von 200 km" eine Behauptung,
    // die nicht stimmt — die Liste reicht dann weiter.
    const spanne = cfg.umkreisAktiv() ? bereichText() : '';
    const saetze = [spanne
      ? t('map.captionBereich', { spanne, ort: cfg.wohnort().label, n: zahl(karte.anzahl) })
      : t('map.captionOhneUmkreis', { n: zahl(karte.anzahl) })];
    if (karte.ohneOrt) saetze.push(t('map.noPlace', { n: zahl(karte.ohneOrt) }));
    if (karte.anzahl) saetze.push(t('map.click'));
    cap.textContent = saetze.join(' ') + (karte.zoom !== 1 || karte.center
      ? t('map.view', { zoom: karte.zoom.toFixed(karte.zoom < 1 ? 2 : 1) })
      : t(tippgeraet ? 'map.zoomHintTouch' : 'map.zoomHint'));
  }

  /* ---------------- Bedienung ---------------- */

  /** Nächster Punkt zu einer Stelle im Bild, oder -1. */
  function punktBei(mx, my, radius) {
    let treffer = -1, best = radius * radius;
    karte.punkte.forEach((p, i) => {
      const d = (p.px - mx) ** 2 + (p.py - my) ** 2;
      if (d < best) { best = d; treffer = i; }
    });
    return treffer;
  }

  /** Mehrere Festivals an einem Punkt stehen unter der Karte zur Wahl; ohne
      Punkt verschwindet die Liste. */
  function auswahlZeigen(punkt) {
    const kasten = document.getElementById('map-list');
    kasten.hidden = !punkt;
    kasten.replaceChildren();
    if (!punkt) return;
    const kopf = document.createElement('b');
    kopf.textContent = `${punkt.pins[0].ort} (${punkt.pins.length})`;
    const liste = document.createElement('ul');
    for (const pin of punkt.pins) {
      const li = document.createElement('li');
      const knopf = document.createElement('button');
      knopf.type = 'button';
      knopf.className = 'linkartig';
      knopf.textContent = pin.name;
      knopf.addEventListener('click', () => cfg.aufPinKlick(pin.eintragId));
      li.append(knopf, ` · ${pin.termin()}`);
      liste.append(li);
    }
    kasten.append(kopf, liste);
    kasten.scrollIntoView({ block: 'nearest' });     // am Telefon läge sie unter dem Bildrand
  }

  const begrenzt = (z) => Math.min(ZOOM_MAX, Math.max(zoomMin(), z));

  function zuruecksetzen() {
    karte.zoom = 1;
    karte.center = null;
    zeichnen();
  }

  /** Mittelpunkt setzen — die Länge bleibt dabei im üblichen Bereich. */
  function zentrumSetzen(lat, lon) {
    karte.center = { lat: Math.max(-89.9, Math.min(89.9, lat)), lon: aufsRund(lon) };
  }

  function verdrahten() {
    const cv = karte.canvas;

    // Ein Finger trifft gröber als eine Maus. Einem Fingertipp reicht der
    // Browser Mausereignisse nach; auch für sie gilt noch der Finger.
    let griff = 12;
    const griffMerken = (e) => { griff = e.pointerType === 'mouse' ? 12 : 26; };
    cv.addEventListener('pointerdown', griffMerken);
    cv.addEventListener('pointermove', griffMerken);

    // Zoom am Mauszeiger: der Punkt unter dem Cursor bleibt liegen
    cv.addEventListener('wheel', (e) => {
      e.preventDefault();
      const v = karte.view;
      if (!v) return;
      const r = cv.getBoundingClientRect();
      const mx = e.clientX - r.left, my = e.clientY - r.top;
      const lon0 = v.lon(mx), lat0 = v.lat(my);

      const naechster = begrenzt(karte.zoom * Math.exp(-e.deltaY * 0.0015));
      if (naechster === karte.zoom) return;
      karte.zoom = naechster;

      const sichtbar = spanne();
      const m = mittelpunktImBild(sichtbar);
      const v2 = sicht(m.lat, m.lon, sichtbar, cv.clientWidth, cv.clientHeight);
      zentrumSetzen(m.lat + (lat0 - v2.lat(my)), m.lon + (lon0 - v2.lon(mx)));
      zeichnen();
    }, { passive: false });

    cv.addEventListener('mousedown', (e) => {
      karte.drag = { x: e.clientX, y: e.clientY, center: mittelpunktImBild(spanne()) };
      karte.moved = false;
      cv.style.cursor = 'grabbing';
    });

    window.addEventListener('mouseup', () => {
      if (!karte.drag) return;
      karte.drag = null;
      cv.style.cursor = karte.hover >= 0 ? 'pointer' : 'default';
    });

    cv.addEventListener('dblclick', zuruecksetzen);

    cv.addEventListener('mousemove', (e) => {
      const r = cv.getBoundingClientRect();
      const mx = e.clientX - r.left, my = e.clientY - r.top;

      if (karte.drag && karte.view) {
        const v = karte.view;
        const dLon = v.lon(mx) - v.lon(mx - (e.clientX - karte.drag.x));
        const dLat = v.lat(my) - v.lat(my - (e.clientY - karte.drag.y));
        zentrumSetzen(karte.drag.center.lat - dLat, karte.drag.center.lon - dLon);
        if (Math.abs(e.clientX - karte.drag.x) + Math.abs(e.clientY - karte.drag.y) > 3) {
          karte.moved = true;
        }
        zeichnen();
        return;
      }

      const treffer = punktBei(mx, my, griff);
      if (treffer !== karte.hover) {
        karte.hover = treffer;
        cv.style.cursor = treffer >= 0 ? 'pointer' : 'default';
        zeigerZeichnen();
      }
    });

    cv.addEventListener('mouseleave', () => {
      if (karte.hover !== -1) { karte.hover = -1; zeigerZeichnen(); }
    });

    cv.addEventListener('click', (e) => {
      if (karte.moved) { karte.moved = false; return; }   // war ein Verschieben
      const r = cv.getBoundingClientRect();
      const punkt = karte.punkte[punktBei(e.clientX - r.left, e.clientY - r.top, griff)];
      auswahlZeigen(punkt && punkt.pins.length > 1 ? punkt : null);
      if (punkt && punkt.pins.length === 1) cfg.aufPinKlick(punkt.pins[0].eintragId);
    });

    const stufe = (faktor) => { karte.zoom = begrenzt(karte.zoom * faktor); zeichnen(); };
    document.getElementById('zoom-in').addEventListener('click', () => stufe(1.5));
    document.getElementById('zoom-out').addEventListener('click', () => stufe(1 / 1.5));
    document.getElementById('zoom-reset').addEventListener('click', zuruecksetzen);

    // Zwei Finger zoomen und verschieben. Bewusst nicht ein Finger: Die Karte
    // steht mitten im Seitenfluss, und wer mit dem Daumen weiterscrollen will,
    // bliebe sonst darauf hängen (style.css lässt ihn mit touch-action rollen).
    // Ein Fingertipp wählt weiterhin einen Pin.
    let fingerspanne = 0, mitte = null;
    const abstand = (t) => Math.hypot(t[0].clientX - t[1].clientX,
                                      t[0].clientY - t[1].clientY);
    const zentrum = (t) => ({ x: (t[0].clientX + t[1].clientX) / 2,
                              y: (t[0].clientY + t[1].clientY) / 2 });

    cv.addEventListener('touchstart', (e) => {
      if (e.touches.length !== 2) return;
      fingerspanne = abstand(e.touches);
      mitte = zentrum(e.touches);
    }, { passive: true });

    cv.addEventListener('touchmove', (e) => {
      if (e.touches.length !== 2 || !fingerspanne || !karte.view) return;
      e.preventDefault();
      const jetztAbstand = abstand(e.touches);
      karte.zoom = begrenzt(karte.zoom * (jetztAbstand / fingerspanne));
      fingerspanne = jetztAbstand;

      const jetzt = zentrum(e.touches);
      const v = karte.view, m = mittelpunktImBild(spanne());
      zentrumSetzen(m.lat + (v.lat(mitte.y) - v.lat(jetzt.y)),
                    m.lon + (v.lon(mitte.x) - v.lon(jetzt.x)));
      mitte = jetzt;
      zeichnen();
    }, { passive: false });

    cv.addEventListener('touchend', () => { fingerspanne = 0; mitte = null; });

    window.addEventListener('resize', zeichnen);
  }

  return {
    /** einstellungen: {t, sprache, wohnort, umkreisAktiv, umkreisBis,
        datenRahmen, welt, weltFein, fineBox, aufPinKlick} */
    start(einstellungen) {
      cfg = einstellungen;
      karte.canvas = document.getElementById('map');
      if (!karte.canvas) return;
      karte.ctx = karte.canvas.getContext('2d');
      verdrahten();
      zeichnen();
    },
    zeichnen,
    /** Festivals mit derselben Koordinate ergeben einen Punkt mit ihrer Zahl:
        In London lagen 45 Pins übereinander, und nur einer war zu treffen.
        Zuoberst liegen die gelben, dann die mit den meisten Festivals. */
    setzePins(liste, gesamt) {
      const orte = new Map();
      for (const pin of liste) {
        const ort = `${pin.lat},${pin.lon}`;
        if (!orte.has(ort)) orte.set(ort, { lat: pin.lat, lon: pin.lon, pins: [], gelb: false });
        const punkt = orte.get(ort);
        punkt.pins.push(pin);
        if (pin.pct >= 50) punkt.gelb = true;
      }
      karte.punkte = [...orte.values()]
        .sort((a, b) => a.gelb - b.gelb || a.pins.length - b.pins.length);
      karte.anzahl = liste.length;
      karte.ohneOrt = gesamt - liste.length;
      karte.hover = -1;
      auswahlZeigen(null);
    },
    zentrieren() {
      karte.center = null;
    },
  };
})();
