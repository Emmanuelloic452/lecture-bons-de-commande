"""
Chaine complete sur les documents de demonstration.

Ces documents sont fictifs et versionnes avec le depot : le test tourne donc
partout, sans jamais dependre d'une piece appartenant a un client.
"""
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
DOCS = RACINE / "exemples" / "bons_de_commande"

pytestmark = pytest.mark.skipif(
    not DOCS.exists() or not any(DOCS.glob("*.pdf")),
    reason="jeu de demonstration absent : lancer python scripts/generer_exemples.py",
)


@pytest.fixture(scope="module")
def contexte():
    from arocr.pipeline import charger_contexte
    return charger_contexte(RACINE / "exemples", RACINE / "etat")


def _analyser(nom, contexte):
    from arocr.pipeline import analyser
    return analyser(DOCS / nom, contexte)


def test_commande_francaise(contexte):
    r = _analyser("commande_lemoine_fr.pdf", contexte)
    assert r["numero"] == "CDE-2026-04417"
    assert r["date"] == "2026-06-18"
    assert r["client"] == "Lemoine Mecanique SAS"
    assert r["total_ht"] == 9120.0
    assert r["fiabilite"]["score"] == 100.0


def test_identification_par_tva(contexte):
    r = _analyser("order_vandermeer_en.pdf", contexte)
    assert r["client_methode"] == "tva"


def test_commande_italienne(contexte):
    r = _analyser("ordine_battaglia_it.pdf", contexte)
    assert r["numero"] == "ORD-2026-7741"
    assert r["total_ht"] == 16710.0


def test_ecart_de_total_detecte(contexte):
    """Le document allemand affiche 11 000 pour 10 885 de lignes."""
    r = _analyser("bestellung_schreiber_de.pdf", contexte)
    assert r["total_ht"] == 11000.0
    assert r["somme_lignes"] == 10885.0
    assert any("différente du total" in a for a in r["fiabilite"]["alertes"])


def test_client_inconnu_signale(contexte):
    r = _analyser("commande_client_inconnu_fr.pdf", contexte)
    assert r["client"] is None
    assert "Client inconnu." in r["fiabilite"]["alertes"]


def test_rapprochement_automatique_si_edition_citee(contexte):
    r = _analyser("commande_lemoine_fr.pdf", contexte)
    rapprochement = r["rapprochement"]
    assert rapprochement["niveau"] == "confirme"
    assert rapprochement["offre"]["num"] == 24118


def test_rapprochement_laisse_a_l_humain_sans_edition(contexte):
    """Sans edition citee, le programme propose mais ne tranche pas."""
    rapprochement = _analyser("order_vandermeer_en.pdf", contexte)["rapprochement"]
    assert rapprochement["niveau"] == "a_confirmer"
    assert rapprochement["offre"] is None
    assert rapprochement["candidats"]
