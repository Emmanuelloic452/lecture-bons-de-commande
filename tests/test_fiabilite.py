"""Score de fiabilite : ce qui fait baisser la confiance, et de combien."""
from arocr.fiabilite import fiabilite

NATIF = {"mode": "natif", "confiance": 1.0}


def _bc(**ecrase):
    base = {"numero": "CDE-1", "date": "2026-06-18", "total_ht": 100.0,
            "lignes": [{"montant": 60.0}, {"montant": 40.0}]}
    base.update(ecrase)
    return base


def test_document_parfait():
    assert fiabilite(_bc(), NATIF)["score"] == 100.0


def test_ecart_entre_somme_et_total():
    """Le cas le plus frequent en production : il doit etre dit explicitement."""
    resultat = fiabilite(_bc(total_ht=115.0), NATIF)
    assert resultat["score"] < 100
    assert any("différente du total" in a for a in resultat["alertes"])


def test_client_inconnu_penalise():
    assert fiabilite(_bc(), NATIF, client_inconnu=True)["score"] == 85.0


def test_numero_manquant_penalise_plus_que_la_date():
    sans_numero = fiabilite(_bc(numero=None), NATIF)["score"]
    sans_date = fiabilite(_bc(date=None), NATIF)["score"]
    assert sans_numero < sans_date


def test_ocr_degrade_selon_la_confiance():
    bon = fiabilite(_bc(), {"mode": "ocr", "confiance": 0.95})["score"]
    mauvais = fiabilite(_bc(), {"mode": "ocr", "confiance": 0.40})["score"]
    assert 100 > bon > mauvais


def test_score_borne_a_zero():
    vide = fiabilite({"numero": None, "date": None, "total_ht": None, "lignes": []},
                     {"mode": "illisible", "confiance": 0.0})
    assert vide["score"] >= 0.0
