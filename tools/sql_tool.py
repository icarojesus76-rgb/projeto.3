"""
SQL Tool for Production Data Queries
Natural Language to SQL generation with validation
"""

import os
import re
from typing import Dict, Any, Optional

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.tools import tool
from dotenv import load_dotenv


load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://oguser:ogpass@localhost:5432/og_production")

# Database schema context for SQL generation
DB_SCHEMA_CONTEXT = """
DATABASE SCHEMA:

Tables:
1. fields
   - id (INTEGER PRIMARY KEY)
   - name (VARCHAR) - field name (e.g., 'Marlim', 'Tupi')
   - basin (VARCHAR) - basin name (e.g., 'Campos', 'Santos')
   - operator (VARCHAR) - operating company
   - country (VARCHAR) - country (default 'Brazil')
   - water_depth_m (DECIMAL) - water depth in meters

2. wells
   - id (INTEGER PRIMARY KEY)
   - well_name (VARCHAR) - unique well identifier (e.g., '1-MLS-001')
   - field_id (INTEGER FOREIGN KEY) - references fields.id
   - well_type (VARCHAR) - 'producer', 'injector', or 'observation'
   - completion_date (DATE) - well completion date
   - total_depth_m (DECIMAL) - total measured depth in meters
   - reservoir (VARCHAR) - reservoir name
   - latitude (DECIMAL) - well location latitude
   - longitude (DECIMAL) - well location longitude

3. production_daily
   - id (INTEGER PRIMARY KEY)
   - well_id (INTEGER FOREIGN KEY) - references wells.id
   - date (DATE) - production date
   - oil_bbl (DECIMAL) - oil production in barrels per day
   - gas_mcf (DECIMAL) - gas production in thousand cubic feet per day
   - water_bbl (DECIMAL) - water production in barrels per day
   - gor_scf_bbl (DECIMAL) - gas-oil ratio in scf/bbl
   - wct_fraction (DECIMAL) - water cut as fraction (0.0 to 1.0)
   - wellhead_pressure_psi (DECIMAL) - wellhead pressure in psi
   - choke_size_in (DECIMAL) - choke size in inches
   - status (VARCHAR) - 'flowing', 'shut-in', or 'workover'

4. reservoir_pressure
   - id (INTEGER PRIMARY KEY)
   - well_id (INTEGER FOREIGN KEY) - references wells.id
   - date (DATE) - test date
   - bhp_psi (DECIMAL) - bottomhole pressure in psi
   - bht_f (DECIMAL) - bottomhole temperature in Fahrenheit
   - test_type (VARCHAR) - 'PBU', 'DST', or 'RFT'

Relationships:
- wells.field_id → fields.id
- production_daily.well_id → wells.id
- reservoir_pressure.well_id → wells.id

Always JOIN wells and fields tables when querying well or field names.
"""


SQL_GENERATION_PROMPT = f"""You are a SQL query generator for an oil and gas production database.

Generate only safe SELECT statements (no INSERT, UPDATE, DELETE, DROP, or ALTER).
Always JOIN wells and fields tables when well/field names are involved.
Include proper units in column aliases (e.g., oil_bbl_per_day, pressure_psi).
Limit results to 500 rows unless specified.
For time series queries, always ORDER BY date ASC.

Use the following schema:
{DB_SCHEMA_CONTEXT}

Generate a SQL query to answer this question:
{{question}}

Return only the SQL query without any markdown formatting or explanation."""


# SQL injection patterns to block
BLOCKED_PATTERNS = [
    r'\bDROP\b',
    r'\bDELETE\b',
    r'\bINSERT\b',
    r'\bUPDATE\b',
    r'\bTRUNCATE\b',
    r'\bALTER\b',
    r'\bCREATE\b',
    r'\bEXEC\b',
    r'\bEXECUTE\b',
    r'--',
    r';;',
    r'\bGRANT\b',
    r'\bREVOKE\b',
    r'\bUNION\b.*\bSELECT\b',
]


def validate_sql(query: str) -> tuple[bool, str]:
    """
    Validate SQL query to prevent injection and destructive operations.

    Args:
        query: SQL query string to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    query_upper = query.upper()

    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, query_upper, re.IGNORECASE):
            return False, f"Blocked SQL pattern detected: {pattern}"

    # Must start with SELECT
    if not query_upper.strip().startswith('SELECT'):
        return False, "Only SELECT queries are allowed"

    return True, ""


def generate_sql(question: str) -> str:
    """
    Generate SQL query from natural language question.

    Args:
        question: User question in natural language

    Returns:
        Generated SQL query string
    """
    # Use Google Gemini instead of OpenAI
    # gemini-1.0-pro is the free tier compatible model
    llm = ChatGoogleGenerativeAI(
        model="gemini-1.0-pro",
        temperature=0,
        max_output_tokens=512,
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )

    prompt = SQL_GENERATION_PROMPT.format(question=question)
    response = llm.invoke(prompt)

    # Strip markdown code fences if present
    sql = response.content.strip()
    if sql.startswith("```sql"):
        sql = sql[6:]
    elif sql.startswith("```"):
        sql = sql[3:]
    if sql.endswith("```"):
        sql = sql[:-3]

    return sql.strip()


def execute_sql(query: str) -> tuple[Optional[pd.DataFrame], str]:
    """
    Execute SQL query and return results as DataFrame.

    Args:
        query: SQL query to execute

    Returns:
        Tuple of (DataFrame or None, error_message)
    """
    try:
        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            df = pd.read_sql(text(query), conn)
        engine.dispose()
        return df, ""
    except SQLAlchemyError as e:
        return None, f"Database error: {str(e)}"
    except Exception as e:
        return None, f"Error: {str(e)}"


def format_results(df: pd.DataFrame) -> str:
    """
    Format DataFrame as markdown table.

    Args:
        df: DataFrame to format

    Returns:
        Markdown formatted table string
    """
    if df is None or df.empty:
        return "No results found."

    # Format numeric columns for display
    df_display = df.copy()

    # Format float columns
    for col in df_display.columns:
        if df_display[col].dtype == 'float64':
            df_display[col] = df_display[col].apply(
                lambda x: f"{x:.2f}" if pd.notna(x) else "N/A"
            )

    # Use tabulate for nice formatting
    try:
        from tabulate import tabulate
        return tabulate(df_display, headers='keys', tablefmt='pipe', showindex=False)
    except ImportError:
        return df_display.to_markdown(index=False)


@tool
def production_sql_tool(question: str) -> Dict[str, Any]:
    """
    Query production data using natural language.

    This tool converts natural language questions about oil and gas production
    into SQL queries, executes them against the PostgreSQL database, and returns
    formatted results with metadata.

    Args:
        question: Natural language question about production data.
                  Examples:
                  - "What is the average daily oil production of Marlim field?"
                  - "Show me the production history for well 1-MLS-001"
                  - "Which wells have water cut above 80%?"

    Returns:
        Dictionary containing:
        - text: Formatted markdown table of results
        - sql: The generated SQL query
        - dataframe: pandas DataFrame for chart rendering
        - row_count: Number of rows returned
        - columns: List of column names
    """
    # Generate SQL query
    sql_query = generate_sql(question)

    # Validate SQL
    is_valid, error_msg = validate_sql(sql_query)
    if not is_valid:
        return {
            "text": f"Error: {error_msg}",
            "sql": sql_query,
            "dataframe": None,
            "row_count": 0,
            "columns": []
        }

    # Execute query
    df, error_msg = execute_sql(sql_query)
    if error_msg:
        return {
            "text": f"Error executing query: {error_msg}",
            "sql": sql_query,
            "dataframe": None,
            "row_count": 0,
            "columns": []
        }

    # Format results
    text_output = format_results(df)
    row_count = len(df) if df is not None else 0
    columns = list(df.columns) if df is not None else []

    return {
        "text": text_output,
        "sql": sql_query,
        "dataframe": df,
        "row_count": row_count,
        "columns": columns
    }


# For direct testing
if __name__ == "__main__":
    test_questions = [
        "What is the average daily oil production of Marlim field in the last 3 months?",
        "Which wells have water cut above 80%?",
        "Show me the production history of well 1-MLS-001 for the last 6 months"
    ]

    for q in test_questions:
        print(f"\n{'='*60}")
        print(f"Question: {q}")
        print('='*60)
        result = production_sql_tool.invoke(q)
        print(result["text"])
        print(f"\nSQL: {result['sql']}")
        print(f"Rows: {result['row_count']}")
