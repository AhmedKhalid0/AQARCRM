"""
Comprehensive Test Suite for Official Legal Contract Generator (PAY-01).
Tests Tafqeet engine, ContractEngine, placeholder replacement, views, PDF generation, and APIs.
"""
import pytest
from decimal import Decimal
from django.utils import timezone
from django.urls import reverse
from rest_framework import status
from apps.settings_app.models import SystemSettings
from apps.payments.models import (
    Invoice, Installment, PaymentPlanTemplate,
    ContractTemplate, ContractClause, GeneratedContract
)
from apps.payments.services.tafqeet import tafqeet, ArabicNumberToWords
from apps.payments.services.contract_engine import ContractEngine
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.pipeline.models import Stage
from apps.leads.models import Lead, LeadSource


@pytest.fixture
def legal_setup_data(db, admin_user):
    """Fixture providing complete data structure for contracts testing."""
    settings = SystemSettings.get_settings()
    settings.company_name = "شركة صروح العقارية"
    settings.company_commercial_register = "1010109988"
    settings.company_tax_card = "400-500-600"
    settings.company_representative = "م/ أحمد خالد"
    settings.company_representative_title = "رئيس مجلس الإدارة"
    settings.save()

    stage_new, _ = Stage.objects.get_or_create(name='New', defaults={'name_ar': 'جديد', 'order': 1})
    source_web, _ = LeadSource.objects.get_or_create(name='Website', defaults={'name_ar': 'الموقع'})
    lead = Lead.objects.create(
        full_name="محمود عبد العزيز أحمد",
        phone="01012345678",
        national_id="29201010101234",
        preferred_location="القاهرة الجديدة",
        current_stage=stage_new,
        source=source_web,
        assigned_to=admin_user,
    )

    project = Project.objects.create(
        name="كمبوند الروضة هايتس",
        location="التجمع الخامس، القاهرة الجديدة",
    )
    unit_type, _ = UnitType.objects.get_or_create(name="Apartment", defaults={'name_ar': 'شقة سكنية'})
    unit_status, _ = UnitStatus.objects.get_or_create(name="Available", defaults={'name_ar': 'متاح'})

    unit = Unit.objects.create(
        project=project,
        unit_number="B-204",
        unit_type=unit_type,
        status=unit_status,
        area=Decimal('175.5'),
        floor=2,
        price=Decimal('4200000'),
    )

    plan = PaymentPlanTemplate.objects.create(
        project=project,
        name="5 Years Plan",
        name_ar="خطة 5 سنوات",
        down_payment_type="percentage",
        down_payment_value=Decimal('10'),
        num_installments=20,
        installment_interval_months=3,
    )

    invoice = Invoice.objects.create(
        invoice_number="INV-2026-0001",
        lead=lead,
        unit=unit,
        payment_plan=plan,
        unit_price=Decimal('4200000'),
        total_amount=Decimal('4200000'),
        paid_amount=Decimal('420000'),
        contract_date=timezone.now().date(),
        created_by=admin_user,
    )

    # Down payment installment
    Installment.objects.create(
        invoice=invoice,
        installment_number=0,
        label="دفعة مقدم الحجز والتعاقد",
        amount=Decimal('420000'),
        paid_amount=Decimal('420000'),
        status='paid',
        due_date=timezone.now().date(),
    )

    # Quarterly installments
    for i in range(1, 5):
        Installment.objects.create(
            invoice=invoice,
            installment_number=i,
            label=f"قسط ربع سنوي {i}",
            amount=Decimal('189000'),
            paid_amount=Decimal('0'),
            status='pending',
            due_date=timezone.now().date() + timezone.timedelta(days=90 * i),
        )

    return {
        'lead': lead,
        'project': project,
        'unit': unit,
        'invoice': invoice,
    }


@pytest.mark.django_db
class TestArabicTafqeetEngine:
    """اختبارات محرك تفقيط الأرقام إلى نصوص باللغة العربية"""

    def test_number_to_words_integers(self):
        assert ArabicNumberToWords.number_to_words(0) == "صفر"
        assert ArabicNumberToWords.number_to_words(1) == "واحد"
        assert ArabicNumberToWords.number_to_words(1000) == "ألف"
        assert ArabicNumberToWords.number_to_words(2000) == "ألفان"
        assert "مليون" in ArabicNumberToWords.number_to_words(1000000)
        assert "مليار" in ArabicNumberToWords.number_to_words(1000000000)

    def test_tafqeet_monetary_amounts(self):
        res1 = tafqeet(1500000, 'EGP')
        assert "مليون وخمسمائة ألف جنيه مصري" in res1
        assert res1.startswith("فقط") and res1.endswith("لا غير")

        res2 = tafqeet(4200000, 'EGP')
        assert "أربعة ملايين ومائتان ألف جنيه مصري" in res2

        res3 = tafqeet(2500.50, 'EGP')
        assert "جنيه" in res3 and "قرش" in res3

        res_sar = tafqeet(500000, 'SAR')
        assert "ريال سعودي" in res_sar


@pytest.mark.django_db
class TestContractEngineAndPlaceholders:
    """اختبارات محرك توليد العقود واستبدال المتغيرات الذكية"""

    def test_seed_standard_template(self):
        template = ContractEngine.seed_standard_template()
        assert template is not None
        assert template.is_default is True
        assert template.clauses.count() == 8
        assert template.font_family == 'Cairo'
        assert template.border_style == 'classic_double'

    def test_get_placeholders_dict(self, legal_setup_data):
        invoice = legal_setup_data['invoice']
        placeholders = ContractEngine.get_placeholders_dict(invoice)

        assert placeholders['{company_name}'] == "شركة صروح العقارية"
        assert placeholders['{lead_name}'] == "محمود عبد العزيز أحمد"
        assert placeholders['{lead_national_id}'] == "29201010101234"
        assert placeholders['{unit_number}'] == "B-204"
        assert placeholders['{project_name}'] == "كمبوند الروضة هايتس"
        assert "4,200,000" in placeholders['{total_amount}']
        assert "أربعة ملايين ومائتان ألف" in placeholders['{total_amount_words}']
        assert "<table" in placeholders['{installments_table}']

    def test_render_contract_full(self, legal_setup_data):
        invoice = legal_setup_data['invoice']
        template = ContractEngine.get_or_create_default_template()

        data = ContractEngine.render_contract(invoice, template=template)
        assert data['template'] == template
        assert "محمود عبد العزيز أحمد" in data['preamble']
        assert "شركة صروح العقارية" in data['preamble']
        assert len(data['clauses']) == 8
        assert "4,200,000" in data['clauses'][1]['body']  # Clause 2 (Price)

    def test_render_contract_with_custom_clause_override(self, legal_setup_data):
        invoice = legal_setup_data['invoice']
        template = ContractEngine.get_or_create_default_template()
        first_clause = template.clauses.first()

        custom_override = {
            str(first_clause.id): {
                'body': "بند مخصص استثنائي تم الاتفاق عليه مع العميل {lead_name}.",
                'title': "بند استثنائي",
                'label': "البند المعدل",
            }
        }
        data = ContractEngine.render_contract(invoice, template=template, custom_clauses_override=custom_override)
        rendered_first = data['clauses'][0]
        assert "بند مخصص استثنائي تم الاتفاق عليه مع العميل محمود عبد العزيز أحمد." == rendered_first['body']


@pytest.mark.django_db
class TestContractTemplateViewsAndDashboard:
    """اختبارات شاشات ولوحات تحكم قوالب وتوليد العقود"""

    def test_contract_template_list_view(self, client, admin_user):
        client.force_login(admin_user)
        resp = client.get(reverse('contract_template_list'))
        assert resp.status_code == 200
        assert "قوالب ونماذج العقود الرسمية" in resp.content.decode('utf-8')

    def test_contract_template_create_and_edit_view(self, client, admin_user, legal_setup_data):
        client.force_login(admin_user)
        # Create
        post_data = {
            'name': 'عقد بيع تجاري خاص',
            'template_type': 'sales_commercial',
            'title': 'عقد بيع وحدة تجارية وإدارية',
            'preamble': 'مقدمة العقد للطرف الأول {company_name} والطرف الثاني {lead_name}',
            'closing_statement': 'خاتمة العقد الرسمية',
            'signature_section_type': 'standard_two_party',
            'page_size': 'A4',
            'page_orientation': 'portrait',
            'font_family': 'Cairo',
            'font_size': '13px',
            'primary_color': '#1e3a8a',
            'secondary_color': '#2563eb',
            'border_style': 'classic_double',
            'margin_top_mm': 15,
            'margin_bottom_mm': 15,
            'margin_left_mm': 15,
            'margin_right_mm': 15,
            'show_header': True,
            'show_footer': True,
            'show_page_number': True,
            'watermark_text': 'نسخة معتمدة',
            'watermark_opacity': 15,
            # Formset management
            'clauses-TOTAL_FORMS': '1',
            'clauses-INITIAL_FORMS': '0',
            'clauses-MIN_NUM_FORMS': '0',
            'clauses-MAX_NUM_FORMS': '1000',
            'clauses-0-clause_number_label': 'البند الأول',
            'clauses-0-title': 'موضوع البيع التجاري',
            'clauses-0-body': 'تم بيع الوحدة التجارية رقم {unit_number}',
            'clauses-0-order': '1',
            'clauses-0-is_mandatory': True,
        }
        create_resp = client.post(reverse('contract_template_create'), post_data)
        assert create_resp.status_code == 302
        created_tpl = ContractTemplate.objects.filter(name='عقد بيع تجاري خاص').first()
        assert created_tpl is not None
        assert created_tpl.clauses.count() == 1

        # Edit
        post_data['name'] = 'عقد بيع تجاري معدل'
        post_data['clauses-INITIAL_FORMS'] = '1'
        post_data['clauses-0-id'] = created_tpl.clauses.first().id
        edit_resp = client.post(reverse('contract_template_edit', args=[created_tpl.pk]), post_data)
        assert edit_resp.status_code == 302
        created_tpl.refresh_from_db()
        assert created_tpl.name == 'عقد بيع تجاري معدل'

    def test_contract_template_duplicate_and_set_default(self, client, admin_user):
        client.force_login(admin_user)
        tpl = ContractEngine.seed_standard_template()

        # Duplicate
        dup_resp = client.post(reverse('contract_template_duplicate', args=[tpl.pk]))
        assert dup_resp.status_code == 302
        dup_tpl = ContractTemplate.objects.filter(name__startswith="نسخة من").first()
        assert dup_tpl is not None
        assert dup_tpl.clauses.count() == 8

        # Set default
        set_def_resp = client.post(reverse('contract_template_set_default', args=[dup_tpl.pk]))
        assert set_def_resp.status_code == 302
        dup_tpl.refresh_from_db()
        tpl.refresh_from_db()
        assert dup_tpl.is_default is True
        assert tpl.is_default is False

    def test_contract_template_preview_view(self, client, admin_user):
        client.force_login(admin_user)
        tpl = ContractEngine.seed_standard_template()
        resp = client.get(reverse('contract_template_preview', args=[tpl.pk]))
        assert resp.status_code == 200
        assert "عقد بيع وحدة عقارية ابتدائي بالتقسيط" in resp.content.decode('utf-8')

    def test_contract_generator_for_invoice(self, client, admin_user, legal_setup_data):
        client.force_login(admin_user)
        invoice = legal_setup_data['invoice']

        resp = client.get(reverse('contract_generate', args=[invoice.pk]))
        assert resp.status_code == 200
        content = resp.content.decode('utf-8')
        assert invoice.invoice_number in content
        assert "مولد ومعاين عقد البيع الرسمي" in content

        # Save snapshot
        post_data = {
            'action': 'save_snapshot',
        }
        save_resp = client.post(reverse('contract_generate', args=[invoice.pk]), post_data)
        assert save_resp.status_code == 302
        assert GeneratedContract.objects.filter(invoice=invoice).exists()

    def test_public_legal_contract_view(self, client, legal_setup_data):
        invoice = legal_setup_data['invoice']
        from apps.payments.views import signer
        token = signer.sign(str(invoice.pk))

        url = reverse('contract_public_legal', args=[token])
        resp = client.get(url)
        assert resp.status_code == 200
        content = resp.content.decode('utf-8')
        assert "محمود عبد العزيز أحمد" in content
        assert "B-204" in content
        assert "4,200,000" in content

    def test_contract_pdf_download_view(self, client, admin_user, legal_setup_data):
        client.force_login(admin_user)
        invoice = legal_setup_data['invoice']

        url = reverse('contract_pdf_download', args=[invoice.pk])
        resp = client.get(url)
        # Should return PDF or redirect with autoprint
        assert resp.status_code in [200, 302]
        if resp.status_code == 200:
            assert resp['Content-Type'] == 'application/pdf'


    def test_contract_generator_legal_parties_save(self, client, admin_user, legal_setup_data):
        client.force_login(admin_user)
        invoice = legal_setup_data['invoice']

        # Save legal parties via modal form
        post_data = {
            'action': 'save_legal_parties',
            'buyer_legal_name': 'محمود عبد العزيز أحمد الشناوي',
            'buyer_national_id': '29201010101999',
            'buyer_nationality': 'مصري الجنسية',
            'buyer_address': 'فيلا 12، حي البنفسج، التجمع الأول',
            'buyer_phone': '01099998888',
            'seller_legal_name': 'شركة صروح للتطوير والاستثمار العقاري ش.م.م',
            'seller_representative': 'م/ أحمد خالد عبد الرحمن',
            'seller_representative_title': 'رئيس مجلس الإدارة والعضو المنتدب',
        }
        resp = client.post(reverse('contract_generate', args=[invoice.pk]), post_data)
        assert resp.status_code == 302
        invoice.refresh_from_db()
        assert invoice.buyer_legal_name == 'محمود عبد العزيز أحمد الشناوي'
        assert invoice.buyer_national_id == '29201010101999'
        assert invoice.buyer_nationality == 'مصري الجنسية'
        assert invoice.seller_legal_name == 'شركة صروح للتطوير والاستثمار العقاري ش.م.م'

        # Check placeholders dictionary uses these overrides
        tags = ContractEngine.get_placeholders_dict(invoice)
        assert tags['{lead_name}'] == 'محمود عبد العزيز أحمد الشناوي'
        assert tags['{buyer_name}'] == 'محمود عبد العزيز أحمد الشناوي'
        assert tags['{lead_national_id}'] == '29201010101999'
        assert tags['{buyer_national_id}'] == '29201010101999'
        assert tags['{company_name}'] == 'شركة صروح العقارية'
        assert tags['{seller_name}'] == 'شركة صروح للتطوير والاستثمار العقاري ش.م.م'
        assert tags['{company_representative}'] == 'م/ أحمد خالد عبد الرحمن'
        assert tags['{company_representative_title}'] == 'رئيس مجلس الإدارة والعضو المنتدب'
        assert tags['{company_cr}'] == '1010109988'
        assert tags['{company_tax_card}'] == '400-500-600'


@pytest.mark.django_db
class TestContractRESTAPIs:
    """اختبارات REST APIs لقوالب العقود الرسمية"""

    def test_contract_templates_api(self, admin_user):
        from rest_framework.test import APIClient
        api_client = APIClient()
        api_client.force_authenticate(user=admin_user)
        ContractEngine.seed_standard_template()

        resp = api_client.get('/api/v1/contracts/templates/')
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.data['results']) >= 1
        first_tpl = resp.data['results'][0]
        assert 'clauses' in first_tpl
        assert len(first_tpl['clauses']) == 8

