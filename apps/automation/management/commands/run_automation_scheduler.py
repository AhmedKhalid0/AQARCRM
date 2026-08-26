from django.core.management.base import BaseCommand
from apps.automation.services.engine import AutomationEngine


class Command(BaseCommand):
    help = 'تشغيل وفحص قواعد الأتمتة المجدولة والنسبية (تذكيرات الأقساط، المتأخرات، والتقارير المالية)'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Running scheduled automation checks...'))
        results = AutomationEngine.run_scheduled_rules()
        self.stdout.write(self.style.SUCCESS(f'Automation scheduler completed: {results}'))
