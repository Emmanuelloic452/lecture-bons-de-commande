"""JOUR 2 : extraire les informations d'un bon de commande."""

import re
import unicodedata

from .nombres import date_iso, nombres_dans


def trouver_numero(texte):
    """Retourne le meilleur numéro candidat, ou None si ambigu."""

    def normaliser(s):
        return "".join(
            c for c in unicodedata.normalize("NFD", s)
            if unicodedata.category(c) != "Mn"
        ).lower()

    etiquette = re.compile(
        r"\b(?:"
        r"bon\s+de\s+commande"
        r"|commande(?:\s+(?:fournisseur|(?:d['’]\s*)?achat))?"
        r"|purchase\s+order"
        r"|purch\.?\s+order"
        r"|order"
        r"|po\s+number"
        r"|n[°ºo.]?\s*(?:cde|commande)"
        r"|numero\s+ordine"
        r"|pedido"
        r"|bestellnummer"
        r"|bestell(?:ung|nr\.?)"
        r")"
        r"(?:\s*(?:number|numero|nummer|no\.?|n[°º.]|nr\.?))?"
    )

    motif_candidat = re.compile(
        r"(?<!\w)[A-Za-z0-9]+(?:[-/.][A-Za-z0-9]+)*(?!\w)"
    )

    motif_date = re.compile(
        r"(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}"
        r"|\d{4}[/.-]\d{1,2}[/.-]\d{1,2})"
    )

    parasite = re.compile(
        r"(?:telephone|tel\.?|phone|fax|tva|vat|siret|siren|"
        r"code\s+postal|code\s+fournisseur|supplier\s+code|"
        r"date|page)"
        r"\s*[:#.-]?\s*\+?\s*$"
    )

    # Une ligne de total ne fournit pas un numéro de commande.
    ligne_montant = re.compile(
        r"^\s*(?:montant|total|sous[- ]total|"
        r"net\s+amount|net\s+value)\b"
    )

    scores = {}
    pages_vues = {}

    for page_num, page in enumerate(texte.split("\f")):
        lignes = page.splitlines()

        for index, ligne in enumerate(lignes[:60]):
            ligne_norm = normaliser(ligne)

            if ligne_montant.search(ligne_norm):
                continue

            colonnes_numero = []

            for haut in lignes[max(0, index - 2):index]:
                haut_norm = normaliser(haut)

                if ligne_montant.search(haut_norm):
                    continue

                for label in re.finditer(
                    r"(?:\bnumero\b|\bn[°ºo.]?\s+document\b)",
                    haut_norm,
                ):
                    colonnes_numero.append(label.start())

            for match in motif_candidat.finditer(ligne):
                candidat = match.group()

                if not any(c.isdigit() for c in candidat):
                    continue

                if candidat.upper() in {"43300", "F-43300"}:
                    continue

                if motif_date.fullmatch(candidat):
                    continue

                avant = normaliser(ligne[:match.start()])
                apres = normaliser(ligne[match.end():])
                score = 0

                if any(
                    abs(match.start() - position) <= 4
                    for position in colonnes_numero
                ):
                    score += 4

                if candidat.isdigit() and re.match(
                    r"\s*(?:jours?|days?|giorni|dias|tage)\b",
                    apres,
                ):
                    continue

                # Rétablir la règle précédente : étiquette juste avant.
                for label in etiquette.finditer(avant):
                    reste = avant[label.end():]

                    if re.fullmatch(r"\s*[:#=-]?\s*", reste):
                        score += 6
                        break

                if re.search(
                    r"numero\s+du\s+document\s*[:#-]?\s*$",
                    avant,
                ):
                    contexte = lignes[max(0, index - 3):index]

                    if any(
                        re.match(r"^\s*commande\b", normaliser(l))
                        for l in contexte
                    ):
                        score += 6

                # Étiquette au-dessus, dans une colonne voisine.
                for haut in lignes[max(0, index - 3):index]:
                    haut_norm = normaliser(haut)

                    if ligne_montant.search(haut_norm):
                        continue

                    aligne = False

                    for label in etiquette.finditer(haut_norm):
                        ecart = abs(match.start() - label.start())

                        if ecart <= 4:
                            aligne = True
                            break

                    if aligne:
                        score += 4
                        break

                if re.fullmatch(
                    r"\s*fournisseur\s*[:#-]?\s*", avant
                ):
                    for haut in lignes[max(0, index - 6):index]:
                        label = re.search(
                            r"^\s*commande\b", normaliser(haut)
                        )

                        if label:
                            score += 4
                            break

                if re.match(
                    r"\s*/\s*(?:"
                    r"\d{1,2}[./-]\d{1,2}[./-]\d{4}"
                    r"|\d{4}-\d{1,2}-\d{1,2}"
                    r")(?!\d)",
                    apres,
                ):
                    score += 3

                if parasite.search(avant):
                    score -= 10

                scores[candidat] = max(
                    scores.get(candidat, -10), score
                )
                pages_vues.setdefault(candidat, set()).add(page_num)

    for candidat in scores:
        if scores[candidat] >= 3 and len(pages_vues[candidat]) >= 2:
            scores[candidat] += 1

    if not scores:
        return None

    classement = sorted(
        scores.items(),
        key=lambda element: element[1],
        reverse=True,
    )

    meilleur, score = classement[0]

    if score < 4:
        return None

    if len(classement) > 1 and classement[1][1] == score:
        return None

    return meilleur

def trouver_offre_citee(texte):
    """Retourne le numéro d'offre et son édition éventuelle."""
    motif = (
        r"\b(?:offre|offer|oferta|devis|angebot|offerta|quotation|presupuesto)"
        r"\s*(?:de\s+prix\s*)?"
        r"(?:n[°ºo.]?\s*)?[:#]?\s*"
        r"(\d+)"
        r"(?:\s*-\s*\d+)?"
        r"(?:\s*[,;/]?\s*(?:edition|édition|ed\.?)\s*(\d+))?"
    )
    match = re.search(motif, texte, re.IGNORECASE)

    if not match:
        return None

    return {
        "num": int(match.group(1)),
        "ed": int(match.group(2)) if match.group(2) else None,
    }


def _nombres_colonnes(texte):
    """Évite de fusionner des nombres séparés par plusieurs espaces."""
    valeurs = []

    for colonne in re.split(r"[ \t]{2,}", texte):
        valeurs.extend(
            valeur for valeur, debut, fin in nombres_dans(colonne)
        )

    return valeurs


def lire_lignes(texte):
    """Reconnaît des articles par calcul ou compatibilité d'arrondi."""

    # Téléphones internationaux avec "(0)".
    texte = re.sub(
        r"(?<!\w)\+?\d{1,3}[ \t]*\(0\)[ \t]*"
        r"\d(?:[ .-]*\d{2}){4}(?!\d)",
        lambda m: " " * len(m.group()),
        texte,
    )

    # Téléphones français en cinq groupes de deux chiffres.
    texte = re.sub(
        r"(?<![\w.,])0[1-9]([ .-])\d{2}\1\d{2}\1\d{2}\1\d{2}(?![\w.,])",
        lambda m: " " * len(m.group()),
        texte,
    )

    lignes = texte.splitlines()
    utilisees = set()
    resultats = []

    def nombres_avec_texte(fragment):
        nombres = []
        for colonne in re.split(r"[ \t]{2,}", fragment):
            for valeur, debut, fin in nombres_dans(colonne):
                nombres.append((valeur, colonne[debut:fin]))
        return nombres

    def decimales(nombre_texte):
        compact = re.sub(r"\s+", "", nombre_texte)
        compact = compact.replace("'", "").replace("’", "")
        compact = compact.lstrip("+-")

        if "," in compact and "." in compact:
            separateur = (
                "," if compact.rfind(",") > compact.rfind(".") else "."
            )
            return len(compact.rsplit(separateur, 1)[1])

        if compact.count(",") == 1:
            avant, apres = compact.split(",")
            if 1 <= len(avant) <= 3 and avant != "0" and len(apres) == 3:
                return 0
            return len(apres)

        if compact.count(".") == 1:
            return len(compact.rsplit(".", 1)[1])

        return 0

    def analyser_fragment(fragment):
        if re.search(
            r"\b(?:total|tva|vat|telephone|téléphone|fax|"
            r"siret|siren|iban|paiement|payment)\b",
            fragment,
            re.IGNORECASE,
        ):
            return None

        propre = re.sub(
            r"(?<!\d)(?:\d{4}[-./]\d{1,2}[-./]\d{1,2}|"
            r"\d{1,2}[-./]\d{1,2}[-./]\d{2,4})(?!\d)",
            " ",
            fragment,
        )
        propre = re.sub(r"\d+(?:[.,]\d+)?\s*%", " ", propre)
        propre = re.sub(r"\+\d[\d ().-]{7,}\d", " ", propre)

        propre = re.sub(
            r"\b(?:offre|offer|oferta|devis|quotation|proposal)"
            r"\s*(?:n[°ºo.]?\s*)?\d+(?:\s*[-/]\s*\d+)?\b",
            " ",
            propre,
            flags=re.IGNORECASE,
        )

        # Retirer les plages d'épaisseur, pas les lignes entières.
        propre = re.sub(
            r"(?<!\w)\d+(?:[.,]\d+)?\s*[-–—]\s*"
            r"\d+(?:[.,]\d+)?\s*"
            r"(?:micras?|microns?|microm[eè]tres?|[µμu]m)\b",
            " ",
            propre,
            flags=re.IGNORECASE,
        )

        base_lue = re.search(
            r"(?:/|pour|per|pro)\s*(1[ .]?000|100|10|1)"
            r"(?![\d.,])",
            propre,
            re.IGNORECASE,
        )

        if base_lue:
            bases = [int(re.sub(r"[ .]", "", base_lue.group(1)))]
            propre = (
                propre[:base_lue.start()]
                + " "
                + propre[base_lue.end():]
            )
        else:
            bases = [1, 100, 1000]

        nombres = nombres_avec_texte(propre)
        if len(nombres) < 3:
            return None

        indices_montant = [len(nombres) - 1]
        if len(nombres) >= 4:
            indices_montant.append(len(nombres) - 2)

        for indice_montant in indices_montant:
            montant, _ = nombres[indice_montant]
            if montant <= 0:
                continue

            avant = nombres[:indice_montant]
            candidats = []

            for i in range(len(avant) - 1):
                for j in range(i + 1, len(avant)):
                    qte = avant[i][0]
                    pu, texte_pu = avant[j]

                    if qte <= 0 or pu <= 0:
                        continue

                    precision = decimales(texte_pu)

                    for base in bases:
                        calcul = qte * pu / base
                        ecart = abs(calcul - montant)
                        verification = "calcul"
                        tolerance = 0.05

                        if ecart > tolerance + 1e-9:
                            if precision < 3 or j != len(avant) - 1:
                                continue

                            tolerance = (
                                qte / base * 0.5 * 10 ** (-precision)
                                + 0.005
                            )
                            if ecart > tolerance + 1e-9:
                                continue

                            verification = "arrondi_prix"

                        intercalaires = (
                            (j - i - 1) + (len(avant) - j - 1)
                        )
                        article = {
                            "qte": qte,
                            "pu": pu,
                            "base": base,
                            "montant": round(montant, 2),
                            "verification": verification,
                            "ecart_calcul": round(ecart, 6),
                            "tolerance": round(tolerance, 8),
                        }

                        if verification == "arrondi_prix":
                            article["raison"] = (
                                "Montant compatible avec un prix unitaire "
                                f"affiché arrondi à {precision} décimales ; "
                                "à vérifier."
                            )

                        candidats.append((
                            verification != "calcul",
                            intercalaires,
                            article,
                        ))

            if candidats:
                candidats.sort(key=lambda c: (c[0], c[1]))
                return candidats[0][2]

        return None

    def article_unique_avec_total():
        """Repli limité à un seul article numéroté dans un tableau."""
        entetes = [
            i for i, ligne in enumerate(lignes)
            if re.search(r"\b(?:qte|qté|quantité)\b", ligne, re.I)
            and re.search(r"\bprix\b", ligne, re.I)
        ]

        # Plusieurs tableaux : ne pas supposer qu'il n'y a qu'un article.
        if len(entetes) != 1:
            return None

        debut = entetes[0] + 1
        totaux = []

        for i in range(debut, len(lignes)):
            etiquette = re.search(
                r"\btotal\s+h\.?\s*t\.?(?!\w)",
                lignes[i],
                re.I,
            )
            if etiquette:
                valeurs = nombres_dans(lignes[i][etiquette.end():])
                if len(valeurs) == 1:
                    totaux.append((i, valeurs[0][0]))

        if len(totaux) != 1:
            return None

        fin, total = totaux[0]
        if total <= 0:
            return None

        # Une ligne d'article commence par son numéro puis sa référence.
        articles = [
            ligne for ligne in lignes[debut:fin]
            if re.match(r"^\s*\d+\s+\S+", ligne)
        ]
        if len(articles) != 1:
            return None

        article = articles[0]

        # Prix explicitement exprimé par unité : 6.9099 /KG.
        prix = list(re.finditer(
            r"(?<![\w.,])(\d+(?:[.,]\d+)?)"
            r"\s*(?:€|EUR)?\s*/\s*(KGM|KG|PCS|PC|M)\b",
            article,
            re.I,
        ))
        if len(prix) != 1:
            return None

        prix = prix[0]
        unite = prix.group(2).upper()

        def normaliser_unite(valeur):
            return {"KGM": "KG", "PCS": "PC"}.get(valeur, valeur)

        unite = normaliser_unite(unite)
        quantites = []

        # Chercher une quantité suivie de la même unité avant le prix.
        prefixe = article[:prix.start()]
        for valeur, debut_nombre, fin_nombre in nombres_dans(prefixe):
            suffixe = prefixe[fin_nombre:]
            marque = re.match(r"\s*(KGM|KG|PCS|PC|M)\b", suffixe, re.I)
            if (
                marque
                and normaliser_unite(marque.group(1).upper()) == unite
                and valeur > 0
            ):
                quantites.append(valeur)

        if len(quantites) != 1:
            return None

        valeurs_prix = nombres_dans(prix.group(1))
        if len(valeurs_prix) != 1:
            return None

        qte = quantites[0]
        pu = valeurs_prix[0][0]
        if pu <= 0:
            return None

        # Arrondi commercial au centime, sans tolérance élargie.
        from decimal import ROUND_HALF_UP, Decimal

        calcul = Decimal(str(qte)) * Decimal(str(pu))
        montant = calcul.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_centimes = Decimal(str(total)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        if montant != total_centimes:
            return None

        return {
            "qte": qte,
            "pu": pu,
            "base": 1,
            "montant": float(montant),
            "verification": "calcul_total_article_unique",
            "ecart_calcul": round(abs(float(calcul) - total), 6),
            "raison": (
                "Article unique : quantité et prix de même unité ; "
                "produit arrondi au centime égal au total HT explicite."
            ),
        }

    # Première passe : articles sur une seule ligne.
    for index, ligne in enumerate(lignes):
        resultat = analyser_fragment(ligne)
        if resultat:
            resultats.append((index, resultat))
            utilisees.add(index)

    # Deuxième passe : articles répartis sur deux ou trois lignes.
    for taille in (2, 3):
        for index in range(len(lignes) - taille + 1):
            positions = range(index, index + taille)
            if any(p in utilisees for p in positions):
                continue

            morceaux = lignes[index:index + taille]
            if any(not morceau.strip() for morceau in morceaux):
                continue

            resultat = analyser_fragment("  ".join(morceaux))
            if resultat:
                resultats.append((index, resultat))
                utilisees.update(positions)

    # Dernier repli, uniquement si aucune ligne n'a été reconnue.
    if not resultats:
        resultat = article_unique_avec_total()
        if resultat:
            return [resultat]

    resultats.sort(key=lambda element: element[0])
    return [resultat for index, resultat in resultats]

def trouver_total_ht(texte, lignes=None):
    """Cherche un total HT explicite, puis un montant égal à la somme."""

    etiquette = re.compile(
        r"\b(?:"
        r"total\s+h\.?\s*t\.?"
        r"|montant\s+total(?:\s+h\.?\s*t\.?)?"
        r"|total\s+valeur\s+nette"
        r"|val\.?\s*nette\s+totale"
        r"|net\s+value"
        r"|net\s+amount"
        r"|total\s+(?:net|amount|excl\.?\s*vat)"
        # allemand
        r"|gesamtbetrag(?:\s+netto)?"
        r"|nettobetrag"
        r"|summe\s+netto"
        # italien
        r"|totale\s+(?:netto|imponibile)"
        r"|importo\s+totale"
        # espagnol
        r"|total\s+neto"
        r"|importe\s+total"
        r")",
        re.IGNORECASE,
    )

    for ligne in texte.splitlines():
        # Un total TTC ne doit pas devenir un total HT.
        if re.search(r"\bt\.?\s*t\.?\s*c\.?\b", ligne, re.IGNORECASE):
            continue

        # "Hors TVA" est acceptable ; "Total TVA" ne l'est pas.
        sans_hors_tva = re.sub(
            r"\b(?:hors|hrs)\s+TVA\b",
            "",
            ligne,
            flags=re.IGNORECASE,
        )
        if re.search(r"\b(?:TVA|VAT)\b", sans_hors_tva, re.IGNORECASE):
            continue

        correspondance = etiquette.search(ligne)
        if correspondance is None:
            continue

        # Chercher les nombres uniquement après l'étiquette.
        nombres = nombres_dans(ligne[correspondance.end():])
        if nombres:
            return nombres[-1][0]

    # Repli : retrouver dans le document la somme des montants.
    if lignes:
        somme = round(sum(ligne["montant"] for ligne in lignes), 2)

        if somme > 0:
            for ligne in texte.splitlines():
                for valeur, debut, fin in nombres_dans(ligne):
                    if abs(valeur - somme) < 0.05:
                        return valeur

    return None



def lire_bc(texte):
    """Assemble les informations extraites du bon de commande."""
    lignes = lire_lignes(texte)

    return {
        "numero": trouver_numero(texte),
        "date": date_iso(texte),
        "offre_citee": trouver_offre_citee(texte),
        "lignes": lignes,
        "total_ht": trouver_total_ht(texte, lignes),
    }
