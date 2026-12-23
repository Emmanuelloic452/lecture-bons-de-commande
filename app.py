import io
import os
import tempfile
import time
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file

from arocr.client import apprendre
from arocr.export import vers_json, vers_xlsx
from arocr.journal import ecrire as ecrire_journal
from arocr.journal import lire as lire_journal
from arocr.pipeline import analyser, charger_contexte

# Par defaut, le jeu de demonstration livre avec le depot. En deploiement,
# AROCR_DONNEES pointe les fiches et la base d'offres reelles, gardees hors
# du depot.
RACINE = Path(__file__).resolve().parent
DONNEES = os.environ.get("AROCR_DONNEES", str(RACINE / "exemples"))
ETAT = os.environ.get("AROCR_ETAT", str(RACINE / "etat"))
Path(ETAT).mkdir(exist_ok=True)

app = Flask(__name__)
ctx = None
ERREUR_CONTEXTE = None

try:
    ctx = charger_contexte(DONNEES, ETAT)
except FileNotFoundError:
    app.logger.exception("Données nécessaires au démarrage introuvables")
    ERREUR_CONTEXTE = (
        "Service indisponible : un fichier de données nécessaire "
        "est introuvable. Vérifiez les fiches clients et la base "
        "d'offres, puis redémarrez l'application."
    )
RESULTATS = []

@app.before_request
def verifier_disponibilite():
    """Laisser l'accueil accessible, mais bloquer les opérations sans données."""
    if (
        ERREUR_CONTEXTE is not None
        and request.endpoint not in (None, "accueil", "static")
    ):
        return jsonify({
            "ok": False,
            "erreur": ERREUR_CONTEXTE,
        }), 503

@app.get("/")
def accueil():
    """Affiche la page d'accueil HTML."""
    return render_template("index.html")


@app.get("/sante")
def sante():
    """Vérifie que les données sont accessibles."""
    nombre_offres = ctx.offres.execute("SELECT COUNT(*) FROM offres").fetchone()[
        0
    ]
    return jsonify({
        "ok": True,
        "offres": nombre_offres,
        "fiches": len(ctx.fiches),
    })


@app.post("/analyser")
def route_analyser():
    """Analyse les PDF et journalise chaque résultat."""
    fichiers = request.files.getlist("pdf")

    if not fichiers:
        return jsonify({"erreur": "Aucun fichier reçu."}), 400

    for fichier in fichiers:
        nom = fichier.filename or ""

        if not nom:
            return jsonify({"erreur": "Un fichier n'a pas de nom."}), 400

        if Path(nom).suffix.lower() != ".pdf":
            return jsonify({
                "erreur": "Seuls les fichiers PDF sont acceptés."
            }), 400

    nouveaux_resultats = []

    for fichier in fichiers:
        nom = fichier.filename.replace("\\", "/").rsplit("/", 1)[-1]
        debut = time.perf_counter()

        try:
            with tempfile.TemporaryDirectory() as dossier:
                chemin = Path(dossier) / "document.pdf"
                fichier.save(str(chemin))

                resultat = analyser(str(chemin), ctx)
                resultat["fichier"] = nom

        except Exception as erreur:
            app.logger.exception("Échec de l'analyse de %s", nom)

            resultat = {
                "fichier": nom,
                "erreur": str(erreur),
                "duree_s": round(time.perf_counter() - debut, 3),
            }

        # Journaliser les réussites comme les échecs.
        try:
            ecrire_journal(Path(ETAT) / "journal.log", resultat)
        except Exception:
            app.logger.exception(
                "Impossible de journaliser l'analyse de %s", nom
            )

            # Conserver le résultat, mais rendre l'incident visible.
            evaluation = resultat.setdefault(
                "fiabilite", {"score": None, "alertes": []}
            )
            evaluation.setdefault("alertes", []).append(
                "Journal indisponible : cette analyse n'a pas été enregistrée."
            )

        nouveaux_resultats.append(resultat)
        RESULTATS.append(resultat)

    return jsonify(nouveaux_resultats)


@app.get("/api/resultats")
def api_resultats():
    """Retourne les résultats conservés en mémoire."""
    return jsonify(RESULTATS)


@app.get("/export.xlsx")
def export_xlsx():
    """Télécharge les résultats dans un classeur Excel."""
    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / "resultats.xlsx"
        vers_xlsx(RESULTATS, chemin)
        contenu = io.BytesIO(chemin.read_bytes())

    return send_file(
        contenu,
        as_attachment=True,
        download_name="resultats_pem.xlsx",
        mimetype=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
    )


@app.get("/export.json")
def export_json():
    """Télécharge les résultats au format JSON."""
    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / "resultats.json"
        vers_json(RESULTATS, chemin)
        contenu = io.BytesIO(chemin.read_bytes())

    return send_file(
        contenu,
        as_attachment=True,
        download_name="resultats_pem.json",
        mimetype="application/json",
    )


@app.post("/api/apprendre")
def api_apprendre():
    """Enregistre l'empreinte client pour un BC analysé."""
    donnees = request.get_json(silent=True) or {}
    fichier = str(donnees.get("fichier") or "").strip()
    nom = str(donnees.get("nom") or "").strip()

    if not nom:
        return jsonify({"erreur": "Le nom du client est manquant."}), 400

    bc = next(
        (r for r in reversed(RESULTATS) if r.get("fichier") == fichier), None
    )
    if bc is None:
        return jsonify({"erreur": f"Fichier inconnu : {fichier}"}), 400
    if not bc.get("texte"):
        return jsonify({"erreur": "Ce BC n'a pas de texte à mémoriser."}), 400

    apprendre(ctx.apprentissage, nom, bc["texte"])
    return jsonify({"ok": True, "fichier": fichier, "nom": nom})


@app.get("/api/journal")
def api_journal():
    """Retourne les vingt dernières analyses journalisées."""
    try:
        entrees = lire_journal(Path(ETAT) / "journal.log", n=20)
    except (OSError, ValueError):
        app.logger.exception("Impossible de lire le journal")
        return jsonify({
            "erreur": "Le journal est indisponible ou illisible."
        }), 500

    return jsonify(entrees)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5055))
    app.run(host="127.0.0.1", port=port, debug=False)
