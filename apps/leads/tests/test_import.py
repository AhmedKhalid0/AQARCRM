import io
import pytest
import openpyxl
from decimal import Decimal
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from apps.accounts.models import Role, UserProfile
from django.contrib.auth.models import User
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.projects.models import Project, UnitType
from apps.settings_app.models import SystemSettings


@pytest.fixture
def sales_agent(db):
    role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})
    user, _ = User.objects.get_or_create(username='agent_import', defaults={'first_name': 'عمر البائع', 'is_active': True})
    UserProfile.objects.update_or_create(user=user, defaults={'role': role})
    return user


@pytest.mark.django_db
class TestLeadImport:
    """Comprehensive tests for Excel & CSV lead importing and template generation."""

    def test_download_import_template(self, auth_client):
        url = reverse('download_import_template')
        response = auth_client.get(url)
        assert response.status_code == 200
        assert response['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        assert 'leads_import_template.xlsx' in response['Content-Disposition']

        # Verify Excel content is valid
        wb = openpyxl.load_workbook(io.BytesIO(response.content))
        ws = wb.active
        assert ws.title == "نموذج استيراد العملاء"
        assert ws.cell(row=1, column=1).value == "الاسم الكامل *"
        assert ws.cell(row=1, column=2).value == "رقم الهاتف *"

    def test_excel_import_workflow(self, auth_client, admin_user, sales_agent):
        from apps.projects.models import UnitStatus, Unit
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1, is_active=True)
        source = LeadSource.objects.create(name='Facebook', name_ar='فيسبوك')
        project = Project.objects.create(name='مشروع الياسمين')
        ut = UnitType.objects.create(name='Apartment', name_ar='شقة')
        us = UnitStatus.objects.create(name='Available', name_ar='متاح')
        Unit.objects.create(project=project, unit_type=ut, status=us, unit_number='U-101', price=Decimal('3000000'), area=150)

        settings = SystemSettings.get_settings()
        settings.auto_distribute_leads = True
        settings.auto_distribute_on_import = True
        settings.distribution_strategy = 'workload'
        settings.save()

        # Create Excel file in memory
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['الاسم', 'الهاتف', 'هاتف بديل', 'المصدر', 'المشروع', 'نوع الوحدة', 'الميزانية من', 'الميزانية إلى', 'ملاحظات'])
        ws.append(['طارق سامي', '01012345678', '01122334455', 'فيسبوك', 'مشروع الياسمين', 'شقة', 2500000, 4000000, 'عميل مهتم جداً'])
        ws.append(['هبة حسن', '01299887766', '', 'فيسبوك', '', '', 1000000, 2000000, 'استفسار'])

        file_data = io.BytesIO()
        wb.save(file_data)
        file_data.seek(0)

        uploaded_file = SimpleUploadedFile(
            'leads.xlsx',
            file_data.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

        url = reverse('import_leads')
        response = auth_client.post(url, {'file': uploaded_file})
        assert response.status_code == 302

        # Verify created leads
        leads = Lead.objects.all()
        assert leads.count() == 2

        tarek = Lead.objects.get(phone='01012345678')
        assert tarek.full_name == 'طارق سامي'
        assert tarek.phone_alt == '01122334455'
        assert tarek.source == source
        assert tarek.preferred_project == project
        assert tarek.preferred_unit_type == ut
        assert tarek.budget_min == Decimal('2500000')
        assert tarek.budget_max == Decimal('4000000')
        assert tarek.assigned_to == sales_agent  # Auto-distributed
        assert tarek.score > 0  # Auto-scored
        assert tarek.score_tier in ('ready', 'interested')

    def test_duplicate_phone_skipping(self, auth_client, admin_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1, is_active=True)
        # Pre-existing lead with phone 01099999999
        Lead.objects.create(full_name='العميل الأصلي', phone='01099999999', current_stage=stage, created_by=admin_user)

        # Upload Excel containing the same phone
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['الاسم', 'الهاتف'])
        ws.append(['عميل مكرر', '01099999999'])  # Duplicate
        ws.append(['عميل جديد', '01088888888'])  # Fresh

        file_data = io.BytesIO()
        wb.save(file_data)
        file_data.seek(0)

        uploaded_file = SimpleUploadedFile(
            'leads.xlsx',
            file_data.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

        response = auth_client.post(reverse('import_leads'), {'file': uploaded_file})
        assert response.status_code == 302
        assert Lead.objects.count() == 2  # 1 original + 1 fresh (duplicate skipped)

    def test_csv_import_workflow(self, auth_client, admin_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1, is_active=True)
        csv_content = "الاسم,الهاتف,ملاحظات\nكريم عادل,01055554444,مهتم بالدوبلكس"
        uploaded_file = SimpleUploadedFile('leads.csv', csv_content.encode('utf-8-sig'), content_type='text/csv')

        response = auth_client.post(reverse('import_leads'), {'file': uploaded_file})
        assert response.status_code == 302

        lead = Lead.objects.get(phone='01055554444')
        assert lead.full_name == 'كريم عادل'
        assert lead.notes == 'مهتم بالدوبلكس'

    def test_agent_permission_barrier(self, client, sales_agent):
        client.force_login(sales_agent)
        url = reverse('import_leads')
        response = client.get(url)
        assert response.status_code == 302  # Redirected with error
