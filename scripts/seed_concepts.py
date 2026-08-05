"""Carga (upsert) el diccionario de conceptos v1 en la tabla `concepts`.

Idempotente: se puede correr N veces sin efectos secundarios (principio de
diseno #3 del roadmap). Uso:

    uv run python scripts/seed_concepts.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from normalize.concepts import CONCEPTS  # noqa: E402

UPSERT_SQL = text("""
    INSERT INTO concepts (concept_id, statement, sign, description)
    VALUES (:concept_id, :statement, :sign, :description)
    ON CONFLICT (concept_id) DO UPDATE SET
        statement = EXCLUDED.statement,
        sign = EXCLUDED.sign,
        description = EXCLUDED.description
""")


def main() -> None:
    load_dotenv()
    database_url = os.environ["DATABASE_URL"]
    engine = create_engine(database_url)

    rows = [
        {
            "concept_id": c.concept_id,
            "statement": c.statement,
            "sign": c.sign,
            "description": c.description,
        }
        for c in CONCEPTS
    ]

    with engine.begin() as conn:
        conn.execute(UPSERT_SQL, rows)

    print(f"seeded {len(rows)} concepts")


if __name__ == "__main__":
    main()
