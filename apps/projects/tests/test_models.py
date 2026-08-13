import pytest
from apps.projects.tests.factories import ProjectFactory, UnitFactory, UnitStatusFactory

@pytest.mark.django_db
class TestProjectsModels:
    
    def test_project_stats(self):
        project = ProjectFactory()
        
        status_avail = UnitStatusFactory(name='Available')
        status_sold = UnitStatusFactory(name='Sold')
        
        # Create units
        UnitFactory(project=project, status=status_avail)
        UnitFactory(project=project, status=status_avail)
        UnitFactory(project=project, status=status_sold)
        
        assert project.total_units == 3
        assert project.available_units == 2
        assert project.sold_units == 1
