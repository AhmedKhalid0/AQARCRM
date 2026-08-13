import factory
from apps.pipeline.models import Stage

class StageFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Stage
        django_get_or_create = ('name',)

    name = 'new'
    name_ar = 'جديد'
    color = '#000000'
    order = 1
    is_active = True
