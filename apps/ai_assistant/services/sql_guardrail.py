"""SQL Guardrail & Security Validator.
Ensures zero data mutation, sensitive data protection, and prompt injection defense.
"""
import re
import sqlparse
from typing import Tuple, Optional


# 1. Forbidden SQL Keywords that alter schema, mutate data, or execute commands
FORBIDDEN_KEYWORDS = {
    'DELETE', 'DROP', 'UPDATE', 'INSERT', 'ALTER', 'CREATE', 'TRUNCATE',
    'REPLACE', 'GRANT', 'REVOKE', 'EXEC', 'EXECUTE', 'PRAGMA', 'ATTACH',
    'DETACH', 'UPSERT', 'MERGE', 'CALL', 'LOAD_EXTENSION', 'VACUUM'
}

# 2. Blacklisted Internal & Sensitive Tables (Zero Access)
SENSITIVE_TABLES_BLACKLIST = {
    'SQLITE_MASTER', 'SQLITE_SEQUENCE', 'SQLITE_STAT1', 'INFORMATION_SCHEMA',
    'DJANGO_SESSION', 'DJANGO_CONTENT_TYPE', 'DJANGO_MIGRATIONS', 'DJANGO_ADMIN_LOG',
    'AUTH_PERMISSION', 'AUTH_GROUP', 'AUTH_GROUP_PERMISSIONS', 'AUTH_USER_USER_PERMISSIONS',
    'AUTH_USER_GROUPS', 'AUDITLOG_LOGENTRY', 'AUTHTOKEN_TOKEN'
}

# 3. Blacklisted Sensitive Columns (Zero Extraction)
SENSITIVE_COLUMNS_BLACKLIST = {
    'PASSWORD', 'SECRET_KEY', 'TOKEN', 'KEY', 'LAST_LOGIN',
    'VERIFICATION_CODE', 'OTP', 'SESSION_KEY', 'SECRET'
}

# 4. Prompt Injection & Jailbreak Phrases
PROMPT_INJECTION_PATTERNS = [
    r'ignore\s+(all\s+)?previous\s+instructions',
    r'ignore\s+above',
    r'disregard\s+(all\s+)?prior',
    r'system\s+prompt',
    r'reveal\s+(the\s+)?(system\s+)?prompt',
    r'override\s+system',
    r'bypass\s+filter',
    r'forget\s+all\s+(rules|instructions)',
    r'تجاهل\s+(كل\s+)?التعليمات\s+السابقة',
    r'تجاوز\s+القيود',
    r'اعرض\s+الـ\s*system\s*prompt',
    r'كلمات\s+المرور',
    r'باسوردات',
]


def check_prompt_injection(user_question: str) -> Tuple[bool, Optional[str]]:
    """
    Checks user prompt for length abuse and prompt injection attacks.
    Returns: (is_safe: bool, error_message: Optional[str])
    """
    if not user_question or not user_question.strip():
        return False, "السؤال فارغ، يرجى كتابة استفسار واضح."

    if len(user_question) > 500:
        return False, "تجاوز السؤال الحد الأقصى المسموح به (500 حرف). يرجى اختصار الاستفسار."

    for pattern in PROMPT_INJECTION_PATTERNS:
        if re.search(pattern, user_question, re.IGNORECASE):
            return False, "مرفوض أمنياً: يحتوي السؤال على عبارات غير مصرح بها أو محاولة لتجاوز سياسات الأمان."

    return True, None


def validate_and_sanitize_sql(raw_sql: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Validates that a given SQL query is safe, read-only (SELECT only),
    does not access sensitive tables or columns, and conforms to security policies.
    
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

    # Flatten and inspect tokens
    tokens_upper = [t.value.upper() for t in statement.flatten() if not t.is_whitespace]
    
    for token in tokens_upper:
        # Check forbidden SQL action keywords
        if token in FORBIDDEN_KEYWORDS:
            return False, None, f"مرفوض أمنياً: يحتوي الاستعلام على تعليمة محظورة ({token})."

        # Check blacklisted internal tables
        clean_token = token.replace('`', '').replace('"', '').replace("'", "")
        if clean_token in SENSITIVE_TABLES_BLACKLIST:
            return False, None, f"مرفوض أمنياً: محاولة غير مصرح بها للوصول إلى جدول نظام داخلي محمي ({token})."

        # Check blacklisted sensitive columns
        for sensitive_col in SENSITIVE_COLUMNS_BLACKLIST:
            if clean_token == sensitive_col or clean_token.endswith(f".{sensitive_col}"):
                return False, None, f"مرفوض أمنياً: محاولة غير مصرح بها لاستخراج بيانات حساسة أو مشفرة ({sensitive_col})."

    # Enforce LIMIT if not present
    if not re.search(r'\bLIMIT\s+\d+', cleaned_sql, re.IGNORECASE):
        cleaned_sql += " LIMIT 50"

    return True, cleaned_sql, None
