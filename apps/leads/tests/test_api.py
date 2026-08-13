import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from apps.leads.tests.factories import LeadFactory

@pytest.mark.django_db
class TestLeadsAPI:
    def test_lead_list_api(self, auth_sales_client, sales_user):
        client = APIClient()
        client.force_authenticate(user=sales_user)
        
        LeadFactory.create_batch(2, assigned_to=sales_user)
        
        response = client.get(reverse('api-leads-list'))
        assert response.status_code == 200
        assert len(response.data['results']) == 2
