"""
Lecture de la base d'offres, en LECTURE SEULE.

SQLite ici. Le connecteur est isole dans ce module pour qu'un passage a un
moteur serveur ne touche a rien d'autre.
"""

import sqlite3
import unicodedata
from pathlib import Path


def sans_accents(s):
    """Retire les accents tout en conservant la casse."""
    return (
        unicodedata.normalize("NFKD", s)
        .encode("ascii", "ignore")
        .decode("ascii")
    )


def norm_client(nom):
    """Normalise un nom selon les règles de la base du TP."""
    formes_juridiques = {
        "SAS", "SA", "SARL", "GMBH", "SPA", "SP",
        "ZOO", "OO", "SL", "SRL", "BV", "NV",
        "LTD", "LLC", "AG", "KG",
    }

    texte = nom.upper()
    texte = texte.replace(".", " ").replace(",", " ")

    mots = texte.split()
    mots_conserves = [
        mot for mot in mots if mot not in formes_juridiques
    ]

    return " ".join(mots_conserves)


def ouvrir_offres(chemin):
    """Ouvre une base existante en lecture seule."""
    chemin = Path(chemin).resolve()

    if not chemin.is_file():
        raise FileNotFoundError(
            f"Base d'offres introuvable : {chemin}"
        )

    db = sqlite3.connect(
        chemin.as_uri() + "?mode=ro",
        uri=True,
        check_same_thread=False,
    )
    db.row_factory = sqlite3.Row
    return db


def offre_par_numero(db, num, ed=None):
    """Retourne les offres trouvées, édition la plus récente d'abord."""
    if ed is None:
        return db.execute(
            """
            SELECT *
            FROM offres
            WHERE num_offre = ?
            ORDER BY ed DESC
            """,
            (num,),
        ).fetchall()

    return db.execute(
        """
        SELECT *
        FROM offres
        WHERE num_offre = ? AND ed = ?
        ORDER BY ed DESC
        """,
        (num, ed),
    ).fetchall()


def offres_du_client(db, client_norm):
    """Retourne les offres du client, les plus récentes d'abord."""
    return db.execute(
        """
        SELECT *
        FROM offres
        WHERE client_norm = ?
        ORDER BY creation DESC
        """,
        (client_norm,),
    ).fetchall()


def clients_connus(db):
    """Retourne les noms normalisés renseignés dans la base."""
    lignes = db.execute(
        """
        SELECT DISTINCT client_norm
        FROM offres
        WHERE client_norm IS NOT NULL
          AND TRIM(client_norm) <> ''
        """
    ).fetchall()

    return {ligne["client_norm"] for ligne in lignes}
