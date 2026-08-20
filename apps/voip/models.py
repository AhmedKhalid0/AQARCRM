"""
VoIP App Models - Hybrid On-Premises & Cloud Call Center Architecture.
Supports Asterisk AMI, FreePBX, Grandstream GSM Gateways, Twilio, Zadarma, and Mock Simulator.
"""
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import time


class VoIPConfig(models.Model):
    """إعدادات السنترال والكول سنتر - Solo Model (سجل واحد فقط)"""
    
    PROVIDER_CHOICES = [
        ('mock', '1. وضع المحاكاة والتجربة (Mock Simulator)'),
        ('asterisk_ami', '2. سنترال محلي عبر Asterisk AMI (On-Premises / FreePBX)'),
        ('grandstream', '3. بوابة شرائح جراند ستريم (Grandstream GSM Gateway)'),
        ('sip_trunk', '4. خطوط السنترال الرسمية المصرية (WE / Vodafone SIP Trunk)'),
        ('twilio', '5. سنترال سحابي دولي - Twilio Voice'),
        ('zadarma', '6. سنترال سحابي - Zadarma Cloud PBX'),
    ]

    is_active = models.BooleanField(
        default=True,
        verbose_name='تفعيل موديول السنترال والكول سنتر في النظام'
    )
    provider = models.CharField(
        max_length=50,
        choices=PROVIDER_CHOICES,
        default='mock',
        verbose_name='مزود خدمة السنترال النشط'
    )
    company_caller_id = models.CharField(
        max_length=30,
        default='0233445566',
        verbose_name='رقم المتصل الموحد للشركة (Caller ID)',
        help_text='الرقم الذي يظهر على شاشة العميل عند الاتصال به'
    )

    # ─── Local PBX Settings (Asterisk / FreePBX / Grandstream) ───
    server_host = models.CharField(
        max_length=255,
        blank=True,
        default='127.0.0.1',
        verbose_name='عنوان سيرفر السنترال المحلي (Host / IP)',
        help_text='مثال: 192.168.1.200 أو pbx.company.local'
    )
    server_port = models.PositiveIntegerField(
        default=5060,
        verbose_name='منفذ SIP Port'
    )
    ami_port = models.PositiveIntegerField(
        default=5038,
        verbose_name='منفذ Asterisk AMI Port'
    )
    ami_username = models.CharField(
        max_length=100,
        blank=True,
        default='aqarcrm',
        verbose_name='اسم مستخدم AMI (Asterisk Manager)'
    )
    ami_secret = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='كلمة مرور AMI Secret'
    )
    webrtc_wss_url = models.CharField(
        max_length=255,
        blank=True,
        default='wss://127.0.0.1:8089/ws',
        verbose_name='رابط WebSocket للاتصال من المتصفح (WebRTC WSS)'
    )
    context_name = models.CharField(
        max_length=100,
        default='from-internal',
        verbose_name='سياق الاتصال (Dial Context)'
    )

    # ─── Cloud Providers (Twilio / Zadarma) ───
    account_sid = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Account SID / Key ID'
    )
    auth_token = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='Auth Token / Secret'
    )
    from_number = models.CharField(
        max_length=50,
        blank=True,
        verbose_name='رقم الخط السحابي (Twilio/Cloud Number)'
    )

    # ─── Inbound Call Routing & Working Hours ───
    ROUTING_STRATEGIES = [
        ('dedicated_agent', '1. البائع المخصص أولاً (Sticky / Dedicated Agent)'),
        ('round_robin', '2. توزيع تدويري عادل (Round-Robin)'),
        ('workload', '3. موازنة حجم العمل (الأقل انشغالاً)'),
        ('ring_all', '4. الرنين الجماعي على الجميع (Ring-All)'),
    ]
    inbound_routing_strategy = models.CharField(
        max_length=30,
        choices=ROUTING_STRATEGIES,
        default='dedicated_agent',
        verbose_name='استراتيجية توزيع المكالمات الواردة'
    )
    working_hours_start = models.TimeField(
        default=time(9, 0),
        verbose_name='بداية مواعيد العمل الرسمية'
    )
    working_hours_end = models.TimeField(
        default=time(18, 0),
        verbose_name='نهاية مواعيد العمل الرسمية'
    )
    work_days = models.CharField(
        max_length=30,
        default='0,1,2,3,4,5',
        verbose_name='أيام العمل الرسمية',
        help_text='0=الاثنين, 1=الثلاثاء, 2=الأربعاء, 3=الخميس, 4=الجمعة, 5=السبت, 6=الأحد'
    )

    AFTER_HOURS_ACTIONS = [
        ('voicemail_lead', 'إنشاء ليد تلقائي وتسجيل رسالة صوتية (Voicemail & Lead)'),
        ('whatsapp_reply', 'إرسال رسالة واتساب ترحيبية آلية فورية مع الكتالوج'),
        ('forward_mobile', 'التحويل التلقائي لموبايل الموظف المناوب'),
    ]
    after_hours_action = models.CharField(
        max_length=30,
        choices=AFTER_HOURS_ACTIONS,
        default='voicemail_lead',
        verbose_name='الإجراء التلقائي خارج أوقات العمل'
    )
    after_hours_forward_number = models.CharField(
        max_length=30,
        blank=True,
        verbose_name='رقم الموبايل للتحويل خارج أوقات العمل'
    )
    after_hours_message_ar = models.TextField(
        blank=True,
        default='شكراً لاتصالك بشركتنا. مواعيد العمل الرسمية من 9 صباحاً حتى 6 مساءً. يمكنك ترك رسالتك وسيقوم مستشارك العقاري بالتواصل معك في بداية يوم العمل القادم.',
        verbose_name='نص الرسالة الصوتية خارج أوقات العمل'
    )

    # ─── Missed Calls & Automation ───
    auto_create_lead_on_unknown = models.BooleanField(
        default=True,
        verbose_name='إنشاء ملف عميل جديد تلقائياً عند اتصال رقم غير مسجل'
    )
    auto_whatsapp_on_missed = models.BooleanField(
        default=True,
        verbose_name='إرسال رسالة اعتذار وترحيب آلية عبر WhatsApp للمكالمة الفائتة'
    )
    missed_call_whatsapp_template = models.TextField(
        blank=True,
        default='أهلاً بحضرتك يا فندم في {company_name}. نعتذر جداً عن عدم الرد على اتصالك لانشغال الخطوط حالياً. تم تسجيل طلبك وسيقوم مستشارك العقاري بمعاودة الاتصال بحضرتك خلال دقائق.',
        verbose_name='قالب رسالة الواتساب للمكالمة الفائتة'
    )
    missed_call_sla_minutes = models.PositiveIntegerField(
        default=15,
        verbose_name='مهلة معاودة الاتصال بالمكالمة الفائتة (SLA بالدقائق)'
    )

    # ─── AI Call Intelligence ───
    auto_ai_analysis = models.BooleanField(
        default=True,
        verbose_name='تحليل وتفريغ المكالمات آلياً بالذكاء الاصطناعي فور تسجيلها'
    )
    ai_api_key = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='مفتاح Google Gemini API مخصص (اختياري)',
        help_text='في حال تركه فارغاً سيتم استخدام مفتاح النظام الافتراضي'
    )

    class Meta:
        verbose_name = 'إعدادات السنترال والكول سنتر'
        verbose_name_plural = 'إعدادات السنترال والكول سنتر'

    def __str__(self):
        return f"إعدادات السنترال ({self.get_provider_display()}) - {'مفعل' if self.is_active else 'معطل'}"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj

    def is_during_working_hours(self):
        """فحص ما إذا كان التوقيت الحالي يقع ضمن ساعات وأيام العمل الرسمية"""
        now = timezone.localtime(timezone.now())
        current_day_str = str(now.weekday())
        allowed_days = [d.strip() for d in self.work_days.split(',') if d.strip()]
        if current_day_str not in allowed_days:
            return False
        current_time = now.time()
        return self.working_hours_start <= current_time <= self.working_hours_end


class UserVoIPExtension(models.Model):
    """ربط المستخدم بتحويلته في السنترال"""
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='voip_extension',
        verbose_name='المستخدم / البائع'
    )
    extension_number = models.CharField(
        max_length=20,
        unique=True,
        verbose_name='رقم التحويلة الداخلية (Extension)',
        help_text='مثال: 101, 102'
    )
    sip_password = models.CharField(
        max_length=100,
        blank=True,
        default='123456',
        verbose_name='كلمة مرور SIP'
    )
    forward_to_mobile = models.CharField(
        max_length=30,
        blank=True,
        verbose_name='رقم الموبايل للتحويل المباشر'
    )
    is_webrtc_enabled = models.BooleanField(
        default=True,
        verbose_name='تفعيل الاتصال من المتصفح (WebRTC Softphone)'
    )
    is_available_for_calls = models.BooleanField(
        default=True,
        verbose_name='متاح لاستقبال المكالمات حالياً'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'تحويلة موظف'
        verbose_name_plural = 'تحويلات الموظفين'
        ordering = ['extension_number']

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} (تحويلة {self.extension_number})"


class CallRecord(models.Model):
    """سجل المكالمات الصوتية الكامل مع التسجيل والتحليل بالذكاء الاصطناعي"""
    
    DIRECTION_CHOICES = [
        ('inbound', 'وارد 📥'),
        ('outbound', 'صادر 📤'),
    ]

    STATUS_CHOICES = [
        ('answered', 'تم الرد (مكتملة) ✅'),
        ('missed', 'مكالمة فائتة لم يُرد عليها 🔴'),
        ('busy', 'مشغول ⏳'),
        ('no_answer', 'لم يرد 📵'),
        ('failed', 'فشلت المكالمة ❌'),
        ('voicemail', 'بريد صوتي خارج أوقات العمل 🌙'),
    ]

    call_id = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
        verbose_name='معرف المكالمة الفريد (Call ID)'
    )
    direction = models.CharField(
        max_length=10,
        choices=DIRECTION_CHOICES,
        default='outbound',
        verbose_name='اتجاه المكالمة'
    )
    call_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='answered',
        verbose_name='حالة المكالمة'
    )
    agent = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='voip_calls',
        verbose_name='البائع / الموظف'
    )
    lead = models.ForeignKey(
        'leads.Lead',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='voip_calls',
        verbose_name='العميل'
    )
    caller_number = models.CharField(
        max_length=50,
        verbose_name='رقم المتصل'
    )
    destination_number = models.CharField(
        max_length=50,
        verbose_name='الرقم المطلوب'
    )
    start_time = models.DateTimeField(
        default=timezone.now,
        verbose_name='وقت بدء المكالمة'
    )
    end_time = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='وقت انتهاء المكالمة'
    )
    duration_seconds = models.PositiveIntegerField(
        default=0,
        verbose_name='مدة المكالمة (بالثواني)'
    )
    
    # ─── Audio Recording ───
    recording_file = models.FileField(
        upload_to='voip_recordings/%Y/%m/',
        blank=True,
        null=True,
        verbose_name='ملف التسجيل الصوتي'
    )
    recording_url = models.URLField(
        blank=True,
        verbose_name='رابط التسجيل السحابي'
    )

    # ─── Missed Call Tracking ───
    is_callback_completed = models.BooleanField(
        default=False,
        verbose_name='تمت معاودة الاتصال بالمكالمة الفائتة'
    )
    callback_completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='تاريخ وتوقيت المعاودة'
    )
    callback_agent = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='returned_missed_calls',
        verbose_name='البائع الذي قام بالمعاودة'
    )

    # ─── Agent Notes ───
    agent_notes = models.TextField(
        blank=True,
        verbose_name='ملاحظات البائع بعد المكالمة'
    )

    # ─── AI Call Intelligence ───
    SENTIMENT_CHOICES = [
        ('hot_buyer', 'عميل ساخن وجاهز للشراء 🔥'),
        ('positive', 'إيجابي ومهتم 👍'),
        ('hesitant', 'متردد ويحتاج متابعة ⏳'),
        ('price_sensitive', 'معترض على السعر / الميزانية 💰'),
        ('not_interested', 'غير مهتم ❌'),
    ]
    transcription_text = models.TextField(
        blank=True,
        verbose_name='التفريغ الصوتي للمكالمة باللغة العربية'
    )
    call_summary = models.TextField(
        blank=True,
        verbose_name='ملخص المكالمة الذكي'
    )
    sentiment = models.CharField(
        max_length=30,
        blank=True,
        choices=SENTIMENT_CHOICES,
        verbose_name='تحليل المشاعر والجدية'
    )
    key_objections = models.JSONField(
        default=list,
        blank=True,
        verbose_name='الاعتراضات والطلبات المستخرجة'
    )
    recommended_next_action = models.TextField(
        blank=True,
        verbose_name='الخطوة القادمة المقترحة'
    )
    ai_analyzed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='تاريخ التحليل بالذكاء الاصطناعي'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'سجل مكالمة'
        verbose_name_plural = 'سجلات المكالمات'
        ordering = ['-start_time']
        indexes = [
            models.Index(fields=['call_status', '-start_time']),
            models.Index(fields=['lead', '-start_time']),
            models.Index(fields=['agent', '-start_time']),
        ]

    def __str__(self):
        dir_sym = '📥 وارد' if self.direction == 'inbound' else '📤 صادر'
        return f"{dir_sym} | {self.caller_number} ➔ {self.destination_number} ({self.get_call_status_display()})"

    @property
    def duration_formatted(self):
        """تنسيق المدة دقائق وثواني mm:ss"""
        mins, secs = divmod(self.duration_seconds, 60)
        return f"{mins:02d}:{secs:02d}"

    @property
    def is_missed_unreturned(self):
        """فحص ما إذا كانت المكالمة فائتة ولم يُرد عليها حتى الآن"""
        return self.call_status in ['missed', 'no_answer', 'voicemail'] and not self.is_callback_completed
