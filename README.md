# Carbitrage

Outil de sourcing européen de véhicules d'occasion pour marchands VO : il cherche
les véhicules à racheter en Europe et calcule la marge nette de revente en France.

Ce dépôt contient pour l'instant le **moteur de calcul de marge**.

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

Les barèmes (taux, forfaits transport, carte grise, malus) sont dans
`parametres/exemple.json`. **Ils sont provisoires et illustratifs** : il faut y
mettre les valeurs officielles en vigueur avant toute utilisation réelle.

## Utilisation

```bash
pip install -e ".[dev]"
python -m pytest
python -m carbitrage.marge exemples/golf_allemagne.json --date 2026-12-17
python -m carbitrage.marge exemples/golf_allemagne.json --transport 650
```

## Reste à faire

- Barèmes officiels : malus CO2 de l'année, malus au poids, tarifs de carte grise par région.
- Droits de douane selon l'origine du véhicule (accords préférentiels).
- Taux de change mis à jour automatiquement.
