"""AQAR CRM - AI Interactive Action Service (LLM-First Dynamic Entity Extractor & Conversational Memory)
Uses Google Gemini LLM for deep semantic Named Entity Recognition (NER), intent classification,
and conversational context memory, with instant zero-cost regex fallback when offline.

Supports:
1. Quick Lead Capture with Deduplication & Auto-Scoring (create_lead)
2. Lead Data Modification & Budget Updates with Context Memory (update_lead)
3. Pipeline Stage Transitions with Audit & Notifications (change_stage)
4. Activity & Reminder Scheduling (create_activity)
"""
import re
import json
import logging
from decimal import Decimal
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple

from django.utils import timezone
from django.db.models import Q
from apps.leads.models import Lead, LeadAuditLog
from apps.pipeline.models import Stage, LeadStageHistory
from apps.activities.models import Activity, ActivityType
from apps.projects.models import Project, UnitType
from apps.leads.scoring import calculate_lead_score
from .ai_engine import call_gemini_api_with_retry, get_gemini_api_key

logger = logging.getLogger(__name__)


def parse_arabic_number(text: str) -> Optional[Decimal]:
    """Parses Arabic number strings like '6 مليون', '500 ألف', '4.5 مليون', 'مليونين' into Decimal."""
    if not text:
        return None
    text_clean = text.replace(',', '').strip()

    if 'مليونين' in text_clean or re.search(r'(?<!\d)2\s*مليون', text_clean):
        return Decimal('2000000')
    if text_clean.startswith('مليون') and not any(c.isdigit() for c in text_clean):
        return Decimal('1000000')

    # Match 'X مليون' or 'X ملايين'
    mil_match = re.search(r'([\d\.]+)\s*(?:مليون|ملايين|م)', text_clean)
    if mil_match:
        try:
            val = float(mil_match.group(1))
            return Decimal(str(int(val * 1_000_000)))
        except Exception:
            pass

    # Match 'X ألف' or 'X آلاف'
    k_match = re.search(r'([\d\.]+)\s*(?:ألف|الاف|الف|k)', text_clean, re.IGNORECASE)
    if k_match:
        try:
            val = float(k_match.group(1))
            return Decimal(str(int(val * 1_000)))
        except Exception:
            pass

    # Direct digits (e.g. 6000000)
    dig_match = re.search(r'(\d+)', text_clean)
    if dig_match:
        try:
            return Decimal(dig_match.group(1))
        except Exception:
            pass

    return None


def parse_arabic_datetime(text: str) -> datetime:
    """Parses natural Arabic time expressions (e.g. غدا الساعة 8 مساء, بعد ساعة, اليوم 4 عصرا)."""
    now = timezone.localtime(timezone.now())
    target_date = now.date()
    target_hour = 10
    target_minute = 0

    text_clean = text.lower().strip()

    if 'بعد غد' in text_clean or 'بعد بكرة' in text_clean:
        target_date = now.date() + timedelta(days=2)
    elif 'غدا' in text_clean or 'غداً' in text_clean or 'بكرة' in text_clean or 'تاني يوم' in text_clean:
        target_date = now.date() + timedelta(days=1)
    elif 'اليوم' in text_clean or 'النهارده' in text_clean:
        target_date = now.date()
    else:
        weekdays = {
            'السبت': 5, 'الأحد': 6, 'الاحد': 6, 'الاثنين': 0, 'الإثنين': 0,
            'الثلاثاء': 1, 'الاربعاء': 2, 'الأربعاء': 2, 'الخميس': 3, 'الجمعة': 4
        }
        for day_name, day_idx in weekdays.items():
            if day_name in text_clean:
                days_ahead = (day_idx - now.weekday() + 7) % 7
                if days_ahead == 0:
                    days_ahead = 7
                target_date = now.date() + timedelta(days=days_ahead)
                break

    hour_match = re.search(r'(?:الساعة|الساعه|ساعة|ساعه)?\s*(\d{1,2})(?::(\d{2}))?\s*(مساء|مساءا|مساءً|م|صباحا|صباحاً|ص|عصرا|عصراً|ظهرا|ظهراً)?', text_clean)
    if hour_match:
        try:
            h = int(hour_match.group(1))
            m = int(hour_match.group(2)) if hour_match.group(2) else 0
            period = hour_match.group(3) or ''

            if any(p in period for p in ('مساء', 'مساءا', 'مساءً', 'م', 'عصر', 'عصرا', 'عصراً', 'ليل', 'ليلا', 'ليلاً')):
                if h < 12:
                    h += 12
            elif any(p in period for p in ('ظهر', 'ظهرا', 'ظهراً')):
                if h < 12 and h != 12:
                    h += 12
            elif any(p in period for p in ('صباح', 'صباحا', 'صباحاً', 'ص')):
                if h == 12:
                    h = 0
            elif h in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11) and ('مساء' in text_clean or 'ليل' in text_clean):
                h += 12

            target_hour = min(max(h, 0), 23)
            target_minute = min(max(m, 0), 59)
        except Exception:
            pass

    target_dt = datetime.combine(target_date, datetime.min.time()).replace(
        hour=target_hour, minute=target_minute, tzinfo=now.tzinfo
    )
    return target_dt


def format_arabic_display_datetime(dt: datetime) -> str:
    """Formats datetime into human-friendly Arabic string."""
    days_ar = {
        'Monday': 'الاثنين', 'Tuesday': 'الثلاثاء', 'Wednesday': 'الأربعاء',
        'Thursday': 'الخميس', 'Friday': 'الجمعة', 'Saturday': 'السبت', 'Sunday': 'الأحد'
    }
    day_name = days_ar.get(dt.strftime('%A'), '')
    time_str = dt.strftime('%I:%M').lstrip('0')
    period = 'مساءً' if dt.hour >= 12 else 'صباحاً'
    date_str = dt.strftime('%Y-%m-%d')
    return f"{day_name} {date_str} — الساعة {time_str} {period}"


# ═════════════════════════════════════════════════════════════════════════════
# 🧠 LLM-FIRST DYNAMIC NAMED ENTITY RECOGNITION (NER) & CONVERSATIONAL MEMORY
# ═════════════════════════════════════════════════════════════════════════════

def extract_action_entities_via_llm(
    user_question: str,
    api_key: Optional[str] = None,
    history: Optional[list] = None
) -> Optional[Dict[str, Any]]:
    """
    Leverages Gemini LLM to dynamically understand user intent and extract all entities
    with continuous conversation context memory.
    """
    if not api_key:
        api_key = get_gemini_api_key()
    if not api_key:
        return None

    # Fetch live system context from Database
    projects = list(Project.objects.filter(is_active=True).values_list('name', flat=True)[:25])
    unit_types = list(UnitType.objects.filter(is_active=True).values_list('name_ar', flat=True)[:25])
    stages = list(Stage.objects.filter(is_active=True).values_list('name_ar', flat=True))
    activity_types = list(ActivityType.objects.filter(is_active=True).values_list('name_ar', flat=True))

    now_cairo = timezone.localtime(timezone.now()).strftime('%Y-%m-%d %H:%M:%S')

    history_text = ""
    if history:
        h_lines = []
        for item in history[-6:]:
            content = str(item.get("content", "")).strip()
            if len(content) < 3 or content in ('مرحبا', 'أهلا', 'شكرا', 'السلام عليكم'):
                continue
            role = "User" if item.get("sender") == "user" else "Assistant"
            clean_text = re.sub(r'\s+', ' ', content)[:600]
            h_lines.append(f"- {role}: {clean_text}")
        if h_lines:
            history_text = "CONVERSATION HISTORY (Previous turns in this session):\n" + "\n".join(h_lines) + "\n\n"

    prompt = f"""You are an intelligent Natural Language Entity Extractor for AQAR Real Estate CRM.
Analyze the user question along with the CONVERSATION HISTORY, classify the intent, and extract all relevant CRM entities into structured JSON.

{history_text}INTENT CLASSIFICATION:
- 'create_lead': User wants to register a BRAND NEW client/lead (e.g. سجل عميل جديد, أضف عميل, ضيف زبون, ليد جديد).
- 'update_lead': User wants to modify/edit/update an existing client's info (e.g. عدل ميزانية العميل لـ 12 مليون, غير رقمه, عدل المشروع, غير نوع الوحدة). If the client name is omitted (e.g. 'العميل'), resolve the client name/id from CONVERSATION HISTORY.
- 'change_stage': User wants to move/update pipeline stage for an existing lead (e.g. انقل العميل للتفاوض, حوله لمعاينة, سجل بيع, سجل خسارة).
- 'create_activity': User wants to schedule a reminder/call/meeting/visit (e.g. ذكرني اكلم فلان, سجل موعد, ميعاد معاينة).
- 'query_sql': User is asking for database queries, stats, metrics, contracts, reports.
- 'chat': General conversation or greetings.

DYNAMIC SYSTEM CONTEXT:
- AVAILABLE PROJECTS: {projects}
- AVAILABLE UNIT TYPES: {unit_types}
- AVAILABLE PIPELINE STAGES: {stages}
- AVAILABLE ACTIVITY TYPES: {activity_types}
- CURRENT DATETIME: {now_cairo} (Egypt Timezone)

EXTRACTION RULES:
1. For 'create_lead':
   - "full_name": Clean person name (exclude prefixes like 'عميل جديد اسمه').
   - "phone": Egyptian phone number.
   - "budget_min": Number in EGP.
   - "budget_max": Number in EGP.
   - "project": Matched project name.
   - "unit_type": Matched unit type.
   - "bedrooms": Number of bedrooms if specified.
2. For 'update_lead':
   - "lead_name": Name of the client to update (resolved from query or conversation history).
   - "budget_min": Updated min budget or null.
   - "budget_max": Updated max budget in EGP (e.g. 12000000 for 12 مليون).
   - "phone": Updated phone or null.
   - "project": Updated project or null.
   - "unit_type": Updated unit type or null.
   - "bedrooms": Updated bedrooms or null.
3. For 'change_stage':
   - "lead_name": Name or query for the target client (resolved from query or history).
   - "target_stage": Name of the target stage from available stages.
   - "loss_reason": Reason if moving to Lost stage.
4. For 'create_activity':
   - "lead_name": Name of client.
   - "activity_type": Type of activity.
   - "scheduled_at": ISO 8601 string calculated relative to CURRENT DATETIME.

OUTPUT JSON SCHEMA:
{{
  "intent": "create_lead"|"update_lead"|"change_stage"|"create_activity"|"query_sql"|"chat",
  "lead": {{"full_name": "string", "phone": "string", "budget_min": number|null, "budget_max": number|null, "bedrooms": number|null, "project": "string"|null, "unit_type": "string"|null}},
  "update_lead": {{"lead_name": "string", "budget_min": number|null, "budget_max": number|null, "phone": "string"|null, "project": "string"|null, "unit_type": "string"|null, "bedrooms": number|null}},
  "stage_transition": {{"lead_name": "string", "target_stage": "string", "loss_reason": "string"|null}},
  "activity": {{"lead_name": "string", "activity_type": "string", "scheduled_at": "YYYY-MM-DDTHH:MM:SS", "title": "string"}}
}}

USER QUESTION: {user_question}
"""

    try:
        api_res = call_gemini_api_with_retry(
            payload={
                'contents': [{'parts': [{'text': prompt}]}],
                'generationConfig': {'temperature': 0.0, 'responseMimeType': 'application/json'}
            },
            api_key=api_key,
            timeout=6,
            max_retries=1
        )
        if not api_res.get('success'):
            return None

        raw_text = api_res.get('text', '{}')
        raw_text = re.sub(r'^```json\s*', '', raw_text)
        raw_text = re.sub(r'\s*```$', '', raw_text)
        data = json.loads(raw_text)
        if isinstance(data, dict) and data.get('intent'):
            return data
    except Exception as e:
        logger.warning(f"LLM Entity Extraction failed: {e}")

    return None


# ═════════════════════════════════════════════════════════════════════════════
# 🎛️ MASTER AI ACTION DETECTOR & STAGER (LLM-First + Conversational Memory)
# ═════════════════════════════════════════════════════════════════════════════

def detect_and_stage_ai_action(
    user_question: str,
    user: Optional[Any] = None,
    api_key: Optional[str] = None,
    history: Optional[list] = None
) -> Optional[Dict[str, Any]]:
    """
    Unified entry point for AI action detection.
    1. Uses Gemini LLM with complete conversation context memory.
    2. Supports create_lead, update_lead, change_stage, create_activity.
    3. Seamlessly falls back to fast local regex parser if LLM is offline.
    """
    q = user_question.strip()

    # ── 1. Try Dynamic LLM NER Extraction with Conversation Memory ──
    llm_extracted = extract_action_entities_via_llm(q, api_key=api_key, history=history)
    if llm_extracted:
        intent = llm_extracted.get("intent")

        # Case A: Update Existing Lead via LLM & Context Memory
        if intent == "update_lead" and llm_extracted.get("update_lead"):
            upd = llm_extracted["update_lead"]
            lead_query = upd.get("lead_name") or ""

            lead = None
            if lead_query:
                lead = Lead.objects.filter(Q(full_name__icontains=lead_query) | Q(phone__icontains=lead_query)).first()

            if not lead and history:
                # Scan history for lead mentions
                for h in reversed(history):
                    txt = h.get("content", "")
                    lead_id_m = re.search(r'/leads/(\d+)/', txt)
                    if lead_id_m:
                        lead = Lead.objects.filter(id=int(lead_id_m.group(1))).first()
                        if lead:
                            break

            if not lead:
                # Fallback to last created/viewed lead by user
                lead = Lead.objects.order_by('-updated_at').first()

            if lead:
                changes = []
                new_budget_min = upd.get("budget_min")
                new_budget_max = upd.get("budget_max")
                new_phone = upd.get("phone")
                new_proj_name = upd.get("project")
                new_unit_name = upd.get("unit_type")
                new_bedrooms = upd.get("bedrooms")

                matched_project = Project.objects.filter(is_active=True, name__icontains=new_proj_name).first() if new_proj_name else None
                matched_unit_type = UnitType.objects.filter(is_active=True).filter(Q(name_ar__icontains=new_unit_name) | Q(name__icontains=new_unit_name)).first() if new_unit_name else None

                old_budget_display = f"{lead.budget_max:,.0f} ج.م" if lead.budget_max else "غير محددة"
                new_budget_display = f"{float(new_budget_max):,.0f} ج.م" if new_budget_max else old_budget_display

                if new_budget_max:
                    changes.append({"field": "الميزانية", "old": old_budget_display, "new": new_budget_display})
                if new_phone:
                    changes.append({"field": "الهاتف", "old": lead.phone or "غير محدد", "new": new_phone})
                if matched_project:
                    changes.append({"field": "المشروع", "old": lead.preferred_project.name if lead.preferred_project else "غير محدد", "new": matched_project.name})
                if matched_unit_type:
                    changes.append({"field": "نوع الوحدة", "old": lead.preferred_unit_type.name_ar if lead.preferred_unit_type else "غير محدد", "new": matched_unit_type.name_ar})
                if new_bedrooms:
                    changes.append({"field": "عدد الغرف", "old": str(lead.preferred_bedrooms or "غير محدد"), "new": str(new_bedrooms)})

                assigned_txt = lead.assigned_to.get_full_name() or lead.assigned_to.username if lead.assigned_to else "غير مسند"

                pending_action = {
                    "action_type": "update_lead",
                    "status": "pending",
                    "lead_id": lead.id,
                    "lead_name": lead.full_name,
                    "lead_phone": new_phone or lead.phone or "",
                    "budget_min": float(new_budget_min) if new_budget_min else (float(lead.budget_min) if lead.budget_min else None),
                    "budget_max": float(new_budget_max) if new_budget_max else (float(lead.budget_max) if lead.budget_max else None),
                    "budget_display": new_budget_display,
                    "bedrooms": new_bedrooms or lead.preferred_bedrooms,
                    "project_id": matched_project.id if matched_project else (lead.preferred_project_id),
                    "project_name": matched_project.name if matched_project else (lead.preferred_project.name if lead.preferred_project else "غير محدد"),
                    "unit_type_id": matched_unit_type.id if matched_unit_type else (lead.preferred_unit_type_id),
                    "unit_type_name": matched_unit_type.name_ar if matched_unit_type else (lead.preferred_unit_type.name_ar if lead.preferred_unit_type else "غير محدد"),
                    "assigned_to_name": assigned_txt,
                    "changes": changes,
                }

                content = (
                    f"تم تحديد العميل [{lead.full_name}](/leads/{lead.id}/) بناءً على سياق المحادثة 👤.\n\n"
                    f"لقد قمت بإعداد بطاقة **تحديث بيانات العميل**.\n"
                    f"يرجى مراجعة التعديلات أدناه والضغط على **تأكيد تحديث بيانات العميل** لتطبيقها فوراً وتحديث تقييم الجودة."
                )

                return {
                    "content": content,
                    "pending_action": pending_action,
                    "raw_data": [{"lead_id": lead.id, "full_name": lead.full_name, "field": c["field"], "old_value": c["old"], "new_value": c["new"]} for c in changes] or [{"lead_id": lead.id, "full_name": lead.full_name, "budget": new_budget_display}],
                    "lead": lead
                }

        # Case B: Create Lead via LLM
        elif intent == "create_lead" and llm_extracted.get("lead"):
            ld = llm_extracted["lead"]
            full_name = ld.get("full_name") or "عميل جديد"
            phone = ld.get("phone") or ""

            # Check deduplication
            duplicate_lead = None
            if phone:
                duplicate_lead = Lead.objects.filter(phone__icontains=phone.lstrip('+2')).first()
            if not duplicate_lead and len(full_name) >= 4:
                duplicate_lead = Lead.objects.filter(full_name__iexact=full_name).first()

            if duplicate_lead:
                assigned_txt = duplicate_lead.assigned_to.get_full_name() or duplicate_lead.assigned_to.username if duplicate_lead.assigned_to else "غير مسند"
                stage_txt = duplicate_lead.current_stage.name_ar if duplicate_lead.current_stage else "جديد"
                content = (
                    f"⚠️ **تنبيه منع التكرار:**\n\n"
                    f"العميل [{duplicate_lead.full_name}](/leads/{duplicate_lead.id}/) مسجل بالفعل في النظام بنفس رقم الهاتف (`{duplicate_lead.phone}`).\n\n"
                    f"• 👤 **البائع المسؤول:** {assigned_txt}\n"
                    f"• 📌 **المرحلة الحالية:** `{stage_txt}`\n"
                    f"• 📅 **تاريخ الإضافة:** {duplicate_lead.created_at.strftime('%Y-%m-%d')}\n\n"
                    f"يمكنك [فتح ملف العميل ومتابعته مباشرة](/leads/{duplicate_lead.id}/) دون الحاجة لإنشاء سجل مكرر."
                )
                return {
                    "content": content,
                    "pending_action": {
                        "action_type": "duplicate_lead_alert",
                        "lead_id": duplicate_lead.id,
                        "lead_name": duplicate_lead.full_name,
                        "lead_phone": duplicate_lead.phone,
                        "assigned_to_name": assigned_txt,
                        "stage_name": stage_txt,
                    },
                    "raw_data": [{"lead_id": duplicate_lead.id, "full_name": duplicate_lead.full_name, "phone": duplicate_lead.phone, "assigned_to": assigned_txt}],
                    "lead": duplicate_lead
                }

            proj_name = ld.get("project")
            matched_project = None
            if proj_name:
                matched_project = Project.objects.filter(is_active=True, name__icontains=proj_name).first()

            ut_name = ld.get("unit_type")
            matched_unit_type = None
            if ut_name:
                matched_unit_type = UnitType.objects.filter(is_active=True).filter(Q(name_ar__icontains=ut_name) | Q(name__icontains=ut_name)).first()

            b_min = ld.get("budget_min")
            b_max = ld.get("budget_max")
            b_display = f"{float(b_max):,.0f} ج.م" if b_max else "غير محددة"

            default_stage = Stage.objects.filter(is_default=True).first() or Stage.objects.first()
            assigned_user = user
            assigned_name = assigned_user.get_full_name() or assigned_user.username if assigned_user else "أنا (المستخدم الحالي)"

            pending_action = {
                "action_type": "create_lead",
                "status": "pending",
                "full_name": full_name,
                "phone": phone,
                "budget_min": float(b_min) if b_min else None,
                "budget_max": float(b_max) if b_max else None,
                "budget_display": b_display,
                "bedrooms": ld.get("bedrooms"),
                "project_id": matched_project.id if matched_project else None,
                "project_name": matched_project.name if matched_project else (proj_name or "غير محدد"),
                "unit_type_id": matched_unit_type.id if matched_unit_type else None,
                "unit_type_name": matched_unit_type.name_ar if matched_unit_type else (ut_name or "غير محدد"),
                "stage_id": default_stage.id if default_stage else 1,
                "stage_name": default_stage.name_ar if default_stage else "جديد",
                "assigned_to_id": assigned_user.id if assigned_user else None,
                "assigned_to_name": assigned_name,
            }

            content = (
                f"لقد قمت بإعداد بطاقة **تسجيل العميل الجديد ({full_name})** بناءً على بيانات المحادثة.\n\n"
                f"تم التحقق من عدم وجود تكرار مسبق للرقم. يرجى مراجعة التفاصيل والضغط على **تأكيد وإضافة العميل** لإدراجه فوراً واحتساب تقييم جودته (Lead Score)."
            )

            return {
                "content": content,
                "pending_action": pending_action,
                "raw_data": [{"full_name": full_name, "phone": phone, "budget": b_display, "project": pending_action["project_name"]}],
            }

        # Case C: Change Stage via LLM
        elif intent == "change_stage" and llm_extracted.get("stage_transition"):
            st = llm_extracted["stage_transition"]
            lead_query = st.get("lead_name") or ""
            target_stage_query = st.get("target_stage") or ""
            loss_reason = st.get("loss_reason") or ""

            lead = None
            if lead_query:
                lead = Lead.objects.filter(Q(full_name__icontains=lead_query) | Q(phone__icontains=lead_query)).first()

            if not lead and history:
                for h in reversed(history):
                    txt = h.get("content", "")
                    lead_id_m = re.search(r'/leads/(\d+)/', txt)
                    if lead_id_m:
                        lead = Lead.objects.filter(id=int(lead_id_m.group(1))).first()
                        if lead:
                            break

            target_stage = None
            if target_stage_query:
                target_stage = Stage.objects.filter(is_active=True).filter(Q(name_ar__icontains=target_stage_query) | Q(name__icontains=target_stage_query)).first()

            if lead and target_stage:
                if lead.current_stage_id == target_stage.id:
                    return {
                        "content": f"⚠️ العميل [{lead.full_name}](/leads/{lead.id}/) موجود بالفعل في مرحلة **({target_stage.name_ar})** حالياً.",
                        "pending_action": None,
                        "raw_data": [{"lead_id": lead.id, "full_name": lead.full_name, "stage": target_stage.name_ar}],
                        "lead": lead
                    }

                assigned_name = lead.assigned_to.get_full_name() or lead.assigned_to.username if lead.assigned_to else "غير مسند"

                pending_action = {
                    "action_type": "change_stage",
                    "status": "pending",
                    "lead_id": lead.id,
                    "lead_name": lead.full_name,
                    "lead_phone": lead.phone or "",
                    "from_stage_id": lead.current_stage_id,
                    "from_stage_name": lead.current_stage.name_ar if lead.current_stage else "غير محدد",
                    "from_stage_color": lead.current_stage.color if lead.current_stage else "#6c757d",
                    "to_stage_id": target_stage.id,
                    "to_stage_name": target_stage.name_ar,
                    "to_stage_color": target_stage.color,
                    "is_won": target_stage.is_won,
                    "is_lost": target_stage.is_lost,
                    "loss_reason": loss_reason,
                    "assigned_to_name": assigned_name,
                }

                content = (
                    f"تم تحديد العميل [{lead.full_name}](/leads/{lead.id}/) 👤.\n\n"
                    f"لقد قمت بإعداد بطاقة **نقل المرحلة** من `{pending_action['from_stage_name']}` ➡️ إلى **`{target_stage.name_ar}`**. "
                    f"يرجى مراجعة التفاصيل والضغط على **تأكيد نقل المرحلة** لتحديث مسار البيع فوراً."
                )

                return {
                    "content": content,
                    "pending_action": pending_action,
                    "raw_data": [{"lead_id": lead.id, "full_name": lead.full_name, "from": pending_action['from_stage_name'], "to": target_stage.name_ar}],
                    "lead": lead,
                    "stage": target_stage
                }

        # Case D: Create Activity via LLM
        elif intent == "create_activity" and llm_extracted.get("activity"):
            act_info = llm_extracted["activity"]
            lead_query = act_info.get("lead_name") or ""
            lead = None
            if lead_query:
                lead = Lead.objects.filter(Q(full_name__icontains=lead_query) | Q(phone__icontains=lead_query)).first()

            if not lead and history:
                for h in reversed(history):
                    txt = h.get("content", "")
                    lead_id_m = re.search(r'/leads/(\d+)/', txt)
                    if lead_id_m:
                        lead = Lead.objects.filter(id=int(lead_id_m.group(1))).first()
                        if lead:
                            break

            if lead:
                act_type_query = act_info.get("activity_type") or ""
                act_type = None
                if act_type_query:
                    act_type = ActivityType.objects.filter(Q(name_ar__icontains=act_type_query) | Q(name__icontains=act_type_query)).first()
                if not act_type:
                    act_type = ActivityType.objects.first()

                scheduled_raw = act_info.get("scheduled_at")
                try:
                    scheduled_dt = datetime.fromisoformat(scheduled_raw) if scheduled_raw else parse_arabic_datetime(q)
                except Exception:
                    scheduled_dt = parse_arabic_datetime(q)

                scheduled_display = format_arabic_display_datetime(scheduled_dt)
                type_name_ar = act_type.name_ar if act_type else "مكالمة متابعة"
                title = act_info.get("title") or f"{type_name_ar} مع العميل {lead.full_name}"

                assigned_user = lead.assigned_to or user
                assigned_name = assigned_user.get_full_name() or assigned_user.username if assigned_user else "غير محدد"

                pending_action = {
                    "action_type": "create_activity",
                    "status": "pending",
                    "lead_id": lead.id,
                    "lead_name": lead.full_name,
                    "lead_phone": lead.phone or "",
                    "activity_type_id": act_type.id if act_type else 1,
                    "activity_type_name": type_name_ar,
                    "activity_type_icon": act_type.icon if act_type else "bi-telephone-fill",
                    "activity_type_color": act_type.color if act_type else "#0d6efd",
                    "title": title,
                    "scheduled_at": scheduled_dt.isoformat(),
                    "scheduled_display": scheduled_display,
                    "priority": "normal",
                    "priority_display": "عادي",
                    "assigned_to_id": assigned_user.id if assigned_user else None,
                    "assigned_to_name": assigned_name,
                }

                content = (
                    f"تم العثور على العميل [{lead.full_name}](/leads/{lead.id}/) 👤.\n\n"
                    f"لقد قمت بإعداد بطاقة **{type_name_ar}** بالموعد المحدد أدناه. "
                    f"يرجى مراجعة التفاصيل والضغط على **تأكيد وإنشاء النشاط** لجدولته رسمياً في جدول مهامك وتنبيهاتك."
                )

                return {
                    "content": content,
                    "pending_action": pending_action,
                    "raw_data": [{"lead_id": lead.id, "full_name": lead.full_name, "phone": lead.phone}],
                    "lead": lead,
                    "activity_type": act_type
                }

    # ── 2. Local Regex Fallback (Fast Offline Backup) ──
    update_res = _detect_lead_update_regex(q, user=user, history=history)
    if update_res:
        return update_res

    stage_res = _detect_stage_transition_regex(q, user=user)
    if stage_res:
        return stage_res

    lead_res = _detect_lead_creation_regex(q, user=user)
    if lead_res:
        return lead_res

    act_res = _detect_activity_regex(q, user=user)
    if act_res:
        return act_res

    return None


# ═════════════════════════════════════════════════════════════════════════════
# 🛡️ LOCAL REGEX FALLBACK IMPLEMENTATIONS (OFFLINE SAFETY NET)
# ═════════════════════════════════════════════════════════════════════════════

def _detect_lead_update_regex(
    q: str,
    user: Optional[Any] = None,
    history: Optional[list] = None
) -> Optional[Dict[str, Any]]:
    """Offline regex fallback for modifying existing lead fields (budget, phone, project, bedrooms)."""
    q_lower = q.lower()
    update_keywords = [
        'تعديل ميزانية', 'عدل ميزانية', 'تغيير ميزانية', 'غير ميزانية',
        'تعديل بيانات العميل', 'عدل بيانات العميل', 'تحديث بيانات العميل',
        'تحديث ميزانية', 'حدث ميزانية', 'رفع ميزانية', 'ارفع ميزانية',
        'تعديل رقم العميل', 'غير رقم العميل', 'عدل رقم العميل',
        'update lead', 'update budget', 'change budget'
    ]
    if not any(kw in q_lower for kw in update_keywords):
        return None

    # Resolve target lead from query text or conversation history
    lead = None
    phone_match = re.search(r'(?:01[0125][0-9]{8}|\+?201[0125][0-9]{8})', q)
    if phone_match:
        lead = Lead.objects.filter(phone__icontains=phone_match.group(0).lstrip('+2')).first()

    if not lead:
        for l in Lead.objects.only('id', 'full_name', 'phone')[:200]:
            if l.full_name and len(l.full_name) > 3 and l.full_name in q:
                lead = l
                break

    if not lead and history:
        for h in reversed(history):
            txt = str(h.get("content", ""))
            lead_id_m = re.search(r'/leads/(\d+)/', txt)
            if lead_id_m:
                lead = Lead.objects.filter(id=int(lead_id_m.group(1))).first()
                if lead:
                    break
            for l in Lead.objects.only('id', 'full_name')[:200]:
                if l.full_name and len(l.full_name) > 3 and l.full_name in txt:
                    lead = l
                    break
            if lead:
                break

    if not lead:
        return None

    new_budget_min = None
    new_budget_max = None
    budget_range_match = re.search(
        r'(?:من|بين)\s*([\d\.]+\s*(?:مليون|ملايين|ألف|الف)?)\s*(?:إلى|الي|لـ|حتى|-)\s*([\d\.]+\s*(?:مليون|ملايين|ألف|الف)?)',
        q
    )
    if budget_range_match:
        p1, p2 = budget_range_match.group(1).strip(), budget_range_match.group(2).strip()
        new_budget_min = parse_arabic_number(p1)
        new_budget_max = parse_arabic_number(p2)
        if new_budget_min and new_budget_max and 'مليون' in p2 and new_budget_min < 100:
            new_budget_min = new_budget_min * 1_000_000
    else:
        single_m = re.search(r'(?:إلى|الي|لـ|ل|الى)\s*([\d\.]+\s*(?:مليون|ملايين|ألف|الف|000)?)', q)
        if single_m:
            new_budget_max = parse_arabic_number(single_m.group(1))
        if not new_budget_max:
            direct_m = re.search(r'([\d\.]+\s*(?:مليون|ملايين|ألف|الف))', q)
            if direct_m:
                new_budget_max = parse_arabic_number(direct_m.group(1))

    changes = []
    old_budget_display = f"{lead.budget_max:,.0f} ج.م" if lead.budget_max else "غير محددة"
    new_budget_display = f"{float(new_budget_max):,.0f} ج.م" if new_budget_max else old_budget_display
    if new_budget_max:
        changes.append({"field": "الميزانية", "old": old_budget_display, "new": new_budget_display})

    if not changes:
        return None

    assigned_txt = lead.assigned_to.get_full_name() or lead.assigned_to.username if lead.assigned_to else "غير مسند"
    pending_action = {
        "action_type": "update_lead",
        "status": "pending",
        "lead_id": lead.id,
        "lead_name": lead.full_name,
        "lead_phone": lead.phone or "",
        "budget_min": float(new_budget_min) if new_budget_min else (float(lead.budget_min) if lead.budget_min else None),
        "budget_max": float(new_budget_max) if new_budget_max else (float(lead.budget_max) if lead.budget_max else None),
        "budget_display": new_budget_display,
        "bedrooms": lead.preferred_bedrooms,
        "project_id": lead.preferred_project_id,
        "project_name": lead.preferred_project.name if lead.preferred_project else "غير محدد",
        "unit_type_id": lead.preferred_unit_type_id,
        "unit_type_name": lead.preferred_unit_type.name_ar if lead.preferred_unit_type else "غير محدد",
        "assigned_to_name": assigned_txt,
        "changes": changes,
    }

    content = (
        f"تم تحديد العميل [{lead.full_name}](/leads/{lead.id}/) بناءً على سياق المحادثة 👤.\n\n"
        f"لقد قمت بإعداد بطاقة **تحديث بيانات العميل**.\n"
        f"يرجى مراجعة التعديلات أدناه والضغط على **تأكيد تحديث بيانات العميل** لتطبيقها فوراً وتحديث تقييم الجودة."
    )
    return {
        "content": content,
        "pending_action": pending_action,
        "raw_data": [{"lead_id": lead.id, "full_name": lead.full_name, "field": c["field"], "old_value": c["old"], "new_value": c["new"]} for c in changes],
        "lead": lead,
    }

def _detect_stage_transition_regex(q: str, user: Optional[Any] = None) -> Optional[Dict[str, Any]]:
    q_lower = q.lower()
    stage_keywords = [
        'انقل العميل', 'حول العميل', 'غير مرحلة', 'مرحلة العميل',
        'تم البيع للعميل', 'بيع للعميل', 'خسارة العميل', 'سجل خسارة',
        'نقل العميل', 'تحويل العميل', 'إلى مرحلة', 'لمرحلة'
    ]
    if not any(kw in q_lower for kw in stage_keywords):
        return None

    lead = None
    lead_match = re.search(r'(?:العميل|للعميل|مع العميل|بـ|عن)\s+([أ-يa-zA-Z\s\.]+?)(?=\s+(?:إلى|الي|لمرحلة|مرحلة|في|بسبب|تم|خسارة|$))', q)
    if lead_match:
        cand_name = lead_match.group(1).strip()
        if len(cand_name) >= 3:
            lead = Lead.objects.filter(full_name__icontains=cand_name).first()

    if not lead:
        phone_match = re.search(r'01[0125][0-9]{8}', q)
        if phone_match:
            lead = Lead.objects.filter(phone__icontains=phone_match.group(0)).first()

    if not lead:
        for l in Lead.objects.only('id', 'full_name', 'phone')[:200]:
            if l.full_name and len(l.full_name) > 3 and l.full_name in q:
                lead = l
                break

    if not lead:
        return None

    target_stage = None
    all_stages = list(Stage.objects.filter(is_active=True))

    if any(w in q_lower for w in ('تفاوض', 'مفاوضات', 'negotiation')):
        target_stage = next((s for s in all_stages if 'تفاوض' in s.name_ar or 'negotiation' in s.name.lower()), None)
    elif any(w in q_lower for w in ('معاينة', 'زيارة موقع', 'معاينه', 'site visit', 'visit')):
        target_stage = next((s for s in all_stages if 'زيارة' in s.name_ar or 'معاينة' in s.name_ar or 'visit' in s.name.lower()), None)
    elif any(w in q_lower for w in ('تواصل', 'تم التواصل', 'اتصال', 'contacted')):
        target_stage = next((s for s in all_stages if 'تواصل' in s.name_ar or 'contacted' in s.name.lower()), None)
    elif any(w in q_lower for w in ('بيع', 'تم البيع', 'كسب', 'فوز', 'won')):
        target_stage = next((s for s in all_stages if s.is_won or 'بيع' in s.name_ar), None)
    elif any(w in q_lower for w in ('خسارة', 'خسر', 'lost', 'ملغي')):
        target_stage = next((s for s in all_stages if s.is_lost or 'خسارة' in s.name_ar), None)
    elif any(w in q_lower for w in ('جديد', 'new')):
        target_stage = next((s for s in all_stages if s.is_default or 'جديد' in s.name_ar), None)
    else:
        for s in all_stages:
            if s.name_ar in q or s.name.lower() in q_lower:
                target_stage = s
                break

    if not target_stage:
        return None

    if lead.current_stage_id == target_stage.id:
        return {
            "content": f"⚠️ العميل [{lead.full_name}](/leads/{lead.id}/) موجود بالفعل في مرحلة **({target_stage.name_ar})** حالياً.",
            "pending_action": None,
            "raw_data": [{"lead_id": lead.id, "full_name": lead.full_name, "stage": target_stage.name_ar}],
            "lead": lead
        }

    loss_reason = ""
    if target_stage.is_lost or 'خسارة' in target_stage.name_ar:
        reason_match = re.search(r'(?:بسبب|علشان|عشان|لسبب)\s+(.+)', q)
        loss_reason = reason_match.group(1).strip() if reason_match else "تم تسجيل الخسارة عبر المساعد الذكي"

    assigned_name = lead.assigned_to.get_full_name() or lead.assigned_to.username if lead.assigned_to else "غير مسند"

    pending_action = {
        "action_type": "change_stage",
        "status": "pending",
        "lead_id": lead.id,
        "lead_name": lead.full_name,
        "lead_phone": lead.phone or "",
        "from_stage_id": lead.current_stage_id,
        "from_stage_name": lead.current_stage.name_ar if lead.current_stage else "غير محدد",
        "from_stage_color": lead.current_stage.color if lead.current_stage else "#6c757d",
        "to_stage_id": target_stage.id,
        "to_stage_name": target_stage.name_ar,
        "to_stage_color": target_stage.color,
        "is_won": target_stage.is_won,
        "is_lost": target_stage.is_lost,
        "loss_reason": loss_reason,
        "assigned_to_name": assigned_name,
    }

    content = (
        f"تم تحديد العميل [{lead.full_name}](/leads/{lead.id}/) 👤.\n\n"
        f"لقد قمت بإعداد بطاقة **نقل المرحلة** من `{pending_action['from_stage_name']}` ➡️ إلى **`{target_stage.name_ar}`**. "
        f"يرجى مراجعة التفاصيل والضغط على **تأكيد نقل المرحلة** لتحديث مسار البيع فوراً."
    )

    return {
        "content": content,
        "pending_action": pending_action,
        "raw_data": [{"lead_id": lead.id, "full_name": lead.full_name, "from": pending_action['from_stage_name'], "to": target_stage.name_ar}],
        "lead": lead,
        "stage": target_stage
    }


def _detect_lead_creation_regex(q: str, user: Optional[Any] = None) -> Optional[Dict[str, Any]]:
    q_lower = q.lower()
    lead_create_keywords = [
        'سجل عميل', 'أضف عميل', 'اضف عميل', 'عميل جديد', 'انشئ عميل', 'إنشاء عميل',
        'تسجيل عميل', 'إضافة عميل', 'اضافة عميل', 'سجل لي عميل', 'أضف لي عميل'
    ]
    if not any(kw in q_lower for kw in lead_create_keywords):
        return None

    phone = ""
    phone_match = re.search(r'(?:01[0125][0-9]{8}|\+?201[0125][0-9]{8})', q)
    if phone_match:
        phone = phone_match.group(0)

    full_name = ""
    name_match = re.search(r'(?:اسمه\s*:?|اسم العميل\s*:?|عميل جديد\s+اسمه|عميل\s+اسمه|عميل جديد|أضف عميل|اضف عميل|سجل عميل|عميل)\s+([أ-يa-zA-Z\s\.]+?)(?=\s+(?:ورقمه|رقمه|رقم|مهتم|بميزانية|ميزانيته|في مشروع|مشروع|01|$))', q)
    if name_match:
        full_name = name_match.group(1).strip()
        full_name = re.sub(r'^(?:جديد\s+|اسمه\s*:?\s*|اسم\s*:?\s*|لي\s+)+', '', full_name).strip()

    if not full_name and not phone:
        return None

    if not full_name:
        full_name = f"عميل جديد ({phone})"

    duplicate_lead = None
    if phone:
        duplicate_lead = Lead.objects.filter(phone__icontains=phone.lstrip('+2')).first()
    if not duplicate_lead and len(full_name) >= 4:
        duplicate_lead = Lead.objects.filter(full_name__iexact=full_name).first()

    if duplicate_lead:
        assigned_txt = duplicate_lead.assigned_to.get_full_name() or duplicate_lead.assigned_to.username if duplicate_lead.assigned_to else "غير مسند"
        stage_txt = duplicate_lead.current_stage.name_ar if duplicate_lead.current_stage else "جديد"
        content = (
            f"⚠️ **تنبيه منع التكرار:**\n\n"
            f"العميل [{duplicate_lead.full_name}](/leads/{duplicate_lead.id}/) مسجل بالفعل في النظام بنفس رقم الهاتف (`{duplicate_lead.phone}`).\n\n"
            f"• 👤 **البائع المسؤول:** {assigned_txt}\n"
            f"• 📌 **المرحلة الحالية:** `{stage_txt}`\n"
            f"• 📅 **تاريخ الإضافة:** {duplicate_lead.created_at.strftime('%Y-%m-%d')}\n\n"
            f"يمكنك [فتح ملف العميل ومتابعته مباشرة](/leads/{duplicate_lead.id}/) دون الحاجة لإنشاء سجل مكرر."
        )
        return {
            "content": content,
            "pending_action": {
                "action_type": "duplicate_lead_alert",
                "lead_id": duplicate_lead.id,
                "lead_name": duplicate_lead.full_name,
                "lead_phone": duplicate_lead.phone,
                "assigned_to_name": assigned_txt,
                "stage_name": stage_txt,
            },
            "raw_data": [{"lead_id": duplicate_lead.id, "full_name": duplicate_lead.full_name, "phone": duplicate_lead.phone, "assigned_to": assigned_txt}],
            "lead": duplicate_lead
        }

    budget_min = None
    budget_max = None
    budget_range_match = re.search(
        r'(?:بميزانية|بميزانيه|ميزانية|ميزانيه|ميزانيته|ميزانيتها|بسعر|سعر|بمبلغ|مبلغ|حدود|في حدود|بين|من)\s*'
        r'([\d\.]+\s*(?:مليون|ملايين|ألف|الف)?)\s*'
        r'(?:إلى|الي|لـ|حتى|و|-)\s*'
        r'([\d\.]+\s*(?:مليون|ملايين|ألف|الف)?)',
        q
    )
    if budget_range_match:
        part1 = budget_range_match.group(1).strip()
        part2 = budget_range_match.group(2).strip()
        budget_min = parse_arabic_number(part1)
        budget_max = parse_arabic_number(part2)
        if budget_min and budget_max:
            if 'مليون' in part2 and not any(k in part1 for k in ('مليون', 'ألف', 'الف', '000')):
                if budget_min < 100:
                    budget_min = budget_min * 1_000_000
    else:
        single_budget_match = re.search(
            r'(?:بميزانية|بميزانيه|ميزانية|ميزانيه|ميزانيته|ميزانيتها|بسعر|سعر|بمبلغ|مبلغ|حدود|في حدود|رينج|في رينج)\s*'
            r'(?:تصل إلى|تصل الي|قدرها|حوالي)?\s*'
            r'([\d\.]+\s*(?:مليون|ملايين|ألف|الف)?)',
            q
        )
        if single_budget_match and single_budget_match.group(1).strip():
            budget_max = parse_arabic_number(single_budget_match.group(1))

        if not budget_max:
            direct_match = re.search(r'([\d\.]+\s*(?:مليون|ملايين|ألف|الف))\s*(?:جنيه|ج\.م|egp)?', q)
            if direct_match:
                budget_max = parse_arabic_number(direct_match.group(1))

    bedrooms = None
    bed_match = re.search(r'(\d+)\s*(?:غرف|غرفة|غرفه|نوم)', q)
    if bed_match:
        try:
            bedrooms = int(bed_match.group(1))
        except Exception:
            pass
    elif 'استوديو' in q or 'ستوديو' in q:
        bedrooms = 1

    preferred_project = None
    for p in Project.objects.filter(is_active=True).only('id', 'name'):
        if p.name and (p.name in q or p.name.replace(' ', '') in q.replace(' ', '')):
            preferred_project = p
            break

    preferred_unit_type = None
    if any(w in q_lower for w in ('شقة', 'شقه', 'apartment')):
        preferred_unit_type = UnitType.objects.filter(Q(name__icontains='apartment') | Q(name_ar__icontains='شقة') | Q(name_ar__icontains='شقه')).first()
    elif any(w in q_lower for w in ('فيلا', 'villa')):
        preferred_unit_type = UnitType.objects.filter(Q(name__icontains='villa') | Q(name_ar__icontains='فيلا')).first()
    elif any(w in q_lower for w in ('تاون هاوس', 'townhouse', 'town house')):
        preferred_unit_type = UnitType.objects.filter(Q(name__icontains='town') | Q(name_ar__icontains='تاون')).first()
    elif any(w in q_lower for w in ('توين هاوس', 'twinhouse', 'twin house')):
        preferred_unit_type = UnitType.objects.filter(Q(name__icontains='twin') | Q(name_ar__icontains='توين')).first()
    elif any(w in q_lower for w in ('بنتهاوس', 'penthouse')):
        preferred_unit_type = UnitType.objects.filter(Q(name__icontains='penthouse') | Q(name_ar__icontains='بنتهاوس')).first()
    elif any(w in q_lower for w in ('محل', 'تجاري', 'commercial', 'shop')):
        preferred_unit_type = UnitType.objects.filter(Q(name__icontains='commercial') | Q(name_ar__icontains='تجاري') | Q(name_ar__icontains='محل')).first()
    elif any(w in q_lower for w in ('مكتب', 'إداري', 'اداري', 'office')):
        preferred_unit_type = UnitType.objects.filter(Q(name__icontains='office') | Q(name_ar__icontains='إداري') | Q(name_ar__icontains='اداري')).first()

    default_stage = Stage.objects.filter(is_default=True).first() or Stage.objects.first()
    assigned_user = user
    assigned_name = assigned_user.get_full_name() or assigned_user.username if assigned_user else "أنا (المستخدم الحالي)"

    pending_action = {
        "action_type": "create_lead",
        "status": "pending",
        "full_name": full_name,
        "phone": phone,
        "budget_min": float(budget_min) if budget_min else None,
        "budget_max": float(budget_max) if budget_max else None,
        "budget_display": f"{budget_max:,.0f} ج.م" if budget_max else "غير محددة",
        "bedrooms": bedrooms,
        "project_id": preferred_project.id if preferred_project else None,
        "project_name": preferred_project.name if preferred_project else "غير محدد",
        "unit_type_id": preferred_unit_type.id if preferred_unit_type else None,
        "unit_type_name": preferred_unit_type.name_ar if preferred_unit_type else "غير محدد",
        "stage_id": default_stage.id if default_stage else 1,
        "stage_name": default_stage.name_ar if default_stage else "جديد",
        "assigned_to_id": assigned_user.id if assigned_user else None,
        "assigned_to_name": assigned_name,
    }

    content = (
        f"لقد قمت بإعداد بطاقة **تسجيل العميل الجديد ({full_name})** بناءً على بيانات المحادثة.\n\n"
        f"تم التحقق من عدم وجود تكرار مسبق للرقم. يرجى مراجعة التفاصيل والضغط على **تأكيد وإضافة العميل** لإدراجه فوراً واحتساب تقييم جودته (Lead Score)."
    )

    return {
        "content": content,
        "pending_action": pending_action,
        "raw_data": [{"full_name": full_name, "phone": phone, "budget": pending_action["budget_display"], "project": pending_action["project_name"]}],
    }


def _detect_activity_regex(q: str, user: Optional[Any] = None) -> Optional[Dict[str, Any]]:
    q_lower = q.lower()
    action_keywords = [
        'تذكير', 'انشاء تذكير', 'إنشاء تذكير', 'تذكير للعميل', 'جدول', 'جدولة',
        'سجل موعد', 'سجل نشاط', 'سجل مكالمة', 'سجل معاينة', 'ميعاد للعميل',
        'اتصال بالعميل', 'للاتصال به', 'للاتصال بالعميل', 'ذكرني بالاتصال'
    ]
    if not any(kw in q_lower for kw in action_keywords):
        return None

    act_type = None
    if any(w in q_lower for w in ('معاينة', 'زيارة', 'موقع', 'معاينه')):
        act_type = ActivityType.objects.filter(Q(name__icontains='visit') | Q(name_ar__icontains='معاينة') | Q(name_ar__icontains='زيارة')).first()
    elif any(w in q_lower for w in ('اجتماع', 'جلسة', 'مقابلة', 'ميتنج')):
        act_type = ActivityType.objects.filter(Q(name__icontains='meeting') | Q(name_ar__icontains='اجتماع')).first()
    elif any(w in q_lower for w in ('واتساب', 'رسالة واتساب', 'whatsapp')):
        act_type = ActivityType.objects.filter(Q(name__icontains='whatsapp') | Q(name_ar__icontains='واتساب')).first()
    elif any(w in q_lower for w in ('متابعة', 'فولو')):
        act_type = ActivityType.objects.filter(Q(name__icontains='follow') | Q(name_ar__icontains='متابعة')).first()
    else:
        act_type = ActivityType.objects.filter(Q(name__icontains='call') | Q(name_ar__icontains='اتصال') | Q(name_ar__icontains='هاتف')).first()

    if not act_type:
        act_type = ActivityType.objects.first()

    lead = None
    lead_match = re.search(r'(?:للعميل|العميل|مع العميل|بـ|مع)\s+([أ-يa-zA-Z\s\.]+?)(?=\s+(?:للاتصال|للمعاينة|يوم|غدا|غداً|بكرة|الساعة|الساعه|في|عشان|بشأن|$))', q)
    if lead_match:
        cand_name = lead_match.group(1).strip()
        if len(cand_name) >= 3:
            lead = Lead.objects.filter(full_name__icontains=cand_name).first()

    if not lead:
        phone_match = re.search(r'01[0125][0-9]{8}', q)
        if phone_match:
            lead = Lead.objects.filter(phone__icontains=phone_match.group(0)).first()

    if not lead:
        for l in Lead.objects.only('id', 'full_name', 'phone')[:200]:
            if l.full_name and len(l.full_name) > 3 and l.full_name in q:
                lead = l
                break

    if not lead:
        return None

    scheduled_dt = parse_arabic_datetime(q)
    scheduled_display = format_arabic_display_datetime(scheduled_dt)

    type_name_ar = act_type.name_ar if act_type else "مكالمة متابعة"
    title = f"{type_name_ar} مع العميل {lead.full_name}"

    assigned_user = lead.assigned_to or user
    assigned_name = assigned_user.get_full_name() or assigned_user.username if assigned_user else "غير محدد"

    pending_action = {
        "action_type": "create_activity",
        "status": "pending",
        "lead_id": lead.id,
        "lead_name": lead.full_name,
        "lead_phone": lead.phone or "",
        "activity_type_id": act_type.id if act_type else 1,
        "activity_type_name": type_name_ar,
        "activity_type_icon": act_type.icon if act_type else "bi-telephone-fill",
        "activity_type_color": act_type.color if act_type else "#0d6efd",
        "title": title,
        "scheduled_at": scheduled_dt.isoformat(),
        "scheduled_display": scheduled_display,
        "priority": "normal",
        "priority_display": "عادي",
        "assigned_to_id": assigned_user.id if assigned_user else None,
        "assigned_to_name": assigned_name,
    }

    content = (
        f"تم العثور على العميل [{lead.full_name}](/leads/{lead.id}/) 👤.\n\n"
        f"لقد قمت بإعداد بطاقة **{type_name_ar}** بالموعد المحدد أدناه. "
        f"يرجى مراجعة التفاصيل والضغط على **تأكيد وإنشاء النشاط** لجدولته رسمياً في جدول مهامك وتنبيهاتك."
    )

    return {
        "content": content,
        "pending_action": pending_action,
        "raw_data": [{"lead_id": lead.id, "full_name": lead.full_name, "phone": lead.phone}],
        "lead": lead,
        "activity_type": act_type
    }


# ═════════════════════════════════════════════════════════════════════════════
# ⚡ SAFE EXECUTION HANDLERS (HUMAN-IN-THE-LOOP)
# ═════════════════════════════════════════════════════════════════════════════

def execute_confirmed_activity_action(message, user) -> Dict[str, Any]:
    """Executes a confirmed activity scheduling action."""
    action_data = dict(message.pending_action_json)
    lead_id = action_data.get("lead_id")
    try:
        lead = Lead.objects.get(id=lead_id)
    except Lead.DoesNotExist:
        return {"success": False, "error": "تعذر العثور على العميل في قاعدة البيانات."}

    is_admin = getattr(user, 'is_superuser', False) or getattr(user, 'is_staff', False)
    user_role = getattr(user, 'role', '') if hasattr(user, 'role') else ''
    is_manager = is_admin or user_role in ('manager', 'admin', 'general_manager', 'sales_manager')

    if not is_manager and lead.assigned_to and lead.assigned_to != user:
        return {
            "success": False,
            "error": f"عفواً، ليس لديك صلاحية على العميل ({lead.full_name}) لأنه مسند للبائع ({lead.assigned_to.get_full_name() or lead.assigned_to.username})."
        }

    act_type_id = action_data.get("activity_type_id")
    act_type = ActivityType.objects.filter(id=act_type_id).first() or ActivityType.objects.first()

    scheduled_at_raw = action_data.get("scheduled_at")
    try:
        scheduled_dt = datetime.fromisoformat(scheduled_at_raw) if scheduled_at_raw else timezone.now()
    except Exception:
        scheduled_dt = timezone.now()

    assigned_user = lead.assigned_to or user

    activity = Activity.objects.create(
        lead=lead,
        activity_type=act_type,
        title=action_data.get("title") or f"{act_type.name_ar} مع {lead.full_name}",
        description=f"تمت الجدولة آلياً عبر المساعد الذكي بناءً على طلب ({user.get_full_name() or user.username}).",
        scheduled_at=scheduled_dt,
        created_by=user,
        assigned_to=assigned_user,
        priority=action_data.get("priority", "normal"),
        reminder_before=15
    )

    action_data["status"] = "completed"
    action_data["activity_id"] = activity.id
    action_data["completed_at"] = timezone.now().isoformat()
    action_data["completed_by"] = user.get_full_name() or user.username

    message.pending_action_json = action_data
    message.save(update_fields=['pending_action_json'])

    return {"success": True, "activity": activity, "action_data": action_data}


def execute_confirmed_lead_creation(message, user) -> Dict[str, Any]:
    """Executes a confirmed lead creation action, scoring the lead and logging audit trail."""
    action_data = dict(message.pending_action_json)
    full_name = action_data.get("full_name") or "عميل جديد"
    phone = action_data.get("phone") or ""

    if phone and Lead.objects.filter(phone__icontains=phone.lstrip('+2')).exists():
        return {"success": False, "error": f"العميل بالرقم ({phone}) مسجل بالفعل في النظام مسبقاً."}

    stage_id = action_data.get("stage_id")
    stage = Stage.objects.filter(id=stage_id).first() or Stage.objects.filter(is_default=True).first() or Stage.objects.first()

    budget_min = Decimal(str(action_data["budget_min"])) if action_data.get("budget_min") else None
    budget_max = Decimal(str(action_data["budget_max"])) if action_data.get("budget_max") else None
    project_id = action_data.get("project_id")
    unit_type_id = action_data.get("unit_type_id")
    bedrooms = action_data.get("bedrooms")

    assigned_user = user

    lead = Lead.objects.create(
        full_name=full_name,
        phone=phone,
        current_stage=stage,
        budget_min=budget_min,
        budget_max=budget_max,
        preferred_project_id=project_id,
        preferred_unit_type_id=unit_type_id,
        preferred_bedrooms=bedrooms,
        assigned_to=assigned_user,
        created_by=user,
        notes=f"تم تسجيل العميل آلياً عبر المساعد الذكي بناءً على طلب {user.get_full_name() or user.username}."
    )

    LeadStageHistory.objects.create(
        lead=lead,
        from_stage=None,
        to_stage=stage,
        changed_by=user,
        notes="تسجيل أولي عبر المساعد الذكي"
    )

    LeadAuditLog.objects.create(
        lead=lead,
        user=user,
        action="إنشاء عميل عبر المساعد الذكي",
        changes=f"تمت الإضافة بنجاح وإسناده للبائع {assigned_user.get_full_name() or assigned_user.username}"
    )

    calculate_lead_score(lead)
    lead.refresh_from_db()

    action_data["status"] = "completed"
    action_data["lead_id"] = lead.id
    action_data["lead_score"] = lead.score
    action_data["score_tier_display"] = lead.score_tier_display_ar
    action_data["score_badge_color"] = lead.score_badge_color
    action_data["completed_at"] = timezone.now().isoformat()
    action_data["completed_by"] = user.get_full_name() or user.username

    message.pending_action_json = action_data
    message.save(update_fields=['pending_action_json'])

    return {"success": True, "lead": lead, "action_data": action_data}


def execute_confirmed_lead_update(message, user) -> Dict[str, Any]:
    """Executes confirmed lead updates (budget, phone, project, unit type), recalculates score and audits."""
    action_data = dict(message.pending_action_json)
    lead_id = action_data.get("lead_id")

    try:
        lead = Lead.objects.get(id=lead_id)
    except Lead.DoesNotExist:
        return {"success": False, "error": "تعذر العثور على العميل في قاعدة البيانات."}

    is_admin = getattr(user, 'is_superuser', False) or getattr(user, 'is_staff', False)
    user_role = getattr(user, 'role', '') if hasattr(user, 'role') else ''
    is_manager = is_admin or user_role in ('manager', 'admin', 'general_manager', 'sales_manager')

    if not is_manager and lead.assigned_to and lead.assigned_to != user:
        return {
            "success": False,
            "error": f"عفواً، ليس لديك صلاحية تعديل العميل ({lead.full_name}) لأنه مسند للبائع ({lead.assigned_to.get_full_name() or lead.assigned_to.username})."
        }

    update_fields_list = []

    if action_data.get("budget_max") is not None:
        lead.budget_max = Decimal(str(action_data["budget_max"]))
        update_fields_list.append("budget_max")
    if action_data.get("budget_min") is not None:
        lead.budget_min = Decimal(str(action_data["budget_min"]))
        update_fields_list.append("budget_min")
    if action_data.get("phone"):
        lead.phone = action_data["phone"]
        update_fields_list.append("phone")
    if action_data.get("project_id"):
        lead.preferred_project_id = action_data["project_id"]
        update_fields_list.append("preferred_project")
    if action_data.get("unit_type_id"):
        lead.preferred_unit_type_id = action_data["unit_type_id"]
        update_fields_list.append("preferred_unit_type")
    if action_data.get("bedrooms") is not None:
        lead.preferred_bedrooms = action_data["bedrooms"]
        update_fields_list.append("preferred_bedrooms")

    if update_fields_list:
        update_fields_list.append("updated_at")
        lead.save(update_fields=update_fields_list)

    calculate_lead_score(lead)
    lead.refresh_from_db()

    changes_summary = ", ".join([f"{c['field']}: {c['old']} ⬅️ {c['new']}" for c in action_data.get("changes", [])]) or "تحديث البيانات عبر المساعد الذكي"
    LeadAuditLog.objects.create(
        lead=lead,
        user=user,
        action="تعديل بيانات العميل عبر المساعد الذكي",
        changes=changes_summary
    )

    action_data["status"] = "completed"
    action_data["lead_score"] = lead.score
    action_data["score_tier_display"] = lead.score_tier_display_ar
    action_data["score_badge_color"] = lead.score_badge_color
    action_data["completed_at"] = timezone.now().isoformat()
    action_data["completed_by"] = user.get_full_name() or user.username

    message.pending_action_json = action_data
    message.save(update_fields=['pending_action_json'])

    return {"success": True, "lead": lead, "action_data": action_data}


def execute_confirmed_stage_transition(message, user) -> Dict[str, Any]:
    """Executes a confirmed pipeline stage change action, triggering audit, history, and notifications."""
    action_data = dict(message.pending_action_json)
    lead_id = action_data.get("lead_id")
    to_stage_id = action_data.get("to_stage_id")

    try:
        lead = Lead.objects.get(id=lead_id)
        to_stage = Stage.objects.get(id=to_stage_id)
    except (Lead.DoesNotExist, Stage.DoesNotExist):
        return {"success": False, "error": "تعذر العثور على العميل أو المرحلة في قاعدة البيانات."}

    is_admin = getattr(user, 'is_superuser', False) or getattr(user, 'is_staff', False)
    user_role = getattr(user, 'role', '') if hasattr(user, 'role') else ''
    is_manager = is_admin or user_role in ('manager', 'admin', 'general_manager', 'sales_manager')

    if not is_manager and lead.assigned_to and lead.assigned_to != user:
        return {
            "success": False,
            "error": f"عفواً، ليس لديك صلاحية نقل مرحلة العميل ({lead.full_name}) لأنه مسند للبائع ({lead.assigned_to.get_full_name() or lead.assigned_to.username})."
        }

    old_stage = lead.current_stage
    lead.current_stage = to_stage

    if to_stage.is_lost:
        lead.loss_reason = action_data.get("loss_reason") or "تم تسجيل الخسارة عبر المساعد الذكي"

    lead.save(update_fields=['current_stage', 'loss_reason', 'updated_at'])

    LeadStageHistory.objects.create(
        lead=lead,
        from_stage=old_stage,
        to_stage=to_stage,
        changed_by=user,
        notes=f"نقل المرحلة عبر المساعد الذكي بناءً على طلب {user.get_full_name() or user.username}."
    )

    LeadAuditLog.objects.create(
        lead=lead,
        user=user,
        action="تغيير مرحلة البيع",
        changes=f"تم النقل من ({old_stage.name_ar if old_stage else 'غير محدد'}) إلى ({to_stage.name_ar})"
    )

    action_data["status"] = "completed"
    action_data["completed_at"] = timezone.now().isoformat()
    action_data["completed_by"] = user.get_full_name() or user.username

    message.pending_action_json = action_data
    message.save(update_fields=['pending_action_json'])

    return {"success": True, "lead": lead, "to_stage": to_stage, "action_data": action_data}


def execute_confirmed_ai_action(message, user) -> Dict[str, Any]:
    """Master action executor dispatching based on action_type."""
    if not message or not message.has_pending_action:
        return {"success": False, "error": "لا يوجد إجراء معلق لهذه الرسالة."}

    action_data = message.pending_action_data
    if action_data.get("status") == "completed":
        return {"success": False, "error": "تم تنفيذ هذا الإجراء بالفعل سابقاً.", "already_done": True}

    action_type = action_data.get("action_type")
    if action_type == "create_activity":
        return execute_confirmed_activity_action(message, user)
    elif action_type == "create_lead":
        return execute_confirmed_lead_creation(message, user)
    elif action_type == "update_lead":
        return execute_confirmed_lead_update(message, user)
    elif action_type == "change_stage":
        return execute_confirmed_stage_transition(message, user)

    return {"success": False, "error": f"نوع الإجراء ({action_type}) غير مدعوم."}


# Backwards compatibility aliases
detect_and_stage_activity_action = detect_and_stage_ai_action
detect_and_stage_lead_creation_action = detect_and_stage_ai_action
detect_and_stage_stage_transition_action = detect_and_stage_ai_action
