# Sistema de Ingesta y Análisis de Fundamentals
## Roadmap técnico — Mercados Argentino (BYMA/CEDEARs) y Norteamericano

**Versión:** 1.0
**Contexto:** Desarrollo local, Python, uso interno (equipo reducido)
**Horizonte:** 4-6 meses part-time

---

## 1. Objetivo y alcance

Construir un sistema que ingiera estados financieros trimestrales de empresas cotizantes en EEUU y Argentina, los normalice a un esquema común, calcule métricas derivadas comparables y las exponga en un screener para soporte a decisiones de compra/venta.

**Explícitamente fuera de alcance (v1):**
- Ejecución de órdenes
- Señales automáticas o scoring compuesto (llega en F6, no antes)
- Datos intradiarios o de alta frecuencia
- Renta fija y derivados

### Universo objetivo

| Segmento | Cantidad | Fuente |
|---|---|---|
| US large/mid cap seleccionadas | 50-60 | SEC EDGAR XBRL |
| Panel líder Merval | ~22 | CNV / AIF |
| CEDEARs con liquidez real | ~40 | BYMA (subset del universo US) |

Criterio de inclusión de CEDEARs: volumen diario mediano > umbral a definir en F3. Un CEDEAR ilíquido no es una oportunidad, es una trampa de ejecución.

---

## 2. Principios de diseño (no negociables)

1. **Append-only.** Nunca un `UPDATE` sobre un dato financiero. Toda corrección, reexpresión o cambio de fuente es una fila nueva con `version` y `ingested_at`. Es lo que permite reconstruir qué se sabía en cualquier fecha pasada.
2. **Point-in-time.** Todo dato lleva `filing_date` además de `period_end`. Sin esto, cualquier backtest futuro tiene lookahead bias.
3. **Idempotencia.** Todo job se puede correr N veces sin efectos secundarios. Crítico corriendo en una laptop que se suspende.
4. **Validación en el borde.** Los datos se validan al entrar (Pydantic + chequeos aritméticos), no al consultarse.
5. **Métricas recomputables.** Ninguna métrica derivada se persiste como verdad inmutable; todas se regeneran desde los datos crudos vía dbt.
6. **Separación crudo / normalizado.** Se guarda el payload original (JSON/XML/PDF) siempre. Si el mapeo estaba mal, se reprocesa sin volver a descargar.

---

## 3. Stack definitivo

| Capa | Elección | Nota |
|---|---|---|
| Lenguaje | Python 3.12+ | |
| Gestión deps | `uv` | Reemplaza pip/poetry, mucho más rápido |
| Ingesta HTTP | `httpx` + `tenacity` | Reintentos con backoff |
| Validación | `pydantic` v2 | Esquemas en el borde de ingesta |
| Sistema de registro | **PostgreSQL 16** (Docker) | Append-only, transaccional |
| Motor analítico | **DuckDB** | Lee parquets exportados desde Postgres |
| Transformación | **dbt-core** + `dbt-postgres` | Todas las métricas derivadas |
| Orquestación | `systemd timer` / `launchd` → **Prefect** si crece | Con `Persistent=true` para catch-up |
| Broker US | **`ib_async`** | Fork mantenido de `ib_insync` (archivado en 2024) |
| PDFs CNV | `pdfplumber` + LLM structured output | Con validación aritmética obligatoria |
| Frontend | **Streamlit** | Cambiar a Marimo si molesta el manejo de estado |
| Tests datos | `dbt test` + `pandera` | |
| Acceso remoto socios | **Tailscale** | Streamlit bindeado a la IP del tailnet |
| Backups | `pg_dump` cifrado → almacenamiento cloud | Nightly, con test de restore mensual |

### Alternativa más liviana

Si se quiere arrancar más rápido: **DuckDB solo, sin Postgres**. Ventaja: cero infraestructura, un archivo. Desventaja: un solo escritor concurrente, y migrar a multi-usuario después cuesta. Dado que hay socios que van a leer el dashboard, se recomienda Postgres desde el inicio — el costo incremental es un `docker compose up`.

---

## 4. Estructura del repositorio

```
fundamentals/
├── docker-compose.yml          # postgres + adminer
├── pyproject.toml              # uv
├── .env.example
├── src/
│   ├── ingest/
│   │   ├── edgar/              # SEC XBRL companyfacts
│   │   ├── ibkr/               # ib_async: RESC, ReportsFinStatements
│   │   ├── byma/               # open.bymadata.com.ar
│   │   ├── cnv/                # AIF: descarga + parseo PDF
│   │   └── macro/              # IPC/CER (INDEC), CCL
│   ├── normalize/
│   │   ├── concepts.py         # diccionario de conceptos
│   │   ├── mappings/           # YAML por fuente
│   │   └── inflation.py        # re-expresión NIC 29
│   ├── validate/
│   ├── db/                     # modelos, migraciones (alembic)
│   └── app/                    # Streamlit
├── dbt/
│   ├── models/
│   │   ├── staging/
│   │   ├── intermediate/       # TTM, balances medios
│   │   └── marts/              # métricas finales, screener
│   └── tests/
├── data/
│   ├── raw/                    # payloads originales, inmutables
│   └── exports/                # parquets para DuckDB
├── golden/                     # dataset de validación manual
└── scripts/
```

---

## 5. Modelo de datos (núcleo)

```sql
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
);

CREATE TABLE instruments (
  instrument_id SERIAL PRIMARY KEY,
  company_id    INT REFERENCES companies,
  ticker        TEXT NOT NULL,
  venue         TEXT NOT NULL,          -- 'BYMA' | 'NASDAQ' | 'NYSE'
  kind          TEXT NOT NULL,          -- 'ORD' | 'CEDEAR' | 'ADR'
  currency      CHAR(3) NOT NULL,
  UNIQUE (ticker, venue)
);

-- Ratio de CEDEAR VERSIONADO: usar el ratio actual sobre
-- precios históricos invalida todos los cálculos
CREATE TABLE cedear_ratios (
  instrument_id INT REFERENCES instruments,
  ratio         NUMERIC NOT NULL,       -- CEDEARs por 1 acción
  issuer        TEXT,
  valid_from    DATE NOT NULL,
  valid_to      DATE,
  PRIMARY KEY (instrument_id, valid_from)
);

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
  ipc_at_close    NUMERIC,              -- para re-expresión NIC 29
  raw_path        TEXT NOT NULL,
  UNIQUE (company_id, period_end, source, version)
);

-- Hechos: formato largo, append-only
CREATE TABLE financial_items (
  item_id     BIGSERIAL PRIMARY KEY,
  filing_id   INT REFERENCES filings,
  concept_id  TEXT REFERENCES concepts,
  value       NUMERIC NOT NULL,
  segment     TEXT,                     -- NULL = consolidado
  geography   TEXT,
  ingested_at TIMESTAMPTZ DEFAULT now()
);

-- Diccionario: el activo más valioso del proyecto
CREATE TABLE concepts (
  concept_id  TEXT PRIMARY KEY,         -- 'revenue', 'cfo', 'capex'
  statement   TEXT NOT NULL,            -- 'IS' | 'BS' | 'CF'
  sign        SMALLINT NOT NULL,
  description TEXT
);

CREATE TABLE concept_mappings (
  source     TEXT NOT NULL,
  source_tag TEXT NOT NULL,             -- 'us-gaap:Revenues'
  concept_id TEXT REFERENCES concepts,
  priority   SMALLINT DEFAULT 100,      -- desempate entre tags alternativos
  PRIMARY KEY (source, source_tag)
);

-- Mercado y macro
CREATE TABLE prices (
  instrument_id INT REFERENCES instruments,
  date          DATE NOT NULL,
  close         NUMERIC NOT NULL,
  volume_shares BIGINT,
  volume_ccy    NUMERIC,
  PRIMARY KEY (instrument_id, date)
);

CREATE TABLE fx_rates (
  date   DATE NOT NULL,
  series TEXT NOT NULL,                 -- 'CCL' | 'MEP' | 'A3500'
  value  NUMERIC NOT NULL,
  PRIMARY KEY (date, series)
);

CREATE TABLE inflation_index (
  date DATE PRIMARY KEY,
  ipc  NUMERIC NOT NULL,
  cer  NUMERIC
);

CREATE TABLE estimates (
  company_id  INT REFERENCES companies,
  period_end  DATE NOT NULL,
  metric      TEXT NOT NULL,            -- 'eps' | 'revenue'
  mean        NUMERIC,
  n_analysts  SMALLINT,
  as_of_date  DATE NOT NULL,            -- para medir revisiones
  PRIMARY KEY (company_id, period_end, metric, as_of_date)
);
```

---

## 6. Roadmap por fases

### F0 — Fundaciones · 2 semanas

- [ ] Repo, `uv`, `docker-compose` con Postgres, Alembic
- [ ] DDL completo aplicado
- [ ] Diccionario de conceptos v1: ~80 conceptos normalizados
- [ ] **Golden dataset**: 5 empresas (2 ARG, 3 US) × 8 trimestres cargadas a mano en planilla
- [ ] Framework de tests contra golden dataset
- [ ] Backups automáticos configurados y restore probado una vez

**Criterio de salida:** un query devuelve revenue trimestral de las 5 empresas del golden dataset.

---

### F1 — Ingesta US automatizada · 3 semanas

- [ ] Cliente EDGAR (User-Agent identificable, rate limit 10 req/s)
- [ ] `company_tickers.json` → mapeo ticker/CIK
- [ ] Ingesta `companyfacts` con persistencia del JSON crudo
- [ ] Motor de mapeo XBRL → conceptos, con resolución de *extensions*
- [ ] Manejo de reexpresiones: detectar y versionar, no sobrescribir
- [ ] 50-60 empresas × 20 trimestres

**Criterio de salida:** la ingesta automática reproduce el golden dataset US con discrepancia < 1%. Toda diferencia mayor está explicada por escrito.

> **Riesgo principal:** entre 20% y 30% de los tags XBRL son extensions propias de cada empresa y no mapean a la taxonomía estándar. Presupuestar revisión manual. No hay atajo.

---

### F2 — Métricas derivadas · 2 semanas

- [ ] dbt: staging → intermediate → marts
- [ ] TTM correcto (suma de 4 trimestres, nunca anualización de uno)
- [ ] Balances medios para ratios que mezclan flujo y stock
- [ ] Rentabilidad: ROIC, ROE, DuPont, márgenes
- [ ] Calidad: accruals ratio, CFO/NI, DSO/DIO/DPO, cash conversion cycle
- [ ] Solvencia: deuda neta/EBITDA, cobertura de intereses
- [ ] Valuación: EV bien construido, P/E, EV/EBIT, EV/FCF, FCF yield
- [ ] Percentiles históricos propios (5-10 años) por múltiplo
- [ ] Streamlit v1: screener con filtros y ficha de empresa

**Criterio de salida:** screener usable sobre universo US. Primer entregable con valor real.

---

### F3 — Capa CEDEAR / FX · 2 semanas

- [ ] Ingesta BYMA Open Data (precios, volúmenes)
- [ ] Tabla de ratios versionada, con proceso de detección de cambios
- [ ] CCL implícito por CEDEAR = (precio ARS × ratio) / precio subyacente USD
- [ ] Serie histórica del spread CCL-CEDEAR vs CCL-bonos
- [ ] Métricas de liquidez local: volumen mediano, spread, días sin operar
- [ ] Modelo de costos: comisiones, derechos de mercado, spread FX
- [ ] Vista comparativa: mismo subyacente vía IBKR vs vía CEDEAR

**Criterio de salida:** para cualquier CEDEAR se conoce el fundamental del subyacente y el costo total real de entrada local.

---

### F4 — Argentina · 4-6 semanas · **fase crítica**

- [ ] Módulo de re-expresión NIC 29 con coeficientes IPC
- [ ] Ingesta IPC (INDEC) y CCL histórico
- [ ] Descarga automatizada de estados financieros desde AIF
- [ ] Pipeline de extracción PDF: `pdfplumber` → LLM structured output → validación
- [ ] **Validaciones aritméticas duras:** activo = pasivo + PN; subtotales; variación de caja vs cash flow. Lo que no pasa validación va a cola de revisión manual, nunca a la base
- [ ] RECPAM como concepto separado
- [ ] Series duales: pesos ajustados + USD (CCL)
- [ ] Conceptos y métricas bancarias: NIM, CET1, NPL, P/TBV, exposición a soberano
- [ ] Tabla de eventos regulatorios (RTI, ENRE/ENARGAS) para utilities
- [ ] 22 empresas del panel líder × 12 trimestres

**Criterio de salida:** series comparables trimestre a trimestre del panel líder, validadas contra el golden dataset argentino.

> **Riesgo abierto:** con la desaceleración inflacionaria, Argentina puede dejar de calificar como economía hiperinflacionaria bajo NIC 29 cuando la inflación acumulada de 3 años caiga por debajo del 100%. Eso rompe las series otra vez. Verificar estado actual con FACPCE antes de arrancar la fase y dejar el campo `reporting_std` preparado para versionar el régimen.

---

### F5 — Consenso y eventos · 2 semanas

- [ ] `ib_async`: `RESC` (estimaciones) y `ReportsFinStatements` como validación cruzada
- [ ] Serie histórica de estimaciones con `as_of_date` para medir **revisiones**
- [ ] Sorpresa vs consenso por trimestre
- [ ] Calendario de earnings
- [ ] Form 4 (insiders) desde EDGAR
- [ ] Evolución de acciones en circulación (dilución silenciosa)

**Criterio de salida:** el screener incluye momentum de revisiones de estimaciones, uno de los factores más predictivos a 1-6 meses.

---

### F6 — Capa de decisión

Solo con 20+ trimestres validados en la base.

- [ ] Scoring compuesto: calidad / valuación / momentum de estimaciones
- [ ] Flags de riesgo: Piotroski, Altman Z, Beneish M, divergencia GAAP vs non-GAAP
- [ ] Comparables sectoriales y percentiles propios
- [ ] Alertas configurables
- [ ] Backtest riguroso point-in-time

---

## 7. Consideraciones de operación local

**Suspensión de la máquina.** `cron` pierde jobs si la laptop está dormida. Usar `systemd timer` con `Persistent=true` (Linux) o `launchd` con `StartCalendarInterval` (macOS), más un job de arranque que detecte y complete días faltantes.

**Backups.** Postgres en Docker sobre una laptop es un punto único de falla. `pg_dump` nocturno cifrado a almacenamiento externo. Probar el restore una vez por mes: un backup no verificado no es un backup.

**Acceso de socios.** Tailscale, Streamlit escuchando en la IP del tailnet. Cero exposición a internet, cero costo, funciona desde el celular. No abrir puertos.

**Datos crudos.** `data/raw/` crece rápido. Comprimir y considerar sincronización a almacenamiento barato. Nunca borrar: es lo que permite reprocesar sin volver a descargar.

---

## 8. Nota regulatoria

Compartir la herramienta entre socios para decisiones propias es una cosa. Producir recomendaciones de inversión para terceros, especialmente con contraprestación, es actividad regulada por la CNV y requiere registración como Agente Asesor Global de Inversiones. Si el proyecto evoluciona hacia un producto, conviene asesorarse legalmente antes, no después.

Esto no es asesoramiento legal.

---

## 9. Métricas de éxito del proyecto

| Fase | Métrica verificable |
|---|---|
| F1 | Discrepancia vs golden dataset < 1% |
| F2 | Screener responde en < 2s sobre 60 empresas |
| F4 | ≥ 90% de PDFs pasan validación aritmética automática |
| F5 | Cobertura de estimaciones ≥ 80% del universo US |
| General | Pipeline completo corre sin intervención 30 días seguidos |
