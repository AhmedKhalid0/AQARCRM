import factory
from apps.leads.models import Lead
from apps.pipeline.tests.factories import StageFactory
from apps.settings_app.tests.factories import LeadSourceFactory
from apps.accounts.tests.factories import UserFactory
from apps.projects.tests.factories import ProjectFactory

class LeadFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Lead

    full_name = factory.Faker('name')
    phone = factory.Sequence(lambda n: f'+971501234{n:03d}')
    current_stage = factory.SubFactory(StageFactory)
    source = factory.SubFactory(LeadSourceFactory)
    assigned_to = factory.SubFactory(UserFactory)
    created_by = factory.SubFactory(UserFactory)
    budget_min = 500000.00
    budget_max = 1000000.00
    
    @factory.post_generation
    def interested_projects(self, create, extracted, **kwargs):
        if not create:
            return
        if extracted:
            for project in extracted:
                self.interested_projects.add(project)
