from pathlib import Path
from getpass import getpass
import sqlite3

from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parent
extensions = {".db", ".sqlite", ".sqlite3"}
ignored = {".git", "__pycache__", ".venv", "venv", "node_modules"}

# Rechercher les bases contenant la table users
candidates = []

for path in ROOT.rglob("*"):
    if not path.is_file() or path.suffix.lower() not in extensions:
        continue

    if any(part.lower() in ignored for part in path.parts):
        continue

    try:
        with sqlite3.connect(str(path)) as conn:
            table = conn.execute(
                "SELECT 1 FROM sqlite_master "
                "WHERE type = 'table' AND name = 'users'"
            ).fetchone()

            if table:
                columns = {
                    row[1] for row in conn.execute(
                        "PRAGMA table_info(users)"
                    )
                }

                if {"name", "password_hash"}.issubset(columns):
                    candidates.append(path)
    except sqlite3.Error:
        pass

if not candidates:
    print("Aucune base SQLite avec la table users n'a été trouvée.")
    raise SystemExit(1)

print("\nBases de données trouvées :")
for i, path in enumerate(candidates, start=1):
    print(f"{i}. {path}")

if len(candidates) == 1:
    db_path = candidates[0]
else:
    try:
        choice = int(input("\nChoisis le numéro de la base utilisée : "))
        db_path = candidates[choice - 1]
    except (ValueError, IndexError):
        print("Sélection invalide.")
        raise SystemExit(1)

print(f"\nBase sélectionnée : {db_path}")

username = input("Nom d'utilisateur du compte : ").strip()
password = getpass("Nouveau mot de passe : ")
confirmation = getpass("Confirme le nouveau mot de passe : ")

if not username or not password:
    print("Le nom d'utilisateur et le mot de passe sont obligatoires.")
    raise SystemExit(1)

if password != confirmation:
    print("Les mots de passe ne correspondent pas.")
    raise SystemExit(1)

# Conserver le format scrypt utilisé par ton projet
new_hash = generate_password_hash(
    password,
    method="scrypt:32768:8:1"
)

with sqlite3.connect(str(db_path)) as conn:
    count = conn.execute(
        "SELECT COUNT(*) FROM users WHERE name = ?",
        (username,)
    ).fetchone()[0]

    if count == 0:
        print("Aucun compte ne correspond à ce nom d'utilisateur.")
        raise SystemExit(1)

    if count > 1:
        print("Plusieurs comptes correspondent à ce nom. Modification annulée.")
        raise SystemExit(1)

    conn.execute(
        "UPDATE users SET password_hash = ? WHERE name = ?",
        (new_hash, username)
    )

print("\nMot de passe réinitialisé avec succès.")
print("Tu peux maintenant te connecter à ton compte.")