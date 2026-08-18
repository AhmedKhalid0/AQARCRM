import pytest
from django.urls import reverse
from apps.settings_app.models import SystemSettings
from apps.pipeline.models import Stage
from apps.pipeline.tests.factories import StageFactory
from apps.projects.models import UnitType, UnitStatus, Project
from apps.projects.tests.factories import UnitTypeFactory
from apps.leads.models import LeadSource
from apps.settings_app.tests.factories import LeadSourceFactory
from apps.payments.models import PaymentPlanTemplate
from apps.client_requests.models import RequestStatus


@pytest.mark.django_db
class TestSettingsViews:
    def test_settings_dashboard_access_admin(self, auth_client):
        stage = StageFactory(name='stage_test', name_ar='مرحلة تجريبية')
        unit_type = UnitType.objects.create(name='apartment_test', name_ar='شقة تجريبية')
        unit_status = UnitStatus.objects.create(name='avail_test', name_ar='متاح تجريبي')
        source = LeadSourceFactory(name='source_test', name_ar='مصدر تجريبي')
        req_status = RequestStatus.objects.create(name='req_test', name_ar='طلب تجريبي')
        project = Project.objects.create(name='Project A', location='Cairo')
        plan = PaymentPlanTemplate.objects.create(
            project=project,
            name='plan_test', name_ar='خطة تجريبية',
            down_payment_type='percentage', down_payment_value=10,
            num_installments=24, installment_interval_months=3
        )

        response = auth_client.get(reverse('settings_dashboard'))
        assert response.status_code == 200
        content = response.content.decode('utf-8')
        
        # Verify Edit buttons and Edit modals are rendered
        assert 'تعديل' in content
        assert f'editModal_settings_stage_edit_{stage.pk}' in content
        assert f'editModal_settings_unittype_edit_{unit_type.pk}' in content
        assert f'editModal_settings_unitstatus_edit_{unit_status.pk}' in content
        assert f'editModal_settings_leadsource_edit_{source.pk}' in content
        assert f'editModal_settings_requeststatus_edit_{req_status.pk}' in content
        assert f'editPaymentPlanModal{plan.pk}' in content

        # Verify Collapsible Hero Card structure
        assert 'companySettingsCollapse' in content
        assert 'settings-hero-header' in content

    def test_settings_dashboard_access_sales_denied(self, auth_sales_client):
        response = auth_sales_client.get(reverse('settings_dashboard'))
        assert response.status_code == 302
        assert response.url == reverse('dashboard')

    def test_save_system_settings_success(self, auth_client):
        response = auth_client.post(reverse('settings_system_save'), {
            'company_name': 'AQAR Luxury Real Estate',
            'company_phone': '01012345678',
            'company_whatsapp': '01012345678',
            'company_email': 'info@aqarluxury.com',
            'company_address': 'التجمع الخامس، القاهرة الجديدة',
            'company_website': 'https://aqarluxury.com',
            'currency_code': 'USD',
            'currency_symbol': '$',
            'default_language': 'ar',
            'items_per_page': 50,
            'broker_commission_policy': 'all_deals',
            'notification_enabled': True,
            'auto_distribute_leads': True,
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')
        
        sys_settings = SystemSettings.get_settings()
        assert sys_settings.company_name == 'AQAR Luxury Real Estate'
        assert sys_settings.company_phone == '01012345678'
        assert sys_settings.currency_code == 'USD'
        assert sys_settings.currency_symbol == '$'
        assert sys_settings.items_per_page == 50
        assert sys_settings.broker_commission_policy == 'all_deals'

    def test_save_system_settings_website_url_clean(self, auth_client):
        response = auth_client.post(reverse('settings_system_save'), {
            'company_name': 'AQAR Group',
            'company_website': 'https://aqargroup.com',
            'currency_code': 'EGP',
            'currency_symbol': 'ج.م',
            'default_language': 'ar',
            'items_per_page': 25,
            'broker_commission_policy': 'first_deal_only',
        })
        assert response.status_code == 302
        sys_settings = SystemSettings.get_settings()
        assert sys_settings.company_website == 'https://aqargroup.com'


    def test_save_system_settings_invalid_email(self, auth_client):
        response = auth_client.post(reverse('settings_system_save'), {
            'company_name': 'AQAR Group',
            'company_email': 'invalid-email-string',
            'currency_code': 'EGP',
            'currency_symbol': 'ج.م',
            'default_language': 'ar',
            'items_per_page': 25,
            'broker_commission_policy': 'first_deal_only',
        }, follow=True)
        assert response.status_code == 200
        messages_list = list(response.context['messages'])
        assert any('بريد الشركة' in str(m) or 'company_email' in str(m) for m in messages_list)

    def test_save_stage_create(self, auth_client):
        response = auth_client.post(reverse('settings_stage_add'), {
            'name': 'New Stage',
            'name_ar': 'مرحلة جديدة',
            'color': '#ffffff',
            'order': 10
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')
        assert Stage.objects.filter(name='New Stage', name_ar='مرحلة جديدة').exists()

    def test_save_stage_edit(self, auth_client):
        stage = Stage.objects.create(name='initial_stage', name_ar='مرحلة أولية', color='#112233', order=1)
        response = auth_client.post(reverse('settings_stage_edit', kwargs={'pk': stage.pk}), {
            'name': 'updated_stage',
            'name_ar': 'مرحلة معدلة',
            'color': '#334455',
            'order': 5,
            'is_active': True,
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')
        stage.refresh_from_db()
        assert stage.name == 'updated_stage'
        assert stage.name_ar == 'مرحلة معدلة'
        assert stage.color == '#334455'
        assert stage.order == 5

    def test_save_unit_type_create(self, auth_client):
        response = auth_client.post(reverse('settings_unittype_add'), {
            'name': 'villa',
            'name_ar': 'فيلا'
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')
        assert UnitType.objects.filter(name='villa', name_ar='فيلا').exists()

    def test_save_unit_type_edit(self, auth_client):
        unit_type = UnitType.objects.create(name='duplex', name_ar='دوبلكس')
        response = auth_client.post(reverse('settings_unittype_edit', kwargs={'pk': unit_type.pk}), {
            'name': 'duplex_updated',
            'name_ar': 'دوبلكس معدل',
            'is_active': True,
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')
        unit_type.refresh_from_db()
        assert unit_type.name == 'duplex_updated'
        assert unit_type.name_ar == 'دوبلكس معدل'

    def test_save_unit_status_create_and_edit(self, auth_client):
        # Create
        response = auth_client.post(reverse('settings_unitstatus_add'), {
            'name': 'under_review',
            'name_ar': 'تحت المراجعة',
            'color': '#ff9900',
            'order': 8,
        })
        assert response.status_code == 302
        status = UnitStatus.objects.get(name='under_review')
        assert status.name_ar == 'تحت المراجعة'

        # Edit
        response = auth_client.post(reverse('settings_unitstatus_edit', kwargs={'pk': status.pk}), {
            'name': 'under_review_edited',
            'name_ar': 'تحت المراجعة النهائية',
            'color': '#ffaa00',
            'order': 9,
            'is_active': True,
        })
        assert response.status_code == 302
        status.refresh_from_db()
        assert status.name == 'under_review_edited'
        assert status.name_ar == 'تحت المراجعة النهائية'
        assert status.order == 9

    def test_save_lead_source_create(self, auth_client):
        response = auth_client.post(reverse('settings_leadsource_add'), {
            'name': 'website',
            'name_ar': 'موقع الكتروني'
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')
        assert LeadSource.objects.filter(name='website').exists()

    def test_save_lead_source_edit(self, auth_client):
        source = LeadSource.objects.create(name='tiktok_ads', name_ar='تيك توك')
        response = auth_client.post(reverse('settings_leadsource_edit', kwargs={'pk': source.pk}), {
            'name': 'tiktok_ads_v2',
            'name_ar': 'إعلانات تيك توك',
            'is_active': True,
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')
        source.refresh_from_db()
        assert source.name == 'tiktok_ads_v2'
        assert source.name_ar == 'إعلانات تيك توك'

    def test_save_request_status_create_and_edit(self, auth_client):
        # Create
        response = auth_client.post(reverse('settings_requeststatus_add'), {
            'name': 'in_negotiation',
            'name_ar': 'قيد التفاوض',
            'color': '#17a2b8',
            'order': 4,
        })
        assert response.status_code == 302
        req_status = RequestStatus.objects.get(name='in_negotiation')
        assert req_status.name_ar == 'قيد التفاوض'

        # Edit
        response = auth_client.post(reverse('settings_requeststatus_edit', kwargs={'pk': req_status.pk}), {
            'name': 'negotiation_completed',
            'name_ar': 'تم التفاوض',
            'color': '#28a745',
            'order': 5,
            'is_active': True,
        })
        assert response.status_code == 302
        req_status.refresh_from_db()
        assert req_status.name == 'negotiation_completed'
        assert req_status.name_ar == 'تم التفاوض'
        assert req_status.color == '#28a745'
        assert req_status.order == 5

    def test_save_payment_plan_edit(self, auth_client):
        project = Project.objects.create(name='Project B', location='Giza')
        plan = PaymentPlanTemplate.objects.create(
            project=project,
            name='plan_initial',
            name_ar='خطة أولية',
            down_payment_type='percentage',
            down_payment_value=15,
            num_installments=36,
            installment_interval_months=3,
        )
        response = auth_client.post(reverse('settings_paymentplan_edit', kwargs={'pk': plan.pk}), {
            'project': project.pk,
            'name': 'plan_edited',
            'name_ar': 'خطة معدلة 48 شهر',
            'down_payment_type': 'percentage',
            'down_payment_value': 20,
            'num_installments': 48,
            'installment_interval_months': 3,
            'interest_type': 'simple',
            'interest_rate': 0,
            'is_active': True,
        })
        assert response.status_code == 302
        plan.refresh_from_db()
        assert plan.name == 'plan_edited'
        assert plan.name_ar == 'خطة معدلة 48 شهر'
        assert plan.down_payment_value == 20
        assert plan.num_installments == 48
