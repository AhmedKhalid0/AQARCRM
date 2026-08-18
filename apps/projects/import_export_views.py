"""
Units Import & Export Views — Import/Export Units from/to Excel (xlsx/csv) with Template Generator.
"""
import io
import csv
from decimal import Decimal
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from django.db.models import Q
from django.utils.timezone import now
from apps.accounts.permissions import has_role
from apps.projects.models import Project, Unit, UnitType, UnitStatus


@login_required
def unit_import_view(request):
    """Import units from Excel or CSV file."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية استيراد الوحدات.')
        return redirect('unit_list')

    if request.method == 'POST':
        file = request.FILES.get('file')
        if not file:
            messages.error(request, 'يرجى اختيار ملف Excel (.xlsx) أو CSV صالح.')
            return redirect('unit_import')

        update_existing = request.POST.get('update_existing') == '1'

        try:
            result = _process_unit_import_file(file, update_existing=update_existing)
            
            msg_parts = [f'✅ تم استيراد {result["created"]} وحدة جديدة بنجاح.']
            if result['updated'] > 0:
                msg_parts.append(f'تم تحديث {result["updated"]} وحدة موجودة.')
            if result['skipped'] > 0:
                msg_parts.append(f'تم تخطي {result["skipped"]} صف.')
            if result['errors']:
                msg_parts.append(f'عدد الأخطاء: {len(result["errors"])}.')

            messages.success(request, ' '.join(msg_parts))
            
            if result['errors']:
                for err in result['errors'][:5]:
                    messages.warning(request, f'تنبيه: {err}')
                    
        except Exception as e:
            messages.error(request, f'حدث خطأ أثناء معالجة ملف الاستيراد: {str(e)}')
            return redirect('unit_import')

        return redirect('unit_list')

    return render(request, 'projects/unit_import.html', {
        'title': 'استيراد الوحدات العقارية من Excel',
    })


@login_required
def unit_download_import_template_view(request):
    """Generate and download a ready-to-use Excel template (.xlsx) for importing units."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية الوصول.')
        return redirect('unit_list')

    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "قالب استيراد الوحدات"
    ws.sheet_view.rightToLeft = True

    headers = [
        ('المشروع *', 'اسم المشروع العقاري (مطلوب)'),
        ('رقم الوحدة *', 'رقم أو كود الوحدة مثل: A-102 (مطلوب)'),
        ('العمارة / البلوك', 'اسم أو رقم العمارة أو البلوك'),
        ('نوع الوحدة *', 'شقة، فيلا، تاون هاوس، دوبلكس، مكتب، محل تجاري'),
        ('الحالة', 'متاح، محجوز، مباع (الافتراضي: متاح)'),
        ('المساحة (م²) *', 'المساحة الصافية بالأرقام فقط'),
        ('السعر الإجمالي (ج.م) *', 'السعر الإجمالي بالأرقام فقط'),
        ('غرف النوم', 'عدد غرف النوم'),
        ('الحمامات', 'عدد الحمامات'),
        ('الطابق', 'رقم أو اسم الطابق (الأول، 3، أرضي)'),
        ('الإطلالة', 'الإطلالة (لاندسكيب، بحيرات، شارع رئيسي)'),
        ('الوصف والملاحظات', 'تفاصيل ومواصفات إضافية عن التشطيب والمميزات'),
        ('نوع البيع', 'مطور أو ريسيل'),
        ('المدفوع للمطور (ريسيل)', 'المبلغ المدفوع للمطور حتى الآن إن وجد'),
        ('الأوفر المطلوب (ريسيل)', 'قيمة المكسب أو الأوفر المطلوب إن وجد'),
        ('الأقساط المتبقية (ريسيل)', 'إجمالي الأقساط المتبقية للشركة المطورة'),
        ('اسم مالك الوحدة', 'اسم المالك الحالي في حال الريسيل'),
        ('هاتف مالك الوحدة', 'رقم هاتف المالك للتواصل'),
    ]

    # Header styling
    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid") # Dark Royal Blue
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    for col_num, (header_text, _) in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num, value=header_text)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin_border

    # Sample realistic data
    sample_data = [
        ["ماونتن فيو آي سيتي", "A-101", "عمارة B4", "شقة", "متاح", 145, 4800000, 3, 2, "الثاني", "لاندسكيب وحديقة", "تشطيب الترا سوبر لوكس مع استلام فوري", "مطور", "", "", "", "", ""],
        ["سيليا", "V-205", "المرحلة الأولى", "فيلا", "متاح", 280, 14500000, 4, 4, "أرضي + أول + روف", "إطلالة بحيرة مباشرة", "فيلا منفصلة بتصميم عصري وحديقة خاصة 180م", "مطور", "", "", "", "", ""],
        ["زد إيست", "TH-12", "Zone A", "تاون هاوس", "محجوز", 210, 8900000, 3, 3, "أرضي + أول", "ممشى سياحي", "حجز مبدئي - أنظمة سداد على 8 سنوات", "مطور", "", "", "", "", ""],
        ["ماونتن فيو آي سيتي", "C-304", "عمارة C1", "شقة", "متاح", 130, 4200000, 2, 2, "الثالث", "شارع رئيسي", "عرض ريسيل مميز - استلام بعد 6 شهور", "ريسيل", 1800000, 400000, 2000000, "طارق محمود السعدني", "01012345678"],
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
    response['Content-Disposition'] = 'attachment; filename="units_import_template.xlsx"'
    return response


@login_required
def unit_export_view(request):
    """Export units to Excel based on applied filters."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    units = Unit.objects.filter(is_active=True).select_related('project', 'unit_type', 'status')

    # Apply filters
    search = request.GET.get('search', '').strip()
    if search:
        units = units.filter(
            Q(unit_number__icontains=search) |
            Q(project__name__icontains=search) |
            Q(building__icontains=search) |
            Q(project__location__icontains=search)
        )

    project_filter = request.GET.get('project', '')
    unit_type_filter = request.GET.get('unit_type', '')
    status_filter = request.GET.get('status', '')
    is_resale = request.GET.get('is_resale', '')
    area_min = request.GET.get('area_min', '')
    area_max = request.GET.get('area_max', '')
    price_min = request.GET.get('price_min', '')
    price_max = request.GET.get('price_max', '')

    if project_filter:
        units = units.filter(project_id=project_filter)
    if unit_type_filter:
        units = units.filter(unit_type_id=unit_type_filter)
    if status_filter:
        if status_filter in ['Available', 'Reserved', 'Sold']:
            units = units.filter(status__name__iexact=status_filter)
        else:
            units = units.filter(status_id=status_filter)
    if is_resale == '1':
        units = units.filter(is_resale=True)
    elif is_resale == '0':
        units = units.filter(is_resale=False)

    if area_min:
        try: units = units.filter(area__gte=float(area_min))
        except ValueError: pass
    if area_max:
        try: units = units.filter(area__lte=float(area_max))
        except ValueError: pass

    if price_min:
        try: units = units.filter(price__gte=float(price_min.replace(',', '')))
        except ValueError: pass
    if price_max:
        try: units = units.filter(price__lte=float(price_max.replace(',', '')))
        except ValueError: pass

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "الوحدات العقارية"
    ws.sheet_view.rightToLeft = True

    headers = [
        'المشروع', 'رقم الوحدة', 'العمارة/البلوك', 'نوع الوحدة', 'الحالة',
        'المساحة (م²)', 'السعر الإجمالي (ج.م)', 'سعر المتر (ج.م)', 'غرف النوم', 'الحمامات',
        'الطابق', 'الإطلالة', 'نوع البيع', 'المدفوع للمطور', 'الأوفر المطلوب',
        'إجمالي كاش الريسيل', 'الأقساط المتبقية', 'مالك الوحدة', 'هاتف المالك', 'تاريخ الإضافة'
    ]

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    data_font = Font(name="Arial", size=10)
    for row_num, u in enumerate(units, 2):
        meter_price = round(u.price / u.area) if u.price and u.area and u.area > 0 else ''
        row_data = [
            u.project.name if u.project else '',
            u.unit_number,
            u.building or '',
            u.unit_type.name_ar if u.unit_type else '',
            u.status.name_ar if u.status else '',
            float(u.area) if u.area else '',
            float(u.price) if u.price else '',
            meter_price,
            u.bedrooms or '',
            u.bathrooms or '',
            u.floor or '',
            u.view or '',
            'ريسيل' if u.is_resale else 'مطور',
            float(u.paid_amount_to_developer) if u.paid_amount_to_developer else '',
            float(u.over_price) if u.over_price else '',
            float(u.total_resale_required_cash) if u.total_resale_required_cash else '',
            float(u.remaining_installments_amount) if u.remaining_installments_amount else '',
            u.resale_owner_name or '',
            u.resale_owner_phone or '',
            u.created_at.strftime('%Y-%m-%d') if u.created_at else '',
        ]

        for col_num, val in enumerate(row_data, 1):
            cell = ws.cell(row=row_num, column=col_num, value=val)
            cell.font = data_font
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="right" if isinstance(val, str) else "center", vertical="center")

    for col_num in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col_num)].width = 18

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    timestamp = now().strftime("%Y%m%d_%H%M")
    response['Content-Disposition'] = f'attachment; filename="units_export_{timestamp}.xlsx"'
    return response


def _process_unit_import_file(file, update_existing=True):
    """Parse and insert/update units from uploaded Excel/CSV file."""
    import openpyxl

    filename = file.name.lower()
    rows_data = []

    if filename.endswith('.csv'):
        decoded = file.read().decode('utf-8-sig', errors='replace')
        reader = csv.reader(io.StringIO(decoded))
        rows_data = [r for r in reader if any(cell.strip() for cell in r)]
    elif filename.endswith(('.xlsx', '.xls')):
        wb = openpyxl.load_workbook(file, data_only=True)
        ws = wb.active
        for row in ws.iter_rows(values_only=True):
            if any(c is not None and str(c).strip() != '' for c in row):
                rows_data.append([str(c).strip() if c is not None else '' for c in row])
    else:
        raise ValueError('نوع الملف غير مدعوم. يرجى رفع ملف بصيغة .xlsx أو .csv')

    if not rows_data:
        raise ValueError('الملف فارغ أو لا يحتوي على بيانات صالحة.')

    # Header mapping
    header_row = [str(c).strip() for c in rows_data[0]]
    col_map = _map_unit_columns(header_row)

    if 'project' not in col_map or 'unit_number' not in col_map:
        raise ValueError('الملف يجب أن يحتوي على عمودين أساسيين على الأقل: "المشروع" و "رقم الوحدة".')

    created_count = 0
    updated_count = 0
    skipped_count = 0
    errors = []

    # Cache or create fallback default status and type
    default_status = UnitStatus.objects.filter(Q(name__iexact='Available') | Q(name_ar='متاح')).first()
    if not default_status:
        default_status = UnitStatus.objects.first()
    if not default_status:
        default_status, _ = UnitStatus.objects.get_or_create(name='Available', defaults={'name_ar': 'متاح', 'color': '#10B981', 'is_active': True})

    default_type = UnitType.objects.first()
    if not default_type:
        default_type, _ = UnitType.objects.get_or_create(name_ar='شقة', defaults={'name': 'Apartment', 'is_active': True})

    for idx, row in enumerate(rows_data[1:], start=2):
        try:
            proj_name = _get_val(row, col_map, 'project')
            unit_num = _get_val(row, col_map, 'unit_number')

            if not proj_name or not unit_num:
                skipped_count += 1
                continue

            # 1. Project
            project = Project.objects.filter(name__iexact=proj_name).first()
            if not project:
                project = Project.objects.create(
                    name=proj_name,
                    is_own_project=False,
                    is_active=True
                )

            # 2. Unit Type
            type_str = _get_val(row, col_map, 'unit_type')
            unit_type = None
            if type_str:
                unit_type = UnitType.objects.filter(Q(name_ar__iexact=type_str) | Q(name__iexact=type_str)).first()
                if not unit_type:
                    unit_type = UnitType.objects.create(name_ar=type_str, name=type_str, is_active=True)
            if not unit_type:
                unit_type = default_type

            # 3. Status
            status_str = _get_val(row, col_map, 'status')
            status = None
            if status_str:
                status = UnitStatus.objects.filter(Q(name_ar__iexact=status_str) | Q(name__iexact=status_str)).first()
            if not status:
                status = default_status

            # Numeric fields
            area_val = _clean_decimal(_get_val(row, col_map, 'area')) or Decimal('100.00')
            price_val = _clean_decimal(_get_val(row, col_map, 'price')) or Decimal('1000000')
            bedrooms_val = _clean_int(_get_val(row, col_map, 'bedrooms')) or 2
            bathrooms_val = _clean_int(_get_val(row, col_map, 'bathrooms')) or 1
            floor_val = _get_val(row, col_map, 'floor') or ''
            building_val = _get_val(row, col_map, 'building') or ''
            view_val = _get_val(row, col_map, 'view') or ''
            desc_val = _get_val(row, col_map, 'description') or ''

            # Resale fields
            sale_type = _get_val(row, col_map, 'sale_type')
            is_resale = ('ريسيل' in sale_type or 'resale' in sale_type.lower())
            paid_amount = _clean_decimal(_get_val(row, col_map, 'paid_amount'))
            over_price = _clean_decimal(_get_val(row, col_map, 'over_price'))
            remaining_installments = _clean_decimal(_get_val(row, col_map, 'remaining_installments'))
            resale_owner_name = _get_val(row, col_map, 'resale_owner_name') or ''
            resale_owner_phone = _get_val(row, col_map, 'resale_owner_phone') or ''

            if paid_amount or over_price:
                is_resale = True

            # Lookup existing
            unit = Unit.objects.filter(project=project, unit_number__iexact=unit_num).first()

            if unit:
                if update_existing:
                    unit.unit_type = unit_type
                    unit.status = status
                    unit.area = area_val
                    unit.price = price_val
                    unit.bedrooms = bedrooms_val
                    unit.bathrooms = bathrooms_val
                    unit.floor = floor_val
                    unit.building = building_val
                    unit.view = view_val
                    if desc_val:
                        unit.description = desc_val
                    unit.is_resale = is_resale
                    if is_resale:
                        unit.paid_amount_to_developer = paid_amount
                        unit.over_price = over_price
                        unit.remaining_installments_amount = remaining_installments
                        unit.resale_owner_name = resale_owner_name
                        unit.resale_owner_phone = resale_owner_phone
                        if not unit.resale_listed_at:
                            unit.resale_listed_at = now()
                    unit.is_active = True
                    unit.save()
                    updated_count += 1
                else:
                    skipped_count += 1
            else:
                Unit.objects.create(
                    project=project,
                    unit_number=unit_num,
                    unit_type=unit_type,
                    status=status,
                    area=area_val,
                    price=price_val,
                    bedrooms=bedrooms_val,
                    bathrooms=bathrooms_val,
                    floor=floor_val,
                    building=building_val,
                    view=view_val,
                    description=desc_val,
                    is_resale=is_resale,
                    paid_amount_to_developer=paid_amount,
                    over_price=over_price,
                    remaining_installments_amount=remaining_installments,
                    resale_owner_name=resale_owner_name,
                    resale_owner_phone=resale_owner_phone,
                    resale_listed_at=now() if is_resale else None,
                    is_active=True
                )
                created_count += 1

        except Exception as err:
            errors.append(f'صف {idx}: {str(err)}')

    return {
        'created': created_count,
        'updated': updated_count,
        'skipped': skipped_count,
        'errors': errors
    }


def _map_unit_columns(headers):
    """Match column header names in Arabic and English with prioritized specificity."""
    col_map = {}
    for idx, raw_h in enumerate(headers):
        h = raw_h.strip().lower().replace('*', '').replace(':', '').replace('/', ' ').strip()
        
        # High specificity first to prevent false substring matches (e.g. 'نوع الوحدة' vs 'الوحدة')
        if any(k in h for k in ['نوع الوحدة', 'نوع العقار', 'unit type', 'type']):
            col_map['unit_type'] = idx
        elif any(k in h for k in ['حالة الوحدة', 'الحالة', 'status']):
            col_map['status'] = idx
        elif any(k in h for k in ['اسم مالك الوحدة', 'مالك الوحدة', 'اسم المالك', 'owner name', 'owner']):
            col_map['resale_owner_name'] = idx
        elif any(k in h for k in ['هاتف مالك الوحدة', 'هاتف المالك', 'موبايل المالك', 'owner phone', 'phone']):
            col_map['resale_owner_phone'] = idx
        elif any(k in h for k in ['الأوفر المطلوب', 'قيمة الأوفر', 'الأوفر', 'اوفر', 'مكسب', 'over price', 'over']):
            col_map['over_price'] = idx
        elif any(k in h for k in ['المدفوع للمطور', 'المبلغ المدفوع', 'المدفوع', 'المسدد', 'paid']):
            col_map['paid_amount'] = idx
        elif any(k in h for k in ['الأقساط المتبقية', 'المتبقي من أقساط', 'المتبقي', 'remaining installments', 'remaining']):
            col_map['remaining_installments'] = idx
        elif any(k in h for k in ['نوع البيع', 'طريقة البيع', 'sale type', 'sale_type']):
            col_map['sale_type'] = idx
        elif any(k in h for k in ['رقم الوحدة', 'كود الوحدة', 'رقم/كود', 'unit_number', 'unit number', 'unit_code', 'unit no', 'unit', 'الوحدة']):
            col_map['unit_number'] = idx
        elif any(k in h for k in ['اسم المشروع', 'المشروع', 'project name', 'project']):
            col_map['project'] = idx
        elif any(k in h for k in ['عمارة', 'البلوك', 'المبنى', 'building', 'block']):
            col_map['building'] = idx
        elif any(k in h for k in ['المساحة', 'مساحة', 'area', 'size']):
            col_map['area'] = idx
        elif any(k in h for k in ['السعر الإجمالي', 'إجمالي السعر', 'السعر', 'سعر البيع', 'price', 'total price']):
            col_map['price'] = idx
        elif any(k in h for k in ['غرف النوم', 'عدد الغرف', 'غرف', 'bedrooms', 'rooms']):
            col_map['bedrooms'] = idx
        elif any(k in h for k in ['الحمامات', 'عدد الحمامات', 'حمامات', 'bathrooms', 'baths']):
            col_map['bathrooms'] = idx
        elif any(k in h for k in ['الطابق', 'الدور', 'floor', 'level']):
            col_map['floor'] = idx
        elif any(k in h for k in ['الإطلالة', 'اطلالة', 'الفيو', 'view']):
            col_map['view'] = idx
        elif any(k in h for k in ['الوصف', 'ملاحظات', 'تفاصيل', 'description', 'notes']):
            col_map['description'] = idx
    return col_map


def _get_val(row, col_map, key):
    idx = col_map.get(key)
    if idx is not None and idx < len(row):
        return str(row[idx]).strip()
    return ''


def _clean_decimal(val):
    if not val:
        return None
    try:
        clean_s = str(val).replace(',', '').replace('ج.م', '').replace('EGP', '').strip()
        return Decimal(clean_s)
    except Exception:
        return None


def _clean_int(val):
    if not val:
        return None
    try:
        clean_s = str(val).split('.')[0].strip()
        return int(clean_s)
    except Exception:
        return None
