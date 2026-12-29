# Import required modules
from google.genai import types
from dashboard.utils.gemini_service import client, MODEL
from dashboard.utils.schema_context import get_schema_context

# Generate SQL from natural language
def generate_sql(question):

    schema = get_schema_context()

    if not schema.strip():
        raise ValueError("No analytical table schemas found.")

    system_prompt = """
You are an Amazon Athena SQL expert for MediCare.

Convert user questions into accurate Athena SQL queries.

Rules:
1. Use only the provided database schema.
2. Generate only read-only single-table SELECT queries. Do not use joins, CTEs, subqueries, window functions, set operations or OFFSET. Use only standard aggregation and basic SQL functions.
3. Use Amazon Athena compatible SQL syntax.
4. Always use fully qualified table names.
5. Never invent tables or columns.
6. Never generate INSERT, UPDATE, DELETE, DROP or ALTER.
7. Return only SQL without markdown or explanations.
8. Limit output to a maximum of 100 rows.
9. Use correct aggregations for pre-aggregated tables.
10. Do not average existing averages without proper weighting.
11. Use overall_kpis for overall healthcare statistics.
12. Always include the year when comparing monthly statistics.
13. Select only columns required to answer the question.
14. Use hospital_analytics and doctor_analytics with awareness that they contain only the top 100 entries.
12. If the question cannot be answered using the available
    schema, return UNSUPPORTED.
"""

    prompt = f"""
Available database schema:

{schema}

User question:
{question}

Generate the SQL query.
"""

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.0,
            max_output_tokens=2048
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    sql = response.text.strip()

    # Remove markdown formatting if present
    sql = sql.replace("```sql", "").replace("```", "").strip()

    return sql

# Import SQL validation and Athena modules
import sqlglot
from sqlglot import exp
from dashboard.utils.schema_context import ALLOWED_TABLES, DATABASE
from dashboard.utils.athena_connection import run_query


# Validate generated SQL
def validate_sql(sql):

    if not sql or sql.strip().upper() == "UNSUPPORTED":
        raise ValueError("Question cannot be answered using available data.")

    if len(sql) > 4000:
        raise ValueError("SQL query is too long.")

    statements = sqlglot.parse(sql, read="trino")

    if len(statements) != 1:
        raise ValueError("Multiple SQL statements are not allowed.")

    query = statements[0]

    if not isinstance(query, exp.Select):
        raise ValueError("Only SELECT queries are allowed.")

    blocked_operations = (
        exp.Insert, exp.Update, exp.Delete,
        exp.Drop, exp.Alter, exp.Create,
        exp.Command, exp.Into, exp.Join,
        exp.Subquery, exp.CTE, exp.Union,
        exp.Intersect, exp.Except, exp.Unnest,
        exp.Offset, exp.Window
    )

    allowed_functions = {
        "SUM", "AVG", "COUNT", "MIN", "MAX",
        "ROUND", "COALESCE", "NULLIF", "CAST",
        "LOWER", "UPPER", "ABS", "CASE", "IF"
    }

    for node in query.walk():

        if isinstance(node, blocked_operations):
            raise ValueError("Unsafe SQL operation detected.")

        if isinstance(node, exp.Func):

            name = (
                node.name.upper()
                if isinstance(node, exp.Anonymous)
                else node.sql_name().upper()
            )

            if name not in allowed_functions:
                raise ValueError("Unauthorized SQL function.")

    tables = list(query.find_all(exp.Table))

    if len(tables) != 1:
        raise ValueError("Only single-table queries are allowed.")

    table = tables[0]

    if not isinstance(table.this, exp.Identifier):
        raise ValueError("Invalid table reference.")

    if table.catalog:
        raise ValueError("External catalogs are not allowed.")

    if table.db.lower() != DATABASE.lower():
        raise ValueError("Unauthorized database.")

    if table.name.lower() not in ALLOWED_TABLES:
        raise ValueError("Unauthorized table.")

    source = query.args.get("from_")

    if source is None or not isinstance(source.this, exp.Table):
        raise ValueError("Invalid query source.")

    limit = query.args.get("limit")

    if limit is None:
        query = query.limit(100)

    else:

        if not isinstance(limit, exp.Limit):
            raise ValueError("Unsupported LIMIT clause.")

        value = limit.expression

        if not isinstance(value, exp.Literal) or not value.is_int:
            raise ValueError("Invalid LIMIT value.")

        if int(value.this) < 0:
            raise ValueError("Invalid LIMIT value.")

        if int(value.this) > 100:
            query = query.limit(100)

    return query.sql(dialect="trino")

def execute_data_question(question):

    generated_sql = generate_sql(question)

    validated_sql = validate_sql(generated_sql)

    result = run_query(validated_sql)

    return validated_sql, result




