# AQAR CRM - UI/UX Design Guidelines

**Version**: 1.0  
**Date**: 2026-08-09  
**Related**: [PRD](./01-PRD.md) | [SRS](./02-SRS.md)

---

## 1. Design Principles

### 1.1 Core Principles
1. **البساطة أولاً**: كل شاشة تخدم هدف واحد واضح
2. **الوصول السريع**: 3 نقرات كحد أقصى لأي ميزة
3. **الوضوح**: لا غموض في الأزرار أو الإجراءات
4. **التناسق**: نفس الأنماط في كل مكان
5. **الاستجابة**: ردود فعل فورية لكل إجراء
6. **الأداء**: لا انتظار غير ضروري

### 1.2 RTL-First Design
- كل شيء يبدأ من اليمين لليسار
- الأيقونات تتبع اتجاه النص
- القوائم الجانبية على اليمين
- الأرقام تبقى LTR

---

## 2. Color System

### 2.1 Primary Palette

```css
:root {
  /* Brand Colors */
  --primary: #2563eb;           /* الأزرق الرئيسي */
  --primary-hover: #1d4ed8;
  --primary-light: #dbeafe;
  --primary-dark: #1e40af;
  
  /* Accent */
  --accent: #8b5cf6;            /* بنفسجي */
  --accent-hover: #7c3aed;
  --accent-light: #ede9fe;
  
  /* Semantic Colors */
  --success: #059669;           /* أخضر - نجاح/متاح */
  --success-light: #d1fae5;
  --warning: #d97706;           /* برتقالي - تحذير/محجوز */
  --warning-light: #fef3c7;
  --danger: #dc2626;            /* أحمر - خطأ/مباع */
  --danger-light: #fee2e2;
  --info: #0891b2;              /* سماوي - معلومات */
  --info-light: #cffafe;
  
  /* Neutrals */
  --bg-primary: #f8fafc;        /* خلفية الصفحة */
  --bg-secondary: #ffffff;      /* خلفية البطاقات */
  --bg-sidebar: #0f172a;        /* خلفية الشريط الجانبي - داكن */
  --bg-sidebar-hover: #1e293b;
  --text-primary: #0f172a;      /* النص الأساسي */
  --text-secondary: #64748b;    /* النص الثانوي */
  --text-muted: #94a3b8;        /* النص الباهت */
  --text-on-dark: #f1f5f9;      /* نص على خلفية داكنة */
  --border: #e2e8f0;            /* الحدود */
  --border-hover: #cbd5e1;
  
  /* Shadows */
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.05);
  --shadow-md: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
  --shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  --shadow-xl: 0 20px 25px -5px rgba(0, 0, 0, 0.1);
}
```

### 2.2 Stage Colors (Customizable)
```css
/* Default pipeline stage colors */
--stage-new: #6c757d;           /* رمادي */
--stage-contacted: #0dcaf0;     /* سماوي */
--stage-visit: #0d6efd;         /* أزرق */
--stage-negotiation: #ffc107;   /* أصفر */
--stage-won: #198754;           /* أخضر */
--stage-lost: #dc3545;          /* أحمر */
```

---

## 3. Typography

### 3.1 Font Stack
```css
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@300;400;500;600;700;800&display=swap');

:root {
  --font-primary: 'Cairo', 'Segoe UI', Tahoma, sans-serif;
  --font-mono: 'Fira Code', 'Courier New', monospace;
}

body {
  font-family: var(--font-primary);
  font-size: 14px;
  line-height: 1.6;
  color: var(--text-primary);
}
```

### 3.2 Type Scale
| Element | Size | Weight | Usage |
|---------|------|--------|-------|
| h1 | 28px | 700 | Page titles |
| h2 | 24px | 700 | Section headers |
| h3 | 20px | 600 | Card titles |
| h4 | 16px | 600 | Sub-sections |
| Body | 14px | 400 | Regular text |
| Small | 12px | 400 | Helper text, badges |
| Caption | 11px | 400 | Timestamps, meta |

---

## 4. Layout System

### 4.1 Page Structure

```
┌────────────────────────────────────────────────────────┐
│                      Navbar (60px)                      │
│  [☰ Toggle]  [🔔 Notifications]  [👤 Profile]  [Logo] │
├──────────┬─────────────────────────────────────────────┤
│          │                                             │
│ Sidebar  │              Main Content                   │
│ (260px)  │              (flex-grow)                    │
│          │                                             │
│ - الرئيسية│  ┌──────────────────────────────────┐      │
│ - العملاء │  │         Breadcrumb               │      │
│ - المشاريع│  ├──────────────────────────────────┤      │
│ - الوحدات│  │                                  │      │
│ - Pipeline│  │         Page Content              │      │
│ - التقويم │  │                                  │      │
│ - التقارير│  │                                  │      │
│ - الإعدادت│  │                                  │      │
│          │  │                                  │      │
│          │  └──────────────────────────────────┘      │
│          │                                             │
└──────────┴─────────────────────────────────────────────┘
```

### 4.2 Responsive Breakpoints
```css
/* Bootstrap 5 breakpoints */
--breakpoint-sm: 576px;     /* Mobile landscape */
--breakpoint-md: 768px;     /* Tablet */
--breakpoint-lg: 992px;     /* Desktop */
--breakpoint-xl: 1200px;    /* Large desktop */
--breakpoint-xxl: 1400px;   /* Extra large */

/* Sidebar behavior */
@media (max-width: 991px) {
  .sidebar { 
    position: fixed;
    transform: translateX(100%);  /* RTL: slide from right */
    z-index: 1050;
  }
  .sidebar.show {
    transform: translateX(0);
  }
}
```

### 4.3 Spacing System (8px Grid)
```css
--space-1: 4px;
--space-2: 8px;
--space-3: 12px;
--space-4: 16px;
--space-5: 20px;
--space-6: 24px;
--space-7: 32px;
--space-8: 40px;
--space-9: 48px;
--space-10: 64px;
```

---

## 5. Component Library

### 5.1 Stat Cards (Dashboard)

```
┌─────────────────────────┐
│  📊 العملاء الجدد        │
│                         │
│     156                 │  ← Large number (28px, bold)
│     ↑ 12% من الشهر السابق│  ← Trend indicator
│                         │
│  ████████░░░ 78%        │  ← Optional progress bar
└─────────────────────────┘
```

**Styling:**
```css
.stat-card {
  background: var(--bg-secondary);
  border-radius: 12px;
  padding: 24px;
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--border);
  transition: transform 0.2s, box-shadow 0.2s;
}
.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}
```

### 5.2 Data Tables

```
┌──────────────────────────────────────────────────────┐
│  [🔍 بحث...]  [⚡ فلتر ▾]  [📥 تصدير]  [➕ إضافة] │
├──────────────────────────────────────────────────────┤
│  □ │ الاسم      │ الهاتف      │ المرحلة │ البائع │ ⋮ │
├────┼────────────┼─────────────┼─────────┼────────┼───┤
│  □ │ محمد سعيد  │ 012345678  │ 🔵 جديد │ أحمد  │ ⋮ │
│  □ │ فاطمة علي  │ 012345679  │ 🟡 تفاوض│ سارة  │ ⋮ │
│  □ │ خالد عمر   │ 012345670  │ 🟢 بيع  │ محمود │ ⋮ │
├──────────────────────────────────────────────────────┤
│  عرض 1-25 من 156    [‹] [1] [2] [3] ... [7] [›]    │
└──────────────────────────────────────────────────────┘
```

**Features:**
- Sortable columns (click header)
- Row selection (checkbox)
- Inline actions (⋮ dropdown: عرض، تعديل، حذف)
- Bulk actions bar (appears on selection)
- HTMX-powered pagination (no full page reload)
- Responsive: horizontal scroll on mobile

### 5.3 Kanban Board

```
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ 🔘 جديد │ │ 📞 تواصل│ │ 🏠 زيارة│ │ 🤝 تفاوض│ │ ✅ بيع  │
│   (15)  │ │   (12)  │ │   (8)   │ │   (5)   │ │   (3)   │
├─────────┤ ├─────────┤ ├─────────┤ ├─────────┤ ├─────────┤
│┌───────┐│ │┌───────┐│ │┌───────┐│ │         │ │         │
││محمد   ││ ││فاطمة  ││ ││خالد   ││ │         │ │         │
││📱 0123││ ││📱 0124││ ││📱 0125││ │         │ │         │
││👤 أحمد││ ││👤 سارة││ ││👤 محمود││ │         │ │         │
││⏰ 3 أيام│ ││⏰ 1 يوم││ ││⏰ 5 أيام│ │         │ │         │
│└───────┘│ │└───────┘│ │└───────┘│ │         │ │         │
│┌───────┐│ │┌───────┐│ │         │ │         │ │         │
││سارة   ││ ││علي    ││ │         │ │         │ │         │
││📱 0126││ ││📱 0127││ │         │ │         │ │         │
│└───────┘│ │└───────┘│ │         │ │         │ │         │
└─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
```

**Implementation:**
- SortableJS for drag & drop
- HTMX for server-side state updates
- Cards show: name, phone, assigned sales, days in stage
- Column headers show count
- Color-coded column headers

### 5.4 Forms

```
┌──────────────────────────────────────────┐
│  إضافة عميل جديد                        │
├──────────────────────────────────────────┤
│                                          │
│  الاسم الكامل *                          │
│  ┌──────────────────────────────────┐    │
│  │ محمد سعيد                        │    │
│  └──────────────────────────────────┘    │
│                                          │
│  الهاتف *              الهاتف البديل     │
│  ┌──────────────┐  ┌──────────────┐     │
│  │ +2012345678  │  │              │     │
│  └──────────────┘  └──────────────┘     │
│                                          │
│  المصدر                البائع المسؤول    │
│  ┌──────────────┐  ┌──────────────┐     │
│  │ فيسبوك    ▾  │  │ أحمد      ▾  │     │
│  └──────────────┘  └──────────────┘     │
│                                          │
│  الميزانية                               │
│  ┌──────────────┐  ┌──────────────┐     │
│  │ من: 500,000  │  │ إلى: 800,000│     │
│  └──────────────┘  └──────────────┘     │
│                                          │
│  ملاحظات                                │
│  ┌──────────────────────────────────┐    │
│  │                                  │    │
│  │                                  │    │
│  └──────────────────────────────────┘    │
│                                          │
│          [إلغاء]  [💾 حفظ]              │
└──────────────────────────────────────────┘
```

**Rules:**
- Required fields marked with *
- Inline validation on blur
- Error messages below field in red
- Select fields use Bootstrap 5 or Select2
- Modals for quick forms (via HTMX)
- Full pages for complex forms

### 5.5 Lead Detail Page

```
┌──────────────────────────────────────────────────────────┐
│  ← العودة للقائمة          محمد سعيد           [✏️ تعديل]│
├─────────────────────┬────────────────────────────────────┤
│                     │                                    │
│  📋 بيانات العميل    │  📊 المرحلة الحالية               │
│  ────────────       │  ┌────────────────────────┐       │
│  📱 +201234567890   │  │  🟡 تفاوض              │       │
│  ✉️ email@test.com  │  │  منذ 3 أيام            │       │
│  👤 بائع: أحمد      │  └────────────────────────┘       │
│  📍 فيسبوك          │                                    │
│  💰 500K - 800K     │  ┌───┐ ┌───┐ ┌───┐ ┌───┐ ┌───┐  │
│  🏠 شقة 3 غرف      │  │ ● │→│ ● │→│ ● │→│ ◉ │→│ ○ │  │
│                     │  │جدد│ │تواصل│ │زيارة│ │تفاوض│ │بيع│ │
│  📎 مستندات (3)     │  └───┘ └───┘ └───┘ └───┘ └───┘  │
│  💳 مدفوعات (2)     │                                    │
│                     │                                    │
├─────────────────────┴────────────────────────────────────┤
│                                                          │
│  [الأنشطة]  [الاقتراحات]  [المستندات]  [المدفوعات]  [السجل]│
│  ═══════                                                 │
│                                                          │
│  📅 آخر الأنشطة                                          │
│  ┌──────────────────────────────────────────────┐       │
│  │ 📞 اتصال هاتفي - اليوم 10:00 ص              │       │
│  │    النتيجة: العميل مهتم وطلب عرض سعر        │       │
│  ├──────────────────────────────────────────────┤       │
│  │ 🏠 زيارة موقع - أمس 2:00 م                  │       │
│  │    النتيجة: أعجبته الشقة A-305               │       │
│  └──────────────────────────────────────────────┘       │
│                                                          │
│  💡 اقتراحات الوحدات                [🔄 تحديث]          │
│  ┌──────────────────────────────────────────────┐       │
│  │ 🏢 A-305 | مشروع النور | شقة 3 غرف          │       │
│  │    150م² | 650,000 | مطابقة: 85%            │       │
│  │                        [عرض] [إضافة اهتمام]  │       │
│  ├──────────────────────────────────────────────┤       │
│  │ 🏢 B-210 | مشروع الياسمين | شقة 3 غرف       │       │
│  │    140م² | 720,000 | مطابقة: 72%            │       │
│  └──────────────────────────────────────────────┘       │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

### 5.6 Notification Toast

```css
.toast-notification {
  position: fixed;
  top: 80px;
  left: 20px;   /* RTL: left side */
  z-index: 9999;
  min-width: 350px;
  border-radius: 12px;
  box-shadow: var(--shadow-xl);
  animation: slideInLeft 0.3s ease-out;
  backdrop-filter: blur(10px);
}
```

### 5.7 Empty States

```
┌──────────────────────────────────────┐
│                                      │
│            🔍                        │
│                                      │
│     لا يوجد عملاء حالياً              │
│     ابدأ بإضافة عميلك الأول          │
│                                      │
│          [➕ إضافة عميل]             │
│                                      │
└──────────────────────────────────────┘
```

---

## 6. Interaction Patterns

### 6.1 HTMX Patterns
```html
<!-- Inline edit -->
<span hx-get="/leads/101/edit-field/phone/"
      hx-trigger="click"
      hx-swap="outerHTML">
  +201234567890 ✏️
</span>

<!-- Modal form -->
<button hx-get="/leads/create/"
        hx-target="#modal-container"
        hx-trigger="click">
  ➕ إضافة عميل
</button>

<!-- Search with debounce -->
<input type="search"
       hx-get="/leads/search/"
       hx-trigger="keyup changed delay:300ms"
       hx-target="#leads-table-body">

<!-- Infinite scroll -->
<div hx-get="/leads/?page=2"
     hx-trigger="revealed"
     hx-swap="afterend">
</div>

<!-- Delete with confirmation (Alpine.js) -->
<button x-data
        @click="if(confirm('هل أنت متأكد من الحذف؟')) $el.closest('form').submit()">
  🗑️ حذف
</button>
```

### 6.2 Loading States
```html
<!-- HTMX loading indicator -->
<div class="htmx-indicator">
  <div class="spinner-border spinner-border-sm text-primary" role="status">
    <span class="visually-hidden">جاري التحميل...</span>
  </div>
</div>
```

### 6.3 Feedback Messages
- **Success**: Green toast, auto-dismiss 3s
- **Error**: Red toast, stays until dismissed
- **Warning**: Yellow toast, auto-dismiss 5s
- **Info**: Blue toast, auto-dismiss 3s

---

## 7. Sidebar Navigation Structure

```
🏠  الرئيسية (Dashboard)
─────────────────────
📋  العملاء
    ├── قائمة العملاء
    ├── إضافة عميل
    └── طلبات العملاء
📊  مسار المبيعات (Pipeline)
🏗️  المشاريع
    ├── قائمة المشاريع
    └── الوحدات
📅  التقويم
💳  المدفوعات
─────────────────────
📈  التقارير
    ├── أداء المبيعات
    ├── إحصائيات المشاريع
    └── تحليل المسار
📜  سجل التغييرات
─────────────────────
⚙️  الإعدادات (Admin only)
    ├── المستخدمين
    ├── الأدوار
    ├── المراحل
    ├── القوائم الديناميكية
    └── إعدادات النظام
```

### Navigation Rules:
- Active item highlighted with primary color
- Collapsible sub-menus
- Badge on "العملاء" showing new leads count
- Badge on calendar showing today's activities
- Sidebar collapses to icons on medium screens
- Sidebar hides completely on mobile (toggle button)

---

## 8. Accessibility Guidelines

1. **Color Contrast**: Minimum 4.5:1 for text, 3:1 for large text
2. **Focus States**: Visible focus ring on all interactive elements
3. **Keyboard Navigation**: Tab through all elements logically
4. **ARIA Labels**: On all icons and non-text elements
5. **Screen Reader**: Proper heading hierarchy (h1 → h2 → h3)
6. **Error Messages**: Associated with form fields via aria-describedby
7. **Skip Links**: "Skip to main content" link

---

## 9. Animation Guidelines

```css
/* Standard transitions */
--transition-fast: 150ms ease;
--transition-normal: 250ms ease;
--transition-slow: 350ms ease;

/* Use for: */
/* Fast: hover effects, color changes */
/* Normal: transforms, opacity, visibility */
/* Slow: layout changes, page transitions */

/* Reduce motion for accessibility */
@media (prefers-reduced-motion: reduce) {
  * {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

---

## 10. Dark Mode (Future)

```css
/* Prepared variables for future dark mode */
[data-theme="dark"] {
  --bg-primary: #0f172a;
  --bg-secondary: #1e293b;
  --text-primary: #f1f5f9;
  --text-secondary: #94a3b8;
  --border: #334155;
}
```
