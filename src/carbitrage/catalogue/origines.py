"""Origine de chaque marque (noms tels qu'AutoScout24 les écrit)."""

from __future__ import annotations

import unicodedata

ORIGINES: dict[str, tuple[str, list[str]]] = {
    "francaise": ("Françaises", ["Renault", "Peugeot", "Citroen", "DS Automobiles", "Dacia", "Alpine", "Bugatti"]),
    "allemande": ("Allemandes", ["Volkswagen", "Mercedes-Benz", "BMW", "Audi", "Opel", "Porsche", "smart",
                                 "Maybach", "Alpina", "MAN"]),
    "americaine": ("Américaines", ["Ford", "Chevrolet", "Dodge", "Jeep", "Tesla", "Cadillac", "Chrysler", "RAM",
                                   "GMC", "Lincoln", "Buick", "Corvette", "Hummer", "Pontiac", "Lucid", "Fisker",
                                   "Rivian", "Harley-Davidson", "Indian"]),
    "italienne": ("Italiennes", ["Fiat", "Alfa Romeo", "Abarth", "Lancia", "Maserati", "Ferrari", "Lamborghini",
                                 "Iveco", "Ducati", "Aprilia", "Moto Guzzi", "MV Agusta", "Piaggio", "Vespa",
                                 "Benelli"]),
    "britannique": ("Britanniques", ["Land Rover", "Jaguar", "MINI", "Bentley", "Rolls-Royce", "Aston Martin",
                                     "Lotus", "McLaren", "Triumph", "LEVC"]),
    "japonaise": ("Japonaises", ["Toyota", "Lexus", "Nissan", "Honda", "Mazda", "Mitsubishi", "Suzuki", "Subaru",
                                 "Infiniti", "Isuzu", "Yamaha", "Kawasaki"]),
    "coreenne": ("Coréennes", ["Hyundai", "Kia", "SsangYong", "KGM", "Genesis"]),
    "nordique": ("Suédoises", ["Volvo", "Polestar", "Saab", "Husqvarna"]),
    "espagnole": ("Espagnoles et tchèques", ["Seat", "Cupra", "Skoda"]),
    "autre_europe": ("Autrichiennes et autres", ["KTM", "Royal Enfield", "CFMOTO"]),
    "chinoise": ("Chinoises", ["BYD", "MG", "Lynk & Co", "Aiways", "NIO", "XPENG", "Leapmotor", "Omoda", "Jaecoo",
                               "ORA", "Great Wall", "DFSK", "Zeekr", "Xiaomi", "Maxus", "Voyah", "Dongfeng"]),
}


def _cle(nom: str) -> str:
    return unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower().replace(" ", "").replace("-", "")


_PAR_MARQUE = {_cle(m): o for o, (_, marques) in ORIGINES.items() for m in marques}


def origine_de(marque: str) -> str | None:
    """« Citroën » ou « Citroen » -> « francaise » ; None pour une marque non classée."""
    return _PAR_MARQUE.get(_cle(marque))
