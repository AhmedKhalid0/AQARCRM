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

    def test_api_lead_search_endpoint(self, auth_sales_client, sales_user):
        lead1 = LeadFactory(full_name='خالد المنصوري', phone='01099887766', assigned_to=sales_user)
        lead2 = LeadFactory(full_name='محمود طارق', phone='01122334455', assigned_to=sales_user)
        
        # Search by partial name
        url = reverse('api_lead_search')
        resp = auth_sales_client.get(f"{url}?q=خالد")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data['results']) == 1
        assert data['results'][0]['id'] == lead1.pk
        assert data['results'][0]['full_name'] == 'خالد المنصوري'

        # Search by partial phone
        resp_phone = auth_sales_client.get(f"{url}?q=01122")
        assert resp_phone.status_code == 200
        data_phone = resp_phone.json()
        assert len(data_phone['results']) == 1
        assert data_phone['results'][0]['id'] == lead2.pk

