import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from apps.activities.tests.factories import ActivityFactory

@pytest.mark.django_db
class TestActivitiesAPI:
    def test_activity_list_api(self, auth_sales_client, sales_user):
        client = APIClient()
        client.force_authenticate(user=sales_user)
        
        ActivityFactory.create_batch(2, assigned_to=sales_user)
        
        response = client.get(reverse('api-activities-list'))
        assert response.status_code == 200
        assert len(response.data['results']) == 2
