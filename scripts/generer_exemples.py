"""
Fabrique un jeu de demonstration entierement invente.

Les vrais bons de commande appartiennent au client et ne peuvent pas etre
publies. Sans eux, le depot serait une coquille : du code que personne ne peut
lancer. Ce script produit donc des documents fictifs, des entreprises
inventees et une base d'offres factice, qui exercent chaque chemin du
programme : lecture native, plusieurs langues, total incoherent, client
inconnu.

Toute ressemblance avec des societes existantes serait fortuite. Les numeros
de TVA et SIREN sont volontairement invalides.

Usage :
    python scripts/generer_exemples.py
"""
from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
EXEMPLES = RACINE / "exemples"
DOCS = EXEMPLES / "bons_de_commande"

CLIENTS = [
    {"nom": "Vandermeer Hydraulics BV", "tva": "NL123456789B01",
     "siren": "", "domaine": "vandermeer-hydraulics.example"},
    {"nom": "Officine Battaglia SRL", "tva": "IT11223344556",
     "siren": "", "domaine": "officine-battaglia.example"},
    {"nom": "Schreiber Antriebstechnik GmbH", "tva": "DE987654321",
     "siren": "", "domaine": "schreiber-antrieb.example"},
    {"nom": "Lemoine Mecanique SAS", "tva": "FR12111222333",
     "siren": "111222333", "domaine": "lemoine-meca.example"},
    {"nom": "Castellar Precision SL", "tva": "ES X1234567Z",
     "siren": "", "domaine": "castellar-precision.example"},
]

OFFRES = [
    (24118, 2, "LEMOINE MECANIQUE", "2026-03-04", 18420.00, "Bagues bronze serie 400"),
    (24118, 1, "LEMOINE MECANIQUE", "2026-02-11", 17980.00, "Bagues bronze serie 400"),
    (24203, 1, "VANDERMEER HYDRAULICS", "2026-04-22", 9340.50, "Pistons rectifies"),
    (24311, 3, "OFFICINE BATTAGLIA", "2026-05-30", 25110.00, "Alberi scanalati"),
    (24357, 1, "SCHREIBER ANTRIEBSTECHNIK", "2026-06-12", 14275.00, "Zahnradwellen"),
    (24402, 1, "CASTELLAR PRECISION", "2026-07-02", 6890.00, "Casquillos rectificados"),
]

# Chaque document exerce un chemin different du programme :
#  - Lemoine    : offre citee AVEC edition -> rapprochement automatique
#  - Vandermeer : offre citee SANS edition -> candidats proposes, humain decide
#  - Battaglia  : edition citee en italien
#  - Schreiber  : total affiche different de la somme des lignes -> alerte
#  - inconnu    : client absent des fiches -> chemin d'apprentissage
#
# (fichier, langue, client, numero, date, offre, lignes, total_affiche)
# Un total_affiche different de la somme des lignes declenche volontairement
# une alerte de fiabilite : c'est le cas que les equipes rencontrent le plus.
BONS = [
    ("commande_lemoine_fr.pdf", "fr", CLIENTS[3], "CDE-2026-04417", "18/06/2026", "24118 edition 2",
     [("Bague bronze CuSn12 D40", 120, 38.50), ("Bague bronze CuSn12 D60", 80, 52.00),
      ("Controle dimensionnel", 1, 340.00)], None),
    ("order_vandermeer_en.pdf", "en", CLIENTS[0], "PO-558041", "02/07/2026", "24203",
     [("Ground piston 63mm", 45, 118.00), ("Ground piston 80mm", 24, 164.50),
      ("Packaging and marking", 1, 210.00)], None),
    ("ordine_battaglia_it.pdf", "it", CLIENTS[1], "ORD-2026-7741", "09/07/2026", "24311 ed. 3",
     [("Albero scanalato Z18", 60, 237.00), ("Trattamento termico", 60, 41.50)], None),
    ("bestellung_schreiber_de.pdf", "de", CLIENTS[2], "BST-26-11903", "14/07/2026", "24357",
     [("Zahnradwelle M3 Z24", 35, 288.00), ("Verzinkung", 35, 23.00)], 11_000.00),
    ("commande_client_inconnu_fr.pdf", "fr",
     {"nom": "Fonderie du Vercors SARL", "tva": "FR55444555666",
      "siren": "444555666", "domaine": "fonderie-vercors.example"},
     "CDE-2026-00912", "21/07/2026", None,
     [("Carter aluminium AS9U3", 25, 196.00), ("Ebavurage", 25, 12.50)], None),
]

ETIQUETTES = {
    "fr": dict(titre="BON DE COMMANDE", num="Commande n°", date="Date", offre="Offre n°",
               tva="N° TVA", col=("Designation", "Qte", "P.U. HT", "Montant HT"),
               total="TOTAL HT", pied="Commande soumise a nos conditions generales d'achat."),
    "en": dict(titre="PURCHASE ORDER", num="PO number", date="Date", offre="Quotation",
               tva="VAT number", col=("Description", "Qty", "Unit price", "Amount"),
               total="Total HT", pied="Subject to our general purchasing conditions."),
    "it": dict(titre="ORDINE DI ACQUISTO", num="Numero ordine", date="Data", offre="Offerta",
               tva="Partita IVA", col=("Descrizione", "Qta", "Prezzo", "Importo"),
               total="Totale netto", pied="Ordine soggetto alle nostre condizioni generali."),
    "de": dict(titre="BESTELLUNG", num="Bestellnummer", date="Datum", offre="Angebot",
               tva="USt-IdNr.", col=("Bezeichnung", "Menge", "Preis", "Betrag"),
               total="Gesamtbetrag netto", pied="Es gelten unsere Einkaufsbedingungen."),
}

RECEVEUR = ["Precision Metal Works", "14 rue des Ateliers", "69008 Lyon, France",
            "N° TVA FR00000000000"]


def _ecrire_pdf(chemin, langue, client, numero, date, offre, lignes, total_affiche):
    e = ETIQUETTES[langue]
    c = canvas.Canvas(str(chemin), pagesize=A4)
    largeur, hauteur = A4
    y = hauteur - 25 * mm

    # En-tete emetteur : le client qui passe commande.
    c.setFont("Helvetica-Bold", 13)
    c.drawString(20 * mm, y, client["nom"])
    c.setFont("Helvetica", 8.5)
    for ligne in [f"www.{client['domaine']}", f"{e['tva']} : {client['tva']}"] + \
                 ([f"SIREN : {client['siren']}"] if client["siren"] else []):
        y -= 4.6 * mm
        c.drawString(20 * mm, y, ligne)

    # Destinataire : notre entreprise.
    yd = hauteur - 25 * mm
    c.setFont("Helvetica", 8.5)
    for ligne in RECEVEUR:
        c.drawRightString(largeur - 20 * mm, yd, ligne)
        yd -= 4.6 * mm

    y -= 16 * mm
    c.setFont("Helvetica-Bold", 16)
    c.drawString(20 * mm, y, e["titre"])

    y -= 9 * mm
    c.setFont("Helvetica", 10)
    c.drawString(20 * mm, y, f"{e['num']} : {numero}")
    c.drawString(110 * mm, y, f"{e['date']} : {date}")
    if offre:
        y -= 5.5 * mm
        c.drawString(20 * mm, y, f"{e['offre']} : {offre}")

    # Tableau des lignes.
    y -= 12 * mm
    colonnes = [20, 118, 138, 165]
    c.setFont("Helvetica-Bold", 9)
    for x, titre in zip(colonnes, e["col"], strict=True):
        (c.drawRightString if x > 100 else c.drawString)(x * mm + (14 * mm if x > 100 else 0), y, titre)
    y -= 2 * mm
    c.setLineWidth(0.4)
    c.line(20 * mm, y, largeur - 20 * mm, y)

    c.setFont("Helvetica", 9.5)
    somme = 0.0
    for designation, quantite, pu in lignes:
        y -= 6.5 * mm
        montant = round(quantite * pu, 2)
        somme += montant
        c.drawString(20 * mm, y, designation)
        c.drawRightString(132 * mm, y, str(quantite))
        c.drawRightString(152 * mm, y, f"{pu:,.2f}".replace(",", " "))
        c.drawRightString(179 * mm, y, f"{montant:,.2f}".replace(",", " "))

    y -= 4 * mm
    c.line(110 * mm, y, largeur - 20 * mm, y)
    y -= 7 * mm
    total = total_affiche if total_affiche is not None else round(somme, 2)
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(152 * mm, y, f"{e['total']} :")
    c.drawRightString(179 * mm, y, f"{total:,.2f}".replace(",", " ") + " EUR")

    c.setFont("Helvetica-Oblique", 7.5)
    c.drawString(20 * mm, 18 * mm, e["pied"])
    c.drawString(20 * mm, 14 * mm,
                 "Document fictif, genere pour la demonstration. Societes et identifiants inventes.")
    c.save()
    return round(somme, 2), total


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)

    chemin_fiches = EXEMPLES / "fiches_clients.csv"
    with open(chemin_fiches, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["nom", "tva", "siren", "domaine"], delimiter=";")
        w.writeheader()
        w.writerows(CLIENTS)
    print(f"fiches clients : {len(CLIENTS)} -> {chemin_fiches.name}")

    chemin_offres = EXEMPLES / "offres.db"
    chemin_offres.unlink(missing_ok=True)
    db = sqlite3.connect(chemin_offres)
    db.execute("""CREATE TABLE offres (
        num_offre INTEGER, ed INTEGER, client_norm TEXT,
        creation TEXT, montant REAL, objet TEXT)""")
    db.executemany("INSERT INTO offres VALUES (?,?,?,?,?,?)", OFFRES)
    db.commit()
    db.close()
    print(f"offres         : {len(OFFRES)} -> {chemin_offres.name}")

    for nom, langue, client, numero, date, offre, lignes, total in BONS:
        somme, affiche = _ecrire_pdf(DOCS / nom, langue, client, numero, date, offre, lignes, total)
        note = "" if abs(somme - affiche) < 0.01 else f"  (total affiche {affiche}, somme {somme})"
        print(f"  {nom:38s} {langue}  {affiche:>10,.2f}{note}".replace(",", " "))


if __name__ == "__main__":
    main()
