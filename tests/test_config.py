"""
Configuration de l'entreprise.

Ces identifiants ne doivent jamais revenir dans le code : un depot public
qui porte le numero de TVA d'une societe reelle est une fuite, pas un detail.
"""
from arocr.config import identite_entreprise


def test_identite_chargee():
    identite = identite_entreprise()
    assert identite["tva"] and identite["siren"] and identite["domaines"]


def test_domaines_normalises_en_minuscules():
    assert all(d == d.lower() for d in identite_entreprise()["domaines"])


def test_fichier_absent_explicite():
    """L'erreur doit dire quoi faire, pas seulement que le fichier manque."""
    import pytest
    with pytest.raises(FileNotFoundError, match="config/entreprise.yaml"):
        identite_entreprise("/chemin/qui/n/existe/pas.yaml")
