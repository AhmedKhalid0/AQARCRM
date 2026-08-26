"""Command to update company subscription plan and quota via CLI."""
from django.core.management.base import BaseCommand
from apps.settings_app.models import SubscriptionPlan, SystemSettings


class Command(BaseCommand):
    help = 'Sets the company subscription plan (e.g. --plan=professional)'

    def add_arguments(self, parser):
        parser.add_argument('--plan', type=str, required=True, help='Plan code (starter, professional, enterprise, custom)')
        parser.add_argument('--quota', type=int, default=None, help='Optional custom monthly token quota')
        parser.add_argument('--status', type=str, default='active', choices=['active', 'trial', 'past_due', 'suspended', 'cancelled'], help='Subscription status')

    def handle(self, *args, **options):
        plan_code = options['plan'].strip().lower()
        plan = SubscriptionPlan.objects.filter(code=plan_code).first()
        if not plan:
            self.stdout.write(self.style.ERROR(f"Plan with code '{plan_code}' does not exist."))
            return

        sys_settings = SystemSettings.get_settings()
        sys_settings.subscription_plan = plan
        sys_settings.subscription_status = options['status']
        
        if options['quota'] is not None:
            sys_settings.ai_monthly_token_quota = options['quota']
        else:
            sys_settings.ai_monthly_token_quota = plan.ai_monthly_token_quota

        sys_settings.save()
        self.stdout.write(self.style.SUCCESS(f"Company plan set to '{plan.code}' with monthly quota {sys_settings.ai_monthly_token_quota:,} tokens."))
