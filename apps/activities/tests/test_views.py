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

    def test_activity_complete_with_next_action(self, auth_sales_client, sales_user):
        lead = LeadFactory(assigned_to=sales_user)
        activity = ActivityFactory(lead=lead, assigned_to=sales_user, is_completed=False)
        from apps.activities.models import ActivityType, Activity

        next_type = ActivityType.objects.first()
        if not next_type:
            next_type = ActivityType.objects.create(name='meeting', name_ar='اجتماع')

        url = reverse('activity_complete', kwargs={'pk': activity.pk})
        response = auth_sales_client.post(url, {
            'outcome': 'تم الرد - العميل مهتم بالعروض',
            'create_next': '1',
            'next_activity_type': next_type.pk,
            'next_scheduled_at': '2026-08-20T15:00',
            'next_title': 'معاينة شقة النرجس',
            'next_priority': 'urgent',
        })

        assert response.status_code in (200, 302)
        activity.refresh_from_db()
        assert activity.is_completed is True
        assert activity.outcome == 'تم الرد - العميل مهتم بالعروض'

        # Verify next activity was created
        next_act = Activity.objects.filter(lead=lead, title='معاينة شقة النرجس').first()
        assert next_act is not None
        assert next_act.priority == 'urgent'
        assert next_act.activity_type == next_type

    def test_activity_complete_ajax(self, auth_sales_client, sales_user):
        lead = LeadFactory(assigned_to=sales_user)
        activity = ActivityFactory(lead=lead, assigned_to=sales_user, is_completed=False)
        url = reverse('activity_complete', kwargs={'pk': activity.pk})
        
        response = auth_sales_client.post(
            url, 
            {'outcome': 'تم إنجاز المكالمة بنجاح'},
            headers={'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json'}
        )
        assert response.status_code == 200
        data = response.json()
        assert data.get('success') is True
        assert data.get('outcome') == 'تم إنجاز المكالمة بنجاح'

        activity.refresh_from_db()
        assert activity.is_completed is True
        assert activity.outcome == 'تم إنجاز المكالمة بنجاح'

    def test_activity_list_status_filters(self, auth_sales_client, sales_user):
        lead = LeadFactory(assigned_to=sales_user)
        ActivityFactory(lead=lead, assigned_to=sales_user)
        for status in ['today', 'upcoming', 'overdue', 'completed', 'visits', 'all']:
            response = auth_sales_client.get(f"{reverse('activity_list')}?status={status}")
            assert response.status_code == 200

