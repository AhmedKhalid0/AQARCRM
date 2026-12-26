"""
AQAR CRM - Client Portal & Post-Sales Domain Services
High-performance business logic for client authentication, financial ledger,
construction progress, digital snagging & inspection, and post-sales ticketing.
"""
import hmac
import logging
import re
from django.core.cache import cache
from django.utils import timezone
from django.db.models import Q
from apps.client_portal.models import (
    ClientAccount, ClientOTP, ConstructionMilestone,
    HandoverSession, SnagItem, PostSaleTicket, TicketComment
)
from apps.leads.models import Lead

logger = logging.getLogger(__name__)


class ClientAuthService:
    """خدمات المصادقة وتسجيل دخول المشتري بالهاتف ورمز الـ OTP"""

    OTP_REQUEST_PHONE_LIMIT = 5
    OTP_REQUEST_IP_LIMIT = 15
    OTP_RATE_WINDOW_SECONDS = 900  # 15 minutes
    OTP_MAX_VERIFY_ATTEMPTS = 5
    OTP_IP_VERIFY_FAIL_LIMIT = 25
    OTP_LOCKOUT_SECONDS = 900  # 15 minutes

    @staticmethod
    def clean_phone(phone):
        """تنظيف وتوحيد صيغة رقم الهاتف (الأرقام فقط)"""
        if not phone:
            return ""
        return re.sub(r'\D', '', str(phone))

    @classmethod
    def _increment_rate_counter(cls, key, window_seconds):
        """Atomically increment a cache-backed rate counter without extending window unnecessarily."""
        current = cache.get(key)
        if current is None:
            cache.set(key, 1, timeout=window_seconds)
            return 1
        try:
            return cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=window_seconds)
            return 1

    @classmethod
    def find_lead_by_phone(cls, phone):
        """البحث عن العميل برقم الهاتف (يشترط 9 أرقام على الأقل لمنع تطابق الأرقام القصيرة)"""
        clean_num = cls.clean_phone(phone)
        if len(clean_num) < 9:
            return None

        suffix = clean_num[-9:]
        lead = Lead.objects.filter(
            Q(phone__endswith=suffix) | Q(phone=clean_num) | Q(phone=str(phone).strip())
        ).first()
        return lead

    @classmethod
    def get_or_create_client_account(cls, phone):
        """إيجاد أو إنشاء حساب مشتري مرتبط بسجل الـ Lead"""
        clean_num = cls.clean_phone(phone)
        lead = cls.find_lead_by_phone(phone)
        if not lead:
            return None

        account, created = ClientAccount.objects.get_or_create(
            lead=lead,
            defaults={
                'phone': lead.phone or clean_num,
                'email': lead.email or '',
                'is_active': True,
                'is_verified': True,
            }
        )
        return account

    @classmethod
    def send_login_otp(cls, phone, ip_address=None):
        """
        توليد وإرسال رمز التحقق OTP لرقم هاتف المشتري مع تطبيق حدود معدل الطلبات.
        يرجع كائن ClientOTP أو None مع رسالة خطأ.
        """
        if ip_address:
            ip_key = f"client_portal:otp_req:ip:{ip_address}"
            if (cache.get(ip_key) or 0) >= cls.OTP_REQUEST_IP_LIMIT:
                return None, "تم تجاوز الحد المسموح به لطلبات رمز التحقق من هذا العنوان. يرجى المحاولة بعد 15 دقيقة."
            cls._increment_rate_counter(ip_key, cls.OTP_RATE_WINDOW_SECONDS)

        clean_num = cls.clean_phone(phone)
        if len(clean_num) < 9:
            return None, "رقم الهاتف غير صحيح. يرجى إدخال رقم هاتف مكون من 9 أرقام على الأقل."

        phone_id = clean_num[-9:]

        lock_key = f"client_portal:otp_lock:{phone_id}"
        if cache.get(lock_key):
            return None, "تم قفل طلبات التحقق لهذا الرقم مؤقتاً بسبب محاولات خاطئة متكررة. يرجى المحاولة بعد 15 دقيقة."

        phone_key = f"client_portal:otp_req:phone:{phone_id}"
        if (cache.get(phone_key) or 0) >= cls.OTP_REQUEST_PHONE_LIMIT:
            return None, "تم تجاوز الحد الأقصى لطلب رموز التحقق لهذا الرقم. يرجى الانتظار 15 دقيقة والمحاولة مجدداً."
        cls._increment_rate_counter(phone_key, cls.OTP_RATE_WINDOW_SECONDS)

        account = cls.get_or_create_client_account(phone)
        if not account:
            return None, "رقم الهاتف غير مسجل كعميل في النظام. يرجى التواصل مع إدارة المبيعات."

        otp = ClientOTP.generate_otp(phone=account.phone, validity_minutes=5)

        # Attempt sending OTP via WhatsApp service if available
        try:
            from apps.whatsapp.services import WhatsAppService
            msg_text = f"رمز الدخول الخاص بك لبوابة المشترين في عقاري هو: *{otp.code}*\nصالح لمدة 5 دقائق. يرجى عدم مشاركته مع أحد."
            WhatsAppService.send_direct_message(account.phone, msg_text)
        except Exception as e:
            logger.info(f"WhatsApp OTP dispatch bypassed/failed: {e}")

        return otp, None

    @classmethod
    def verify_otp(cls, phone, code, ip_address=None):
        """
        التحقق من صحة رمز الـ OTP بمقارنة آمنة زمنياً مع قفل ضد التخمين (Brute-Force Lockout).
        """
        clean_num = cls.clean_phone(phone)
        if len(clean_num) < 9:
            return None, "رقم الهاتف غير صحيح."

        phone_id = clean_num[-9:]
        lock_key = f"client_portal:otp_lock:{phone_id}"
        fail_key = f"client_portal:otp_fail:phone:{phone_id}"
        ip_fail_key = f"client_portal:otp_fail:ip:{ip_address}" if ip_address else None

        if cache.get(lock_key):
            return None, "تم قفل التحقق مؤقتاً بسبب محاولات خاطئة متكررة. يرجى المحاولة بعد 15 دقيقة."

        if ip_fail_key and (cache.get(ip_fail_key) or 0) >= cls.OTP_IP_VERIFY_FAIL_LIMIT:
            return None, "تم تجاوز الحد المسموح به لمحاولات التحقق من هذا العنوان. يرجى المحاولة بعد 15 دقيقة."

        account = cls.get_or_create_client_account(phone)
        if not account:
            return None, "رقم الهاتف غير مسجل."

        latest_otp = ClientOTP.objects.filter(
            Q(phone=account.phone) | Q(phone__endswith=phone_id),
            is_used=False
        ).order_by('-created_at').first()

        submitted_code = str(code or '').strip()

        if not latest_otp:
            fail_count = cls._increment_rate_counter(fail_key, cls.OTP_LOCKOUT_SECONDS)
            if ip_fail_key:
                cls._increment_rate_counter(ip_fail_key, cls.OTP_LOCKOUT_SECONDS)
            if fail_count >= cls.OTP_MAX_VERIFY_ATTEMPTS:
                cache.set(lock_key, True, timeout=cls.OTP_LOCKOUT_SECONDS)
                return None, "تم تجاوز الحد الأقصى لمحاولات الإدخال الخاطئة. تم القفل مؤقتاً لمدة 15 دقيقة."
            return None, "رمز التحقق غير صحيح أو منتهي الصلاحية."

        if timezone.now() > latest_otp.expires_at:
            latest_otp.is_used = True
            latest_otp.save(update_fields=['is_used'])
            return None, "انتهت صلاحية رمز التحقق، يرجى طلب رمز جديد."

        if latest_otp.attempts >= cls.OTP_MAX_VERIFY_ATTEMPTS:
            ClientOTP.objects.filter(
                Q(phone=account.phone) | Q(phone__endswith=phone_id),
                is_used=False
            ).update(is_used=True)
            cache.set(lock_key, True, timeout=cls.OTP_LOCKOUT_SECONDS)
            return None, "تم تجاوز الحد الأقصى لمحاولات الإدخال الخاطئة. تم القفل مؤقتاً لمدة 15 دقيقة."

        if not hmac.compare_digest(str(latest_otp.code), submitted_code):
            latest_otp.attempts += 1
            fail_count = cls._increment_rate_counter(fail_key, cls.OTP_LOCKOUT_SECONDS)
            if ip_fail_key:
                cls._increment_rate_counter(ip_fail_key, cls.OTP_LOCKOUT_SECONDS)

            if latest_otp.attempts >= cls.OTP_MAX_VERIFY_ATTEMPTS or fail_count >= cls.OTP_MAX_VERIFY_ATTEMPTS:
                ClientOTP.objects.filter(
                    Q(phone=account.phone) | Q(phone__endswith=phone_id),
                    is_used=False
                ).update(is_used=True)
                cache.set(lock_key, True, timeout=cls.OTP_LOCKOUT_SECONDS)
                return None, "تم تجاوز الحد الأقصى لمحاولات الإدخال الخاطئة. تم القفل مؤقتاً لمدة 15 دقيقة."

            latest_otp.save(update_fields=['attempts'])
            return None, "رمز التحقق غير صحيح."

        # Mark OTP as used and clear failure/lockout counters
        latest_otp.is_used = True
        latest_otp.save(update_fields=['is_used'])
        cache.delete(fail_key)
        cache.delete(lock_key)

        # Update last login on account
        account.last_login = timezone.now()
        account.save(update_fields=['last_login'])

        return account, None

    @staticmethod
    def login_client_session(request, client_account):
        """تسجيل الدخول في جلسة الويب الخاصة بالبوابة مع تدوير مفتاح الجلسة لمنع Session Fixation"""
        request.session.cycle_key()
        request.session['client_account_id'] = client_account.id
        request.session['client_phone'] = client_account.phone
        request.session['client_name'] = client_account.full_name
        request.session.modified = True

    @staticmethod
    def logout_client_session(request):
        """تسجيل خروج المشتري ومسح الجلسة"""
        request.session.pop('client_account_id', None)
        request.session.pop('client_phone', None)
        request.session.pop('client_name', None)
        request.session.modified = True


class HandoverService:
    """خدمات إدارة جلسات الاستلام والمعاينة وبنود الملاحظات الفنية (Snags)"""

    @staticmethod
    def get_or_create_session(invoice):
        """جلب أو إنشاء جلسة استلام للفاتورة / الوحدة المتعاقد عليها"""
        session, created = HandoverSession.objects.get_or_create(
            invoice=invoice,
            defaults={
                'status': 'scheduled',
                'scheduled_date': timezone.now() + timezone.timedelta(days=7),
            }
        )
        return session

    @staticmethod
    def add_snag_item(session, category, location, description, photo=None):
        """إضافة ملاحظة فنية جديدة أثناء المعاينة"""
        snag = SnagItem.objects.create(
            session=session,
            category=category,
            location=location,
            description=description,
            photo=photo,
            status='open'
        )
        # Update session status to snagging_pending if it was scheduled/in_inspection
        if session.status in ['scheduled', 'in_inspection']:
            session.status = 'snagging_pending'
            session.save(update_fields=['status'])
        return snag

    @staticmethod
    def resolve_snag_item(snag_item, resolution_notes="", resolved_photo=None):
        """اعتماد إصلاح الملاحظة الفنية"""
        snag_item.status = 'resolved'
        snag_item.resolution_notes = resolution_notes
        if resolved_photo:
            snag_item.resolved_photo = resolved_photo
        snag_item.resolved_at = timezone.now()
        snag_item.save()

        # Check if all snags are resolved
        session = snag_item.session
        if session.open_snags_count == 0 and session.status == 'snagging_pending':
            session.status = 'in_inspection'
            session.save(update_fields=['status'])
        return snag_item

    @staticmethod
    def complete_handover(session, signature_image=None, client_notes=""):
        """اعتماد محضر الاستلام النهائي وتوقيع العميل"""
        session.status = 'accepted'
        session.handover_date = timezone.now().date()
        if signature_image:
            session.client_signature = signature_image
        if client_notes:
            session.client_notes = client_notes
        session.save()
        return session


class PostSaleTicketService:
    """خدمات تذاكر وطلبات ما بعد البيع والصيانة والمخالصات"""

    @staticmethod
    def create_ticket(client_account, ticket_type, subject, description, invoice=None, attachment=None, priority='medium'):
        """فتح تذكرة طلب جديدة من المشتري"""
        ticket = PostSaleTicket.objects.create(
            client_account=client_account,
            invoice=invoice,
            ticket_type=ticket_type,
            subject=subject,
            description=description,
            attachment=attachment,
            priority=priority,
            status='open'
        )
        return ticket

    @staticmethod
    def add_comment(ticket, message, attachment=None, author_user=None, author_client=None, is_internal_note=False):
        """إضافة رد أو محادثة على التذكرة"""
        comment = TicketComment.objects.create(
            ticket=ticket,
            message=message,
            attachment=attachment,
            author_user=author_user,
            author_client=author_client,
            is_internal_note=is_internal_note
        )

        # Update ticket status based on respondent
        if author_user and not is_internal_note:
            ticket.status = 'waiting_client'
            ticket.save(update_fields=['status', 'updated_at'])
        elif author_client:
            ticket.status = 'in_progress'
            ticket.save(update_fields=['status', 'updated_at'])

        return comment


class ConstructionService:
    """خدمات نشر وإدارة التحديثات والمراحل الإنشائية للمشاريع"""

    @staticmethod
    def get_project_milestones(project, published_only=True):
        """جلب التحديثات الإنشائية لمشروع معين"""
        qs = ConstructionMilestone.objects.filter(project=project)
        if published_only:
            qs = qs.filter(is_published=True)
        return qs.order_by('-milestone_date', '-created_at')

    @staticmethod
    def create_milestone(project, title, description, percentage, milestone_date=None, cover_image=None, media_gallery=None, created_by=None):
        """إنشاء ونشر مرحلة إنشائية جديدة"""
        milestone = ConstructionMilestone.objects.create(
            project=project,
            title=title,
            description=description,
            completion_percentage=percentage,
            milestone_date=milestone_date or timezone.now().date(),
            cover_image=cover_image,
            media_gallery=media_gallery or [],
            created_by=created_by,
            is_published=True
        )
        return milestone
