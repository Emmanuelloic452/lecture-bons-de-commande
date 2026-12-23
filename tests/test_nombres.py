"""
Lecture des nombres.

Un bon de commande europeen melange les conventions : virgule decimale en
France, apostrophe de milliers en Suisse, point decimal en Allemagne. Se
tromper d'un facteur mille sur un montant n'est pas une coquille.
"""
from arocr.nombres import date_iso, vers_float


def test_format_suisse():
    assert vers_float("1'641.00") == 1641.0


def test_format_francais():
    assert vers_float("1 688,40") == 1688.4


def test_format_anglais():
    assert vers_float("12,450.75") == 12450.75


def test_espace_insecable():
    """Un PDF produit souvent des espaces insecables entre les milliers."""
    assert vers_float("9\u00a0468,00") == 9468.0


def test_annee_sur_deux_chiffres():
    assert date_iso("Date : 21/09/26") == "2026-09-21"


def test_date_impossible_ignoree():
    """Le 31 fevrier n'existe pas : la date suivante doit l'emporter."""
    assert date_iso("31/02/2026 puis 01/03/2026") == "2026-03-01"
