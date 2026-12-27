"""Gemeinsame Grundlage der Tests.

Das Paket liegt im Projektverzeichnis; `pytest` findet es über die
Einstellung in pyproject.toml. Hier stehen nur die Hilfen, die mehrere
Testdateien brauchen — allen voran ein Abrufer, der nichts abruft.
"""

import gzip
import re
from pathlib import Path

import pytest

from festivalfinder.netz import Abrufer
from festivalfinder.pfade import DATA

SEITEN = Path(__file__).parent / "seiten"


#: Ein Ordner, den es nicht gibt
KEIN_SPEICHER = Path(__file__).parent / "kein-speicher"


@pytest.fixture(scope="session", autouse=True)
def gedaechtnis_bleibt_unberuehrt():
    """Kein Test schreibt in `data/`. Am eigenen Rechner liegt dort der echte
    Bestand, und auf GitHub laufen die Tests vor dem Sammeln: Ein Maßstab aus
    zwei erfundenen Festivals gälte dort nach einem Neuanfang als letzter Lauf."""
    def stand():
        return {p.relative_to(DATA): p.stat().st_mtime_ns for p in DATA.rglob("*") if p.is_file()}
    vorher = stand()
    yield
    assert stand() == vorher, "Ein Test hat in data/ geschrieben"


class StillerAbrufer(Abrufer):
    """Holt nichts aus dem Netz. Was er liefern soll, bekommt er vorgelegt.

    Der Vorgänger war ein Modul voller Variablen, und jeder Test musste sie von
    Hand leeren. Jetzt bekommt jeder Test einen eigenen Abrufer — was er tut,
    steht im Test und nirgends sonst.
    """

    def __init__(self, seiten: dict[str, str] | None = None, **kw):
        # Ohne robots.txt: Er fragt niemanden, also auch nicht danach. Und ohne
        # Zwischenspeicher: Der voreingestellte ist der echte des Projekts, und
        # dort soll kein Test aufräumen.
        super().__init__(**{"robots": False, "cache": KEIN_SPEICHER, **kw})
        self.seiten = seiten or {}
        self.gefragt: list[str] = []

    def fetch(self, url, retries=3, pruefen=None):
        """Wie der echte: Eine Seite, die `pruefen` nicht besteht, kam nicht an."""
        self.gefragt.append(url)
        html = self.seiten.get(url)
        return html if html is None or pruefen is None or pruefen(html) else None

    def endziel(self, link, eigene_domain):
        return ""


@pytest.fixture
def netz():
    """Ein Abrufer ohne Netz und ohne Gedächtnis aus anderen Tests."""
    return StillerAbrufer()


def seite(datei: str) -> str:
    """Eine eingefrorene Seite auspacken."""
    return gzip.decompress((SEITEN / datei).read_bytes()).decode("utf-8", "replace")


#: Was statt einer Seite ankommen kann. Das meiste fängt schon der Abrufer ab;
#: kommt es doch bis zum Leser, darf daraus kein Festival werden.
KAPUTT = {
    "leer": lambda html: "",
    "abgeschnitten": lambda html: html[:len(html) // 20],
    "ohne Auszeichnung": lambda html: re.sub(r"<[^>]*>", " ", html),
    "bloßer Satz": lambda html: "<html><body><p>Wir sind gleich zurück.</p></body></html>",
}
