"""Esquemas y helpers de validacion para el golden dataset (golden/).

No valida veracidad de los numeros (eso lo hace un humano al tipear, contra
el documento fuente). Valida que la estructura del dataset sea consistente:
columnas correctas, tickers y concept_id conocidos, y que toda fila con un
`value` cargado tenga su procedencia completa.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pandera.pandas as pa

GOLDEN_DIR = Path(__file__).resolve().parents[2] / "golden"

COMPANIES_SCHEMA = pa.DataFrameSchema(
    {
        "ticker": pa.Column(str, unique=True),
        "legal_name": pa.Column(str),
        "country": pa.Column(str, pa.Check.str_length(2, 2)),
        "cik": pa.Column(str, nullable=True),
        "cnv_id": pa.Column(str, nullable=True),
        "exchange": pa.Column(str),
        "reporting_std": pa.Column(str),
        "fiscal_ye_month": pa.Column(int, pa.Check.in_range(1, 12)),
    }
)

FACTS_TEMPLATE_SCHEMA = pa.DataFrameSchema(
    {
        "ticker": pa.Column(str),
        "period_end": pa.Column(str),
        "concept_id": pa.Column(str),
        "value": pa.Column(str, nullable=True),
        "source_url": pa.Column(str, nullable=True),
        "accession_or_doc": pa.Column(str, nullable=True),
        "page_or_tag": pa.Column(str, nullable=True),
        "entered_by": pa.Column(str, nullable=True),
        "entered_at": pa.Column(str, nullable=True),
    }
)

PROVENANCE_COLUMNS = ["source_url", "accession_or_doc", "entered_by", "entered_at"]


def load_companies() -> pd.DataFrame:
    df = pd.read_csv(GOLDEN_DIR / "companies.csv", dtype=str).fillna("")
    df["fiscal_ye_month"] = df["fiscal_ye_month"].astype(int)
    return df


def load_facts_template() -> pd.DataFrame:
    return pd.read_csv(GOLDEN_DIR / "financial_facts_template.csv", dtype=str).fillna("")
