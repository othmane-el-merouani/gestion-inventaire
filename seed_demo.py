from __future__ import annotations

import argparse
from pathlib import Path
import sys

import database

DEMO_PRODUCTS = [
    # (nom, code, categorie, quantite_initiale, prix_vente, prix_achat)
    ("Sac à main Étoile", "MAR-001", "Maroquinerie", 20, 420.0, 260.0),
    ("Portefeuille Compact Nova", "MAR-002", "Maroquinerie", 9, 180.0, 105.0),
    ("Écharpe Laine Nordique", "ACC-001", "Accessoires", 25, 150.0, 85.0),
    ("Lunettes Soleil Riviera", "ACC-002", "Accessoires", 6, 290.0, 165.0),
    ("Ceinture Cuir Atelier", "ACC-003", "Accessoires", 0, 210.0, 120.0),
    ("Montre Classique Horizon", "HOR-001", "Horlogerie", 14, 650.0, 410.0),
    ("Bougie Parfumée Cèdre", "MAI-001", "Maison", 32, 95.0, 45.0),
    ("Lampe Bureau Laiton", "MAI-002", "Maison", 5, 520.0, 340.0),
]

# Sample sales referencing product codes from DEMO_PRODUCTS: (code, quantity_sold)
DEMO_SALES = [
    ("MAR-001", 2),   # 20 -> 18 (stock OK)
    ("ACC-001", 3),   # 25 -> 22 (stock OK)
    ("HOR-001", 2),   # 14 -> 12 (stock OK)
    ("MAR-002", 2),   # 9 -> 7 (low stock)
    ("MAI-001", 4),   # 32 -> 28 (stock OK)
]


def seed_demo(
    db_path: Path | str = database.DEFAULT_DB_PATH,
    reset: bool = False,
) -> tuple[int, int]:
    """Populate a fresh SQLite database with fictional boutique products and sample sales."""
    database.connect(db_path=db_path)

    existing = database.fetch_products(db_path=db_path)
    if existing:
        if not reset:
            raise RuntimeError(
                "La base de données contient déjà des produits. "
                "Utilisez --reset pour la réinitialiser avec les données de démonstration."
            )
        database.clear_database(db_path=db_path)

    id_by_code: dict[str, int] = {}
    for nom, code, categorie, quantite, prix, prix_achat in DEMO_PRODUCTS:
        product_id = database.add_product(
            nom, code, categorie, quantite, prix, prix_achat, db_path=db_path
        )
        id_by_code[code] = product_id

    for code, qty_sold in DEMO_SALES:
        database.sell_product(id_by_code[code], qty_sold, db_path=db_path)

    return len(DEMO_PRODUCTS), len(DEMO_SALES)


def main() -> int:
    """CLI entry point for seeding demo inventory and sales data."""
    parser = argparse.ArgumentParser(
        description="Initialise une base de données de démonstration avec des produits fictifs."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Efface les données existantes avant d'insérer les données de démonstration.",
    )
    args = parser.parse_args()

    try:
        products_count, sales_count = seed_demo(reset=args.reset)
    except RuntimeError as exc:
        print(f"Refusé : {exc}", file=sys.stderr)
        return 1

    print(
        f"Base de démonstration prête : {products_count} produits et {sales_count} ventes insérés."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
