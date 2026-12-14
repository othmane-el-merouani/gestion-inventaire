# Gestion d'Inventaire - Boutique

A lightweight desktop inventory and point-of-sale management application for a small retail boutique, built with Python, Tkinter, and SQLite.

## Features

- **Demo Authentication:** Local login screen (`login.py`) that verifies credentials with a salted `PBKDF2-HMAC-SHA256` hash and transitions directly into the main window in a single process.
- **Product CRUD:** Add, edit, and delete products with name, reference code, category, stock quantity, selling price, and purchase price (`prix_achat`).
- **Live Search & Category Filtering:** Case-insensitive live search by product name or code, combined with a category dropdown filter.
- **Stock Alerts & Status Badges:** Table rows display clear status badges (`✅ OK`, `⚠️ Faible`, `❌ Rupture`) with semantic row colors, alongside a top KPI dashboard and startup low/out-of-stock notification popup.
- **Dashboard Summary Cards:** Top summary cards dynamically track total stock value, realized sales profit (`MAD`), and low/out-of-stock alert counts.
- **Sales & Real Profit Snapshot:** Record sales that validate available stock, decrement product quantities, snapshot both selling price and purchase price per sale, and calculate realized profit in `MAD`.
- **Inventory Summary & Sales History:** View total stock counts, inventory valuation (sale vs. purchase value), realized profit, and a newest-first sales history modal.
- **CSV Exports:** Export filtered inventory products or recorded sales history to UTF-8 CSV files.

## Tech Stack

- **Language:** Python 3.10+
- **GUI:** Tkinter styled with `ttkbootstrap` (`cosmo` light theme, MIT license)
- **Database:** SQLite (`sqlite3`, created automatically on first run)
- **Testing:** `unittest` with isolated in-memory SQLite databases

## Project Structure

```text
gestion_inventaire/
├── app.py                  # Tkinter main window, dialogs, and UI event handlers
├── database.py             # SQLite connection, schema migration, validation, and queries
├── login.py                # Salted PBKDF2 login screen and app launcher
├── seed_demo.py            # CLI script to seed fictional demo products and sales
├── requirements.txt        # Minimum Python version and dependency notes
├── .gitignore              # Excludes local DBs, CSV exports, caches, and IDE files
├── docs/
│   └── screenshots/        # Screenshots referenced below
└── tests/
    ├── test_database.py    # In-memory SQLite unit tests for CRUD, sales, profit, and validation
    ├── test_login.py       # Unit tests for PBKDF2 hashing and credential verification
    └── test_seed_demo.py   # Unit tests for demo seeding and --reset protection
```

## How to Run

1. Install dependencies before the first run (`ttkbootstrap`, MIT license):

   ```powershell
   pip install -r requirements.txt
   ```

2. *(Optional)* Seed a fresh database with fictional boutique products and sample sales:

   ```powershell
   python seed_demo.py
   ```

   If `inventaire.db` already contains products, `seed_demo.py` refuses to overwrite it unless you explicitly pass `--reset`:

   ```powershell
   python seed_demo.py --reset
   ```

3. Start the application:

   ```powershell
   python login.py
   ```

   *(If `inventaire.db` does not exist yet, it is created automatically on startup.)*

## Demo Login (Demo-Only)

For portfolio evaluation, use the built-in demo account:

- **Username:** `admin`
- **Password:** `admin123`

> **Note:** This account is **demo-only** and intended strictly for local evaluation. The plaintext password is not stored in `login.py`; it is verified against a randomly salted `PBKDF2-HMAC-SHA256` hash (200,000 iterations) using `hmac.compare_digest`.

## How to Run Tests

Run the full unit test suite (all database tests use in-memory or temporary SQLite databases and never touch `inventaire.db`):

```powershell
python -m unittest discover -s tests -v
```

## Design Decisions

- **Validation in the data layer:** `database.py` validates required fields, numeric types, non-negative quantities/prices, unique product codes, and stock availability before committing, so rules hold regardless of whether calls originate from the GUI, `seed_demo.py`, or tests.
- **Price snapshot on each sale:** Each row in `sales` records both `prix_unitaire` (selling price) and `prix_achat` (purchase cost) at the time of the transaction (with automatic `ALTER TABLE` backfill for older databases), ensuring future price updates or product deletions never alter historical profit.
- **In-memory tests:** `database.py` accepts an optional `conn` or `db_path`, allowing `unittest` suites to exercise real SQLite behavior on `:memory:` connections without creating or modifying `inventaire.db`.

## Screenshots

### Login Screen
![Login Screen](docs/screenshots/login.png)

### Inventory Dashboard
![Inventory Dashboard](docs/screenshots/inventory.png)

### Add Product Dialog
![Add Product Dialog](docs/screenshots/add-product.png)

### Edit Product Dialog
![Edit Product Dialog](docs/screenshots/edit-product.png)

### Sell Product Dialog
![Sell Product Dialog](docs/screenshots/sell-product.png)

### Sales History
![Sales History](docs/screenshots/sales-history.png)

### Global Inventory & Profit Summary
![Global Inventory & Profit Summary](docs/screenshots/summary.png)
