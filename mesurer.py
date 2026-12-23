import json
import tempfile
from pathlib import Path

from arocr.evaluer import evaluer
from arocr.pipeline import charger_contexte

racine = Path(__file__).resolve().parent.parent

verite = json.loads(
    (racine / "verif" / "verite.json").read_text(encoding="utf-8")
)["bc"]

fichiers = sorted(
    nom for nom, reference in verite.items()
    if reference.get("gold")
)

print("Documents sélectionnés :", len(fichiers))
print("Mesure sans fiches apprises : état temporaire vide.")

champs = {
    "numero": "numero",
    "total": "total_ht",
    "lignes": "montants",
    "client": "client_fiche",
    "niveau": "niveau",
}

for critere, champ in champs.items():
    nombre = sum(champ in verite[nom] for nom in fichiers)
    print(f"Références pour {critere} : {nombre}")

# Un état temporaire rend les comparaisons avant/après reproductibles.
# La base d'apprentissage de l'application reste intacte.
with tempfile.TemporaryDirectory() as etat:
    ctx = charger_contexte(racine / "donnees", etat)

    try:
        mesures = evaluer(
            racine / "donnees" / "bc",
            verite,
            ctx,
            fichiers,
        )
    finally:
        ctx.offres.close()
        ctx.apprentissage.close()

print("\nRésultats :")
print(json.dumps(mesures, ensure_ascii=False, indent=2))
