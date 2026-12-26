"""
Legal Contract Rendering & Document Engine for AQAR CRM (PAY-01).
Handles placeholder replacement, clause customization, dynamic installment schedules,
Arabic number-to-words (Tafqeet), and PDF generation.
"""
import io
import re
from decimal import Decimal
from django.utils import timezone
from django.utils.html import escape
from django.template.loader import render_to_string
from apps.settings_app.models import SystemSettings
from apps.payments.models import ContractTemplate, ContractClause, GeneratedContract, Invoice
from apps.payments.services.tafqeet import tafqeet


class ContractEngine:
    """محرك توليد وصياغة وتنسيق عقود البيع والمستندات القانونية"""

    PLACEHOLDERS_CATALOG = [
        {
            'category': 'بيانات الطرف الأول (الشركة)',
            'tags': [
                ('{company_name}', 'اسم الشركة / المطور العقاري'),
                ('{company_cr}', 'رقم السجل التجاري'),
                ('{company_tax_card}', 'رقم البطاقة الضريبية'),
                ('{company_address}', 'عنوان المقر الرئيسي للشركة'),
                ('{company_phone}', 'هاتف الشركة الرسمي'),
                ('{company_representative}', 'اسم الممثل القانوني / المفوض بالتوقيع'),
                ('{company_representative_title}', 'صفة الممثل القانوني (رئيس مجلس الإدارة / المدير العام)'),
            ]
        },
        {
            'category': 'بيانات الطرف الثاني (العميل / المشتري)',
            'tags': [
                ('{lead_name}', 'اسم العميل بالكامل'),
                ('{lead_national_id}', 'الرقم القومي / رقم جواز السفر'),
                ('{lead_phone}', 'رقم هاتف العميل'),
                ('{lead_address}', 'محل إقامة العميل / العنوان المختار'),
                ('{lead_nationality}', 'جنسية العميل'),
                ('{lead_email}', 'البريد الإلكتروني للعميل'),
            ]
        },
        {
            'category': 'بيانات الوحدة والمشروع',
            'tags': [
                ('{unit_number}', 'رقم الوحدة العقارية'),
                ('{project_name}', 'اسم المشروع'),
                ('{project_location}', 'موقع وعنوان المشروع بالتفصيل'),
                ('{unit_type}', 'نوع الوحدة (شقة، فيلا، دوبلكس، تجاري)'),
                ('{unit_area}', 'مساحة الوحدة الإجمالية (م²)'),
                ('{floor}', 'الدور / الطابق'),
                ('{building_number}', 'رقم المبنى / العمارة'),
                ('{unit_specs}', 'مواصفات وتشطيب الوحدة'),
                ('{delivery_date}', 'تاريخ التسليم التعاقدي المتوقع'),
            ]
        },
        {
            'category': 'البيانات المالية وجدول السداد',
            'tags': [
                ('{unit_price}', 'سعر الوحدة الإجمالي بالأرقام مع الفواصل'),
                ('{unit_price_words}', 'سعر الوحدة الإجمالي مفقطاً بالحروف العربية'),
                ('{discount_amount}', 'قيمة الخصم إن وجد'),
                ('{total_amount}', 'المبلغ الإجمالي بعد الخصم بالأرقام'),
                ('{total_amount_words}', 'المبلغ الإجمالي بعد الخصم بالحروف العربية'),
                ('{down_payment}', 'دفعة مقدم التعاقد بالأرقام'),
                ('{down_payment_words}', 'دفعة مقدم التعاقد بالحروف العربية'),
                ('{installments_count}', 'عدد الأقساط المتبقية'),
                ('{currency_symbol}', 'رمز العملة (مثال: ج.م / ر.س)'),
                ('{installments_table}', 'جدول الأقساط الكامل منسق وجاهز للطباعة'),
            ]
        },
        {
            'category': 'تواريخ وبيانات التعاقد',
            'tags': [
                ('{contract_number}', 'رقم العقد / الفاتورة الرسمي'),
                ('{contract_date}', 'تاريخ تحرير العقد (ميلادي)'),
                ('{contract_date_day}', 'يوم تحرير العقد (السبت، الأحد، ...)'),
                ('{today_date}', 'تاريخ اليوم الحالي'),
            ]
        }
    ]

    ARABIC_DAYS = {
        0: 'الإثنين',
        1: 'الثلاثاء',
        2: 'الأربعاء',
        3: 'الخميس',
        4: 'الجمعة',
        5: 'السبت',
        6: 'الأحد'
    }

    @classmethod
    def get_placeholders_dict(cls, invoice: Invoice) -> dict:
        """
        Builds a comprehensive dictionary of all dynamic values for placeholder replacement.
        """
        settings = SystemSettings.get_settings()
        lead = invoice.lead
        unit = invoice.unit
        project = unit.project if unit else None

        currency_code = getattr(settings, 'currency_code', 'EGP') or 'EGP'
        currency_sym = getattr(settings, 'currency_symbol', 'ج.م') or 'ج.م'

        # Dates
        contract_date = invoice.contract_date or timezone.now().date()
        day_name = cls.ARABIC_DAYS.get(contract_date.weekday(), '')
        formatted_contract_date = contract_date.strftime('%Y/%m/%d')
        today_formatted = timezone.now().date().strftime('%Y/%m/%d')

        # Unit Delivery Date
        delivery_date_str = 'وفقاً لجدول تنفيذ المشروع'
        if unit and getattr(unit, 'delivery_date', None):
            delivery_date_str = unit.delivery_date.strftime('%Y/%m/%d')
        elif project and getattr(project, 'expected_delivery_date', None):
            delivery_date_str = project.expected_delivery_date.strftime('%Y/%m/%d')

        # Amounts
        unit_price = invoice.unit_price or invoice.total_amount or Decimal('0')
        total_amount = invoice.total_amount or Decimal('0')
        discount_amount = invoice.discount_amount or Decimal('0')

        # Find down payment from installments (number 0 or label contains 'مقدم')
        installments = list(invoice.installments.all().order_by('installment_number', 'due_date'))
        down_payment_inst = next((inst for inst in installments if inst.installment_number == 0 or 'مقدم' in (inst.label or '')), None)
        down_payment_val = down_payment_inst.amount if down_payment_inst else Decimal('0')

        remaining_installments = [inst for inst in installments if inst != down_payment_inst]
        installments_count = len(remaining_installments)

        # Generate Installments HTML Table
        table_html = cls._build_installments_table_html(installments, currency_sym, currency_code)

        # Lead / Buyer Legal Info (prefer Invoice overrides if set, otherwise Lead fallback)
        lead_name = getattr(invoice, 'buyer_legal_name', None) or (lead.full_name if lead else 'العميل الموقر')
        lead_national_id = getattr(invoice, 'buyer_national_id', None) or getattr(lead, 'national_id', '') or 'غير مسجل'
        lead_address = getattr(invoice, 'buyer_address', None) or getattr(lead, 'address', '') or getattr(lead, 'preferred_location', '') or getattr(lead, 'city', '') or 'جمهورية مصر العربية'
        lead_nationality = getattr(invoice, 'buyer_nationality', None) or getattr(lead, 'nationality', '') or 'مصري'
        lead_phone = getattr(invoice, 'buyer_phone', None) or getattr(lead, 'phone', '') or ''
        lead_email = getattr(lead, 'email', '') or 'غير مسجل'

        # Unit specs
        unit_number = unit.unit_number if unit else 'غير محدد'
        project_name = project.name if project else 'مشروع عام'
        project_location = project.location if project else 'غير محدد'
        unit_type = unit.unit_type.name_ar if (unit and unit.unit_type) else 'وحدة سكنية'
        unit_area = f"{unit.area:g}" if (unit and unit.area) else 'غير محددة'
        floor = str(unit.floor) if (unit and unit.floor is not None) else 'غير محدد'
        building_no = getattr(unit, 'building_number', '') or getattr(unit, 'building', '') or 'العمارة الرئيسية'
        unit_specs = getattr(unit, 'finishing_type', '') or 'نصف تشطيب وفقاً للمواصفات الفنية المعتمدة'

        # Company legal info (always from SystemSettings)
        company_name = settings.company_name or 'شركة التطوير والاستثمار العقاري'
        company_cr = getattr(settings, 'company_commercial_register', '') or '123456'
        company_tax_card = getattr(settings, 'company_tax_card', '') or '987-654-321'
        company_addr = settings.company_address or 'المقر الرئيسي للشركة'
        company_phone = settings.company_phone or ''
        company_logo_url = settings.company_logo.url if getattr(settings, 'company_logo', None) and settings.company_logo else ''

        # Seller legal info (Invoice overrides if set, otherwise SystemSettings fallback)
        seller_legal_name = getattr(invoice, 'seller_legal_name', None) or company_name
        company_rep = getattr(invoice, 'seller_representative', None) or getattr(settings, 'company_representative', '') or 'المفوض بالتوقيع'
        company_rep_title = getattr(invoice, 'seller_representative_title', None) or getattr(settings, 'company_representative_title', '') or 'رئيس مجلس الإدارة'

        tags_dict = {
            '{company_name}': company_name,
            '{company_cr}': company_cr,
            '{company_tax_card}': company_tax_card,
            '{company_address}': company_addr,
            '{company_phone}': company_phone,
            '{company_representative}': company_rep,
            '{company_representative_title}': company_rep_title,
            '{company_logo}': company_logo_url,

            '{seller_name}': seller_legal_name,
            '{seller_representative}': company_rep,
            '{seller_representative_title}': company_rep_title,

            '{lead_name}': lead_name,
            '{lead_national_id}': lead_national_id,
            '{lead_phone}': lead_phone,
            '{lead_address}': lead_address,
            '{lead_nationality}': lead_nationality,
            '{lead_email}': lead_email,

            '{buyer_name}': lead_name,
            '{buyer_national_id}': lead_national_id,
            '{buyer_phone}': lead_phone,
            '{buyer_address}': lead_address,
            '{buyer_nationality}': lead_nationality,
            '{lead_email}': lead_email,

            '{unit_number}': unit_number,
            '{project_name}': project_name,
            '{project_location}': project_location,
            '{unit_type}': unit_type,
            '{unit_area}': unit_area,
            '{floor}': floor,
            '{building_number}': building_no,
            '{unit_specs}': unit_specs,
            '{delivery_date}': delivery_date_str,

            '{unit_price}': f"{unit_price:,.0f} {currency_sym}",
            '{unit_price_words}': tafqeet(unit_price, currency_code),
            '{discount_amount}': f"{discount_amount:,.0f} {currency_sym}",
            '{total_amount}': f"{total_amount:,.0f} {currency_sym}",
            '{total_amount_words}': tafqeet(total_amount, currency_code),
            '{down_payment}': f"{down_payment_val:,.0f} {currency_sym}",
            '{down_payment_words}': tafqeet(down_payment_val, currency_code),
            '{installments_count}': str(installments_count),
            '{currency_symbol}': currency_sym,
            '{installments_table}': table_html,

            '{contract_number}': invoice.invoice_number,
            '{contract_date}': formatted_contract_date,
            '{contract_date_day}': day_name,
            '{today_date}': today_formatted,
        }

        # Also add keys without braces for template dot notation
        unwrapped = {}
        for k, v in tags_dict.items():
            if k.startswith('{') and k.endswith('}'):
                unwrapped[k[1:-1]] = v
        tags_dict.update(unwrapped)
        return tags_dict

    @classmethod
    def _build_installments_table_html(cls, installments, currency_sym: str, currency_code: str) -> str:
        """توليد جدول الأقساط كعنصر HTML منسق للطباعة بدقة واحترافية"""
        if not installments:
            return "<p class='text-muted'>لا توجد أقساط مسجلة لهذا العقد.</p>"

        rows = []
        for i, inst in enumerate(installments, 1):
            due = inst.due_date.strftime('%Y/%m/%d') if inst.due_date else 'عند التوقيع'
            amt = f"{inst.amount:,.0f} {currency_sym}"
            amt_words = tafqeet(inst.amount, currency_code, with_prefix=False, with_suffix=False)
            label = inst.label or f"القسط {inst.installment_number or i}"
            bg_color = "#ffffff" if i % 2 != 0 else "#f8fafc"
            rows.append(f"""
                <tr style="background-color:{bg_color}; page-break-inside:avoid; break-inside:avoid;">
                    <td style="text-align:center; width:35px; font-weight:bold; padding:4px 6px; border:1px solid #cbd5e1; font-size:10.5px;">{i}</td>
                    <td style="font-weight:600; padding:4px 6px; border:1px solid #cbd5e1; font-size:11px;">{escape(label)}</td>
                    <td style="text-align:center; width:95px; padding:4px 6px; border:1px solid #cbd5e1; font-size:10.5px; font-family:monospace, sans-serif;">{due}</td>
                    <td style="text-align:center; width:115px; font-weight:bold; color:#1e3a8a; padding:4px 6px; border:1px solid #cbd5e1; font-size:11px;">{amt}</td>
                    <td style="font-size:10px; color:#475569; padding:4px 6px; border:1px solid #cbd5e1;">{escape(amt_words)}</td>
                </tr>
            """)

        table = f"""
        <div class="contract-installments-wrapper" style="margin: 10px 0; page-break-inside:auto; break-inside:auto;">
            <table class="table-contract-installments" style="width:100%; border-collapse:collapse; font-size:11px; border:1px solid #cbd5e1; page-break-inside:auto; break-inside:auto;">
                <thead style="display:table-header-group;">
                    <tr style="background-color:#f1f5f9; border-bottom:2px solid #94a3b8; color:#0f172a; page-break-inside:avoid; break-inside:avoid;">
                        <th style="padding:5px 6px; border:1px solid #cbd5e1; text-align:center; width:35px; font-size:11px;">م</th>
                        <th style="padding:5px 6px; border:1px solid #cbd5e1; text-align:right; font-size:11px;">بيان الدفعة / القسط</th>
                        <th style="padding:5px 6px; border:1px solid #cbd5e1; text-align:center; width:95px; font-size:11px;">تاريخ الاستحقاق</th>
                        <th style="padding:5px 6px; border:1px solid #cbd5e1; text-align:center; width:115px; font-size:11px;">القيمة</th>
                        <th style="padding:5px 6px; border:1px solid #cbd5e1; text-align:right; font-size:11px;">المبلغ بالحروف</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(rows)}
                </tbody>
            </table>
        </div>
        """
        return table

    @classmethod
    def replace_placeholders(cls, text: str, placeholders: dict) -> str:
        """Replaces all placeholder tags in the string safely with HTML escaping."""
        if not text:
            return ""
        # Escape base clause text first, then substitute escaped values (except pre-escaped installments table)
        result = escape(str(text))
        for tag, value in placeholders.items():
            if not tag.startswith('{'):
                continue
            if tag == '{installments_table}':
                result = result.replace(tag, str(value))
            else:
                result = result.replace(tag, escape(str(value)))
        return result

    @classmethod
    def get_or_create_default_template(cls) -> ContractTemplate:
        """Returns the default contract template or seeds the standard template if none exists."""
        template = ContractTemplate.objects.filter(is_default=True, is_active=True).first()
        if not template:
            template = ContractTemplate.objects.filter(is_active=True).first()

        if not template:
            template = cls.seed_standard_template()

        return template

    @classmethod
    def seed_standard_template(cls) -> ContractTemplate:
        """بناء وتوليد القالب القانوني القياسي المعتمد مع البنود الثمانية"""
        template = ContractTemplate.objects.create(
            name='عقد بيع ابتدائي سكني رسمي معتمد',
            template_type='sales_preliminary',
            is_default=True,
            is_active=True,
            title='عقد بيع وحدة عقارية ابتدائي بالتقسيط',
            font_family='Cairo',
            font_size='13px',
            primary_color='#1e3a8a',
            secondary_color='#2563eb',
            border_style='classic_double',
            margin_top_mm=12,
            margin_bottom_mm=12,
            margin_left_mm=12,
            margin_right_mm=12,
            show_header=True,
            header_text_right='شركة التطوير العقاري',
            header_text_left='إدارة العقود والتوثيق',
            show_footer=True,
            footer_text='هذا العقد سند ملكية والتزام تعاقدي ملزم لكافة أطرافه وفقاً لأحكام القانون المدني.',
            show_page_number=True,
            watermark_text='نسخة رسمية معتمدة',
            watermark_opacity=12,
            signature_section_type='standard_two_party',
            closing_statement='حرر هذا العقد من نسختين أصليتين متطابقتين، استلم كل طرف نسخته للعمل بموجبها عند اللزوم، ويعتبر توقيع الطرفين إقراراً نافذاً بالرضا والموافقة التامة على كافة بنود هذا العقد ومرفقاته دون قيد أو شرط.'
        )

        clauses_data = [
            (
                'البند الأول',
                'موضوع التعاقد ووصف المبيع',
                (
                    "باع وأسقط وتنازل الطرف الأول (البائع) بكافة الضمانات الفعلية والقانونية إلى الطرف الثاني (المشتري) القابل لذلك، ما هو:\n"
                    "الوحدة رقم ({unit_number})، الكائنة بالدور ({floor})، عمارة/مبنى ({building_number})، "
                    "ضمن المشروع العقاري ({project_name}) الكائن في ({project_location})، "
                    "بمساحة إجمالية قدرها ({unit_area}) متراً مربعاً تقريباً تحت العجز والزيادة الهندسية المقررة قانوناً بنسبة لا تتجاوز (5%)."
                )
            ),
            (
                'البند الثاني',
                'الثمن الإجمالي وطريقة وسداد الأقساط',
                (
                    "تم هذا البيع وقبل بثمن إجمالي متفق عليه ونهائي قدره ({total_amount}) ({total_amount_words}).\n\n"
                    "يلتزم الطرف الثاني (المشتري) بسداد الثمن المذكور وفقاً لجدول السداد التالي المعتمد:\n"
                    "1. سدد المشتري دفعة مقدم حجز وتعاقد قدرها ({down_payment}) ({down_payment_words}) عند توقيع هذا العقد ويعتبر توقيع الطرف الأول بمثابة مخالصة باستلامها.\n"
                    "2. يلتزم المشتري بسداد باقي الثمن المقسم على عدد ({installments_count}) قسطاً وفقاً للجدول المرفق أدناه:\n\n"
                    "{installments_table}"
                )
            ),
            (
                'البند الثالث',
                'المعاينة والمواصفات الفنية',
                (
                    "يقر الطرف الثاني (المشتري) بأنه عاين موقع المشروع والمخططات والتصميمات الهندسية الخاصة بالوحدة المبيعة المعاينة التامة النافية للجهالة شرعاً وقانوناً، "
                    "وقبل الشراء بحالتها والمواصفات المعتمدة ({unit_specs})، ولا يحق له المطالبة بأي تعديلات في الهيكل الإنشائي أو الواجهات الخارجية بما يخل بالنسق العام للمشروع."
                )
            ),
            (
                'البند الرابع',
                'ميعاد وطريقة الاستلام ووديعة الصيانة',
                (
                    "يلتزم الطرف الأول بتسليم الوحدة المبيعة للطرف الثاني صالحة للاستخدام وفقاً للمواصفات المتفق عليها في موعد أقصاه ({delivery_date})، "
                    "مع منح الطرف الأول فترة سماح هندسية قدرها (6) أشهر لظروف الطوارئ أو القوة القاهرة.\n\n"
                    "كما يلتزم الطرف الثاني بسداد وديعة الصيانة المقررة بنسبة (8%) من قيمة الوحدة قبل استلام الوحدة فعلياً لإدارة وتشغيل المرافق المشتركة والأمن والنظافة."
                )
            ),
            (
                'البند الخامس',
                'الشروط الجزائية والتأخر في السداد',
                (
                    "في حالة تأخر الطرف الثاني عن سداد أي قسط من الأقساط في ميعاد استحقاقه، يلتزم بسداد غرامة تأخير قدرها (1.5%) شهرياً عن كل شهر تأخير.\n"
                    "وإذا استمر التأخير لمدة تزيد عن (60) يوماً بعد إنذاره رسمياً أو عبر الرسائل المسجلة، يحق للطرف الأول اعتبار هذا العقد مفسوخاً من تلقاء نفسه دون الحاجة إلى تنبيه أو حكم قضائي، مع خصم نسبة (10%) من إجمالي ثمن الوحدة كمصروفات إدارية وتعويض اتفاقي نهائي."
                )
            ),
            (
                'البند السادس',
                'حظر التصرف والتنازل للغير',
                (
                    "لا يجوز للطرف الثاني التصرف في الوحدة المبيعة بالبيع أو الإيجار أو الرهن أو التنازل عنها للغير إلا بعد الحصول على موافقة كتابية مسبقة من الطرف الأول، وسداد كافة الأقساط المستحقة ورسوم التنازل الإدارية المعتمدة لدى الشركة."
                )
            ),
            (
                'البند السابع',
                'نقل الملكية والعقد النهائي',
                (
                    "تنتقل ملكية الوحدة المبيعة إلى الطرف الثاني فور سداده لكامل الثمن والملحقات ووديعة الصيانة بنسبة (100%)، ويلتزم الطرف الأول حينئذ بتقديم كافة المستندات والتوقيع على العقد النهائي أمام الجهات المختصة أو الشهر العقاري على نفقة الطرف الثاني."
                )
            ),
            (
                'البند الثامن',
                'الموطن المختار والاختصاص القضائي',
                (
                    "أقر كل من الطرفين باتخاذه موطناً مختاراً له العنوان المبين بصدر هذا العقد، وتعتبر كافة المكاتبات والإخطارات والمراسلات المرسلة على هذا العنوان أو عبر الهاتف/الواتساب المسجل صحيحة ونافذة في حقه قانوناً.\n"
                    "وتختص محاكم الجمهورية الواقع بدائرتها موقع العقار والمشروع بنظر أي نزاع قد ينشأ لا قدر الله بخصوص تفسير أو تنفيذ بنود هذا العقد."
                )
            ),
        ]

        for i, (label, title, body) in enumerate(clauses_data, 1):
            ContractClause.objects.create(
                template=template,
                clause_number_label=label,
                title=title,
                body=body,
                order=i,
                is_mandatory=True
            )

        return template

    @classmethod
    def render_contract(cls, invoice: Invoice, template: ContractTemplate = None, custom_clauses_override: dict = None) -> dict:
        """
        Renders the full contract with all replaced placeholders, styling variables, and layout structures.
        """
        if template is None:
            template = cls.get_or_create_default_template()

        placeholders = cls.get_placeholders_dict(invoice)

        # 1. Preamble
        rendered_preamble = cls.replace_placeholders(template.preamble, placeholders)

        # 2. Clauses
        clauses = list(template.clauses.filter(is_mandatory=True).order_by('order', 'id'))
        rendered_clauses = []

        custom_clauses = custom_clauses_override or {}

        for clause in clauses:
            clause_id_str = str(clause.id)
            if clause_id_str in custom_clauses:
                body_text = custom_clauses[clause_id_str].get('body', clause.body)
                title_text = custom_clauses[clause_id_str].get('title', clause.title)
                label_text = custom_clauses[clause_id_str].get('label', clause.clause_number_label)
            else:
                body_text = clause.body
                title_text = clause.title
                label_text = clause.clause_number_label

            rendered_body = cls.replace_placeholders(body_text, placeholders)
            rendered_title = cls.replace_placeholders(title_text, placeholders)
            rendered_label = cls.replace_placeholders(label_text, placeholders)

            rendered_clauses.append({
                'id': clause.id,
                'label': rendered_label,
                'title': rendered_title,
                'body': rendered_body,
                'raw_body': body_text,
                'order': clause.order,
            })

        # 3. Closing
        rendered_closing = cls.replace_placeholders(template.closing_statement, placeholders)

        # 4. Header & Footer
        rendered_header_right = cls.replace_placeholders(template.header_text_right, placeholders)
        rendered_header_left = cls.replace_placeholders(template.header_text_left, placeholders)
        rendered_footer = cls.replace_placeholders(template.footer_text, placeholders)
        rendered_watermark = cls.replace_placeholders(template.watermark_text, placeholders)
        rendered_title = cls.replace_placeholders(template.title, placeholders)

        return {
            'template': template,
            'invoice': invoice,
            'placeholders': placeholders,
            'title': rendered_title,
            'preamble': rendered_preamble,
            'clauses': rendered_clauses,
            'closing': rendered_closing,
            'header_right': rendered_header_right,
            'header_left': rendered_header_left,
            'footer': rendered_footer,
            'watermark': rendered_watermark,
            'today': timezone.now().date(),
        }

    @classmethod
    def generate_pdf(cls, context_data: dict, request=None) -> bytes:
        """
        Generates a high-quality PDF binary stream for the contract using xhtml2pdf or reportlab.
        """
        from xhtml2pdf import pisa
        html_string = render_to_string('payments/contracts/contract_pdf_print.html', context_data, request=request)
        result = io.BytesIO()
        pdf = pisa.pisaDocument(
            io.BytesIO(html_string.encode("UTF-8")),
            result,
            encoding='UTF-8'
        )
        if not pdf.err:
            return result.getvalue()
        return None
