from __future__ import annotations

import hashlib
import hmac
import secrets
import tkinter as tk
from tkinter import messagebox, ttk

from app import launch_app

LOGIN_TITLE = "Connexion à l'inventaire"
LOGIN_GEOMETRY = "350x200"
PBKDF2_ITERATIONS = 200_000
SALT_BYTES = 16

# Demo-only credentials for portfolio evaluation; never use static demo accounts in production.
# DEMO_SALT_HEX and DEMO_PASSWORD_HASH_HEX were generated once via make_password_hash(<demo-password>)
# using a random 16-byte salt and PBKDF2-HMAC-SHA256 with PBKDF2_ITERATIONS iterations.
DEMO_USERNAME = "admin"
DEMO_SALT_HEX = "26e2004434aa2da04c17c6bc727a5731"
DEMO_PASSWORD_HASH_HEX = "d955370d4f4cdf63b121645dda7114426225d27a508fe6dd01e01ca0ea2dc79d"


def make_password_hash(password: str, salt: bytes | None = None) -> tuple[str, str]:
    """Return a (salt_hex, hash_hex) pair using PBKDF2-HMAC-SHA256."""
    actual_salt = secrets.token_bytes(SALT_BYTES) if salt is None else salt
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        actual_salt,
        PBKDF2_ITERATIONS,
    )
    return actual_salt.hex(), digest.hex()


def verify_credentials(username: str, password: str) -> bool:
    """Verify username and password against the stored demo account hash."""
    if not username or not password:
        return False

    _, candidate_hash_hex = make_password_hash(password, salt=bytes.fromhex(DEMO_SALT_HEX))
    username_matches = hmac.compare_digest(username.encode("utf-8"), DEMO_USERNAME.encode("utf-8"))
    password_matches = hmac.compare_digest(candidate_hash_hex, DEMO_PASSWORD_HASH_HEX)
    return username_matches and password_matches


def launch_login() -> None:
    """Display the login window and transition the single Tk root into the inventory app."""
    root = tk.Tk()
    root.title(LOGIN_TITLE)
    root.geometry(LOGIN_GEOMETRY)
    root.resizable(False, False)

    def on_close() -> None:
        root.quit()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    login_frame = ttk.Frame(root)
    login_frame.pack(fill="both", expand=True)

    def attempt_login(_event: tk.Event | None = None) -> None:
        username = username_entry.get()
        password = password_entry.get()

        if verify_credentials(username, password):
            login_frame.destroy()
            launch_app(root=root, start_mainloop=False)
        else:
            password_entry.delete(0, tk.END)
            messagebox.showerror("Erreur", "Nom d'utilisateur ou mot de passe incorrect.")
            password_entry.focus_set()

    ttk.Label(login_frame, text="Nom d'utilisateur").pack(pady=(20, 5))
    username_entry = ttk.Entry(login_frame, width=30)
    username_entry.pack()
    username_entry.bind("<Return>", attempt_login)
    username_entry.bind("<KP_Enter>", attempt_login)

    ttk.Label(login_frame, text="Mot de passe").pack(pady=5)
    password_entry = ttk.Entry(login_frame, width=30, show="*")
    password_entry.pack()
    password_entry.bind("<Return>", attempt_login)
    password_entry.bind("<KP_Enter>", attempt_login)

    ttk.Button(login_frame, text="Se connecter", command=attempt_login).pack(pady=15)

    username_entry.focus_set()
    root.mainloop()


if __name__ == "__main__":
    launch_login()
