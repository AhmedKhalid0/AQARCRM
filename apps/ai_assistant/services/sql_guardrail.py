"""SQL Guardrail & Security Validator.
Ensures zero data mutation and safe execution of AI-generated queries.
"""
import re
import sqlparse
from typing import Tuple, Optional


# Forbidden SQL Keywords that alter schema, mutate data, or execute commands
FORBIDDEN_KEYWORDS = {
    'DELETE', 'DROP', 'UPDATE', 'INSERT', 'ALTER', 'CREATE', 'TRUNCATE',
    'REPLACE', 'GRANT', 'REVOKE', 'EXEC', 'EXECUTE', 'PRAGMA', 'ATTACH',
    'DETACH', 'UPSERT', 'MERGE', 'CALL', 'LOAD_EXTENSION', 'VACUUM'
}


def validate_and_sanitize_sql(raw_sql: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Validates that a given SQL query is safe, read-only (SELECT only),
    and conforms to security policies.
    
    Returns:
        (is_valid: bool, sanitized_sql: Optional[str], error_message: Optional[str])
    """
    if not raw_sql or not raw_sql.strip():
        return False, None, "لم يتم استخراج أي استعلام SQL صالح من السؤال."

    # Clean markdown backticks if present
    cleaned_sql = raw_sql.strip()
    if cleaned_sql.startswith("```sql"):
        cleaned_sql = cleaned_sql[6:]
    elif cleaned_sql.startswith("```"):
        cleaned_sql = cleaned_sql[3:]
    if cleaned_sql.endswith("```"):
        cleaned_sql = cleaned_sql[:-3]
    cleaned_sql = cleaned_sql.strip().rstrip(';')

    # Parse with sqlparse
    parsed = sqlparse.parse(cleaned_sql)
    if not parsed:
        return False, None, "صيغة استعلام الـ SQL غير صالحة."

    if len(parsed) > 1:
        return False, None, "غير مسموح بتنفيذ أكثر من استعلام واحد في نفس الطلب لأسباب أمنية."

    statement = parsed[0]
    statement_type = statement.get_type()

    # Must be SELECT (or WITH CTE followed by SELECT)
    if statement_type != 'SELECT' and not cleaned_sql.upper().startswith(('SELECT', 'WITH')):
        return False, None, f"مرفوض أمنياً: يسمح فقط باستعلامات القراءة (SELECT)، نوع الاستعلام: {statement_type}"

    # Check for forbidden keywords as standalone tokens/words
    tokens_upper = [t.value.upper() for t in statement.flatten() if not t.is_whitespace]
    for token in tokens_upper:
        if token in FORBIDDEN_KEYWORDS:
            return False, None, f"مرفوض أمنياً: يحتوي الاستعلام على تعليمة محظورة ({token})."

    # Enforce LIMIT if not present
    if not re.search(r'\bLIMIT\s+\d+', cleaned_sql, re.IGNORECASE):
        cleaned_sql += " LIMIT 50"

    return True, cleaned_sql, None
