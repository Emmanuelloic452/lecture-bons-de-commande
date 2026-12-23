"""JOUR 1 : lire un document. PDF natif (texte dans le fichier) ou scan (image) : on choisit la bonne voie."""

import os
import re
import subprocess
import tempfile

import pytesseract
from PIL import Image


def texte_natif(chemin, premiere=1, derniere=3):
    """Texte du PDF avec la mise en colonnes conservée (pdftotext -layout), pages de première à dernière."""
    try:
        res = subprocess.run(
            ["pdftotext", "-layout", "-f", str(premiere), "-l", str(derniere), chemin, "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=15
        )
        return res.stdout if res.returncode == 0 else ""
    except Exception:
        return ""



def nombre_pages(chemin):
    """Nombre de pages du PDF (entier >= 1), ou 0 si le fichier n'est pas un PDF lisible."""
    try:
        res = subprocess.run(
            ["pdfinfo", chemin],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=10
        )
        if res.returncode != 0:
            return 0
        match = re.search(r"^Pages:\s*(\d+)", res.stdout, re.MULTILINE)
        return int(match.group(1)) if match else 0
    except Exception:
        return 0



def est_scan(texte, pages_lues=1):
    """Vrai si le texte natif est trop pauvre pour être celui d'un vrai document (il faudra l'OCR)."""
    if not texte:
        return True
    # Supprime tous les espaces et sauts de ligne pour ne compter que les caractères utiles
    caracteres_utiles = len(re.sub(r"\s+", "", texte))
    pages_lues = max(1, pages_lues)
    return caracteres_utiles < (80 * pages_lues)


def ocr_pdf(chemin, pages=2, dpi=200, langues="fra+eng"):
    """OCR local avec tesseract. Retourne (texte, confiance entre 0 et 1)."""
    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            prefix = os.path.join(temp_dir, "page")

            # 1. Conversion du PDF en PNG via pdftoppm
            res = subprocess.run(
                ["pdftoppm", "-r", str(dpi), "-f", "1", "-l", str(pages), "-png", chemin, prefix],
                capture_output=True,
                text=True,
                timeout=30
            )
            if res.returncode != 0:
                return ("", 0.0)

            images_files = sorted([
                os.path.join(temp_dir, f) for f in os.listdir(temp_dir) if f.endswith(".png")
            ])
            if not images_files:
                return ("", 0.0)

            lignes_texte = []
            toutes_confiances = []

            for img_path in images_files:
                with Image.open(img_path) as img:
                    # 2. Conversion en niveaux de gris
                    img = img.convert("L")

                    # Bonus : Détection et correction automatique d'orientation (rotation)
                    try:
                        osd = pytesseract.image_to_osd(img, output_type=pytesseract.Output.DICT)
                        rotate_angle = osd.get("rotate", 0)
                        if rotate_angle != 0:
                            img = img.rotate(-rotate_angle, expand=True)
                    except Exception:
                        pass

                    # 3. Extraction via Tesseract
                    data = pytesseract.image_to_data(
                        img, lang=langues, config="--psm 6", output_type=pytesseract.Output.DICT
                    )

                    # 4. Regroupement par ligne (block_num, par_num, line_num)
                    lignes_dict = {}
                    n_boxes = len(data["text"])
                    for i in range(n_boxes):
                        text = data["text"][i].strip()
                        conf = int(data["conf"][i])

                        if text:
                            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
                            if key not in lignes_dict:
                                lignes_dict[key] = []
                            lignes_dict[key].append(text)

                            if conf >= 0:
                                toutes_confiances.append(conf)

                    for key in sorted(lignes_dict.keys()):
                        lignes_texte.append(" ".join(lignes_dict[key]))

            texte = "\n".join(lignes_texte)
            confiance_moyenne = (sum(toutes_confiances) / len(toutes_confiances) / 100.0) if toutes_confiances else 0.0
            return (texte, round(confiance_moyenne, 2))

    except Exception:
        return ("", 0.0)




def extraire_texte(chemin):
    """Détecte le mode, puis retourne le texte et les informations de lecture."""
    nb_p = nombre_pages(chemin)

    if nb_p == 0:
        return {
            "texte": "",
            "mode": "illisible",
            "confiance": 0.0,
            "pages": 0,
        }

    # Décision natif/OCR sur trois pages au maximum, comme dans le TP.
    pages_natif = min(nb_p, 3)
    t_natif = texte_natif(chemin, premiere=1, derniere=pages_natif)

    if not est_scan(t_natif, pages_lues=pages_natif):
        # Amélioration : chercher aussi les totaux des pages suivantes.
        if nb_p > pages_natif:
            texte_complet = texte_natif(
                chemin, premiere=1, derniere=nb_p
            )
            if texte_complet.strip():
                t_natif = texte_complet

        return {
            "texte": t_natif,
            "mode": "natif",
            "confiance": 1.0,
            "pages": nb_p,
        }

    t_ocr, confiance = ocr_pdf(chemin, pages=min(nb_p, 2))

    if t_ocr and confiance > 0:
        return {
            "texte": t_ocr,
            "mode": "ocr",
            "confiance": confiance,
            "pages": nb_p,
        }

    return {
        "texte": "",
        "mode": "illisible",
        "confiance": 0.0,
        "pages": nb_p,
    }
