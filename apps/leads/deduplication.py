"""
Lead Deduplication & Intelligent Merge Engine
AQAR CRM - Real Estate Customer Relationship Management
"""
import re
from typing import List, Dict, Any, Optional, Set
from django.db import transaction
from django.db.models import Q, Count
from django.contrib.auth.models import User
from apps.leads.models import Lead, LeadDocument, LeadAuditLog
from apps.leads.scoring import calculate_lead_score


# ─── 1. Phone Normalization & Utilities ───────────────────────────────────────

ARABIC_INDIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')


def normalize_phone(phone: Optional[str]) -> str:
    """
    Standardizes Egyptian & international phone strings:
    - Replaces Arabic-Indic digits with standard ASCII digits
    - Removes all formatting chars (spaces, dashes, parens, plus, dots)
    - Strips Egypt country codes (+20, 0020, 201...) to local standard 01...
    """
    if not phone:
        return ""

    s = str(phone).translate(ARABIC_INDIC_DIGITS).strip()
    s = re.sub(r'[\s\-\(\)\.\,\/]', '', s)

    # Standardize international prefix + or 00
    if s.startswith('+'):
        s = s[1:]
    elif s.startswith('00'):
        s = s[2:]

    # Egyptian mobile standard: 2010... / 2011... / 2012... / 2015... -> 010...
    if s.startswith('201') and len(s) == 12:
        s = '0' + s[2:]
    elif s.startswith('01') and len(s) == 11:
        pass  # standard 11-digit Egyptian mobile

    return s


def get_phone_variants(phone: Optional[str]) -> List[str]:
    """
    Generates all common format variants for a given phone to query in database.
    """
    clean = normalize_phone(phone)
    if not clean:
        return []

    variants: Set[str] = {clean}
    if clean.startswith('01') and len(clean) == 11:
        # Egyptian format variants
        variants.add('+2' + clean)
        variants.add('002' + clean)
        variants.add('2' + clean)
        variants.add('+20' + clean[1:])
        variants.add(clean[1:])  # 10xxxxxxxx

    return list(variants)


# ─── 2. Duplicate Detection Engine ────────────────────────────────────────────

def find_duplicate_leads(
    phone: Optional[str] = None,
    phone_alt: Optional[str] = None,
    national_id: Optional[str] = None,
    email: Optional[str] = None,
    full_name: Optional[str] = None,
    exclude_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Finds existing duplicate leads based on multiple criteria:
    - Primary phone match
    - Secondary phone (phone_alt) match
    - National ID match
    - Email match
    - Exact full name match (optional)
    """
    phone_clean = normalize_phone(phone)
    phone_alt_clean = normalize_phone(phone_alt)
    nid_clean = str(national_id).strip() if national_id else ""
    email_clean = str(email).strip().lower() if email else ""

    q_filter = Q()
    reasons_map: Dict[int, List[str]] = {}

    # Check Primary Phone
    if phone_clean:
        phone_variants = get_phone_variants(phone_clean)
        p_q = Q(phone__in=phone_variants) | Q(phone_alt__in=phone_variants)
        q_filter |= p_q

    # Check Secondary Phone
    if phone_alt_clean:
        alt_variants = get_phone_variants(phone_alt_clean)
        alt_q = Q(phone__in=alt_variants) | Q(phone_alt__in=alt_variants)
        q_filter |= alt_q

    # Check National ID
    if nid_clean and len(nid_clean) >= 6:
        nid_q = Q(national_id=nid_clean)
        q_filter |= nid_q

    # Check Email
    if email_clean and '@' in email_clean:
        email_q = Q(email__iexact=email_clean)
        q_filter |= email_q

    if not q_filter:
        return []

    qs = Lead.objects.filter(q_filter).select_related('current_stage', 'assigned_to', 'source')
    if exclude_id:
        qs = qs.exclude(pk=exclude_id)

    matches = []
    for lead in qs.distinct():
        reasons = []
        lead_p = normalize_phone(lead.phone)
        lead_alt = normalize_phone(lead.phone_alt)

        if phone_clean and (phone_clean == lead_p or phone_clean == lead_alt):
            reasons.append('مطابقة رقم الهاتف')
        if phone_alt_clean and (phone_alt_clean == lead_p or phone_alt_clean == lead_alt):
            reasons.append('مطابقة الهاتف البديل')
        if nid_clean and lead.national_id and lead.national_id.strip() == nid_clean:
            reasons.append('مطابقة الرقم القومي')
        if email_clean and lead.email and lead.email.strip().lower() == email_clean:
            reasons.append('مطابقة البريد الإلكتروني')

        if not reasons:
            reasons.append('مطابقة بيانات الاتصال')

        matches.append({
            'id': lead.id,
            'full_name': lead.full_name,
            'phone': lead.phone,
            'phone_alt': lead.phone_alt or '',
            'email': lead.email or '',
            'national_id': lead.national_id or '',
            'stage_name': lead.current_stage.name_ar if lead.current_stage else 'غير محدد',
            'stage_color': lead.current_stage.color if lead.current_stage else '#64748b',
            'assigned_to_name': lead.assigned_to.get_full_name() or lead.assigned_to.username if lead.assigned_to else 'غير مسند',
            'source_name': lead.source.name_ar if lead.source else 'غير محدد',
            'score': lead.score,
            'score_tier': lead.score_tier,
            'score_tier_display': lead.score_tier_display_ar,
            'created_at': lead.created_at.strftime('%Y/%m/%d %H:%M'),
            'reasons': reasons,
            'match_reason_str': ' + '.join(reasons),
        })

    return matches


# ─── 3. Full Database Scan for Duplicate Clusters ─────────────────────────────

def scan_all_duplicates(group_by: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Scans the entire database and finds duplicate clusters by phone, national ID, or email.
    """
    if group_by is None:
        group_by = ['phone', 'national_id', 'email']

    clusters: List[Dict[str, Any]] = []
    seen_lead_ids: Set[int] = set()

    # 1. Scan Phone Duplicates
    if 'phone' in group_by:
        dup_phones = (
            Lead.objects.exclude(phone__isnull=True)
            .exclude(phone='')
            .values('phone')
            .annotate(cnt=Count('id'))
            .filter(cnt__gt=1)
            .order_by('-cnt')
        )
        for dp in dup_phones:
            p_val = dp['phone']
            leads = list(Lead.objects.filter(phone=p_val).select_related('current_stage', 'assigned_to', 'source').order_by('id'))
            lead_ids = [l.id for l in leads]
            clusters.append({
                'type': 'phone',
                'type_display': 'رقم الهاتف',
                'key': p_val,
                'leads_count': len(leads),
                'leads': leads,
                'lead_ids': lead_ids,
            })
            seen_lead_ids.update(lead_ids)

    # 2. Scan National ID Duplicates
    if 'national_id' in group_by:
        dup_nids = (
            Lead.objects.exclude(national_id__isnull=True)
            .exclude(national_id='')
            .values('national_id')
            .annotate(cnt=Count('id'))
            .filter(cnt__gt=1)
            .order_by('-cnt')
        )
        for dn in dup_nids:
            nid_val = dn['national_id']
            leads = list(Lead.objects.filter(national_id=nid_val).select_related('current_stage', 'assigned_to', 'source').order_by('id'))
            lead_ids = [l.id for l in leads]
            # Only add if not entirely covered
            if not all(lid in seen_lead_ids for lid in lead_ids):
                clusters.append({
                    'type': 'national_id',
                    'type_display': 'الرقم القومي',
                    'key': nid_val,
                    'leads_count': len(leads),
                    'leads': leads,
                    'lead_ids': lead_ids,
                })
                seen_lead_ids.update(lead_ids)

    # 3. Scan Email Duplicates
    if 'email' in group_by:
        dup_emails = (
            Lead.objects.exclude(email__isnull=True)
            .exclude(email='')
            .values('email')
            .annotate(cnt=Count('id'))
            .filter(cnt__gt=1)
            .order_by('-cnt')
        )
        for de in dup_emails:
            em_val = de['email']
            leads = list(Lead.objects.filter(email=em_val).select_related('current_stage', 'assigned_to', 'source').order_by('id'))
            lead_ids = [l.id for l in leads]
            if not all(lid in seen_lead_ids for lid in lead_ids):
                clusters.append({
                    'type': 'email',
                    'type_display': 'البريد الإلكتروني',
                    'key': em_val,
                    'leads_count': len(leads),
                    'leads': leads,
                    'lead_ids': lead_ids,
                })
                seen_lead_ids.update(lead_ids)

    return {
        'groups': clusters,
        'groups_count': len(clusters),
        'affected_leads_count': len(seen_lead_ids),
    }


# ─── 4. Atomic Lead Merge Engine ──────────────────────────────────────────────

@transaction.atomic
def merge_leads(
    primary_lead: Lead,
    duplicate_leads: List[Lead],
    user: User,
    field_overrides: Optional[Dict[str, Any]] = None,
    notes_action: str = 'combine',
) -> Dict[str, Any]:
    """
    Performs atomic merge of one or more duplicate leads into primary_lead.
    Transfers:
      - Activities
      - Invoices
      - ClientRequests
      - LeadDocuments
      - LeadStageHistories
      - Quotations, Reservations, Contracts (if present)
    Combines notes, fills missing fields, creates LeadAuditLog on primary_lead,
    and deletes duplicate lead records safely.
    """
    field_overrides = field_overrides or {}
    dup_ids = [d.id for d in duplicate_leads if d.id != primary_lead.id]

    if not dup_ids:
        return {'success': False, 'message': 'لا توجد سجلات مكررة محددة للدمج.'}

    stats = {
        'activities_transferred': 0,
        'invoices_transferred': 0,
        'requests_transferred': 0,
        'documents_transferred': 0,
        'stage_history_transferred': 0,
        'quotations_transferred': 0,
        'reservations_transferred': 0,
        'contracts_transferred': 0,
        'merged_leads_count': len(dup_ids),
        'merged_lead_ids': dup_ids,
    }

    # 1. Transfer Activities
    try:
        from apps.activities.models import Activity
        act_count = Activity.objects.filter(lead_id__in=dup_ids).update(lead=primary_lead)
        stats['activities_transferred'] = act_count
    except Exception:
        pass

    # 2. Transfer Invoices
    try:
        from apps.payments.models import Invoice
        inv_count = Invoice.objects.filter(lead_id__in=dup_ids).update(lead=primary_lead)
        stats['invoices_transferred'] = inv_count
    except Exception:
        pass

    # 3. Transfer Client Requests
    try:
        from apps.client_requests.models import ClientRequest
        req_count = ClientRequest.objects.filter(lead_id__in=dup_ids).update(lead=primary_lead)
        stats['requests_transferred'] = req_count
    except Exception:
        pass

    # 4. Transfer Lead Documents
    try:
        doc_count = LeadDocument.objects.filter(lead_id__in=dup_ids).update(lead=primary_lead)
        stats['documents_transferred'] = doc_count
    except Exception:
        pass

    # 5. Transfer Lead Stage History
    try:
        from apps.pipeline.models import LeadStageHistory
        sh_count = LeadStageHistory.objects.filter(lead_id__in=dup_ids).update(lead=primary_lead)
        stats['stage_history_transferred'] = sh_count
    except Exception:
        pass

    # 6. Transfer Quotations
    try:
        from apps.quotations.models import Quotation
        q_count = Quotation.objects.filter(lead_id__in=dup_ids).update(lead=primary_lead)
        stats['quotations_transferred'] = q_count
    except Exception:
        pass

    # 7. Transfer Reservations
    try:
        from apps.reservations.models import Reservation
        res_count = Reservation.objects.filter(lead_id__in=dup_ids).update(lead=primary_lead)
        stats['reservations_transferred'] = res_count
    except Exception:
        pass

    # 8. Transfer Contracts
    try:
        from apps.contracts.models import Contract
        c_count = Contract.objects.filter(lead_id__in=dup_ids).update(lead=primary_lead)
        stats['contracts_transferred'] = c_count
    except Exception:
        pass

    # 9. Combine Notes & Fill Empty Primary Fields
    combined_notes = [primary_lead.notes.strip()] if primary_lead.notes else []

    for dup in duplicate_leads:
        if dup.id == primary_lead.id:
            continue

        if dup.notes and dup.notes.strip():
            note_str = f"--- ملاحظة مدمجة من العميل #{dup.id} ({dup.full_name}) ---\n{dup.notes.strip()}"
            if note_str not in combined_notes:
                combined_notes.append(note_str)

        # Auto-fill missing fields if not provided in primary
        if not primary_lead.phone_alt and dup.phone_alt:
            primary_lead.phone_alt = dup.phone_alt
        if not primary_lead.email and dup.email:
            primary_lead.email = dup.email
        if not primary_lead.national_id and dup.national_id:
            primary_lead.national_id = dup.national_id
        if not primary_lead.preferred_project and dup.preferred_project:
            primary_lead.preferred_project = dup.preferred_project
        if not primary_lead.preferred_unit_type and dup.preferred_unit_type:
            primary_lead.preferred_unit_type = dup.preferred_unit_type
        if not primary_lead.preferred_location and dup.preferred_location:
            primary_lead.preferred_location = dup.preferred_location
        if not primary_lead.preferred_bedrooms and dup.preferred_bedrooms:
            primary_lead.preferred_bedrooms = dup.preferred_bedrooms
        if not primary_lead.budget_min and dup.budget_min:
            primary_lead.budget_min = dup.budget_min
        if not primary_lead.budget_max and dup.budget_max:
            primary_lead.budget_max = dup.budget_max
        if not primary_lead.monthly_income and dup.monthly_income:
            primary_lead.monthly_income = dup.monthly_income
        if not primary_lead.social_media_url and dup.social_media_url:
            primary_lead.social_media_url = dup.social_media_url

    # 10. Apply Explicit Field Overrides
    if 'chosen_full_name' in field_overrides and field_overrides['chosen_full_name']:
        primary_lead.full_name = field_overrides['chosen_full_name']
    if 'chosen_phone' in field_overrides and field_overrides['chosen_phone']:
        primary_lead.phone = field_overrides['chosen_phone']
    if 'chosen_phone_alt' in field_overrides:
        primary_lead.phone_alt = field_overrides['chosen_phone_alt']
    if 'chosen_email' in field_overrides:
        primary_lead.email = field_overrides['chosen_email']
    if 'chosen_national_id' in field_overrides:
        primary_lead.national_id = field_overrides['chosen_national_id']
    if 'chosen_assigned_id' in field_overrides and field_overrides['chosen_assigned_id']:
        primary_lead.assigned_to_id = field_overrides['chosen_assigned_id']
    if 'chosen_stage_id' in field_overrides and field_overrides['chosen_stage_id']:
        primary_lead.current_stage_id = field_overrides['chosen_stage_id']

    if notes_action == 'combine':
        primary_lead.notes = "\n\n".join(combined_notes)
    elif notes_action == 'keep_primary':
        pass  # keep existing
    elif notes_action == 'overwrite' and 'custom_notes' in field_overrides:
        primary_lead.notes = field_overrides['custom_notes']

    primary_lead.save()

    # Recalculate lead quality score
    calculate_lead_score(primary_lead, save=True)

    # 11. Create Audit Trail Log on Primary Lead
    author_name = user.get_full_name() or user.username if user else 'النظام'
    log_changes = (
        f"تم دمج {len(dup_ids)} عميل مكرر (#{', #'.join(map(str, dup_ids))}) مع هذا العميل بواسطة {author_name}.\n"
        f"البيانات المنقولة: {stats['activities_transferred']} نشاط، "
        f"{stats['invoices_transferred']} فاتورة/عقد، "
        f"{stats['requests_transferred']} طلب، "
        f"{stats['documents_transferred']} مستند، "
        f"{stats['stage_history_transferred']} سجل مرحلة."
    )
    LeadAuditLog.objects.create(
        lead=primary_lead,
        user=user,
        action='دمج عميل',
        changes=log_changes
    )

    # 12. Delete Duplicate Lead Records Safely
    Lead.objects.filter(id__in=dup_ids).delete()

    return stats
