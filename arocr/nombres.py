"""Conversion des nombres et des dates présents dans les BC."""

import re
from datetime import date


def vers_float(s):
    """Convertit un nombre écrit selon les conventions du TP."""
    if s is None:
        raise ValueError("Nombre absent.")

    texte = re.sub(r"\s+", "", str(s))
    texte = texte.replace("'", "").replace("’", "")

    if not texte:
        raise ValueError("Nombre vide.")

    if "," in texte and "." in texte:
        if texte.rfind(",") > texte.rfind("."):
            texte = texte.replace(".", "").replace(",", ".")
        else:
            texte = texte.replace(",", "")

    elif texte.count(",") == 1:
        avant, apres = texte.split(",")
        entier = avant.lstrip("+-")

        if (
            1 <= len(entier) <= 3
            and entier != "0"
            and len(apres) == 3
        ):
            texte = avant + apres
        else:
            texte = avant + "." + apres

    elif texte.count(".") > 1:
        texte = texte.replace(".", "")

    # Une conversion impossible doit lever une erreur,
    # pas fabriquer un montant égal à zéro.
    return float(texte)


def nombres_dans(ligne):
    """Retourne les nombres et leurs positions, hors codes alphanumériques."""
    motif = (
        r"(?<!\w)"
        r"[+-]?"
        r"(?:\d{1,3}(?:[ \u00a0\u202f'’]\d{3})+|\d+)"
        r"(?:[.,]\d+)*"
        r"(?!\w)"
    )

    resultats = []

    for correspondance in re.finditer(motif, ligne):
        resultats.append((
            vers_float(correspondance.group()),
            correspondance.start(),
            correspondance.end(),
        ))

    return resultats


def date_iso(texte):
    """Première date valide dans l'ordre du texte.

    Convention : les années sur deux chiffres sont dans 2000–2099.
    """
    if not texte:
        return None

    groupes_mois = [
        "jan janv janvier january",
        "fev fév fevr févr février fevrier feb february",
        "mars mar march",
        "avr avril apr april",
        "mai may",
        "juin jun june",
        "juil juill juillet jul july",
        "août aout aug august",
        "sep sept septembre september",
        "oct octobre october",
        "nov novembre november",
        "dec déc décembre decembre december",
    ]

    mois = {
        nom: numero
        for numero, groupe in enumerate(groupes_mois, start=1)
        for nom in groupe.split()
    }

    motifs = [
        (
            "jma",
            r"(?<![\w/.-])"
            r"(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d{2})"
            r"(?![\w/.-])",
        ),
        (
            "amj",
            r"(?<![\w/.-])"
            r"(\d{4})([/.-])(\d{1,2})\2(\d{1,2})"
            r"(?![\w/.-])",
        ),
        (
            "lettres",
            r"(?<!\w)(\d{1,2})\.?\s+"
            r"([^\W\d_]+)\.?\s+(\d{4}|\d{2})(?!\w)",
        ),
    ]

    candidates = []

    for forme, motif in motifs:
        for correspondance in re.finditer(motif, texte):
            candidates.append((
                correspondance.start(),
                forme,
                correspondance,
            ))

    candidates.sort(key=lambda candidate: candidate[0])

    for position, forme, correspondance in candidates:
        if forme == "jma":
            jour, separateur, mois_num, annee = correspondance.groups()

        elif forme == "amj":
            annee, separateur, mois_num, jour = correspondance.groups()

        else:
            jour, nom_mois, annee = correspondance.groups()
            mois_num = mois.get(nom_mois.lower())

            if mois_num is None:
                continue

        annee_num = int(annee)

        if len(annee) == 2:
            annee_num += 2000

        try:
            return date(
                annee_num,
                int(mois_num),
                int(jour),
            ).isoformat()
        except ValueError:
            continue

    return None
