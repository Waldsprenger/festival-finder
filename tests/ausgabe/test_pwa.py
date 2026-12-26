"""Der Service Worker: die Hülle nur als Ganzes, die Festivaldaten mit Frist.

Was der Service Worker im Browser tut, lässt sich hier nicht ausführen. Geprüft
wird, woraus er gebaut wird: welche Dateien zur Hülle zählen und dass die
Prüfsumme jedem Byte folgt — davon hängt ab, ob nach einer Codeänderung alte
und neue Skripte gemischt laufen können.
"""

import re

from festivalfinder.ausgabe import pwa
from festivalfinder.ausgabe.seitenteile import vorrat
from festivalfinder.pfade import SITE

VORRAT = ["./", "./index.html", "./style.css", "./js/i18n.js", "./data.js",
          "./js/liste.js", "./impressum.html", "./geo.js?v=abc123"]


class TestHuelle:
    def test_festivaldaten_und_versioniertes_zaehlen_nicht_mit(self):
        assert pwa.huellendateien(VORRAT) == [
            "index.html", "style.css", "js/i18n.js", "js/liste.js", "impressum.html"]

    def test_die_echte_huelle_umfasst_alle_skripte(self):
        """Fehlte ein Skript, käme es nach einer Änderung nicht mit den anderen."""
        huelle = pwa.huellendateien(vorrat())
        assert "index.html" in huelle and "style.css" in huelle
        assert "js/liste.js" in huelle and "js/i18n.js" in huelle
        assert "data.js" not in huelle

    def test_jede_datei_des_vorrats_gibt_es(self):
        """Fehlt eine, installiert sich der Service Worker bei niemandem mehr.
        data.js und das Manifest schreibt erst der Bau."""
        gebaut = {"./", "./data.js", "./manifest.webmanifest"}
        assert not [d for d in vorrat() if d not in gebaut and not (SITE / d).is_file()]

    def test_die_kennung_folgt_jedem_byte(self, tmp_path):
        a, b = tmp_path / "a.js", tmp_path / "b.js"
        a.write_text("eins", encoding="utf-8")
        b.write_text("zwei", encoding="utf-8")
        vorher = pwa.kennung([a, b])
        assert pwa.kennung([a, b]) == vorher
        b.write_text("zwei;", encoding="utf-8")
        assert pwa.kennung([a, b]) != vorher

    def test_getauschter_inhalt_ist_eine_andere_huelle(self, tmp_path):
        a, b = tmp_path / "a.js", tmp_path / "b.js"
        a.write_text("x", encoding="utf-8")
        b.write_text("y", encoding="utf-8")
        vorher = pwa.kennung([a, b])
        a.write_text("y", encoding="utf-8")
        b.write_text("x", encoding="utf-8")
        assert pwa.kennung([a, b]) != vorher

    def test_eine_fehlende_datei_haelt_den_bau_nicht_auf(self, tmp_path):
        assert len(pwa.kennung([tmp_path / "fehlt.js"])) == 12


class TestServiceWorker:
    def text(self):
        return pwa.service_worker(VORRAT, ["./orte.js?v=1"], "0123456789ab")

    def test_alle_platzhalter_sind_ersetzt(self):
        assert "__" not in self.text()

    def test_der_speicher_traegt_die_kennung_der_huelle(self):
        """Ein neuer Name je Hülle: Der neue Service Worker füllt seinen eigenen
        Speicher, während der alte weiter aus dem bisherigen ausliefert."""
        assert "const CACHE = 'festival-finder-0123456789ab';" in self.text()

    def test_nur_die_festivaldaten_gehen_mit_frist_ans_netz(self):
        text = self.text()
        assert 'const DATEN = ["./data.js"];' in text
        assert "HUELLE.has(ort)" in text

    def test_ein_geteilter_link_landet_nicht_im_speicher(self):
        """Hinter der Raute trägt er die Suche samt Wohnort. Bis Weihnachten 2026
        blieb er nach dem Öffnen im Speicher liegen, und die Seite kam am Schutz
        der Hülle vorbei übers Netz."""
        text = self.text()
        assert "url.hash = '';" in text
        assert "if (anfrage.mode === 'navigate') url.search = '';" in text
        assert "speicher.match(ort)" in text and "speicher.put(ort," in text
        assert "speicher.put(anfrage" not in text

    def teil(self, beginn: str) -> str:
        """Ein Lauscher oder eine Funktion aus dem Text, ohne Kommentare."""
        rest = re.sub(r"(?m)^\s*//.*$", "", self.text()).split(beginn, 1)
        assert len(rest) == 2, f"„{beginn}“ kommt nicht mehr vor"
        return rest[1].split("\n}", 1)[0]

    def test_eine_lueckenhafte_huelle_uebernimmt_nicht(self):
        """Riss beim Erneuern ein Skript ab, übernahm der neue Service Worker
        trotzdem und löschte die vollständige alte Hülle: Die App startete ohne
        Netz nicht mehr. Fehlen dürfen nur die Dateien mit Stand im Namen."""
        laden = self.teil("async function huelleLaden() {")
        assert laden.count("catch") == 1
        assert re.search(r"catch \(grund\) \{\s*if \(!versioniert\(url\)\) throw grund;\s*\}", laden)
        assert "huelleLaden().then(() => self.skipWaiting())" in self.teil("addEventListener('install'")

    def test_beim_installieren_wird_nachgefragt(self):
        """Ohne Nachfrage landete eine minutenalte Fassung im neuen Speicher. Mit
        'reload' lud der erste Besuch alles zweimal, 7 statt 3,5 MB: Bei 304
        genügt, was der Browser eben geladen hat."""
        assert "c.add(new Request(url, { cache: 'no-cache' }))" in self.teil("async function huelleLaden() {")
        assert "cache: 'reload'" not in self.text()

    def test_fremde_speicher_bleiben_liegen(self):
        """Alle Projekte eines Kontos teilen sich auf GitHub Pages einen
        Rechnernamen und damit auch die Zwischenspeicher."""
        muster = re.search(r"const eigener = \(name\) => /(.+)/\.test\(name\);", self.text())
        eigen = re.compile(muster[1])
        for name in ("festival-finder", "festival-finder-v17", "festival-finder-0123456789ab"):
            assert eigen.search(name), name
        for name in ("anderes-projekt", "festival-finderei", "mein-festival-finder-1"):
            assert not eigen.search(name), name
        assert "if (eigener(name) && name !== CACHE) await caches.delete(name);" in \
            self.teil("addEventListener('activate'")

    def test_nur_seiten_bekommen_die_startseite_als_ersatz(self):
        """Ein fehlendes Skript kam ohne Netz als index.html an. Daran brach der
        Browser ab, und er behielt es, auch als das Netz wieder da war."""
        assert re.search(r"anfrage\.mode === 'navigate'\s*\? ausDemNetz\.catch\("
                         r"\(\) => speicher\.match\('\./index\.html'\)\) : ausDemNetz;",
                         self.teil("async function ausliefern("))
        assert self.text().count("match('./index.html')") == 1

    def test_die_festivaldaten_fragen_den_server_wirklich(self):
        """Ohne `no-cache` gab der Browser zehn Minuten lang die alte data.js
        zurück, ohne den Server zu fragen."""
        assert "fetch(anfrage, { cache: 'no-cache' })" in self.text()

    def test_der_abruf_darf_die_frist_ueberdauern(self):
        """waitUntil muss auf den Abruf warten, nicht nur auf die Antwort: Die
        kommt nach spätestens 2,5 Sekunden, der Abruf läuft weiter."""
        text = self.text()
        assert "nebenher(ausDemNetz" in text
        assert "e.waitUntil(antwort" not in text
