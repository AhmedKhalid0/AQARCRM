"""AQAR CRM - Data Formatter for AI Analytics
Translates database column keys to clean, user-friendly Arabic titles and formats table cells.
"""
from typing import Any


COLUMN_ARABIC_MAP = {
    # Agents & Users
    "agent_id": "كود البائع",
    "agent_name": "اسم البائع",
    "salesperson": "اسم البائع",
    "salesperson_name": "اسم البائع",
    "seller_name": "اسم البائع",
    "seller": "البائع",
    "employee_name": "اسم الموظف",
    "user_id": "كود المستخدم",
    "username": "اسم المستخدم",
    "assigned_to": "المسؤول / البائع",
    "created_by": "تم الإنشاء بواسطة",
    "created_by_id": "كود المنشئ",
    
    # Deals, Sales & Performance
    "deals_count": "عدد الصفقات",
    "contracts_count": "عدد العقود",
    "total_deals": "إجمالي الصفقات",
    "deals": "الصفقات",
    "contracts": "العقود",
    "total_sales": "إجمالي المبيعات (ج.م)",
    "sales_volume": "حجم المبيعات (ج.م)",
    "total_sales_volume": "إجمالي حجم المبيعات (ج.م)",
    "revenue": "الإيرادات (ج.م)",
    "deal_amount": "قيمة الصفقة (ج.م)",
    "total_commission": "إجمالي العمولة (ج.م)",
    "commission": "العمولة (ج.م)",
    
    # Leads & Clients
    "lead_id": "كود العميل",
    "client_id": "كود العميل",
    "full_name": "اسم العميل",
    "client_name": "اسم العميل",
    "lead_name": "اسم العميل",
    "phone": "رقم الهاتف",
    "mobile": "رقم الجوال",
    "email": "البريد الإلكتروني",
    "stage_name": "المرحلة البيعية",
    "current_stage": "المرحلة الحالية",
    "pipeline_stage": "مرحلة خط البيع",
    "source_name": "مصدر العميل",
    "lead_source": "مصدر العميل",
    "source": "المصدر",
    "budget_min": "أدنى ميزانية (ج.م)",
    "budget_max": "أقصى ميزانية (ج.م)",
    
    # Projects & Units
    "project_id": "كود المشروع",
    "project_name": "اسم المشروع",
    "project": "المشروع",
    "unit_id": "كود الوحدة",
    "unit_number": "رقم الوحدة",
    "unit_type": "نوع الوحدة",
    "unittype": "نوع الوحدة",
    "unit_type_name": "نوع الوحدة",
    "unit_status": "حالة الوحدة",
    "status": "الحالة",
    "status_name": "الحالة",
    "price": "السعر (ج.م)",
    "unit_price": "سعر الوحدة (ج.م)",
    "area": "المساحة (م²)",
    "floor": "الدور",
    "building": "المبنى / العمارة",
    "bedrooms": "غرف النوم",
    "bathrooms": "دورات المياه",
    "location": "الموقع / المنطقة",
    "developer": "المطور العقاري",
    "is_resale": "إعادة بيع (Resale)",
    "is_active": "نشط",
    
    # Invoices, Installments & Cheques
    "installment_id": "كود القسط",
    "installment": "كود القسط",
    "amount": "قيمة القسط (ج.م)",
    "invoice_id": "كود العقد",
    "invoice_number": "رقم العقد",
    "invoice": "رقم العقد",
    "contract": "رقم العقد",
    "contract_date": "تاريخ التعاقد",
    "total_amount": "إجمالي القيمة (ج.م)",
    "paid_amount": "المبلغ المسدد (ج.م)",
    "total_collected": "إجمالي المحصل (ج.م)",
    "remaining_amount": "المبلغ المتبقي (ج.م)",
    "total_remaining": "إجمالي المتبقي (ج.م)",
    "overdue_balance": "المتأخرات المستحقة (ج.م)",
    "due_date": "تاريخ الاستحقاق",
    "installment_title": "بيان القسط",
    "title": "العنوان / البيان",
    "cheque_number": "رقم الشيك",
    "bank_name": "اسم البنك",
    "paid_at": "تاريخ السداد",
    "created_at": "تاريخ التسجيل",
    
    # Aggregates & Dates
    "count": "العدد",
    "total_count": "العدد الإجمالي",
    "total": "الإجمالي",
    "month": "الشهر",
    "year": "السنة",
    "day": "اليوم",
    "avg_amount": "متوسط القيمة (ج.م)",
    "min_price": "أقل سعر (ج.م)",
    "max_price": "أعلى سعر (ج.م)",
}

STATUS_ARABIC_MAP = {
    "pending": "معلق",
    "partial": "مسدد جزئياً",
    "paid": "مسدد بالكامل",
    "overdue": "متأخر",
    "active": "نشط",
    "completed": "مكتمل",
    "cancelled": "ملغي",
    "bounced": "مرتجع",
    "collected": "تم التحصيل",
    "under_collection": "تحت التحصيل",
    "new": "جديد",
    "contacted": "تم التواصل",
    "interested": "مهتم",
    "meeting": "اجتماع",
    "site_visit": "معاينة",
    "negotiation": "تفاوض",
    "contract_sent": "تم إرسال العقد",
    "closed_won": "مغلق (ناجح)",
    "closed_lost": "مغلق (خسارة)",
}


def get_column_arabic_title(col_key: str) -> str:
    """Returns human-readable Arabic title for a given database column key."""
    if not col_key:
        return ""
    
    key_clean = str(col_key).strip().lower()
    
    # Direct dictionary match
    if key_clean in COLUMN_ARABIC_MAP:
        return COLUMN_ARABIC_MAP[key_clean]
    
    # Check partial matches
    for k, title in COLUMN_ARABIC_MAP.items():
        if key_clean == k:
            return title
            
    # Intelligent fallbacks for sales/amount columns
    if "sales" in key_clean or "revenue" in key_clean or "amount" in key_clean or "price" in key_clean:
        return f"{key_clean.replace('_', ' ').title()} (ج.م)"
    if "count" in key_clean:
        return f"عدد {key_clean.replace('_count', '').replace('_', ' ')}"
    if "date" in key_clean:
        return f"تاريخ {key_clean.replace('_date', '').replace('_', ' ')}"
    if "name" in key_clean:
        return f"اسم {key_clean.replace('_name', '').replace('_', ' ')}"
    if "id" in key_clean:
        return f"كود {key_clean.replace('_id', '').replace('_', ' ')}"

    return key_clean.replace("_", " ").title()


def format_table_cell_value(val: Any, col_key: str = "") -> str:
    """Formats numeric and text cell values nicely for end-users."""
    if val is None or val == "":
        return "-"
    
    key_clean = str(col_key).strip().lower()
    val_str = str(val).strip()

    # Translate status values to Arabic
    if key_clean in ('status', 'status_name', 'state', 'stage') or val_str.lower() in STATUS_ARABIC_MAP:
        if val_str.lower() in STATUS_ARABIC_MAP:
            return STATUS_ARABIC_MAP[val_str.lower()]

    # Currency / Money formatting
    is_money = any(m in key_clean for m in ('sales', 'price', 'amount', 'budget', 'balance', 'revenue', 'commission'))
    
    if isinstance(val, (int, float)):
        if is_money:
            return f"{val:,.2f} ج.م" if isinstance(val, float) and not val.is_integer() else f"{int(val):,} ج.م"
        if isinstance(val, float):
            return f"{val:,.2f}" if not val.is_integer() else f"{int(val):,}"
        return f"{val:,}"
    
    # If string is numeric
    if is_money:
        try:
            num = float(val_str)
            if num.is_integer():
                return f"{int(num):,} ج.م"
            return f"{num:,.2f} ج.م"
        except ValueError:
            pass

    return val_str
