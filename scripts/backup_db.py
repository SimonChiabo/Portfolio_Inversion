"""Backup nocturno de Postgres: pg_dump (formato custom) + cifrado Fernet.

No requiere cliente de Postgres instalado en el host: corre pg_dump dentro
del container via `docker compose exec` (principio de operacion local,
seccion 7 del roadmap). Uso:

    uv run python scripts/backup_db.py

Requiere BACKUP_ENCRYPTION_KEY en .env. Generar una vez con:

    uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKUP_DIR = REPO_ROOT / "backups"


def run_pg_dump(service: str, user: str, db: str) -> bytes:
    result = subprocess.run(
        [
            "docker", "compose", "exec", "-T", service,
            "pg_dump", "-U", user, "-Fc", db,
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"pg_dump failed: {result.stderr.decode(errors='replace')}")
    return result.stdout


def main() -> None:
    load_dotenv()

    key = os.environ.get("BACKUP_ENCRYPTION_KEY")
    if not key:
        sys.exit(
            "BACKUP_ENCRYPTION_KEY no esta seteado en .env. "
            "Ver el docstring de este script para generarlo."
        )

    user = os.environ.get("POSTGRES_USER", "fundamentals")
    db = os.environ.get("POSTGRES_DB", "fundamentals")

    dump = run_pg_dump("postgres", user, db)
    encrypted = Fernet(key.encode()).encrypt(dump)

    BACKUP_DIR.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = BACKUP_DIR / f"{db}_{stamp}.dump.enc"
    out_path.write_bytes(encrypted)

    print(f"backup escrito: {out_path} ({len(encrypted)} bytes cifrados)")


if __name__ == "__main__":
    main()
