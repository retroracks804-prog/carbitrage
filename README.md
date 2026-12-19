# Carbitrage

Outil de sourcing européen de véhicules d'occasion pour marchands VO : il cherche
les véhicules à racheter en Europe et calcule la marge nette de revente en France.

Le dépôt contient :

- `carbitrage.collecte` : la collecte des annonces (premier connecteur : AutoScout24),
  l'estimation du prix de revente en France et le classement des affaires par marge ;
- `carbitrage.marge` : le moteur de calcul de marge ;
- `carbitrage.mise_a_jour` : la mise à jour automatique des barèmes.

## Chercher les meilleures affaires

```bash
python -m carbitrage.collecte --pays DE BE NL --marque volkswagen --modele golf --prix-max 30000
```

1. Le collecteur parcourt AutoScout24 dans les pays demandés (avec une pause entre deux pages).
2. Il collecte aussi les annonces françaises du même modèle : leur prix médian
   (même énergie, année ±1, kilométrage ±25 %) donne la revente estimée.
3. Chaque annonce passe dans le moteur de marge, puis la liste est triée par marge nette.
4. Les annonces impossibles à chiffrer sont écartées avec leur raison (régime TVA
   inconnu, pas assez de comparables français, puissance inconnue).

Testé sur le vrai site le 2026-12-17 (Golf 2019+ à moins de 30 000 €, Allemagne
et Belgique) : 80 annonces collectées. Avec des comparables larges (marque, modèle,
énergie, année, km), 46 étaient chiffrées et les meilleures marges dépassaient
8 000 € ; avec des comparables fins (puissance ±10 %, même boîte, même niveau de
finition) ou moyens (puissance ±20 %, même boîte), il en reste 25, avec des marges
de 700 à 2 000 € HT. Les marges « larges » étaient surtout dues à des comparaisons
entre motorisations différentes : elles sont maintenant écartées par défaut
(option `--precision-min`).

Limites connues : la revente estimée compare marque, modèle, énergie, année et
kilométrage, mais pas encore la motorisation ni la finition ; une annonce pro
sans mention de TVA est lue comme vendue sous le régime de la marge.

## Ce que calcule le moteur

Pour un véhicule, il détermine le régime de TVA puis calcule, en HT :

- le coût de revient : achat, transport, douane (hors UE), documents, carte grise, malus ;
- la revente estimée et la TVA due à la revente ;
- la marge nette.

| Régime | Quand | TVA à la revente |
| --- | --- | --- |
| TVA récupérable | Vendeur pro UE qui facture la TVA normalement | 20 % du prix total |
| TVA sur marge | Particulier, ou pro qui vend sous le régime de la marge | 20 % de la marge (base = revente TTC - achat) |
| Neuf au sens fiscal | Moins de 6 mois ou au plus 6 000 km | 20 % du prix total |
| Import hors UE | Suisse, Royaume-Uni, Norvège… | 20 % du prix total, douane dans le coût |

## Barèmes et mise à jour automatique

Les barèmes sont datés : `parametres/baremes/AAAA-MM-JJ.json`, nommé par sa date
d'effet. Le moteur applique le barème en vigueur à la date d'achat ; un
changement de loi = un nouveau fichier, l'ancien reste pour l'historique.
**Le barème 2026-01-01 actuel est provisoire et illustratif.**

| Donnée | Mise à jour | Validation humaine |
| --- | --- | --- |
| Taux de change | Chaque jour ouvré, flux officiel de la BCE | Non, appliqué directement |
| Forfaits transport | Médiane des coûts saisis par les marchands (90 derniers jours, au moins 5 saisies par pays) | Non |
| Malus, carte grise, TVA | Veille quotidienne des pages officielles (`parametres/sources_veille.json`) | Oui : une alerte arrive dans `parametres/a_valider/`, le comptable crée le nouveau barème daté |

Les montants fixés par la loi ne sont jamais appliqués sans validation : une page
mal lue fausserait toutes les marges.

```bash
python -m carbitrage.mise_a_jour taux        # chaque jour ouvré
python -m carbitrage.mise_a_jour veille      # chaque jour
python -m carbitrage.mise_a_jour transport observations.json   # chaque semaine
```

Les adresses des pages officielles marquées `a_confirmer` n'ont pas pu être
vérifiées depuis l'environnement de développement (sites inaccessibles).

## Utilisation

```bash
pip install -e ".[dev]"
python -m pytest
python -m carbitrage.marge exemples/golf_allemagne.json --date 2026-12-17
python -m carbitrage.marge exemples/golf_allemagne.json --transport 650
```

## Carte grise et malus refacturés au client

Par défaut, le classement des annonces (`carbitrage.collecte`) considère que la
carte grise et le malus sont refacturés au client final : ils sortent du coût de
revient et s'ajoutent au prix total que paie le client. Le classement affiche ce
prix total et le malus, pour voir l'écart avec un véhicule équivalent déjà
immatriculé en France. Option `--taxes-garage` pour les compter à la charge du
garage. Pour une fiche seule : `python -m carbitrage.marge … --taxes-refacturees`.

## Le site

- `site/` : le site (HTML, CSS et JavaScript, sans outil de construction).
  `index.html` est l'accueil, `app.html` l'espace marchand : filtres par type
  de véhicule, marque, modèle, pays, année, kilométrage, budget et marge, et
  une fiche détaillée par véhicule. Il lit `site/data/affaires.json`.
- `python -m carbitrage.export` produit ce fichier : il lance les balayages de
  `recherches.json` (toutes marques, par type de véhicule et tranche de prix,
  dans chaque pays d'achat), compare les modèles les plus présents aux annonces
  françaises du même modèle, et garde les affaires de précision fine ou moyenne.
- `.github/workflows/collecte.yml` fait tourner les tests, la mise à jour des
  taux BCE et la collecte sur GitHub Actions, puis publie le site sur GitHub
  Pages. Il se lance à heure fixe, à la main (« Run workflow ») et à chaque
  modification du site ou du code.

Pour voir le site en local : `python -m carbitrage.export`, puis
`python -m http.server -d site 8000` et ouvrir http://localhost:8000.

## Reste à faire

- Ajouter d'autres sites européens (2dehands, Gocar, Marktplaats, Subito, Coches.net). Leboncoin, La Centrale et mobile.de bloquent les robots : pas de contournement, voie officielle à étudier.
- Collecter davantage d'annonces françaises (34 annonces sur 80 n'ont encore aucun comparable).
- Lire la page de détail des annonces (CO2, TVA déductible) quand la liste ne les donne pas.

- Barèmes officiels : malus CO2 de l'année, malus au poids, tarifs de carte grise par région.
- Droits de douane selon l'origine du véhicule (accords préférentiels).
- Confirmer les adresses des pages officielles surveillées.
- Planifier les mises à jour sur le serveur (file de tâches).

## Fiabilité du prix de revente

**Cote par modèle** (`src/carbitrage/collecte/cote.py`) : pour chaque modèle,
le prix des annonces françaises est expliqué par l'âge, le kilométrage, la
puissance, l'énergie, la boîte, le type de vendeur et les mots de la version.
Mesure en validation croisée sur 2 036 annonces de 17 modèles : écart médian
6,8 %, 8 prix réels sur 10 dans la fourchette affichée. Chaque affaire a une
marge minimale et maximale probables ; elle est « à vérifier » si la marge
minimale est négative.

**Base des véhicules vendus** (`src/carbitrage/suivi/`, `suivi.json`,
workflow « Suivi des ventes ») : chaque nuit, les annonces françaises les plus
récentes de 20 modèles courants entrent dans la base, puis sont revérifiées au
bout de 4, 10, 21, 45 et 90 jours. Une annonce retirée en moins de 30 jours est
comptée comme vendue à son dernier prix. Dès 10 ventes rapides pour un modèle,
la cote est calée sur ces ventes (`collecte/calage.py`). Données sur la
branche `donnees`, dossier `suivi/`.
