import factory
from apps.activities.models import Activity, ActivityType
from apps.leads.tests.factories import LeadFactory
from apps.accounts.tests.factories import UserFactory
from django.utils import timezone

class ActivityTypeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ActivityType
        django_get_or_create = ('name',)

    name = 'call'
    name_ar = 'مكالمة'
    icon = 'phone'

class ActivityFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Activity

    lead = factory.SubFactory(LeadFactory)
    activity_type = factory.SubFactory(ActivityTypeFactory)
    title = 'Follow up call'
    description = 'Test description'
    scheduled_at = factory.LazyFunction(lambda: timezone.now() + timezone.timedelta(days=1))
    assigned_to = factory.SubFactory(UserFactory)
    created_by = factory.SubFactory(UserFactory)
