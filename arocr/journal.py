"""JOUR 5 : journal d'analyse au format JSON lignes."""

import json
from datetime import datetime
from pathlib import Path


def ecrire(chemin, resultat):
    """Ajoute une entrée au journal sans effacer les précédentes."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)

    evaluation = resultat.get("fiabilite") or {}
    rapprochement = resultat.get("rapprochement") or {}

    entree = {
        "horodatage": datetime.now().astimezone().isoformat(
            timespec="seconds"
        ),
        "fichier": resultat.get("fichier"),
        "duree_s": resultat.get("duree_s"),
        "score": evaluation.get("score"),
        "niveau": rapprochement.get("niveau"),
        "erreur": resultat.get("erreur"),
    }

    ligne = json.dumps(entree, ensure_ascii=False)

    with chemin.open("a", encoding="utf-8") as fichier:
        fichier.write(ligne + "\n")


def lire(chemin, n=20):
    """Retourne les n dernières entrées, dans leur ordre d'écriture."""
    chemin = Path(chemin)

    if n <= 0 or not chemin.exists():
        return []

    entrees = []

    with chemin.open("r", encoding="utf-8") as fichier:
        for numero, ligne in enumerate(fichier, start=1):
            if not ligne.strip():
                continue

            try:
                entree = json.loads(ligne)
            except json.JSONDecodeError as erreur:
                raise ValueError(
                    f"Journal illisible à la ligne {numero}."
                ) from erreur

            entrees.append(entree)

    return entrees[-n:]
