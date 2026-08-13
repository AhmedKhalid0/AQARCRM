import factory
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.accounts.tests.factories import UserFactory
from django.utils import timezone

class UnitTypeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = UnitType
        django_get_or_create = ('name',)

    name = 'apartment'
    name_ar = 'شقة'
    is_active = True

class UnitStatusFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = UnitStatus
        django_get_or_create = ('name',)

    name = 'available'
    name_ar = 'متاح'
    color = '#198754'
    is_active = True

class ProjectFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Project

    name = factory.Sequence(lambda n: f'Project {n}')
    developer = 'Developer LLC'
    location = 'Dubai'
    description = 'Test description'
    created_by = factory.SubFactory(UserFactory)
    is_active = True

class UnitFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Unit

    project = factory.SubFactory(ProjectFactory)
    unit_number = factory.Sequence(lambda n: f'U-{n}')
    unit_type = factory.SubFactory(UnitTypeFactory)
    status = factory.SubFactory(UnitStatusFactory)
    price = 1000000.00
    area = 120.5
    bedrooms = 2
    bathrooms = 2
    is_active = True
