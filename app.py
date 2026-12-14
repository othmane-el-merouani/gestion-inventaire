from __future__ import annotations

import csv
import tkinter as tk
from tkinter import filedialog, messagebox
import ttkbootstrap as tb

import database

THEME_NAME = "cosmo"
FONT_FAMILY = "Segoe UI"

APP_TITLE = "📦 Gestion d'Inventaire - Boutique"
MAIN_GEOMETRY = "1120x720"
MAIN_MIN_WIDTH = 920
MAIN_MIN_HEIGHT = 600
PRODUCT_FORM_GEOMETRY = "440x380"
PRODUCT_FORM_MIN_WIDTH = 400
PRODUCT_FORM_MIN_HEIGHT = 340
SUMMARY_GEOMETRY = "420x300"
SELL_GEOMETRY = "380x250"
SALES_HISTORY_GEOMETRY = "880x440"
SALES_HISTORY_MIN_WIDTH = 700
SALES_HISTORY_MIN_HEIGHT = 340

CURRENCY = "MAD"
OUT_OF_STOCK_THRESHOLD = 0
LOW_STOCK_THRESHOLD = 10
EMPTY_TABLE_TAG = "empty"

STATUS_OK_LABEL = "✅ OK"
STATUS_LOW_LABEL = "⚠️ Faible"
STATUS_CRITICAL_LABEL = "❌ Rupture"

ROW_COLORS = {
    "ok": ("#def7ec", "#03543f"),
    "low": ("#fef3c7", "#92400e"),
    "critical": ("#fde8e8", "#9b1c1c"),
}

PRODUCT_FORM_LABELS = [
    "Nom du produit *",
    "Code (référence)",
    "Catégorie",
    "Quantité",
    "Prix unitaire (vente)",
    "Prix d'achat",
]
PRODUCT_CSV_HEADERS = [
    "ID",
    "Nom",
    "Code",
    "Catégorie",
    "Quantité",
    "Prix",
    "Valeur Totale",
    "Statut",
]
SALES_CSV_HEADERS = [
    "ID",
    "ID Produit",
    "Nom",
    "Quantité",
    "Prix Unitaire",
    "Total",
    "Date Vente",
]
SALES_HISTORY_COLUMNS = (
    "id",
    "produit_id",
    "nom",
    "quantite",
    "prix_unitaire",
    "total",
    "date_vente",
)
SALES_HISTORY_HEADINGS = [
    "ID",
    "ID Produit",
    "Nom",
    "Quantité",
    "Prix U",
    "Total",
    "Date",
]


def _write_csv(file_path: str, headers: list[str], rows: list[tuple | list]) -> None:
    """Write rows to a UTF-8 CSV file with the given column headers."""
    with open(file_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        for row in rows:
            writer.writerow(row)


def _get_stock_status(quantity: int) -> tuple[str, str]:
    """Return (row_tag, display_label) for a given product stock quantity."""
    if quantity == OUT_OF_STOCK_THRESHOLD:
        return "critical", STATUS_CRITICAL_LABEL
    if quantity <= LOW_STOCK_THRESHOLD:
        return "low", STATUS_LOW_LABEL
    return "ok", STATUS_OK_LABEL


def _create_dashboard_card(
    parent: tk.Misc,
    title: str,
    bootstyle: str,
) -> tuple[tb.Labelframe, tb.Label, tb.Label]:
    """Create a polished KPI card with a primary metric label and a muted subtitle."""
    card = tb.Labelframe(parent, text=f" {title} ", padding=(14, 10), bootstyle=bootstyle)
    value_label = tb.Label(
        card,
        text="--",
        font=(FONT_FAMILY, 16, "bold"),
        bootstyle=bootstyle,
    )
    value_label.pack(anchor="w")
    subtitle_label = tb.Label(
        card,
        text="",
        font=(FONT_FAMILY, 9),
        bootstyle="secondary",
    )
    subtitle_label.pack(anchor="w", pady=(4, 0))
    return card, value_label, subtitle_label


def launch_app(root: tb.Window | tk.Tk | None = None, start_mainloop: bool = True) -> tb.Window | tk.Tk:
    """Initialize the database and configure the main themed Tkinter inventory window."""
    database.connect()

    if root is None:
        root = tb.Window(title=APP_TITLE, themename=THEME_NAME)
    else:
        root.title(APP_TITLE)

    def on_close() -> None:
        root.quit()
        root.destroy()

    root.geometry(MAIN_GEOMETRY)
    root.minsize(MAIN_MIN_WIDTH, MAIN_MIN_HEIGHT)
    root.resizable(True, True)
    root.protocol("WM_DELETE_WINDOW", on_close)

    style = tb.Style.get_instance()
    style.configure("Treeview", rowheight=30, font=(FONT_FAMILY, 10))
    style.configure("Treeview.Heading", font=(FONT_FAMILY, 10, "bold"))

    container = tb.Frame(root, padding=16)
    container.pack(fill="both", expand=True)

    # === Header ===
    header_frame = tb.Frame(container)
    header_frame.pack(fill="x", pady=(0, 12))

    tb.Label(
        header_frame,
        text=APP_TITLE,
        font=(FONT_FAMILY, 16, "bold"),
        bootstyle="primary",
    ).pack(side="left")

    stock_alert_label = tb.Label(
        header_frame,
        text="🔔 Alertes stock : 0",
        font=(FONT_FAMILY, 10, "bold"),
        bootstyle="danger",
    )
    stock_alert_label.pack(side="right", anchor="center")

    # === Dashboard Cards ===
    cards_frame = tb.Frame(container)
    cards_frame.pack(fill="x", pady=(0, 14))
    cards_frame.columnconfigure((0, 1, 2), weight=1, uniform="dashboard_card")

    card_value, card_value_metric, card_value_sub = _create_dashboard_card(
        cards_frame, "Valeur totale du stock", "primary"
    )
    card_value.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

    card_profit, card_profit_metric, card_profit_sub = _create_dashboard_card(
        cards_frame, "Profit réel sur ventes", "success"
    )
    card_profit.grid(row=0, column=1, sticky="nsew", padx=4)

    card_alerts, card_alerts_metric, card_alerts_sub = _create_dashboard_card(
        cards_frame, "Alertes stock", "warning"
    )
    card_alerts.grid(row=0, column=2, sticky="nsew", padx=(8, 0))

    # === Filter Toolbar ===
    filter_frame = tb.Frame(container)
    filter_frame.pack(fill="x", pady=(0, 10))

    tb.Label(filter_frame, text="🔍 Rechercher :", font=(FONT_FAMILY, 10)).pack(side="left")
    search_var = tk.StringVar()
    search_entry = tb.Entry(filter_frame, width=30, textvariable=search_var)
    search_entry.pack(side="left", padx=(6, 16))

    tb.Label(filter_frame, text="Catégorie :", font=(FONT_FAMILY, 10)).pack(side="left")
    category_combo = tb.Combobox(filter_frame, values=[], width=22, state="readonly")
    category_combo.pack(side="left", padx=6)

    # === Action Toolbar (Primary / Secondary / Danger) ===
    actions_frame = tb.Frame(container)
    actions_frame.pack(fill="x", pady=(0, 12))

    left_actions = tb.Frame(actions_frame)
    left_actions.pack(side="left")
    right_actions = tb.Frame(actions_frame)
    right_actions.pack(side="right")

    def get_selected_product() -> tuple | None:
        """Return the selected product values, ignoring empty placeholder rows."""
        selected = tree.selection()
        if not selected:
            return None
        if EMPTY_TABLE_TAG in tree.item(selected[0], "tags"):
            return None
        return tuple(tree.item(selected[0])["values"])

    def refresh_dashboard_cards() -> None:
        """Update the three top KPI cards from current database totals."""
        summary = database.get_inventory_summary()
        all_products = database.fetch_products()

        all_low = sum(
            1 for p in all_products if OUT_OF_STOCK_THRESHOLD < p[4] <= LOW_STOCK_THRESHOLD
        )
        all_critical = sum(1 for p in all_products if p[4] == OUT_OF_STOCK_THRESHOLD)
        alert_total = all_low + all_critical

        card_value_metric.config(text=f"{summary['total_sale_value']:.2f} {CURRENCY}")
        card_value_sub.config(text=f"Articles en stock : {summary['total_quantity']}")

        card_profit_metric.config(text=f"{summary['real_profit']:.2f} {CURRENCY}")
        card_profit_sub.config(
            text=f"Valeur d'achat : {summary['total_purchase_value']:.2f} {CURRENCY}"
        )

        alert_style = "danger" if all_critical > 0 else ("warning" if all_low > 0 else "success")
        card_alerts.configure(bootstyle=alert_style)
        card_alerts_metric.configure(bootstyle=alert_style, text=f"{alert_total} produit(s)")
        card_alerts_sub.config(text=f"Faible : {all_low}  |  Rupture : {all_critical}")

        stock_alert_label.configure(
            bootstyle="danger" if alert_total > 0 else "success",
            text=f"🔔 Alertes stock : {alert_total}",
        )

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

            tag, status_label = _get_stock_status(qte)
            if tag == "critical":
                critical += 1
            elif tag == "low":
                low += 1
            else:
                ok += 1

            total += 1
            empty = False
            tree.insert(
                "",
                "end",
                values=(
                    pid,
                    nom,
                    code_str,
                    cat_str,
                    qte,
                    f"{prix:.2f}",
                    f"{valeur:.2f}",
                    status_label,
                ),
                tags=(tag,),
            )

        category_combo["values"] = [""] + database.fetch_categories()

        if empty:
            tree.insert(
                "",
                "end",
                values=("", "Aucun produit trouvé", "", "", "", "", "", ""),
                tags=(EMPTY_TABLE_TAG,),
            )

        label_total.config(text=f"Total produits : {total}")
        label_low.config(text=f"Stock faible : {low}")
        label_critical.config(text=f"Rupture : {critical}")
        label_ok.config(text=f"Stock OK : {ok}")

        refresh_dashboard_cards()

    def open_product_modal(
        title: str,
        button_text: str,
        success_message: str,
        on_submit,
        initial_values: list | None = None,
    ) -> None:
        """Open a themed modal dialog for adding or editing a product."""
        win = tb.Toplevel(master=root)
        win.title(title)
        win.geometry(PRODUCT_FORM_GEOMETRY)
        win.minsize(PRODUCT_FORM_MIN_WIDTH, PRODUCT_FORM_MIN_HEIGHT)
        win.resizable(True, True)
        win.transient(root)
        win.grab_set()

        form = tb.Frame(win, padding=18)
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)

        entries = []
        for i, label in enumerate(PRODUCT_FORM_LABELS):
            tb.Label(form, text=label, font=(FONT_FAMILY, 10)).grid(
                row=i, column=0, sticky="w", pady=7, padx=(0, 12)
            )
            entry = tb.Entry(form, width=32)
            entry.grid(row=i, column=1, sticky="ew", pady=7)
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

        btn_bar = tb.Frame(form)
        btn_bar.grid(row=len(PRODUCT_FORM_LABELS), column=0, columnspan=2, sticky="e", pady=(14, 0))
        tb.Button(btn_bar, text="Annuler", bootstyle="secondary", command=win.destroy).pack(
            side="left", padx=(0, 8)
        )
        tb.Button(btn_bar, text=button_text, bootstyle="primary", command=save).pack(side="left")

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

        pid, nom, code, cat, qte, prix, _, _ = item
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

        win = tb.Toplevel(master=root)
        win.title("📊 Résumé")
        win.geometry(SUMMARY_GEOMETRY)
        win.resizable(False, False)
        win.transient(root)
        win.grab_set()

        body = tb.Frame(win, padding=20)
        body.pack(fill="both", expand=True)

        tb.Label(body, text="Résumé Global", font=(FONT_FAMILY, 13, "bold"), bootstyle="primary").pack(
            pady=(0, 12)
        )

        stats_frame = tb.Labelframe(body, text=" Synthèse ", padding=12, bootstyle="info")
        stats_frame.pack(fill="x", pady=(0, 14))

        tb.Label(
            stats_frame,
            text=f"Articles en stock : {summary['total_quantity']}",
            font=(FONT_FAMILY, 10),
        ).pack(anchor="w", pady=3)
        tb.Label(
            stats_frame,
            text=f"Valeur de vente stock : {summary['total_sale_value']:.2f} {CURRENCY}",
            font=(FONT_FAMILY, 10),
        ).pack(anchor="w", pady=3)
        tb.Label(
            stats_frame,
            text=f"Valeur d'achat stock : {summary['total_purchase_value']:.2f} {CURRENCY}",
            font=(FONT_FAMILY, 10),
        ).pack(anchor="w", pady=3)
        tb.Label(
            stats_frame,
            text=f"💰 Profit RÉEL sur ventes : {summary['real_profit']:.2f} {CURRENCY}",
            font=(FONT_FAMILY, 10, "bold"),
            bootstyle="success",
        ).pack(anchor="w", pady=(6, 2))

        tb.Button(body, text="Fermer", bootstyle="secondary", command=win.destroy).pack(pady=(4, 0))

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

        pid, nom, _, _, qte, _, _, _ = item

        win = tb.Toplevel(master=root)
        win.title(f"Vente - {nom}")
        win.geometry(SELL_GEOMETRY)
        win.resizable(False, False)
        win.transient(root)
        win.grab_set()

        body = tb.Frame(win, padding=20)
        body.pack(fill="both", expand=True)

        tb.Label(body, text=f"Produit : {nom}", font=(FONT_FAMILY, 11, "bold")).pack(anchor="w")
        tb.Label(
            body,
            text=f"Stock actuel : {qte}",
            font=(FONT_FAMILY, 10),
            bootstyle="secondary",
        ).pack(anchor="w", pady=(4, 14))

        tb.Label(body, text="Quantité à vendre :", font=(FONT_FAMILY, 10)).pack(anchor="w")
        qty_entry = tb.Entry(body, width=24)
        qty_entry.pack(fill="x", pady=(6, 16))

        def confirm_sale(_event: tk.Event | None = None) -> None:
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

        qty_entry.bind("<Return>", confirm_sale)
        qty_entry.bind("<KP_Enter>", confirm_sale)

        btn_bar = tb.Frame(body)
        btn_bar.pack(fill="x")
        tb.Button(btn_bar, text="Annuler", bootstyle="secondary", command=win.destroy).pack(
            side="left"
        )
        tb.Button(btn_bar, text="💰 Confirmer la vente", bootstyle="success", command=confirm_sale).pack(
            side="right"
        )

        qty_entry.focus_set()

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
        """Display recorded sales in a themed modal table with CSV export."""
        sales = [sale[:7] for sale in database.fetch_sales(descending=True)]
        if not sales:
            messagebox.showinfo("Vide", "Aucune vente enregistrée.")
            return

        win = tb.Toplevel(master=root)
        win.title("🧾 Historique des Ventes")
        win.geometry(SALES_HISTORY_GEOMETRY)
        win.minsize(SALES_HISTORY_MIN_WIDTH, SALES_HISTORY_MIN_HEIGHT)
        win.resizable(True, True)
        win.transient(root)
        win.grab_set()

        body = tb.Frame(win, padding=14)
        body.pack(fill="both", expand=True)

        table_container = tb.Frame(body)
        table_container.pack(fill="both", expand=True)

        history_tree = tb.Treeview(
            table_container,
            columns=SALES_HISTORY_COLUMNS,
            show="headings",
            height=18,
            bootstyle="primary",
        )
        scrollbar = tb.Scrollbar(table_container, orient="vertical", command=history_tree.yview)
        history_tree.configure(yscrollcommand=scrollbar.set)
        history_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        col_configs = {
            "id": ("center", 55, False),
            "produit_id": ("center", 80, False),
            "nom": ("w", 210, True),
            "quantite": ("e", 85, False),
            "prix_unitaire": ("e", 100, False),
            "total": ("e", 105, False),
            "date_vente": ("center", 160, False),
        }
        for col, head in zip(SALES_HISTORY_COLUMNS, SALES_HISTORY_HEADINGS):
            anchor, width, stretch = col_configs[col]
            history_tree.heading(col, text=head, anchor=anchor)
            history_tree.column(col, anchor=anchor, width=width, stretch=stretch)

        for sale in sales:
            sid, pid, nom, qte, prix_u, total, date_v = sale
            history_tree.insert(
                "",
                "end",
                values=(sid, pid, nom, qte, f"{prix_u:.2f}", f"{total:.2f}", date_v),
            )

        def export_history() -> None:
            file_path = filedialog.asksaveasfilename(
                defaultextension=".csv", filetypes=[("CSV files", "*.csv")]
            )
            if file_path:
                _write_csv(file_path, SALES_HISTORY_HEADINGS, sales)
                messagebox.showinfo("Exporté", "Historique exporté avec succès.")

        footer = tb.Frame(body)
        footer.pack(fill="x", pady=(10, 0))
        tb.Button(
            footer, text="📁 Exporter CSV", bootstyle="outline-secondary", command=export_history
        ).pack(side="right")

    # Bind search and category filter events
    search_var.trace_add("write", lambda *_args: load_products())
    category_combo.bind("<<ComboboxSelected>>", lambda _event: load_products())

    # Primary actions (left)
    tb.Button(left_actions, text="🛒 Vendre", bootstyle="success", command=open_sell_window).pack(
        side="left", padx=(0, 8)
    )
    tb.Button(left_actions, text="➕ Ajouter", bootstyle="primary", command=open_add_window).pack(
        side="left", padx=(0, 8)
    )

    # Secondary & Danger actions (right)
    tb.Button(
        right_actions, text="✏️ Modifier", bootstyle="secondary", command=open_edit_window
    ).pack(side="left", padx=(0, 8))
    tb.Button(
        right_actions, text="📊 Résumé", bootstyle="outline-primary", command=show_inventory_summary
    ).pack(side="left", padx=(0, 8))
    tb.Button(
        right_actions,
        text="🧾 Historique des Ventes",
        bootstyle="outline-secondary",
        command=open_sales_history_window,
    ).pack(side="left", padx=(0, 8))
    tb.Button(
        right_actions,
        text="📁 Exporter CSV",
        bootstyle="outline-secondary",
        command=export_to_csv,
    ).pack(side="left", padx=(0, 8))
    tb.Button(
        right_actions,
        text="🧾 Exporter Ventes",
        bootstyle="outline-secondary",
        command=export_sales_to_csv,
    ).pack(side="left", padx=(0, 12))
    tb.Button(
        right_actions,
        text="🗑 Supprimer",
        bootstyle="danger",
        command=delete_selected_product,
    ).pack(side="left")

    # === Table Frame ===
    table_frame = tb.Frame(container)
    table_frame.pack(fill="both", expand=True)

    columns = ("id", "nom", "code", "categorie", "quantite", "prix", "valeur", "statut")
    tree = tb.Treeview(
        table_frame,
        columns=columns,
        show="headings",
        height=18,
        bootstyle="primary",
    )
    table_scroll = tb.Scrollbar(table_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=table_scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    table_scroll.pack(side="right", fill="y")

    column_specs = {
        "id": ("ID", "center", 50, False),
        "nom": ("Nom", "w", 210, True),
        "code": ("Code", "w", 105, False),
        "categorie": ("Catégorie", "w", 130, True),
        "quantite": ("Quantité", "e", 90, False),
        "prix": ("Prix (MAD)", "e", 105, False),
        "valeur": ("Valeur (MAD)", "e", 120, False),
        "statut": ("Statut", "center", 110, False),
    }
    for col in columns:
        heading_text, anchor, width, stretch = column_specs[col]
        tree.heading(col, text=heading_text, anchor=anchor)
        tree.column(col, anchor=anchor, width=width, stretch=stretch)

    for tag, (bg, fg) in ROW_COLORS.items():
        tree.tag_configure(tag, background=bg, foreground=fg)
    tree.tag_configure(EMPTY_TABLE_TAG, foreground="#6c757d", font=(FONT_FAMILY, 10, "italic"))

    # === Footer Status Bar ===
    dashboard_frame = tb.Frame(container, padding=(0, 10, 0, 0))
    dashboard_frame.pack(fill="x")

    label_total = tb.Label(dashboard_frame, text="Total produits : 0", font=(FONT_FAMILY, 10, "bold"))
    label_total.pack(side="left", padx=(0, 16))
    label_low = tb.Label(dashboard_frame, text="Stock faible : 0", bootstyle="warning")
    label_low.pack(side="left", padx=(0, 16))
    label_critical = tb.Label(dashboard_frame, text="Rupture : 0", bootstyle="danger")
    label_critical.pack(side="left", padx=(0, 16))
    label_ok = tb.Label(dashboard_frame, text="Stock OK : 0", bootstyle="success")
    label_ok.pack(side="left")

    # === Load Products Initially ===
    load_products()
    show_stock_alert()

    # === Start App ===
    if start_mainloop:
        root.mainloop()

    return root


if __name__ == "__main__":
    launch_app()
