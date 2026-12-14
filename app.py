import csv
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import database

APP_TITLE = "📦 Gestion d'Inventaire - Boutique"
MAIN_GEOMETRY = "1000x680"
PRODUCT_FORM_GEOMETRY = "400x350"
SUMMARY_GEOMETRY = "350x240"
SELL_GEOMETRY = "350x220"
SALES_HISTORY_GEOMETRY = "800x400"

BG_COLOR = "#f2f4f7"
HEADING_BG_COLOR = "#007acc"
HEADING_FG_COLOR = "white"
PROFIT_FG_COLOR = "#155724"
LOW_BG_COLOR = "#fff3cd"
CRITICAL_BG_COLOR = "#f8d7da"
OK_BG_COLOR = "#d4edda"

CURRENCY = "MAD"
OUT_OF_STOCK_THRESHOLD = 0
LOW_STOCK_THRESHOLD = 10
EMPTY_TABLE_TAG = "empty"

PRODUCT_FORM_LABELS = [
    "Nom du produit *",
    "Code (référence)",
    "Catégorie",
    "Quantité",
    "Prix unitaire (vente)",
    "Prix d'achat",
]
PRODUCT_CSV_HEADERS = ["ID", "Nom", "Code", "Catégorie", "Quantité", "Prix", "Valeur Totale"]
SALES_CSV_HEADERS = ["ID", "ID Produit", "Nom", "Quantité", "Prix Unitaire", "Total", "Date Vente"]
SALES_HISTORY_COLUMNS = ("id", "produit_id", "nom", "quantite", "prix_unitaire", "total", "date_vente")
SALES_HISTORY_HEADINGS = ["ID", "ID Produit", "Nom", "Quantité", "Prix U", "Total", "Date"]


def _write_csv(file_path: str, headers: list[str], rows: list[tuple | list]) -> None:
    """Write rows to a UTF-8 CSV file with the given column headers."""
    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        for row in rows:
            writer.writerow(row)


def launch_app(root: tk.Tk | None = None, start_mainloop: bool = True) -> tk.Tk:
    """Initialize the database and configure the main Tkinter inventory window."""
    database.connect()

    if root is None:
        root = tk.Tk()

    def on_close() -> None:
        root.quit()
        root.destroy()

    root.title(APP_TITLE)
    root.geometry(MAIN_GEOMETRY)
    root.resizable(True, True)
    root.configure(bg=BG_COLOR)
    root.protocol("WM_DELETE_WINDOW", on_close)

    # === Style ===
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", rowheight=28, font=("Segoe UI", 10))
    style.configure(
        "Treeview.Heading",
        font=("Segoe UI", 11, "bold"),
        background=HEADING_BG_COLOR,
        foreground=HEADING_FG_COLOR,
    )
    style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=6)
    style.configure("TLabel", background=BG_COLOR, font=("Segoe UI", 10))

    def get_selected_product() -> tuple | None:
        """Return the selected product values, ignoring empty placeholder rows."""
        selected = tree.selection()
        if not selected:
            return None
        if EMPTY_TABLE_TAG in tree.item(selected[0], "tags"):
            return None
        return tuple(tree.item(selected[0])["values"])

    def load_products() -> None:
        """Reload products from the database using current search and category filters."""
        search_term = search_var.get()
        selected_cat = category_combo.get()

        tree.delete(*tree.get_children())
        total = low = critical = ok = 0
        empty = True

        for prod in database.fetch_products(search_term=search_term, category=selected_cat):
            pid, nom, code, cat, qte, prix, _ = prod
            code_str = code or ""
            cat_str = cat or ""
            valeur = qte * prix

            if qte == OUT_OF_STOCK_THRESHOLD:
                tag = "critical"
                critical += 1
            elif qte <= LOW_STOCK_THRESHOLD:
                tag = "low"
                low += 1
            else:
                tag = "ok"
                ok += 1

            total += 1
            empty = False
            tree.insert(
                "",
                "end",
                values=(pid, nom, code_str, cat_str, qte, f"{prix:.2f}", f"{valeur:.2f}"),
                tags=(tag,),
            )

        category_combo["values"] = [""] + database.fetch_categories()

        if empty:
            tree.insert(
                "",
                "end",
                values=("", "Aucun produit trouvé", "", "", "", "", ""),
                tags=(EMPTY_TABLE_TAG,),
            )

        label_total.config(text=f"Total produits : {total}")
        label_low.config(text=f"Stock faible : {low}")
        label_critical.config(text=f"Rupture : {critical}")
        label_ok.config(text=f"Stock OK : {ok}")
        stock_alert_label.config(text=f"🔔 Alertes stock : {low + critical}")

    def open_product_modal(
        title: str,
        button_text: str,
        success_message: str,
        on_submit,
        initial_values: list | None = None,
    ) -> None:
        """Open a modal form window for adding or editing a product."""
        win = tk.Toplevel(root)
        win.title(title)
        win.geometry(PRODUCT_FORM_GEOMETRY)
        win.resizable(True, True)
        win.configure(bg=BG_COLOR)
        win.grab_set()

        form = ttk.Frame(win, padding=10)
        form.pack(pady=10, fill="both", expand=True)

        entries = []
        for i, label in enumerate(PRODUCT_FORM_LABELS):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", pady=6)
            entry = ttk.Entry(form, width=35)
            entry.grid(row=i, column=1, pady=6)
            if initial_values is not None:
                entry.insert(0, initial_values[i])
            entries.append(entry)

        entry_nom, entry_code, entry_cat, entry_qte, entry_prix, entry_achat = entries

        def save() -> None:
            nom = entry_nom.get().strip()
            code = entry_code.get().strip()
            cat = entry_cat.get().strip()

            try:
                qte = int(entry_qte.get().strip())
                prix = float(entry_prix.get().strip())
                prix_achat = float(entry_achat.get().strip())
            except ValueError:
                messagebox.showerror("Erreur", "Quantité et prix doivent être valides.")
                return

            if not nom:
                messagebox.showwarning("Champ requis", "Le nom du produit est obligatoire.")
                return
            if qte < 0 or prix < 0 or prix_achat < 0:
                messagebox.showwarning("Valeur invalide", "Quantité et prix doivent être positifs.")
                return

            try:
                on_submit(nom, code, cat, qte, prix, prix_achat)
            except ValueError as exc:
                messagebox.showerror("Erreur", str(exc))
                return

            win.destroy()
            load_products()
            messagebox.showinfo("Succès", success_message)

        for entry in entries:
            entry.bind("<Return>", lambda _event: save())
            entry.bind("<KP_Enter>", lambda _event: save())

        ttk.Button(win, text=button_text, command=save).pack(pady=10)
        entry_nom.focus_set()

    def open_add_window() -> None:
        """Open the modal window to create a new product."""
        open_product_modal(
            title="➕ Ajouter un Produit",
            button_text="💾 Enregistrer",
            success_message="Produit ajouté avec succès.",
            on_submit=database.add_product,
        )

    def open_edit_window() -> None:
        """Open the modal window to edit the currently selected product."""
        item = get_selected_product()
        if not item:
            messagebox.showwarning("Aucune sélection", "Veuillez sélectionner un produit à modifier.")
            return

        pid, nom, code, cat, qte, prix, _ = item
        prix_achat = database.get_prix_achat(pid)
        open_product_modal(
            title="✏️ Modifier le Produit",
            button_text="💾 Mettre à jour",
            success_message="Produit modifié avec succès.",
            on_submit=lambda n, c, ct, q, p, pa: database.update_product(pid, n, c, ct, q, p, pa),
            initial_values=[nom, code, cat, qte, prix, prix_achat],
        )

    def delete_selected_product() -> None:
        """Delete the currently selected product after user confirmation."""
        item = get_selected_product()
        if not item:
            messagebox.showwarning("Aucune sélection", "Veuillez sélectionner un produit à supprimer.")
            return

        pid, nom = item[0], item[1]
        if messagebox.askyesno("Confirmation", f"Supprimer le produit '{nom}' ?"):
            try:
                database.delete_product(pid)
            except ValueError as exc:
                messagebox.showerror("Erreur", str(exc))
                return
            load_products()
            messagebox.showinfo("Supprimé", f"Produit '{nom}' supprimé avec succès.")

    def show_inventory_summary() -> None:
        """Display global stock totals, inventory value, and realized profit."""
        summary = database.get_inventory_summary()

        win = tk.Toplevel(root)
        win.title("📊 Résumé")
        win.geometry(SUMMARY_GEOMETRY)
        win.resizable(False, False)
        win.grab_set()
        win.configure(bg=BG_COLOR)

        ttk.Label(win, text="Résumé Global", font=("Segoe UI", 12, "bold")).pack(pady=10)
        ttk.Label(win, text=f"Articles en stock : {summary['total_quantity']}").pack(pady=5)
        ttk.Label(
            win,
            text=f"Valeur de vente stock : {summary['total_sale_value']:.2f} {CURRENCY}",
        ).pack(pady=5)
        ttk.Label(
            win,
            text=f"Valeur d'achat stock : {summary['total_purchase_value']:.2f} {CURRENCY}",
        ).pack(pady=5)
        ttk.Label(
            win,
            text=f"💰 Profit RÉEL sur ventes : {summary['real_profit']:.2f} {CURRENCY}",
            foreground=PROFIT_FG_COLOR,
        ).pack(pady=5)
        ttk.Button(win, text="Fermer", command=win.destroy).pack(pady=10)

    def export_to_csv() -> None:
        """Export currently displayed products to a CSV file, excluding empty placeholders."""
        products = [
            tree.item(item)["values"]
            for item in tree.get_children()
            if EMPTY_TABLE_TAG not in tree.item(item, "tags")
        ]
        if not products:
            messagebox.showwarning("Vide", "Aucun produit à exporter.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")]
        )
        if file_path:
            _write_csv(file_path, PRODUCT_CSV_HEADERS, products)
            messagebox.showinfo("Exporté", f"Fichier enregistré dans :\n{file_path}")

    def open_sell_window() -> None:
        """Open a modal window to sell units of the selected product."""
        item = get_selected_product()
        if not item:
            messagebox.showwarning("Sélection requise", "Veuillez sélectionner un produit à vendre.")
            return

        pid, nom, _, _, qte, _, _ = item

        win = tk.Toplevel(root)
        win.title(f"Vente - {nom}")
        win.geometry(SELL_GEOMETRY)
        win.resizable(False, False)
        win.configure(bg=BG_COLOR)
        win.grab_set()

        ttk.Label(win, text=f"Produit : {nom}").pack(pady=10)
        ttk.Label(win, text=f"Stock actuel : {qte}").pack(pady=5)

        ttk.Label(win, text="Quantité à vendre :").pack(pady=(15, 5))
        qty_entry = ttk.Entry(win, width=20)
        qty_entry.pack()

        def confirm_sale() -> None:
            try:
                qty_sold = int(qty_entry.get().strip())
            except ValueError:
                messagebox.showerror("Erreur", "Veuillez entrer un nombre valide.")
                return

            if qty_sold <= 0:
                messagebox.showwarning("Erreur", "Quantité invalide.")
                return
            if qty_sold > int(qte):
                messagebox.showwarning("Erreur", "Stock insuffisant.")
                return

            try:
                database.sell_product(pid, qty_sold)
            except ValueError as exc:
                messagebox.showerror("Erreur", str(exc))
                return

            win.destroy()
            load_products()
            messagebox.showinfo(
                "Succès",
                f"{qty_sold} unité(s) de '{nom}' vendue(s). Stock mis à jour.",
            )

        ttk.Button(win, text="💰 Confirmer la vente", command=confirm_sale).pack(pady=20)

    def export_sales_to_csv() -> None:
        """Export recorded sales history to a CSV file."""
        sales = [sale[:7] for sale in database.fetch_sales(descending=False)]
        if not sales:
            messagebox.showinfo("Aucune vente", "Aucune vente enregistrée à exporter.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")]
        )
        if file_path:
            _write_csv(file_path, SALES_CSV_HEADERS, sales)
            messagebox.showinfo(
                "Exporté",
                f"Historique des ventes exporté avec succès dans :\n{file_path}",
            )

    def show_stock_alert() -> None:
        """Show a startup popup listing out-of-stock and low-stock products."""
        produits = database.fetch_products()
        faibles = []
        ruptures = []

        for p in produits:
            _, nom, _, _, qte, _, _ = p
            if qte == OUT_OF_STOCK_THRESHOLD:
                ruptures.append(nom)
            elif qte <= LOW_STOCK_THRESHOLD:
                faibles.append(nom)

        if ruptures or faibles:
            message = ""
            if ruptures:
                message += "❌ Rupture de stock pour :\n" + "\n".join(f"- {p}" for p in ruptures) + "\n\n"
            if faibles:
                message += "⚠️ Stock faible pour :\n" + "\n".join(f"- {p}" for p in faibles)
            messagebox.showwarning("Alerte Stock", message)

    def open_sales_history_window() -> None:
        """Display recorded sales in a modal table with CSV export."""
        win = tk.Toplevel(root)
        win.title("🧾 Historique des Ventes")
        win.geometry(SALES_HISTORY_GEOMETRY)
        win.resizable(True, True)
        win.configure(bg=BG_COLOR)
        win.grab_set()

        history_tree = ttk.Treeview(win, columns=SALES_HISTORY_COLUMNS, show="headings", height=20)
        history_tree.pack(fill="both", expand=True, padx=10, pady=10)

        for col, head in zip(SALES_HISTORY_COLUMNS, SALES_HISTORY_HEADINGS):
            history_tree.heading(col, text=head)
            history_tree.column(col, anchor="center")

        sales = [sale[:7] for sale in database.fetch_sales(descending=True)]
        if not sales:
            messagebox.showinfo("Vide", "Aucune vente enregistrée.")
            win.destroy()
            return

        for sale in sales:
            history_tree.insert("", "end", values=sale)

        def export_history() -> None:
            file_path = filedialog.asksaveasfilename(
                defaultextension=".csv", filetypes=[("CSV files", "*.csv")]
            )
            if file_path:
                _write_csv(file_path, SALES_HISTORY_HEADINGS, sales)
                messagebox.showinfo("Exporté", "Historique exporté avec succès.")

        ttk.Button(win, text="📁 Exporter CSV", command=export_history).pack(pady=(0, 10))

    # === Top Frame ===
    top_frame = ttk.Frame(root, padding=10)
    top_frame.pack(fill="x")

    ttk.Label(top_frame, text="🔍 Rechercher :").pack(side="left")
    search_var = tk.StringVar()
    search_entry = ttk.Entry(top_frame, width=30, textvariable=search_var)
    search_entry.pack(side="left", padx=5)
    search_var.trace_add("write", lambda *_args: load_products())

    ttk.Label(top_frame, text="Catégorie :").pack(side="left", padx=(20, 0))
    category_combo = ttk.Combobox(top_frame, values=[], width=20, state="readonly")
    category_combo.pack(side="left", padx=5)
    category_combo.bind("<<ComboboxSelected>>", lambda _event: load_products())

    ttk.Button(top_frame, text="🛒 Vendre", command=open_sell_window).pack(side="right", padx=5)
    ttk.Button(top_frame, text="➕ Ajouter", command=open_add_window).pack(side="right", padx=5)
    ttk.Button(top_frame, text="🗑 Supprimer", command=delete_selected_product).pack(side="right", padx=5)
    ttk.Button(top_frame, text="✏️ Modifier", command=open_edit_window).pack(side="right", padx=5)
    ttk.Button(top_frame, text="📊 Résumé", command=show_inventory_summary).pack(side="right", padx=5)
    ttk.Button(top_frame, text="📁 Exporter CSV", command=export_to_csv).pack(side="right", padx=5)
    ttk.Button(top_frame, text="🧾 Exporter Ventes", command=export_sales_to_csv).pack(side="right", padx=5)
    ttk.Button(top_frame, text="🧾 Historique des Ventes", command=open_sales_history_window).pack(side="right", padx=5)

    # === Alert Frame ===
    alert_frame = ttk.Frame(root, padding=(10, 0))
    alert_frame.pack(fill="x")

    stock_alert_label = ttk.Label(
        alert_frame,
        text="🔔 Alertes stock : 0",
        foreground="red",
        font=("Segoe UI", 10, "bold"),
    )
    stock_alert_label.pack(anchor="e", padx=(10, 10), pady=(0, 5))

    # === Table Frame ===
    table_frame = ttk.Frame(root, padding=(10, 5))
    table_frame.pack(fill="both", expand=True)

    columns = ("id", "nom", "code", "categorie", "quantite", "prix", "valeur")
    tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=20)
    tree.pack(fill="both", expand=True)

    for col in columns:
        tree.heading(col, text=col.capitalize())
    tree.column("id", width=40, anchor="center")
    tree.column("nom", width=150)
    tree.column("code", width=100)
    tree.column("categorie", width=120)
    tree.column("quantite", width=80, anchor="center")
    tree.column("prix", width=100, anchor="center")
    tree.column("valeur", width=120, anchor="center")

    tree.tag_configure("low", background=LOW_BG_COLOR)
    tree.tag_configure("critical", background=CRITICAL_BG_COLOR)
    tree.tag_configure("ok", background=OK_BG_COLOR)
    tree.tag_configure(EMPTY_TABLE_TAG, foreground="gray", font=("Segoe UI", 10, "italic"))

    # === Dashboard Summary ===
    dashboard_frame = ttk.Frame(root, padding=(10, 5))
    dashboard_frame.pack(fill="x")

    label_total = ttk.Label(dashboard_frame, text="Total produits : 0", foreground="black")
    label_total.pack(side="left", padx=10)
    label_low = ttk.Label(dashboard_frame, text="Stock faible : 0", foreground="#856404")
    label_low.pack(side="left", padx=10)
    label_critical = ttk.Label(dashboard_frame, text="Rupture : 0", foreground="#721c24")
    label_critical.pack(side="left", padx=10)
    label_ok = ttk.Label(dashboard_frame, text="Stock OK : 0", foreground=PROFIT_FG_COLOR)
    label_ok.pack(side="left", padx=10)

    # === Load Products Initially ===
    load_products()
    show_stock_alert()

    # === Start App ===
    if start_mainloop:
        root.mainloop()

    return root


if __name__ == "__main__":
    launch_app()
