import factory
from apps.leads.models import LeadSource

class LeadSourceFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = LeadSource
        django_get_or_create = ('name',)

    name = 'facebook'
    name_ar = 'فيسبوك'
    is_active = True
