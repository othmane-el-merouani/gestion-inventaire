import sqlite3
import unittest

import database


class TestDatabase(unittest.TestCase):
    """Unit tests for database.py using an isolated in-memory SQLite database."""

    def setUp(self) -> None:
        self.conn = sqlite3.connect(":memory:")
        database.connect(conn=self.conn)

    def tearDown(self) -> None:
        self.conn.close()

    def test_connect_creates_tables(self) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('products', 'sales')"
        )
        tables = {row[0] for row in cur.fetchall()}
        self.assertEqual(tables, {"products", "sales"})

        cur.execute("PRAGMA table_info(sales)")
        sales_columns = {row[1] for row in cur.fetchall()}
        self.assertIn("prix_achat", sales_columns)

    def test_product_crud(self) -> None:
        product_id = database.add_product(
            "Clavier Mécanique", "KB-001", "Informatique", 15, 450.0, 300.0, conn=self.conn
        )
        products = database.fetch_products(conn=self.conn)
        self.assertEqual(len(products), 1)
        self.assertEqual(
            products[0],
            (product_id, "Clavier Mécanique", "KB-001", "Informatique", 15, 450.0, 300.0),
        )
        self.assertEqual(database.get_prix_achat(product_id, conn=self.conn), 300.0)

        database.update_product(
            product_id,
            "Clavier Mécanique RGB",
            "KB-001",
            "Périphériques",
            20,
            490.0,
            310.0,
            conn=self.conn,
        )
        updated = database.fetch_products(conn=self.conn)[0]
        self.assertEqual(
            updated,
            (product_id, "Clavier Mécanique RGB", "KB-001", "Périphériques", 20, 490.0, 310.0),
        )

        database.delete_product(product_id, conn=self.conn)
        self.assertEqual(database.fetch_products(conn=self.conn), [])
        self.assertEqual(database.get_prix_achat(product_id, conn=self.conn), 0.0)

    def test_sell_product_decrements_stock_and_logs_sale(self) -> None:
        product_id = database.add_product(
            "Souris Optique", "MS-100", "Informatique", 12, 120.0, 70.0, conn=self.conn
        )

        sale = database.sell_product(product_id, 4, conn=self.conn)
        self.assertEqual(sale["new_stock"], 8)
        self.assertEqual(sale["total"], 480.0)
        self.assertEqual(sale["prix_unitaire"], 120.0)

        products = database.fetch_products(conn=self.conn)
        self.assertEqual(products[0][4], 8)

        sales = database.fetch_sales(conn=self.conn)
        self.assertEqual(len(sales), 1)
        self.assertEqual(sales[0][1:6], (product_id, "Souris Optique", 4, 120.0, 480.0))

    def test_inventory_summary_and_profit_calculation(self) -> None:
        p1 = database.add_product("Casque Audio", "HD-01", "Audio", 10, 200.0, 120.0, conn=self.conn)
        p2 = database.add_product("Tapis Souris", "MP-02", "Accessoires", 5, 50.0, 20.0, conn=self.conn)

        database.sell_product(p1, 2, conn=self.conn)  # profit: (200 - 120) * 2 = 160
        database.sell_product(p2, 3, conn=self.conn)  # profit: (50 - 20) * 3 = 90

        summary = database.get_inventory_summary(conn=self.conn)
        # Remaining stock: 8 * 200 + 2 * 50 = 1700 (sale), 8 * 120 + 2 * 20 = 1000 (purchase)
        self.assertEqual(summary["total_quantity"], 10)
        self.assertAlmostEqual(summary["total_sale_value"], 1700.0)
        self.assertAlmostEqual(summary["total_purchase_value"], 1000.0)
        self.assertAlmostEqual(summary["real_profit"], 250.0)

    def test_recorded_sale_keeps_prices_and_profit_after_price_changes_and_delete(self) -> None:
        product_id = database.add_product(
            "Écran 24 pouces", "MON-24", "Informatique", 10, 1500.0, 1000.0, conn=self.conn
        )

        # Sale made at prix=1500.0, prix_achat=1000.0 -> profit = (1500 - 1000) * 2 = 1000.0
        sale = database.sell_product(product_id, 2, conn=self.conn)
        self.assertEqual(sale["prix_achat"], 1000.0)

        # Edit both sale price and purchase price in products
        database.update_product(
            product_id, "Écran 24 pouces", "MON-24", "Informatique", 8, 1900.0, 1300.0, conn=self.conn
        )

        sales = database.fetch_sales(conn=self.conn)
        self.assertEqual(sales[0][4], 1500.0)
        self.assertEqual(sales[0][5], 3000.0)
        self.assertEqual(sales[0][7], 1000.0)
        self.assertAlmostEqual(database.get_inventory_summary(conn=self.conn)["real_profit"], 1000.0)

        # Delete the product completely; historical profit must remain unchanged
        database.delete_product(product_id, conn=self.conn)
        self.assertAlmostEqual(database.get_inventory_summary(conn=self.conn)["real_profit"], 1000.0)

    def test_log_sale_snapshots_product_purchase_price(self) -> None:
        product_id = database.add_product(
            "Webcam HD", "WC-01", "Informatique", 6, 350.0, 200.0, conn=self.conn
        )
        database.log_sale(product_id, "Webcam HD", 2, 350.0, conn=self.conn)

        database.update_product(
            product_id, "Webcam HD", "WC-01", "Informatique", 4, 420.0, 280.0, conn=self.conn
        )
        sales = database.fetch_sales(conn=self.conn)
        self.assertEqual(sales[0][4], 350.0)
        self.assertEqual(sales[0][7], 200.0)
        self.assertAlmostEqual(database.get_inventory_summary(conn=self.conn)["real_profit"], 300.0)

    def test_connect_migrates_old_sales_schema_and_backfills_prix_achat(self) -> None:
        old_conn = sqlite3.connect(":memory:")
        try:
            cur = old_conn.cursor()
            cur.execute("""
                CREATE TABLE products (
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
                CREATE TABLE sales (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    produit_id INTEGER,
                    nom TEXT,
                    quantite INTEGER,
                    prix_unitaire REAL,
                    total REAL,
                    date_vente TEXT
                )
            """)
            cur.execute(
                "INSERT INTO products (id, nom, code, categorie, quantite, prix, prix_achat) "
                "VALUES (1, 'Imprimante', 'IMP-01', 'Bureau', 5, 800.0, 550.0)"
            )
            cur.execute(
                "INSERT INTO sales (produit_id, nom, quantite, prix_unitaire, total, date_vente) "
                "VALUES (1, 'Imprimante', 2, 800.0, 1600.0, '2026-01-10 10:00:00')"
            )
            cur.execute(
                "INSERT INTO sales (produit_id, nom, quantite, prix_unitaire, total, date_vente) "
                "VALUES (999, 'Produit Supprimé', 1, 50.0, 50.0, '2026-01-11 11:00:00')"
            )
            old_conn.commit()

            database.connect(conn=old_conn)

            cur.execute("PRAGMA table_info(sales)")
            columns = {row[1] for row in cur.fetchall()}
            self.assertIn("prix_achat", columns)

            cur.execute("SELECT produit_id, prix_achat FROM sales ORDER BY id ASC")
            self.assertEqual(cur.fetchall(), [(1, 550.0), (999, 0.0)])
            self.assertAlmostEqual(
                database.get_inventory_summary(conn=old_conn)["real_profit"],
                (800.0 - 550.0) * 2 + (50.0 - 0.0) * 1,
            )

            # Subsequent product updates and connect() calls must not overwrite migrated snapshots
            database.update_product(
                1, "Imprimante", "IMP-01", "Bureau", 5, 900.0, 700.0, conn=old_conn
            )
            database.connect(conn=old_conn)
            cur.execute("SELECT produit_id, prix_achat FROM sales ORDER BY id ASC")
            self.assertEqual(cur.fetchall(), [(1, 550.0), (999, 0.0)])
        finally:
            old_conn.close()

    def test_validation_errors(self) -> None:
        # Empty product name
        with self.assertRaises(ValueError):
            database.add_product("   ", "CD-01", "Cat", 5, 10.0, 5.0, conn=self.conn)

        # Negative quantity or prices
        with self.assertRaises(ValueError):
            database.add_product("Produit A", "CD-01", "Cat", -1, 10.0, 5.0, conn=self.conn)
        with self.assertRaises(ValueError):
            database.add_product("Produit A", "CD-01", "Cat", 1, -10.0, 5.0, conn=self.conn)
        with self.assertRaises(ValueError):
            database.add_product("Produit A", "CD-01", "Cat", 1, 10.0, -5.0, conn=self.conn)

        # Non-integer / invalid numeric inputs
        with self.assertRaises(ValueError):
            database.add_product("Produit A", "CD-01", "Cat", "abc", 10.0, 5.0, conn=self.conn)
        with self.assertRaises(ValueError):
            database.add_product("Produit A", "CD-01", "Cat", 1.5, 10.0, 5.0, conn=self.conn)

        # Unique non-empty product code (case-insensitive)
        pid1 = database.add_product("Produit A", "REF-01", "Cat", 5, 20.0, 10.0, conn=self.conn)
        with self.assertRaises(ValueError):
            database.add_product("Produit B", "ref-01", "Cat", 3, 15.0, 8.0, conn=self.conn)

        # Updating same product with its own code succeeds; colliding with another fails
        database.update_product(pid1, "Produit A2", "REF-01", "Cat", 5, 20.0, 10.0, conn=self.conn)
        pid2 = database.add_product("Produit B", "REF-02", "Cat", 3, 15.0, 8.0, conn=self.conn)
        with self.assertRaises(ValueError):
            database.update_product(pid2, "Produit B", "REF-01", "Cat", 3, 15.0, 8.0, conn=self.conn)

        # Sale validation errors: zero, negative, or larger than stock
        with self.assertRaises(ValueError):
            database.sell_product(pid1, 0, conn=self.conn)
        with self.assertRaises(ValueError):
            database.sell_product(pid1, -2, conn=self.conn)
        with self.assertRaises(ValueError):
            database.sell_product(pid1, 6, conn=self.conn)

    def test_fetch_products_filtering_and_categories(self) -> None:
        database.add_product("Écran 24 pouces", "MON-24", "Informatique", 5, 1500.0, 1000.0, conn=self.conn)
        database.add_product("Clavier Sans Fil", "KB-10", "Informatique", 12, 300.0, 180.0, conn=self.conn)
        database.add_product("Chaise Bureau", "CHR-01", "Mobilier", 4, 950.0, 600.0, conn=self.conn)
        database.add_product("Câble HDMI", "", "", 20, 60.0, 25.0, conn=self.conn)

        # Case-insensitive search by name (including accented characters)
        by_name = database.fetch_products(search_term="écran", conn=self.conn)
        self.assertEqual([row[1] for row in by_name], ["Écran 24 pouces"])

        # Case-insensitive search by code
        by_code = database.fetch_products(search_term="kb-10", conn=self.conn)
        self.assertEqual([row[1] for row in by_code], ["Clavier Sans Fil"])

        # Whitespace around search term is ignored
        by_trimmed = database.fetch_products(search_term="  chr-01  ", conn=self.conn)
        self.assertEqual([row[1] for row in by_trimmed], ["Chaise Bureau"])

        # Combined search + category filter
        combined = database.fetch_products(
            search_term="24", category="Informatique", conn=self.conn
        )
        self.assertEqual([row[1] for row in combined], ["Écran 24 pouces"])

        no_match = database.fetch_products(
            search_term="24", category="Mobilier", conn=self.conn
        )
        self.assertEqual(no_match, [])

        # Category filter alone
        by_cat = database.fetch_products(category="informatique", conn=self.conn)
        self.assertEqual({row[1] for row in by_cat}, {"Écran 24 pouces", "Clavier Sans Fil"})

        # Clearing search and category restores all products
        all_rows = database.fetch_products(search_term="", category="", conn=self.conn)
        self.assertEqual(len(all_rows), 4)

        # Distinct sorted non-empty categories
        self.assertEqual(database.fetch_categories(conn=self.conn), ["Informatique", "Mobilier"])

    def test_in_memory_tests_never_modify_disk_database(self) -> None:
        disk_before = database.DEFAULT_DB_PATH.read_bytes() if database.DEFAULT_DB_PATH.exists() else None
        pid = database.add_product("Test Isolation", "ISO-1", "Test", 4, 25.0, 10.0, conn=self.conn)
        database.sell_product(pid, 1, conn=self.conn)
        disk_after = database.DEFAULT_DB_PATH.read_bytes() if database.DEFAULT_DB_PATH.exists() else None
        self.assertEqual(disk_before, disk_after)


if __name__ == "__main__":
    unittest.main()
