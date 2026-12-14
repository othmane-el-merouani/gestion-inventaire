from pathlib import Path
import tempfile
import unittest

import database
import seed_demo


class TestSeedDemo(unittest.TestCase):
    """Unit tests for seed_demo.py using temporary database files."""

    def test_seed_demo_populates_fresh_db_and_refuses_overwrite_without_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test_inventaire.db"

            products_count, sales_count = seed_demo.seed_demo(db_path=db_path)
            self.assertEqual(products_count, 8)
            self.assertEqual(sales_count, 5)

            products = database.fetch_products(db_path=db_path)
            sales = database.fetch_sales(db_path=db_path)
            self.assertEqual(len(products), 8)
            self.assertEqual(len(sales), 5)

            # Verify mix of normal (>10), low (1..10), and out-of-stock (0)
            quantities = [row[4] for row in products]
            self.assertTrue(any(q == 0 for q in quantities))
            self.assertTrue(any(0 < q <= 10 for q in quantities))
            self.assertTrue(any(q > 10 for q in quantities))

            # Refuses to overwrite without --reset
            with self.assertRaises(RuntimeError):
                seed_demo.seed_demo(db_path=db_path, reset=False)

            # Explicit reset=True recreates clean demo dataset
            seed_demo.seed_demo(db_path=db_path, reset=True)
            self.assertEqual(len(database.fetch_products(db_path=db_path)), 8)
            self.assertEqual(len(database.fetch_sales(db_path=db_path)), 5)


if __name__ == "__main__":
    unittest.main()
