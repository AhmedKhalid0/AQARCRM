"""
Tests for Units Import and Export functionality.
"""
import io
import pytest
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
import openpyxl
from apps.projects.models import Project, Unit, UnitType, UnitStatus


@pytest.mark.django_db
class TestUnitsImportExport:
    
    def test_download_template_view(self, auth_client, admin_user):
        """Test downloading unit import excel template."""
        url = reverse('unit_download_import_template')
        response = auth_client.get(url)
        assert response.status_code == 200
        assert response['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        assert 'attachment; filename="units_import_template.xlsx"' in response['Content-Disposition']

        wb = openpyxl.load_workbook(io.BytesIO(response.content))
        assert "قالب استيراد الوحدات" in wb.sheetnames
        ws = wb.active
        assert ws.cell(row=1, column=1).value == 'المشروع *'
        assert ws.cell(row=1, column=2).value == 'رقم الوحدة *'

    def test_unit_import_valid_file(self, auth_client, admin_user):
        """Test importing units from generated excel file."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['المشروع', 'رقم الوحدة', 'العمارة', 'نوع الوحدة', 'الحالة', 'المساحة', 'السعر', 'غرف النوم', 'الحمامات', 'الطابق', 'الإطلالة', 'الوصف', 'نوع البيع', 'المدفوع للمطور', 'الأوفر المطلوب'])
        ws.append(['مشروع النخيل التجريبي', 'B-101', 'عمارة 1', 'شقة', 'متاح', 150, 4500000, 3, 2, 'الأول', 'حديقة', 'وحدة مميزة', 'مطور', '', ''])
        ws.append(['مشروع النخيل التجريبي', 'B-102', 'عمارة 1', 'دوبلكس', 'متاح', 220, 7200000, 4, 3, 'أرضي', 'شارع', 'ريسيل راقي', 'ريسيل', 3000000, 500000])

        out = io.BytesIO()
        wb.save(out)
        out.seek(0)

        uploaded_file = SimpleUploadedFile('test_units.xlsx', out.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

        url = reverse('unit_import')
        response = auth_client.post(url, {'file': uploaded_file, 'update_existing': '1'}, follow=True)
        assert response.status_code == 200

        # Verify units created
        proj = Project.objects.get(name='مشروع النخيل التجريبي')
        assert proj.units.count() == 2

        u1 = proj.units.get(unit_number='B-101')
        assert u1.area == 150
        assert u1.price == 4500000
        assert u1.bedrooms == 3
        assert not u1.is_resale

        u2 = proj.units.get(unit_number='B-102')
        assert u2.area == 220
        assert u2.is_resale
        assert u2.paid_amount_to_developer == 3000000
        assert u2.over_price == 500000

    def test_unit_export_view(self, auth_client, admin_user):
        """Test exporting units to Excel."""
        project = Project.objects.create(name='مشروع التصدير التجريبي')
        utype = UnitType.objects.create(name='Apartment', name_ar='شقة')
        ustatus = UnitStatus.objects.create(name='Available', name_ar='متاح')
        Unit.objects.create(project=project, unit_number='EXP-1', unit_type=utype, status=ustatus, area=120, price=3000000)

        url = reverse('unit_export')
        response = auth_client.get(url)
        assert response.status_code == 200
        assert response['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        assert 'attachment; filename="units_export_' in response['Content-Disposition']

        wb = openpyxl.load_workbook(io.BytesIO(response.content))
        assert "الوحدات العقارية" in wb.sheetnames
        ws = wb.active
        assert ws.cell(row=1, column=1).value == 'المشروع'
        assert ws.cell(row=2, column=2).value == 'EXP-1'
