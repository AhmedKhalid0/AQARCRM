"""Seed helper for WhatsApp Templates and Activity Types."""
from .models import WhatsAppTemplate, ActivityType

DEFAULT_WHATSAPP_TEMPLATES = [
    {
        'title': 'ترحيب بعميل جديد وتعريف بالشركة',
        'category': 'welcome',
        'order': 1,
        'template_text': """أهلاً بحضرتك أ/ {{client_name}}،
معاك {{agent_name}} من شركة {{company_name}} للاستثمار والتسويق العقاري.

سعداء جداً بتواصلك معنا، وهكون مع حضرتك خطوة بخطوة لمساعدتك في الوصول لأفضل فرصة عقارية تناسب طلبك وميزانيتك.

هل يناسب حضرتك نتواصل هاتفياً لمناقشة التفاصيل وترشيح أفضل المشاريع المتاحة؟"""
    },
    {
        'title': 'إرسال بروشور وتفاصيل المشروع واللوكيشن',
        'category': 'project_info',
        'order': 2,
        'template_text': """أهلاً بحضرتك أ/ {{client_name}}،
بخصوص استفسارك واهتمامك بمشروع *{{project_name}}*، يشرفني مشاركة أهم التفاصيل والموقع مع حضرتك:

📍 *موقع المشروع على الخريطة:*
{{project_location_url}}

📄 *بروشور المشروع وأنظمة السداد:*
{{project_brochure_url}}

يسعدني الرد على كافة استفساراتك وتحديد موعد لمناقشة الوحدات المتاحة."""
    },
    {
        'title': 'عرض وحدة مميزة / فرصة استثمارية (ريسيل أو مباشر)',
        'category': 'unit_offer',
        'order': 3,
        'template_text': """مساء الخير أ/ {{client_name}}،
متاح لدينا فرصة مميزة لوحدة *{{unit_type}}* رقم *#{{unit_number}}* بمشروع *{{project_name}}*.

💰 *السعر المطلوب:* {{unit_price}} ج.م
✨ موقع استثنائي داخل المشروع وبأفضل تسهيلات في السداد.

لو تحب حضرتك نحدد موعد لمعاينة الوحدة على الطبيعة أو مناقشة نظام الدفع، أنا تحت أمرك."""
    },
    {
        'title': 'تأكيد موعد معاينة ميدانية أو اجتماع',
        'category': 'meeting',
        'order': 4,
        'template_text': """أهلاً بحضرتك أ/ {{client_name}}،
تم تأكيد موعد زيارتنا لمشروع *{{project_name}}* وفقاً لما تم الاتفاق عليه:

📅 *التاريخ:* {{meeting_date}}
⏰ *الوقت:* {{meeting_time}}
📍 *مكان اللقاء:* {{meeting_location}}

سأكون في انتظار حضرتك بإذن الله. وإذا طرأ أي تعديل على الموعد يمكنك التواصل معي مباشرة على {{agent_phone}}."""
    },
    {
        'title': 'متابعة دورية بعد الاتصال (Follow-up)',
        'category': 'follow_up',
        'order': 5,
        'template_text': """أهلاً بحضرتك أ/ {{client_name}}،
أتمنى تكون بأفضل حال.
بناءً على تواصلنا السابق بخصوص اهتمامك بالشراء في مشروع {{project_name}}، حبيت أطمن على قرار حضرتك وهل ترغب في مراجعة بدائل أو عروض دفع جديدة تناسبك بشكل أفضل؟"""
    },
    {
        'title': 'تذكير باستحقاق قسط / دفعة تعاقد',
        'category': 'contract_payment',
        'order': 6,
        'template_text': """عزيزنا العميل أ/ {{client_name}}،
نود تذكير سيادتكم باقتراب موعد استحقاق القسط القادم للوحدة رقم *#{{unit_number}}* بمشروع *{{project_name}}*.

نرجو من سيادتكم المبادرة بالسداد، ويسعدنا دائماً تقديم أي استفسار أو مساعدة. شكراً لثقتكم الغالية بنا."""
    },
]


def ensure_whatsapp_activity_type():
    """Ensure whatsapp ActivityType exists."""
    wa_type, created = ActivityType.objects.get_or_create(
        name='whatsapp',
        defaults={
            'name_ar': 'رسالة واتساب',
            'icon': 'bi-whatsapp',
            'color': '#25D366',
            'is_active': True
        }
    )
    return wa_type


def seed_default_whatsapp_templates():
    """Seed default templates if table is empty."""
    ensure_whatsapp_activity_type()
    if WhatsAppTemplate.objects.exists():
        return
    for item in DEFAULT_WHATSAPP_TEMPLATES:
        WhatsAppTemplate.objects.create(
            title=item['title'],
            category=item['category'],
            template_text=item['template_text'],
            order=item['order'],
            is_active=True
        )
