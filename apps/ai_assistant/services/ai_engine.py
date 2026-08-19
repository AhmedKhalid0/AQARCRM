"""AI Engine Service - Handles Google Gemini API calls, Text-to-SQL generation,
safe execution, and executive response synthesis.
"""
import os
import time
import json
import requests
from typing import Dict, Any, Optional
from django.conf import settings
from django.db import connection

from .schema_provider import get_crm_database_schema_context
from .sql_guardrail import validate_and_sanitize_sql


def get_gemini_api_key() -> Optional[str]:
    """Retrieves Google Gemini API key from settings or environment."""
    key = getattr(settings, 'GEMINI_API_KEY', '') or os.environ.get('GEMINI_API_KEY', '')
    if key and isinstance(key, str) and key.strip():
        return key.strip()
    return None


class AIAssistantEngine:
    """Core AI Executive Data Analyst Service."""

    def __init__(self, api_key: Optional[str] = None):
        if api_key is not None:
            self.api_key = api_key.strip() if isinstance(api_key, str) else api_key
        else:
            self.api_key = get_gemini_api_key()
        self.model_name = getattr(settings, 'GEMINI_MODEL_NAME', 'gemini-1.5-flash')
        self.api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent"

    def process_user_query(self, user_question: str) -> Dict[str, Any]:
        """
        Main pipeline:
        1. Translates natural language question to safe SQL & chart intent.
        2. Executes SQL via secure DB cursor.
        3. Formulates executive summary, data table, and Chart.js configuration.
        """
        start_time = time.time()
        
        if not self.api_key:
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
                "execution_time_ms": int((time.time() - start_time) * 1000),
                "is_error": True,
            }

        # 1. Step 1: Generate SQL & Intent
        step1_result = self._generate_sql_and_intent(user_question)
        if not step1_result.get("success"):
            return {
                "success": False,
                "content": step1_result.get("error", "تعذر معالجة السؤال بواسطة نموذج الذكاء الاصطناعي."),
                "sql_query": None,
                "raw_data": None,
                "chart_config": None,
                "execution_time_ms": int((time.time() - start_time) * 1000),
                "is_error": True,
            }

        parsed_ai = step1_result["data"]
        raw_sql = parsed_ai.get("sql")
        needs_sql = parsed_ai.get("needs_sql", True)

        if not needs_sql or not raw_sql:
            # General CRM conceptual question (no SQL needed)
            general_reply = parsed_ai.get("explanation") or "أنا مساعدك التحليلي الذكي لنظام AQAR CRM. يمكنك سؤالي عن المبيعات، العقود، المتأخرات، أداء البائعين، والوحدات المتاحة."
            return {
                "success": True,
                "content": general_reply,
                "sql_query": None,
                "raw_data": None,
                "chart_config": None,
                "execution_time_ms": int((time.time() - start_time) * 1000),
                "is_error": False,
            }

        # 2. Step 2: Security Validation
        is_valid, sanitized_sql, guardrail_error = validate_and_sanitize_sql(raw_sql)
        if not is_valid:
            return {
                "success": False,
                "content": f"⚠️ **فشل التحقق الأمني من الاستعلام:**\n{guardrail_error}",
                "sql_query": raw_sql,
                "raw_data": None,
                "chart_config": None,
                "execution_time_ms": int((time.time() - start_time) * 1000),
                "is_error": True,
            }

        # 3. Step 3: Execute SQL on DB
        try:
            with connection.cursor() as cursor:
                cursor.execute(sanitized_sql)
                columns = [col[0] for col in cursor.description] if cursor.description else []
                rows = cursor.fetchall()
                raw_data = [dict(zip(columns, row)) for row in rows]
        except Exception as db_err:
            return {
                "success": False,
                "content": f"⚠️ **حدث خطأ أثناء تنفيذ استعلام قاعدة البيانات:**\n`{str(db_err)}`",
                "sql_query": sanitized_sql,
                "raw_data": None,
                "chart_config": None,
                "execution_time_ms": int((time.time() - start_time) * 1000),
                "is_error": True,
            }

        # 4. Step 4: Synthesize Final Arabic Response & Chart Config
        synthesis = self._synthesize_response(user_question, sanitized_sql, raw_data, parsed_ai)
        
        elapsed_ms = int((time.time() - start_time) * 1000)
        return {
            "success": True,
            "content": synthesis.get("text_summary", "تم استخراج البيانات بنجاح."),
            "sql_query": sanitized_sql,
            "raw_data": raw_data,
            "columns": columns,
            "chart_config": synthesis.get("chart_config"),
            "execution_time_ms": elapsed_ms,
            "is_error": False,
        }

    def _generate_sql_and_intent(self, question: str) -> Dict[str, Any]:
        """Calls Gemini API to generate safe SQL from user question."""
        schema_context = get_crm_database_schema_context()

        system_instruction = f"""
أنت خبير قواعد بيانات ومحلل أعمال تنفيذي ذكي لنظام إدارة علاقات العملاء العقاري (AQAR CRM).
مهمتك هي تحويل سؤال المستخدم المكتوب باللغة العربية إلى استعلام SQL دقيق للقراءة فقط (SELECT Only).

قواعد صارمة:
1. ارجع إجابتك بصيغة JSON فقط بدون أي نصوص قبلها أو بعدها.
2. استخدم فقط أسماء الجداول والحقول المذكورة في الـ Schema أدناه.
3. التزم بتوليد استعلامات `SELECT` فقط، وتجنب أي تعليمة تعديل أو مسح.
4. حدد ما إذا كان الاستعلام مناسباً لرسم بياني (chart_type: 'bar', 'pie', 'doughnut', 'line' أو null).
5. إذا كان السؤال عاماً ولا يتطلب استعلام قاعدة بيانات، اجعل "needs_sql": false.

{schema_context}

هيكل الـ JSON المطلوب إرجاعه:
{{
  "needs_sql": true,
  "sql": "SELECT ...",
  "explanation": "شرح موجز جداً باللغة العربية للهدف من الاستعلام",
  "chart_type": "bar" | "pie" | "doughnut" | "line" | null,
  "chart_title": "عنوان الرسم البياني بالعربية",
  "chart_label_col": "اسم الحقل الممثل للتسميات",
  "chart_value_col": "اسم الحقل الممثل للأرقام"
}}
"""

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": f"{system_instruction}\n\nسؤال المستخدم: {question}"}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json"
            }
        }

        try:
            resp = requests.post(
                f"{self.api_url}?key={self.api_key}",
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=15
            )
            if resp.status_code != 200:
                return {"success": False, "error": f"API Error ({resp.status_code}): {resp.text}"}

            res_json = resp.json()
            candidates = res_json.get("candidates", [])
            if not candidates:
                return {"success": False, "error": "لم يرجع النموذج أي إجابة."}

            part_text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "{}")
            parsed_data = json.loads(part_text)
            return {"success": True, "data": parsed_data}

        except Exception as ex:
            return {"success": False, "error": f"خطأ أثناء الاتصال بالذكاء الاصطناعي: {str(ex)}"}

    def _synthesize_response(self, question: str, sql: str, data: list, ai_meta: dict) -> Dict[str, Any]:
        """Formats the final text summary and generates Chart.js configuration."""
        row_count = len(data)
        
        # Build Chart.js config if appropriate
        chart_config = None
        chart_type = ai_meta.get("chart_type")
        label_col = ai_meta.get("chart_label_col")
        val_col = ai_meta.get("chart_value_col")

        if chart_type and data and row_count > 0:
            # Auto-detect label and value cols if missing
            keys = list(data[0].keys())
            if not label_col or label_col not in keys:
                label_col = keys[0]
            if not val_col or val_col not in keys:
                # Find first numeric column
                for k in keys:
                    if isinstance(data[0][k], (int, float)):
                        val_col = k
                        break
                if not val_col and len(keys) > 1:
                    val_col = keys[1]

            if label_col and val_col:
                labels = [str(item.get(label_col, '')) for item in data[:15]]
                values = [float(item.get(val_col, 0) or 0) for item in data[:15]]
                
                chart_colors = [
                    'rgba(59, 130, 246, 0.85)', 'rgba(16, 185, 129, 0.85)',
                    'rgba(245, 158, 11, 0.85)', 'rgba(239, 68, 68, 0.85)',
                    'rgba(139, 92, 246, 0.85)', 'rgba(14, 165, 233, 0.85)',
                    'rgba(236, 72, 153, 0.85)', 'rgba(20, 184, 166, 0.85)'
                ]

                chart_config = {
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

        # Formulate direct summary text
        if row_count == 0:
            text_summary = "لم يتم العثور على أي نتائج أو سجلات مطابقة في قاعدة البيانات لهذا الاستفسار."
        elif row_count == 1 and len(data[0]) == 1:
            # Single scalar number result (e.g. count or sum)
            key, val = list(data[0].items())[0]
            if isinstance(val, (int, float)):
                val_formatted = f"{val:,.2f}" if isinstance(val, float) else f"{val:,}"
            else:
                val_formatted = str(val)
            text_summary = f"النتيجة الإجمالية: **{val_formatted}**"
        else:
            text_summary = f"تم استخراج **{row_count}** سجل مطابق لاستفسارك بنجاح:"

        return {
            "text_summary": text_summary,
            "chart_config": chart_config
        }
