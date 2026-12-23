"""Extraction des informations d'un bon de commande."""
from arocr.lecteur import lire_lignes, trouver_offre_citee, trouver_total_ht
from arocr.offres import norm_client


def test_normalisation_conserve_les_mots_distinctifs():
    """Retirer la forme juridique sans perdre ce qui identifie le client."""
    assert norm_client("Exemple France Group SAS") == "EXEMPLE FRANCE GROUP"


def test_ligne_prix_pour_cent_pieces():
    """500 pieces a 12,50 les 100 donnent 62,50, pas 6250."""
    texte = "Article ABC   500 PCS   12,50 EUR pour 100 pièces   62,50 EUR"
    ligne = lire_lignes(texte)[0]
    assert (ligne["qte"], ligne["pu"], ligne["base"], ligne["montant"]) == (500.0, 12.5, 100, 62.5)


def test_total_allemand():
    """Le parc client est europeen : les etiquettes ne sont pas qu'en francais."""
    assert trouver_total_ht("Gesamtbetrag netto : 11 000.00 EUR") == 11000.0


def test_total_italien():
    assert trouver_total_ht("Totale netto : 16 710,00 EUR") == 16710.0


def test_total_ttc_ignore():
    """Un total TTC ne doit jamais etre pris pour un total HT."""
    assert trouver_total_ht("Total TTC : 13 200,00 EUR") is None


def test_offre_citee_avec_edition():
    assert trouver_offre_citee("Offre n° 24118 edition 2") == {"num": 24118, "ed": 2}


def test_offre_citee_en_allemand():
    assert trouver_offre_citee("Angebot : 24357")["num"] == 24357


def test_aucune_offre_citee():
    assert trouver_offre_citee("Commande sans reference d'offre") is None
