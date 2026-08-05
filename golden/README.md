# Golden dataset (F0)

Ground truth manual, independiente de cualquier pipeline automatico. Su unico
proposito es servir de vara de medir para el criterio de salida de F1:
"la ingesta automatica reproduce el golden dataset con discrepancia < 1%".

## Regla dura

**Nunca completar `value` copiando el output de un pipeline que este mismo
dataset va a validar.** Si `value` viene de `data.sec.gov`/EDGAR (la misma
fuente que usara el ingestor de F1), la comparacion se vuelve tautologica y
el criterio de salida deja de medir nada. La fuente valida es el documento
de la presentacion en si (10-Q/10-K, PDF de AIF), leido y tipeado a mano.

## Estado actual

- `companies.csv`: 5 empresas (3 US, 2 ARG) con identificadores publicos.
  `cnv_id` de las argentinas queda `TBD`: no se verifico el ID de registro
  CNV real, no inventar.
- `financial_facts.csv`: grilla vacia de 5 empresas x 8 trimestres
  x 8 conceptos core (revenue, net_income, total_assets, total_liabilities,
  total_equity, cfo, capex, eps_diluted). Todas las celdas `value` estan
  vacias a proposito.
- Companias argentinas (YPFD, BMA): fuente son los PDFs de AIF, que requieren
  el pipeline de extraccion de F4 (no existe todavia). Filas identificadas,
  cero valores.
- Companias US (AAPL, MSFT, XOM): `source_url` y `accession_or_doc` ya estan
  pre-completados para las 192 filas (3 empresas x 8 trimestres x 8
  conceptos), apuntando al documento real del 10-Q/10-K en EDGAR (no a la
  API JSON — es la misma fuente que usara el ingestor de F1, usarla para
  poblar el golden dataset lo volveria circular). `period_end` de AAPL se
  ajusto a la fecha real de cierre fiscal reportada (año fiscal termina en
  septiembre), MSFT y XOM ya coincidian con el trimestre calendario. Falta
  unicamente: abrir el link, leer el numero, y completar `value`,
  `page_or_tag` (pagina donde esta), `entered_by` y `entered_at`.

  **Convencion de signo al tipear `value`** (ver `src/normalize/concepts.py`):
  `total_liabilities`, `total_equity` y `capex` van **negativos** aunque el
  filing los muestre como magnitud positiva. `revenue`, `net_income`,
  `total_assets`, `cfo` y `eps_diluted` van tal cual aparecen.

  **Trimestres donde el filing es un 10-K (anual), no un 10-Q trimestral** —
  para `revenue`, `net_income`, `cfo` y `capex` en estas filas, el 10-K solo
  trae la cifra del año completo; hay que sacar el trimestre del comunicado
  de resultados (8-K) o restar los tres 10-Q anteriores. `total_assets`,
  `total_liabilities` y `total_equity` no tienen este problema (son una foto
  a esa fecha, estan directo en el 10-K):
  - AAPL: trimestre con cierre 2024-09-28 y 2025-09-27
  - MSFT: trimestre con cierre 2024-06-30 y 2025-06-30
  - XOM: trimestre con cierre 2024-12-31 y 2025-12-31

## Consecuencia

El criterio de salida de F0 ("un query devuelve revenue trimestral de las
5 empresas del golden dataset") **no esta cumplido**: falta la carga manual.
Es trabajo humano intencional, no un paso que se pueda automatizar sin
romper el proposito del dataset.
