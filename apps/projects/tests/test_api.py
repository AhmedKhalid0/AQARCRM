import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from apps.projects.tests.factories import ProjectFactory

@pytest.mark.django_db
class TestProjectsAPI:
    def test_project_list_api(self, admin_user):
        client = APIClient()
        client.force_authenticate(user=admin_user)
        
        ProjectFactory.create_batch(3)
        
        response = client.get(reverse('api-project-list'))
        assert response.status_code == 200
        assert len(response.data.get('results', response.data)) == 3
