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
- `financial_facts_template.csv`: grilla vacia de 5 empresas x 8 trimestres
  x 8 conceptos core (revenue, net_income, total_assets, total_liabilities,
  total_equity, cfo, capex, eps_diluted). Todas las celdas `value` estan
  vacias a proposito.
- Companias argentinas (YPFD, BMA): fuente son los PDFs de AIF, que requieren
  el pipeline de extraccion de F4 (no existe todavia). Filas identificadas,
  cero valores.
- Companias US (AAPL, MSFT, XOM): se pueden completar a mano leyendo el
  10-Q/10-K correspondiente en EDGAR (no via API/JSON, sino el documento).
  Al completar una celda, llenar tambien `source_url` (link al filing en
  EDGAR), `accession_or_doc` (numero de accession), `page_or_tag`,
  `entered_by` y `entered_at`.

## Consecuencia

El criterio de salida de F0 ("un query devuelve revenue trimestral de las
5 empresas del golden dataset") **no esta cumplido**: falta la carga manual.
Es trabajo humano intencional, no un paso que se pueda automatizar sin
romper el proposito del dataset.
