"""Rapprocher un BC d'une offre avec une décision expliquée."""

import re

from .offres import (
    norm_client,
    offre_par_numero,
    offres_du_client,
    sans_accents,
)


def rapprocher(texte, offre_citee, client, db):
    """Retourne niveau, offre, candidats et raisons."""

    def resultat(niveau, offre=None, candidats=None, raisons=None):
        return {
            "niveau": niveau,
            "offre": offre,
            "candidats": candidats or [],
            "raisons": raisons or [],
        }

    def proposer(offres):
        return [{"offre": dict(offre)} for offre in offres]

    if isinstance(client, dict):
        client_norm = client.get("client_norm") or norm_client(
            client.get("nom") or ""
        )
    elif isinstance(client, str):
        client_norm = norm_client(client)
    else:
        client_norm = ""

    # 1. Le document cite une offre.
    if offre_citee and offre_citee.get("num") is not None:
        numero = offre_citee["num"]
        edition = offre_citee.get("ed")

        editions = [
            dict(offre)
            for offre in offre_par_numero(db, numero)
        ]

        if not editions:
            return resultat(
                "a_confirmer",
                raisons=["Le numéro d'offre cité est absent de la base."],
            )

        if edition is None:
            return resultat(
                "a_confirmer",
                candidats=proposer(editions),
                raisons=[
                    "L'offre est citée sans édition.",
                    "Une confirmation humaine est nécessaire.",
                ],
            )

        exactes = [
            offre for offre in editions
            if str(offre.get("ed")) == str(edition)
        ]

        if not exactes:
            return resultat(
                "a_confirmer",
                candidats=proposer(editions),
                raisons=[
                    "L'édition citée est absente de la base.",
                    "Les autres éditions sont proposées sans sélection.",
                ],
            )

        if not client_norm:
            return resultat(
                "a_confirmer",
                candidats=proposer(exactes),
                raisons=[
                    "Numéro et édition cités retrouvés.",
                    "Client inconnu : la cohérence du client reste à vérifier.",
                ],
            )

        coherentes = []
        for offre in exactes:
            nom_offre = offre.get("client_norm") or norm_client(
                offre.get("client") or ""
            )

            # Comparaison exacte des noms normalisés.
            if nom_offre and nom_offre == client_norm:
                coherentes.append(offre)

        if len(coherentes) == 1:
            offre = coherentes[0]
            return resultat(
                "confirme",
                offre=offre,
                candidats=proposer([offre]),
                raisons=[
                    "Numéro et édition cités retrouvés.",
                    "Le client du BC correspond au client de l'offre.",
                ],
            )

        if not coherentes:
            raison = "Le client identifié diffère du client de l'offre citée."
        else:
            raison = "Plusieurs offres correspondent à la citation et au client."

        return resultat(
            "a_confirmer",
            candidats=proposer(coherentes or exactes),
            raisons=[raison],
        )

    # 2. Sans citation, il faut connaître le client.
    if not client_norm:
        return resultat(
            "a_confirmer",
            raisons=["Client inconnu : impossible de limiter la recherche."],
        )

    offres = [
        dict(offre)
        for offre in offres_du_client(db, client_norm)
    ]

    if not offres:
        return resultat(
            "aucune",
            raisons=["Aucune offre enregistrée pour ce client."],
        )

    def normaliser_reference(valeur):
        return sans_accents(str(valeur or "")).upper()

    texte_normalise = normaliser_reference(texte)

    def references_du_champ(valeur):
        """Retient des identifiants, pas des mots comme PAR ou NON."""
        valeur = normaliser_reference(valeur)

        if re.search(r"\b(?:SIMULATION|NON\s+ENVOYEE?)\b", valeur):
            return set()

        morceaux = re.findall(
            r"(?<!\w)[A-Z0-9]+(?:[-_./][A-Z0-9]+)*(?!\w)",
            valeur,
        )

        references = set()
        for morceau in morceaux:
            if len(morceau) < 4:
                continue
            if not any(c.isdigit() for c in morceau):
                continue

            # Les nombres courts isolés sont peu distinctifs.
            if morceau.isdigit() and len(morceau) < 5:
                continue

            references.add(morceau)

        return references

    def presente(reference):
        return re.search(
            r"(?<!\w)" + re.escape(reference) + r"(?!\w)",
            texte_normalise,
        ) is not None

    candidats = []

    for offre in offres:
        preuves = {}

        # Colonnes réellement présentes dans offres.db.
        for champ, points in (("refs", 3), ("rfq_client", 3)):
            for reference in sorted(references_du_champ(offre.get(champ))):
                if presente(reference):
                    # Une même référence ne compte qu'une fois.
                    preuves[reference] = max(
                        preuves.get(reference, 0),
                        points,
                    )

        if not preuves:
            continue

        score = sum(preuves.values())
        raisons = [
            f"Référence retrouvée : {reference} (+{points})."
            for reference, points in sorted(preuves.items())
        ]

        candidats.append({
            "offre": offre,
            "score": score,
            "raisons": raisons,
        })

    candidats.sort(key=lambda candidat: candidat["score"], reverse=True)

    if not candidats:
        return resultat(
            "aucune",
            raisons=[
                "Aucune référence suffisamment distinctive retrouvée "
                "parmi les offres du client."
            ],
        )

    meilleur = candidats[0]
    score_suivant = candidats[1]["score"] if len(candidats) > 1 else 0
    marge = meilleur["score"] - score_suivant

    if meilleur["score"] >= 3 and marge >= 3:
        return resultat(
            "probable",
            offre=meilleur["offre"],
            candidats=candidats,
            raisons=meilleur["raisons"] + [
                "Un candidat se distingue par les références.",
                "Offre non citée explicitement : rapprochement probable.",
            ],
        )

    return resultat(
        "a_confirmer",
        candidats=candidats,
        raisons=[
            "Plusieurs offres plausibles sans écart suffisant.",
            "Aucune offre sélectionnée : l'humain doit confirmer.",
        ],
    )
