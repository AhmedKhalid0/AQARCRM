import pytest
from apps.settings_app.models import SystemSettings
from apps.settings_app.tests.factories import LeadSourceFactory
from apps.pipeline.tests.factories import StageFactory

@pytest.mark.django_db
class TestSettingsModels:
    def test_system_settings_singleton(self):
        settings = SystemSettings.get_settings()
        assert settings.company_name == 'AQAR CRM'
        
        # Second call should return the same object
        settings_2 = SystemSettings.get_settings()
        assert settings.pk == settings_2.pk
        assert SystemSettings.objects.count() == 1

    def test_lead_source_factory(self):
        source = LeadSourceFactory(name='facebook', name_ar='فيسبوك')
        assert source.name == 'facebook'
        assert str(source) == 'فيسبوك'
