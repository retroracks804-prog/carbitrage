"""Conseil d'enchère : prix maximum à enchérir sur un lot pour garder une marge visée.

Le marchand décrit le lot (modèle, année, kilométrage, carburant, boîte...) et
les frais de la salle ; la revente est estimée par la cote du modèle, puis le
prix d'adjudication maximum est déduit de la marge visée.
"""

from .calcul import FraisSalle, enchere_max
from .lot import Lot, conseiller

__all__ = ["FraisSalle", "Lot", "conseiller", "enchere_max"]
