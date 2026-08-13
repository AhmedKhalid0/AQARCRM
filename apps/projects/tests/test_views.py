import pytest
from django.urls import reverse
from apps.projects.tests.factories import ProjectFactory

@pytest.mark.django_db
class TestProjectsViews:
    def test_project_list_access(self, auth_sales_client):
        response = auth_sales_client.get(reverse('project_list'))
        assert response.status_code == 200

    def test_project_create_access_sales(self, auth_sales_client):
        # Sales role shouldn't be able to access create view if restricted
        response = auth_sales_client.get(reverse('project_create'))
        # Usually returns 403 based on our mixin logic, or redirects
        assert response.status_code in [403, 302]

    def test_project_create_access_admin(self, auth_client):
        response = auth_client.get(reverse('project_create'))
        assert response.status_code == 200

    def test_project_detail_view(self, auth_sales_client):
        project = ProjectFactory()
        response = auth_sales_client.get(reverse('project_detail', kwargs={'pk': project.pk}))
        assert response.status_code == 200
        assert project.name in response.content.decode()

    def test_project_update_access_admin(self, auth_client):
        project = ProjectFactory()
        response = auth_client.get(reverse('project_update', kwargs={'pk': project.pk}))
        assert response.status_code == 200

    def test_unit_create_access_admin(self, auth_client):
        project = ProjectFactory()
        response = auth_client.get(reverse('unit_create', kwargs={'project_pk': project.pk}))
        assert response.status_code == 200

    def test_unit_update_access_sales_denied(self, auth_sales_client):
        from apps.projects.tests.factories import UnitFactory
        unit = UnitFactory()
        response = auth_sales_client.get(reverse('unit_update', kwargs={'pk': unit.pk}))
        assert response.status_code == 302
        assert response.url == reverse('project_list')
