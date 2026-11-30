"""Create or change the local approval password without displaying it in logs."""

import argparse
import getpass
import hashlib
import os
from pathlib import Path
import secrets
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
INITIAL_PASSWORD_FILE = ROOT / "data" / "security" / "aprobador_inicial.txt"
ITERATIONS = 600_000


def password_hash(password):
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return f"pbkdf2_sha256:{ITERATIONS}:{salt}:{derived.hex()}"


def update_environment(path, changes):
    lines = path.read_text(encoding="utf-8").splitlines()
    retained = [line for line in lines if line.partition("=")[0] not in changes]
    temporary = path.with_name(path.name + ".aprobador.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write("\n".join(retained + [f"{key}={value}" for key, value in changes.items()]) + "\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--generar-inicial", action="store_true")
    args = parser.parse_args()
    if not ENV_FILE.is_file():
        raise SystemExit("Falta el archivo .env del proyecto")
    current = dict(line.split("=", 1) for line in ENV_FILE.read_text().splitlines()
                   if "=" in line and not line.startswith("#"))
    if args.generar_inicial:
        if current.get("APPROVER_PASSWORD_HASH") or INITIAL_PASSWORD_FILE.exists():
            raise SystemExit("Ya existe una configuración de aprobador; usa el cambio interactivo")
        password = secrets.token_urlsafe(24)
        INITIAL_PASSWORD_FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(INITIAL_PASSWORD_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(password + "\n")
    else:
        password = getpass.getpass("Nueva contraseña del aprobador: ")
        if len(password) < 16 or password != getpass.getpass("Repite la contraseña: "):
            raise SystemExit("La contraseña debe coincidir y tener al menos 16 caracteres")
    db_password = current.get("APPROVAL_DB_PASSWORD") or secrets.token_hex(32)
    database_name = current.get("POSTGRES_DB") or "secop"
    update_environment(ENV_FILE, {
        "APPROVAL_DB_PASSWORD": db_password,
        "APPROVAL_DATABASE_URL": f"postgresql://secop_confirm:{quote(db_password, safe='')}@postgres:5432/{quote(database_name, safe='')}",
        "APPROVER_PASSWORD_HASH": password_hash(password),
    })
    if not args.generar_inicial:
        INITIAL_PASSWORD_FILE.unlink(missing_ok=True)
    print("Configuración guardada. Reinicia el servicio processing para aplicar la contraseña.")
    if args.generar_inicial:
        print(f"Contraseña inicial guardada en {INITIAL_PASSWORD_FILE}")


if __name__ == "__main__":
    main()
