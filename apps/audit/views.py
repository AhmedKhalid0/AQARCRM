"""Audit Views - View audit log entries with human-readable diffs."""
import json
import re
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from auditlog.models import LogEntry
from apps.accounts.permissions import has_role

User = get_user_model()

# Mapping of Model Names to Arabic
MODEL_LABELS = {
    'unit': 'وحدة عقارية',
    'lead': 'عميل',
    'project': 'مشروع عقاري',
    'activity': 'نشاط / تواصل',
    'invoice': 'عقد / فاتورة',
    'installment': 'قسط مالي',
    'installmentpayment': 'سداد قسط',
    'payment': 'دفعة مالية',
    'paymentplantemplate': 'قالب سداد',
    'clientrequest': 'طلب عميل',
    'user': 'مستخدم',
    'userprofile': 'ملف مستخدم',
    'company': 'شركة',
    'branch': 'فرع',
    'pipelinestage': 'مرحلة مبيعات',
    'unittype': 'نوع وحدة',
    'unitstatus': 'حالة وحدة',
    'leadstatus': 'حالة عميل',
    'leadsource': 'مصدر عميل',
}

# Mapping of Field Names to Arabic
FIELD_LABELS = {
    'is_resale': 'نوع البيع (ريسيل)',
    'resale_owner_name': 'اسم مالك الريسيل',
    'resale_owner_phone': 'هاتف مالك الريسيل',
    'original_contract_price': 'سعر العقد الأصلي',
    'paid_amount_to_developer': 'المدفوع للمطور',
    'over_price': 'الأوفر برايس',
    'remaining_installments_amount': 'المتبقي للمطور',
    'maintenance_deposit_status': 'وديعة الصيانة',
    'resale_listed_at': 'تاريخ طرح الريسيل',
    'status': 'الحالة',
    'price': 'السعر',
    'unit_price': 'سعر الوحدة',
    'total_amount': 'المبلغ الإجمالي',
    'paid_amount': 'المبلغ المسدد',
    'discount_type': 'نوع الخصم',
    'discount_value': 'قيمة الخصم',
    'payment_plan': 'خطة السداد',
    'title': 'العنوان',
    'description': 'الوصف / التفاصيل',
    'activity_type': 'نوع النشاط',
    'lead': 'العميل',
    'assigned_to': 'المسؤول / المندوب',
    'created_by': 'أنشئ بواسطة',
    'priority': 'الأولوية',
    'is_completed': 'اكتمال النشاط',
    'outcome': 'النتيجة',
    'score': 'تقييم العميل (Score)',
    'score_breakdown': 'تفاصيل التقييم',
    'first_name': 'الاسم الأول',
    'last_name': 'اسم العائلة',
    'full_name': 'الاسم بالكامل',
    'phone': 'رقم الهاتف',
    'secondary_phone': 'هاتف إضافي',
    'email': 'البريد الإلكتروني',
    'budget_min': 'الحد الأدنى للميزانية',
    'budget_max': 'الحد الأقصى للميزانية',
    'notes': 'الملاحظات',
    'unit': 'الوحدة العقارية',
    'project': 'المشروع',
    'area': 'المساحة (م²)',
    'bedrooms': 'عدد الغرف',
    'bathrooms': 'عدد الحمامات',
    'floor': 'الدور',
    'unit_number': 'رقم الوحدة',
    'stage': 'مرحلة المبيعات',
    'down_payment': 'مقدم التعاقد',
    'due_date': 'تاريخ الاستحقاق',
    'amount': 'المبلغ',
    'penalty_amount': 'غرامة التأخير',
    'receipt_number': 'رقم الإيصال',
    'payment_method': 'طريقة الدفع',
    'name': 'الاسم',
    'name_ar': 'الاسم بالعربية',
    'is_active': 'نشط / مفعل',
}

# Value Humanizers
def humanize_value(field_name, val):
    if val is None or val == 'None' or val == '':
        return '—'
    
    val_str = str(val).strip()
    
    # Booleans
    if val_str.lower() in ('true', '1'):
        return 'نعم'
    if val_str.lower() in ('false', '0'):
        return 'لا'
    
    # Financial / Numeric formatting
    if any(k in field_name for k in ('price', 'amount', 'budget', 'over_price', 'total', 'paid', 'remaining')):
        try:
            num = float(val_str)
            if num.is_integer():
                return f"{int(num):,} ج.م"
            return f"{num:,.2f} ج.م"
        except (ValueError, TypeError):
            pass

    # Status / Priority values
    status_map = {
        'pending': 'قيد الانتظار',
        'active': 'نشط / معتمد',
        'completed': 'مكتمل',
        'cancelled': 'ملغي',
        'partial': 'جزئي',
        'paid': 'مدفوع',
        'overdue': 'متأخر',
        'high': 'مرتفع',
        'normal': 'عادي',
        'low': 'منخفض',
        'fixed': 'مبلغ ثابت',
        'percentage': 'نسبة مئوية (%)',
        'available': 'متاح للبيع',
        'reserved': 'محجوز',
        'sold': 'تم البيع',
    }
    if val_str in status_map:
        return status_map[val_str]

    # Clean unicode escape sequences if any
    try:
        if '\\u' in val_str:
            val_str = val_str.encode('utf-8').decode('unicode_escape')
    except Exception:
        pass

    # Trim if overly long
    if len(val_str) > 120:
        return val_str[:117] + '...'

    return val_str


def parse_entry_changes(entry):
    """Parses django-auditlog entry changes into a human-readable list of field modifications."""
    raw = entry.changes
    if not raw:
        return []

    changes_dict = {}
    if isinstance(raw, dict):
        changes_dict = raw
    elif isinstance(raw, str):
        try:
            changes_dict = json.loads(raw)
        except Exception:
            # Try evaluating simple python dict representation
            try:
                import ast
                changes_dict = ast.literal_eval(raw)
            except Exception:
                return [{'field_label': 'التفاصيل', 'old': '—', 'new': str(raw)}]

    if not isinstance(changes_dict, dict):
        return []

    parsed_list = []
    for field, diff in changes_dict.items():
        field_label = FIELD_LABELS.get(field, field)
        
        # Skip internal or noise fields if wanted
        if field in ('id', 'created_at', 'updated_at', 'score_breakdown'):
            continue

        old_val = '—'
        new_val = '—'

        if isinstance(diff, (list, tuple)) and len(diff) == 2:
            old_val = humanize_value(field, diff[0])
            new_val = humanize_value(field, diff[1])
        elif isinstance(diff, (list, tuple)) and len(diff) == 1:
            new_val = humanize_value(field, diff[0])
        else:
            new_val = humanize_value(field, diff)

        # For create action, don't show empty old val
        if entry.action == 0 and old_val == '—':
            parsed_list.append({
                'field_name': field,
                'field_label': field_label,
                'is_create': True,
                'value': new_val,
                'old': '—',
                'new': new_val,
            })
        else:
            parsed_list.append({
                'field_name': field,
                'field_label': field_label,
                'is_create': False,
                'old': old_val,
                'new': new_val,
            })

    return parsed_list


@login_required
def audit_log_view(request):
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية الوصول لسجل التغييرات.')
        return redirect('dashboard')

    qs = LogEntry.objects.select_related('actor', 'content_type').order_by('-timestamp')

    # Filters
    action_filter = request.GET.get('action', '')
    if action_filter != '':
        try:
            qs = qs.filter(action=int(action_filter))
        except ValueError:
            pass

    actor_filter = request.GET.get('actor', '')
    if actor_filter:
        qs = qs.filter(actor_id=actor_filter)

    content_type_filter = request.GET.get('content_type', '')
    if content_type_filter:
        qs = qs.filter(content_type__model=content_type_filter)

    search_query = request.GET.get('search', '').strip()
    if search_query:
        qs = qs.filter(object_repr__icontains=search_query)

    # Counts for KPIs
    total_count = qs.count()
    create_count = qs.filter(action=0).count()
    update_count = qs.filter(action=1).count()
    delete_count = qs.filter(action=2).count()

    paginator = Paginator(qs, 30)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    # Prepare enhanced entries
    enhanced_entries = []
    for entry in page_obj:
        model_name = entry.content_type.model if entry.content_type else ''
        content_type_ar = MODEL_LABELS.get(model_name, entry.content_type.name if entry.content_type else 'عنصر')
        
        parsed_changes = parse_entry_changes(entry)
        
        enhanced_entries.append({
            'entry': entry,
            'content_type_ar': content_type_ar,
            'changes_list': parsed_changes,
            'changes_count': len(parsed_changes),
        })

    # Actors and Content Types for filter dropdowns
    users = User.objects.filter(is_active=True).order_by('first_name', 'username')
    content_types = ContentType.objects.filter(
        model__in=list(MODEL_LABELS.keys())
    ).order_by('model')

    context = {
        'page_obj': page_obj,
        'enhanced_entries': enhanced_entries,
        'total_count': total_count,
        'create_count': create_count,
        'update_count': update_count,
        'delete_count': delete_count,
        'action_filter': action_filter,
        'actor_filter': actor_filter,
        'content_type_filter': content_type_filter,
        'search_query': search_query,
        'users': users,
        'content_types': content_types,
        'model_labels': MODEL_LABELS,
    }
    return render(request, 'audit/audit_log.html', context)
