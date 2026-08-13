import pytest
from django.urls import reverse
from apps.activities.tests.factories import ActivityFactory
from apps.leads.tests.factories import LeadFactory

@pytest.mark.django_db
class TestActivitiesViews:
    
    def test_activity_create_htmx(self, auth_sales_client, sales_user):
        lead = LeadFactory(assigned_to=sales_user)
        
        response = auth_sales_client.post(
            f"{reverse('activity_create')}?lead={lead.pk}",
            {
                'title': 'New Test Call',
                'description': 'Details',
                # Assuming form is handled appropriately
            }
        )
        
        # It's an HTMX response normally, returning a fragment or error
        assert response.status_code == 200

    def test_activity_list_view(self, auth_client):
        response = auth_client.get(reverse('activity_list'))
        assert response.status_code == 200

    def test_activity_update_view(self, auth_sales_client, sales_user):
        lead = LeadFactory(assigned_to=sales_user)
        activity = ActivityFactory(lead=lead, assigned_to=sales_user)
        response = auth_sales_client.get(reverse('activity_update', kwargs={'pk': activity.pk}))
        assert response.status_code == 200

    def test_calendar_view(self, auth_sales_client):
        response = auth_sales_client.get(reverse('calendar'))
        assert response.status_code == 200

    def test_calendar_events_api(self, auth_sales_client, sales_user):
        lead = LeadFactory(assigned_to=sales_user)
        activity = ActivityFactory(lead=lead, assigned_to=sales_user)
        response = auth_sales_client.get(reverse('calendar_events'))
        assert response.status_code == 200
        events = response.json()
        assert len(events) >= 1
        assert events[0]['id'] == activity.pk
