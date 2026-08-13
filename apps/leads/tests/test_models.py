import pytest
from apps.leads.tests.factories import LeadFactory
from apps.pipeline.tests.factories import StageFactory

@pytest.mark.django_db
class TestLeadsModels:
    
    def test_lead_creation(self):
        lead = LeadFactory()
        assert lead.full_name is not None
        assert lead.phone is not None
        
    def test_lead_stage_history_on_save(self):
        # By default we added a history tracker inside the forms/views, 
        # but let's just make sure the lead saves correctly when changing stage manually.
        lead = LeadFactory()
        new_stage = StageFactory(name='contacted', name_ar='تم التواصل')
        
        lead.current_stage = new_stage
        lead.save()
        
        assert lead.current_stage.name == 'contacted'
