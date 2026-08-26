"""Command to seed standard SaaS Subscription Plans."""
from django.core.management.base import BaseCommand
from apps.settings_app.models import SubscriptionPlan, SystemSettings


class Command(BaseCommand):
    help = 'Seed default subscription plans (Starter, Professional, Enterprise, Custom)'

    def handle(self, *args, **options):
        plans_data = [
            {
                'name_ar': 'الباقة الأساسية (Starter)',
                'name': 'Starter Plan',
                'code': 'starter',
                'description': 'مناسبة للشركات والمكاتب العقارية الناشئة (حتى 5 مستخدمين مع كوتا ذكاء اصطناعي أساسية).',
                'price': 2500,
                'ai_monthly_token_quota': 500000,
                'max_users': 5,
                'max_projects': 10,
                'max_leads_monthly': 500,
                'has_whatsapp': True,
                'has_meta_leads': True,
                'has_ai_assistant': True,
                'order': 1,
            },
            {
                'name_ar': 'الباقة الاحترافية (Professional)',
                'name': 'Professional Plan',
                'code': 'professional',
                'description': 'الباقة الأكثر طلباً للشركات المتوسطة والنشطة (حتى 15 مستخدم مع كوتا ذكاء اصطناعي موسعة).',
                'price': 5500,
                'ai_monthly_token_quota': 2000000,
                'max_users': 15,
                'max_projects': 50,
                'max_leads_monthly': 2500,
                'has_whatsapp': True,
                'has_meta_leads': True,
                'has_ai_assistant': True,
                'order': 2,
            },
            {
                'name_ar': 'باقة الشركات الكبرى (Enterprise)',
                'name': 'Enterprise Plan',
                'code': 'enterprise',
                'description': 'للشركات والمطورين العقاريين الكبار (مستخدمين ومشاريع غير محدودة مع كوتا ذكاء اصطناعي ضخمة).',
                'price': 12000,
                'ai_monthly_token_quota': 10000000,
                'max_users': 0,
                'max_projects': 0,
                'max_leads_monthly': 0,
                'has_whatsapp': True,
                'has_meta_leads': True,
                'has_ai_assistant': True,
                'order': 3,
            },
            {
                'name_ar': 'باقة مخصصة (Custom Plan)',
                'name': 'Custom Enterprise Plan',
                'code': 'custom',
                'description': 'باقة مخصصة بمفتاح خاص (BYOK) واحتياجات فريدة.',
                'price': 0,
                'ai_monthly_token_quota': 0,
                'max_users': 0,
                'max_projects': 0,
                'max_leads_monthly': 0,
                'has_whatsapp': True,
                'has_meta_leads': True,
                'has_ai_assistant': True,
                'order': 4,
            }
        ]

        created_count = 0
        for data in plans_data:
            plan, created = SubscriptionPlan.objects.update_or_create(
                code=data['code'],
                defaults=data
            )
            if created:
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f"Created plan: {plan.code}"))
            else:
                self.stdout.write(self.style.NOTICE(f"Updated plan: {plan.code}"))

        # Link default plan to current system settings if not set
        sys_settings = SystemSettings.get_settings()
        if not sys_settings.subscription_plan:
            pro_plan = SubscriptionPlan.objects.filter(code='professional').first()
            if pro_plan:
                sys_settings.subscription_plan = pro_plan
                sys_settings.ai_monthly_token_quota = pro_plan.ai_monthly_token_quota
                sys_settings.save()
                self.stdout.write(self.style.SUCCESS(f"Assigned default plan '{pro_plan.code}' to company settings."))

        self.stdout.write(self.style.SUCCESS(f"Successfully seeded {len(plans_data)} subscription plans."))
