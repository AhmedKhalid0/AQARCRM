"""AI Recommendation & Smart Matching Engine for Real Estate CRM.
Provides hybrid matching (statistical scoring + LLM pitch generation)
for Lead-to-Unit and Unit-to-Lead recommendations.
"""
import json
import logging
import urllib.parse
from decimal import Decimal
from django.core.cache import cache
from django.db.models import Q
from django.conf import settings
from typing import List, Dict, Any, Optional

from apps.projects.models import Unit
from apps.leads.models import Lead
from apps.client_requests.models import ClientRequest
from apps.ai_assistant.services.ai_engine import get_gemini_api_key

logger = logging.getLogger(__name__)


def calculate_lead_unit_match_score(lead: Lead, unit: Unit, client_request: Optional[ClientRequest] = None) -> Dict[str, Any]:
    """
    Calculates detailed match score (0-100%) and reasons between a Lead and a Unit.
    Weights:
    - Budget Match: 35 points
    - Unit Type Match: 25 points
    - Project / Location Match: 20 points
    - Area (m²) Match: 10 points
    - Bedrooms Match: 10 points
    """
    score = 0
    reasons = []
    
    # Extract preferences from ClientRequest if present, otherwise from Lead
    budget_min = getattr(client_request, 'budget_min', None) or lead.budget_min
    budget_max = getattr(client_request, 'budget_max', None) or lead.budget_max
    pref_project = getattr(client_request, 'preferred_project', None) or lead.preferred_project
    pref_unit_type = getattr(client_request, 'preferred_unit_type', None) or lead.preferred_unit_type
    pref_area_min = getattr(client_request, 'preferred_area_min', None) or lead.preferred_area_min
    pref_area_max = getattr(client_request, 'preferred_area_max', None) or lead.preferred_area_max
    pref_bedrooms = getattr(client_request, 'preferred_bedrooms', None) or lead.preferred_bedrooms
    pref_location = getattr(client_request, 'preferred_location', '') or lead.preferred_location

    unit_price = Decimal(str(unit.price or 0))
    unit_area = Decimal(str(unit.area or 0))

    # 1. Budget Match (35 pts)
    if budget_min or budget_max:
        b_min = Decimal(str(budget_min or 0))
        b_max = Decimal(str(budget_max or 999999999))
        
        if b_min <= unit_price <= b_max:
            score += 35
            reasons.append(f"السعر ({unit_price:,.0f} ج.م) يقع تماماً ضمن نطاق ميزانية العميل")
        elif b_max > 0 and unit_price <= b_max * Decimal('1.10'): # Within +10%
            score += 25
            reasons.append(f"السعر قريب جداً من ميزانية العميل (أعلى بنسبة بسيطة أقل من 10%)")
        elif b_min > 0 and unit_price >= b_min * Decimal('0.85'): # Slightly under budget
            score += 25
            reasons.append(f"السعر اقتصادي ومناسب جداً لميزانية العميل")
        else:
            reasons.append(f"السعر يختلف عن الميزانية المحددة")
    else:
        # Default partial score if budget not set
        score += 20
        reasons.append("لم يحدد العميل ميزانية محددة، السعر مناسب لفئة المشروع")

    # 2. Unit Type Match (25 pts)
    if pref_unit_type:
        if unit.unit_type_id == pref_unit_type.id:
            score += 25
            reasons.append(f"نوع الوحدة ({unit.unit_type.name_ar}) مطابق لاختيار العميل")
        else:
            reasons.append(f"نوع الوحدة ({unit.unit_type.name_ar}) يختلف عن المفضل ({pref_unit_type.name_ar})")
    else:
        score += 15

    # 3. Project / Location Match (20 pts)
    if pref_project and unit.project_id == pref_project.id:
        score += 20
        reasons.append(f"الوحدة تقع في نفس المشروع المطلوب ({unit.project.name})")
    elif pref_location and unit.project and (pref_location.lower() in unit.project.location.lower() or unit.project.location.lower() in pref_location.lower()):
        score += 18
        reasons.append(f"الوحدة في نفس المنطقة المطلوبة ({unit.project.location})")
    else:
        if not pref_project and not pref_location:
            score += 10
        else:
            reasons.append(f"المشروع: {unit.project.name} ({unit.project.location})")

    # 4. Area Match (10 pts)
    if pref_area_min or pref_area_max:
        a_min = Decimal(str(pref_area_min or 0))
        a_max = Decimal(str(pref_area_max or 99999))
        if a_min <= unit_area <= a_max:
            score += 10
            reasons.append(f"المساحة ({unit_area:.0f} م²) مطابقة للمساحة المطلوبة")
        elif (a_min > 0 and unit_area >= a_min * Decimal('0.9')) or (a_max < 99999 and unit_area <= a_max * Decimal('1.1')):
            score += 7
            reasons.append(f"المساحة ({unit_area:.0f} م²) قريبة من المطلوب")
    else:
        score += 6

    # 5. Bedrooms Match (10 pts)
    if pref_bedrooms:
        if unit.bedrooms == pref_bedrooms:
            score += 10
            reasons.append(f"عدد الغرف ({unit.bedrooms} غرف) مطابق لاحتياج العميل")
        elif abs(unit.bedrooms - pref_bedrooms) == 1:
            score += 5
            reasons.append(f"عدد الغرف ({unit.bedrooms}) قريب من المطلوب ({pref_bedrooms})")
    else:
        score += 6

    # Bonus for Resale value opportunity
    if unit.is_resale and unit.over_price and unit.over_price < 100000:
        score = min(100, score + 4)
        reasons.append("فرصة إعادة بيع (Resale) بأوفر منخفض وسعر تنافسي")

    final_score = min(100, max(0, score))
    
    return {
        'score': final_score,
        'reasons': reasons,
        'is_high_match': final_score >= 75,
    }


def recommend_units_for_lead(lead: Lead, limit: int = 5) -> List[Dict[str, Any]]:
    """
    Returns top recommended available units for a given Lead,
    ordered by match score descending.
    """
    cache_key = f"ai_rec_lead_units_{lead.id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    # Candidate units (Available only)
    candidate_units = Unit.objects.filter(
        is_active=True,
        status__name__in=['Available', 'متاح', 'available', 'جاهز', 'متاحة']
    ).select_related('project', 'unit_type', 'status')

    # If lead has a preferred project, prioritize it
    if lead.preferred_project:
        primary_units = list(candidate_units.filter(project=lead.preferred_project)[:20])
        other_units = list(candidate_units.exclude(project=lead.preferred_project)[:40])
        units_pool = primary_units + other_units
    else:
        units_pool = list(candidate_units[:60])

    scored_list = []
    for unit in units_pool:
        match_info = calculate_lead_unit_match_score(lead, unit)
        scored_list.append({
            'unit': unit,
            'score': match_info['score'],
            'reasons': match_info['reasons'],
            'is_high_match': match_info['is_high_match'],
        })

    # Sort by score descending
    scored_list.sort(key=lambda x: x['score'], reverse=True)
    results = scored_list[:limit]

    # Cache for 10 minutes
    cache.set(cache_key, results, timeout=600)
    return results


def recommend_leads_for_unit(unit: Unit, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Reverse Matching: Finds top candidate leads in the database
    for a given unit (especially valuable for Resale or new listings).
    """
    cache_key = f"ai_rec_unit_leads_{unit.id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    # Candidate leads: Active leads (not won yet)
    candidate_leads = Lead.objects.filter(
        is_active=True
    ).exclude(
        current_stage__is_won=True
    ).select_related('current_stage', 'assigned_to', 'preferred_project', 'preferred_unit_type')

    # Filter pre-candidates by broad price/type/project
    unit_price = Decimal(str(unit.price or 0))
    if unit_price > 0:
        price_q = Q(budget_max__gte=unit_price * Decimal('0.85')) | Q(budget_max__isnull=True)
        type_q = Q(preferred_unit_type=unit.unit_type) | Q(preferred_unit_type__isnull=True)
        proj_q = Q(preferred_project=unit.project) | Q(preferred_project__isnull=True)
        candidate_leads = candidate_leads.filter(price_q & (type_q | proj_q))

    leads_pool = list(candidate_leads[:80])
    scored_leads = []

    for lead in leads_pool:
        match_info = calculate_lead_unit_match_score(lead, unit)
        if match_info['score'] >= 50: # Only relevant matches
            scored_leads.append({
                'lead': lead,
                'score': match_info['score'],
                'reasons': match_info['reasons'],
                'is_high_match': match_info['is_high_match'],
            })

    scored_leads.sort(key=lambda x: (x['score'], x['lead'].score or 0), reverse=True)
    results = scored_leads[:limit]

    cache.set(cache_key, results, timeout=600)
    return results


def generate_ai_whatsapp_pitch(lead: Lead, unit: Unit, client_request: Optional[ClientRequest] = None) -> Dict[str, str]:
    """
    Generates a personalized, highly persuasive Arabic sales pitch & WhatsApp message
    connecting the lead's specific desires with the unit's unique selling points.
    """
    cache_key = f"ai_pitch_{lead.id}_{unit.id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    api_key = get_gemini_api_key()
    
    # Fallback high-quality template if Gemini API key is not configured
    fallback_text = (
        f"مساء الخير أستاذ {lead.full_name}، أتمنى تكون بخير.\n\n"
        f"بناءً على اهتمامك بوحدات {unit.unit_type.name_ar}، أحببت مشاركة فرصة مميزة جداً تم توفيرها اليوم:\n"
        f"📍 مشروع: {unit.project.name} ({unit.project.location})\n"
        f"🏢 وحدة رقم: {unit.unit_number} (مساحة {unit.area:.0f} م² - {unit.bedrooms} غرف)\n"
        f"💰 السعر الإجمالي: {unit.price:,.0f} ج.م\n"
        f"✨ المميزات: إطلالة {unit.view or 'مفتوحة'}، مناسبة تماماً لميزانيتك واختياراتك.\n\n"
        f"هل يناسب حضرتك نحدد موعد لمعاينة الوحدة والتفاصيل؟"
    )

    if not api_key:
        result = {
            'pitch_text': fallback_text,
            'whatsapp_url': f"https://wa.me/{_format_phone_for_whatsapp(lead.phone)}?text={urllib.parse.quote(fallback_text)}"
        }
        cache.set(cache_key, result, timeout=1800)
        return result

    import requests
    prompt = f"""
أنت مستشار عقاري محترف وخبير مبيعات في نظام AQAR CRM.
المطلوب صياغة رسالة تسويقية وبيعية مخصصة وجذابة جداً باللغة العربية (لهجة بيزنس راقية أو فصحى مبسطة) لإرسالها للعميل عبر WhatsApp لإقناعه بمعاينة هذه الوحدة المناسبة له تماماً.

بيانات العميل:
- الاسم: {lead.full_name}
- الميزانية المحددة: من {lead.budget_min or 'غير محدد'} إلى {lead.budget_max or 'غير محدد'} ج.م
- نوع الوحدة المفضل: {lead.preferred_unit_type.name_ar if lead.preferred_unit_type else 'غير محدد'}
- المشروع المفضل: {lead.preferred_project.name if lead.preferred_project else 'غير محدد'}
- الملاحظات والطلبات: {lead.notes or 'مهتم بالشراء والاستثمار'}

بيانات الوحدة المرشحة:
- المشروع: {unit.project.name} - المنطقة: {unit.project.location}
- رقم الوحدة: {unit.unit_number}
- النوع: {unit.unit_type.name_ar}
- المساحة: {unit.area} م²
- السعر: {unit.price:,.0f} ج.م
- عدد الغرف: {unit.bedrooms} - الحمامات: {unit.bathrooms} - الدور: {unit.floor}
- الإطلالة: {unit.view or 'مفتوحة'}
- الوصف: {unit.description or 'وحدة متميزة بتشطيب وموقع ممتاز'}

تعليمات الصياغة:
1. ابدأ بتحية دافئة وراقية باسم العميل.
2. اذكر أن هذه الوحدة تم اختيارها خصيصاً لتطابق طلبه وميزانيته.
3. ركز على القيمة والمزايا (المساحة، الموقع، السعر المناسب).
4. اختتم بسؤال سلس وجذاب لتحديد موعد معاينة (Call to Action).
5. نسق الرسالة بإيموجي عقاري خفيف وأنيق ومسافات واضحة للقراءة على الواتساب.
6. أخرج نص الرسالة فقط بدون أي مقدمات أو خاتمات خارجية.
"""
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": 400
            }
        }
        res = requests.post(url, json=payload, timeout=5)
        if res.status_code == 200:
            ai_data = res.json()
            generated_text = ai_data["candidates"][0]["content"]["parts"][0]["text"].strip()
            if generated_text:
                result = {
                    'pitch_text': generated_text,
                    'whatsapp_url': f"https://wa.me/{_format_phone_for_whatsapp(lead.phone)}?text={urllib.parse.quote(generated_text)}"
                }
                cache.set(cache_key, result, timeout=1800)
                return result
    except Exception as e:
        logger.warning(f"Failed to generate AI pitch via Gemini: {e}")

    result = {
        'pitch_text': fallback_text,
        'whatsapp_url': f"https://wa.me/{_format_phone_for_whatsapp(lead.phone)}?text={urllib.parse.quote(fallback_text)}"
    }
    cache.set(cache_key, result, timeout=1800)
    return result


def _format_phone_for_whatsapp(phone: str) -> str:
    """Cleans and standardizes phone number for WhatsApp wa.me links (Egypt standard default 20)."""
    if not phone:
        return ""
    clean = "".join([c for c in phone if c.isdigit()])
    if clean.startswith("01") and len(clean) == 11:
        return "2" + clean
    if clean.startswith("201"):
        return clean
    return clean
