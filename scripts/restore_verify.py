"""Verifica un backup restaurandolo en una base descartable del mismo
container. "Un backup no verificado no es un backup" (seccion 7 del
roadmap). Pensado para correr una vez por mes. Uso:

    uv run python scripts/restore_verify.py [ruta_al_backup.dump.enc]

Sin argumento, usa el backup mas reciente en backups/.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKUP_DIR = REPO_ROOT / "backups"
RESTORE_DB = "fundamentals_restore_verify"


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, **kwargs)
    if result.returncode != 0:
        raise RuntimeError(
            f"comando fallo ({' '.join(cmd)}): {result.stderr.decode(errors='replace')}"
        )
    return result


def latest_backup() -> Path:
    candidates = sorted(BACKUP_DIR.glob("*.dump.enc"))
    if not candidates:
        sys.exit(f"no hay backups en {BACKUP_DIR}. Correr scripts/backup_db.py primero.")
    return candidates[-1]


def main() -> None:
    load_dotenv()

    key = os.environ.get("BACKUP_ENCRYPTION_KEY")
    if not key:
        sys.exit("BACKUP_ENCRYPTION_KEY no esta seteado en .env.")

    user = os.environ.get("POSTGRES_USER", "fundamentals")
    backup_path = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_backup()

    encrypted = backup_path.read_bytes()
    dump = Fernet(key.encode()).decrypt(encrypted)
    print(f"backup {backup_path.name} desencriptado ({len(dump)} bytes)")

    run(["docker", "compose", "exec", "-T", "postgres",
         "dropdb", "-U", user, "--if-exists", RESTORE_DB])
    run(["docker", "compose", "exec", "-T", "postgres",
         "createdb", "-U", user, RESTORE_DB])

    restore = subprocess.run(
        ["docker", "compose", "exec", "-T", "postgres",
         "pg_restore", "-U", user, "-d", RESTORE_DB],
        cwd=REPO_ROOT,
        input=dump,
        capture_output=True,
    )
    if restore.returncode != 0:
        sys.exit(f"pg_restore fallo: {restore.stderr.decode(errors='replace')}")

    count_result = run([
        "docker", "compose", "exec", "-T", "postgres",
        "psql", "-U", user, "-d", RESTORE_DB, "-t", "-c",
        "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'",
    ])
    table_count = count_result.stdout.decode().strip()

    run(["docker", "compose", "exec", "-T", "postgres",
         "dropdb", "-U", user, RESTORE_DB])

    print(f"restore verificado OK: {table_count} tablas restauradas en '{RESTORE_DB}' (ya eliminada)")


if __name__ == "__main__":
    main()
