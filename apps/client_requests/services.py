"""Client Requests Services — Business logic for smart matching, proposal workflows & closing."""
from decimal import Decimal
from django.utils import timezone
from django.db.models import Q
from .models import ClientRequest, RequestStatus, RequestUnitProposal
from apps.projects.models import Unit
from apps.pipeline.models import Stage


def get_request_statistics(user):
    """حساب إحصائيات طلبات العملاء بناءً على الصلاحيات"""
    from .views import _get_request_queryset
    qs = _get_request_queryset(user)

    total = qs.count()
    active_count = qs.filter(
        status__name__in=['new', 'matched', 'offered', 'viewing', 'negotiation']
    ).count()
    viewing_count = qs.filter(status__name='viewing').count()
    won_count = qs.filter(status__name='won').count()
    lost_count = qs.filter(status__name='lost').count()

    return {
        'total': total,
        'active': active_count,
        'viewing': viewing_count,
        'won': won_count,
        'lost': lost_count,
    }


def match_units_for_request(req, max_results=50):
    """
    خوارزمية المطابقة الذكية للوحدات المتاحة مع احتساب نسبة التوافق (Match Score %)
    """
    units = Unit.objects.filter(
        is_active=True,
        status__name__in=['Available', 'متاح', 'available'],
    ).select_related('project', 'unit_type', 'status')

    # Quick pre-filter if project is specified
    if req.preferred_project:
        units = units.filter(project=req.preferred_project)

    scored_units = []
    
    # Pre-fetch existing proposals to know if unit was already proposed
    proposed_unit_ids = set(
        req.proposals.values_list('unit_id', flat=True)
    )

    for unit in units:
        score = 0
        reasons = []

        # 1. Unit Type Match (25 pts)
        if req.preferred_unit_type:
            if unit.unit_type_id == req.preferred_unit_type_id:
                score += 25
                reasons.append('نوع الوحدة مطابق تماماً')
        else:
            score += 20  # Neutral / any type

        # 2. Budget Match (35 pts)
        price = Decimal(str(unit.price)) if unit.price else Decimal(0)
        b_min = Decimal(str(req.budget_min)) if req.budget_min else None
        b_max = Decimal(str(req.budget_max)) if req.budget_max else None

        if b_min and b_max:
            if b_min <= price <= b_max:
                score += 35
                reasons.append('السعر يقع ضمن الميزانية المحددة')
            elif price < b_min and price >= b_min * Decimal('0.85'):
                score += 28
                reasons.append('السعر أقل قليلاً من الميزانية (فرصة مميزة)')
            elif price > b_max and price <= b_max * Decimal('1.10'):
                score += 20
                reasons.append('السعر أعلى بفارق بسيط (أقل من 10%)')
        elif b_max:
            if price <= b_max:
                score += 35
                reasons.append('السعر ضمن الحد الأقصى للميزانية')
            elif price <= b_max * Decimal('1.10'):
                score += 20
                reasons.append('السعر أعلى قليلاً من الحد الأقصى')
        elif b_min:
            if price >= b_min:
                score += 35
                reasons.append('السعر مناسب للحد الأدنى')
        else:
            score += 25  # No budget restriction

        # 3. Bedrooms Match (15 pts)
        if req.preferred_bedrooms:
            if unit.bedrooms == req.preferred_bedrooms:
                score += 15
                reasons.append(f'عدد الغرف مطابق ({unit.bedrooms} غرف)')
            elif abs((unit.bedrooms or 0) - req.preferred_bedrooms) == 1:
                score += 8
                reasons.append(f'فارق غرفة واحدة ({unit.bedrooms} بدلاً من {req.preferred_bedrooms})')
        else:
            score += 10

        # 4. Area Match (15 pts)
        area = Decimal(str(unit.area)) if unit.area else None
        a_min = Decimal(str(req.preferred_area_min)) if req.preferred_area_min else None
        a_max = Decimal(str(req.preferred_area_max)) if req.preferred_area_max else None

        if area:
            if a_min and a_max:
                if a_min <= area <= a_max:
                    score += 15
                    reasons.append(f'المساحة مطابقة ({area} م²)')
                elif area >= a_min * Decimal('0.9') and area <= a_max * Decimal('1.1'):
                    score += 10
                    reasons.append(f'المساحة قريبة جداً ({area} م²)')
            elif a_min and area >= a_min:
                score += 15
                reasons.append(f'المساحة تلبي الحد الأدنى ({area} م²)')
            elif a_max and area <= a_max:
                score += 15
                reasons.append(f'المساحة ضمن الحد الأقصى ({area} م²)')
            else:
                score += 8
        else:
            score += 8

        # 5. Location / Project Match (10 pts)
        if req.preferred_location:
            loc = (unit.project.location or '').lower()
            proj_name = (unit.project.name or '').lower()
            target_loc = req.preferred_location.lower()
            if target_loc in loc or target_loc in proj_name:
                score += 10
                reasons.append('الموقع والمشروع مطابقان للتفضيلات')
        else:
            score += 10

        # Cap score at 100
        score = min(100, score)

        # Only include units that have some relevance (score >= 40)
        if score >= 40:
            unit.match_score = score
            unit.match_reasons = reasons
            unit.is_already_proposed = unit.pk in proposed_unit_ids
            scored_units.append(unit)

    # Sort by highest score, then by price
    scored_units.sort(key=lambda u: (-u.match_score, u.price or 0))
    return scored_units[:max_results]


def propose_unit(req, unit, user, notes=''):
    """ترشيح وحدة للطلب وتحديث حالة الطلب إذا كان جديداً"""
    proposal, created = RequestUnitProposal.objects.update_or_create(
        request=req,
        unit=unit,
        defaults={
            'proposed_by': user,
            'client_feedback': notes,
        }
    )

    # Auto-advance status to 'offered' if currently 'new' or 'matched'
    if req.status.name in ['new', 'matched']:
        offered_status = RequestStatus.objects.filter(name='offered').first()
        if offered_status:
            req.status = offered_status
            req.save(update_fields=['status', 'updated_at'])

    return proposal


def record_proposal_feedback(proposal, new_status, feedback, user):
    """تسجيل تعليق وموقف العميل من الوحدة المقترحة"""
    proposal.status = new_status
    if feedback:
        proposal.client_feedback = feedback
    proposal.save()

    # If status is 'viewed' or 'negotiating', advance request status
    req = proposal.request
    if new_status in ['viewed', 'viewing'] and req.status.name not in ['negotiation', 'won', 'lost']:
        viewing_status = RequestStatus.objects.filter(name='viewing').first()
        if viewing_status:
            req.status = viewing_status
            req.save(update_fields=['status', 'updated_at'])
    elif new_status in ['negotiating', 'reserved'] and req.status.name not in ['won', 'lost']:
        neg_status = RequestStatus.objects.filter(name='negotiation').first()
        if neg_status:
            req.status = neg_status
            req.save(update_fields=['status', 'updated_at'])

    return proposal


def close_request_won(req, unit, user, invoice=None, notes=''):
    """إغلاق الطلب بنجاح والتعاقد"""
    won_status = RequestStatus.objects.filter(name='won').first()
    if not won_status:
        won_status = RequestStatus.objects.create(name='won', name_ar='مكتمل - تم التعاقد', color='#198754', order=6)

    req.status = won_status
    req.selected_unit = unit
    if invoice:
        req.invoice = invoice
    req.closed_at = timezone.now()
    req.closed_by = user
    if notes:
        req.notes = f"{req.notes}\n[إغلاق ناجح]: {notes}".strip()
    req.save()

    # Update proposal for this unit
    RequestUnitProposal.objects.filter(request=req, unit=unit).update(status='contracted')

    # Update lead stage to Won if available
    won_stage = Stage.objects.filter(is_won=True, is_active=True).first()
    if won_stage and req.lead.current_stage != won_stage:
        from apps.pipeline.models import LeadStageHistory
        old_stage = req.lead.current_stage
        req.lead.current_stage = won_stage
        req.lead.save(update_fields=['current_stage', 'updated_at'])
        LeadStageHistory.objects.create(
            lead=req.lead,
            from_stage=old_stage,
            to_stage=won_stage,
            changed_by=user,
            notes=f'تم الفوز والتعاقد بناءً على طلب العميل #{req.pk} - الوحدة {unit.unit_number}'
        )

    return req


def close_request_lost(req, reason, notes, user):
    """إغلاق الطلب كملغى أو عدم اتفاق مع توثيق السبب"""
    lost_status = RequestStatus.objects.filter(name='lost').first()
    if not lost_status:
        lost_status = RequestStatus.objects.create(name='lost', name_ar='مغلق - لم يتم الاتفاق', color='#6c757d', order=7)

    req.status = lost_status
    req.cancellation_reason = reason
    req.cancellation_notes = notes
    req.closed_at = timezone.now()
    req.closed_by = user
    req.save()

    return req


def generate_whatsapp_share_text(req, unit):
    """إنشاء نص مهيأ للمشاركة المباشرة عبر واتساب"""
    lead_name = req.lead.full_name
    proj_name = unit.project.name
    unit_type = unit.unit_type.name_ar if unit.unit_type else 'وحدة عقارية'
    price = f"{unit.price:,.0f}" if unit.price else 'عند الاستفسار'
    
    text = (
        f"مرحباً أستاذ {lead_name}،\n\n"
        f"بناءً على طلبكم المسجل لدينا، يسعدنا ترشيح هذه الوحدة المميزة التي تطابق متطلباتكم:\n\n"
        f"🏢 *المشروع:* {proj_name}\n"
        f"🏠 *نوع الوحدة:* {unit_type} (رقم: {unit.unit_number})\n"
        f"📐 *المساحة:* {unit.area} م²\n"
        f"🛏️ *عدد الغرف:* {unit.bedrooms or '—'}\n"
        f"💰 *السعر:* {price} ج.م\n"
        f"📍 *الموقع:* {unit.project.location or 'موقع استراتيجي'}\n\n"
        f"يسعدنا تحديد موعد للمعاينة أو تزويدكم بتفاصيل أنظمة السداد والأقساط المتاحة."
    )
    return text
