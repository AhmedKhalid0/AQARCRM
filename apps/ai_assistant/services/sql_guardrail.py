"""SQL Guardrail & Security Validator.
Ensures zero data mutation, sensitive data protection, table allowlisting, and prompt injection defense.
"""
import re
import sqlparse
from sqlparse import tokens as T
from typing import Tuple, Optional, Set, List


# 1. Forbidden SQL Keywords that alter schema, mutate data, or execute commands
FORBIDDEN_KEYWORDS = {
    'DELETE', 'DROP', 'UPDATE', 'INSERT', 'ALTER', 'CREATE', 'TRUNCATE',
    'REPLACE', 'GRANT', 'REVOKE', 'EXEC', 'EXECUTE', 'PRAGMA', 'ATTACH',
    'DETACH', 'UPSERT', 'MERGE', 'CALL', 'LOAD_EXTENSION', 'VACUUM',
    'COPY', 'INTO', 'EXPLAIN', 'ANALYZE', 'REINDEX', 'SAVEPOINT', 'RELEASE',
    'ROLLBACK', 'COMMIT', 'BEGIN', 'TRANSACTION', 'LOCK', 'SET', 'SHOW',
    'RESET', 'DO', 'LISTEN', 'NOTIFY', 'PREPARE', 'DEALLOCATE',
}

# 1b. Dangerous Database Functions (File I/O, Remote Execution, DoS, Config Leak)
DANGEROUS_DB_FUNCTIONS = {
    'PG_READ_FILE', 'PG_READ_BINARY_FILE', 'PG_LS_DIR', 'PG_STAT_FILE',
    'LO_IMPORT', 'LO_EXPORT', 'LO_GET', 'LO_PUT', 'LO_UNLINK',
    'DBLINK', 'DBLINK_EXEC', 'DBLINK_CONNECT', 'DBLINK_SEND_QUERY',
    'COPY', 'LOAD_EXTENSION', 'PG_SLEEP', 'PG_TERMINATE_BACKEND',
    'PG_CANCEL_BACKEND', 'SET_CONFIG', 'CURRENT_SETTING',
    'QUERY_TO_XML', 'PG_ADVISORY_LOCK',
}

# 2. Blacklisted Internal, Auth, Config & Credential Tables (Zero Access)
SENSITIVE_TABLES_BLACKLIST = {
    'SQLITE_MASTER', 'SQLITE_SCHEMA', 'SQLITE_TEMP_MASTER', 'SQLITE_SEQUENCE', 'SQLITE_STAT1',
    'INFORMATION_SCHEMA',
    'DJANGO_SESSION', 'DJANGO_CONTENT_TYPE', 'DJANGO_MIGRATIONS', 'DJANGO_ADMIN_LOG',
    'DJANGO_CELERY_BEAT_PERIODICTASK', 'DJANGO_CELERY_RESULTS_TASKRESULT',
    'AUTH_PERMISSION', 'AUTH_GROUP', 'AUTH_GROUP_PERMISSIONS',
    'AUTH_USER_USER_PERMISSIONS', 'AUTH_USER_GROUPS',
    'AUDITLOG_LOGENTRY', 'AUTHTOKEN_TOKEN',
    'SAAS_MASTER_TENANT', 'SAAS_MASTER_TENANTBACKUP',
    'SETTINGS_APP_SYSTEMSETTINGS',
    'SMS_SMSGATEWAYCONFIG', 'SMS_SMSCONFIG',
    'VOIP_VOIPCONFIG', 'VOIP_USERVOIPEXTENSION',
    'WHATSAPP_WHATSAPPCONFIG',
    'META_LEADS_METALEADGENCONFIG',
    'CLIENT_PORTAL_CLIENTOTP', 'CLIENT_PORTAL_CLIENTACCOUNT',
    'PG_CATALOG', 'PG_SHADOW', 'PG_AUTHID', 'PG_ROLES', 'PG_STAT_ACTIVITY',
    'PG_USER', 'PG_SETTINGS', 'PG_PROC',
}

# 2b. Explicit Allowlist of Safe CRM Analytical Tables
ALLOWED_TABLE_PREFIXES = (
    'LEADS_',
    'PIPELINE_',
    'PROJECTS_',
    'PAYMENTS_',
    'CHEQUES_',
    'ACTIVITIES_',
    'COMMISSIONS_',
    'CLIENT_REQUESTS_',
    'NOTIFICATIONS_',
)

ALLOWED_EXACT_TABLES = {
    'VOIP_CALLRECORD',
    'SMS_SMSCAMPAIGN',
    'SMS_SMSMESSAGELOG',
    'WHATSAPP_WHATSAPPMESSAGE',
    'WHATSAPP_WHATSAPPCONVERSATION',
    'BROKERS_BROKERCOMPANY',
    'BROKERS_BROKEREMPLOYEE',
    'BROKERS_BROKERCOMMISSION',
    'BROKERS_BROKERUNITHOLD',
    'CLIENT_PORTAL_CONSTRUCTIONMILESTONE',
    'CLIENT_PORTAL_HANDOVERSESSION',
    'CLIENT_PORTAL_SNAGITEM',
    'CLIENT_PORTAL_POSTSALETICKET',
    'ACCOUNTS_USERPROFILE',
    'ACCOUNTS_ROLE',
    'AUTH_USER',
}

# Tables where SELECT * / alias.* is strictly prohibited to prevent dumping sensitive fields
WILDCARD_RESTRICTED_TABLES = {
    'AUTH_USER',
    'BROKERS_BROKERCOMPANY',
}

# Safe public schemas allowed when table names are schema-qualified
ALLOWED_SCHEMAS = {'PUBLIC', 'MAIN'}

# 3. Blacklisted Sensitive Columns (Exact & Substring Detection)
SENSITIVE_COLUMNS_BLACKLIST = {
    'PASSWORD', 'SECRET_KEY', 'TOKEN', 'KEY', 'LAST_LOGIN',
    'VERIFICATION_CODE', 'OTP', 'SESSION_KEY', 'SECRET',
}

SENSITIVE_COLUMN_SUBSTRINGS = (
    'PASSWORD', 'SECRET', 'TOKEN', 'API_KEY', 'ACCESS_KEY',
    'AUTH_TOKEN', 'OTP', 'PIN_CODE', 'SESSION_KEY', 'PRIVATE_KEY',
)

# Clause boundary keywords terminating a FROM table list
_FROM_CLAUSE_TERMINATORS = {
    'WHERE', 'GROUP', 'GROUP BY', 'HAVING', 'ORDER', 'ORDER BY', 'LIMIT',
    'OFFSET', 'UNION', 'UNION ALL', 'INTERSECT', 'EXCEPT', 'ON', 'USING',
    'SET', 'VALUES', 'INTO', 'FOR', 'FETCH', 'WINDOW', 'SELECT',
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


def _clean_identifier(value: str) -> str:
    """Normalizes an SQL identifier token by uppercasing and stripping quotes/brackets."""
    return value.strip().strip('`"\'[]').upper()


def _is_table_allowed(table_name: str, cte_names: Set[str]) -> bool:
    """Checks whether a normalized table name is explicitly allowlisted (or a local CTE)."""
    if table_name in SENSITIVE_TABLES_BLACKLIST:
        return False
    if table_name in cte_names:
        return True
    if table_name in ALLOWED_EXACT_TABLES:
        return True
    return any(table_name.startswith(prefix) for prefix in ALLOWED_TABLE_PREFIXES)


def _extract_cte_names(flat_tokens: List) -> Set[str]:
    """Extracts CTE names defined in top-level WITH clauses so they can be referenced in FROM/JOIN."""
    cte_names: Set[str] = set()
    n = len(flat_tokens)
    depth = 0
    in_with = False
    expect_cte_name = False

    i = 0
    while i < n:
        tok = flat_tokens[i]
        val = tok.value.upper().strip()

        if val == '(':
            depth += 1
        elif val == ')':
            depth = max(0, depth - 1)
        elif depth == 0:
            if val == 'WITH':
                in_with = True
                expect_cte_name = True
            elif in_with:
                if val == 'RECURSIVE' and expect_cte_name:
                    i += 1
                    continue
                if expect_cte_name and tok.ttype not in (T.Punctuation,):
                    # Verify this identifier is followed (optionally after column list) by AS (
                    j = i + 1
                    if j < n and flat_tokens[j].value == '(':
                        col_depth = 1
                        j += 1
                        while j < n and col_depth > 0:
                            if flat_tokens[j].value == '(':
                                col_depth += 1
                            elif flat_tokens[j].value == ')':
                                col_depth -= 1
                            j += 1
                    if j < n and flat_tokens[j].value.upper() == 'AS':
                        cte_names.add(_clean_identifier(tok.value))
                        expect_cte_name = False
                    else:
                        in_with = False
                        expect_cte_name = False
                elif val == ',':
                    expect_cte_name = True
                elif val == 'SELECT':
                    in_with = False
                    expect_cte_name = False
        i += 1

    return cte_names


def _extract_referenced_tables(flat_tokens: List) -> Tuple[List[Tuple[Optional[str], str]], Optional[str]]:
    """
    Extracts all (schema_or_none, table_name) pairs referenced in FROM and JOIN clauses
    (including comma-separated joins and subqueries).
    """
    tables: List[Tuple[Optional[str], str]] = []
    n = len(flat_tokens)
    # Track whether current paren depth is inside a function call (e.g. EXTRACT(YEAR FROM col))
    # vs a subquery (SELECT ...).
    paren_is_subquery_stack: List[bool] = []

    def _read_table_ref(idx: int) -> Tuple[Optional[Tuple[Optional[str], str]], int]:
        if idx >= n:
            return None, idx
        tok = flat_tokens[idx]
        val = tok.value.strip()
        if val == '(' or val == ')' or val == ',' or val == ';':
            return None, idx
        upper_val = val.upper()
        if upper_val in _FROM_CLAUSE_TERMINATORS or upper_val.endswith('JOIN'):
            return None, idx

        first = _clean_identifier(val)
        next_idx = idx + 1
        # Check for schema.table syntax
        if next_idx + 1 < n and flat_tokens[next_idx].value == '.':
            second = _clean_identifier(flat_tokens[next_idx + 1].value)
            return (first, second), next_idx + 2
        return (None, first), next_idx

    i = 0
    while i < n:
        tok = flat_tokens[i]
        val = tok.value.upper().strip()

        if val == '(':
            # Peek next token to see if this opens a subquery (SELECT/WITH) or a function/expression
            next_val = flat_tokens[i + 1].value.upper().strip() if i + 1 < n else ''
            paren_is_subquery_stack.append(next_val in ('SELECT', 'WITH', '('))
            i += 1
            continue
        elif val == ')':
            if paren_is_subquery_stack:
                paren_is_subquery_stack.pop()
            i += 1
            continue

        is_from = (val == 'FROM')
        is_join = (val == 'JOIN' or val.endswith(' JOIN'))

        # Ignore FROM inside non-subquery function calls like EXTRACT(YEAR FROM date_col)
        if is_from and paren_is_subquery_stack and not paren_is_subquery_stack[-1]:
            i += 1
            continue

        if is_from or is_join:
            j = i + 1
            while j < n:
                nxt = flat_tokens[j].value.upper().strip()
                if nxt == '(':
                    # Derived table / subquery; outer loop will inspect its inner FROM/JOIN
                    break
                ref, after_ref = _read_table_ref(j)
                if ref is None:
                    break
                tables.append(ref)
                j = after_ref

                # Skip optional table alias (e.g. `AS u` or `u`)
                if j < n and flat_tokens[j].value.upper().strip() == 'AS':
                    j += 2  # skip AS + alias
                elif j < n:
                    cand = flat_tokens[j].value.upper().strip()
                    if (
                        cand not in _FROM_CLAUSE_TERMINATORS
                        and not cand.endswith('JOIN')
                        and cand not in (',', ')', ';', '(')
                    ):
                        j += 1  # skip implicit alias

                # For FROM clauses, also parse comma-joined tables: FROM t1 a, t2 b
                if is_from and j < n and flat_tokens[j].value == ',':
                    j += 1
                    continue
                break

        i += 1

    return tables, None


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
    does not contain SQL comments or dangerous DB functions, only accesses
    explicitly allowlisted CRM analytical tables, never extracts sensitive columns,
    and blocks wildcard projections on sensitive tables.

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

    if not cleaned_sql:
        return False, None, "لم يتم استخراج أي استعلام SQL صالح من السؤال."

    # Block SQL comments immediately (-- , /* , */)
    if '--' in cleaned_sql or '/*' in cleaned_sql or '*/' in cleaned_sql:
        return False, None, "مرفوض أمنياً: غير مسموح باستخدام تعليقات SQL داخل الاستعلام."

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

    # Flatten non-whitespace tokens
    flat_tokens = [t for t in statement.flatten() if not t.is_whitespace]

    # Reject any embedded semicolon punctuation or SQL comment tokens
    for tok in flat_tokens:
        if tok.ttype in T.Comment:
            return False, None, "مرفوض أمنياً: غير مسموح باستخدام تعليقات SQL داخل الاستعلام."
        if tok.ttype is T.Punctuation and tok.value == ';':
            return False, None, "غير مسموح بتنفيذ أكثر من استعلام واحد في نفس الطلب لأسباب أمنية."

    has_select_wildcard = False

    for idx, tok in enumerate(flat_tokens):
        token_val = tok.value.upper().strip()
        is_string_literal = tok.ttype in T.String.Single

        # Detect SELECT * / SELECT DISTINCT * / SELECT a, * / SELECT alias.* (while allowing COUNT(*))
        if tok.ttype is T.Wildcard or token_val == '*':
            prev_val = flat_tokens[idx - 1].value.upper().strip() if idx > 0 else ''
            if prev_val in ('SELECT', 'DISTINCT', 'ALL', ',', '.') or (
                tok.ttype is T.Wildcard and prev_val != '('
            ):
                has_select_wildcard = True

        if is_string_literal:
            continue

        clean_token = _clean_identifier(tok.value)

        # Check forbidden SQL action keywords
        if token_val in FORBIDDEN_KEYWORDS or clean_token in FORBIDDEN_KEYWORDS:
            return False, None, f"مرفوض أمنياً: يحتوي الاستعلام على تعليمة محظورة ({token_val})."

        # Check dangerous database functions
        if clean_token in DANGEROUS_DB_FUNCTIONS:
            return False, None, f"مرفوض أمنياً: يحتوي الاستعلام على دالة قاعدة بيانات محظورة ({clean_token})."

        # Check blacklisted internal/sensitive tables anywhere in the query
        if clean_token in SENSITIVE_TABLES_BLACKLIST:
            return False, None, f"مرفوض أمنياً: محاولة غير مصرح بها للوصول إلى جدول نظام داخلي محمي ({token_val})."

        # Check exact blacklisted sensitive columns
        for sensitive_col in SENSITIVE_COLUMNS_BLACKLIST:
            if clean_token == sensitive_col or clean_token.endswith(f".{sensitive_col}"):
                return False, None, f"مرفوض أمنياً: محاولة غير مصرح بها لاستخراج بيانات حساسة أو مشفرة ({sensitive_col})."

        # Check substring-based sensitive column detection on identifier tokens
        if clean_token:
            for substr in SENSITIVE_COLUMN_SUBSTRINGS:
                if substr in clean_token:
                    return False, None, f"مرفوض أمنياً: محاولة غير مصرح بها لاستخراج بيانات حساسة أو مشفرة ({substr})."

    # Extract CTE names and all referenced tables, and enforce explicit allowlist
    cte_names = _extract_cte_names(flat_tokens)
    referenced_tables, extract_err = _extract_referenced_tables(flat_tokens)
    if extract_err:
        return False, None, extract_err

    resolved_table_names: Set[str] = set()
    for schema_name, table_name in referenced_tables:
        if schema_name is not None:
            if schema_name in SENSITIVE_TABLES_BLACKLIST:
                return False, None, f"مرفوض أمنياً: محاولة غير مصرح بها للوصول إلى جدول نظام داخلي محمي ({schema_name}.{table_name})."
            if schema_name not in ALLOWED_SCHEMAS:
                return False, None, f"مرفوض أمنياً: محاولة غير مصرح بها للوصول إلى مخطط قاعدة بيانات غير مصرح به ({schema_name})."

        if table_name in SENSITIVE_TABLES_BLACKLIST:
            return False, None, f"مرفوض أمنياً: محاولة غير مصرح بها للوصول إلى جدول نظام داخلي محمي ({table_name})."

        if not _is_table_allowed(table_name, cte_names):
            return False, None, f"مرفوض أمنياً: الجدول ({table_name}) غير مدرج ضمن قائمة الجداول التحليلية المصرح بها."

        resolved_table_names.add(table_name)

    # Block SELECT * / alias.* whenever AUTH_USER or BROKERS_BROKERCOMPANY appears in the query
    if has_select_wildcard and any(tbl in WILDCARD_RESTRICTED_TABLES for tbl in resolved_table_names):
        return False, None, "مرفوض أمنياً: غير مسموح باستخدام SELECT * مع الجداول التي تحتوي على بيانات حساسة؛ يرجى تحديد الأعمدة المصرح بها صراحة."

    # Enforce LIMIT if not present
    if not re.search(r'\bLIMIT\s+\d+', cleaned_sql, re.IGNORECASE):
        cleaned_sql += " LIMIT 50"

    return True, cleaned_sql, None
