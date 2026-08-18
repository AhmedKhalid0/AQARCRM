"""Tests for WhatsApp Templates and Dynamic WhatsApp Engine."""
import pytest
import json
from decimal import Decimal
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.activities.models import WhatsAppTemplate, Activity, ActivityType
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.activities.seed_templates import seed_default_whatsapp_templates, ensure_whatsapp_activity_type


@pytest.fixture
def wa_setup(db):
    role = Role.objects.create(name='sales_agent', name_ar='مسؤول مبيعات')
    user = User.objects.create_user(
        username='wa_agent',
        password='password123',
        first_name='أحمد',
        last_name='خالد'
    )
    UserProfile.objects.create(user=user, role=role, phone='01011112222')

    stage = Stage.objects.create(name='new', name_ar='جديد', order=1)
    source = LeadSource.objects.create(name='facebook', name_ar='فيسبوك')
    lead = Lead.objects.create(
        full_name='محمد السيد إبراهيم',
        phone='01099887766',
        current_stage=stage,
        source=source,
        assigned_to=user,
        created_by=user
    )

    project = Project.objects.create(
        name='ماونتن فيو هايد بارك',
        location='القاهرة الجديدة - التجمع الخامس',
    )

    u_type = UnitType.objects.create(name='Apartment', name_ar='شقة')
    u_status = UnitStatus.objects.create(name='Available', name_ar='متاح')
    unit = Unit.objects.create(
        project=project,
        unit_number='B-204',
        unit_type=u_type,
        status=u_status,
        price=Decimal('4500000'),
        area=Decimal('165')
    )

    seed_default_whatsapp_templates()

    return {
        'user': user,
        'lead': lead,
        'project': project,
        'unit': unit,
    }


@pytest.mark.django_db
class TestWhatsAppTemplatesEngine:

    def test_whatsapp_template_model_rendering(self, wa_setup):
        """Test template variable rendering engine."""
        template = WhatsAppTemplate.objects.create(
            title='قالب تجريبي',
            category='welcome',
            template_text='مرحباً أ/ {{client_name}}، معك {{agent_name}} من شركة {{company_name}}. سعر الوحدة: {{unit_price}} ج.م.'
        )

        context = {
            'client_name': 'محمد السيد',
            'agent_name': 'أحمد خالد',
            'company_name': 'عقاري للتطوير',
            'unit_price': '4,500,000'
        }

        rendered = template.render(context)
        assert 'محمد السيد' in rendered
        assert 'أحمد خالد' in rendered
        assert 'عقاري للتطوير' in rendered
        assert '4,500,000' in rendered
        assert '{{' not in rendered

    def test_whatsapp_templates_list_view(self, client, wa_setup):
        """Test templates list management page."""
        client.login(username='wa_agent', password='password123')
        url = reverse('whatsapp_templates_list')
        response = client.get(url)
        assert response.status_code == 200
        assert len(response.context['templates']) >= 6

    def test_whatsapp_template_create_view(self, client, wa_setup):
        """Test creating a new WhatsApp template."""
        client.login(username='wa_agent', password='password123')
        url = reverse('whatsapp_template_create')
        data = {
            'title': 'قالب مخصص للمعاينة',
            'category': 'meeting',
            'template_text': 'أهلاً أ/ {{client_name}}، ننتظرك في {{meeting_date}}.',
            'order': 10,
            'is_active': 'on'
        }
        response = client.post(url, data, follow=True)
        assert response.status_code == 200
        assert WhatsAppTemplate.objects.filter(title='قالب مخصص للمعاينة').exists()

    def test_whatsapp_template_update_and_delete(self, client, wa_setup):
        """Test updating and deleting a template."""
        client.login(username='wa_agent', password='password123')
        template = WhatsAppTemplate.objects.first()

        # Update
        url_edit = reverse('whatsapp_template_update', kwargs={'pk': template.pk})
        response = client.post(url_edit, {
            'title': 'عنوان معدل',
            'category': template.category,
            'template_text': template.template_text,
            'order': 5,
            'is_active': 'on'
        }, follow=True)
        assert response.status_code == 200
        template.refresh_from_db()
        assert template.title == 'عنوان معدل'

        # Delete
        url_del = reverse('whatsapp_template_delete', kwargs={'pk': template.pk})
        response = client.post(url_del, follow=True)
        assert response.status_code == 200
        assert not WhatsAppTemplate.objects.filter(pk=template.pk).exists()

    def test_whatsapp_template_render_api(self, client, wa_setup):
        """Test rendering API with lead and unit context."""
        client.login(username='wa_agent', password='password123')
        template = WhatsAppTemplate.objects.filter(category='unit_offer').first()
        if not template:
            template = WhatsAppTemplate.objects.create(
                title='عرض وحدة',
                category='unit_offer',
                template_text='الوحدة {{unit_number}} بسعر {{unit_price}} بمشروع {{project_name}} للعميل {{client_name}}'
            )

        url = reverse('whatsapp_template_render_api')
        payload = {
            'template_id': template.pk,
            'lead_id': wa_setup['lead'].pk,
            'unit_id': wa_setup['unit'].pk,
            'project_id': wa_setup['project'].pk,
        }
        response = client.post(
            url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        assert 'B-204' in data['rendered_text']
        assert 'محمد السيد إبراهيم' in data['rendered_text']
        assert 'ماونتن فيو هايد بارك' in data['rendered_text']

    def test_whatsapp_send_log_api_creates_activity(self, client, wa_setup):
        """Test sending message creates an activity in the timeline."""
        client.login(username='wa_agent', password='password123')
        template = WhatsAppTemplate.objects.first()
        url = reverse('whatsapp_send_log_api')

        payload = {
            'lead_id': wa_setup['lead'].pk,
            'template_id': template.pk,
            'message_text': 'أهلاً بحضرتك تم إرسال العرض بنجاح.',
            'log_activity': True
        }
        response = client.post(
            url,
            data=json.dumps(payload),
            content_type='application/json'
        )
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        assert 'api.whatsapp.com/send' in data['whatsapp_url']
        assert data['activity_id'] is not None

        # Verify activity was saved
        activity = Activity.objects.get(pk=data['activity_id'])
        assert activity.lead == wa_setup['lead']
        assert activity.activity_type.name == 'whatsapp'
        assert activity.is_completed is True
        assert activity.description == 'أهلاً بحضرتك تم إرسال العرض بنجاح.'
