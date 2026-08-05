"""Diccionario de conceptos normalizados v1.

Cubre unicamente hechos que se reportan/etiquetan en los estados financieros
(IS/BS/CF). Metricas derivadas (EBITDA, ROIC, TTM, percentiles, etc.) NO
viven aqui: se recomputan via dbt sobre estos hechos crudos (principio de
diseno #5 del roadmap, sección 2).

Convencion de `sign` (ver docs/decisions.md para el detalle):
  BS:  +1 activos · -1 pasivo y patrimonio
       => total_assets + total_liabilities + total_equity == 0
          (cuando cada uno es la suma de sus componentes, ya con signo)
  IS:  +1 ingresos/ganancias · -1 gastos/perdidas
       => net_income == suma con signo de los componentes de resultado,
          usando solo lineas de detalle (no subtotales como gross_profit,
          operating_income o pretax_income, que tambien llevan +1 pero
          duplicarian el conteo si se suman junto a sus componentes)
  CF:  +1 entradas de caja · -1 salidas de caja
       => net_change_in_cash == cfo + cfi + cff + effect_of_fx_on_cash

  sign = 0 esta reservado para conceptos cuyo signo economico depende del
  hecho puntual (p.ej. resultado por venta de activos: puede ser ganancia
  o perdida) — no normalizar, el valor ya viene con el signo correcto.

Fuera de alcance v1 (quedan para F4): conceptos bancarios (NIM, CET1, NPL,
P/TBV) y RECPAM. No agregar aca sin actualizar el roadmap.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Concept:
    concept_id: str
    statement: str  # 'IS' | 'BS' | 'CF'
    sign: int  # +1 | -1
    description: str


CONCEPTS: list[Concept] = [
    # --- Income Statement -------------------------------------------------
    Concept("revenue", "IS", 1, "Ingresos totales netos"),
    Concept("cost_of_revenue", "IS", -1, "Costo de bienes/servicios vendidos"),
    Concept("gross_profit", "IS", 1, "Subtotal: revenue - cost_of_revenue"),
    Concept("sga_expense", "IS", -1, "Gastos de administracion y ventas"),
    Concept("rd_expense", "IS", -1, "Investigacion y desarrollo"),
    Concept("depreciation_amortization_is", "IS", -1, "D&A reconocida en el estado de resultados"),
    Concept("other_operating_expense", "IS", -1, "Otros gastos operativos no clasificados"),
    Concept("restructuring_charges", "IS", -1, "Cargos por reestructuracion"),
    Concept("impairment_charges", "IS", -1, "Deterioro de activos"),
    Concept("operating_income", "IS", 1, "Subtotal: resultado operativo (EBIT reportado)"),
    Concept("interest_expense", "IS", -1, "Gastos financieros por deuda"),
    Concept("interest_income", "IS", 1, "Ingresos financieros"),
    Concept("equity_in_earnings_affiliates", "IS", 1, "Resultado de inversiones bajo metodo de la participacion"),
    Concept("gain_loss_on_sale_of_assets", "IS", 0, "Resultado por venta de activos; puede ser ganancia o perdida, el signo ya viene correcto en el hecho y no debe normalizarse"),
    Concept("other_nonoperating_income_expense", "IS", 1, "Otros resultados no operativos"),
    Concept("pretax_income", "IS", 1, "Subtotal: resultado antes de impuestos"),
    Concept("income_tax_expense", "IS", -1, "Impuesto a las ganancias"),
    Concept("income_from_continuing_operations", "IS", 1, "Resultado de operaciones continuas"),
    Concept("income_from_discontinued_operations", "IS", 1, "Resultado de operaciones discontinuadas"),
    Concept("net_income", "IS", 1, "Resultado neto total"),
    Concept("net_income_noncontrolling", "IS", -1, "Resultado atribuible a interes no controlante"),
    Concept("net_income_parent", "IS", 1, "Resultado atribuible a la controladora"),
    Concept("preferred_dividends", "IS", -1, "Dividendos preferentes (deduccion para EPS)"),
    Concept("eps_basic", "IS", 1, "Ganancia por accion basica"),
    Concept("eps_diluted", "IS", 1, "Ganancia por accion diluida"),
    Concept("shares_basic", "IS", 1, "Acciones promedio ponderadas basicas"),
    Concept("shares_diluted", "IS", 1, "Acciones promedio ponderadas diluidas"),

    # --- Balance Sheet ------------------------------------------------------
    Concept("cash_and_equivalents", "BS", 1, "Caja y equivalentes"),
    Concept("restricted_cash", "BS", 1, "Caja restringida"),
    Concept("short_term_investments", "BS", 1, "Inversiones corrientes"),
    Concept("accounts_receivable", "BS", 1, "Cuentas a cobrar comerciales"),
    Concept("notes_receivable", "BS", 1, "Documentos a cobrar"),
    Concept("inventory", "BS", 1, "Inventarios"),
    Concept("prepaid_expenses", "BS", 1, "Gastos pagados por adelantado"),
    Concept("other_current_assets", "BS", 1, "Otros activos corrientes"),
    Concept("total_current_assets", "BS", 1, "Subtotal: activo corriente"),
    Concept("ppe_gross", "BS", 1, "Propiedad, planta y equipo, bruto"),
    Concept("accumulated_depreciation", "BS", -1, "Depreciacion acumulada (cuenta regularizadora)"),
    Concept("ppe_net", "BS", 1, "Propiedad, planta y equipo, neto"),
    Concept("operating_lease_rou_assets", "BS", 1, "Activos por derecho de uso (leases operativos)"),
    Concept("goodwill", "BS", 1, "Llave de negocio"),
    Concept("intangible_assets", "BS", 1, "Activos intangibles"),
    Concept("equity_method_investments", "BS", 1, "Inversiones bajo metodo de la participacion"),
    Concept("deferred_tax_assets", "BS", 1, "Activos por impuesto diferido"),
    Concept("other_noncurrent_assets", "BS", 1, "Otros activos no corrientes"),
    Concept("total_noncurrent_assets", "BS", 1, "Subtotal: activo no corriente"),
    Concept("total_assets", "BS", 1, "Subtotal: activo total"),
    Concept("accounts_payable", "BS", -1, "Cuentas a pagar comerciales"),
    Concept("accrued_liabilities", "BS", -1, "Pasivos devengados"),
    Concept("short_term_debt", "BS", -1, "Deuda financiera corriente"),
    Concept("current_portion_lt_debt", "BS", -1, "Porcion corriente de deuda de largo plazo"),
    Concept("operating_lease_liab_current", "BS", -1, "Pasivo por lease operativo, corriente"),
    Concept("deferred_revenue_current", "BS", -1, "Ingresos diferidos, corriente"),
    Concept("other_current_liabilities", "BS", -1, "Otros pasivos corrientes"),
    Concept("total_current_liabilities", "BS", -1, "Subtotal: pasivo corriente"),
    Concept("long_term_debt", "BS", -1, "Deuda financiera no corriente"),
    Concept("operating_lease_liab_noncurrent", "BS", -1, "Pasivo por lease operativo, no corriente"),
    Concept("deferred_tax_liabilities", "BS", -1, "Pasivos por impuesto diferido"),
    Concept("pension_liabilities", "BS", -1, "Pasivos por beneficios post-empleo"),
    Concept("other_noncurrent_liabilities", "BS", -1, "Otros pasivos no corrientes"),
    Concept("total_liabilities", "BS", -1, "Subtotal: pasivo total"),
    Concept("common_stock", "BS", -1, "Capital social"),
    Concept("additional_paid_in_capital", "BS", -1, "Prima de emision"),
    Concept("retained_earnings", "BS", -1, "Resultados acumulados"),
    Concept("treasury_stock", "BS", 1, "Acciones en tesoreria (contra-cuenta de PN)"),
    Concept("accumulated_oci", "BS", -1, "Otros resultados integrales acumulados"),
    Concept("noncontrolling_interest_equity", "BS", -1, "Interes no controlante en el patrimonio"),
    Concept("total_equity", "BS", -1, "Subtotal: patrimonio neto total"),

    # --- Cash Flow ----------------------------------------------------------
    Concept("cfo", "CF", 1, "Subtotal: flujo de caja de operaciones"),
    Concept("depreciation_amortization_cf", "CF", 1, "D&A, ajuste no monetario en CFO"),
    Concept("stock_based_compensation", "CF", 1, "Compensacion en acciones, ajuste no monetario"),
    Concept("deferred_income_taxes_noncash", "CF", 1, "Impuesto diferido, ajuste no monetario"),
    Concept("gain_loss_on_disposal_cf", "CF", 0, "Ajuste no monetario en CFO por resultado de venta de activos; puede ser ganancia o perdida, el signo ya viene correcto en el hecho y no debe normalizarse"),
    Concept("change_in_working_capital", "CF", 1, "Variacion neta de capital de trabajo"),
    Concept("other_operating_noncash", "CF", 1, "Otros ajustes no monetarios en CFO"),
    Concept("capex", "CF", -1, "Inversion en propiedad, planta y equipo"),
    Concept("acquisitions_net_of_cash", "CF", -1, "Adquisiciones de negocios, netas de caja adquirida"),
    Concept("purchases_of_investments", "CF", -1, "Compras de inversiones"),
    Concept("proceeds_from_sale_of_investments", "CF", 1, "Ventas/vencimientos de inversiones"),
    Concept("other_investing", "CF", 1, "Otros flujos de inversion"),
    Concept("cfi", "CF", 1, "Subtotal: flujo de caja de inversion"),
    Concept("debt_issuance", "CF", 1, "Emision de deuda"),
    Concept("debt_repayment", "CF", -1, "Repago de deuda"),
    Concept("proceeds_from_issuance_of_stock", "CF", 1, "Emision de acciones"),
    Concept("share_repurchases", "CF", -1, "Recompra de acciones"),
    Concept("dividends_paid", "CF", -1, "Dividendos pagados"),
    Concept("other_financing", "CF", 1, "Otros flujos de financiamiento"),
    Concept("cff", "CF", 1, "Subtotal: flujo de caja de financiamiento"),
    Concept("effect_of_fx_on_cash", "CF", 1, "Efecto de tipo de cambio sobre la caja"),
    Concept("net_change_in_cash", "CF", 1, "Subtotal: variacion neta de caja del periodo"),
]

CONCEPTS_BY_ID: dict[str, Concept] = {c.concept_id: c for c in CONCEPTS}

assert len(CONCEPTS_BY_ID) == len(CONCEPTS), "concept_id duplicado en el diccionario"
