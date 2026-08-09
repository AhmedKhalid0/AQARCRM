"""
Seed Data Management Command
Creates default roles, stages, unit types, statuses, activity types, lead sources, and system settings.
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.projects.models import UnitType, UnitStatus
from apps.pipeline.models import Stage
from apps.activities.models import ActivityType
from apps.leads.models import LeadSource
from apps.settings_app.models import SystemSettings


class Command(BaseCommand):
    help = 'Seed initial data for AQAR CRM'

    def handle(self, *args, **kwargs):
        self.stdout.write('[*] Seeding AQAR CRM data...\n')

        # 1. Roles
        roles_data = [
            {'name': 'admin', 'name_ar': 'مدير النظام', 'permissions': {'full_access': True}},
            {'name': 'sales_manager', 'name_ar': 'مدير المبيعات', 'permissions': {
                'view_all_leads': True, 'manage_leads': True, 'assign_leads': True,
                'view_reports': True, 'manage_projects': True, 'view_audit': True, 'export_data': True,
            }},
            {'name': 'sales_agent', 'name_ar': 'بائع', 'permissions': {
                'view_own_leads': True, 'manage_own_leads': True,
                'view_own_reports': True, 'view_projects': True,
            }},
        ]
        for data in roles_data:
            role, created = Role.objects.get_or_create(name=data['name'], defaults=data)
            status = '[+] Created' if created else '[=] Exists'
            self.stdout.write(f'  Role: {data["name_ar"]} - {status}')

        # 2. Pipeline Stages
        stages_data = [
            {'name': 'New', 'name_ar': 'جديد', 'color': '#6c757d', 'order': 1, 'is_default': True},
            {'name': 'Contacted', 'name_ar': 'تم التواصل', 'color': '#0dcaf0', 'order': 2},
            {'name': 'Site Visit', 'name_ar': 'زيارة موقع', 'color': '#0d6efd', 'order': 3},
            {'name': 'Negotiation', 'name_ar': 'تفاوض', 'color': '#ffc107', 'order': 4},
            {'name': 'Won', 'name_ar': 'تم البيع', 'color': '#198754', 'order': 5, 'is_won': True},
            {'name': 'Lost', 'name_ar': 'خسارة', 'color': '#dc3545', 'order': 6, 'is_lost': True},
        ]
        for data in stages_data:
            stage, created = Stage.objects.get_or_create(name=data['name'], defaults=data)
            status = '[+] Created' if created else '[=] Exists'
            self.stdout.write(f'  Stage: {data["name_ar"]} - {status}')

        # 3. Unit Types
        unit_types_data = [
            {'name': 'Apartment', 'name_ar': 'شقة'},
            {'name': 'Villa', 'name_ar': 'فيلا'},
            {'name': 'Townhouse', 'name_ar': 'تاون هاوس'},
            {'name': 'Penthouse', 'name_ar': 'بنتهاوس'},
            {'name': 'Studio', 'name_ar': 'ستوديو'},
            {'name': 'Commercial Shop', 'name_ar': 'محل تجاري'},
            {'name': 'Office', 'name_ar': 'مكتب'},
            {'name': 'Land', 'name_ar': 'أرض'},
        ]
        for data in unit_types_data:
            ut, created = UnitType.objects.get_or_create(name=data['name'], defaults=data)
            status = '[+] Created' if created else '[=] Exists'
            self.stdout.write(f'  UnitType: {data["name_ar"]} - {status}')

        # 4. Unit Statuses
        unit_statuses_data = [
            {'name': 'Available', 'name_ar': 'متاح', 'color': '#198754', 'order': 1},
            {'name': 'Reserved', 'name_ar': 'محجوز', 'color': '#ffc107', 'order': 2},
            {'name': 'Sold', 'name_ar': 'مباع', 'color': '#dc3545', 'order': 3},
            {'name': 'Under Contract', 'name_ar': 'تحت العقد', 'color': '#0d6efd', 'order': 4},
        ]
        for data in unit_statuses_data:
            us, created = UnitStatus.objects.get_or_create(name=data['name'], defaults=data)
            status = '[+] Created' if created else '[=] Exists'
            self.stdout.write(f'  UnitStatus: {data["name_ar"]} - {status}')

        # 5. Activity Types
        activity_types_data = [
            {'name': 'Phone Call', 'name_ar': 'اتصال هاتفي', 'icon': 'bi-telephone-fill', 'color': '#0d6efd'},
            {'name': 'Meeting', 'name_ar': 'اجتماع', 'icon': 'bi-people-fill', 'color': '#6f42c1'},
            {'name': 'Site Visit', 'name_ar': 'زيارة موقع', 'icon': 'bi-geo-alt-fill', 'color': '#198754'},
            {'name': 'WhatsApp', 'name_ar': 'واتساب', 'icon': 'bi-whatsapp', 'color': '#25d366'},
            {'name': 'Follow Up', 'name_ar': 'متابعة', 'icon': 'bi-arrow-repeat', 'color': '#fd7e14'},
            {'name': 'Price Offer', 'name_ar': 'عرض سعر', 'icon': 'bi-file-earmark-text-fill', 'color': '#dc3545'},
            {'name': 'Email', 'name_ar': 'بريد إلكتروني', 'icon': 'bi-envelope-fill', 'color': '#6c757d'},
        ]
        for data in activity_types_data:
            at, created = ActivityType.objects.get_or_create(name=data['name'], defaults=data)
            status = '[+] Created' if created else '[=] Exists'
            self.stdout.write(f'  ActivityType: {data["name_ar"]} - {status}')

        # 6. Lead Sources
        lead_sources_data = [
            {'name': 'Facebook', 'name_ar': 'فيسبوك'},
            {'name': 'Instagram', 'name_ar': 'إنستاجرام'},
            {'name': 'WhatsApp', 'name_ar': 'واتساب'},
            {'name': 'Walk-in', 'name_ar': 'زيارة مباشرة'},
            {'name': 'Referral', 'name_ar': 'إحالة'},
            {'name': 'Website', 'name_ar': 'موقع إلكتروني'},
            {'name': 'Phone', 'name_ar': 'اتصال هاتفي'},
            {'name': 'Exhibition', 'name_ar': 'معرض'},
            {'name': 'Google Ads', 'name_ar': 'إعلانات جوجل'},
            {'name': 'Other', 'name_ar': 'أخرى'},
        ]
        for data in lead_sources_data:
            ls, created = LeadSource.objects.get_or_create(name=data['name'], defaults=data)
            status = '[+] Created' if created else '[=] Exists'
            self.stdout.write(f'  LeadSource: {data["name_ar"]} - {status}')

        # 7. System Settings
        SystemSettings.get_settings()
        self.stdout.write('  SystemSettings: [+] Initialized')

        # 8. Create Admin user if none exists
        if not User.objects.filter(is_superuser=True).exists():
            admin_user = User.objects.create_superuser(
                username='admin',
                email='admin@aqarcrm.com',
                password='admin123456',
                first_name='مدير',
                last_name='النظام',
            )
            admin_role = Role.objects.get(name='admin')
            UserProfile.objects.create(user=admin_user, role=admin_role)
            self.stdout.write('  Admin User: [+] Created (username: admin, password: admin123456)')
        else:
            self.stdout.write('  Admin User: [=] Exists')
            # Ensure profile exists
            for su in User.objects.filter(is_superuser=True):
                if not hasattr(su, 'profile'):
                    admin_role = Role.objects.get(name='admin')
                    UserProfile.objects.create(user=su, role=admin_role)

        self.stdout.write(self.style.SUCCESS('\n[OK] Seed data completed successfully!'))
