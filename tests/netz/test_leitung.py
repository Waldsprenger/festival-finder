"""Der Abrufer an einer echten Leitung: ein kleiner Server auf diesem Rechner.

Die anderen Tests geben jede Antwort vor. Ob das Lesen in Stücken mit gepackten
und gestückelten Antworten zurechtkommt und ob die Verbindung offen bleibt,
zeigt nur ein Server, der wirklich antwortet.
"""

import gzip
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from festivalfinder.netz import Abrufer

TEXT = "<html>" + "Fête für alle " * 20_000 + "</html>"


class Antworten(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        self.server.verbindungen += 1

    def log_message(self, *_args):
        pass

    def _kopf(self, status, **felder):
        self.send_response(status)
        for name, wert in felder.items():
            self.send_header(name.replace("_", "-"), wert)
        self.end_headers()

    def do_GET(self):
        roh = TEXT.encode()
        if self.path.startswith("/gepackt"):
            roh = gzip.compress(roh)
            self._kopf(200, Content_Length=str(len(roh)), Content_Encoding="gzip")
            self.wfile.write(roh)
        elif self.path == "/stuecke":
            self._kopf(200, Transfer_Encoding="chunked", Content_Encoding="gzip")
            roh = gzip.compress(roh)
            for i in range(0, len(roh), 997):
                stueck = roh[i:i + 997]
                self.wfile.write(f"{len(stueck):x}\r\n".encode() + stueck + b"\r\n")
            self.wfile.write(b"0\r\n\r\n")
        elif self.path == "/umzug":
            self._kopf(301, Location="/gepackt", Content_Length="0")
        elif self.path == "/halb":
            self._kopf(200, Content_Length=str(len(roh)))
            self.wfile.write(roh[:1000])
            self.close_connection = True
        elif self.path == "/keks" and "da=1" not in self.headers.get("Cookie", ""):
            self._kopf(302, Location="/keks", Set_Cookie="da=1", Content_Length="0")
        elif self.path == "/keks":
            self._kopf(200, Content_Length=str(len(roh)))
            self.wfile.write(roh)
        elif self.path in ("/tropf", "/umzug-tropf"):
            if self.path == "/tropf":
                self._kopf(200, Content_Length="100000")
            else:
                self._kopf(302, Location="/gepackt", Content_Length="100000")
            for _ in range(200):
                try:
                    self.wfile.write(b"x")
                    self.wfile.flush()
                except OSError:
                    return
                time.sleep(0.05)
        else:
            self._kopf(404, Content_Length="0")


@pytest.fixture
def server():
    s = ThreadingHTTPServer(("127.0.0.1", 0), Antworten)
    s.daemon_threads, s.verbindungen = True, 0
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


@pytest.fixture
def holen(server, tmp_path, monkeypatch):
    monkeypatch.setattr("festivalfinder.netz.abrufer.ABSTAND", 0.0)
    warten = time.sleep
    monkeypatch.setattr("festivalfinder.netz.abrufer.time.sleep",
                        lambda s: warten(min(s, 0.01)))
    abrufer = Abrufer(robots=False, cache=tmp_path)
    adresse = f"http://127.0.0.1:{server.server_address[1]}"
    return abrufer, lambda pfad: abrufer.fetch(adresse + pfad)


@pytest.mark.parametrize("pfad", ["/gepackt", "/stuecke", "/umzug"])
def test_die_seite_kommt_ganz(holen, pfad):
    assert holen[1](pfad) == TEXT


def test_die_verbindung_bleibt_offen(holen, server):
    """Fünf Seiten, ein Verbindungsaufbau. Würde jede Antwort vorzeitig
    geschlossen, käme zu jeder Seite ein neuer dazu."""
    for i in range(5):
        assert holen[1](f"/gepackt?{i}") == TEXT
    assert server.verbindungen == 1


def test_reisst_die_leitung_ab_zaehlt_die_seite_nicht(holen):
    abrufer, fetch = holen
    assert fetch("/halb") is None
    assert len(abrufer.fehlgeschlagen) == 1 and not list(abrufer.cache.iterdir())


def test_wer_auf_sich_selbst_umleitet_ist_nicht_umgezogen(holen):
    """Eine Seite, die erst ihr Cookie setzt. Gälte sie als umgezogen auf eine
    Adresse der Übersicht, nämlich ihre eigene, fiele ihr Festival heraus."""
    abrufer, fetch = holen
    assert fetch("/keks") == TEXT
    assert abrufer.umgezogen == {}


def test_eine_troepfelnde_weiterleitung_haelt_nicht_auf(holen):
    """Ihr Inhalt wird nicht gelesen; er kam sonst ohne jede Grenze."""
    beginn = time.perf_counter()
    assert holen[1]("/umzug-tropf") == TEXT
    assert time.perf_counter() - beginn < 1


def test_wer_troepfelt_wird_abgebrochen(holen, monkeypatch):
    monkeypatch.setattr("festivalfinder.netz.abrufer.DAUER_MAX", 0.3)
    abrufer, fetch = holen
    beginn = time.perf_counter()
    assert fetch("/tropf") is None
    assert time.perf_counter() - beginn < 3
    assert "zu langsam" in abrufer.fehlgeschlagen[0]
