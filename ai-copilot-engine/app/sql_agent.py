import json
import sqlite3
import sqlglot
from sqlglot import exp
from app.config import settings
from app.llm import get_llm_client

SCHEMA_PROMPT = """
Tables in SQLite (SAP CAP CDS):
- sap_erp_copilot_Vendors(ID, tenantCode, vendorCode, name, country, rating, paymentTerm)
- sap_erp_copilot_Materials(ID, tenantCode, materialCode, description, category, unitPrice, stockOnHand, safetyStock)
- sap_erp_copilot_SalesOrders(ID, tenantCode, orderNumber, customer, region, orderDate, status, totalAmount)
- sap_erp_copilot_Deliveries(ID, tenantCode, deliveryCode, vendor_ID, material_ID, expectedDate, actualDate, delayDays, quantity)
"""

def validate_and_scope_sql(sql: str, tenant_code: str) -> str:
    parsed = sqlglot.parse(sql.strip(), read="sqlite")
    if len(parsed) != 1 or not isinstance(parsed[0], exp.Select):
        raise ValueError("Guardrail blocked: only a single SELECT query is allowed.")
    stmt = parsed[0]
    for node in stmt.walk():
        if isinstance(node, (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Alter, exp.Create, exp.Pragma, exp.Attach)):
            raise ValueError("Guardrail blocked: mutating or administrative SQL detected.")
    # Enforce tenantCode filter on every table reference
    for tbl in stmt.find_all(exp.Table):
        if tbl.name and tbl.name.startswith("sap_erp_copilot_"):
            alias_or_tbl = tbl.alias or tbl.name
            cond = exp.EQ(
                this=exp.Column(this=exp.to_identifier("tenantCode"), table=exp.to_identifier(alias_or_tbl)),
                expression=exp.Literal.string(tenant_code),
            )
            stmt = stmt.where(cond)
    if not stmt.args.get("limit"):
        stmt = stmt.limit(100)
    return stmt.sql(dialect="sqlite")

def ask_erp_sql(question: str, tenant_code: str) -> dict:
    client, model = get_llm_client()
    prompt = (
        f"{SCHEMA_PROMPT}\n"
        f"Tenant filter to apply: tenantCode = '{tenant_code}'.\n"
        "Return JSON with keys: sql, chart_type (bar|line|table), x_key, y_key, summary.\n"
        f"Question: {question}"
    )
    resp = client.chat.completions.create(
        model=model,
        response_format={"type": "json_object"},
        temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )
    plan = json.loads(resp.choices[0].message.content)
    safe_sql = validate_and_scope_sql(plan["sql"], tenant_code)

    uri = f"file:{settings.erp_db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute(safe_sql).fetchall()]
    finally:
        conn.close()

    return {
        "source": "ERP Live SQL",
        "sql": safe_sql,
        "chart_type": plan.get("chart_type", "table"),
        "x_key": plan.get("x_key"),
        "y_key": plan.get("y_key"),
        "summary": plan.get("summary", ""),
        "rows": rows,
    }
