"""JOUR 4 : exporter les résultats en JSON et en tableur."""

import json

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def vers_json(resultats, chemin):
    """Écrit les résultats en JSON UTF-8 avec les accents."""
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(
            resultats,
            fichier,
            ensure_ascii=False,
            indent=2,
        )


def vers_xlsx(resultats, chemin):
    """Écrit une ligne par document, y compris ceux en erreur."""
    classeur = Workbook()
    feuille = classeur.active
    feuille.title = "Bons de commande"

    feuille.append([
        "Fichier",
        "Numéro",
        "Date",
        "Client",
        "Total HT",
        "Nombre de lignes",
        "Offre",
        "Niveau",
        "Fiabilité",
        "Alertes",
    ])

    libelles = {
        "confirme": "Confirmé",
        "probable": "Probable",
        "a_confirmer": "À confirmer",
        "aucune": "Aucune offre",
    }

    for resultat in resultats:
        rapprochement = resultat.get("rapprochement") or {}
        evaluation = resultat.get("fiabilite") or {}
        offre = rapprochement.get("offre")

        offre_affichee = ""
        if offre:
            numero = offre.get("num", offre.get("num_offre"))
            edition = offre.get("ed")
            offre_affichee = str(numero) if numero is not None else ""

            if edition is not None:
                offre_affichee += f" éd. {edition}"

        alertes = list(evaluation.get("alertes") or [])
        erreur = resultat.get("erreur")

        if erreur:
            alertes.append(str(erreur))

        total = resultat.get("total_ht")
        if total is None and resultat.get("lignes"):
            total = resultat.get("somme_lignes")
        niveau = rapprochement.get("niveau")

        valeurs = [
            resultat.get("fichier"),
            resultat.get("numero"),
            resultat.get("date"),
            resultat.get("client"),
            total if total is not None else "Non lu",
            len(resultat.get("lignes") or []),
            offre_affichee,
            "Erreur d'analyse" if erreur else libelles.get(niveau, niveau),
            evaluation.get("score"),
            "\n".join(alertes),
        ]

        feuille.append(valeurs)

        # Les textes issus des PDF restent du texte, jamais des formules.
        for cellule in feuille[feuille.max_row]:
            if isinstance(cellule.value, str):
                cellule.data_type = "s"

    # Présentation du classeur.
    for cellule in feuille[1]:
        cellule.font = Font(bold=True, color="FFFFFF")
        cellule.fill = PatternFill(
            fill_type="solid",
            fgColor="303880",
        )

    largeurs = {
        "A": 32, "B": 22, "C": 14, "D": 35, "E": 16,
        "F": 18, "G": 24, "H": 20, "I": 14, "J": 65,
    }

    for colonne, largeur in largeurs.items():
        feuille.column_dimensions[colonne].width = largeur

    for ligne in feuille.iter_rows(min_row=2):
        ligne[4].number_format = "#,##0.00"
        ligne[8].number_format = "0.00"

    feuille.freeze_panes = "A2"
    feuille.auto_filter.ref = feuille.dimensions

    classeur.save(chemin)
    classeur.close()
