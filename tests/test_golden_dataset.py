"""Tests estructurales sobre golden/. Ver golden/README.md para el contrato.

Estos tests validan forma, no veracidad: que companies.csv y
financial_facts_template.csv tengan las columnas esperadas, que todo
ticker/concept_id referenciado exista, y que ninguna fila con `value`
cargado le falte procedencia. Si el dataset todavia no tiene valores
cargados a mano (estado esperado al cierre de esta sesion), el test que
depende de datos reales hace skip en lugar de fallar.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from normalize.concepts import CONCEPTS_BY_ID  # noqa: E402
from validate.golden import (  # noqa: E402
    COMPANIES_SCHEMA,
    FACTS_TEMPLATE_SCHEMA,
    PROVENANCE_COLUMNS,
    load_companies,
    load_facts_template,
)


def test_companies_schema():
    df = load_companies()
    COMPANIES_SCHEMA.validate(df)


def test_facts_template_schema():
    df = load_facts_template()
    FACTS_TEMPLATE_SCHEMA.validate(df)


def test_facts_reference_known_concepts():
    df = load_facts_template()
    unknown = sorted(set(df["concept_id"]) - set(CONCEPTS_BY_ID))
    assert not unknown, f"concept_id no definidos en normalize/concepts.py: {unknown}"


def test_facts_reference_known_tickers():
    companies = load_companies()
    facts = load_facts_template()
    unknown = sorted(set(facts["ticker"]) - set(companies["ticker"]))
    assert not unknown, f"ticker no presente en golden/companies.csv: {unknown}"


def test_filled_facts_have_complete_provenance():
    df = load_facts_template()
    filled = df[df["value"] != ""]

    if filled.empty:
        pytest.skip(
            "golden dataset sin valores cargados a mano todavia "
            "(ver golden/README.md) — F0 no cierra hasta completarlo"
        )

    for col in PROVENANCE_COLUMNS:
        missing = filled[filled[col] == ""]
        assert missing.empty, (
            f"filas con `value` pero sin `{col}`: "
            f"{missing[['ticker', 'period_end', 'concept_id']].to_dict('records')}"
        )
