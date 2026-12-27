"""Wann meinen zwei Einträge dasselbe Fest?

Jede dieser Fragen ist eine eigene Entscheidung mit einem eigenen
Gegenbeispiel. Sie stehen deshalb einzeln da und nicht als Bedingungen mitten
in den Stufen — dort wären sie nicht zu prüfen und nicht zu erklären.
"""

import difflib
import re
from urllib.parse import urlparse

from ..kern.orte import land_code
from ..kern.text import city_key, festival_key, fold

#: Eine vorangestellte Ausgabenummer: „37. Fränkische Musiktage", „30th Denton"
ORDNUNGSZAHL = re.compile(r"^\d+\s*(?:th|st|nd|rd)?\s+")

#: Ein Zusatz, der eine eigene Veranstaltung rund um das Fest benennt
BEIPROGRAMM = re.compile(r"\b(?:road to|warm ?up|pre ?party|after ?party|after ?show)\b")

#: Deutsche Umlaute schreiben die Quellen mal so, mal so. „Glücksgefühle"
#: wird zu „glucksgefuhle", „Gluecksgefuehle" zu „gluecksgefuehle" — zwei
#: Schlüssel für ein Fest. Zusammengezogen treffen sie sich wieder.
UMSCHRIFT = re.compile(r"ue|oe|ae|ss")

#: Ab diesem Anteil gemeinsamer Zeichen gelten zwei Namen als Schreibweisen
AEHNLICH = 0.82

#: Eine Ausgabe für sich, nicht das Fest selbst: „Let It Roll Winter",
#: „Terminal V Halloween", „Pori Jazz Kids", „Extra Innings Festival"
_SONDERAUSGABE = re.compile(r"\b(?:winter|halloween|x ?mas|christmas|weihnacht\w*|extra|"
                            r"silvester|easter|oster\w*|kids|kinder\w*)\b")

#: Füllwörter und die Nummer der Ausgabe: „63rd Musical Evenings at St Donatus"
#: und „Musical Evenings in St. Donatus", „Alkantara Fest XXII edition"
FUELLWORT = re.compile(r"the|an?|and|und|of|on|for|für|in|im|at|der|die|das|de|la|le|les|del|di|"
                       r"\d+(?:th|st|nd|rd)?|[ivx]{2,}|annual|edition|edizione|edicion")

#: Wörter, die sagen, was für ein Fest es ist, aber nicht welches
GATTUNG = re.compile(r"musi(?:c|ca|k|que)|arts?|jazz|blues|rock|metal|folk|country|live|"
                     r"conference|inter(?:nat|nac|naz)ional\w*")

#: Das Wort „Festival" in seinen Beugungen: „Slottsfjellfestivalen", „Sziget
#: Fesztivál", „Reading and Leeds Festivals"
_FESTIVAL_GEBEUGT = re.compile(r"fes(?:z)?tival\w*")

#: Hinter der Jahreszahl steht der Tag oder die Bühne: festivism führt „TRNSMT
#: Festival 2024, Day One: River Stage" und fünf weitere
_PROGRAMMTEIL = re.compile(r"(?<=\b(?:19|20)\d\d)\b.*")


def stamm(name: str) -> str:
    """Der Schlüssel eines Namens ohne Programmteil und ohne „Festival" in all
    seinen Beugungen."""
    schluessel = festival_key(_PROGRAMMTEIL.sub("", name))
    return " ".join(_FESTIVAL_GEBEUGT.sub(" ", schluessel).split()) or schluessel


def kernname(name: str, ort: str = "") -> str:
    """Der Namenskern: ohne das, was zwei Quellen verschieden handhaben.

    Weg fallen die Ausgabenummer („37."), der Ort im Namen („Fränkische
    Musiktage Alzenau"), das Land („Time Warp Germany") und der Unterschied
    zwischen „ü" und „ue". Übrig bleibt, was die Veranstaltung ausmacht.

    Der Ort wird mitgegeben, weil er nur dann wegfallen darf, wenn er auch der
    Ort des Festivals ist: „Rock am Ring" verlöre sonst seinen Ring.

    Nur ausgeschriebene Ländernamen fallen weg, keine Kürzel: `land_code("am")`
    ergibt AM für Armenien, und „Rock am Ring" wurde damit zu „Rock Ring".
    Und bleibt am Ende zu wenig übrig, gilt der volle Schlüssel — „Festival de
    Chile" darf nicht auf „de" zusammenschrumpfen.
    """
    schluessel = ORDNUNGSZAHL.sub("", festival_key(name))
    ortsworte = set(city_key(ort).split())
    behalten = [w for w in schluessel.split()
                if w not in ortsworte and not (len(w) > 2 and len(land_code(w)) == 2)]
    kern = "".join(behalten)
    if len(kern) < 4:
        kern = "".join(schluessel.split())
    return UMSCHRIFT.sub(lambda m: m.group()[0], kern)


def dieselbe_veranstaltung(a: str, b: str, ort: str = "") -> bool:
    """Zwei Namen, ein Fest — sofern Ort und Termin es schon bestätigt haben.

    Diese Frage stellt sich erst, wenn zwei Einträge am selben Ort zur selben
    Zeit stehen. Dann ist ein Unterschied in Ausgabenummer, Ortsnamen,
    Landesnamen oder Umlautschreibung kein Unterschied mehr.

    Nicht darunter fällt ein zusätzliches Wort mit eigener Bedeutung: „Gay
    Pride Festival" und „Hunkering Gay Pride Festival" stehen am selben Tag in
    Amsterdam und sind zwei Veranstaltungen.
    """
    if not zahlen_passen(a, b):
        return False
    ka, kb = kernname(a, ort), kernname(b, ort)
    return bool(ka) and ka == kb


def name_steckt_drin(a: str, b: str, ort: str = "") -> bool:
    """Steckt der eine Name vollständig im anderen?

    Für terminlose Einträge, die oft die Übersichtsseite eines Festes sind und
    dann einen Zusatz tragen: „BigCityBeats World Club Dome" gegen „World Club
    Dome", „Rock the Ocean's Tortuga Music Festival" gegen „Tortuga Music
    Festival".

    Mindestens eines der gemeinsamen Wörter muss das Fest benennen und nicht
    nur Ort oder Gattung: „Bratislava Music Festival" steckt auch in „World
    Music Festival Bratislava". Und hat der kürzere Name nur ein Wort, darf der
    Zusatz nichts Eigenes sagen: „Bumbershoot Music & Arts" ist „Bumbershoot",
    aber „Awakenings Upclose" ist eine eigene Reihe und nicht die
    Übersichtsseite von „Awakenings".
    """
    if not zahlen_passen(a, b):
        return False
    kurz, lang = sorted(({w for w in stamm(name).split() if not FUELLWORT.fullmatch(w)}
                         for name in (a, b)), key=len)
    ortsworte = set(city_key(ort).split())
    eigene = {w for w in lang if w not in ortsworte and not GATTUNG.fullmatch(w)}
    return kurz <= lang and bool(kurz & eigene) and (len(kurz) >= 2 or eigene <= kurz)


def sonderausgabe(a: str, b: str) -> bool:
    """Ist nur eines von beiden die Winter- oder Kinderausgabe?"""
    return (set(_SONDERAUSGABE.findall(stamm(a)))
            != set(_SONDERAUSGABE.findall(stamm(b))))


def kuendigt_an(a: str, b: str, ort: str = "") -> bool:
    """Meint ein Eintrag ohne Termin das Fest, das am selben Ort steht?

    Großzügiger als sonst, weil der Ort schon feststeht — aber kein Termin
    schützt mehr davor, zwei Feste einer Stadt zu verbinden. Der Name muss
    deshalb im anderen stecken oder bis auf Tippfehler gleich sein, und eine
    Winter- oder Kinderausgabe steht für sich.
    """
    if sonderausgabe(a, b):
        return False
    # Beim ersten Buchstaben vertippt sich kaum jemand: Tuska und Puska sind
    # zwei Festivals in Helsinki
    return (dieselbe_veranstaltung(a, b, ort) or name_steckt_drin(a, b, ort)
            or fold(a)[:1] == fold(b)[:1] and vertippt(a, b))


def ort_deckt_sich(a: str, b: str) -> bool:
    """Steckt der eine Ortsname im anderen?

    Die Quellen füllen das Ortsfeld unterschiedlich genau. Mal steht die
    Gemeinde vorn („Oberndorf am Neckar" gegen „Oberndorf"), mal hinten
    („Stemwede-Wehdem" gegen „Wehdem"), mal steht die Spielstätte davor
    („Kulturpark Deutzen" gegen „Deutzen"). Alle drei meinen denselben Ort.
    Ein bloßer Wortanfang genügt dagegen nicht — „Kiel" und „Kieler Bucht"
    sind nicht dasselbe.
    """
    if not (a and b):
        return False
    return (a == b or a.startswith(b + " ") or b.startswith(a + " ")
            or a.endswith(" " + b) or b.endswith(" " + a))


def name_deckt_sich(ka: str, kb: str) -> bool:
    """Strenger Namensvergleich für Termine, die nicht am selben Tag beginnen.

    Ein gemeinsames Wort genügt hier nicht: „METAStadt Open Air Wien" und
    „Afrika Tage Wien" teilen sich die Stadt im Namen und sind zwei
    Veranstaltungen. Verlangt wird, dass ein Name vollständig im anderen steckt
    („Neuborn" in „NOAF Neuborn") oder beide ohne Leerzeichen gleich sind
    („R.O.I. Rock On Isens" und „ROI Rock On Isens").

    Kein Treffer ist ein Name, der nur um ein Beiprogramm länger ist: Die
    „Road To Bay Fest"-Reihe endet am ersten Tag des „Bay Fest", überschneidet
    sich also, und ist trotzdem eine eigene Veranstaltung.
    """
    ta, tb = set(ka.split()), set(kb.split())
    if ta and tb and (ta <= tb or tb <= ta):
        return bool(BEIPROGRAMM.search(ka)) == bool(BEIPROGRAMM.search(kb))
    return ka.replace(" ", "") == kb.replace(" ", "")


def zahlen_passen(a: str, b: str) -> bool:
    """Nennen beide Namen Zahlen — und dann dieselben?

    Eine Ziffer ist selten Zierrat. „ИОНОСФЕРА №15" und „ИОНОСФЕРА №24" sind
    zwei Abende einer Reihe, „Total Music Meeting '91" und „'96" zwei
    Jahrgänge; als Zeichenketten sind sie zu 90 % gleich und fielen sonst
    zusammen. Nennt nur einer eine Zahl, sagt das nichts: „Wacken Open Air
    2026" und „Wacken Open Air" sind dasselbe.
    """
    za, zb = re.findall(r"\d+", a), re.findall(r"\d+", b)
    return not (za and zb) or za == zb


def schreibweise_gleich(a: str, b: str) -> bool:
    """Meinen zwei Namen dasselbe, nur anders geschrieben?

    „Sonne Mond Sterne" und „SonneMondSterne", „Kunst!Rasen" und „Kunstrasen
    Bonn", „Sziget" und „Szigit" — Leerzeichen, Satzzeichen und Tippfehler
    trennen sonst Einträge, die zusammengehören.
    """
    return vertippt(a, b) or (zahlen_passen(a, b) and _beginnt_gleich(a, b))


def _beginnt_gleich(a: str, b: str) -> bool:
    """Beginnt der eine Name mit dem anderen, bis zu einer Wortgrenze?

    „Kunstrasen Bonn" beginnt mit „Kunst!Rasen", das „Bayreuther
    Seebühnenfestival" nicht mit den Festspielen „Bayreuth Festival". Ein Rumpf
    von sechs Zeichen schützt kurze Namen wie „Wutz".
    """
    for x, y in ((stamm(a), stamm(b)), (fold(a), fold(b))):
        kurz, lang = sorted((x.split(), y.split()), key=lambda worte: len("".join(worte)))
        rumpf = "".join(kurz)
        if len(rumpf) >= 6 and any(rumpf == "".join(lang[:n])
                                   for n in range(1, len(lang) + 1)):
            return True
    return False


def vertippt(a: str, b: str) -> bool:
    """Derselbe Name bis auf Leerzeichen, Satzzeichen und Tippfehler?

    Verglichen werden die Stämme: Das Wort „Festival" macht sonst „Mira
    Festival" und „Ombra Festival" zu fast neun Zehnteln gleich. Von kurzen
    Namen bleibt dabei wenig übrig („soerd" und „sord"), für sie zählt der
    volle Name, aber strenger.

    Lange Namen sind auch dann zu vier Fünfteln gleich, wenn ein ganzes Wort
    anders lautet: „Cheltenham Music Festival" und „Cheltenham Science
    Festival". Deshalb müssen sich auch die Wörter ähneln, in denen sie sich
    unterscheiden.
    """
    if not zahlen_passen(a, b):
        return False
    wa, wb = stamm(a).split(), stamm(b).split()
    voll_a, voll_b = (fold(name).replace(" ", "") for name in (a, b))
    if voll_a == voll_b or set(wa) == set(wb):
        return True
    nur_a = "".join(w for w in wa if w not in wb)
    nur_b = "".join(w for w in wb if w not in wa)
    if max(len(nur_a), len(nur_b)) > 3 and _gleichheit(nur_a, nur_b) < 0.6:
        return False
    eng_a, eng_b = "".join(wa), "".join(wb)
    return (_gleichheit(voll_a, voll_b) >= 0.9
            or (min(len(eng_a), len(eng_b)) >= 6
                and _gleichheit(eng_a, eng_b) >= AEHNLICH))


def _gleichheit(x: str, y: str) -> float:
    """Anteil gemeinsamer Zeichen, in derselben Folge."""
    return difflib.SequenceMatcher(None, x, y).ratio()


#: „HOMEGROUND at De HangOut", „Outdoor Series @ Ruigoord"
_ZU_GAST = re.compile(r".*(?:\sat\s|@)", re.I)


def zu_gast(a: str, b: str) -> bool:
    """Findet das eine Fest nur im Haus des anderen statt?

    „HOMEGROUND × Killacutz at De HangOut" ist ein Abend im „De HangOut" —
    derselbe Tag, dieselbe Adresse, und trotzdem nicht dasselbe Fest.
    """
    return any((m := _ZU_GAST.match(x)) and festival_key(x[m.end():]) == festival_key(y)
               for x, y in ((a, b), (b, a)))


def namen_verwandt(a: str, b: str) -> bool:
    """Steckt ein Name im anderen — oder sind es zwei Schreibweisen desselben?

    Gesucht wird nach ganzen Wörtern: Als Zeichenkette steckt „Fest Karlsruhe"
    auch in „Unifest Karlsruhe", und das sind zwei Feste.
    """
    if zu_gast(a, b) or sonderausgabe(a, b):
        return False
    fa, fb = fold(a), fold(b)
    if len(fa) >= 5 and len(fb) >= 5 and (f" {fa} " in f" {fb} " or f" {fb} " in f" {fa} "):
        return True
    return schreibweise_gleich(a, b)


#: Rechner, auf denen viele Veranstalter zu Hause sind: soziale Netze, Ticket-
#: und Linksammelseiten. „facebook.com" teilen sich 242 Feste, darunter das
#: Sunrise Festival in Kolberg und das in Faro, zwei Tage nacheinander.
_SAMMELRECHNER = re.compile(r"""(?:^|\.)(?:
      (?:facebook|instagram|youtube|twitter|x|tiktok|vk)\.com | fb\.(?:com|me) | t\.me
    | linktr\.ee | beacons\.ai | bit\.ly | tinyurl\.com | goo\.gl
    | (?:sites|docs|forms|maps|drive)\.google\.com | wikipedia\.org
    | (?:eventbrite|ticketmaster|eventim|livenation|ticketcorner|songkick|bandsintown)\.[a-z.]+
    | eventim-light\.com | reservix\.de | tickettailor\.com | tickettoaster\.de
    | ticket(?:pay|ticker|-regional)\.de | okticket\.de | oeticket\.com | etix\.com
    | (?:we)?ticket\.io | vivenu\.com | tixforgigs\.com | metaltix\.com | ra\.co
    | dice\.fm | skiddle\.com | stagedates\.com | pretix\.eu | eventfrog\.(?:de|ch|net)
    | weeztix\.(?:com|shop) | eventix\.(?:io|shop) | paylogic\.com | appic\.shop
    | celebratix\.io | stager\.co | cm\.com | ditix\.shop | eventsquare\.store
    | hoemepage\.com | infield\.live | nowonlinetickets\.nl | rausgegangen\.de
)$""", re.X)


def adresse(url: str) -> str:
    """Der Rechnername einer Adresse, ohne www und Schrägstrich.

    „https://www.Kosmosfestival.fi/" und „http://kosmosfestival.fi" sind
    dieselbe Seite — und damit dasselbe Fest. Leer, wenn der Rechner niemandem
    allein gehört (`_SAMMELRECHNER`): Dort sagt sein Name nichts darüber, ob
    zwei Einträge dasselbe Fest meinen.
    """
    wirt = urlparse((url or "").strip().lower()).netloc
    wirt = wirt[4:] if wirt.startswith("www.") else wirt
    return "" if _SAMMELRECHNER.search(wirt) else wirt
