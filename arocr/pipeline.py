"""Le fil complet : un PDF entre, un résultat structuré et expliqué sort."""

import time
from dataclasses import dataclass
from pathlib import Path

from .client import charger_fiches, fiches_apprises, identifier_client, ouvrir_apprentissage
from .extract import extraire_texte
from .fiabilite import fiabilite
from .lecteur import lire_bc
from .matching import rapprocher
from .offres import ouvrir_offres


@dataclass
class Contexte:
    fiches: list
    offres: object          # connexion SQLite en lecture seule
    apprentissage: object   # connexion SQLite écrivable


def charger_contexte(dossier_donnees, dossier_etat="."):
    """Charge les fiches et ouvre les deux bases du programme."""
    donnees = Path(dossier_donnees).resolve()
    etat = Path(dossier_etat).resolve()

    fiches = charger_fiches(donnees / "fiches_clients.csv")
    offres = ouvrir_offres(donnees / "offres.db")

    try:
        etat.mkdir(parents=True, exist_ok=True)
        apprentissage = ouvrir_apprentissage(
            etat / "apprentissage.db"
        )
    except Exception:
        # Si la seconde ouverture échoue, fermer la première connexion.
        offres.close()
        raise

    return Contexte(
        fiches=fiches,
        offres=offres,
        apprentissage=apprentissage,
    )


def analyser(chemin, ctx):
    """Analyse un PDF et rassemble les résultats de chaque étape."""
    debut = time.perf_counter()
    chemin = Path(chemin)

    # 1. Lire le document.
    extraction = extraire_texte(str(chemin))
    texte = extraction.get("texte") or ""

    # 2. Extraire les informations du bon de commande.
    bc = lire_bc(texte)

    # 3. Identifier le client avec les fiches connues et apprises.
    apprises = fiches_apprises(ctx.apprentissage)
    client = identifier_client(texte, ctx.fiches, apprises)

    # 4. Rechercher l'offre correspondante.
    rapprochement = rapprocher(
        texte,
        bc.get("offre_citee"),
        client,
        ctx.offres,
    )

    # Préparer les offres pour le résultat de l'application.
    def preparer_offre(offre):
        if offre is None:
            return None

        offre = dict(offre)
        offre["num"] = offre.get("num_offre", offre.get("num"))
        return offre

    rapprochement = dict(rapprochement)
    rapprochement["offre"] = preparer_offre(
        rapprochement.get("offre")
    )

    candidats = []
    for candidat in rapprochement.get("candidats", []):
        candidat_prepare = dict(candidat)
        candidat_prepare["offre"] = preparer_offre(candidat["offre"])
        candidats.append(candidat_prepare)

    rapprochement["candidats"] = candidats

    # 5. Calculer la fiabilité avec les informations disponibles.
    evaluation = fiabilite(
        bc,
        extraction,
        client_inconnu=(client is None),
    )

    lignes = bc.get("lignes") or []
    somme_lignes = round(
        sum(ligne["montant"] for ligne in lignes),
        2,
    )

    # 6. Rassembler le résultat.
    return {
        "fichier": chemin.name,
        "mode": extraction.get("mode", "illisible"),
        "confiance_ocr": extraction.get("confiance", 0.0),
        "numero": bc.get("numero"),
        "date": bc.get("date"),
        "client": client["nom"] if client else None,
        "client_methode": client["methode"] if client else None,
        "offre_citee": bc.get("offre_citee"),
        "lignes": lignes,
        "total_ht": bc.get("total_ht"),
        "somme_lignes": somme_lignes,
        "rapprochement": rapprochement,
        "fiabilite": evaluation,
        "duree_s": round(time.perf_counter() - debut, 3),
        "texte": texte,
    }
