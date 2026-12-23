"""
Lecture de la configuration.

Le programme doit savoir quelle entreprise il sert, pour ne pas prendre les
identifiants de son propre en-tete pour ceux d'un client. Cette information
est un parametre de deploiement, pas une constante du code.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[1]
DEFAUT = RACINE / "config" / "entreprise.yaml"


@lru_cache(maxsize=4)
def charger(chemin: str | None = None) -> dict:
    """AROCR_CONFIG permet de pointer un fichier garde hors du depot."""
    chemin = Path(chemin or os.environ.get("AROCR_CONFIG") or DEFAUT)
    if not chemin.is_file():
        raise FileNotFoundError(
            f"Configuration introuvable : {chemin}. "
            "Copier config/entreprise.yaml et adapter les valeurs."
        )
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def identite_entreprise(chemin: str | None = None) -> dict[str, set[str]]:
    """Identifiants a ne jamais confondre avec ceux d'un client."""
    bloc = charger(chemin).get("entreprise", {})
    return {
        "nom": bloc.get("nom", ""),
        "tva": {v.upper().replace(" ", "") for v in bloc.get("tva", [])},
        "siren": {str(v).strip() for v in bloc.get("siren", [])},
        "domaines": {d.lower().strip() for d in bloc.get("domaines", [])},
    }
