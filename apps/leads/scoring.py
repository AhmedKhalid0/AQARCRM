"""
Lead Quality Scoring Engine (محرك تصنيف جودة وجدية العملاء)
Evaluates leads from 0 to 100 based on Egyptian real estate market indicators:
1. Engagement & Activities (35 pts)
2. Budget, Requests & Inventory Fit (30 pts)
3. Pipeline Stage Velocity (20 pts)
4. Profile & Data Completeness (15 pts)

Tiers:
- Ready (عميل جاد): 70 - 100
- Interested (عميل مهتم): 40 - 69
- Inquiry (استفسار عام): 0 - 39
"""
from datetime import timedelta
from django.utils import timezone
from django.db.models import Q
from apps.projects.models import Unit


def calculate_lead_score(lead, save=True):
    """Calculate lead score (0-100), determine tier, and record breakdown."""
    if not lead:
        return 0, 'inquiry', {}

    now = timezone.now()
    engagement_score = 0
    engagement_details = []

    budget_score = 0
    budget_details = []

    stage_score = 0
    stage_details = []

    profile_score = 0
    profile_details = []

    # ══════════════════════════════════════════════════════════════════
    # 1. محور التفاعل والأنشطة (Engagement - 35 نقطة كحد أقصى)
    # ══════════════════════════════════════════════════════════════════
    activities = list(lead.activities.select_related('activity_type').all())
    
    # 1.1 المعاينات الميدانية (Site Visits) (+15)
    site_visits = [a for a in activities if ('معاينة' in (a.activity_type.name_ar or '') or 'visit' in (a.activity_type.name.lower() or ''))]
    if site_visits:
        engagement_score += 15
        engagement_details.append('موعد معاينة ميدانية مسجل (+15)')

    # 1.2 الأنشطة والمكالمات الناجحة (+10)
    positive_acts = [a for a in activities if a.is_completed or (a.outcome and any(w in a.outcome for w in ['مهتم', 'موافق', 'حجز', 'تفاصيل', 'interested', 'positive']))]
    if positive_acts:
        engagement_score += 10
        engagement_details.append(f'تم تسجيل {len(positive_acts)} متابعات/مكالمات ناجحة (+10)')

    # 1.3 سرعة وحداثة التفاعل خلال آخر 48 ساعة (+10)
    recent_48h = [a for a in activities if (a.updated_at and a.updated_at >= now - timedelta(hours=48)) or (a.scheduled_at and abs((a.scheduled_at - now).total_seconds()) <= 172800)]
    if recent_48h:
        engagement_score += 10
        engagement_details.append('تفاعل ومتابعة حديثة خلال آخر 48 ساعة (+10)')

    # 1.4 خصم الخمول والتجميد (-10 إذا مر أكثر من 7 أيام بدون متابعة)
    if activities:
        latest_act = max(activities, key=lambda a: a.scheduled_at or a.created_at)
        latest_dt = latest_act.scheduled_at or latest_act.created_at
        if latest_dt and latest_dt < now - timedelta(days=7):
            engagement_score -= 10
            engagement_details.append('تنبيه: لا يوجد نشاط خلال آخر 7 أيام (-10)')
    elif lead.created_at and lead.created_at < now - timedelta(days=7):
        engagement_score -= 10
        engagement_details.append('تنبيه: لم يتم التواصل مع العميل منذ أكثر من أسبوع (-10)')

    engagement_score = max(0, min(35, engagement_score))

    # ══════════════════════════════════════════════════════════════════
    # 2. محور الميزانية ومطابقة الوحدات (Budget & Fit - 30 نقطة)
    # ══════════════════════════════════════════════════════════════════
    # 2.1 وضوح الميزانية (+10)
    if lead.budget_max or lead.budget_min:
        budget_score += 10
        budget_details.append('نطاق الميزانية محدد بوضوح (+10)')

    # 2.2 تسجيل طلب وحدة نشط (+10)
    requests_count = lead.requests.count()
    if requests_count > 0:
        budget_score += 10
        budget_details.append('تم تسجيل طلب بحث عن وحدة عقارية (+10)')

    # 2.3 توفر وحدات مناسبة في المخزون (+10)
    units_qs = Unit.objects.filter(is_active=True, status__name__in=['Available', 'متاح', 'available'])
    if lead.budget_max:
        units_qs = units_qs.filter(price__lte=lead.budget_max)
    if lead.preferred_project:
        units_qs = units_qs.filter(project=lead.preferred_project)
    if lead.preferred_unit_type:
        units_qs = units_qs.filter(unit_type=lead.preferred_unit_type)

    if units_qs.exists():
        budget_score += 10
        budget_details.append('توجد وحدات متطابقة متاحة في المخزون (+10)')

    budget_score = max(0, min(30, budget_score))

    # ══════════════════════════════════════════════════════════════════
    # 3. محور مسار المبيعات (Pipeline Stage - 20 نقطة)
    # ══════════════════════════════════════════════════════════════════
    stage = lead.current_stage
    if stage:
        stage_name = stage.name_ar or stage.name
        if stage.is_won:
            stage_score = 20
            stage_details.append('مرحلة رابحة ومكتملة التعاقد (+20)')
        elif stage.is_lost:
            stage_score = 0
            stage_details.append('صفقة مغلقة/ملغاة (0)')
        elif any(w in stage_name for w in ['تفاوض', 'عقد', 'حجز', 'شيك', 'Negotiation']):
            stage_score = 20
            stage_details.append(f'مرحلة متقدمة: {stage_name} (+20)')
        elif any(w in stage_name for w in ['معاينة', 'زيارة', 'عرض', 'Meeting', 'Visit']):
            stage_score = 15
            stage_details.append(f'مرحلة تفاعلية: {stage_name} (+15)')
        elif any(w in stage_name for w in ['تواصل', 'مؤهل', 'مهتم', 'Contacted', 'Qualified']):
            stage_score = 10
            stage_details.append(f'مرحلة استجابة أولية: {stage_name} (+10)')
        else:
            stage_score = 5
            stage_details.append(f'مرحلة جديدة: {stage_name} (+5)')

    stage_score = max(0, min(20, stage_score))

    # ══════════════════════════════════════════════════════════════════
    # 4. محور اكتمال البيانات والملف (Profile Completeness - 15 نقطة)
    # ══════════════════════════════════════════════════════════════════
    # 4.1 بيانات الاتصال (+5)
    if lead.phone_alt or lead.email:
        profile_score += 5
        profile_details.append('توفر وسائل تواصل بديلة (بريد أو هاتف إضافي) (+5)')

    # 4.2 تفضيل المشروع ونوع الوحدة (+5)
    if lead.preferred_project or lead.preferred_unit_type or lead.preferred_location:
        profile_score += 5
        profile_details.append('تحديد المشروع أو نوع الوحدة والموقع المفضل (+5)')

    # 4.3 المصدر (+5)
    if lead.source:
        profile_score += 5
        profile_details.append(f'مصدر العميل موثق ({lead.source.name_ar}) (+5)')

    profile_score = max(0, min(15, profile_score))

    # ══════════════════════════════════════════════════════════════════
    # Total Score & Tier
    # ══════════════════════════════════════════════════════════════════
    total_score = engagement_score + budget_score + stage_score + profile_score
    total_score = max(0, min(100, total_score))

    if total_score >= 70:
        tier = 'ready'
        tier_ar = 'عميل جاد'
    elif total_score >= 40:
        tier = 'interested'
        tier_ar = 'عميل مهتم'
    else:
        tier = 'inquiry'
        tier_ar = 'استفسار عام'

    breakdown = {
        'total': total_score,
        'tier': tier,
        'tier_ar': tier_ar,
        'engagement': {
            'score': engagement_score,
            'max': 35,
            'details': engagement_details
        },
        'budget_and_units': {
            'score': budget_score,
            'max': 30,
            'details': budget_details
        },
        'pipeline_stage': {
            'score': stage_score,
            'max': 20,
            'details': stage_details
        },
        'profile_completeness': {
            'score': profile_score,
            'max': 15,
            'details': profile_details
        }
    }

    if save:
        lead.score = total_score
        lead.score_tier = tier
        lead.score_breakdown = breakdown
        lead.last_scored_at = now
        lead.save(update_fields=['score', 'score_tier', 'score_breakdown', 'last_scored_at'])

    return total_score, tier, breakdown


def recalculate_all_leads():
    """Recalculate lead score for all active leads in the database."""
    from apps.leads.models import Lead
    leads = Lead.objects.all()
    count = 0
    for lead in leads:
        calculate_lead_score(lead, save=True)
        count += 1
    return count
