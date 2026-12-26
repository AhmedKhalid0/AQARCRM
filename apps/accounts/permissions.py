"""
Custom Permission Classes and Dynamic Module Registry for AQAR CRM
"""
from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from django.http import HttpResponseForbidden
from rest_framework.permissions import BasePermission

# ═════════════════════════════════════════════════════════════════════════════
# 1. CRM MODULES REGISTRY (سجل موديولات وصلاحيات النظام)
# ═════════════════════════════════════════════════════════════════════════════

MODULES_REGISTRY = [
    {
        'id': 'leads',
        'name_ar': 'العملاء المحتملين',
        'name_en': 'Leads Management',
        'icon': 'bi-people-fill',
        'color': '#3b82f6',
        'category': 'sales',
        'description': 'إدارة بيانات العملاء، جهات الاتصال، والمتابعات البيعية',
        'has_scope': True,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض وتصفح العملاء'},
            {'id': 'create', 'name_ar': 'إضافة عميل جديد'},
            {'id': 'edit', 'name_ar': 'تعديل بيانات العميل'},
            {'id': 'delete', 'name_ar': 'حذف العميل'},
            {'id': 'export', 'name_ar': 'تصدير إلى Excel'},
            {'id': 'import', 'name_ar': 'استيراد من Excel'},
            {'id': 'reassign', 'name_ar': 'إعادة تعيين وتوزيع العملاء'},
        ],
    },
    {
        'id': 'pipeline',
        'name_ar': 'مراحل البيع (Kanban)',
        'name_en': 'Sales Pipeline',
        'icon': 'bi-kanban-fill',
        'color': '#8b5cf6',
        'category': 'sales',
        'description': 'لوحة تتبع الصفقات ومراحل البيع التفاعلية',
        'has_scope': True,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض لوحة المراحل'},
            {'id': 'move_stage', 'name_ar': 'نقل العملاء بين المراحل'},
        ],
    },
    {
        'id': 'client_requests',
        'name_ar': 'طلبات العملاء',
        'name_en': 'Client Requests',
        'icon': 'bi-clipboard2-pulse-fill',
        'color': '#06b6d4',
        'category': 'sales',
        'description': 'إدارة وتتبع المتطلبات والمواصفات العقارية المطلوبة من العملاء',
        'has_scope': True,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض الطلبات'},
            {'id': 'create', 'name_ar': 'إضافة طلب جديد'},
            {'id': 'edit', 'name_ar': 'تعديل الطلب'},
            {'id': 'delete', 'name_ar': 'حذف الطلب'},
            {'id': 'close', 'name_ar': 'إغلاق أو إنهاء الطلب'},
        ],
    },
    {
        'id': 'activities',
        'name_ar': 'الأنشطة والمهام والتقويم',
        'name_en': 'Activities & Tasks',
        'icon': 'bi-calendar-check-fill',
        'color': '#10b981',
        'category': 'communications',
        'description': 'سجل المكالمات، الزيارات، المعاينات، والتقويم والمواعيد',
        'has_scope': True,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض سجل الأنشطة والمهام'},
            {'id': 'create', 'name_ar': 'إضافة نشاط / مهمة جديدة'},
            {'id': 'edit', 'name_ar': 'تعديل وإتمام المهام'},
            {'id': 'delete', 'name_ar': 'حذف الأنشطة'},
            {'id': 'calendar', 'name_ar': 'عرض التقويم والمواعيد'},
        ],
    },
    {
        'id': 'whatsapp',
        'name_ar': 'محادثات وقوالب الواتساب',
        'name_en': 'WhatsApp Messages',
        'icon': 'bi-whatsapp',
        'color': '#25d366',
        'category': 'communications',
        'description': 'صندوق رسائل الواتساب وقوالب المراسلة الفورية',
        'has_scope': False,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض صندوق الواتساب'},
            {'id': 'send', 'name_ar': 'إرسال رسائل واتساب'},
            {'id': 'templates', 'name_ar': 'إدارة وتعديل قوالب الواتساب'},
        ],
    },
    {
        'id': 'sms',
        'name_ar': 'بوابة الرسائل (SMS)',
        'name_en': 'SMS Gateway',
        'icon': 'bi-chat-left-text-fill',
        'color': '#3b82f6',
        'category': 'communications',
        'description': 'إرسال الرسائل النصية القصيرة وقواعد الأتمتة',
        'has_scope': False,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض بوابة SMS'},
            {'id': 'send', 'name_ar': 'إرسال حملات ورسائل SMS'},
            {'id': 'automations', 'name_ar': 'إدارة قواعد الأتمتة التلقائية'},
        ],
    },
    {
        'id': 'voip',
        'name_ar': 'السنترال والمكالمات (VoIP)',
        'name_en': 'VoIP & Softphone',
        'icon': 'bi-telephone-fill',
        'color': '#14b8a6',
        'category': 'communications',
        'description': 'السوفت فون الافتراضي، سجل المكالمات والمكالمات الفائتة',
        'has_scope': False,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض سجل المكالمات'},
            {'id': 'call', 'name_ar': 'إجراء واستقبال المكالمات بالسوبر فون'},
            {'id': 'missed_calls', 'name_ar': 'متابعة المكالمات الفائتة'},
        ],
    },
    {
        'id': 'projects',
        'name_ar': 'المشاريع والمخزون العقاري',
        'name_en': 'Projects & Inventory',
        'icon': 'bi-building-fill',
        'color': '#6366f1',
        'category': 'inventory',
        'description': 'دليل المشاريع، مصفوفة الوحدات، الطروحات ونسب التنفيذ والريسيل',
        'has_scope': False,
        'actions': [
            {'id': 'view', 'name_ar': 'تصفح المشاريع والوحدات'},
            {'id': 'create_project', 'name_ar': 'إضافة مشروع جديد'},
            {'id': 'edit_project', 'name_ar': 'تعديل بيانات المشروع'},
            {'id': 'create_unit', 'name_ar': 'إضافة وحدة جديدة / ريسيل'},
            {'id': 'edit_unit', 'name_ar': 'تعديل بيانات الوحدة'},
            {'id': 'delete_unit', 'name_ar': 'حذف الوحدات'},
            {'id': 'manage_launches', 'name_ar': 'إدارة الطروحات ونسب الإنجاز'},
        ],
    },
    {
        'id': 'finance',
        'name_ar': 'المالية والتعاقدات والأقساط',
        'name_en': 'Finance & Contracts',
        'icon': 'bi-cash-stack',
        'color': '#ef4444',
        'category': 'finance',
        'description': 'العقود، الفواتير، جداول الأقساط، الشيكات، وحاسبة الأسعار',
        'has_scope': True,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض العقود والفواتير'},
            {'id': 'create_contract', 'name_ar': 'إنشاء عقد / فاتورة جديدة'},
            {'id': 'edit_contract', 'name_ar': 'تعديل العقود وحالات السداد'},
            {'id': 'collect_installment', 'name_ar': 'تحصيل الأقساط وتسجيل الدفعات'},
            {'id': 'cheques', 'name_ar': 'إدارة الشيكات وحوافظ الإيداع'},
            {'id': 'calculator', 'name_ar': 'استخدام حاسبة الأسعار والأقساط'},
        ],
    },
    {
        'id': 'commissions',
        'name_ar': 'العمولات والمستهدفات (Targets)',
        'name_en': 'Commissions & Targets',
        'icon': 'bi-award-fill',
        'color': '#f59e0b',
        'category': 'finance',
        'description': 'سجل عمولات الصفقات، لوحة الشرف، وتحديد المستهدفات البيعية',
        'has_scope': False,
        'actions': [
            {'id': 'view_own', 'name_ar': 'عرض عمولاتي وتارجتي الخاص'},
            {'id': 'view_all', 'name_ar': 'عرض لوحة العمولات العامة وكل الصفقات'},
            {'id': 'manage', 'name_ar': 'إدارة وتحديد المستهدفات وصرف العمولات'},
        ],
    },
    {
        'id': 'brokers',
        'name_ar': 'شركات البروكرز والوسطاء',
        'name_en': 'Brokers & Partners',
        'icon': 'bi-diagram-3-fill',
        'color': '#0ea5e9',
        'category': 'partners',
        'description': 'دليل شركات الوساطة العقارية، الاتفاقيات، وعمولات البروكرز',
        'has_scope': False,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض دليل شركات البروكرز'},
            {'id': 'create', 'name_ar': 'إضافة شركة بروكر جديدة'},
            {'id': 'edit', 'name_ar': 'تعديل بيانات البروكر'},
            {'id': 'commissions', 'name_ar': 'إدارة ومتابعة عمولات البروكرز'},
        ],
    },
    {
        'id': 'ai_assistant',
        'name_ar': 'الذكاء الاصطناعي والترشيحات',
        'name_en': 'AI Assistant & Recommendations',
        'icon': 'bi-stars',
        'color': '#8b5cf6',
        'category': 'ai',
        'description': 'المساعد الذكي، مطابقة وترشيحات الوحدات، والصياغة البيعية',
        'has_scope': False,
        'actions': [
            {'id': 'chat', 'name_ar': 'استخدام الشات الذكي'},
            {'id': 'recommendations', 'name_ar': 'استخدام ترشيحات الوحدات والمطابقة'},
            {'id': 'pitch', 'name_ar': 'توليد الصيغ البيعية لواتساب عبر AI'},
        ],
    },
    {
        'id': 'reports',
        'name_ar': 'التقارير والإحصائيات المتقدمة',
        'name_en': 'Advanced Reports',
        'icon': 'bi-pie-chart-fill',
        'color': '#a855f7',
        'category': 'management',
        'description': 'لوحات التقارير التحليلية: المبيعات، المالية، المخزون، والأنشطة',
        'has_scope': False,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض لوحة التقارير الرئيسية'},
            {'id': 'sales_reports', 'name_ar': 'تقارير أداء المبيعات والصفقات'},
            {'id': 'financial_reports', 'name_ar': 'التقارير المالية والتحصيلات'},
            {'id': 'inventory_reports', 'name_ar': 'تقارير المخزون وحركة الوحدات'},
            {'id': 'marketing_reports', 'name_ar': 'تقارير عائد التسويق والحملات'},
            {'id': 'activities_reports', 'name_ar': 'تقارير أداء ومتابعات الفريق'},
        ],
    },
    {
        'id': 'audit',
        'name_ar': 'سجل المراجعة والتدقيق (Audit Log)',
        'name_en': 'Audit Log',
        'icon': 'bi-clock-history',
        'color': '#64748b',
        'category': 'management',
        'description': 'سجل تاريخي بكل عمليات الإنشاء والتعديل والحذف في النظام',
        'has_scope': False,
        'actions': [
            {'id': 'view', 'name_ar': 'تصفح سجل العمليات والتعديلات'},
        ],
    },
    {
        'id': 'meta_leads',
        'name_ar': 'إعلانات فيسبوك وميتا (Meta)',
        'name_en': 'Meta Ads Integration',
        'icon': 'bi-meta',
        'color': '#1877f2',
        'category': 'marketing',
        'description': 'ربط صفحات فيسبوك، مزامنة ليدز الإعلانات الفورية، وإحصائيات الحملات',
        'has_scope': False,
        'actions': [
            {'id': 'view', 'name_ar': 'عرض لوحة إعلانات فيسبوك'},
            {'id': 'manage', 'name_ar': 'ربط الصفحات وإدارة الحملات'},
        ],
    },
    {
        'id': 'settings',
        'name_ar': 'إدارة النظام والإعدادات',
        'name_en': 'System Settings & Admin',
        'icon': 'bi-sliders',
        'color': '#f97316',
        'category': 'admin',
        'description': 'إدارة فريق العمل، الأدوار والصلاحيات، إعدادات الشركة، والنسخ الاحتياطي',
        'has_scope': False,
        'actions': [
            {'id': 'view', 'name_ar': 'الدخول لشاشات الإعدادات'},
            {'id': 'manage_users', 'name_ar': 'إدارة المستخدمين وحسابات الموظفين'},
            {'id': 'manage_roles', 'name_ar': 'إدارة المسميات الوظيفية ومصفوفة الصلاحيات'},
            {'id': 'system_settings', 'name_ar': 'تعديل إعدادات النظام العامة'},
            {'id': 'backup', 'name_ar': 'النسخ الاحتياطي واستعادة البيانات'},
        ],
    },
]

MODULES_DICT = {m['id']: m for m in MODULES_REGISTRY}

# ═════════════════════════════════════════════════════════════════════════════
# 2. ROLE PRESETS (القوالب الجاهزة بنقرة واحدة)
# ═════════════════════════════════════════════════════════════════════════════

ROLE_PRESETS = {
    'admin': {
        'name_ar': 'مدير النظام (Full Admin)',
        'description': 'صلاحية وصول كاملة لكافة موديولات وأقسام وإعدادات النظام بدون أي قيود',
        'permissions': {
            'full_access': True,
            'modules': {m['id']: {'enabled': True, 'scope': 'all', **{a['id']: True for a in m['actions']}} for m in MODULES_REGISTRY}
        }
    },
    'sales_agent': {
        'name_ar': 'مسؤول مبيعات (Sales Agent)',
        'description': 'مخصص للبائع: يرى فقط ما يخصه (العملاء، الطلبات، الأنشطة، وعمولاته وتارجته الخاص فقط)',
        'permissions': {
            'full_access': False,
            'modules': {
                'leads': {'enabled': True, 'scope': 'assigned_only', 'view': True, 'create': True, 'edit': True, 'delete': False, 'export': False, 'import': False, 'reassign': False},
                'pipeline': {'enabled': True, 'scope': 'assigned_only', 'view': True, 'move_stage': True},
                'client_requests': {'enabled': True, 'scope': 'assigned_only', 'view': True, 'create': True, 'edit': True, 'delete': False, 'close': True},
                'activities': {'enabled': True, 'scope': 'assigned_only', 'view': True, 'create': True, 'edit': True, 'delete': False, 'calendar': True},
                'whatsapp': {'enabled': True, 'view': True, 'send': True, 'templates': False},
                'sms': {'enabled': False, 'view': False, 'send': False, 'automations': False},
                'voip': {'enabled': True, 'view': True, 'call': True, 'missed_calls': True},
                'projects': {'enabled': True, 'view': True, 'create_project': False, 'edit_project': False, 'create_unit': True, 'edit_unit': False, 'delete_unit': False, 'manage_launches': False},
                'finance': {'enabled': True, 'scope': 'assigned_only', 'view': True, 'create_contract': True, 'edit_contract': False, 'collect_installment': False, 'cheques': False, 'calculator': True},
                'commissions': {'enabled': True, 'view_own': True, 'view_all': False, 'manage': False},
                'brokers': {'enabled': False, 'view': False, 'create': False, 'edit': False, 'commissions': False},
                'ai_assistant': {'enabled': True, 'chat': True, 'recommendations': True, 'pitch': True},
                'reports': {'enabled': False, 'view': False, 'sales_reports': False, 'financial_reports': False, 'inventory_reports': False, 'marketing_reports': False, 'activities_reports': False},
                'audit': {'enabled': False, 'view': False},
                'meta_leads': {'enabled': False, 'view': False, 'manage': False},
                'settings': {'enabled': False, 'view': False, 'manage_users': False, 'manage_roles': False, 'system_settings': False, 'backup': False},
            }
        }
    },
    'accountant': {
        'name_ar': 'محاسب ومسؤول مالي (Accountant / Finance)',
        'description': 'مخصص للمحاسب: يرى فقط العقود، الفواتير، الأقساط، الشيكات، التقارير المالية، والعمولات',
        'permissions': {
            'full_access': False,
            'modules': {
                'leads': {'enabled': False, 'scope': 'assigned_only', 'view': False, 'create': False, 'edit': False, 'delete': False, 'export': False, 'import': False, 'reassign': False},
                'pipeline': {'enabled': False, 'scope': 'assigned_only', 'view': False, 'move_stage': False},
                'client_requests': {'enabled': False, 'scope': 'assigned_only', 'view': False, 'create': False, 'edit': False, 'delete': False, 'close': False},
                'activities': {'enabled': False, 'scope': 'assigned_only', 'view': False, 'create': False, 'edit': False, 'delete': False, 'calendar': False},
                'whatsapp': {'enabled': False, 'view': False, 'send': False, 'templates': False},
                'sms': {'enabled': False, 'view': False, 'send': False, 'automations': False},
                'voip': {'enabled': False, 'view': False, 'call': False, 'missed_calls': False},
                'projects': {'enabled': True, 'view': True, 'create_project': False, 'edit_project': False, 'create_unit': False, 'edit_unit': False, 'delete_unit': False, 'manage_launches': False},
                'finance': {'enabled': True, 'scope': 'all', 'view': True, 'create_contract': True, 'edit_contract': True, 'collect_installment': True, 'cheques': True, 'calculator': True},
                'commissions': {'enabled': True, 'view_own': True, 'view_all': True, 'manage': True},
                'brokers': {'enabled': True, 'view': True, 'create': False, 'edit': False, 'commissions': True},
                'ai_assistant': {'enabled': False, 'chat': False, 'recommendations': False, 'pitch': False},
                'reports': {'enabled': True, 'view': True, 'sales_reports': True, 'financial_reports': True, 'inventory_reports': True, 'marketing_reports': False, 'activities_reports': False},
                'audit': {'enabled': False, 'view': False},
                'meta_leads': {'enabled': False, 'view': False, 'manage': False},
                'settings': {'enabled': False, 'view': False, 'manage_users': False, 'manage_roles': False, 'system_settings': False, 'backup': False},
            }
        }
    },
    'sales_manager': {
        'name_ar': 'مدير مبيعات (Sales Manager)',
        'description': 'مخصص لمدير المبيعات: إشراف كامل على كل العملاء، الصفقات، الفريق، المشاريع، التقارير، والعمولات',
        'permissions': {
            'full_access': False,
            'modules': {
                'leads': {'enabled': True, 'scope': 'all', 'view': True, 'create': True, 'edit': True, 'delete': True, 'export': True, 'import': True, 'reassign': True},
                'pipeline': {'enabled': True, 'scope': 'all', 'view': True, 'move_stage': True},
                'client_requests': {'enabled': True, 'scope': 'all', 'view': True, 'create': True, 'edit': True, 'delete': True, 'close': True},
                'activities': {'enabled': True, 'scope': 'all', 'view': True, 'create': True, 'edit': True, 'delete': True, 'calendar': True},
                'whatsapp': {'enabled': True, 'view': True, 'send': True, 'templates': True},
                'sms': {'enabled': True, 'view': True, 'send': True, 'automations': True},
                'voip': {'enabled': True, 'view': True, 'call': True, 'missed_calls': True},
                'projects': {'enabled': True, 'view': True, 'create_project': True, 'edit_project': True, 'create_unit': True, 'edit_unit': True, 'delete_unit': True, 'manage_launches': True},
                'finance': {'enabled': True, 'scope': 'all', 'view': True, 'create_contract': True, 'edit_contract': True, 'collect_installment': True, 'cheques': True, 'calculator': True},
                'commissions': {'enabled': True, 'view_own': True, 'view_all': True, 'manage': True},
                'brokers': {'enabled': True, 'view': True, 'create': True, 'edit': True, 'commissions': True},
                'ai_assistant': {'enabled': True, 'chat': True, 'recommendations': True, 'pitch': True},
                'reports': {'enabled': True, 'view': True, 'sales_reports': True, 'financial_reports': True, 'inventory_reports': True, 'marketing_reports': True, 'activities_reports': True},
                'audit': {'enabled': True, 'view': True},
                'meta_leads': {'enabled': True, 'view': True, 'manage': True},
                'settings': {'enabled': False, 'view': False, 'manage_users': False, 'manage_roles': False, 'system_settings': False, 'backup': False},
            }
        }
    },
    'customer_service': {
        'name_ar': 'خدمة عملاء وكول سنتر (Customer Service)',
        'description': 'مخصص للتواصل وخدمة العملاء: المكالمات، الواتساب، الرسائل، الأنشطة، والعملاء',
        'permissions': {
            'full_access': False,
            'modules': {
                'leads': {'enabled': True, 'scope': 'assigned_only', 'view': True, 'create': True, 'edit': True, 'delete': False, 'export': False, 'import': False, 'reassign': False},
                'pipeline': {'enabled': True, 'scope': 'assigned_only', 'view': True, 'move_stage': True},
                'client_requests': {'enabled': True, 'scope': 'assigned_only', 'view': True, 'create': True, 'edit': True, 'delete': False, 'close': True},
                'activities': {'enabled': True, 'scope': 'assigned_only', 'view': True, 'create': True, 'edit': True, 'delete': False, 'calendar': True},
                'whatsapp': {'enabled': True, 'view': True, 'send': True, 'templates': True},
                'sms': {'enabled': True, 'view': True, 'send': True, 'automations': False},
                'voip': {'enabled': True, 'view': True, 'call': True, 'missed_calls': True},
                'projects': {'enabled': True, 'view': True, 'create_project': False, 'edit_project': False, 'create_unit': False, 'edit_unit': False, 'delete_unit': False, 'manage_launches': False},
                'finance': {'enabled': False, 'scope': 'assigned_only', 'view': False, 'create_contract': False, 'edit_contract': False, 'collect_installment': False, 'cheques': False, 'calculator': True},
                'commissions': {'enabled': False, 'view_own': False, 'view_all': False, 'manage': False},
                'brokers': {'enabled': False, 'view': False, 'create': False, 'edit': False, 'commissions': False},
                'ai_assistant': {'enabled': True, 'chat': True, 'recommendations': True, 'pitch': True},
                'reports': {'enabled': False, 'view': False, 'sales_reports': False, 'financial_reports': False, 'inventory_reports': False, 'marketing_reports': False, 'activities_reports': False},
                'audit': {'enabled': False, 'view': False},
                'meta_leads': {'enabled': False, 'view': False, 'manage': False},
                'settings': {'enabled': False, 'view': False, 'manage_users': False, 'manage_roles': False, 'system_settings': False, 'backup': False},
            }
        }
    },
    'marketer': {
        'name_ar': 'مسؤول تسويق (Marketing Specialist)',
        'description': 'مخصص للتسويق: إعلانات ميتا، استيراد العملاء، الرسائل القصيرة SMS، وتقارير التسويق',
        'permissions': {
            'full_access': False,
            'modules': {
                'leads': {'enabled': True, 'scope': 'all', 'view': True, 'create': True, 'edit': False, 'delete': False, 'export': True, 'import': True, 'reassign': False},
                'pipeline': {'enabled': False, 'scope': 'all', 'view': False, 'move_stage': False},
                'client_requests': {'enabled': False, 'scope': 'all', 'view': False, 'create': False, 'edit': False, 'delete': False, 'close': False},
                'activities': {'enabled': False, 'scope': 'all', 'view': False, 'create': False, 'edit': False, 'delete': False, 'calendar': False},
                'whatsapp': {'enabled': False, 'view': False, 'send': False, 'templates': False},
                'sms': {'enabled': True, 'view': True, 'send': True, 'automations': True},
                'voip': {'enabled': False, 'view': False, 'call': False, 'missed_calls': False},
                'projects': {'enabled': True, 'view': True, 'create_project': False, 'edit_project': False, 'create_unit': False, 'edit_unit': False, 'delete_unit': False, 'manage_launches': False},
                'finance': {'enabled': False, 'scope': 'assigned_only', 'view': False, 'create_contract': False, 'edit_contract': False, 'collect_installment': False, 'cheques': False, 'calculator': False},
                'commissions': {'enabled': False, 'view_own': False, 'view_all': False, 'manage': False},
                'brokers': {'enabled': False, 'view': False, 'create': False, 'edit': False, 'commissions': False},
                'ai_assistant': {'enabled': True, 'chat': True, 'recommendations': False, 'pitch': False},
                'reports': {'enabled': True, 'view': True, 'sales_reports': False, 'financial_reports': False, 'inventory_reports': False, 'marketing_reports': True, 'activities_reports': False},
                'audit': {'enabled': False, 'view': False},
                'meta_leads': {'enabled': True, 'view': True, 'manage': True},
                'settings': {'enabled': False, 'view': False, 'manage_users': False, 'manage_roles': False, 'system_settings': False, 'backup': False},
            }
        }
    },
}

# ═════════════════════════════════════════════════════════════════════════════
# 3. HELPER FUNCTIONS & DECORATORS (دوال التحقق والحماية)
# ═════════════════════════════════════════════════════════════════════════════

def is_broker_user(user):
    """Return True if the authenticated user belongs to an external broker partner."""
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    return hasattr(user, 'broker_employee_profile')


def is_internal_crm_user(user):
    """
    Return True if user is an authenticated, active internal CRM user
    and explicitly NOT an external broker portal user.
    """
    if not user or not getattr(user, 'is_authenticated', False) or not getattr(user, 'is_active', False):
        return False
    if is_broker_user(user):
        return False
    if getattr(user, 'is_superuser', False) or getattr(user, 'is_staff', False):
        return True
    profile = getattr(user, 'profile', None)
    if profile is not None:
        return bool(profile.is_active)
    return False


def is_finance_full_scope(user):
    """Return True if internal user has company-wide visibility over financial records."""
    if not is_internal_crm_user(user):
        return False
    if getattr(user, 'is_superuser', False):
        return True
    profile = getattr(user, 'profile', None)
    if profile is None:
        return bool(getattr(user, 'is_staff', False))
    return bool(
        profile.is_admin
        or profile.is_manager
        or profile.is_accountant
        or profile.get_scope('finance') == 'all'
    )


def check_module_access(user, module_id, action='view'):
    """
    Check if a user has access to a specific module and action.
    """
    if not user or not user.is_authenticated or is_broker_user(user):
        return False
    if getattr(user, 'is_superuser', False):
        return True
    if not hasattr(user, 'profile') or not user.profile.is_active:
        return False
    return user.profile.has_perm(module_id, action)


def get_module_scope(user, module_id):
    """
    Returns 'all' or 'assigned_only' for the user on a specific module.
    """
    if not user or not user.is_authenticated or is_broker_user(user) or not hasattr(user, 'profile'):
        return 'assigned_only'
    return user.profile.get_scope(module_id)


def require_module_access(module_id, action='view', redirect_url='dashboard'):
    """
    View decorator to enforce module-level and action-level permissions.
    If unauthorized, displays a friendly Arabic message and redirects.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            if is_broker_user(request.user):
                return HttpResponseForbidden('عذراً، غير مصرح لشركاء البروكر بالوصول إلى شاشات النظام الداخلية.')

            if not check_module_access(request.user, module_id, action):
                mod_name = MODULES_DICT.get(module_id, {}).get('name_ar', module_id)
                messages.error(request, f'عذراً، ليس لديك صلاحية الوصول إلى قسم "{mod_name}".')
                return redirect(redirect_url)

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


def internal_crm_required(roles=None, redirect_broker=False):
    """
    Decorator protecting internal CRM views from external broker users and
    unprivileged accounts.
    Can be used as `@internal_crm_required` or `@internal_crm_required(roles=[...])`.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            if is_broker_user(request.user):
                if redirect_broker:
                    return redirect('broker_portal_dashboard')
                return HttpResponseForbidden('عذراً، غير مصرح لشركاء البروكر بالوصول إلى شاشات النظام الداخلية.')
            if not is_internal_crm_user(request.user):
                return HttpResponseForbidden('عذراً، ليس لديك صلاحية الوصول إلى هذه الصفحة.')
            if roles is not None:
                profile = getattr(request.user, 'profile', None)
                allowed = (
                    getattr(request.user, 'is_superuser', False)
                    or (getattr(request.user, 'is_staff', False) and profile is None)
                    or has_role(request.user, roles)
                )
                if not allowed:
                    return HttpResponseForbidden('عذراً، ليس لديك الصلاحية الكافية لتنفيذ هذا الإجراء.')
            return view_func(request, *args, **kwargs)
        return _wrapped_view

    if callable(roles):
        func = roles
        roles = None
        return decorator(func)
    return decorator


def has_role(user, *role_names):
    """Helper function to check user role in views (with backward compatibility)."""
    if not user or not getattr(user, 'is_authenticated', False) or is_broker_user(user):
        return False
    if not hasattr(user, 'profile') or not user.profile.is_active:
        return False
    if user.profile.is_admin:
        return True
    flat_roles = []
    for r in role_names:
        if isinstance(r, (list, tuple, set)):
            flat_roles.extend(r)
        else:
            flat_roles.append(r)
    return user.profile.role.name in flat_roles


# ═════════════════════════════════════════════════════════════════════════════
# 4. REST FRAMEWORK PERMISSIONS (صلاحيات الـ API)
# ═════════════════════════════════════════════════════════════════════════════

class IsInternalCRMUser(BasePermission):
    """
    Only authenticated internal CRM users (explicitly blocks external Broker
    Portal users from accessing any internal CRM REST API).
    """
    message = 'عذراً، هذا المورد مخصص لمستخدمي النظام الداخليين فقط.'

    def has_permission(self, request, view):
        return is_internal_crm_user(request.user)


class HasRolePermission(BasePermission):
    """
    DRF permission restricting access to internal CRM users matching one of the
    allowed roles. Supports both class-level `view.allowed_roles` and instance
    initialization `HasRolePermission(['admin', 'sales_manager'])`.
    """
    message = 'ليس لديك الصلاحية الوظيفية الكافية لتنفيذ هذا الإجراء.'

    def __init__(self, roles=None):
        self.roles = roles

    def has_permission(self, request, view):
        user = request.user
        if not is_internal_crm_user(user):
            return False
        if getattr(user, 'is_superuser', False):
            return True
        roles = self.roles if self.roles is not None else getattr(view, 'allowed_roles', None)
        profile = getattr(user, 'profile', None)
        if profile is not None:
            if not roles:
                return True
            return has_role(user, roles)
        return bool(getattr(user, 'is_staff', False))


class HasModulePermission(BasePermission):
    """
    Parameterized DRF permission checking internal CRM user + module/action
    permission (with optional allowed_roles fallback).
    Intended for use inside `get_permissions()`.
    """
    message = 'ليس لديك الصلاحية الكافية للوصول إلى هذا الموديول أو تنفيذ هذا الإجراء.'

    def __init__(self, module_id, action='view', allowed_roles=None):
        self.module_id = module_id
        self.action = action
        self.allowed_roles = allowed_roles

    def has_permission(self, request, view):
        user = request.user
        if not is_internal_crm_user(user):
            return False
        if getattr(user, 'is_superuser', False):
            return True
        profile = getattr(user, 'profile', None)
        if profile is not None:
            if profile.has_perm(self.module_id, self.action):
                return True
            if self.allowed_roles and has_role(user, self.allowed_roles):
                return True
            return False
        return bool(getattr(user, 'is_staff', False))


class ModulePermission(BasePermission):
    """
    Declarative DRF permission class reading `module_id`, `module_action_map`,
    and optional `allowed_roles` from the view.
    """
    message = 'ليس لديك الصلاحية الكافية للوصول إلى هذا المورد.'

    DEFAULT_METHOD_ACTION_MAP = {
        'GET': 'view',
        'HEAD': 'view',
        'OPTIONS': 'view',
        'POST': 'create',
        'PUT': 'edit',
        'PATCH': 'edit',
        'DELETE': 'delete',
    }

    def has_permission(self, request, view):
        user = request.user
        if not is_internal_crm_user(user):
            return False
        if getattr(user, 'is_superuser', False):
            return True

        module_id = getattr(view, 'module_id', None)
        action_map = getattr(view, 'module_action_map', None) or {}
        view_action = getattr(view, 'action', None)
        required_action = action_map.get(
            view_action,
            action_map.get(request.method, self.DEFAULT_METHOD_ACTION_MAP.get(request.method, 'view'))
        )
        allowed_roles = getattr(view, 'allowed_roles', None)

        profile = getattr(user, 'profile', None)
        if profile is not None:
            if module_id and profile.has_perm(module_id, required_action):
                return True
            if allowed_roles and has_role(user, allowed_roles):
                return True
            return False
        return bool(getattr(user, 'is_staff', False))


class IsAdmin(BasePermission):
    """Only Admin users."""
    message = 'ليس لديك صلاحية الوصول. مطلوب صلاحية مدير النظام.'

    def has_permission(self, request, view):
        if not is_internal_crm_user(request.user):
            return False
        if getattr(request.user, 'is_superuser', False):
            return True
        if not hasattr(request.user, 'profile'):
            return False
        return request.user.profile.is_admin


class IsSalesManager(BasePermission):
    """Sales Manager or Admin."""
    message = 'ليس لديك صلاحية الوصول. مطلوب صلاحية مدير مبيعات أو أعلى.'

    def has_permission(self, request, view):
        if not is_internal_crm_user(request.user):
            return False
        if getattr(request.user, 'is_superuser', False):
            return True
        if not hasattr(request.user, 'profile'):
            return False
        return request.user.profile.is_manager


class IsOwnerOrManager(BasePermission):
    """Object owner (assigned_to) or Manager/Admin."""
    message = 'ليس لديك صلاحية الوصول لهذا السجل.'

    def has_object_permission(self, request, view, obj):
        if not is_internal_crm_user(request.user):
            return False
        if getattr(request.user, 'is_superuser', False):
            return True
        if not hasattr(request.user, 'profile'):
            return False
        if request.user.profile.is_manager:
            return True
        if hasattr(obj, 'assigned_to'):
            return obj.assigned_to == request.user
        if hasattr(obj, 'created_by'):
            return obj.created_by == request.user
        return False
