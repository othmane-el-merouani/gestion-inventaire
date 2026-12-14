from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import math
from pathlib import Path
import sqlite3
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "inventaire.db"


@contextmanager
def _managed_connection(
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> Iterator[sqlite3.Connection]:
    """Yield an active SQLite connection, closing it only if created here."""
    owns_conn = conn is None
    active_conn = sqlite3.connect(db_path) if owns_conn else conn
    try:
        yield active_conn
        active_conn.commit()
    except Exception:
        if owns_conn:
            active_conn.rollback()
        raise
    finally:
        if owns_conn:
            active_conn.close()


def _parse_non_negative_int(value: Any, field_label: str) -> int:
    """Validate and convert a value to a non-negative integer."""
    if isinstance(value, bool):
        raise ValueError(f"{field_label} doit être un nombre entier valide.")
    if isinstance(value, float) and not value.is_integer():
        raise ValueError(f"{field_label} doit être un nombre entier valide.")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_label} doit être un nombre entier valide.") from exc
    if parsed < 0:
        raise ValueError(f"{field_label} doit être positif ou nul.")
    return parsed


def _parse_non_negative_float(value: Any, field_label: str) -> float:
    """Validate and convert a value to a finite non-negative float."""
    if isinstance(value, bool):
        raise ValueError(f"{field_label} doit être un nombre valide.")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_label} doit être un nombre valide.") from exc
    if not math.isfinite(parsed):
        raise ValueError(f"{field_label} doit être un nombre valide.")
    if parsed < 0:
        raise ValueError(f"{field_label} doit être positif ou nul.")
    return parsed


def _validate_product_fields(
    nom: Any,
    code: Any,
    categorie: Any,
    quantite: Any,
    prix: Any,
    prix_achat: Any,
) -> tuple[str, str, str, int, float, float]:
    """Normalize and validate product attributes, raising ValueError on bad input."""
    if not isinstance(nom, str) or not nom.strip():
        raise ValueError("Le nom du produit est obligatoire.")

    nom_clean = nom.strip()
    code_clean = "" if code is None else str(code).strip()
    categorie_clean = "" if categorie is None else str(categorie).strip()
    quantite_val = _parse_non_negative_int(quantite, "La quantité")
    prix_val = _parse_non_negative_float(prix, "Le prix unitaire")
    prix_achat_val = _parse_non_negative_float(prix_achat, "Le prix d'achat")

    return nom_clean, code_clean, categorie_clean, quantite_val, prix_val, prix_achat_val


def _ensure_unique_code(
    cur: sqlite3.Cursor,
    code: str,
    exclude_product_id: int | None = None,
) -> None:
    """Reject duplicate non-empty product codes (case-insensitive)."""
    if not code:
        return

    if exclude_product_id is None:
        cur.execute(
            "SELECT id FROM products WHERE LOWER(code) = LOWER(?)",
            (code,),
        )
    else:
        cur.execute(
            "SELECT id FROM products WHERE LOWER(code) = LOWER(?) AND id != ?",
            (code, exclude_product_id),
        )

    if cur.fetchone() is not None:
        raise ValueError(f"Le code produit '{code}' existe déjà.")


def connect(
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> None:
    """Create the database file and required tables if they do not exist."""
    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                code TEXT,
                categorie TEXT,
                quantite INTEGER CHECK(quantite >= 0),
                prix REAL CHECK(prix >= 0),
                prix_achat REAL DEFAULT 0
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                produit_id INTEGER,
                nom TEXT,
                quantite INTEGER,
                prix_unitaire REAL,
                total REAL,
                date_vente TEXT,
                prix_achat REAL DEFAULT 0
            )
        """)

        cur.execute("PRAGMA table_info(sales)")
        sales_columns = {row[1] for row in cur.fetchall()}
        if "prix_achat" not in sales_columns:
            cur.execute("ALTER TABLE sales ADD COLUMN prix_achat REAL DEFAULT 0")
            cur.execute("""
                UPDATE sales
                SET prix_achat = COALESCE(
                    (SELECT p.prix_achat FROM products p WHERE p.id = sales.produit_id),
                    0
                )
            """)


def add_product(
    nom: str,
    code: str,
    categorie: str,
    quantite: Any,
    prix: Any,
    prix_achat: Any,
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> int:
    """Validate and insert a new product, returning its generated ID."""
    nom_clean, code_clean, cat_clean, qte_val, prix_val, achat_val = _validate_product_fields(
        nom, code, categorie, quantite, prix, prix_achat
    )

    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        _ensure_unique_code(cur, code_clean)
        cur.execute(
            """
            INSERT INTO products (nom, code, categorie, quantite, prix, prix_achat)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (nom_clean, code_clean, cat_clean, qte_val, prix_val, achat_val),
        )
        return int(cur.lastrowid)


def fetch_products(
    search_term: str = "",
    category: str = "",
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> list[tuple[Any, ...]]:
    """Return products, optionally filtered by name/code search term and category."""
    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        cur.execute("SELECT * FROM products")
        rows = cur.fetchall()

    term = search_term.strip().casefold()
    cat_filter = category.strip().casefold()
    if not term and not cat_filter:
        return rows

    filtered: list[tuple[Any, ...]] = []
    for row in rows:
        _, nom, code, cat, *_ = row
        nom_cf = (nom or "").casefold()
        code_cf = (code or "").casefold()
        cat_cf = (cat or "").casefold()

        matches_search = not term or term in nom_cf or term in code_cf
        matches_cat = not cat_filter or cat_cf == cat_filter
        if matches_search and matches_cat:
            filtered.append(row)
    return filtered


def fetch_categories(
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> list[str]:
    """Return sorted distinct non-empty product categories."""
    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        cur.execute(
            """
            SELECT DISTINCT categorie
            FROM products
            WHERE categorie IS NOT NULL AND TRIM(categorie) != ''
            ORDER BY categorie
            """
        )
        return [row[0] for row in cur.fetchall()]


def update_product(
    product_id: int,
    nom: str,
    code: str,
    categorie: str,
    quantite: Any,
    prix: Any,
    prix_achat: Any,
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> None:
    """Validate and update an existing product identified by product_id."""
    nom_clean, code_clean, cat_clean, qte_val, prix_val, achat_val = _validate_product_fields(
        nom, code, categorie, quantite, prix, prix_achat
    )

    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        cur.execute("SELECT id FROM products WHERE id = ?", (product_id,))
        if cur.fetchone() is None:
            raise ValueError("Produit introuvable.")

        _ensure_unique_code(cur, code_clean, exclude_product_id=product_id)
        cur.execute(
            """
            UPDATE products
            SET nom = ?, code = ?, categorie = ?, quantite = ?, prix = ?, prix_achat = ?
            WHERE id = ?
            """,
            (nom_clean, code_clean, cat_clean, qte_val, prix_val, achat_val, product_id),
        )


def delete_product(
    product_id: int,
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> None:
    """Delete a product from the database by its ID."""
    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        cur.execute("DELETE FROM products WHERE id = ?", (product_id,))


def get_prix_achat(
    product_id: int,
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> float:
    """Return the purchase price of a product, or 0 if not found."""
    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        cur.execute("SELECT prix_achat FROM products WHERE id = ?", (product_id,))
        result = cur.fetchone()
        return float(result[0]) if result and result[0] is not None else 0.0


def log_sale(
    produit_id: int,
    nom: str,
    quantite: Any,
    prix_unitaire: Any,
    prix_achat: Any = None,
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> int:
    """Insert a sale entry into the sales table (snapshotting purchase price) and return its ID."""
    qte_val = _parse_non_negative_int(quantite, "La quantité vendue")
    if qte_val <= 0:
        raise ValueError("La quantité vendue doit être supérieure à zéro.")
    prix_val = _parse_non_negative_float(prix_unitaire, "Le prix unitaire")
    total = qte_val * prix_val
    date_vente = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        if prix_achat is None:
            cur.execute("SELECT prix_achat FROM products WHERE id = ?", (produit_id,))
            row = cur.fetchone()
            achat_val = float(row[0]) if row and row[0] is not None else 0.0
        else:
            achat_val = _parse_non_negative_float(prix_achat, "Le prix d'achat")

        cur.execute(
            """
            INSERT INTO sales (produit_id, nom, quantite, prix_unitaire, total, date_vente, prix_achat)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (produit_id, nom, qte_val, prix_val, total, date_vente, achat_val),
        )
        return int(cur.lastrowid)


def sell_product(
    product_id: int,
    quantity: Any,
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    """Validate stock, decrement product quantity, and record a sale transaction."""
    qty_sold = _parse_non_negative_int(quantity, "La quantité à vendre")
    if qty_sold <= 0:
        raise ValueError("La quantité à vendre doit être supérieure à zéro.")

    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        cur.execute(
            "SELECT nom, quantite, prix, prix_achat FROM products WHERE id = ?",
            (product_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise ValueError("Produit introuvable.")

        nom, current_qty, unit_price, raw_purchase_price = row
        if qty_sold > current_qty:
            raise ValueError("Stock insuffisant pour effectuer cette vente.")

        new_qty = current_qty - qty_sold
        unit_price_val = float(unit_price)
        purchase_price_val = float(raw_purchase_price) if raw_purchase_price is not None else 0.0
        total = qty_sold * unit_price_val
        date_vente = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cur.execute(
            "UPDATE products SET quantite = ? WHERE id = ?",
            (new_qty, product_id),
        )
        cur.execute(
            """
            INSERT INTO sales (produit_id, nom, quantite, prix_unitaire, total, date_vente, prix_achat)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (product_id, nom, qty_sold, unit_price_val, total, date_vente, purchase_price_val),
        )
        return {
            "sale_id": int(cur.lastrowid),
            "product_id": product_id,
            "nom": nom,
            "quantite": qty_sold,
            "prix_unitaire": unit_price_val,
            "prix_achat": purchase_price_val,
            "total": total,
            "new_stock": new_qty,
            "date_vente": date_vente,
        }


def fetch_sales(
    descending: bool = True,
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> list[tuple[Any, ...]]:
    """Return recorded sales ordered by date (newest first by default)."""
    order_clause = "ORDER BY date_vente DESC, id DESC" if descending else "ORDER BY id ASC"
    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        cur.execute(f"SELECT * FROM sales {order_clause}")
        return cur.fetchall()


def get_inventory_summary(
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> dict[str, float | int]:
    """Compute global stock quantity, inventory values, and realized sales profit."""
    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        cur.execute("SELECT quantite, prix, prix_achat FROM products")
        products = cur.fetchall()

        total_qte = sum(prod[0] for prod in products)
        total_valeur_vente = sum(prod[0] * prod[1] for prod in products)
        total_valeur_achat = sum(prod[0] * prod[2] for prod in products)

        cur.execute("SELECT quantite, prix_unitaire, COALESCE(prix_achat, 0) FROM sales")
        sales = cur.fetchall()

        profit_reel = sum(
            (float(prix_vente) - float(prix_achat)) * int(qte)
            for qte, prix_vente, prix_achat in sales
        )

        return {
            "total_quantity": total_qte,
            "total_sale_value": total_valeur_vente,
            "total_purchase_value": total_valeur_achat,
            "real_profit": profit_reel,
        }


def clear_database(
    db_path: Path | str = DEFAULT_DB_PATH,
    conn: sqlite3.Connection | None = None,
) -> None:
    """Delete all products and sales rows and reset AUTOINCREMENT counters."""
    with _managed_connection(db_path=db_path, conn=conn) as active_conn:
        cur = active_conn.cursor()
        cur.execute("DELETE FROM sales")
        cur.execute("DELETE FROM products")
        cur.execute("DELETE FROM sqlite_sequence WHERE name IN ('products', 'sales')")
