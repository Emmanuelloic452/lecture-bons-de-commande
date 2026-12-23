"""JOUR 5 : mesurer le pipeline avec des règles de comparaison explicites."""

import sys
import time
from pathlib import Path

from .pipeline import analyser


def evaluer(dossier_bc, verite, ctx, fichiers=None):
    """Retourne cinq taux, le nombre de BC et le temps moyen.

    Un champ absent de la référence est exclu du calcul.
    Un champ présent avec None est évalué.
    Une analyse impossible compte comme un échec.
    """
    dossier_bc = Path(dossier_bc)
    noms = list(verite) if fichiers is None else list(fichiers)

    # Refuser une sélection incohérente plutôt que l'ignorer.
    inconnus = [nom for nom in noms if nom not in verite]
    if inconnus:
        raise ValueError(
            "Documents absents de la référence : " + ", ".join(inconnus)
        )

    champs = {
        "numero": "numero",
        "total": "total_ht",
        "lignes": "montants",
        "client": "client_fiche",
        "niveau": "niveau",
    }

    bons = {critere: 0 for critere in champs}
    comptes = {critere: 0 for critere in champs}
    duree_totale = 0.0

    def meme_texte(lu, attendu):
        if lu is None or attendu is None:
            return lu is None and attendu is None

        return str(lu).strip() == str(attendu).strip()

    def meme_montant(lu, attendu):
        if lu is None or attendu is None:
            return lu is None and attendu is None

        try:
            return abs(float(lu) - float(attendu)) < 0.05
        except (TypeError, ValueError, OverflowError):
            return False

    def memes_lignes(lignes, attendus):
        if lignes is None or attendus is None:
            return lignes is None and attendus is None

        try:
            lus = sorted(float(ligne["montant"]) for ligne in lignes)
            attendus = sorted(float(montant) for montant in attendus)
        except (KeyError, TypeError, ValueError, OverflowError):
            return False

        return (
            len(lus) == len(attendus)
            and all(
                meme_montant(lu, attendu)
                for lu, attendu in zip(lus, attendus, strict=False)
            )
        )

    for nom in noms:
        reference = verite[nom]

        # Compter les critères avant l'analyse :
        # une panne ne retire pas le document de la mesure.
        for critere, champ in champs.items():
            if champ in reference:
                comptes[critere] += 1

        debut = time.perf_counter()
        resultat = {}
        echec = False

        try:
            chemin = dossier_bc / nom

            if not chemin.is_file():
                raise FileNotFoundError(
                    f"Document à évaluer introuvable : {nom}"
                )

            resultat = analyser(str(chemin), ctx)
            echec = bool(resultat.get("erreur"))

        except Exception as erreur:
            echec = True
            print(
                f"Analyse en échec : {nom} ({type(erreur).__name__})",
                file=sys.stderr,
            )

        finally:
            duree_totale += time.perf_counter() - debut

        if echec:
            continue

        client_lu = resultat.get("client")
        if isinstance(client_lu, dict):
            client_lu = client_lu.get("nom")

        rapprochement = resultat.get("rapprochement") or {}

        for critere, champ in champs.items():
            if champ not in reference:
                continue

            attendu = reference[champ]

            if critere == "numero":
                correct = meme_texte(
                    resultat.get("numero"), attendu
                )

            elif critere == "total":
                correct = meme_montant(
                    resultat.get("total_ht"), attendu
                )

            elif critere == "lignes":
                correct = memes_lignes(
                    resultat.get("lignes"), attendu
                )

            elif critere == "client":
                correct = meme_texte(client_lu, attendu)

            else:
                correct = rapprochement.get("niveau") == attendu

            if correct:
                bons[critere] += 1

    mesures = {
        critere: (
            bons[critere] / comptes[critere]
            if comptes[critere] else 0.0
        )
        for critere in champs
    }

    mesures["n_bc"] = len(noms)
    mesures["temps_moyen_s"] = (
        duree_totale / len(noms) if noms else 0.0
    )

    return mesures
