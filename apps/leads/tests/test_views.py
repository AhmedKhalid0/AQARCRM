import pytest
from django.urls import reverse
from apps.leads.tests.factories import LeadFactory
from apps.pipeline.tests.factories import StageFactory

@pytest.mark.django_db
class TestLeadsViews:
    
    def test_lead_list_view(self, auth_sales_client, sales_user):
        LeadFactory(assigned_to=sales_user)
        response = auth_sales_client.get(reverse('lead_list'))
        assert response.status_code == 200

    def test_pipeline_kanban_view(self, auth_sales_client, sales_user):
        LeadFactory(assigned_to=sales_user)
        response = auth_sales_client.get(reverse('pipeline'))
        assert response.status_code == 200

    def test_pipeline_move_lead_htmx(self, auth_sales_client, sales_user):
        lead = LeadFactory(assigned_to=sales_user)
        new_stage = StageFactory(name='won', name_ar='تم البيع')
        
        response = auth_sales_client.post(
            reverse('pipeline_move_lead', kwargs={'pk': lead.pk}),
            {'stage_id': new_stage.pk}
        )
        assert response.status_code == 200
        lead.refresh_from_db()
        assert lead.current_stage == new_stage

    def test_lead_create_view(self, auth_sales_client, sales_user):
        stage = StageFactory(name='new', name_ar='جديد')
        response = auth_sales_client.post(reverse('lead_create'), {
            'full_name': 'New Test Lead',
            'phone': '0501234567',
            'current_stage': stage.pk,
            'assigned_to': sales_user.pk
        })
        assert response.status_code == 302
        assert response.url.startswith(reverse('lead_list').replace('leads/', 'leads/')) # Roughly check it redirects to detail

    def test_lead_detail_view(self, auth_sales_client, sales_user):
        lead = LeadFactory(assigned_to=sales_user)
        response = auth_sales_client.get(reverse('lead_detail', kwargs={'pk': lead.pk}))
        assert response.status_code == 200

    def test_lead_update_view(self, auth_sales_client, sales_user):
        lead = LeadFactory(assigned_to=sales_user)
        response = auth_sales_client.get(reverse('lead_update', kwargs={'pk': lead.pk}))
        assert response.status_code == 200

    def test_lead_export_view(self, auth_sales_client, sales_user):
        LeadFactory(assigned_to=sales_user)
        response = auth_sales_client.get(reverse('lead_export'))
        assert response.status_code == 200
        assert response['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
