from decimal import Decimal
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.core.paginator import Paginator
from django.db.models import Sum, Count, Q
from django.utils import timezone
from .models import Cheque, ChequePortfolio, ChequeActionLog
from .forms import (
    ChequeBatchGenerateForm, ChequeForm, ChequePortfolioForm,
    ChequeCollectForm, ChequeBounceForm, ChequeReplaceForm
)
from .services import ChequeBatchService, ChequePortfolioService, ChequeLifecycleService
from apps.payments.models import Invoice, Installment
from apps.projects.models import Project
from apps.settings_app.decorators import require_module


@login_required
@require_module('cheques')
def cheques_dashboard_view(request):
    """لوحة مؤشرات الشيكات والتحصيل المالي"""
    today = timezone.now().date()
    next_7_days = today + timedelta(days=7)
    next_30_days = today + timedelta(days=30)

    # Status aggregations
    in_safe_agg = Cheque.objects.filter(status='in_safe').aggregate(c=Count('id'), s=Sum('amount'))
    in_portfolio_agg = Cheque.objects.filter(status='in_portfolio').aggregate(c=Count('id'), s=Sum('amount'))
    collected_agg = Cheque.objects.filter(status='collected').aggregate(c=Count('id'), s=Sum('amount'))
    bounced_agg = Cheque.objects.filter(status='bounced').aggregate(c=Count('id'), s=Sum('amount'))

    # Due date alerts
    due_7_days = Cheque.objects.filter(
        status__in=['in_safe', 'in_portfolio'],
        due_date__gte=today,
        due_date__lte=next_7_days
    ).select_related('lead', 'invoice', 'portfolio').order_by('due_date')

    due_30_days_agg = Cheque.objects.filter(
        status__in=['in_safe', 'in_portfolio'],
        due_date__gte=today,
        due_date__lte=next_30_days
    ).aggregate(c=Count('id'), s=Sum('amount'))

    overdue_uncollected = Cheque.objects.filter(
        status__in=['in_safe', 'in_portfolio'],
        due_date__lt=today
    ).select_related('lead', 'invoice').order_by('due_date')

    bounced_urgent = Cheque.objects.filter(
        status='bounced'
    ).select_related('lead', 'invoice').order_by('-bounce_date', '-id')[:10]

    # Active portfolios
    active_portfolios = ChequePortfolio.objects.filter(
        status__in=['sent_to_bank', 'partially_collected']
    ).order_by('-submission_date')[:5]

    metrics = {
        'in_safe_count': in_safe_agg['c'] or 0,
        'in_safe_sum': in_safe_agg['s'] or Decimal('0'),
        'in_portfolio_count': in_portfolio_agg['c'] or 0,
        'in_portfolio_sum': in_portfolio_agg['s'] or Decimal('0'),
        'collected_count': collected_agg['c'] or 0,
        'collected_sum': collected_agg['s'] or Decimal('0'),
        'bounced_count': bounced_agg['c'] or 0,
        'bounced_sum': bounced_agg['s'] or Decimal('0'),
        'due_7_count': due_7_days.count(),
        'due_7_sum': due_7_days.aggregate(s=Sum('amount'))['s'] or Decimal('0'),
        'due_30_count': due_30_days_agg['c'] or 0,
        'due_30_sum': due_30_days_agg['s'] or Decimal('0'),
        'overdue_count': overdue_uncollected.count(),
        'overdue_sum': overdue_uncollected.aggregate(s=Sum('amount'))['s'] or Decimal('0'),
    }

    context = {
        'page_title': 'لوحة متابعة الشيكات وحوافظ الإيداع',
        'metrics': metrics,
        'due_7_days': due_7_days[:10],
        'overdue_uncollected': overdue_uncollected[:10],
        'bounced_urgent': bounced_urgent,
        'active_portfolios': active_portfolios,
    }
    return render(request, 'cheques/dashboard.html', context)


@login_required
@require_module('cheques')
def cheques_list_view(request):
    """جدول الشيكات العام مع الفلاتر وعمليات التحديد الجماعي"""
    cheques_qs = Cheque.objects.select_related('lead', 'invoice', 'invoice__unit', 'invoice__unit__project', 'portfolio', 'installment').all()

    # Search
    search_q = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()
    bank_filter = request.GET.get('bank', '').strip()
    project_filter = request.GET.get('project', '').strip()
    from_date = request.GET.get('from_date', '').strip()
    to_date = request.GET.get('to_date', '').strip()

    if search_q:
        cheques_qs = cheques_qs.filter(
            Q(cheque_number__icontains=search_q) |
            Q(drawer_name__icontains=search_q) |
            Q(lead__full_name__icontains=search_q) |
            Q(lead__phone__icontains=search_q) |
            Q(invoice__invoice_number__icontains=search_q) |
            Q(bank_name__icontains=search_q)
        )

    if status_filter:
        cheques_qs = cheques_qs.filter(status=status_filter)

    if bank_filter:
        cheques_qs = cheques_qs.filter(bank_name__icontains=bank_filter)

    if project_filter:
        cheques_qs = cheques_qs.filter(invoice__unit__project_id=project_filter)

    if from_date:
        cheques_qs = cheques_qs.filter(due_date__gte=from_date)

    if to_date:
        cheques_qs = cheques_qs.filter(due_date__lte=to_date)

    # Distinct Banks for Filter Dropdown
    bank_names = Cheque.objects.values_list('bank_name', flat=True).distinct()
    projects = Project.objects.filter(is_active=True).order_by('name')

    # Total Sum of filtered cheques
    filtered_total = cheques_qs.aggregate(s=Sum('amount'))['s'] or Decimal('0')

    paginator = Paginator(cheques_qs, 25)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    context = {
        'page_title': 'سجل الشيكات العام',
        'cheques': page_obj,
        'search_q': search_q,
        'status_filter': status_filter,
        'bank_filter': bank_filter,
        'project_filter': project_filter,
        'from_date': from_date,
        'to_date': to_date,
        'bank_names': bank_names,
        'projects': projects,
        'filtered_total': filtered_total,
    }
    return render(request, 'cheques/cheques_list.html', context)


@login_required
def cheque_detail_view(request, pk):
    """بروفايل وتفاصيل وسجل حركات الشيك"""
    cheque = get_object_or_404(
        Cheque.objects.select_related('lead', 'invoice', 'invoice__unit', 'installment', 'portfolio', 'replacement_cheque'),
        pk=pk
    )
    action_logs = cheque.action_logs.select_related('performed_by').all()

    collect_form = ChequeCollectForm()
    bounce_form = ChequeBounceForm()
    replace_form = ChequeReplaceForm(initial={
        'new_bank_name': cheque.bank_name,
        'new_branch': cheque.branch,
        'new_drawer_name': cheque.drawer_name,
        'new_due_date': cheque.due_date,
    })

    context = {
        'page_title': f'تفاصيل شيك رقم {cheque.cheque_number}',
        'cheque': cheque,
        'action_logs': action_logs,
        'collect_form': collect_form,
        'bounce_form': bounce_form,
        'replace_form': replace_form,
    }
    return render(request, 'cheques/cheque_detail.html', context)


@login_required
def cheque_create_view(request):
    """إضافة شيك فردي يدوي"""
    if request.method == 'POST':
        form = ChequeForm(request.POST, request.FILES)
        if form.is_valid():
            cheque = form.save(commit=False)
            cheque.lead = cheque.invoice.lead
            cheque.created_by = request.user
            cheque.save()
            ChequeActionLog.objects.create(
                cheque=cheque,
                action='created',
                performed_by=request.user,
                notes='إضافة شيك يدوي'
            )
            messages.success(request, f'تمت إضافة الشيك رقم {cheque.cheque_number} بنجاح.')
            return redirect('cheque_detail', pk=cheque.pk)
    else:
        initial = {}
        if request.GET.get('invoice'):
            initial['invoice'] = request.GET.get('invoice')
        if request.GET.get('installment'):
            initial['installment'] = request.GET.get('installment')
            inst = Installment.objects.filter(pk=request.GET.get('installment')).first()
            if inst:
                initial['amount'] = inst.amount - inst.paid_amount
                initial['due_date'] = inst.due_date
                initial['drawer_name'] = inst.invoice.lead.full_name
        form = ChequeForm(initial=initial)

    context = {
        'page_title': 'إضافة شيك جديد',
        'form': form,
        'is_edit': False,
    }
    return render(request, 'cheques/cheque_form.html', context)


@login_required
def cheque_update_view(request, pk):
    """تعديل بيانات الشيك"""
    cheque = get_object_or_404(Cheque, pk=pk)
    if request.method == 'POST':
        form = ChequeForm(request.POST, request.FILES, instance=cheque)
        if form.is_valid():
            form.save()
            ChequeActionLog.objects.create(
                cheque=cheque,
                action='edited',
                performed_by=request.user,
                notes='تعديل بيانات الشيك'
            )
            messages.success(request, 'تم تحديث بيانات الشيك بنجاح.')
            return redirect('cheque_detail', pk=cheque.pk)
    else:
        form = ChequeForm(instance=cheque)

    context = {
        'page_title': f'تعديل شيك رقم {cheque.cheque_number}',
        'form': form,
        'cheque': cheque,
        'is_edit': True,
    }
    return render(request, 'cheques/cheque_form.html', context)


@login_required
def cheque_delete_view(request, pk):
    """حذف شيك"""
    cheque = get_object_or_404(Cheque, pk=pk)
    if request.method == 'POST':
        inv_pk = cheque.invoice.pk
        cheque.delete()
        messages.success(request, 'تم حذف الشيك بنجاح.')
        return redirect('invoice_detail', pk=inv_pk)
    return redirect('cheque_detail', pk=pk)


@login_required
def portfolio_list_view(request):
    """قائمة حوافظ الشيكات البنكية"""
    portfolios_qs = ChequePortfolio.objects.select_related('delivered_by', 'created_by').all()

    # Metrics
    total_portfolios = portfolios_qs.count()
    active_count = portfolios_qs.filter(status__in=['sent_to_bank', 'partially_collected']).count()
    fully_collected_count = portfolios_qs.filter(status='fully_collected').count()
    total_portfolios_amount = portfolios_qs.aggregate(s=Sum('total_amount'))['s'] or Decimal('0')

    paginator = Paginator(portfolios_qs, 20)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    context = {
        'page_title': 'حوافظ إيداع الشيكات البنكية',
        'portfolios': page_obj,
        'total_portfolios': total_portfolios,
        'active_count': active_count,
        'fully_collected_count': fully_collected_count,
        'total_portfolios_amount': total_portfolios_amount,
    }
    return render(request, 'cheques/portfolios_list.html', context)


@login_required
def portfolio_detail_view(request, pk):
    """تفاصيل الحافظة البنكية وإدارتها"""
    portfolio = get_object_or_404(
        ChequePortfolio.objects.select_related('delivered_by', 'created_by'),
        pk=pk
    )
    cheques = portfolio.cheques.select_related('lead', 'invoice', 'installment').all()

    context = {
        'page_title': f'تفاصيل الحافظة: {portfolio.portfolio_number}',
        'portfolio': portfolio,
        'cheques': cheques,
    }
    return render(request, 'cheques/portfolio_detail.html', context)


@login_required
def portfolio_create_view(request):
    """إنشاء حافظة إيداع بنكية جديدة واختيار الشيكات من الخزينة"""
    selected_ids = request.GET.getlist('selected_cheques') or request.POST.getlist('selected_cheques')
    
    if request.method == 'POST' and 'create_portfolio' in request.POST:
        form = ChequePortfolioForm(request.POST, request.FILES)
        cheque_ids = request.POST.getlist('cheques_to_include')
        if not cheque_ids:
            messages.error(request, 'يجب اختيار شيك واحد على الأقل لإضافته للحافظة.')
        elif form.is_valid():
            try:
                portfolio = ChequePortfolioService.create_portfolio(
                    cheque_ids=cheque_ids,
                    depositing_bank=form.cleaned_data['depositing_bank'],
                    bank_account_number=form.cleaned_data['bank_account_number'],
                    submission_date=form.cleaned_data['submission_date'],
                    delivered_by=form.cleaned_data['delivered_by'],
                    bank_receiver_name=form.cleaned_data['bank_receiver_name'],
                    notes=form.cleaned_data['notes'],
                    user=request.user
                )
                if form.cleaned_data.get('bank_slip_attachment'):
                    portfolio.bank_slip_attachment = form.cleaned_data['bank_slip_attachment']
                    portfolio.save(update_fields=['bank_slip_attachment'])

                messages.success(request, f'تم إنشاء الحافظة رقم {portfolio.portfolio_number} بنجاح وتسليمها للبنك.')
                return redirect('portfolio_detail', pk=portfolio.pk)
            except Exception as e:
                messages.error(request, f'حدث خطأ: {str(e)}')
    else:
        form = ChequePortfolioForm(initial={'submission_date': timezone.now().date(), 'delivered_by': request.user})

    # Available cheques in safe
    safe_cheques = Cheque.objects.filter(status='in_safe').select_related('lead', 'invoice').order_by('due_date')

    context = {
        'page_title': 'إنشاء حافظة إيداع شيكات بنكية',
        'form': form,
        'safe_cheques': safe_cheques,
        'preselected_ids': [int(i) for i in selected_ids if i.isdigit()],
    }
    return render(request, 'cheques/portfolio_form.html', context)


@login_required
def portfolio_print_view(request, pk):
    """طباعة حافظة الشيكات البنكية الرسمية (Printable Bank Deposit Slip)"""
    portfolio = get_object_or_404(
        ChequePortfolio.objects.select_related('delivered_by', 'created_by'),
        pk=pk
    )
    cheques = portfolio.cheques.select_related('lead', 'invoice').order_by('due_date')

    context = {
        'portfolio': portfolio,
        'cheques': cheques,
        'today': timezone.now(),
    }
    return render(request, 'cheques/portfolio_print.html', context)


@login_required
def cheque_batch_generate_view(request, invoice_pk):
    """توليد دفتر شيكات متسلسل للأقساط من صفحة العقد مع إمكانية التحديد اليدوي للأقساط"""
    invoice = get_object_or_404(Invoice.objects.select_related('lead'), pk=invoice_pk)
    unpaid_installments = invoice.installments.filter(
        status__in=['pending', 'partial', 'overdue']
    ).exclude(
        cheques__status__in=['in_safe', 'in_portfolio', 'collected']
    ).order_by('installment_number')

    if request.method == 'POST':
        form = ChequeBatchGenerateForm(request.POST)
        selected_installment_ids = request.POST.getlist('selected_installments')

        if not selected_installment_ids:
            messages.error(request, 'يرجى تحديد قسط واحد على الأقل لتوليد الشيك له.')
        elif form.is_valid():
            created = ChequeBatchService.generate_cheques_from_invoice(
                invoice=invoice,
                starting_number=form.cleaned_data['starting_number'],
                bank_name=form.cleaned_data['bank_name'],
                branch=form.cleaned_data['branch'],
                drawer_name=form.cleaned_data['drawer_name'],
                drawer_account_no=form.cleaned_data['drawer_account_no'],
                user=request.user,
                installment_ids=selected_installment_ids
            )
            if created:
                messages.success(request, f'تم بنجاح توليد {len(created)} شيك وربطها بالأقساط المحددة.')
                return redirect('invoice_detail', pk=invoice.pk)
            else:
                messages.warning(request, 'لم يتم توليد أي شيكات لأن الأقساط المحددة مرتبطة بشيكات بالفعل أو مسددة.')
    else:
        form = ChequeBatchGenerateForm(initial={
            'drawer_name': invoice.lead.full_name
        })

    context = {
        'page_title': f'توليد شيكات الأقساط - العقد {invoice.invoice_number}',
        'invoice': invoice,
        'form': form,
        'unpaid_installments': unpaid_installments,
    }
    return render(request, 'cheques/batch_generate_form.html', context)


# ─── AJAX Actions ─────────────────────────────────────────────────────────────

@login_required
def cheque_collect_ajax(request, pk):
    """تحصيل وصرف الشيك عبر AJAX"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required'}, status=405)

    cheque = get_object_or_404(Cheque, pk=pk)
    collection_date_str = request.POST.get('collection_date')
    notes = request.POST.get('notes', '')

    collection_date = None
    if collection_date_str:
        from django.utils.dateparse import parse_date
        collection_date = parse_date(collection_date_str)

    cheque = ChequeLifecycleService.collect_cheque(
        cheque=cheque,
        collection_date=collection_date,
        user=request.user,
        notes=notes
    )

    return JsonResponse({
        'success': True,
        'message': f'تم تحصيل وصرف الشيك رقم {cheque.cheque_number} وسداد القسط بالعقد بنجاح.',
        'status': cheque.get_status_display(),
        'collection_date': str(cheque.collection_date)
    })


@login_required
def cheque_bounce_ajax(request, pk):
    """تسجيل ارتداد الشيك عبر AJAX"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required'}, status=405)

    cheque = get_object_or_404(Cheque, pk=pk)
    bounce_reason = request.POST.get('bounce_reason', 'عدم كفاية الرصيد')
    bounce_date_str = request.POST.get('bounce_date')
    notes = request.POST.get('notes', '')

    bounce_date = None
    if bounce_date_str:
        from django.utils.dateparse import parse_date
        bounce_date = parse_date(bounce_date_str)

    cheque = ChequeLifecycleService.bounce_cheque(
        cheque=cheque,
        bounce_reason=bounce_reason,
        bounce_date=bounce_date,
        user=request.user,
        notes=notes
    )

    return JsonResponse({
        'success': True,
        'message': f'تم تسجيل ارتداد الشيك رقم {cheque.cheque_number} وتنبيه فريق التحصيل والمبيعات.',
        'status': cheque.get_status_display()
    })


@login_required
def cheque_replace_ajax(request, pk):
    """استبدال الشيك بشيك جديد عبر AJAX"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required'}, status=405)

    old_cheque = get_object_or_404(Cheque, pk=pk)
    new_cheque_no = request.POST.get('new_cheque_number')
    new_bank = request.POST.get('new_bank_name')
    new_branch = request.POST.get('new_branch', '')
    new_drawer = request.POST.get('new_drawer_name', '')
    new_due_date_str = request.POST.get('new_due_date')
    notes = request.POST.get('notes', '')

    if not new_cheque_no or not new_bank:
        return JsonResponse({'success': False, 'error': 'يرجى إدخال رقم الشيك الجديد واسم البنك.'}, status=400)

    from django.utils.dateparse import parse_date
    new_due_date = parse_date(new_due_date_str) if new_due_date_str else None

    new_chq = ChequeLifecycleService.replace_cheque(
        old_cheque=old_cheque,
        new_cheque_number=new_cheque_no,
        new_bank_name=new_bank,
        new_branch=new_branch,
        new_drawer_name=new_drawer,
        new_due_date=new_due_date,
        user=request.user,
        notes=notes
    )

    return JsonResponse({
        'success': True,
        'message': f'تم استبدال الشيك بنجاح وإنشاء الشيك البديل رقم {new_chq.cheque_number}.',
        'new_cheque_id': new_chq.pk
    })


@login_required
def cheque_return_ajax(request, pk):
    """إرجاع الشيك للعميل عبر AJAX"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required'}, status=405)

    cheque = get_object_or_404(Cheque, pk=pk)
    reason = request.POST.get('reason', 'سداد نقدي بديل')

    cheque = ChequeLifecycleService.return_cheque_to_client(
        cheque=cheque,
        reason=reason,
        user=request.user
    )

    return JsonResponse({
        'success': True,
        'message': f'تم تسجيل إرجاع الشيك رقم {cheque.cheque_number} للعميل بنجاح.',
        'status': cheque.get_status_display()
    })
