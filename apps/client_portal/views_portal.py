"""
AQAR CRM - Client Portal Public Views
Dedicated Buyer Self-Service Experience
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum
from apps.client_portal.models import (
    ClientAccount, ConstructionMilestone, HandoverSession, SnagItem, PostSaleTicket, TicketComment
)
from apps.client_portal.services import (
    ClientAuthService, HandoverService, PostSaleTicketService, ConstructionService
)
from apps.client_portal.forms import (
    ClientLoginForm, ClientVerifyOTPForm, SnagItemForm, PostSaleTicketForm, TicketCommentForm
)
from apps.client_portal.decorators import client_login_required
from apps.payments.models import Invoice


def _get_client_ip(request):
    """Extract client IP address from REMOTE_ADDR for OTP rate limiting."""
    return request.META.get('REMOTE_ADDR', '')


def portal_login_view(request):
    """شاشة طلب تسجيل الدخول برقم الهاتف"""
    if request.session.get('client_account_id'):
        return redirect('client_portal:portal_dashboard')

    if request.method == 'POST':
        form = ClientLoginForm(request.POST)
        if form.is_valid():
            phone = form.cleaned_data['phone']
            otp, error = ClientAuthService.send_login_otp(phone, ip_address=_get_client_ip(request))
            if error:
                messages.error(request, error)
            else:
                request.session['pending_otp_phone'] = phone
                messages.success(request, f"تم إرسال رمز التحقق إلى الرقم {phone}")
                return redirect('client_portal:portal_verify_otp')
    else:
        initial_phone = request.GET.get('phone', '')
        form = ClientLoginForm(initial={'phone': initial_phone})

    return render(request, 'client_portal/login.html', {'form': form})


def portal_verify_otp_view(request):
    """شاشة إدخال والتحقق من رمز OTP"""
    phone = request.session.get('pending_otp_phone')
    if not phone:
        return redirect('client_portal:portal_login')

    if request.method == 'POST':
        form = ClientVerifyOTPForm(request.POST)
        if form.is_valid():
            code = form.cleaned_data['code']
            account, error = ClientAuthService.verify_otp(phone, code, ip_address=_get_client_ip(request))
            if error:
                messages.error(request, error)
            else:
                ClientAuthService.login_client_session(request, account)
                request.session.pop('pending_otp_phone', None)
                messages.success(request, f"مرحباً بك {account.full_name} في بوابة المشترين.")
                return redirect('client_portal:portal_dashboard')
    else:
        form = ClientVerifyOTPForm(initial={'phone': phone})

    return render(request, 'client_portal/verify_otp.html', {
        'form': form,
        'phone': phone
    })


def portal_logout_view(request):
    """تسجيل خروج المشتري"""
    ClientAuthService.logout_client_session(request)
    messages.info(request, "تم تسجيل الخروج بنجاح.")
    return redirect('client_portal:portal_login')


@client_login_required
def portal_dashboard_view(request):
    """لوحة تحكم المشتري الرئيسية وملخص المحفظة العقارية"""
    client = request.client_account
    invoices = client.get_invoices()

    # Calculate portfolio financial metrics
    total_purchased = 0
    total_paid = 0
    total_remaining = 0
    next_installment = None

    for inv in invoices:
        total_purchased += inv.total_amount or 0
        total_paid += inv.paid_amount or 0
        total_remaining += inv.remaining_amount or 0

        # Find earliest upcoming unpaid installment
        unpaid = inv.installments.filter(status__in=['pending', 'due', 'overdue']).order_by('due_date').first()
        if unpaid:
            if next_installment is None or unpaid.due_date < next_installment.due_date:
                next_installment = unpaid

    overall_progress = round((total_paid / total_purchased * 100), 1) if total_purchased > 0 else 0

    # Projects of this client
    project_ids = invoices.values_list('unit__project_id', flat=True).distinct()
    latest_milestones = ConstructionMilestone.objects.filter(
        project_id__in=project_ids,
        is_published=True
    ).select_related('project')[:4]

    # Active Tickets
    active_tickets = client.tickets.exclude(status='closed').order_by('-created_at')[:3]

    context = {
        'client': client,
        'invoices': invoices,
        'total_purchased': total_purchased,
        'total_paid': total_paid,
        'total_remaining': total_remaining,
        'overall_progress': overall_progress,
        'next_installment': next_installment,
        'latest_milestones': latest_milestones,
        'active_tickets': active_tickets,
    }
    return render(request, 'client_portal/dashboard.html', context)


@client_login_required
def portal_invoice_detail_view(request, invoice_number):
    """كشف الحساب المالي وجدول الأقساط والشيكات لوحدة محددة"""
    client = request.client_account
    invoice = get_object_or_404(Invoice, invoice_number=invoice_number, lead=client.lead)

    installments = invoice.installments.all().order_by('installment_number')
    payments = installments.filter(status='paid')
    cheques = getattr(invoice, 'cheques', None)
    cheques_list = cheques.all().order_by('due_date') if cheques else []

    # Handover session status
    handover_session = getattr(invoice, 'handover_session', None)

    context = {
        'client': client,
        'invoice': invoice,
        'installments': installments,
        'payments': payments,
        'cheques': cheques_list,
        'handover_session': handover_session,
    }
    return render(request, 'client_portal/invoice_detail.html', context)


@client_login_required
def portal_construction_view(request, project_id):
    """استعراض التحديثات ومراحل البناء ومعرض الصور لمشروع الوحدة"""
    client = request.client_account
    
    # Ensure client owns a unit in this project
    has_unit = Invoice.objects.filter(lead=client.lead, unit__project_id=project_id).exists()
    if not has_unit:
        messages.error(request, "ليس لديك وحدات متعاقد عليها في هذا المشروع.")
        return redirect('client_portal:portal_dashboard')

    from apps.projects.models import Project
    project = get_object_or_404(Project, id=project_id)
    milestones = ConstructionService.get_project_milestones(project, published_only=True)

    # Calculate project overall construction progress (from latest milestone or average)
    latest = milestones.first()
    overall_completion = latest.completion_percentage if latest else 0

    context = {
        'client': client,
        'project': project,
        'milestones': milestones,
        'overall_completion': overall_completion,
    }
    return render(request, 'client_portal/construction.html', context)


@client_login_required
def portal_handover_view(request, invoice_number):
    """جلسة الاستلام والمعاينة الميدانية وقائمة الملاحظات (Snags)"""
    client = request.client_account
    invoice = get_object_or_404(Invoice, invoice_number=invoice_number, lead=client.lead)
    session = HandoverService.get_or_create_session(invoice)

    snags = session.snag_items.all().order_by('-created_at')

    # Snag Add Form
    if request.method == 'POST' and 'add_snag' in request.POST:
        snag_form = SnagItemForm(request.POST, request.FILES)
        if snag_form.is_valid():
            snag = snag_form.save(commit=False)
            snag.session = session
            snag.status = 'open'
            snag.save()
            messages.success(request, "تم تسجيل الملاحظة الفنية بنجاح، جاري إرسالها لمهندس الموقع.")
            return redirect('client_portal:portal_handover', invoice_number=invoice_number)
    else:
        snag_form = SnagItemForm()

    # Handover Acceptance / Signing
    if request.method == 'POST' and 'accept_handover' in request.POST:
        client_notes = request.POST.get('client_notes', '')
        signature_file = request.FILES.get('client_signature')
        HandoverService.complete_handover(session, signature_image=signature_file, client_notes=client_notes)
        messages.success(request, "تهانينا! تم اعتماد محضر استلام الوحدة بنجاح.")
        return redirect('client_portal:portal_handover', invoice_number=invoice_number)

    context = {
        'client': client,
        'invoice': invoice,
        'session': session,
        'snags': snags,
        'snag_form': snag_form,
    }
    return render(request, 'client_portal/handover.html', context)


@client_login_required
def portal_tickets_view(request):
    """قائمة تذاكر وطلبات ما بعد البيع وتقديم طلب جديد"""
    client = request.client_account
    tickets = client.tickets.all().order_by('-created_at')

    if request.method == 'POST':
        form = PostSaleTicketForm(request.POST, request.FILES, client_account=client)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.client_account = client
            ticket.status = 'open'
            ticket.save()
            messages.success(request, f"تم فتح التذكرة رقم #{ticket.ticket_number} بنجاح.")
            return redirect('client_portal:portal_ticket_detail', ticket_number=ticket.ticket_number)
    else:
        form = PostSaleTicketForm(client_account=client)

    context = {
        'client': client,
        'tickets': tickets,
        'form': form,
    }
    return render(request, 'client_portal/tickets.html', context)


@client_login_required
def portal_ticket_detail_view(request, ticket_number):
    """تفاصيل التذكرة وسجل المحادثات مع خدمة العملاء"""
    client = request.client_account
    ticket = get_object_or_404(PostSaleTicket, ticket_number=ticket_number, client_account=client)
    comments = ticket.comments.filter(is_internal_note=False).order_by('created_at')

    if request.method == 'POST':
        form = TicketCommentForm(request.POST, request.FILES)
        if form.is_valid():
            PostSaleTicketService.add_comment(
                ticket=ticket,
                message=form.cleaned_data['message'],
                attachment=request.FILES.get('attachment'),
                author_client=client
            )
            messages.success(request, "تم إرسال ردك بنجاح.")
            return redirect('client_portal:portal_ticket_detail', ticket_number=ticket_number)
    else:
        form = TicketCommentForm()

    context = {
        'client': client,
        'ticket': ticket,
        'comments': comments,
        'form': form,
    }
    return render(request, 'client_portal/ticket_detail.html', context)
