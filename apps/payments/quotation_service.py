"""Quotation and Smart Brochure Service for AQAR CRM."""
import os
import base64
from decimal import Decimal
import datetime
from dateutil.relativedelta import relativedelta
from django.core.signing import Signer, BadSignature
from django.utils import timezone

signer = Signer(salt='aqar-quotation-salt')

def calculate_quotation_data(unit, lead=None, down_payment_pct=10, years=5, interval_months=3, discount_pct=0, maintenance_pct=8, delivery_payment_pct=0, start_date=None, notes=''):
    """
    Calculates detailed payment schedule and amortization for quotation.
    """
    if start_date is None:
        start_date = timezone.now().date()
    elif isinstance(start_date, str):
        try:
            start_date = datetime.datetime.strptime(start_date, '%Y-%m-%d').date()
        except ValueError:
            start_date = timezone.now().date()

    base_price = Decimal(str(unit.price))
    discount_pct = Decimal(str(discount_pct or 0))
    discount_amount = (base_price * discount_pct) / Decimal('100')
    net_price = base_price - discount_amount

    down_payment_pct = Decimal(str(down_payment_pct or 10))
    down_payment_amount = (net_price * down_payment_pct) / Decimal('100')

    delivery_payment_pct = Decimal(str(delivery_payment_pct or 0))
    delivery_payment_amount = (net_price * delivery_payment_pct) / Decimal('100')

    maintenance_pct = Decimal(str(maintenance_pct or 8))
    maintenance_amount = (net_price * maintenance_pct) / Decimal('100')

    years = int(years or 5)
    interval_months = int(interval_months or 3)
    if interval_months <= 0:
        interval_months = 3

    total_months = years * 12
    num_installments = total_months // interval_months
    if num_installments <= 0:
        num_installments = 1

    remaining_for_installments = net_price - down_payment_amount - delivery_payment_amount
    if remaining_for_installments < 0:
        remaining_for_installments = Decimal('0')

    installment_amount = (remaining_for_installments / Decimal(str(num_installments))).quantize(Decimal('1'))

    # Generate schedule
    schedule = []
    # 1. Down payment (due at start or within 14 days)
    schedule.append({
        'number': 0,
        'label': 'دفعة المقدم التعاقدي',
        'type': 'down_payment',
        'due_date': start_date,
        'amount': down_payment_amount,
        'percentage': down_payment_pct,
    })

    # 2. Regular installments
    current_due = start_date
    for i in range(1, num_installments + 1):
        current_due = current_due + relativedelta(months=+interval_months)
        schedule.append({
            'number': i,
            'label': f'القسط رقم {i}',
            'type': 'installment',
            'due_date': current_due,
            'amount': installment_amount,
            'percentage': round((installment_amount / net_price) * Decimal('100'), 2) if net_price > 0 else Decimal('0'),
        })

    # 3. Delivery payment (if any)
    if delivery_payment_amount > 0:
        delivery_date = getattr(unit, 'delivery_date', None) or (start_date + relativedelta(years=+min(3, years)))
        schedule.append({
            'number': num_installments + 1,
            'label': 'دفعة الاستلام',
            'type': 'delivery_payment',
            'due_date': delivery_date,
            'amount': delivery_payment_amount,
            'amount_fmt': f"{int(delivery_payment_amount):,}",
            'percentage': delivery_payment_pct,
        })

    interval_labels = {
        1: 'شهرياً (Monthly)',
        3: 'ربع سنوي (Quarterly)',
        6: 'نصف سنوي (Semi-Annual)',
        12: 'سنوي (Annual)',
    }

    ref_date = timezone.now().strftime('%Y%m')
    quotation_ref = f"QT-{ref_date}-{unit.pk:04d}"

    # Down payment item fmt
    schedule[0]['amount_fmt'] = f"{int(down_payment_amount):,}"

    # Company Branding from SystemSettings
    company_name = "عقاري للتطوير والاستثمار العقاري"
    company_logo_url = None
    company_logo_path = None
    company_phone = ''
    company_email = ''
    company_address = ''
    try:
        from apps.settings_app.models import SystemSettings
        sys_settings = SystemSettings.get_settings()
        if sys_settings.company_name:
            company_name = sys_settings.company_name
        company_phone = sys_settings.company_phone or ''
        company_email = sys_settings.company_email or ''
        company_address = sys_settings.company_address or ''
        if sys_settings.company_logo:
            try:
                logo_p = sys_settings.company_logo.path
                if os.path.exists(logo_p):
                    company_logo_path = logo_p
                    import base64
                    with open(logo_p, 'rb') as img_f:
                        b64_str = base64.b64encode(img_f.read()).decode('utf-8')
                        ext = os.path.splitext(logo_p)[1].lower().replace('.', '')
                        mime = 'image/png' if ext == 'png' else ('image/svg+xml' if ext == 'svg' else 'image/jpeg')
                        company_logo_url = f"data:{mime};base64,{b64_str}"
            except Exception:
                try:
                    company_logo_url = sys_settings.company_logo.url
                except Exception:
                    pass
    except Exception:
        pass

    return {
        'quotation_ref': quotation_ref,
        'company_name': company_name,
        'company_logo_url': company_logo_url,
        'company_logo_path': company_logo_path,
        'company_phone': company_phone,
        'company_email': company_email,
        'company_address': company_address,
        'issue_date': start_date,
        'validity_days': 7,
        'valid_until': start_date + datetime.timedelta(days=7),
        'unit': unit,
        'lead': lead,
        'base_price': base_price,
        'base_price_fmt': f"{int(base_price):,}",
        'discount_pct': discount_pct,
        'discount_amount': discount_amount,
        'discount_amount_fmt': f"{int(discount_amount):,}",
        'net_price': net_price,
        'net_price_fmt': f"{int(net_price):,}",
        'down_payment_pct': down_payment_pct,
        'down_payment_amount': down_payment_amount,
        'down_payment_amount_fmt': f"{int(down_payment_amount):,}",
        'delivery_payment_pct': delivery_payment_pct,
        'delivery_payment_amount': delivery_payment_amount,
        'delivery_payment_amount_fmt': f"{int(delivery_payment_amount):,}",
        'maintenance_pct': maintenance_pct,
        'maintenance_amount': maintenance_amount,
        'maintenance_amount_fmt': f"{int(maintenance_amount):,}",
        'years': years,
        'interval_months': interval_months,
        'interval_label': interval_labels.get(interval_months, f'كل {interval_months} أشهر'),
        'num_installments': num_installments,
        'installment_amount': installment_amount,
        'installment_amount_fmt': f"{int(installment_amount):,}",
        'total_plan_amount': net_price,
        'total_plan_amount_fmt': f"{int(net_price):,}",
        'schedule': schedule,
        'notes': notes,
    }


def generate_quotation_token(unit_id, lead_id=None, params=None):
    """Generates signed secure URL-safe token for public sharing."""
    from django.core import signing
    payload = {
        'u': unit_id,
        'l': lead_id,
        'p': params or {},
        't': int(timezone.now().timestamp()),
    }
    return signing.dumps(payload)


def decode_quotation_token(token):
    """Decodes signed secure token."""
    from django.core import signing
    import json
    try:
        return signing.loads(token)
    except Exception:
        # Fallback for legacy signer format if any
        try:
            raw = signer.unsign(token)
            return json.loads(raw)
        except Exception:
            return None


def _ensure_pdf_fonts():
    """Registers TrueType Cairo font for luxury Arabic typography in ReportLab."""
    import os
    from django.conf import settings
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    registered = pdfmetrics.getRegisteredFontNames()
    if 'Cairo' not in registered:
        cairo_reg = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'cairo', 'Cairo-Regular.ttf')
        cairo_bold = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'cairo', 'Cairo-Bold.ttf')
        if os.path.exists(cairo_reg):
            try:
                pdfmetrics.registerFont(TTFont('Cairo', cairo_reg))
                if os.path.exists(cairo_bold):
                    pdfmetrics.registerFont(TTFont('CairoBold', cairo_bold))
                else:
                    pdfmetrics.registerFont(TTFont('CairoBold', cairo_reg))
            except Exception:
                pass
        
        # Fallback if Cairo not found
        if 'Cairo' not in pdfmetrics.getRegisteredFontNames():
            for font_path, bold_path in [
                ('C:/Windows/Fonts/arial.ttf', 'C:/Windows/Fonts/arialbd.ttf'),
                ('C:/Windows/Fonts/tahoma.ttf', 'C:/Windows/Fonts/tahomabd.ttf')
            ]:
                if os.path.exists(font_path):
                    try:
                        pdfmetrics.registerFont(TTFont('Cairo', font_path))
                        if os.path.exists(bold_path):
                            pdfmetrics.registerFont(TTFont('CairoBold', bold_path))
                        else:
                            pdfmetrics.registerFont(TTFont('CairoBold', font_path))
                        break
                    except Exception:
                        pass


def _ar(text):
    """Helper to reshape Arabic strings with bidirectional algorithm."""
    if not text:
        return ''
    import arabic_reshaper
    from bidi.algorithm import get_display
    try:
        return get_display(arabic_reshaper.reshape(str(text)))
    except Exception:
        return str(text)


def generate_native_quotation_pdf(quotation, lead=None, agent=None):
    """Generates an ultra-luxurious, branded executive PDF quotation using Cairo font."""
    import io
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    )
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib import colors

    _ensure_pdf_fonts()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=25,
        leftMargin=25,
        topMargin=25,
        bottomMargin=25,
    )

    # ─── Luxury Typography Styles (Cairo Font) ───
    font_main = 'Cairo'
    font_bold = 'CairoBold'

    brand_title_style = ParagraphStyle(
        'BrandTitle',
        fontName=font_bold,
        fontSize=16,
        leading=22,
        textColor=colors.HexColor('#FFFFFF'),
        alignment=2,  # RTL
    )
    brand_sub_style = ParagraphStyle(
        'BrandSub',
        fontName=font_main,
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor('#CBD5E1'),
        alignment=2,
    )
    badge_ref_style = ParagraphStyle(
        'BadgeRef',
        fontName=font_bold,
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor('#F59E0B'),
        alignment=0,  # LTR
    )
    badge_date_style = ParagraphStyle(
        'BadgeDate',
        fontName=font_main,
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#E2E8F0'),
        alignment=0,
    )
    section_head_style = ParagraphStyle(
        'SectionHead',
        fontName=font_bold,
        fontSize=11,
        leading=16,
        textColor=colors.HexColor('#0F172A'),
        alignment=2,
    )
    cell_bold_r = ParagraphStyle(
        'CellBoldR',
        fontName=font_bold,
        fontSize=8.5,
        leading=13,
        textColor=colors.HexColor('#0F172A'),
        alignment=2,
    )
    cell_reg_r = ParagraphStyle(
        'CellRegR',
        fontName=font_main,
        fontSize=8.5,
        leading=13,
        textColor=colors.HexColor('#334155'),
        alignment=2,
    )
    cell_bold_c = ParagraphStyle(
        'CellBoldC',
        fontName=font_bold,
        fontSize=8.5,
        leading=13,
        textColor=colors.HexColor('#0F172A'),
        alignment=1,
    )
    cell_reg_c = ParagraphStyle(
        'CellRegC',
        fontName=font_main,
        fontSize=8.5,
        leading=13,
        textColor=colors.HexColor('#475569'),
        alignment=1,
    )
    table_hdr_c = ParagraphStyle(
        'TableHdrC',
        fontName=font_bold,
        fontSize=8.5,
        leading=13,
        textColor=colors.HexColor('#FFFFFF'),
        alignment=1,
    )
    table_hdr_r = ParagraphStyle(
        'TableHdrR',
        fontName=font_bold,
        fontSize=8.5,
        leading=13,
        textColor=colors.HexColor('#FFFFFF'),
        alignment=2,
    )

    elements = []

    # ─── 1. Luxury Hero Header (Navy & Royal Gold Accent) ───
    left_meta = [
        Paragraph(f"<b>REF: {quotation['quotation_ref']}</b>", badge_ref_style),
        Paragraph(f"{_ar('تاريخ الإصدار:')} {quotation['issue_date'].strftime('%Y/%m/%d')}", badge_date_style),
        Paragraph(f"{_ar('صالح لمدة 7 أيام عمل')}", ParagraphStyle('ValidP', fontName=font_main, fontSize=7.5, leading=10, textColor=colors.HexColor('#FBBF24'), alignment=0)),
    ]
    
    comp_name = quotation.get('company_name', 'عقاري للتطوير والاستثمار العقاري')
    right_brand = [
        Paragraph(_ar(comp_name), brand_title_style),
        Paragraph(_ar('عرض سعر رسمي وخطة سداد استثمارية • OFFICIAL QUOTATION'), brand_sub_style),
    ]

    header_table = Table([[left_meta, right_brand]], colWidths=[165, 380])
    header_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#0F172A')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 14),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 14),
        ('LEFTPADDING', (0, 0), (-1, -1), 16),
        ('RIGHTPADDING', (0, 0), (-1, -1), 16),
        ('LINEBELOW', (0, 0), (-1, -1), 3.5, colors.HexColor('#D97706')),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 12))

    # ─── 2. Client & Advisor Intelligence Card ───
    client_name = lead.full_name if lead else 'السيد / العميل المحترم'
    client_phone = lead.phone if lead else '—'
    agent_name = (agent.get_full_name() or agent.username) if agent else 'قسم المبيعات والاستشارات'

    ca_data = [
        [
            Paragraph(f"<b>{_ar('المستشار العقاري:')}</b>", cell_bold_r),
            Paragraph(_ar(agent_name), cell_reg_r),
            Paragraph(f"<b>{_ar('العميل المستهدف:')}</b>", cell_bold_r),
            Paragraph(_ar(client_name), cell_bold_r),
        ],
        [
            Paragraph(f"<b>{_ar('جهة الاعتماد:')}</b>", cell_bold_r),
            Paragraph(_ar('إدارة المبيعات المركزية'), cell_reg_r),
            Paragraph(f"<b>{_ar('رقم الهاتف:')}</b>", cell_bold_r),
            Paragraph(str(client_phone), cell_reg_r),
        ]
    ]
    ca_table = Table(ca_data, colWidths=[120, 152, 120, 153])
    ca_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#E2E8F0')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    elements.append(ca_table)
    elements.append(Spacer(1, 12))

    # ─── 3. Unit Specs Highlight Grid ───
    unit = quotation['unit']
    elements.append(Paragraph(_ar('بيانات ومواصفات الوحدة العقارية'), section_head_style))
    elements.append(Spacer(1, 4))

    unit_data = [
        [
            Paragraph(f"<b>{_ar('المشروع:')}</b>", cell_bold_r),
            Paragraph(_ar(unit.project.name), cell_reg_r),
            Paragraph(f"<b>{_ar('رقم الوحدة:')}</b>", cell_bold_r),
            Paragraph(_ar(f"{unit.unit_number} ({unit.unit_type.name_ar})"), cell_bold_r),
        ],
        [
            Paragraph(f"<b>{_ar('المساحة:')}</b>", cell_bold_r),
            Paragraph(_ar(f"{int(unit.area)} متر مربع"), cell_bold_r),
            Paragraph(f"<b>{_ar('الدور / الغرف:')}</b>", cell_bold_r),
            Paragraph(_ar(f"الدور {unit.floor} • {unit.bedrooms} غرف • {unit.bathrooms} حمام"), cell_reg_r),
        ]
    ]
    u_table = Table(unit_data, colWidths=[110, 167, 110, 168])
    u_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#FFFFFF')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#F1F5F9')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    elements.append(u_table)
    elements.append(Spacer(1, 10))

    # ─── 4. Financial Breakdown Cards (Executive Gold Highlights) ───
    elements.append(Paragraph(_ar('الملخص المالي وخطة السداد'), section_head_style))
    elements.append(Spacer(1, 4))

    base_p_str = _ar(f"{int(quotation['base_price']):,} ج.م")
    net_p_str = _ar(f"{int(quotation['net_price']):,} ج.م")
    dp_str = _ar(f"{int(quotation['down_payment_amount']):,} ج.م ({int(quotation['down_payment_pct'])}%)")
    
    interval_names = {1: 'شهري', 3: 'ربع سنوي', 6: 'نصف سنوي', 12: 'سنوي'}
    interval_clean = interval_names.get(quotation['interval_months'], f"كل {quotation['interval_months']} أشهر")
    inst_str = _ar(f"{int(quotation['installment_amount']):,} ج.م ({interval_clean})")
    maint_str = _ar(f"{int(quotation['maintenance_amount']):,} ج.م ({int(quotation['maintenance_pct'])}%)")
    disc_str = _ar(f"{int(quotation['discount_pct'])}% ({int(quotation['discount_amount']):,} ج.م)")

    fin_data = [
        [
            Paragraph(f"<b>{_ar('السعر الإجمالي الأساسي:')}</b>", cell_bold_r),
            Paragraph(base_p_str, cell_reg_r),
            Paragraph(f"<b>{_ar('المقدم التعاقدي:')}</b>", cell_bold_r),
            Paragraph(dp_str, ParagraphStyle('DpVal', fontName=font_bold, fontSize=9, leading=13, textColor=colors.HexColor('#92400E'), alignment=2)),
        ],
        [
            Paragraph(f"<b>{_ar('صافي قيمة التعاقد:')}</b>", cell_bold_r),
            Paragraph(net_p_str, ParagraphStyle('NetP', fontName=font_bold, fontSize=9.5, leading=14, textColor=colors.HexColor('#1D4ED8'), alignment=2)),
            Paragraph(f"<b>{_ar('قيمة القسط الدوري:')}</b>", cell_bold_r),
            Paragraph(inst_str, ParagraphStyle('InstP', fontName=font_bold, fontSize=9.5, leading=14, textColor=colors.HexColor('#15803D'), alignment=2)),
        ],
        [
            Paragraph(f"<b>{_ar('الخصم الممنوح:')}</b>", cell_bold_r),
            Paragraph(disc_str, cell_reg_r),
            Paragraph(f"<b>{_ar('وديعة الصيانة (عند الاستلام):')}</b>", cell_bold_r),
            Paragraph(maint_str, cell_reg_r),
        ]
    ]
    fin_table = Table(fin_data, colWidths=[130, 147, 130, 148])
    fin_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (1, -1), colors.HexColor('#F8FAFC')),
        ('BACKGROUND', (2, 0), (3, 1), colors.HexColor('#FEF3C7')),  # Gold tint on payment highlights
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    elements.append(fin_table)
    elements.append(Spacer(1, 10))

    # ─── 5. Detailed Amortization Table (Sleek Striped) ───
    elements.append(Paragraph(_ar('جدول استحقاقات الأقساط والدفعات'), section_head_style))
    elements.append(Spacer(1, 4))

    sched_header = [
        Paragraph(f"<b>{_ar('النسبة')}</b>", table_hdr_c),
        Paragraph(f"<b>{_ar('قيمة الدفعة (ج.م)')}</b>", table_hdr_c),
        Paragraph(f"<b>{_ar('تاريخ الاستحقاق')}</b>", table_hdr_c),
        Paragraph(f"<b>{_ar('البيان / الدفعة')}</b>", table_hdr_r),
        Paragraph(f"<b>#</b>", table_hdr_c),
    ]
    sched_rows = [sched_header]

    for item in quotation['schedule']:
        amt_formatted = f"{int(item['amount']):,}"
        due_str = item['due_date'].strftime('%Y/%m/%d')
        lbl_str = item['label']
        pct_str = f"{item['percentage']}%"

        row = [
            Paragraph(pct_str, cell_reg_c),
            Paragraph(amt_formatted, cell_bold_c if item['type'] == 'down_payment' else cell_reg_c),
            Paragraph(due_str, cell_reg_c),
            Paragraph(_ar(lbl_str), cell_bold_r if item['type'] == 'down_payment' else cell_reg_r),
            Paragraph(str(item['number']), cell_bold_c if item['type'] == 'down_payment' else cell_reg_c),
        ]
        sched_rows.append(row)

    # Total Summary Row
    sched_rows.append([
        Paragraph("100%", table_hdr_c),
        Paragraph(_ar(f"{int(quotation['net_price']):,} ج.م"), table_hdr_c),
        Paragraph("—", table_hdr_c),
        Paragraph(_ar('إجمالي قيمة السداد المجدول'), table_hdr_r),
        Paragraph("—", table_hdr_c),
    ])

    sched_table = Table(sched_rows, colWidths=[65, 125, 100, 230, 35])
    t_style = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F172A')),  # Navy header
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#CBD5E1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
        ('TOPPADDING', (0, 0), (-1, -1), 3.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#FEF3C7')),  # Highlight Down Payment row
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#0F172A')),  # Navy footer total row
    ]

    # Alternating row colors
    for r in range(2, len(sched_rows) - 1):
        if r % 2 == 0:
            t_style.append(('BACKGROUND', (0, r), (-1, r), colors.HexColor('#F8FAFC')))

    sched_table.setStyle(TableStyle(t_style))
    elements.append(sched_table)

    # ─── 6. Notes / Inclusions ───
    if quotation.get('notes'):
        elements.append(Spacer(1, 8))
        notes_p = Paragraph(f"<b>{_ar('ملاحظات وشروط خاصة:')}</b> {_ar(quotation['notes'])}", cell_reg_r)
        notes_table = Table([[notes_p]], colWidths=[555])
        notes_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#CBD5E1')),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(notes_table)

    # ─── 7. Terms & Reservation Notes ───
    elements.append(Spacer(1, 8))
    terms_text = (
        f"• {_ar('الأسعار المعروضة سارية لمدة 7 أيام عمل من تاريخ إصدار الوثيقة.')}<br/>"
        f"• {_ar('يتم تأكيد وتثبيت الحجز بسداد الدفعة المقدمة وتحرير استمارة الرغبة.')}<br/>"
        f"• {_ar('وديعة الصيانة تسدد قبل موعد استلام الوحدة طبقا لبنود العقد.')}"
    )
    terms_p = Paragraph(terms_text, ParagraphStyle('Terms', fontName=font_main, fontSize=7.5, leading=11, textColor=colors.HexColor('#64748B'), alignment=2))

    footer_table = Table([[terms_p]], colWidths=[555])
    footer_table.setStyle(TableStyle([
        ('LINEABOVE', (0, 0), (-1, 0), 1, colors.HexColor('#E2E8F0')),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(footer_table)

    doc.build(elements)
    return buffer.getvalue()


def generate_exact_html_pdf(quotation, unit, lead=None, agent=None, request=None):
    """
    Renders quotation_sheet.html with identical HTML, CSS, fonts, and colors,
    and converts it to a 1-to-1 exact vector PDF using headless browser with native fallback.
    """
    import os
    import subprocess
    import tempfile
    from django.template.loader import render_to_string

    context = {
        'quotation': quotation,
        'unit': unit,
        'lead': lead,
        'agent': agent,
        'is_public': True,
        'whatsapp_message': '',
        'share_url': '',
    }

    html = render_to_string('payments/quotation_sheet.html', context, request=request)

    # Check for available Chromium / Edge headless browser
    browser_paths = [
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
        '/usr/bin/google-chrome',
        '/usr/bin/chromium',
        '/usr/bin/chromium-browser',
    ]
    browser_exe = next((p for p in browser_paths if os.path.exists(p)), None)

    if browser_exe:
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_html = os.path.join(temp_dir, 'quotation.html')
                out_pdf = os.path.join(temp_dir, 'quotation.pdf')
                user_data = os.path.join(temp_dir, 'user_data')

                with open(temp_html, 'w', encoding='utf-8') as f:
                    f.write(html)

                cmd = [
                    browser_exe,
                    '--headless=new',
                    '--disable-gpu',
                    f'--user-data-dir={user_data}',
                    '--no-pdf-header-footer',
                    f'--print-to-pdf={out_pdf}',
                    temp_html
                ]
                res = subprocess.run(cmd, capture_output=True, timeout=15)
                if res.returncode == 0 and os.path.exists(out_pdf) and os.path.getsize(out_pdf) > 0:
                    with open(out_pdf, 'rb') as f:
                        return f.read()
        except Exception:
            pass

    # Fallback to native ReportLab Cairo vector PDF
    return generate_native_quotation_pdf(quotation, lead=lead, agent=agent)


def render_html_to_pdf(html_string):
    """Fallback HTML to PDF converter."""
    import io
    from xhtml2pdf import pisa

    _ensure_pdf_fonts()
    result = io.BytesIO()
    pisa_status = pisa.CreatePDF(
        src=html_string,
        dest=result,
        encoding='utf-8'
    )
    if pisa_status.err:
        return None
    return result.getvalue()




