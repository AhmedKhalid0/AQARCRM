"""Lead Import — Import leads from Excel/CSV files with flexible column mapping & template generator."""
import io
from decimal import Decimal
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from django.contrib.auth.models import User
from apps.accounts.permissions import has_role
from apps.leads.models import Lead, LeadSource, LeadAuditLog
from apps.pipeline.models import Stage, LeadStageHistory
from apps.projects.models import Project, UnitType
from .distribution import auto_assign_lead
from .scoring import calculate_lead_score


@login_required
def import_leads_view(request):
    """Import leads from Excel/CSV file."""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية استيراد العملاء.')
        return redirect('lead_list')

    if request.method == 'POST':
        file = request.FILES.get('file')
        if not file:
            messages.error(request, 'يرجى اختيار ملف Excel أو CSV.')
            return redirect('import_leads')

        try:
            result = _process_import_file(file, request.user)
            messages.success(
                request,
                f'✅ تم استيراد {result["created"]} عميل بنجاح. '
                f'تم تخطي {result["skipped"]} (مكرر). '
                f'أخطاء: {result["errors"]}.'
            )
        except Exception as e:
            messages.error(request, f'حدث خطأ أثناء معالجة الملف: {str(e)}')

        return redirect('lead_list')

    return render(request, 'leads/import_leads.html', {
        'title': 'استيراد عملاء من Excel',
    })


@login_required
def download_import_template_view(request):
    """Generate and return a formatted sample Excel template (.xlsx) for importing leads."""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية الوصول.')
        return redirect('lead_list')

    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "نموذج استيراد العملاء"
    ws.sheet_view.rightToLeft = True

    headers = [
        ('الاسم الكامل *', 'مطلوب'),
        ('رقم الهاتف *', 'مطلوب (11 رقم)'),
        ('هاتف بديل', 'اختياري'),
        ('البريد الإلكتروني', 'اختياري'),
        ('المصدر', 'مثل: فيسبوك، إحالة، معرض'),
        ('البروكر / الوسيط', 'اسم شركة البروكر (اختياري)'),
        ('المشروع المفضل', 'اسم المشروع'),
        ('نوع الوحدة', 'شقة، فيلا، تجاري'),
        ('الميزانية من', 'أرقام فقط'),
        ('الميزانية إلى', 'أرقام فقط'),
        ('الموقع المفضل', 'مثل: التجمع، الشيخ زايد'),
        ('غرف النوم', 'عدد الغرف'),
        ('ملاحظات', 'تفاصيل إضافية عن رغبة العميل'),
    ]

    # Header styling
    header_fill = PatternFill(start_color="107569", end_color="107569", fill_type="solid")
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin', color='D0D5DD'),
        right=Side(style='thin', color='D0D5DD'),
        top=Side(style='thin', color='D0D5DD'),
        bottom=Side(style='thin', color='D0D5DD')
    )

    for col_num, (header_text, _) in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num, value=header_text)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin_border

    # Sample rows
    sample_data = [
        ["محمود إبراهيم الشناوي", "01012345678", "01198765432", "mahmoud@example.com", "فيسبوك", "شركة الأهرام للوساطة", "مشروع اللوتس", "شقة", 3000000, 4500000, "التجمع الخامس", 3, "مهتم بالتقسيط على 7 سنوات ومعاينة قريبة"],
        ["سارة عبد العزيز", "01234567890", "", "sara@example.com", "إحالة عميل", "", "كمبوند الياسمين", "فيلا", 8000000, 12000000, "الشيخ زايد", 4, "طلب إرسال بروشور وتفاصيل أنظمة السداد على الواتساب"],
        ["خالد مصطفى علام", "01511223344", "01099887766", "", "موقع الشركة", "كولدويل بانكر", "", "تجاري", 2000000, 3500000, "العاصمة الإدارية", 1, "يبحث عن محل تجاري أو مكتب استثماري"],
    ]

    sample_font = Font(name="Arial", size=10)
    for row_num, row_data in enumerate(sample_data, 2):
        for col_num, val in enumerate(row_data, 1):
            cell = ws.cell(row=row_num, column=col_num, value=val)
            cell.font = sample_font
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="right" if isinstance(val, str) else "center", vertical="center")

    # Column widths
    for col_num in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col_num)].width = 22

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response['Content-Disposition'] = 'attachment; filename="leads_import_template.xlsx"'
    return response


def _clean_phone(val):
    """Normalize phone numbers to clean Egyptian or standard format."""
    if not val:
        return ''
    # convert float/int to str without decimals
    s = str(val).split('.')[0] if isinstance(val, (int, float)) else str(val)
    s = ''.join(c for c in s if c.isdigit() or c == '+').strip()
    if s.startswith('+20'):
        s = '0' + s[3:]
    elif s.startswith('0020'):
        s = '0' + s[4:]
    elif s.startswith('20') and len(s) == 12:
        s = '0' + s[2:]
    return s


def _clean_decimal(val):
    """Safely convert numeric string or number to Decimal or None."""
    if val is None or val == '':
        return None
    try:
        clean_s = str(val).replace(',', '').strip()
        return Decimal(clean_s)
    except Exception:
        return None


def _clean_int(val):
    """Safely convert numeric string or number to Integer or None."""
    if val is None or val == '':
        return None
    try:
        return int(float(str(val).strip()))
    except Exception:
        return None


def _process_import_file(file, user):
    """Process Excel/CSV file and create leads with smart mapping, auto-scoring & distribution."""
    import openpyxl

    result = {'created': 0, 'skipped': 0, 'errors': 0}

    # Get default stage (first active stage)
    default_stage = Stage.objects.filter(is_active=True).order_by('order').first()
    if not default_stage:
        raise ValueError('لا توجد مراحل مسار مبيعات نشطة في النظام.')

    # Read file
    if file.name.endswith('.csv'):
        import csv
        content = file.read().decode('utf-8-sig')
        reader = csv.DictReader(io.StringIO(content))
        rows = list(reader)
    else:
        wb = openpyxl.load_workbook(file, read_only=True, data_only=True)
        ws = wb.active
        headers = [cell.value for cell in ws[1] if cell.value is not None]
        rows = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if any(row):
                rows.append(dict(zip(headers, row)))

    # Column mapping (flexible — supports Arabic and English headers)
    name_cols = ['الاسم', 'الاسم الكامل', 'name', 'full_name', 'اسم العميل', 'عميل']
    phone_cols = ['الهاتف', 'رقم الهاتف', 'phone', 'mobile', 'الموبايل', 'الجوال', 'هاتف']
    phone_alt_cols = ['هاتف بديل', 'هاتف 2', 'موبايل 2', 'phone2', 'mobile2', 'phone_alt', 'رقم آخر', 'هاتف اضافي']
    email_cols = ['البريد', 'الايميل', 'email', 'بريد', 'البريد الإلكتروني']
    national_id_cols = ['الرقم القومي', 'الهوية', 'national_id', 'بطاقة', 'رقم الهوية']
    source_cols = ['المصدر', 'source', 'مصدر', 'القناة', 'مصدر العميل']
    broker_cols = ['البروكر', 'الوسيط', 'شركة البروكر', 'وسيط', 'broker', 'broker_company']
    project_cols = ['المشروع', 'المشروع المفضل', 'project', 'preferred_project', 'اسم المشروع']
    unit_type_cols = ['نوع الوحدة', 'الوحدة', 'unit_type', 'preferred_unit_type', 'نوع العقار']
    budget_min_cols = ['الميزانية من', 'budget_min', 'الحد الأدنى', 'اقل ميزانية']
    budget_max_cols = ['الميزانية إلى', 'budget_max', 'الحد الأقصى', 'الميزانية', 'budget', 'اكبر ميزانية']
    location_cols = ['الموقع', 'الموقع المفضل', 'location', 'preferred_location', 'المنطقة', 'المكان']
    bedrooms_cols = ['الغرف', 'غرف النوم', 'bedrooms', 'عدد الغرف']
    income_cols = ['الدخل', 'الدخل الشهري', 'income', 'monthly_income']
    notes_cols = ['ملاحظات', 'notes', 'الملاحظات', 'تفاصيل', 'رغبة العميل']
    agent_cols = ['البائع', 'المسؤول', 'agent', 'assigned_to', 'مسؤول المبيعات']

    def get_val(row, col_names):
        for col in col_names:
            for key in row:
                if key and col.lower() in str(key).strip().lower():
                    return row[key]
        return None

    for row in rows:
        raw_name = get_val(row, name_cols)
        raw_phone = get_val(row, phone_cols)

        if not raw_name or not raw_phone:
            result['errors'] += 1
            continue

        name = str(raw_name).strip()
        phone = _clean_phone(raw_phone)

        if not phone or not name:
            result['errors'] += 1
            continue

        # Skip duplicates by phone
        if Lead.objects.filter(phone=phone).exists():
            result['skipped'] += 1
            continue

        try:
            # Source resolution
            source = None
            source_val = get_val(row, source_cols)
            if source_val:
                source_str = str(source_val).strip()
                source = LeadSource.objects.filter(name_ar__icontains=source_str).first()
                if not source:
                    source = LeadSource.objects.filter(name__icontains=source_str).first()

            # Project resolution
            project = None
            project_val = get_val(row, project_cols)
            if project_val:
                project = Project.objects.filter(name__icontains=str(project_val).strip()).first()

            # Unit Type resolution
            unit_type = None
            unit_type_val = get_val(row, unit_type_cols)
            if unit_type_val:
                ut_str = str(unit_type_val).strip()
                unit_type = UnitType.objects.filter(name_ar__icontains=ut_str).first()
                if not unit_type:
                    unit_type = UnitType.objects.filter(name__icontains=ut_str).first()

            # Agent resolution (if explicitly supplied)
            assigned_agent = None
            agent_val = get_val(row, agent_cols)
            if agent_val:
                ag_str = str(agent_val).strip()
                assigned_agent = User.objects.filter(
                    is_active=True,
                    profile__role__name='sales_agent'
                ).filter(first_name__icontains=ag_str).first()

            # Broker resolution
            broker = None
            broker_val = get_val(row, broker_cols)
            if broker_val:
                from apps.brokers.models import BrokerCompany
                b_str = str(broker_val).strip()
                broker = BrokerCompany.objects.filter(name__icontains=b_str, is_active=True).first()

            # Create lead
            lead = Lead.objects.create(
                full_name=name,
                phone=phone,
                phone_alt=_clean_phone(get_val(row, phone_alt_cols)),
                email=str(get_val(row, email_cols) or '').strip(),
                national_id=str(get_val(row, national_id_cols) or '').strip(),
                source=source,
                broker=broker,
                preferred_project=project,
                preferred_unit_type=unit_type,
                preferred_location=str(get_val(row, location_cols) or '').strip(),
                preferred_bedrooms=_clean_int(get_val(row, bedrooms_cols)),
                budget_min=_clean_decimal(get_val(row, budget_min_cols)),
                budget_max=_clean_decimal(get_val(row, budget_max_cols)),
                monthly_income=_clean_decimal(get_val(row, income_cols)),
                current_stage=default_stage,
                assigned_to=assigned_agent,
                notes=str(get_val(row, notes_cols) or '').strip(),
                created_by=user,
            )

            # Record initial stage
            LeadStageHistory.objects.create(
                lead=lead,
                from_stage=None,
                to_stage=default_stage,
                changed_by=user,
                notes='استيراد من ملف Excel/CSV',
            )

            # Auto-assign if not explicitly assigned
            if not lead.assigned_to:
                auto_assign_lead(lead, is_import=True)

            # Recalculate lead quality score and tier
            calculate_lead_score(lead, save=True)

            result['created'] += 1
        except Exception:
            result['errors'] += 1

    return result
    return result
