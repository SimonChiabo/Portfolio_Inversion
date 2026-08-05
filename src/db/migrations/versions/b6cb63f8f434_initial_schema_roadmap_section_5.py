"""initial schema (roadmap section 5)

Revision ID: b6cb63f8f434
Revises: 
Create Date: 2026-08-05 21:15:35.824279

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b6cb63f8f434'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema.

    Transcribes roadmap-sistema-fundamentals.md section 5 verbatim.
    Tables are reordered relative to the document (concepts first) so that
    FK-referenced tables exist before the tables that reference them;
    column definitions, types, and constraints are otherwise unchanged.
    """
    op.execute("""
        -- Diccionario: el activo mas valioso del proyecto
        CREATE TABLE concepts (
          concept_id  TEXT PRIMARY KEY,         -- 'revenue', 'cfo', 'capex'
          statement   TEXT NOT NULL,            -- 'IS' | 'BS' | 'CF'
          sign        SMALLINT NOT NULL,
          description TEXT
        )
    """)

    op.execute("""
        -- Identidad
        CREATE TABLE companies (
          company_id      SERIAL PRIMARY KEY,
          cik             TEXT UNIQUE,          -- NULL para argentinas
          cnv_id          TEXT UNIQUE,          -- NULL para US
          legal_name      TEXT NOT NULL,
          country         CHAR(2) NOT NULL,
          sector_gics     TEXT,
          fiscal_ye_month SMALLINT NOT NULL,    -- Apple = 9, Inditex = 1
          reporting_std   TEXT NOT NULL,        -- 'US_GAAP' | 'IFRS' | 'IFRS_IAS29'
          report_currency CHAR(3) NOT NULL
        )
    """)

    op.execute("""
        CREATE TABLE instruments (
          instrument_id SERIAL PRIMARY KEY,
          company_id    INT REFERENCES companies,
          ticker        TEXT NOT NULL,
          venue         TEXT NOT NULL,          -- 'BYMA' | 'NASDAQ' | 'NYSE'
          kind          TEXT NOT NULL,          -- 'ORD' | 'CEDEAR' | 'ADR'
          currency      CHAR(3) NOT NULL,
          UNIQUE (ticker, venue)
        )
    """)

    op.execute("""
        -- Ratio de CEDEAR VERSIONADO: usar el ratio actual sobre
        -- precios historicos invalida todos los calculos
        CREATE TABLE cedear_ratios (
          instrument_id INT REFERENCES instruments,
          ratio         NUMERIC NOT NULL,       -- CEDEARs por 1 accion
          issuer        TEXT,
          valid_from    DATE NOT NULL,
          valid_to      DATE,
          PRIMARY KEY (instrument_id, valid_from)
        )
    """)

    op.execute("""
        -- Presentaciones
        CREATE TABLE filings (
          filing_id       SERIAL PRIMARY KEY,
          company_id      INT REFERENCES companies,
          period_end      DATE NOT NULL,
          period_type     TEXT NOT NULL,        -- 'Q' | 'FY'
          fiscal_quarter  SMALLINT,
          filing_date     DATE NOT NULL,        -- point-in-time
          source          TEXT NOT NULL,        -- 'EDGAR' | 'CNV_AIF' | 'IBKR'
          accounting_std  TEXT NOT NULL,
          currency        CHAR(3) NOT NULL,
          version         SMALLINT DEFAULT 1,   -- reexpresiones
          supersedes      INT REFERENCES filings,
          ipc_at_close    NUMERIC,              -- para re-expresion NIC 29
          raw_path        TEXT NOT NULL,
          UNIQUE (company_id, period_end, source, version)
        )
    """)

    op.execute("""
        -- Hechos: formato largo, append-only
        CREATE TABLE financial_items (
          item_id     BIGSERIAL PRIMARY KEY,
          filing_id   INT REFERENCES filings,
          concept_id  TEXT REFERENCES concepts,
          value       NUMERIC NOT NULL,
          segment     TEXT,                     -- NULL = consolidado
          geography   TEXT,
          ingested_at TIMESTAMPTZ DEFAULT now()
        )
    """)

    op.execute("""
        CREATE TABLE concept_mappings (
          source     TEXT NOT NULL,
          source_tag TEXT NOT NULL,             -- 'us-gaap:Revenues'
          concept_id TEXT REFERENCES concepts,
          priority   SMALLINT DEFAULT 100,      -- desempate entre tags alternativos
          PRIMARY KEY (source, source_tag)
        )
    """)

    op.execute("""
        -- Mercado y macro
        CREATE TABLE prices (
          instrument_id INT REFERENCES instruments,
          date          DATE NOT NULL,
          close         NUMERIC NOT NULL,
          volume_shares BIGINT,
          volume_ccy    NUMERIC,
          PRIMARY KEY (instrument_id, date)
        )
    """)

    op.execute("""
        CREATE TABLE fx_rates (
          date   DATE NOT NULL,
          series TEXT NOT NULL,                 -- 'CCL' | 'MEP' | 'A3500'
          value  NUMERIC NOT NULL,
          PRIMARY KEY (date, series)
        )
    """)

    op.execute("""
        CREATE TABLE inflation_index (
          date DATE PRIMARY KEY,
          ipc  NUMERIC NOT NULL,
          cer  NUMERIC
        )
    """)

    op.execute("""
        CREATE TABLE estimates (
          company_id  INT REFERENCES companies,
          period_end  DATE NOT NULL,
          metric      TEXT NOT NULL,            -- 'eps' | 'revenue'
          mean        NUMERIC,
          n_analysts  SMALLINT,
          as_of_date  DATE NOT NULL,            -- para medir revisiones
          PRIMARY KEY (company_id, period_end, metric, as_of_date)
        )
    """)


def downgrade() -> None:
    """Downgrade schema. Drops in reverse FK-dependency order."""
    op.execute("DROP TABLE estimates")
    op.execute("DROP TABLE inflation_index")
    op.execute("DROP TABLE fx_rates")
    op.execute("DROP TABLE prices")
    op.execute("DROP TABLE concept_mappings")
    op.execute("DROP TABLE financial_items")
    op.execute("DROP TABLE filings")
    op.execute("DROP TABLE cedear_ratios")
    op.execute("DROP TABLE instruments")
    op.execute("DROP TABLE companies")
    op.execute("DROP TABLE concepts")
