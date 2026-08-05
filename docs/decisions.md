# Decisiones y preguntas abiertas — F0

Registro de decisiones tomadas sin poder consultar al usuario en esta
sesion, y de problemas detectados que no se resolvieron por decision propia
(para no inventar un fix a algo que el roadmap deja ambiguo). Revisar antes
de arrancar F1.

## Abiertas — requieren decision del usuario

### 1. `financial_items` no tiene clave de idempotencia

El DDL de la seccion 5 del roadmap, transcripto tal cual en la migracion
inicial, no define ningun `UNIQUE` sobre `financial_items`:

```sql
CREATE TABLE financial_items (
  item_id     BIGSERIAL PRIMARY KEY,
  filing_id   INT REFERENCES filings,
  concept_id  TEXT REFERENCES concepts,
  value       NUMERIC NOT NULL,
  segment     TEXT,
  geography   TEXT,
  ingested_at TIMESTAMPTZ DEFAULT now()
);
```

Sin una restriccion `UNIQUE (filing_id, concept_id, segment, geography)` (o
equivalente), correr el mismo job de ingesta dos veces inserta filas
duplicadas — en tension directa con el principio de diseno #3
("todo job se puede correr N veces sin efectos secundarios"). Ademas, aunque
se agregue ese `UNIQUE`, Postgres no dedupea `NULL` contra `NULL`
(`segment`/`geography` son NULL para hechos consolidados), asi que dos
inserciones "iguales" con ambos campos NULL pasarian el `UNIQUE` sin
problema — technically no error, pero tampoco dedupe real.

No lo resolvi yo porque hay mas de una salida valida y cada una tiene
consecuencias distintas para F1/F2:
- Restriccion `UNIQUE` con `COALESCE(segment, ''), COALESCE(geography, '')`
  (indice funcional) para que NULL se trate como un valor mas.
- Agregar una columna de deduplicacion explicita (ej. hash de
  `(filing_id, concept_id, segment, geography)`).
- Resolver la idempotencia en la capa de aplicacion (upsert manual antes de
  insertar) en vez de en el esquema.

**Decision pendiente:** cual de estas tres (u otra) preferis antes de que
F1 empiece a insertar hechos reales.

### 2. Companias del golden dataset

Elegi 5 companias sin poder consultar (roadmap solo pide "2 ARG, 3 US"):
**AAPL, MSFT, XOM** (US) y **YPFD, BMA** (ARG, panel lider Merval). Son
identificadores publicos reales (CIK verificados de memoria: Apple
0000320193, Microsoft 0000789019, ExxonMobil 0000034088). El `cnv_id` de
YPFD/BMA quedo en `TBD` — no tengo el numero de registro CNV verificado y
prefiero dejarlo vacio a inventarlo.

**Decision pendiente:** confirmar este universo de 5 o cambiarlo antes de
cargar valores a mano.

### 3. El golden dataset sigue sin valores (F0 no cierra)

Ver `golden/README.md`. Cargar valores desde `data.sec.gov`/EDGAR haria la
comparacion de F1 tautologica (mismo origen que el pipeline que se va a
validar); cargar valores de AIF para las argentinas requiere el pipeline de
extraccion de PDF que es trabajo de F4, todavia no existe. Ambas cosas
quedaron con la estructura lista (`golden/companies.csv`,
`golden/financial_facts_template.csv`) y las celdas de valor vacias,
a proposito.

**Decision pendiente:** quien carga los ~64 valores core (8 conceptos x 8
trimestres x las 3 US, minimo) a mano contra el 10-Q/10-K real, y cuando.

## Convenciones ya decididas (documentadas para no re-discutirlas)

### Convencion de signo en `concepts.sign`

- **BS:** `+1` activos, `-1` pasivo y patrimonio → la identidad contable
  `total_assets + total_liabilities + total_equity == 0` deberia cumplirse
  cuando cada termino es la suma de sus componentes ya normalizados a este
  signo. Ver `src/normalize/concepts.py`.
- **IS:** `+1` ingresos/ganancias, `-1` gastos/perdidas → `net_income` debe
  poder reconstruirse como la suma con signo de sus componentes.
- **CF:** `+1` entradas de caja, `-1` salidas → `net_change_in_cash == cfo +
  cfi + cff + effect_of_fx_on_cash`.

Importante: esto define la direccion de cada concepto, no garantiza por si
solo que sumar *todos* los hechos de un filing de a uno vaya a dar cero —
eso requiere que la capa de mapeo (F1) aplique el signo al normalizar el
valor crudo, y que dbt (F2) sea quien arme las validaciones aritmeticas
usando esta convencion. Documentado aca para que quien construya F1/F2 no
tenga que adivinar la semantica de esta columna.

### Alcance de `concepts` v1

Solo hechos que se reportan/etiquetan literalmente en un filing (IS/BS/CF).
Metricas derivadas (EBITDA, ROIC, TTM, percentiles) NO son conceptos: se
recomputan en dbt sobre estos hechos crudos (principio de diseno #5).
Deliberadamente fuera de v1: conceptos bancarios (NIM, CET1, NPL, P/TBV) y
RECPAM — son F4, agregarlos ahi cuando corresponda.

### `sqlalchemy.url` vive solo en `.env`, no en `alembic.ini`

`alembic.ini` tiene `sqlalchemy.url` vacio a proposito; `env.py` lo carga
desde `DATABASE_URL` via `python-dotenv`. Una sola fuente de verdad para la
connection string.

## Deltas Windows (no aplican en el roadmap, que asume Linux/Mac)

- **Scheduling:** el roadmap pide `systemd timer` (Linux) o `launchd`
  (Mac) con `Persistent=true`/`StartCalendarInterval` para sobrevivir la
  suspension de la maquina. En Windows el equivalente es **Task
  Scheduler**, con el trigger configurado "Run task as soon as possible
  after a scheduled start is missed" (checkbox en la pestaña Settings de la
  tarea) — es el analogo funcional de `Persistent=true`. No implementado
  todavia: es tarea de F1 en adelante (orquestacion de la ingesta), no de
  F0.
- **Docker Desktop:** no arrancaba solo al empezar la sesion (el backend de
  WSL2/linuxkit tarda en levantar tras un reinicio de Windows). Se
  arranco manualmente esta sesion (`Start-Process`) y tardo ~5s en quedar
  listo. Si el pipeline de F1+ va a correr desatendido, Task Scheduler
  deberia tambien asegurar que Docker Desktop este arriba antes de
  disparar cualquier job que dependa de Postgres.
- **Backups:** implementados con `docker compose exec ... pg_dump -Fc` +
  cifrado Fernet (libreria `cryptography`) en vez de un cifrado por
  linea de comandos (`gpg`), porque `gpg` no esta garantizado en un host
  Windows limpio. La clave vive en `BACKUP_ENCRYPTION_KEY` en `.env`
  (nunca versionada). Restore probado una vez contra una DB descartable
  en el mismo container (`scripts/restore_verify.py`) — funciono: 12
  tablas restauradas y la DB descartable eliminada correctamente. Falta
  automatizar la corrida nocturna (Task Scheduler) y la corrida mensual
  de verificacion — ambas son configuracion de sistema operativo, no
  codigo, y no se tocaron esta sesion.
