"""Vier Ränge, in denen ein Festival zu seiner Koordinate kommt.

Die Reihenfolge ist Absicht und jede Stufe hat einen Grund: Die Postleitzahl
trifft den Zustellbereich, der Geo-Cache steht schon in den Daten, das
Ortsverzeichnis erspart eine fremde Anfrage — und die Koordinate der Quellseite
gilt nur, wenn sie überhaupt ins richtige Land zeigt. Umgekehrt setzt sie sich
durch, wo eine zweite Angabe für sie spricht. Alle Zahlen hier stammen aus dem
Bestand vom Dezember 2026.
"""

from festivalfinder.ausgabe.verorten import Verorter, laender_rahmen, platzhalter
from festivalfinder.kern.festival import Festival


def fest(**rest):
    return Festival(**{"name": "Testival", "land": "DE", **rest})


class TestRangfolge:
    def test_postleitzahl_hat_vorrang(self):
        verortung = {"plz": [["12345", 50.0, 8.0, "DE"]],
                     "orte": [["Musterstadt", 51.0, 9.0, "DE"]]}
        geo = {"Musterstadt|DE": {"lat": 52.0, "lon": 10.0}}
        v = Verorter([], geo, verortung, [], [])
        assert v(fest(stadt="Musterstadt", plz="12345")) == (50.0, 8.0, "DE")
        assert v.herkunft == {"plz": 1}

    def test_dann_der_geo_cache(self):
        verortung = {"plz": [], "orte": [["Musterstadt", 51.0, 9.0, "DE"]]}
        geo = {"Musterstadt|DE": {"lat": 52.0, "lon": 10.0}}
        v = Verorter([], geo, verortung, [], [])
        assert v(fest(stadt="Musterstadt"))[:2] == (52.0, 10.0)
        assert v.herkunft == {"cache": 1}

    def test_dann_das_ortsverzeichnis(self):
        verortung = {"plz": [], "orte": [["Musterstadt", 51.0, 9.0, "DE"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(stadt="Musterstadt"))[:2] == (51.0, 9.0)
        assert v.herkunft == {"ort": 1}

    def test_ortsverzeichnis_kennt_die_umschrift(self):
        """GeoNames schreibt „Zürich", die Quellen mal „Zurich"."""
        verortung = {"plz": [], "orte": [["Zürich", 47.4, 8.5, "CH"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(stadt="Zurich", land="CH"))[:2] == (47.4, 8.5)


class TestGeoCache:
    def test_ein_treffer_im_falschen_land_bleibt_liegen(self):
        """Der Cache war die einzige der vier Herkünfte ohne Landesprüfung.
        Nominatim hatte auf die Nachfrage ohne Landesangabe geantwortet, und
        Buenos Aires lag danach in Spanien, Jakarta in Berlin, Hongkong in
        Paris — 145 Orte, 179 Festivals."""
        verortung = {"plz": [], "orte": [["Buenos Aires", -34.6, -58.4, "AR"],
                                         ["Córdoba", -31.4, -64.2, "AR"]]}
        geo = {"Buenos Aires|AR": {"lat": 40.95, "lon": -5.70,  # Salamanca
                                   "display": "Buenos Aires, Salamanca, Spanien"}}
        v = Verorter([], geo, verortung, [], [])
        assert v.verworfen == 1
        # Statt des falschen Punktes zählt das Ortsverzeichnis
        assert v(fest(stadt="Buenos Aires", land="AR"))[:2] == (-34.6, -58.4)

    def test_ein_treffer_im_richtigen_land_gilt(self):
        verortung = {"plz": [], "orte": [["Buenos Aires", -34.6, -58.4, "AR"]]}
        geo = {"Buenos Aires|AR": {"lat": -34.61, "lon": -58.38}}
        v = Verorter([], geo, verortung, [], [])
        assert v.verworfen == 0
        assert v(fest(stadt="Buenos Aires", land="AR"))[:2] == (-34.61, -58.38)

    def test_ohne_erkennbares_land_in_der_adresse_bleibt_es_beim_erwarteten(self):
        """Nominatim schreibt deutsch, und ein paar Namen kennt die Liste
        nicht. Lieber einen falschen behalten als zehn richtige verwerfen."""
        geo = {"Suva|FJ": {"lat": -18.14, "lon": 178.44},
               "Moskau|RU": {"lat": 55.75, "lon": 37.62,
                             "display": "Moskau, Zentralrussland, Russland"}}
        v = Verorter([], geo, {"plz": [], "orte": []}, [], [])
        assert v.verworfen == 0
        assert v(fest(stadt="Suva", land="FJ"))[:2] == (-18.14, 178.44)

    def test_uebersee_bleibt(self):
        """Réunion liegt 9.000 km von Frankreich entfernt und ist Frankreich.
        Ein Landesrahmen aus Ortsnamen reicht nicht dorthin — die Adresse des
        Geokodierers schon: Sie endet auf „Frankreich"."""
        geo = {"Le Tampon|FR": {"lat": -21.28, "lon": 55.52,
                                "display": "Le Tampon, Réunion, Frankreich"}}
        verortung = {"plz": [], "orte": [["Paris", 48.9, 2.3, "FR"],
                                         ["Nizza", 43.7, 7.3, "FR"]]}
        v = Verorter([], geo, verortung, [], [])
        assert v.verworfen == 0
        assert v(fest(stadt="Le Tampon", land="FR"))[:2] == (-21.28, 55.52)

    def test_ein_gebiet_widerspricht_seinem_mutterstaat_nicht(self):
        """Chek Lap Kok liegt in Hongkong, und die Adresse endet auf „China"."""
        geo = {"Chek Lap Kok|HK": {"lat": 22.31, "lon": 113.92,
                                   "display": "Chek Lap Kok, Hongkong, China"},
               "Happy Bay|MF": {"lat": 18.07, "lon": -63.07,
                                "display": "Anse Heureuse, Saint Martin, Frankreich"}}
        v = Verorter([], geo, {"plz": [], "orte": []}, [], [])
        assert v.verworfen == 0
        assert v(fest(stadt="Chek Lap Kok", land="HK"))[:2] == (22.31, 113.92)


class TestLandIstBedingung:
    """93 Festivals standen im Dezember 2026 im falschen Land."""

    MELBOURNE = {"Melbourne|": {"lat": 52.8228825, "lon": -1.4283027,
                                "display": "Melbourne CP, Derbyshire, England, "
                                           "Vereinigtes Königreich"}}

    def test_eine_postleitzahl_aus_dem_ausland_zaehlt_nicht(self):
        """86732 ist Oettingen. Mit einem Zahlendreher gibt es sie nur noch in
        Mexiko, und dort stand das Camping Battleground Festival."""
        verortung = {"plz": [["86732", 48.9527, 10.6046, "DE"],
                             ["86723", 17.9725, -92.3128, "MX"]],
                     "orte": [["Oettingen", 48.9527, 10.6046, "DE"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(stadt="Oettingen", plz="86723")) == (48.9527, 10.6046, "DE")
        # Lieber kein Punkt als einer in Mexiko
        assert v(fest(stadt="Oettingen in Bayern", plz="86723")) == (None, None, "DE")

    def test_ein_gleichnamiger_ort_im_ausland_zaehlt_nicht(self):
        """Der alte Cache-Eintrag ohne Land kam vor dem Ortsverzeichnis dran,
        und Rolling Loud Melbourne lag in England."""
        verortung = {"plz": [], "orte": [["Melbourne", -37.814, 144.9633, "AU"]]}
        v = Verorter([], self.MELBOURNE, verortung, [], [])
        assert v(fest(stadt="Melbourne", land="AU")) == (-37.814, 144.9633, "AU")

    def test_fuer_das_land_seiner_adresse_gilt_er_weiter(self):
        v = Verorter([], self.MELBOURNE, {"plz": [], "orte": []}, [], [])
        assert v(fest(stadt="Melbourne", land="GB")) == (52.8228825, -1.4283027, "GB")
        assert v(fest(stadt="Melbourne", land="")) == (52.8228825, -1.4283027, "GB")

    def test_auch_wenn_ein_anderes_land_zuerst_im_cache_steht(self):
        geo = {"Brest|FR": {"lat": 48.39, "lon": -4.49, "display": "Brest, Frankreich"},
               "Brest|": {"lat": 52.09, "lon": 23.69, "display": "Brest, Belarus"}}
        v = Verorter([], geo, {"plz": [], "orte": []}, [], [])
        assert v(fest(stadt="Brest", land="BY"))[:2] == (52.09, 23.69)
        assert v(fest(stadt="Brest", land="LU"))[:2] == (None, None)


class TestZweiVonDrei:
    """Quellseite und Ortsname gegen den gewählten Punkt."""

    def test_die_postleitzahl_des_veranstalters_unterliegt(self):
        """Mallorca Live spielt in Calvià, das Büro sitzt auf Ibiza."""
        verortung = {"plz": [["07800", 38.9088, 1.4283, "ES"]],
                     "orte": [["Calvià", 39.5657, 2.5062, "ES"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(stadt="Calvià", plz="07800", land="ES",
                      lat=39.506655, lon=2.5149623)) == (39.506655, 2.5149623, "ES")
        assert (v.herkunft, v.berichtigt) == ({"quelle": 1}, 1)

    def test_auch_wenn_nur_der_geo_cache_den_ort_kennt(self):
        """Way Out West stand in Stockholm. Das Verzeichnis führt die Stadt als
        „Gothenburg"."""
        geo = {"Göteborg|SE": {"lat": 57.7072326, "lon": 11.9670171,
                               "display": "Göteborg, Provinz Västra Götaland, Schweden"}}
        v = Verorter([], geo, {"plz": [["10451", 59.3326, 18.0649, "SE"]], "orte": []},
                     [], [])
        assert v(fest(stadt="Göteborg", plz="10451", land="SE",
                      lat=57.68612, lon=11.9472))[:2] == (57.68612, 11.9472)

    def test_die_quellseite_allein_schlaegt_die_postleitzahl_nicht(self):
        """Bei der Festung Königstein zeigt sie in den Taunus, der Geo-Cache
        ebenso. Postleitzahl und Verzeichnis nennen Sachsen."""
        verortung = {"plz": [["01824", 50.9585, 14.0876, "DE"]],
                     "orte": [["Königstein", 50.9157, 14.0719, "DE"]]}
        geo = {"Königstein|DE": {"lat": 50.195133, "lon": 8.4628165,
                                 "display": "Königstein im Taunus, Hessen, Deutschland"}}
        v = Verorter([], geo, verortung, [], [])
        assert v(fest(stadt="Königstein", plz="01824", lat=50.195133,
                      lon=8.4628165))[:2] == (50.9585, 14.0876)
        assert v.berichtigt == 0

    def test_gegen_eine_postleitzahl_muss_sie_genau_treffen(self):
        """Dornstadt gibt es zweimal. Das Wudzdog Open Air ist in dem bei
        Auhausen, die Quellseite zeigt neben das bei Ulm."""
        verortung = {"plz": [["86736", 49.0079, 10.6224, "DE"]],
                     "orte": [["Dornstadt", 48.467, 9.9443, "DE"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(stadt="Dornstadt", plz="86736", lat=48.4322321674,
                      lon=9.79793653735))[:2] == (49.0079, 10.6224)

    def test_der_kleinere_von_zwei_gleichnamigen_orten(self):
        """Das Dublin Irish Festival ist in Ohio. Das Verzeichnis führt je Land
        nur den größten Ort eines Namens, hier den in Kalifornien, die Liste mit
        Bundesstaaten alle."""
        verortung = {"plz": [], "orte": [["Dublin", 37.7022, -121.9358, "US"],
                                         ["New York City", 40.7143, -74.006, "US"]]}
        v = Verorter([], {}, verortung, [], [],
                     [["Dublin", 37.7022, -121.9358, "US", "CA", 58],
                      ["Dublin", 40.0992, -83.1141, "US", "OH", 45]])
        assert v(fest(stadt="Dublin", land="US", lat=40.0995,
                      lon=-83.0773))[:2] == (40.0995, -83.0773)
        # Ohne Punkt der Quellseite bleibt es beim größten
        assert v(fest(stadt="Dublin", land="US"))[:2] == (37.7022, -121.9358)

    def test_ohne_zweiten_ort_dieses_namens_bleibt_der_gewaehlte(self):
        """Beim Viljandi Folk Music Festival liegt die Quellseite 56 Kilometer
        neben der Stadt. Welche Angabe stimmt, weiß hier niemand."""
        verortung = {"plz": [], "orte": [["Viljandi", 58.3632, 25.5916, "EE"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(stadt="Viljandi", land="EE", lat=58.3629,
                      lon=26.5593))[:2] == (58.3632, 25.5916)

    def test_die_spielstaette_schlaegt_den_blossen_ortsnamen(self):
        """Das Gorge Amphitheatre steht bei George in Washington. Das kleine
        George kennt kein Verzeichnis, nur eines in Iowa: Vier Festivals lagen
        1.900 Kilometer daneben."""
        gorge = dict(stadt="George", land="US", lat=47.0788, lon=-119.9967)
        verortung = {"plz": [["51237", 43.34, -96.0, "US"]],
                     "orte": [["George", 43.34, -96.0, "US"], ["Seattle", 47.6, -122.33, "US"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(**gorge, quellen={"festivalabroad": "x"}))[:2] == (47.0788, -119.9967)
        # Der Punkt von festivalsunited ist oft nur ein Ersatz, und eine
        # Postleitzahl sagt mehr als ein Name
        assert v(fest(**gorge, quellen={"festivalabroad": "x", "festivalsunited": "y"})
                 )[:2] == (43.34, -96.0)
        assert v(fest(**gorge, plz="51237", quellen={"festivalabroad": "x"}))[:2] == (43.34, -96.0)

    def test_auch_in_der_naehe_gilt_die_spielstaette(self):
        """Das Winnipeg Folk Festival spielt im Birds Hill Park, 31 Kilometer vor
        der Stadt. Bis Dezember 2026 galt bei 1.871 Festivals die Stadtmitte,
        obwohl die Quelle das Gelände kannte."""
        folk = dict(stadt="Winnipeg", land="CA", lat=50.0558, lon=-96.7909)
        verortung = {"plz": [["R3C", 49.89, -97.14, "CA"]],
                     "orte": [["Winnipeg", 49.8955, -97.1385, "CA"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(**folk, quellen={"festivalabroad": "x"}))[:2] == (50.0558, -96.7909)
        assert v.berichtigt == 0, "genauer, aber kein Widerspruch"
        for mehr in ({"quellen": {"festivalabroad": "x", "festivalsunited": "y"}},
                     {"quellen": {"wannafest": "x"}}):
            assert v(fest(**folk, **mehr))[:2] == (49.8955, -97.1385)
        assert v(fest(**folk, plz="R3C", quellen={"festivalabroad": "x"}))[:2] == (49.89, -97.14)

    def test_aber_nicht_mit_einem_zahlendreher(self):
        """Rockaway Beach in Bognor Regis: Die Breite stimmt, der Länge fehlt
        das Minus."""
        verortung = {"plz": [], "orte": [["Bognor Regis", 50.7820, -0.6798, "GB"],
                                         ["Dover", 51.12, 1.31, "GB"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(stadt="Bognor Regis", land="GB", lat=50.7833, lon=0.6732,
                      quellen={"festivalabroad": "x"}))[:2] == (50.7820, -0.6798)

    def test_der_vordere_teil_der_postleitzahl_zeugt_mit(self):
        """GeoNames kennt in Großbritannien nur „PO30". Das Isle of Wight
        Festival in Newport stand deshalb in Wales."""
        geo = {"Newport|GB": {"lat": 51.5882332, "lon": -2.9974967,
                              "display": "Newport, Wales, NP20 1GF, Vereinigtes Königreich"}}
        verortung = {"plz": [["PO30", 50.6916, -1.3132, "GB"]],
                     "orte": [["Newport", 51.5877, -2.9983, "GB"],
                              ["London", 51.5085, -0.1257, "GB"]]}
        v = Verorter([], geo, verortung, [], [])
        assert v(fest(stadt="Newport", plz="PO30 2DN", land="GB",
                      lat=50.70991, lon=-1.28682))[:2] == (50.70991, -1.28682)

    def test_wenige_kilometer_sind_kein_widerspruch(self):
        """Dann bleibt die Postleitzahl, denn sie ist die genauere Angabe."""
        verortung = {"plz": [["24116", 54.3376, 10.1156, "DE"]],
                     "orte": [["Kiel", 54.3213, 10.1349, "DE"]]}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(stadt="Kiel", plz="24116", lat=54.42,
                      lon=10.17))[:2] == (54.3376, 10.1156)


class TestAusserhalb:
    """Der Lauf nennt die Punkte, die nicht in ihrem Land liegen."""

    ORTE = [["Paris", 48.8534, 2.3488, "FR"], ["Saint-Denis", -20.8823, 55.4504, "RE"],
            ["Brisbane", -27.4679, 153.0281, "AU"]]

    def test_gemeldet_aber_nicht_verworfen(self):
        """Thargomindah liegt mitten im Outback, der nächste Ort des
        Verzeichnisses weit weg. Der Punkt stimmt trotzdem."""
        geo = {"Thargomindah|AU": {"lat": -27.9959679, "lon": 143.8203995}}
        v = Verorter([], geo, {"plz": [], "orte": self.ORTE}, [], [])
        assert v(fest(name="Music in the Mulga", stadt="Thargomindah",
                      land="AU"))[:2] == (-27.9959679, 143.8203995)
        assert v.ausserhalb == ["Music in the Mulga (Thargomindah, AU)"]

    def test_uebersee_gehoert_zum_mutterland(self):
        geo = {"Le Tampon|FR": {"lat": -21.28, "lon": 55.52}}
        v = Verorter([], geo, {"plz": [], "orte": self.ORTE}, [], [])
        v(fest(stadt="Le Tampon", land="FR"))
        assert v.ausserhalb == []


class TestQuellkoordinate:
    def test_nur_im_richtigen_land(self):
        verortung = {"plz": [], "orte": [["Lugano", 46.0, 8.95, "CH"],
                                         ["Zürich", 47.4, 8.5, "CH"]]}
        v = Verorter([], {}, verortung, [], [])
        # Punkt in Buenos Aires für ein Schweizer Festival: verworfen
        weit = fest(stadt="Unbekannt", land="CH", lat=-34.6, lon=-58.4)
        assert v(weit)[:2] == (None, None)
        # Punkt in der Schweiz: übernommen
        nah = fest(stadt="Unbekannt", land="CH", lat=46.5, lon=8.6)
        assert v(nah)[:2] == (46.5, 8.6)
        assert v.herkunft == {"quelle": 1}

    def test_ein_sammelpunkt_zaehlt_nicht(self):
        """Die Quelle setzt bei unbekanntem Ort gern den Landesmittelpunkt ein
        — 51.5/10.5 steht dreizehnmal da, quer durch Deutschland."""
        viele = [fest(stadt=ort, lat=51.5, lon=10.5) for ort in ("A", "B", "C")]
        v = Verorter(viele, {}, {"plz": [], "orte": []}, [], [])
        assert v(viele[0])[:2] == (None, None)


class TestPostleitzahlen:
    def test_eindeutige_postleitzahl_ergaenzt_das_land(self):
        verortung = {"plz": [["1010", 48.2, 16.3, "AT"]], "orte": []}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(plz="1010", land=""))[2] == "AT"

    def test_mehrdeutige_postleitzahl_ohne_land_zaehlt_nicht(self):
        verortung = {"plz": [["1010", 48.2, 16.3, "AT"], ["1010", 47.0, 8.0, "CH"]],
                     "orte": []}
        v = Verorter([], {}, verortung, [], [])
        assert v(fest(plz="1010", land=""))[:2] == (None, None)


class TestHilfen:
    def test_laender_rahmen(self):
        orte = [["A", 47.0, 6.0, "CH"], ["B", 48.0, 10.0, "CH"],
                ["C", 52.0, 13.0, "DE"]]
        assert laender_rahmen(orte)["CH"] == (47.0, 48.0, 6.0, 10.0)

    def test_platzhalter_erkennt_sammelpunkte(self):
        viele = [fest(stadt=ort, lat=51.5, lon=10.5) for ort in ("A", "B", "C")]
        viele.append(fest(stadt="München", lat=48.0, lon=11.0))
        assert platzhalter(viele) == {(51.5, 10.5)}

    def test_derselbe_ort_mehrfach_ist_kein_platzhalter(self):
        """Ein echter Veranstaltungsort taucht auch mehrfach auf — dann aber
        immer mit demselben Ortsnamen."""
        viele = [fest(stadt="Wacken", lat=54.0, lon=9.4) for _ in range(5)]
        assert platzhalter(viele) == set()
