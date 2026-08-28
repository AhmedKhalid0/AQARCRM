"""
AQAR CRM - Client Portal & Post-Sales Domain Services
High-performance business logic for client authentication, financial ledger,
construction progress, digital snagging & inspection, and post-sales ticketing.
"""
import logging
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

    @staticmethod
    def clean_phone(phone):
        """تنظيف وتوحيد صيغة رقم الهاتف"""
        if not phone:
            return ""
        return phone.strip().replace(' ', '').replace('-', '').replace('+', '')

    @classmethod
    def find_lead_by_phone(cls, phone):
        """البحث عن العميل برقم الهاتف (بمختلف الصيغ)"""
        clean_num = cls.clean_phone(phone)
        if not clean_num:
            return None

        # Look for exact or endswith match
        lead = Lead.objects.filter(
            Q(phone__endswith=clean_num[-9:]) | Q(phone=phone)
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
    def send_login_otp(cls, phone):
        """
        توليد وإرسال رمز التحقق OTP لرقم هاتف المشتري.
        يرجع كائن ClientOTP أو None في حال عدم وجود العميل.
        """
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
    def verify_otp(cls, phone, code):
        """
        التحقق من صحة رمز الـ OTP وإرجاع حساب المشتري.
        """
        clean_num = cls.clean_phone(phone)
        account = cls.get_or_create_client_account(phone)
        if not account:
            return None, "رقم الهاتف غير مسجل."

        otp = ClientOTP.objects.filter(
            Q(phone=account.phone) | Q(phone__endswith=clean_num[-9:]),
            code=code.strip(),
            is_used=False
        ).first()

        if not otp:
            # Increment attempts on latest OTP
            latest_otp = ClientOTP.objects.filter(phone=account.phone, is_used=False).first()
            if latest_otp:
                latest_otp.attempts += 1
                latest_otp.save()
            return None, "رمز التحقق غير صحيح."

        if not otp.is_valid:
            return None, "انتهت صلاحية رمز التحقق، يرجى طلب رمز جديد."

        # Mark OTP as used
        otp.is_used = True
        otp.save()

        # Update last login on account
        account.last_login = timezone.now()
        account.save(update_fields=['last_login'])

        return account, None

    @staticmethod
    def login_client_session(request, client_account):
        """تسجيل الدخول في جلسة الويب الخاصة بالبوابة"""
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
