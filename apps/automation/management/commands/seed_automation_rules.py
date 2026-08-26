from django.core.management.base import BaseCommand
from apps.automation.models import AutomationRule


class Command(BaseCommand):
    help = 'إنشاء قواعد الأتمتة الافتراضية الجاهزة في النظام'

    def handle(self, *args, **options):
        rules_data = [
            {
                'name': 'تنبيه فوري لمدير المبيعات والبائع عند تسجيل عميل جديد',
                'description': 'إرسال إيميل وإشعار نظام فوري بتفاصيل الليد ومصدر الإعلان فور تسجيله',
                'module': 'leads',
                'trigger_type': 'lead_created',
                'channel_email': True,
                'channel_in_app': True,
                'notify_agent': True,
                'notify_manager': True,
                'email_subject': '🎯 عميل جديد: {{ client_name }} - {{ lead_source }}',
                'message_template': 'تم تسجيل عميل جديد باسم {{ client_name }} برقم {{ client_phone }} من مصدر {{ lead_source }}. البائع المسؤول: {{ agent_name }}. يرجى المتابعة الفورية.',
                'is_active': True,
            },
            {
                'name': 'تذكير العميل بالقسط المستحق قبل موعده بـ 10 أيام',
                'description': 'إرسال رسالة واتساب وبريد إلكتروني تلقائياً للعميل قبل موعد القسط للتذكير بالسداد',
                'module': 'installments',
                'trigger_type': 'installment_due_relative',
                'relative_days': 10,
                'channel_whatsapp': True,
                'channel_email': True,
                'notify_client': True,
                'email_subject': 'تذكير بموعد استحقاق القسط القادم - {{ company_name }}',
                'message_template': 'عزيزي العميل {{ client_name }}، نود تذكيركم بموعد استحقاق القسط القادم بقيمة {{ installment_amount }} لمشروع {{ project_name }} والمستحق بتاريخ {{ due_date }}. شكراً لثقتكم بنا.',
                'is_active': True,
            },
            {
                'name': 'تنبيه الإدارة بتأخر عميل 5 أيام عن سداد القسط',
                'description': 'إشعار فوري لمدير المبيعات عند تأخر العميل 5 أيام عن الموعد المحدد للقسط',
                'module': 'installments',
                'trigger_type': 'installment_overdue_relative',
                'relative_days': 5,
                'channel_email': True,
                'channel_in_app': True,
                'notify_manager': True,
                'email_subject': '⚠️ تنبيه تأخر سداد قسط: {{ client_name }} (متأخر {{ overdue_days }} أيام)',
                'message_template': 'تنبيه: تأخر العميل {{ client_name }} برقم {{ client_phone }} عن سداد قسط بقيمة {{ installment_amount }} لمشروع {{ project_name }} والمستحق منذ {{ overdue_days }} أيام (تاريخ الاستحقاق: {{ due_date }}).',
                'is_active': True,
            },
            {
                'name': 'إشعار تفاصيل العقد الجديد وجدول الأقساط',
                'description': 'إرسال بريد إلكتروني للعميل والمدير بتفاصيل العقد فور تسجيله وتوقيعه',
                'module': 'contracts',
                'trigger_type': 'contract_created',
                'channel_email': True,
                'channel_in_app': True,
                'notify_client': True,
                'notify_manager': True,
                'email_subject': 'مبروك! تم تسجيل عقد الوحدة {{ unit_number }} - {{ project_name }}',
                'message_template': 'تهانينا للعميل {{ client_name }} على إتمام التعاقد على الوحدة {{ unit_number }} بمشروع {{ project_name }} بقيمة إجمالية {{ contract_amount }}. البائع المسؤول: {{ agent_name }}.',
                'is_active': True,
            },
            {
                'name': 'تنبيه الإدارة عند تجاوز التحصيل الشهري 10 مليون جنيه',
                'description': 'إرسال تنبيه مالي عاجل للإدارة العليا عند تحقيق تارجت التحصيل الشهري القياسي',
                'module': 'finance',
                'trigger_type': 'financial_threshold',
                'threshold_amount': 10000000,
                'channel_email': True,
                'channel_in_app': True,
                'notify_admins': True,
                'email_subject': '🚀 إنجاز مالي قياسي: تجاوز التحصيل الشهري 10 مليون جنيه!',
                'message_template': 'نحيطكم علماً بأن إجمالي التحصيلات النقدية لشهر {{ current_month }} قد تجاوز عتبة الـ 10,000,000 ج.م وبلغ حتى اليوم {{ total_monthly_collections }}. مبارك لفريق العمل!',
                'is_active': True,
            },
            {
                'name': 'تقرير مالي دوري بحجم التحصيلات والمبيعات الشهرية',
                'description': 'إرسال ملخص تنفيذي دوري أول كل شهر لإدارة الشركة',
                'module': 'finance',
                'trigger_type': 'periodic_report',
                'periodic_interval': 'monthly',
                'channel_email': True,
                'notify_admins': True,
                'email_subject': '📊 التقرير المالي الدوري لشهر {{ current_month }} - {{ company_name }}',
                'message_template': 'ملخص الأداء المالي لشهر {{ current_month }}:\n- إجمالي التحصيلات: {{ total_monthly_collections }}\n- إجمالي العقود الجديدة: {{ total_monthly_contracts_amount }} (عدد {{ total_monthly_contracts_count }} عقد)\n- إجمالي العملاء الجدد: {{ total_monthly_leads_count }} عميل.',
                'is_active': True,
            }
        ]

        created_count = 0
        for r_data in rules_data:
            rule, created = AutomationRule.objects.get_or_create(
                name=r_data['name'],
                defaults=r_data
            )
            if created:
                created_count += 1

        self.stdout.write(self.style.SUCCESS(f'Successfully created {created_count} default automation rules!'))
