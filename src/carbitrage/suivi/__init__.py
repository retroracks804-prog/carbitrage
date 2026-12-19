"""Base des véhicules vendus : suivi quotidien des annonces françaises jusqu'à leur retrait.

Chaque jour, les annonces françaises les plus récentes des modèles suivis
entrent dans la base. Chacune est revérifiée au bout de 4, 10, 21, 45 et 90
jours : tant qu'elle est en ligne, on note son prix (et ses baisses) ; dès
qu'elle disparaît, elle passe dans les « retirées », avec son dernier prix et
sa durée en ligne. Une annonce retirée vite, à un prix stable, est très
probablement vendue à ce prix : c'est le plus proche d'un prix de transaction.

Limite connue : une annonce peut aussi disparaître sans vente (vendeur qui
renonce ou passe sur un autre site). Le calage n'utilise donc que les
retraits rapides, et des médianes, peu sensibles à quelques cas.
"""

from .base import CONTROLES_JOURS, Suivi, verifier

__all__ = ["CONTROLES_JOURS", "Suivi", "verifier"]
