"""Lead Import — Import leads from Excel/CSV files."""
import io
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.accounts.permissions import has_role
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from .distribution import auto_assign_lead


@login_required
def import_leads_view(request):
    """Import leads from Excel/CSV file."""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية الاستيراد.')
        return redirect('lead_list')

    if request.method == 'POST':
        file = request.FILES.get('file')
        if not file:
            messages.error(request, 'يرجى اختيار ملف.')
            return redirect('import_leads')

        try:
            result = _process_import_file(file, request.user)
            messages.success(
                request,
                f'تم استيراد {result["created"]} عميل بنجاح. '
                f'تم تخطي {result["skipped"]} (مكرر). '
                f'أخطاء: {result["errors"]}.'
            )
        except Exception as e:
            messages.error(request, f'خطأ في معالجة الملف: {str(e)}')

        return redirect('lead_list')

    return render(request, 'leads/import_leads.html', {
        'title': 'استيراد عملاء من Excel',
    })


def _process_import_file(file, user):
    """Process Excel/CSV file and create leads."""
    import openpyxl

    result = {'created': 0, 'skipped': 0, 'errors': 0}

    # Get default stage (first active stage)
    default_stage = Stage.objects.filter(is_active=True).order_by('order').first()
    if not default_stage:
        raise ValueError('لا توجد مراحل نشطة في النظام.')

    # Read file
    if file.name.endswith('.csv'):
        import csv
        content = file.read().decode('utf-8-sig')
        reader = csv.DictReader(io.StringIO(content))
        rows = list(reader)
    else:
        wb = openpyxl.load_workbook(file, read_only=True)
        ws = wb.active
        headers = [cell.value for cell in ws[1] if cell.value]
        rows = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if any(row):
                rows.append(dict(zip(headers, row)))

    # Column mapping (flexible — supports Arabic and English headers)
    name_cols = ['الاسم', 'الاسم الكامل', 'name', 'full_name', 'اسم العميل']
    phone_cols = ['الهاتف', 'رقم الهاتف', 'phone', 'mobile', 'الموبايل']
    email_cols = ['البريد', 'الايميل', 'email', 'بريد']
    source_cols = ['المصدر', 'source', 'مصدر']
    notes_cols = ['ملاحظات', 'notes', 'الملاحظات']
    budget_min_cols = ['الميزانية من', 'budget_min', 'الحد الأدنى']
    budget_max_cols = ['الميزانية إلى', 'budget_max', 'الحد الأقصى']

    def get_val(row, col_names):
        for col in col_names:
            for key in row:
                if key and col.lower() in str(key).lower():
                    return row[key]
        return None

    for row in rows:
        name = get_val(row, name_cols)
        phone = get_val(row, phone_cols)

        if not name or not phone:
            result['errors'] += 1
            continue

        phone = str(phone).strip()
        name = str(name).strip()

        # Skip duplicates
        if Lead.objects.filter(phone=phone).exists():
            result['skipped'] += 1
            continue

        try:
            # Get source if provided
            source = None
            source_name = get_val(row, source_cols)
            if source_name:
                source = LeadSource.objects.filter(name_ar__icontains=str(source_name).strip()).first()

            lead = Lead.objects.create(
                full_name=name,
                phone=phone,
                email=str(get_val(row, email_cols) or '').strip(),
                source=source,
                current_stage=default_stage,
                budget_min=get_val(row, budget_min_cols) or None,
                budget_max=get_val(row, budget_max_cols) or None,
                notes=str(get_val(row, notes_cols) or '').strip(),
                created_by=user,
            )

            # Auto-assign using distribution
            auto_assign_lead(lead)

            result['created'] += 1
        except Exception:
            result['errors'] += 1

    return result
