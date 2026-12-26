"""AI Assistant Engine - High-Performance Executive Data Analyst.
Optimized for minimum token consumption, resilient error handling, exponential backoff, and robust fallbacks.
"""
import os
import re
import time
import json
import logging
import requests
from typing import Dict, Any, Optional, List

from django.conf import settings
from django.db import connection
from django.core.serializers.json import DjangoJSONEncoder

from .schema_provider import get_crm_database_schema_context
from .sql_guardrail import validate_and_sanitize_sql
from .query_templates import match_query_template
from .cache_service import get_cached_ai_response, set_cached_ai_response

logger = logging.getLogger(__name__)


def serialize_db_rows(data: list) -> list:
    """Safely converts Decimals, dates, datetimes, and UUIDs to standard JSON-serializable types."""
    if not data:
        return []
    return json.loads(json.dumps(data, cls=DjangoJSONEncoder, default=str))


def sanitize_data_payload(data: list, max_rows: int = 12) -> str:
    """Cleans extra whitespace, removes nulls, and outputs ultra-compact JSON."""
    if not data:
        return "[]"
    
    cleaned = []
    for row in data[:max_rows]:
        cleaned_row = {}
        for k, v in row.items():
            if v is not None and v != "":
                if isinstance(v, str):
                    # Clean excess spaces and newlines
                    cleaned_row[k] = re.sub(r'\s+', ' ', v).strip()
                else:
                    cleaned_row[k] = v
        cleaned.append(cleaned_row)
    
    return json.dumps(cleaned, separators=(',', ':'), ensure_ascii=False)


def get_gemini_api_key() -> Optional[str]:
    """Retrieves Google Gemini API key from company custom key, settings, or environment."""
    try:
        from apps.settings_app.models import SystemSettings
        sys_settings = SystemSettings.get_settings()
        if sys_settings.custom_gemini_api_key and sys_settings.custom_gemini_api_key.strip():
            return sys_settings.custom_gemini_api_key.strip()
    except Exception:
        pass

    key = getattr(settings, 'GEMINI_API_KEY', '') or os.environ.get('GEMINI_API_KEY', '')
    if key and isinstance(key, str) and key.strip():
        return key.strip()
    return None


def call_gemini_api_with_retry(
    payload: dict,
    api_key: str,
    models: Optional[List[str]] = None,
    timeout: int = 6,
    max_retries: int = 2
) -> Dict[str, Any]:
    """
    Executes Gemini API requests with exponential backoff and automatic model fallback.
    - Strict 6s timeout prevents worker blocking.
    - Handles 429 (Rate Limits) and 503 (Unavailable) gracefully with exponential backoff.
    - Extracts prompt, completion, and total tokens from usageMetadata.
    """
    if models is None:
        models = ['gemini-3.1-flash-lite', 'gemini-2.5-flash', 'gemini-flash-latest']

    last_error = "No models attempted"

    for model in models:
        target_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        
        for attempt in range(max_retries + 1):
            try:
                resp = requests.post(
                    target_url,
                    json=payload,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": api_key,
                    },
                    timeout=timeout
                )

                if resp.status_code == 200:
                    res_json = resp.json()
                    usage_meta = res_json.get("usageMetadata", {})
                    prompt_tokens = usage_meta.get("promptTokenCount", 0)
                    completion_tokens = usage_meta.get("candidatesTokenCount", 0)
                    total_tokens = usage_meta.get("totalTokenCount", 0) or (prompt_tokens + completion_tokens)

                    candidates = res_json.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts and "text" in parts[0]:
                            return {
                                "success": True,
                                "text": parts[0]["text"].strip(),
                                "model": model,
                                "prompt_tokens": prompt_tokens,
                                "completion_tokens": completion_tokens,
                                "total_tokens": total_tokens
                            }
                    last_error = f"Model {model} returned empty candidates"
                    break

                # Transient rate limit or server overload -> backoff and retry
                if resp.status_code in (429, 503):
                    last_error = f"Model {model} returned status {resp.status_code}"
                    if attempt < max_retries:
                        backoff = 0.5 * (2 ** attempt)
                        time.sleep(backoff)
                        continue
                    else:
                        break  # Fall back to next model

                last_error = f"Model {model} HTTP {resp.status_code}: {resp.text[:120]}"
                break  # Non-transient error, try next model

            except requests.exceptions.Timeout:
                last_error = f"Model {model} timed out after {timeout}s"
                break  # Timeout, try next model immediately
            except Exception as ex:
                last_error = f"Model {model} exception: {str(ex)}"
                break

    return {"success": False, "error": last_error, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


class AIAssistantEngine:
    """Enterprise AI Text-to-SQL and Executive Synthesis Engine for AQAR CRM.
    Integrates Single-Trip Gemini Generation, Smart Query Caching, and High-Precision Formatting.
    """

    def __init__(self, api_key: Optional[str] = None):
        if api_key is not None:
            self.api_key = api_key.strip() if isinstance(api_key, str) else api_key
        else:
            self.api_key = get_gemini_api_key()
        self.primary_model = getattr(settings, 'GEMINI_MODEL_NAME', 'gemini-flash-lite-latest') or 'gemini-flash-lite-latest'
        self.fallback_models = [
            'gemini-flash-lite-latest',
            'gemini-3.1-flash-lite',
            'gemini-3.5-flash-lite',
            'gemini-2.5-flash',
            'gemini-flash-latest',
        ]
        # Deduplicate while preserving order
        self.models_to_try = list(dict.fromkeys(self.fallback_models))

    def process_user_query(self, user_question: str, history: Optional[list] = None, user: Optional[Any] = None) -> Dict[str, Any]:
        """
        High-Performance Single-Trip Pipeline:
        0. Smart In-Memory Query Cache Check.
        1. Action Intent Detection (Activity staging & Reminders).
        2. Translates natural language to SQL + Dynamic Human Response Template in a SINGLE Gemini call.
        3. Executes SQL via secure DB cursor with self-healing auto-repair.
        4. Formulates executive human response in 0ms by mapping SQL data into Gemini's dynamic template.
        """
        start_time = time.time()
        user_question_clean = user_question.strip()
        cache_user_id = getattr(user, 'id', None) if user else None
        cache_user_scope = self._get_user_cache_scope(user)

        # ── 0. Action Intent Check (Activity Staging / Lead Capture / Lead Updates / Stage Transitions) ──
        try:
            from .action_service import detect_and_stage_ai_action
            action_staged = detect_and_stage_ai_action(user_question_clean, user=user, api_key=self.api_key, history=history)
            if action_staged:
                elapsed_ms = int((time.time() - start_time) * 1000)
                return {
                    "success": True,
                    "content": action_staged["content"],
                    "sql_query": None,
                    "raw_data": action_staged.get("raw_data"),
                    "columns": ["lead_id", "full_name", "phone"],
                    "chart_config": None,
                    "pending_action": action_staged["pending_action"],
                    "execution_time_ms": elapsed_ms,
                    "is_error": False,
                    "from_cache": False
                }
        except Exception as act_err:
            logger.warning(f"Failed to check action intent: {act_err}")

        # ── 1. Smart Cache Check (Sub-20ms, isolated by tenant DB, user, and role scope) ──
        cached_result = get_cached_ai_response(
            user_question_clean,
            user_id=cache_user_id,
            user_scope=cache_user_scope,
        )
        if cached_result:
            return cached_result

        # Check API Key - If missing, fallback to offline templates
        if not self.api_key:
            template = match_query_template(user_question_clean)
            if template:
                try:
                    sql = template["sql"]
                    with connection.cursor() as cursor:
                        cursor.execute(sql)
                        columns = [col[0] for col in cursor.description] if cursor.description else []
                        rows = cursor.fetchall()
                        raw_data = serialize_db_rows([dict(zip(columns, row)) for row in rows])

                    synthesizer = template.get("synthesizer")
                    content = synthesizer(raw_data) if synthesizer else f"تم استخراج **{len(raw_data)}** سجل مطابق لاستفسارك بنجاح."

                    chart_config = None
                    if template.get("chart_type") and raw_data:
                        chart_config = self._build_chart_config(raw_data, template)

                    elapsed_ms = int((time.time() - start_time) * 1000)
                    resp = {
                        "success": True,
                        "content": content,
                        "sql_query": sql,
                        "raw_data": raw_data,
                        "columns": columns,
                        "chart_config": chart_config,
                        "pending_action": None,
                        "execution_time_ms": elapsed_ms,
                        "is_error": False,
                        "from_cache": False,
                    }
                    set_cached_ai_response(
                        user_question_clean,
                        resp,
                        ttl_seconds=180,
                        user_id=cache_user_id,
                        user_scope=cache_user_scope,
                    )
                    return resp
                except Exception:
                    pass

            return {
                "success": False,
                "content": (
                    "⚠️ **مفتاح الذكاء الاصطناعي (Gemini API Key) غير مهيأ حالياً.**\n\n"
                    "يرجى إضافة مفتاح الـ API في ملف `.env` الخاص بالنظام باسم `GEMINI_API_KEY=your_key_here` "
                    "أو من إعدادات النظام للبدء في استخدام المساعد التحليلي الفوري."
                ),
                "sql_query": None,
                "raw_data": None,
                "chart_config": None,
                "pending_action": None,
                "execution_time_ms": int((time.time() - start_time) * 1000),
                "is_error": True,
                "from_cache": False,
            }

        # 2. Step 1: Generate SQL + Dynamic Response Template in a SINGLE Gemini Call
        step1_result = self._generate_sql_and_intent(user_question_clean, history=history)
        if not step1_result.get("success"):
            return {
                "success": False,
                "content": step1_result.get("error", "تعذر معالجة السؤال بواسطة نموذج الذكاء الاصطناعي."),
                "sql_query": None,
                "raw_data": None,
                "chart_config": None,
                "execution_time_ms": int((time.time() - start_time) * 1000),
                "is_error": True,
                "from_cache": False,
            }

        parsed_ai = step1_result["data"]
        raw_sql = parsed_ai.get("s") or parsed_ai.get("sql")
        needs_sql = parsed_ai.get("n", parsed_ai.get("needs_sql", True))

        if not needs_sql or not raw_sql:
            general_reply = parsed_ai.get("tpl") or parsed_ai.get("exp") or parsed_ai.get("explanation") or "أنا مساعدك التحليلي الذكي لنظام AQAR CRM. يمكنك سؤالي عن المبيعات، العقود، المتأخرات، أداء البائعين، والوحدات المتاحة."
            resp = {
                "success": True,
                "content": general_reply,
                "sql_query": None,
                "raw_data": None,
                "chart_config": None,
                "execution_time_ms": int((time.time() - start_time) * 1000),
                "is_error": False,
                "from_cache": False,
            }
            set_cached_ai_response(
                user_question_clean,
                resp,
                ttl_seconds=180,
                user_id=cache_user_id,
                user_scope=cache_user_scope,
            )
            return resp

        # 2 & 3. Steps 2 & 3: Security Validation & DB Execution with Auto-Correction Retry Loop (Up to 2 Retries)
        current_sql = raw_sql
        sanitized_sql = None
        raw_data = []
        columns = []
        execution_success = False
        last_db_error = None
        max_db_retries = 2

        for attempt in range(max_db_retries + 1):
            is_valid, sanitized_sql_cand, guardrail_err = validate_and_sanitize_sql(current_sql)
            if not is_valid:
                last_db_error = guardrail_err or "فشل التحقق الأمني من الاستعلام"
                if attempt < max_db_retries:
                    repair_res = self._repair_sql_query(user_question_clean, current_sql, last_db_error, history=history)
                    if repair_res.get("success") and repair_res["data"].get("s"):
                        current_sql = repair_res["data"]["s"]
                        parsed_ai = repair_res["data"]
                        continue
                return {
                    "success": False,
                    "content": f"⚠️ **تم رفض الاستعلام لأسباب أمنية:** {last_db_error}",
                    "sql_query": current_sql,
                    "raw_data": None,
                    "chart_config": None,
                    "execution_time_ms": int((time.time() - start_time) * 1000),
                    "is_error": True,
                    "from_cache": False,
                }

            sanitized_sql = sanitized_sql_cand

            # Execute Query against Database
            try:
                with connection.cursor() as cursor:
                    cursor.execute(sanitized_sql)
                    if cursor.description:
                        columns = [col[0] for col in cursor.description]
                        rows = cursor.fetchall()
                        raw_data = serialize_db_rows([dict(zip(columns, row)) for row in rows])
                    else:
                        columns = []
                        raw_data = []
                execution_success = True
                break
            except Exception as db_err:
                last_db_error = str(db_err)
                if attempt < max_db_retries:
                    repair_res = self._repair_sql_query(user_question_clean, sanitized_sql, last_db_error, history=history)
                    if repair_res.get("success") and repair_res["data"].get("s"):
                        current_sql = repair_res["data"]["s"]
                        parsed_ai = repair_res["data"]
                        continue
                break

        if not execution_success:
            return {
                "success": False,
                "content": f"⚠️ **حدث خطأ أثناء تنفيذ استعلام قاعدة البيانات (بعد محاولات التصحيح التلقائي):**\n`{last_db_error}`",
                "sql_query": sanitized_sql or current_sql,
                "raw_data": None,
                "chart_config": None,
                "execution_time_ms": int((time.time() - start_time) * 1000),
                "is_error": True,
                "from_cache": False,
            }

        # 4. Step 4: Synthesize Final Arabic Response in 0ms & Chart Config
        synthesis = self._synthesize_response(user_question_clean, sanitized_sql, raw_data, parsed_ai, history=history)
        
        # 5. Record Token Quota Usage
        try:
            from .quota_service import AIQuotaService
            total_prompt = step1_result.get("prompt_tokens", 0)
            total_completion = step1_result.get("completion_tokens", 0)
            total_tokens = step1_result.get("total_tokens", 0) or (total_prompt + total_completion)
            model_used = step1_result.get("model", "gemini-2.5-flash")
            
            AIQuotaService.record_usage(
                user=user,
                session=None,
                query_preview=user_question_clean,
                prompt_tokens=total_prompt,
                completion_tokens=total_completion,
                total_tokens=total_tokens,
                model_used=model_used
            )
        except Exception as q_err:
            logger.warning(f"Failed to record AI token quota usage: {q_err}")

        elapsed_ms = int((time.time() - start_time) * 1000)
        final_response = {
            "success": True,
            "content": synthesis.get("text_summary", "تم استخراج البيانات بنجاح."),
            "sql_query": sanitized_sql,
            "raw_data": raw_data,
            "columns": columns,
            "chart_config": synthesis.get("chart_config"),
            "execution_time_ms": elapsed_ms,
            "is_error": False,
            "from_cache": False,
        }

        # Cache the response for 3 minutes (isolated per tenant DB, user, and scope)
        set_cached_ai_response(
            user_question_clean,
            final_response,
            ttl_seconds=180,
            user_id=cache_user_id,
            user_scope=cache_user_scope,
        )
        return final_response

    @staticmethod
    def _get_user_cache_scope(user: Optional[Any]) -> str:
        """Derives a deterministic role/authorization scope string for cache isolation."""
        if not user:
            return "anon"
        if getattr(user, "is_superuser", False):
            return "superuser"
        if getattr(user, "is_staff", False):
            return "staff"
        role = getattr(user, "role", None)
        if not role:
            try:
                profile = getattr(user, "profile", None)
                role_obj = getattr(profile, "role", None) if profile else None
                role = getattr(role_obj, "name", None) if role_obj else None
            except Exception:
                role = None
        return str(role or "user").strip().lower()

    def _generate_sql_and_intent(self, question: str, history: Optional[list] = None) -> Dict[str, Any]:
        """Calls Gemini API with English prompt, shortened JSON keys, and conversation context."""
        schema_context = get_crm_database_schema_context()

        # Truncate history to strictly last 4 non-boilerplate turns
        history_context = ""
        if history:
            h_lines = []
            for item in history[-4:]:
                content = str(item.get("content", "")).strip()
                # Skip empty or routine greetings
                if len(content) < 3 or content in ('مرحبا', 'أهلا', 'شكرا', 'السلام عليكم'):
                    continue
                role = "User" if item.get("sender") == "user" else "Assistant"
                clean_text = re.sub(r'\s+', ' ', content)[:600]
                h_lines.append(f"- {role}: {clean_text}")
            if h_lines:
                history_context = "CONVERSATION CONTEXT:\n" + "\n".join(h_lines) + "\n\n"

        # Token-Optimized English System Instruction with Single-Trip Dynamic Synthesis
        system_instruction = f"""You are a database expert & executive CRM analyst for AQAR Real Estate CRM.
Convert Arabic user question to a safe, read-only SQL query (SELECT only) AND an executive natural Arabic response template.

RULES:
1. Output JSON ONLY with exact keys:
   - "n": boolean (needs_sql)
   - "s": string (SELECT SQL query)
   - "tpl": string (Concise, natural Arabic response template with {{column_name}} placeholders, e.g. "المبلغ المتوقع تحصيله هو **{{expected_amount}} ج.م**.")
   - "exp": string (brief explanation in Arabic)
   - "ct": string or null ('bar', 'pie', 'doughnut', 'line')
   - "cl": string or null (chart label column)
   - "cv": string or null (chart value column)
2. Follow-up Context & Person Resolution:
   - If the user asks about a person (e.g. "عقود ياسمين خالد", "تفاصيل عقود أحمد محمود") and that person was mentioned in previous conversation context (e.g. as a top seller), identify them as a SALESPERSON and join `auth_user` (`l.assigned_to_id = u.id` or `i.created_by_id = u.id`) filtering by `u.first_name || ' ' || u.last_name LIKE '%name%' OR u.username LIKE '%name%' OR l.full_name LIKE '%name%'`.
3. Entity Primary Keys & Deep Links:
   - When querying leads, contracts, projects, or units, ALWAYS include their numeric IDs in SELECT: `l.id AS lead_id, i.id AS invoice_id, p.id AS project_id, u.id AS unit_id`.
   - In "tpl", format valid CRM markdown links: `[{{client_name}}](/leads/{{lead_id}}/)`, `[{{invoice_number}}](/contracts/{{invoice_id}}/)`, `[{{unit_number}}](/projects/units/{{unit_id}}/)`, `[{{project_name}}](/projects/{{project_id}}/)`.
4. Output "tpl" and "exp" MUST be in pure Arabic.

{schema_context}

{history_context}
REQUIRED JSON OUTPUT STRUCTURE:
{{"n":true,"s":"SELECT ...","exp":"شرح بالعربية","ct":null,"cl":null,"cv":null}}
"""

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": f"{system_instruction}\nUser Question: {question}"}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json"
            }
        }

        api_res = call_gemini_api_with_retry(
            payload=payload,
            api_key=self.api_key,
            models=self.models_to_try,
            timeout=6,
            max_retries=2
        )

        if not api_res.get("success"):
            return {"success": False, "error": f"خطأ أثناء الاتصال بالذكاء الاصطناعي: {api_res.get('error')}"}

        # Defensive JSON parsing and validation
        raw_text = api_res.get("text", "{}")
        # Remove markdown fences if present
        raw_text = re.sub(r'^```json\s*', '', raw_text)
        raw_text = re.sub(r'\s*```$', '', raw_text)

        try:
            parsed_data = json.loads(raw_text)
            if not isinstance(parsed_data, dict):
                return {"success": False, "error": "هيكل الاستجابة غير صالح من النموذج."}
            return {
                "success": True,
                "data": parsed_data,
                "prompt_tokens": api_res.get("prompt_tokens", 0),
                "completion_tokens": api_res.get("completion_tokens", 0),
                "total_tokens": api_res.get("total_tokens", 0),
                "model": api_res.get("model", "gemini-2.5-flash")
            }
        except json.JSONDecodeError:
            return {"success": False, "error": "تعذر قراءة كائن JSON المرتجع من النموذج."}

    def _repair_sql_query(
        self,
        question: str,
        failed_sql: str,
        db_error: str,
        history: Optional[list] = None
    ) -> Dict[str, Any]:
        """Prompts LLM to fix a failed SQL query using the exact database schema and the DB error message."""
        schema_context = get_crm_database_schema_context()

        system_instruction = f"""You are a database expert & SQL debugger for AQAR Real Estate CRM.
A previous SQL query generated for the user question failed during database execution.
Fix the SQL query so it runs successfully on the database.

RULES:
1. Inspect the database error and the schema below carefully.
2. Fix column names, table names, syntax, or join conditions according to the schema.
3. Output JSON ONLY with exact short keys:
   - "n": boolean (needs_sql: true)
   - "s": string (corrected SELECT SQL query)
   - "exp": string (brief explanation of the fix in Arabic)
   - "ct": string or null
   - "cl": string or null
   - "cv": string or null

{schema_context}

FAILED SQL:
{failed_sql}

DATABASE ERROR:
{db_error}

REQUIRED JSON OUTPUT STRUCTURE:
{{"n":true,"s":"CORRECTED_SELECT_SQL","exp":"شرح الإصلاح بالعربية","ct":null,"cl":null,"cv":null}}
"""
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": f"{system_instruction}\nOriginal User Question: {question}"}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json"
            }
        }

        api_res = call_gemini_api_with_retry(
            payload=payload,
            api_key=self.api_key,
            models=self.models_to_try,
            timeout=6,
            max_retries=1
        )

        if not api_res.get("success"):
            return {"success": False, "error": api_res.get("error")}

        raw_text = api_res.get("text", "{}")
        raw_text = re.sub(r'^```json\s*', '', raw_text)
        raw_text = re.sub(r'\s*```$', '', raw_text)

        try:
            parsed = json.loads(raw_text)
            if not isinstance(parsed, dict):
                return {"success": False, "error": "Invalid JSON response structure."}
            norm = {
                "n": bool(parsed.get("n", parsed.get("needs_sql", True))),
                "s": str(parsed.get("s") or parsed.get("sql") or "").strip(),
                "exp": str(parsed.get("exp") or parsed.get("explanation") or "").strip(),
                "ct": parsed.get("ct") or parsed.get("chart_type"),
                "cl": parsed.get("cl") or parsed.get("chart_label_col"),
                "cv": parsed.get("cv") or parsed.get("chart_value_col"),
            }
            return {"success": True, "data": norm}
        except json.JSONDecodeError as json_err:
            return {"success": False, "error": f"JSON parse error during SQL repair: {json_err}"}

    def _build_chart_config(self, data: list, ai_meta: dict) -> Optional[Dict[str, Any]]:
        """Constructs Chart.js configuration dictionary from data rows and chart metadata."""
        if not data:
            return None

        chart_type = ai_meta.get("ct") or ai_meta.get("chart_type")
        if not chart_type:
            return None

        label_col = ai_meta.get("cl") or ai_meta.get("chart_label_col")
        val_col = ai_meta.get("cv") or ai_meta.get("chart_value_col")

        keys = list(data[0].keys())
        if not label_col or label_col not in keys:
            label_col = keys[0]
        if not val_col or val_col not in keys:
            for k in keys:
                if isinstance(data[0][k], (int, float)):
                    val_col = k
                    break
            if not val_col and len(keys) > 1:
                val_col = keys[1]

        if not label_col or not val_col:
            return None

        labels = [str(item.get(label_col, '')) for item in data[:12]]
        values = [float(item.get(val_col, 0) or 0) for item in data[:12]]

        chart_colors = [
            'rgba(59, 130, 246, 0.85)', 'rgba(16, 185, 129, 0.85)',
            'rgba(245, 158, 11, 0.85)', 'rgba(239, 68, 68, 0.85)',
            'rgba(139, 92, 246, 0.85)', 'rgba(14, 165, 233, 0.85)',
            'rgba(236, 72, 153, 0.85)', 'rgba(20, 184, 166, 0.85)'
        ]

        return {
            "type": chart_type,
            "title": ai_meta.get("chart_title") or "رسم بياني توضيحي",
            "data": {
                "labels": labels,
                "datasets": [{
                    "label": ai_meta.get("chart_title") or "القيمة",
                    "data": values,
                    "backgroundColor": chart_colors[:len(labels)],
                    "borderColor": [c.replace('0.85', '1') for c in chart_colors[:len(labels)]],
                    "borderWidth": 1.5,
                    "borderRadius": 6 if chart_type == 'bar' else 0,
                }]
            }
        }

    def _synthesize_response(self, question: str, sql: str, data: list, ai_meta: dict, history: Optional[list] = None) -> Dict[str, Any]:
        """Formats final text summary using Gemini LLM for natural responses, with fast template and local fallback."""
        chart_config = self._build_chart_config(data, ai_meta)
        
        # 1. Fast Single-Trip Dynamic Template Formatting (Only for single scalar exact row)
        dynamic_template = ai_meta.get("tpl")
        if dynamic_template and data and len(data) == 1:
            formatted_text = self._format_dynamic_template(dynamic_template, data, sql, question)
            if formatted_text:
                return {
                    "text_summary": formatted_text,
                    "chart_config": chart_config
                }

        # 2. Primary: Call Gemini LLM directly to formulate natural, human-grade, executive multi-row synthesis!
        if self.api_key and data:
            llm_summary = self._generate_executive_human_summary(question, sql, data, history=history)
            if llm_summary and len(llm_summary.strip()) > 10:
                return {
                    "text_summary": llm_summary,
                    "chart_config": chart_config
                }

        # 3. Fallback to Local Intelligent Synthesizer (0ms, 100% reliable when offline or LLM fails)
        if data and len(data) > 0:
            local_summary = self._generate_intelligent_local_summary(question, sql, data)
            if local_summary:
                return {
                    "text_summary": local_summary,
                    "chart_config": chart_config
                }

        if not data or len(data) == 0:
            return {
                "text_summary": "لم يتم العثور على أي نتائج أو عقود مطابقة في قاعدة البيانات لهذا الاستفسار.",
                "chart_config": None
            }

        return {
            "text_summary": "تم استخراج البيانات بنجاح وموضحة في الجدول أدناه.",
            "chart_config": chart_config
        }

    def _format_dynamic_template(self, tpl: str, data: list, sql: str, question: str) -> Optional[str]:
        """Formats dynamic Gemini template in 0ms using database rows."""
        if not data:
            return "لم يتم العثور على أي نتائج أو سجلات مطابقة في قاعدة البيانات لهذا الاستفسار."

        if not tpl or not isinstance(tpl, str) or '{' not in tpl:
            return None

        try:
            if len(data) == 1:
                row = data[0]
                formatted_row = {}
                for k, v in row.items():
                    if v is None:
                        formatted_row[k] = "-"
                    elif isinstance(v, (int, float)):
                        if isinstance(v, int) or (isinstance(v, float) and v.is_integer()):
                            formatted_row[k] = f"{int(v):,}"
                        else:
                            formatted_row[k] = f"{float(v):,.2f}"
                    else:
                        formatted_row[k] = str(v)

                res = tpl
                for k, formatted_v in formatted_row.items():
                    res = res.replace(f"{{{k}}}", str(formatted_v))

                # Sanitize empty/zero deep-links: [Name](/leads/0/) -> **Name**
                res = re.sub(r'\[([^\]]+)\]\((/leads/0/|/contracts/0/|/projects/0/|/projects/units/0/|-)\)', r'**\1**', res)
                # If all placeholders resolved
                if not re.search(r'\{[a-zA-Z0-9_]+\}', res):
                    return res
                return None

            elif len(data) > 1:
                res = tpl
                res = res.replace("{count}", str(len(data)))
                # If template still has unresolved tokens, return None to use intelligent local summary for multi-rows
                if re.search(r'\{[a-zA-Z0-9_]+\}', res):
                    return None
                return res
        except Exception:
            return None
        return None

    def _generate_executive_human_summary(self, question: str, sql: str, data: list, history: Optional[list] = None) -> str:
        """Calls LLM with English system prompt & compact data, falling back to smart local synthesizer."""
        row_count = len(data)
        if row_count == 0:
            return "لم يتم العثور على أي نتائج أو سجلات مطابقة في قاعدة البيانات لهذا الاستفسار."

        # If API key missing, immediately use local intelligent synthesizer (0ms, 0 tokens)
        if not self.api_key:
            return self._generate_intelligent_local_summary(question, sql, data)

        # Sanitize and compress data payload
        sanitized_json_str = sanitize_data_payload(data, max_rows=10)

        history_context = ""
        if history:
            h_lines = []
            for item in history[-3:]:
                content = str(item.get("content", "")).strip()
                if len(content) < 3:
                    continue
                role = "User" if item.get("sender") == "user" else "Assistant"
                h_lines.append(f"- {role}: {re.sub(r'\s+', ' ', content)[:140]}")
            if h_lines:
                history_context = "CONTEXT:\n" + "\n".join(h_lines) + "\n\n"

        # English System Prompt requesting purely Arabic output
        prompt = f"""You are the Executive AI Strategic Advisor for AQAR Real Estate CRM.
Formulate a professional, natural, concise Arabic response answering the user directly like an expert executive real estate consultant.

{history_context}Current User Question: "{question}"
Database Result ({row_count} rows):
{sanitized_json_str}

OUTPUT GUIDELINES (Output in Arabic Only):
1. Direct Analysis & Findings: State the direct answer and key figures clearly.
2. If about sellers/contracts/clients/installments: specify names, contract numbers, values, and status.
3. CRM Deep Links (Strict Rules):
   - Client/Lead: `[اسم العميل](/leads/{{lead_id}}/{{)` where `lead_id` MUST be the exact numeric integer from the data row (e.g. `[أحمد علي](/leads/12/)`). NEVER use slugs or text names in URLs.
   - Contract: `[CON-00023](/contracts/{{invoice_id}}/{{)` where `invoice_id` MUST be the exact numeric integer from the data row.
   - Project: `[اسم المشروع](/projects/{{project_id}}/{{)` where `project_id` is the numeric integer.
   - Unit: `[وحدة A-115](/projects/units/{{unit_id}}/{{)` where `unit_id` is the numeric integer.
   - STRICT VALIDATION: If numeric ID is missing/null/0, DO NOT make a link at all! Format the name as bold text (e.g. **اسم العميل**).
4. Format financial numbers cleanly (e.g. **11,974,611 ج.م**).
5. STRUCTURE AND LINE BREAKS: When listing items (e.g. installments, contracts, sellers), keep the entire details of ONE item on a single coherent line starting with `1. `, `2. ` etc. Example: `1. العميل [اسم العميل](/leads/12/) — عقد [CON-00005](/contracts/5/): بقيمة **245,536.03 ج.م**، تاريخ الاستحقاق: 2026-08-24 (الحالة: معلق).` Do NOT insert line breaks or nested hyphens inside the same item.
6. 💡 STRATEGIC EXECUTIVE RECOMMENDATIONS:
   If the data shows business opportunities, risk alerts, or actionable insights (e.g. collection priorities, high performing agents, stagnant units), add a short section at the end:
   💡 **التوصيات والقرارات الاستراتيجية المقترحة:**
   - 1 or 2 concise, high-impact executive recommendations based on this data.
7. 💬 SMART FOLLOW-UP QUESTIONS:
   At the very end of your response, provide 2 or 3 short relevant follow-up questions the executive might ask next, formatted exactly like:
   [SUGGESTIONS: السؤال الأول | السؤال الثاني | السؤال الثالث]

Output ONLY the polished Arabic response with the suggestions tag at the end. Do not include markdown codeblocks or JSON.
"""

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 1200,
            }
        }

        api_res = call_gemini_api_with_retry(
            payload=payload,
            api_key=self.api_key,
            models=self.models_to_try,
            timeout=6,
            max_retries=1
        )

        if api_res.get("success") and api_res.get("text"):
            raw_text = api_res["text"]
            # Clean suggestions tag so it doesn't pollute the displayed markdown bubble
            clean_text = re.sub(r'\[SUGGESTIONS:\s*[^\]]+\]', '', raw_text, flags=re.IGNORECASE).strip()
            return clean_text

        # Fallback to local intelligent executive synthesizer (100% reliable)
        return self._generate_intelligent_local_summary(question, sql, data)

    def _generate_intelligent_local_summary(self, question: str, sql: str, data: list) -> str:
        """High-precision local rule-based executive Arabic synthesizer delivering human-grade responses with CRM badges in 0ms."""
        if not data:
            return "لم يتم العثور على أي نتائج أو سجلات مطابقة في قاعدة البيانات لهذا الاستفسار."

        first = data[0]
        keys = set(first.keys())

        # ── Case A: Installments & Due Payments ──
        if any(k in keys for k in ('due_date', 'installment_title', 'overdue_balance')) and any(k in keys for k in ('amount', 'client_name', 'lead_name', 'full_name', 'remaining_amount')):
            lines = [f"تفاصيل الأقساط والمستحقات المطابقة للاستفسار ({len(data)} سجل):\n"]
            for i, row in enumerate(data[:8], 1):
                client = row.get('client_name') or row.get('lead_name') or row.get('full_name') or 'العميل'
                lead_id = row.get('lead_id')
                inv_num = row.get('invoice_number') or row.get('title') or f"قسط {i}"
                raw_inv_id = row.get('invoice_id')
                amt = float(row.get('amount') or row.get('remaining_amount') or row.get('overdue_balance') or row.get('total_amount') or 0)
                rem = float(row.get('remaining_amount') or row.get('overdue_balance') or amt)
                due = row.get('due_date') or ''
                due_txt = f" | الاستحقاق: `{due}`" if due else ""
                client_link = f"[{client}](/leads/{lead_id}/)" if lead_id else f"**{client}**"
                inv_link = f"[{inv_num}](/contracts/{raw_inv_id}/)" if raw_inv_id else f"**{inv_num}**"
                lines.append(f"{i}. 📄 {inv_link} للعميل {client_link} — قسط مستحق بقيمة **{rem:,.2f} ج.م**{due_txt}")
            if len(data) > 8:
                lines.append(f"\n*... وهناك {len(data) - 8} أقساط إضافية موضحة بالجدول أدناه.*")
            return "\n".join(lines)

        # ── Case B: Contract details ──
        if any(k in keys for k in ('invoice_number', 'total_amount', 'contract_date')):
            if len(data) == 1:
                seller = first.get('seller_name') or first.get('seller') or first.get('salesperson') or first.get('created_by') or 'غير محدد'
                client = first.get('client_name') or first.get('client') or first.get('lead_name') or 'العميل'
                lead_id = first.get('lead_id')
                
                inv_num = first.get('invoice_number')
                raw_inv_id = first.get('invoice_id') or first.get('id')
                if not raw_inv_id and inv_num and 'CON-' in str(inv_num):
                    try:
                        clean_num = str(inv_num).replace('CON-', '').lstrip('0')
                        raw_inv_id = int(clean_num) if clean_num else None
                    except Exception:
                        raw_inv_id = None
                invoice_id = raw_inv_id
                if not inv_num:
                    inv_num = f"CON-{invoice_id}" if invoice_id else "العقد"

                proj = first.get('project_name') or first.get('project')
                unit = first.get('unit_number') or first.get('unit')
                
                total = float(first.get('total_amount', 0) or first.get('amount', 0) or 0)
                paid = float(first.get('paid_amount', 0) or 0)
                rem = float(first.get('remaining_amount', 0) or (total - paid))
                paid_pct = (paid / total * 100) if total > 0 else 0
                c_date = first.get('contract_date') or first.get('created_at')
                status = str(first.get('status') or 'active').lower()
                status_ar = {'active': 'ساري ونشط 🟢', 'completed': 'مكتمل ومسدد بالكامل ✅', 'draft': 'مسودة 📝', 'cancelled': 'ملغي ❌'}.get(status, status)

                client_link = f"[{client}](/leads/{lead_id}/)" if lead_id else f"**{client}**"
                inv_link = f"[{inv_num}](/contracts/{invoice_id}/)" if invoice_id else f"**{inv_num}**"

                lines = []
                lines.append("بناءً على سجلات النظام، تفاصيل العقد والمسؤول عنه كالتالي:\n")
                if seller != 'غير محدد':
                    lines.append(f"• 👤 **البائع المسؤول**: **{seller}**")
                lines.append(f"• 📄 **رقم العقد**: {inv_link}")
                lines.append(f"• 🤝 **العميل**: {client_link}")
                if proj or unit:
                    loc = f"مشروع **{proj}**" if proj else ""
                    if unit:
                        loc += f" (وحدة رقم **{unit}**)" if loc else f"وحدة رقم **{unit}**"
                    lines.append(f"• 🏢 **الوحدة والمشروع**: {loc}")
                if total > 0:
                    lines.append(f"• 💰 **القيمة الإجمالية للعقد**: **{total:,.2f} ج.م**")
                if paid > 0 or rem > 0:
                    lines.append(f"• 💵 **المبلغ المسدد**: **{paid:,.2f} ج.م** ({paid_pct:.1f}%)")
                    lines.append(f"• ⏳ **المتبقي غير المحصل**: **{rem:,.2f} ج.م**")
                if c_date:
                    lines.append(f"• 📅 **تاريخ التعاقد**: {c_date}")
                lines.append(f"• 📌 **حالة العقد**: {status_ar}")
                return "\n".join(lines)
            else:
                lines = [f"تم العثور على **{len(data)}** عقود مطابقة للاستفسار:\n"]
                for i, row in enumerate(data[:6], 1):
                    seller = row.get('seller_name') or row.get('seller') or row.get('salesperson')
                    client = row.get('client_name') or row.get('client') or row.get('full_name') or 'العميل'
                    lead_id = row.get('lead_id')
                    inv_num = row.get('invoice_number')
                    raw_inv_id = row.get('invoice_id') or row.get('id')
                    if not raw_inv_id and inv_num and 'CON-' in str(inv_num):
                        try:
                            clean_num = str(inv_num).replace('CON-', '').lstrip('0')
                            raw_inv_id = int(clean_num) if clean_num else None
                        except Exception:
                            raw_inv_id = None
                    inv_id = raw_inv_id
                    if not inv_num:
                        inv_num = f"CON-{inv_id}" if inv_id else "العقد"

                    total = float(row.get('total_amount', 0) or row.get('amount', 0) or 0)
                    paid = float(row.get('paid_amount', 0) or 0)
                    rem = float(row.get('remaining_amount', 0) or (total - paid))
                    inv_link = f"[{inv_num}](/contracts/{inv_id}/)" if inv_id else f"**{inv_num}**"
                    client_link = f"[{client}](/leads/{lead_id}/)" if lead_id else f"**{client}**"
                    seller_txt = f" (البائع: **{seller}**)" if seller else ""
                    lines.append(f"{i}. 📄 {inv_link} للعميل {client_link}{seller_txt} — بقيمة **{total:,.2f} ج.م** (المتبقي: **{rem:,.2f} ج.م**)")
                return "\n".join(lines)

        # ── Case B: Leads / Clients List for a Seller ──
        if any(k in keys for k in ('full_name', 'client_name', 'stage_name', 'current_stage')) and any(k in keys for k in ('phone', 'email', 'lead_id', 'id')):
            seller_str = first.get('seller_name') or ''
            intro = f"قائمة العملاء المسجلين للبائع **{seller_str}** ({len(data)} عميل):" if seller_str else f"قائمة العملاء المطابقة للاستفسار ({len(data)} عميل):"
            lines = [f"📋 **{intro}**\n"]
            for i, row in enumerate(data[:12], 1):
                client = row.get('full_name') or row.get('client_name') or 'عميل'
                lead_id = row.get('lead_id') or row.get('id')
                phone = row.get('phone') or ''
                stage = row.get('stage_name') or row.get('current_stage') or ''
                client_link = f"[{client}](/leads/{lead_id}/)" if lead_id else f"**{client}**"
                stage_badge = f" | المرحلة: `{stage}`" if stage else ""
                phone_txt = f" (📞 {phone})" if phone else ""
                lines.append(f"{i}. 👤 {client_link}{phone_txt}{stage_badge}")
            if len(data) > 12:
                lines.append(f"\n*... وهناك {len(data) - 12} عملاء إضافيين يمكنك مراجعتهم وتصديرهم عبر زر Excel أعلاه.*")
            return "\n".join(lines)

        # ── Case C: Sales Ranking & Top Performers ──
        if any(k in keys for k in ('salesperson', 'seller_name', 'employee_name', 'agent_name')) and any(k in keys for k in ('total_sales', 'sales_volume', 'deals_count', 'contracts_count')):
            lines = ["📊 **ترتيب وإحصائيات أداء المبيعات:**\n"]
            medals = ['🥇', '🥈', '🥉', '4️⃣', '5️⃣']
            for i, row in enumerate(data[:5]):
                name = row.get('salesperson') or row.get('seller_name') or row.get('agent_name') or row.get('employee_name')
                sales = float(row.get('total_sales') or row.get('sales_volume') or 0)
                
                deals_val = None
                for dk in ('deals_count', 'contracts_count', 'deals', 'contracts', 'count'):
                    if dk in row and row[dk] is not None:
                        try:
                            deals_val = int(row[dk])
                            break
                        except (ValueError, TypeError):
                            pass
                
                deals_suffix = f" ({deals_val} صفقات)" if (deals_val is not None and deals_val > 0) else ""
                medal = medals[i] if i < len(medals) else f"{i+1}."
                lines.append(f"{medal} **{name}**: إجمالي مبيعات **{sales:,.2f} ج.م**{deals_suffix}")
            return "\n".join(lines)

        # ── Case D: Overdue Installments ──
        if any(k in keys for k in ('overdue_balance', 'remaining_amount', 'due_date')) and any(k in keys for k in ('client_name', 'lead_name', 'invoice_number')):
            lines = ["⚠️ **تفاصيل الأقساط والمستحقات:**\n"]
            for i, row in enumerate(data[:6], 1):
                client = row.get('client_name') or row.get('lead_name') or 'العميل'
                lead_id = row.get('lead_id')
                inv_id = row.get('invoice_id') or row.get('id')
                inv_num = row.get('invoice_number') or f"CON-{inv_id}"
                amt = float(row.get('overdue_balance') or row.get('remaining_amount') or 0)
                due = row.get('due_date') or ''
                client_link = f"[{client}](/leads/{lead_id}/)" if lead_id else f"**{client}**"
                inv_link = f"[{inv_num}](/contracts/{inv_id}/)" if inv_id else f"**{inv_num}**"
                lines.append(f"{i}. 📄 {inv_link} ({client_link}): مستحق **{amt:,.2f} ج.م** بتاريخ {due}")
            return "\n".join(lines)

        # ── Case E: Single Scalar Metric ──
        if len(data) == 1 and len(data[0]) == 1:
            key, val = list(data[0].items())[0]
            val_formatted = f"{val:,.2f}" if isinstance(val, float) else f"{val:,}" if isinstance(val, int) else str(val)
            return f"النتيجة الإجمالية لاستفسارك: **{val_formatted}**"

        # ── Generic Summary fallback ──
        return f"تم استخراج **{len(data)}** سجل مطابق لاستفسارك بنجاح وموضح تفاصيلها أدناه:"
