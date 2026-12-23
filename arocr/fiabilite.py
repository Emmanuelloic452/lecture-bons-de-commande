"""JOUR 2 : score de fiabilité et alertes explicables."""


def fiabilite(bc, extraction, client_inconnu=False):
    score = 100.0
    alertes = []

    def retirer(points, message):
        nonlocal score
        score -= points
        alertes.append(message)

    mode = extraction.get("mode")

    if mode == "ocr":
        confiance = float(extraction.get("confiance", 0))
        confiance = max(0.0, min(1.0, confiance))
        retirer(
            5 + 20 * (1 - confiance),
            "Document lu par OCR : vérifier les caractères reconnus.",
        )

    if mode == "illisible":
        alertes.append("Document illisible.")

    if not bc.get("numero"):
        retirer(20, "Numéro de commande manquant.")

    if not bc.get("date"):
        retirer(10, "Date manquante.")

    if client_inconnu:
        retirer(15, "Client inconnu.")

    lignes = bc.get("lignes") or []
    total = bc.get("total_ht")

    if not lignes:
        retirer(35, "Aucune ligne vérifiée par le calcul.")

    if total is None:
        retirer(10, "Total HT non lu.")
    elif lignes:
        somme = sum(ligne["montant"] for ligne in lignes)

        if abs(somme - total) > 0.010001:
            retirer(
                25,
                f"Somme des lignes ({somme:.2f}) "
                f"différente du total HT ({total:.2f}).",
            )
    for numero_ligne, ligne in enumerate(bc.get("lignes") or [], start=1):
        if ligne.get("verification") == "arrondi_prix":
            alertes.append(
                f"Ligne {numero_ligne} : montant compatible avec "
                "un prix unitaire affiché arrondi ; à vérifier."
            )

    return {
        "score": round(max(0.0, min(100.0, score)), 2),
        "alertes": alertes,
    }
