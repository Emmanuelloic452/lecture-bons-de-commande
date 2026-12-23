"""JOUR 3 : savoir QUI commande. Fiches clients, empreintes (TVA, SIREN, domaine), apprentissage."""

import csv
import re
import sqlite3
from pathlib import Path

from .config import identite_entreprise
from .offres import norm_client, sans_accents

# Identifiants de l'entreprise qui recoit les commandes. Ils viennent de
# config/entreprise.yaml : un numero de TVA reel n'a rien a faire dans le code.
_IDENTITE = identite_entreprise()
PEM_TVA = _IDENTITE["tva"]
PEM_SIREN = _IDENTITE["siren"]
PEM_DOMAINES = _IDENTITE["domaines"]


def charger_fiches(chemin):
    """Lit les fiches du CSV, séparé par des points-virgules."""
    with open(chemin, encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.DictReader(fichier, delimiter=";")

        return [
            {
                cle.strip(): (valeur or "").strip()
                for cle, valeur in ligne.items()
                if cle is not None
            }
            for ligne in lecteur
        ]


def empreintes(texte):
    """Repère TVA, SIREN et domaines, en écartant ceux de notre propre entreprise."""
    tvas = set()
    sirens = set()
    domaines = set()

    # Espaces, points et tirets parfois présents dans les identifiants.
    separateur = r"[ \t.\-]*"

    # Formats de départ à évaluer sur les documents du TP.
    formats_tva = {
        "FR": ["[A-Z0-9]"] * 2 + [r"\d"] * 9,
        "IT": [r"\d"] * 11,
        "DE": [r"\d"] * 9,
        "ES": ["[A-Z0-9]"] * 9,
        "BE": [r"\d"] * 10,
        "PT": [r"\d"] * 9,
        "PL": [r"\d"] * 10,
        "NL": [r"\d"] * 9 + ["B"] + [r"\d"] * 2,
    }

    majuscules = texte.upper()

    for pays, caracteres in formats_tva.items():
        motif = (
            r"(?<![A-Z0-9])"
            + pays
            + separateur
            + separateur.join(caracteres)
            + r"(?![A-Z0-9])"
        )

        for match in re.finditer(motif, majuscules):
            identifiant = re.sub(r"[^A-Z0-9]", "", match.group())
            tvas.add(identifiant)

    # Une TVA française contient le SIREN dans ses neuf derniers chiffres.
    for tva in tvas:
        if tva.startswith("FR") and tva[-9:].isdigit():
            sirens.add(tva[-9:])

    # SIREN ou SIRET près d'une étiquette.
    # Avec un SIRET de 14 chiffres, conserver les neuf premiers.
    motif_siren = (
        r"\b(?:SIREN|SIRET|RCS|R\.C\.S\.?)\b"
        r"[^\d\r\n]{0,60}"
        r"(?<!\d)"
        r"(\d(?:[ \t.\-]*\d){13}|\d(?:[ \t.\-]*\d){8})"
        r"(?!\d)"
    )

    for match in re.finditer(motif_siren, majuscules):
        chiffres = re.sub(r"\D", "", match.group(1))
        sirens.add(chiffres[:9])

    # Domaines des adresses e-mail.
    motif_mail = (
        r"[A-Z0-9._%+-]+@"
        r"([A-Z0-9-]+(?:\.[A-Z0-9-]+)+)"
    )

    publics = {
        "gmail.com", "googlemail.com",
        "outlook.com", "outlook.fr",
        "hotmail.com", "hotmail.fr",
        "live.com", "live.fr",
        "yahoo.com", "yahoo.fr",
        "orange.fr", "wanadoo.fr",
        "free.fr", "laposte.net",
        "icloud.com", "aol.com",
        "proton.me", "protonmail.com",
    }

    exclus = publics | {d.lower() for d in PEM_DOMAINES}

    for match in re.finditer(motif_mail, texte, re.IGNORECASE):
        domaine = match.group(1).lower()

        # Exclure aussi les sous-domaines des domaines écartés.
        if not any(
            domaine == exclu or domaine.endswith("." + exclu)
            for exclu in exclus
        ):
            domaines.add(domaine)

    return {
        "tva": sorted(tvas - PEM_TVA),
        "siren": sorted(sirens - PEM_SIREN),
        "domaine": sorted(domaines),
    }


def identifier_client(texte, fiches, apprises=()):
    """Identifie le client par TVA, SIREN, domaine, puis nom."""
    indices = empreintes(texte)

    # À indice équivalent, examiner les fiches apprises en premier.
    toutes_fiches = list(apprises) + list(fiches)

    def nettoyer(valeur, methode):
        valeur = str(valeur or "").strip()

        if methode in ("tva", "siren"):
            return re.sub(r"[^A-Z0-9]", "", valeur.upper())

        return valeur.lower()

    def resultat(fiche, methode, score):
        return {
            "nom": fiche["nom"],
            "client_norm": norm_client(fiche["nom"]),
            "methode": methode,
            "score": score,
        }

    # Examiner d'abord les indices les plus fiables.
    for methode, score in (
        ("tva", 1.0),
        ("siren", 0.95),
        ("domaine", 0.8),
    ):
        valeurs_document = {
            nettoyer(valeur, methode)
            for valeur in indices[methode]
        }

        for fiche in toutes_fiches:
            contenu = str(fiche.get(methode) or "")

            valeurs_fiche = {
                nettoyer(valeur, methode)
                for valeur in contenu.split(";")
                if valeur.strip()
            }

            if valeurs_fiche & valeurs_document:
                return resultat(fiche, methode, score)
    # Dernier recours : rechercher le nom dans l'en-tête.
    entete = "\n".join(texte.splitlines()[:25])
    entete = sans_accents(norm_client(entete))

    for fiche in toutes_fiches:
        nom = sans_accents(norm_client(fiche.get("nom", "")))

        # Éviter les noms trop courts et les correspondances partielles.
        if len(nom) < 4:
            continue

        motif = r"(?<!\w)" + re.escape(nom) + r"(?!\w)"

        if re.search(motif, entete):
            return resultat(fiche, "nom", 0.6)

    return None


def ouvrir_apprentissage(chemin):
    """Ouvre la base locale où sont mémorisées les fiches confirmées."""
    chemin = Path(chemin).resolve()

    # Ne jamais utiliser la base d'offres pour l'apprentissage.
    if chemin.name.lower() == "offres.db":
        raise ValueError(
            "Utilise une base distincte pour l'apprentissage, pas offres.db."
        )

    chemin.parent.mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(str(chemin), check_same_thread=False)
    db.row_factory = sqlite3.Row

    db.execute("""
        CREATE TABLE IF NOT EXISTS fiches_apprises (
            nom TEXT NOT NULL,
            tva TEXT,
            siren TEXT,
            domaine TEXT
        )
    """)
    db.commit()

    return db


def apprendre(db, nom, texte):
    """Mémorise une fiche avec les empreintes du client confirmé."""
    nom = str(nom or "").strip()

    if not nom:
        raise ValueError("Le nom du client doit être renseigné.")

    indices = empreintes(texte)

    # Une seule fiche ; conserver tous les identifiants trouvés.
    fiche = (
        nom,
        ";".join(indices["tva"]),
        ";".join(indices["siren"]),
        ";".join(indices["domaine"]),
    )

    with db:
        existe = db.execute(
            """
            SELECT 1 FROM fiches_apprises
            WHERE nom = ? AND tva = ? AND siren = ? AND domaine = ?
            """,
            fiche,
        ).fetchone()

        if existe is None:
            db.execute(
                """
                INSERT INTO fiches_apprises (nom, tva, siren, domaine)
                VALUES (?, ?, ?, ?)
                """,
                fiche,
            )

def fiches_apprises(db):
    """Retourne les fiches mémorisées sous forme de dictionnaires."""
    lignes = db.execute(
        "SELECT nom, tva, siren, domaine FROM fiches_apprises ORDER BY rowid"
    ).fetchall()

    return [
        {
            "nom": ligne[0],
            "tva": ligne[1],
            "siren": ligne[2],
            "domaine": ligne[3],
        }
        for ligne in lignes
    ]
