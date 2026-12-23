# AR-OCR — lecture automatique de bons de commande

Un industriel reçoit chaque jour des bons de commande par mail. Certains sont
des PDF propres, d'autres des scans tordus passés par trois photocopieuses. Ils
arrivent en français, en anglais, en allemand, en italien. Un agent les ouvre un
par un, cherche de quel client il s'agit, retrouve l'offre correspondante dans
la base, vérifie que les montants tombent juste, puis prépare l'accusé de
réception.

AR-OCR fait ce trajet à sa place, et s'arrête là où il faut s'arrêter : quand le
document est ambigu, le programme propose et explique, mais ne décide pas.

---

## Essayer

```bash
pip install -r requirements.txt
python scripts/generer_exemples.py    # jeu de démonstration
python app.py                          # http://localhost:5055
```

Déposez les PDF de `exemples/bons_de_commande/` dans la page, cliquez Analyser.

Pour la lecture des scans, il faut en plus Poppler et Tesseract :

```bash
sudo apt install poppler-utils tesseract-ocr tesseract-ocr-fra   # Debian, Ubuntu
brew install poppler tesseract tesseract-lang                     # macOS
```

---

## Ce que fait le programme

**Lire.** Un PDF natif passe par une extraction texte qui conserve les colonnes.
Un scan passe par l'OCR. Le programme choisit la bonne voie tout seul et retient
laquelle il a prise, parce que la confiance qu'on accorde au résultat n'est pas
la même.

**Comprendre.** Numéro de commande, date, lignes d'articles, total : chaque
information a ses pièges. Un total TTC ne doit jamais être pris pour un total
HT. Un prix « 12,50 pour 100 pièces » ne se multiplie pas comme un prix
unitaire. Une date au 31 février doit être écartée au profit de la suivante. Un
montant suisse s'écrit `1'641.00`, un montant français `1 688,40`.

**Identifier le client.** D'abord par numéro de TVA, puis par SIREN, puis par
domaine mail, et seulement en dernier recours par le nom. Dans cet ordre, parce
qu'un identifiant fiscal ne se confond pas alors qu'un nom, si. Et toujours en
écartant les identifiants de l'entreprise qui reçoit la commande, qui figurent
sur le même document.

**Rapprocher l'offre.** Si le document cite un numéro d'offre et son édition, et
que le client concorde, le rapprochement est confirmé. S'il manque l'édition, le
programme propose les candidats et dit pourquoi il ne tranche pas.

**Donner un score de confiance.** Chaque faiblesse coûte des points et produit
une phrase en clair : OCR incertain, numéro manquant, client inconnu, somme des
lignes différente du total affiché. Un score sans explication ne sert à rien à
l'agent qui doit décider.

**Apprendre.** Quand l'agent nomme un client inconnu, l'association est
enregistrée. Le document suivant du même client sera reconnu.

---

## L'idée de fond

La tentation, sur ce genre d'outil, est de viser l'automatisation totale et de
masquer les cas douteux pour faire monter le taux de réussite. C'est le contraire
qui est fait ici.

Le programme sépare ce dont il est sûr de ce dont il ne l'est pas, et il dit
toujours pourquoi. Un agent qui reçoit cent commandes peut en valider
quatre-vingts d'un coup d'œil et passer son temps sur les vingt qui le méritent.
Un outil qui aurait traité les cent en silence lui aurait fait perdre la seule
chose qu'il ne peut pas déléguer : savoir où regarder.

---

## Organisation

```
arocr/
  extract.py      PDF natif ou scan, et choix de la voie
  lecteur.py      numéro, date, lignes, total : les règles de lecture
  nombres.py      formats européens, dates, quantités
  client.py       identification par TVA, SIREN, domaine, nom, et apprentissage
  offres.py       accès à la base d'offres, en lecture seule
  matching.py     rapprochement document / offre, avec niveaux et raisons
  fiabilite.py    score et alertes explicables
  export.py       sorties Excel et JSON
  journal.py      trace de chaque analyse
  pipeline.py     le fil complet
  config.py       identité de l'entreprise réceptrice

app.py            interface web Flask
scripts/          génération du jeu de démonstration
config/           identifiants de l'entreprise, hors du code
exemples/         documents, fiches et offres entièrement fictifs
tests/            30 tests
```

L'accès à la base d'offres est ouvert **en lecture seule**, au niveau de la
connexion SQLite. Un outil qui lit des commandes n'a aucune raison de pouvoir
écrire dans le référentiel commercial, et le garantir par la technique vaut
mieux que de le promettre dans une note.

---

## Les données

**Aucun document réel n'est publié ici.** Les bons de commande traités par cet
outil appartiennent au client : ils ne sont ni dans ce dépôt, ni dans son
historique. `donnees/` et `etat/` sont ignorés par Git.

Pour que le projet soit quand même exécutable, `scripts/generer_exemples.py`
fabrique cinq bons de commande fictifs, cinq entreprises inventées et une base
d'offres factice. Les numéros de TVA et de SIREN sont volontairement invalides.
Chaque document exerce un chemin différent :

| Document | Ce qu'il démontre |
|---|---|
| `commande_lemoine_fr.pdf` | cas nominal, offre citée avec édition, rapprochement confirmé |
| `order_vandermeer_en.pdf` | offre citée sans édition : candidats proposés, l'agent tranche |
| `ordine_battaglia_it.pdf` | étiquettes italiennes |
| `bestellung_schreiber_de.pdf` | total affiché à 11 000 pour 10 885 de lignes : écart signalé |
| `commande_client_inconnu_fr.pdf` | client absent des fiches : chemin d'apprentissage |

L'identité de l'entreprise qui reçoit les commandes vit dans
`config/entreprise.yaml`. En déploiement, `AROCR_CONFIG` pointe un fichier gardé
hors du dépôt.

---

## Tests

```bash
pytest -v
```

Trente tests : formats de nombres et de dates, règles de lecture, score de
fiabilité, configuration, et sept tests de bout en bout qui rejouent la chaîne
complète sur les documents de démonstration.

---

## Limites

- L'OCR dépend de la qualité du scan. Sous un certain seuil, le programme le dit
  plutôt que d'inventer.
- Le rapprochement suppose que le numéro d'offre est cité dans le document. Un
  rapprochement par contenu des lignes reste à faire.
- L'apprentissage des clients est local au poste. Une installation
  multi-utilisateurs demanderait une base partagée.
- Pas d'authentification : l'outil est pensé pour tourner sur un poste ou un
  réseau interne.

---

Réalisé pendant un atelier chez un industriel du traitement de surface, sur ses
bons de commande réels. Le code est à moi, les documents sont à eux.

Emmanuel Loïc Anega
