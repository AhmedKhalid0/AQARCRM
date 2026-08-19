from django.core.management.base import BaseCommand
from apps.sms.automation_services import SMSAutomationService


class Command(BaseCommand):
    help = 'تشغيل وفحص الرسائل المؤتمتة وقواعد الإرسال التلقائي (الأقساط، الترحيب، التذكيرات)'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('جاري فحص وتشغيل الرسائل المؤتمتة...'))
        result = SMSAutomationService.run_daily_automations()
        self.stdout.write(self.style.SUCCESS(
            f"تم الانتهاء بنجاح. إجمالي الرسائل المرسلة: {result['total_sent']} | "
            f"تذكيرات الأقساط: {result['due_reminders']['sent']} | "
            f"تنبيهات المتأخرات: {result['overdue_alerts']['sent']}"
        ))
