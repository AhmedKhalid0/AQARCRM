# AQAR CRM - Product Requirements Document (PRD)

**Version**: 1.0  
**Date**: 2026-08-09  
**Status**: Approved  
**Author**: AI Assistant  
**Stakeholder**: Project Owner  

---

## 1. Product Vision

### 1.1 Overview
AQAR CRM هو نظام إدارة علاقات العملاء مُصمم خصيصاً لشركات العقارات. يهدف لتبسيط عمليات البيع وإدارة العملاء والمشاريع العقارية مع التركيز على سهولة الاستخدام والأداء العالي.

### 1.2 Problem Statement
شركات العقارات تحتاج نظام مركزي لإدارة:
- المشاريع والوحدات العقارية (لشركتها ولشركات أخرى)
- العملاء المحتملين ومراحل البيع
- أداء فريق المبيعات
- الاجتماعات والمتابعات
- تقارير المبيعات والإيرادات

### 1.3 Target Users
| الدور | الوصف | العدد المتوقع |
|-------|-------|---------------|
| Admin | مدير النظام الكامل | 1-2 |
| Sales Manager | مدير فريق المبيعات | 2-5 |
| Sales Agent | بائع/مندوب مبيعات | 5-50 |

### 1.4 Success Metrics
- تقليل وقت إدارة العملاء بنسبة 50%
- زيادة نسبة التحويل (Conversion Rate) بنسبة 20%
- تتبع 100% من أنشطة المبيعات
- صفر بيانات مفقودة (كل تغيير مُسجّل)

---

## 2. Product Features

### 2.1 Core Features (P0 - Must Have)

#### F01: إدارة المستخدمين والأدوار
- تسجيل دخول بكلمة مرور
- أدوار ديناميكية (Admin, Sales Manager, Sales Agent)
- صلاحيات مرنة لكل دور
- ملف شخصي مع صورة
- تعيين مدير لكل بائع

#### F02: إدارة المشاريع
- إضافة/تعديل/أرشفة مشاريع عقارية
- دعم مشاريع الشركة ومشاريع مطورين آخرين (Developer field)
- صور ولوجو للمشروع
- تصنيف المشاريع بأنواع ديناميكية
- موقع ووصف تفصيلي

#### F03: إدارة الوحدات العقارية
- ربط الوحدات بمشاريع
- أنواع ديناميكية (شقة، فيلا، محل، أرض...)
- حالات ديناميكية بألوان (متاح، محجوز، مباع...)
- تفاصيل: مساحة، سعر، غرف، طابق
- فلترة متقدمة

#### F04: إدارة العملاء (Leads)
- بيانات كاملة: اسم، هاتف، بريد
- مصادر ديناميكية (فيسبوك، واتساب، زيارة مباشرة...)
- ميزانية (حد أدنى وأقصى)
- اهتمامات: نوع الوحدة، المنطقة، المساحة، عدد الغرف
- تعيين لبائع محدد
- ملاحظات حرة
- تحميل مستندات وعقود

#### F05: مراحل البيع (Sales Pipeline)
- مراحل ديناميكية من الداشبورد
- عرض Kanban مع Drag & Drop
- تسجيل كل انتقال بين المراحل (من، إلى، بواسطة، التاريخ)
- تحديد مراحل "الفوز" و"الخسارة"
- مرحلة افتراضية للعملاء الجدد

#### F06: الأنشطة والتقويم
- أنواع أنشطة ديناميكية (اتصال، اجتماع، زيارة...)
- جدولة أنشطة مع تاريخ ووقت
- تقويم شهري/أسبوعي/يومي
- تذكيرات قبل المواعيد
- تعيين أنشطة لبائعين

#### F07: الداشبوردات
- **داشبورد البائع**: عملائه، أنشطته اليوم، اقتراحات، أدائه
- **داشبورد المدير**: نظرة عامة، أداء الفريق، Pipeline، حالة المشاريع
- **داشبورد Admin**: كل ما سبق + إحصائيات النظام

#### F08: نظام الصلاحيات
- البائع يرى عملائه فقط
- المدير يرى كل العملاء والبائعين
- Admin يتحكم في كل شيء
- فصل كامل للبيانات بين البائعين

#### F09: سجل التغييرات (Audit Log / Changelog)
- **تسجيل كل تغيير** يقوم به أي مستخدم
- تاريخ التغيير، المستخدم، الحقل المتغير، القيمة القديمة والجديدة
- سجل غير قابل للحذف
- فلترة حسب المستخدم، التاريخ، نوع التغيير
- عرض تاريخ كل سجل (Lead, Unit, Project)

### 2.2 Important Features (P1 - Should Have)

#### F10: الإشعارات (Real-time)
- WebSocket عبر Django Channels
- إشعار عند تعيين عميل جديد
- إشعار عند تغيير مرحلة
- تذكير بالمواعيد
- عداد الإشعارات غير المقروءة
- جرس إشعارات في النافبار

#### F11: التقارير
- أداء البائعين (عدد العملاء، التحويلات، المبيعات)
- تقارير المشاريع (وحدات مباعة/متاحة)
- تقارير Pipeline
- رسوم بيانية تفاعلية (Chart.js)

#### F12: الاقتراحات الذكية
- مطابقة ميزانية العميل مع أسعار الوحدات
- مطابقة نوع الوحدة المفضل
- مطابقة المساحة وعدد الغرف
- ترتيب حسب الأفضلية
- عرض الاقتراحات في صفحة العميل

#### F13: طلبات العملاء (Client Requests)
- إضافة طلبات عميل غير متوفرة حالياً
- البائع يسجل تفاصيل الطلب
- إشعار عند توفر وحدة مطابقة
- تتبع حالة الطلب

#### F14: نظام المدفوعات المبسط
- تسجيل دفعات/أقساط
- ربط الدفعة بعميل ووحدة
- حالات الدفعة (معلق، مدفوع، متأخر)
- ملخص مالي بسيط

#### F15: استيراد/تصدير البيانات
- استيراد عملاء من Excel
- تصدير التقارير لـ Excel/PDF
- قوالب Excel جاهزة للاستيراد

### 2.3 Nice to Have Features (P2)

#### F16: ثنائية اللغة (i18n)
- العربية كلغة أساسية (RTL)
- الإنجليزية كلغة ثانوية
- تبديل اللغة من الواجهة

#### F17: العملة الديناميكية
- تحديد العملة من إعدادات الداشبورد
- تنسيق الأرقام حسب العملة

#### F18: لوحة الإعدادات
- كل القوائم الديناميكية من مكان واحد
- إعدادات النظام العامة
- إعدادات العملة
- إعدادات الإشعارات

---

## 3. User Stories

### 3.1 Admin Stories
| ID | As a... | I want to... | So that... | Priority |
|----|---------|-------------|-----------|----------|
| US01 | Admin | إضافة مستخدمين وتحديد أدوارهم | أتحكم في من يستخدم النظام | P0 |
| US02 | Admin | إدارة المشاريع والوحدات | أضيف مشاريع الشركة والمطورين | P0 |
| US03 | Admin | تخصيص مراحل البيع | أصمم Pipeline يناسب سير العمل | P0 |
| US04 | Admin | إدارة القوائم الديناميكية | أغير الخيارات بدون تعديل الكود | P0 |
| US05 | Admin | رؤية سجل التغييرات | أراقب كل ما يحدث في النظام | P0 |
| US06 | Admin | تعيين العملة | أحدد العملة المستخدمة | P1 |
| US07 | Admin | استيراد عملاء من Excel | أنقل البيانات القديمة بسرعة | P1 |

### 3.2 Sales Manager Stories
| ID | As a... | I want to... | So that... | Priority |
|----|---------|-------------|-----------|----------|
| US10 | Manager | رؤية جميع العملاء | أراقب سير العمل | P0 |
| US11 | Manager | توزيع العملاء على البائعين | أوزع العمل بالتساوي | P0 |
| US12 | Manager | رؤية أداء كل بائع | أقيّم الأداء وأتخذ قرارات | P0 |
| US13 | Manager | رؤية تقارير Pipeline | أعرف أين تقف المبيعات | P1 |
| US14 | Manager | تصدير التقارير | أشاركها مع الإدارة العليا | P1 |
| US15 | Manager | رؤية سجل تغييرات البائعين | أتابع أنشطتهم بالتفصيل | P0 |

### 3.3 Sales Agent Stories
| ID | As a... | I want to... | So that... | Priority |
|----|---------|-------------|-----------|----------|
| US20 | Sales | رؤية عملائي فقط | أركز على عملي | P0 |
| US21 | Sales | تحريك عميل بين مراحل البيع | أوثق تقدم العميل | P0 |
| US22 | Sales | جدولة اجتماع مع عميل | أنظم مواعيدي | P0 |
| US23 | Sales | رؤية اقتراحات لعملائي | أقدم عروض مناسبة | P1 |
| US24 | Sales | تسجيل نشاط (اتصال/زيارة) | أوثق كل تواصل | P0 |
| US25 | Sales | إضافة طلب عميل غير متوفر | أسجل طلبات لا تتوفر حالياً | P1 |
| US26 | Sales | رؤية التقويم | أعرف مواعيدي القادمة | P0 |
| US27 | Sales | تلقي إشعارات | لا أفوت شيء مهم | P1 |
| US28 | Sales | رفع مستندات للعميل | أحفظ العقود والملفات | P1 |

---

## 4. Non-Functional Requirements

### 4.1 Performance
- **Page Load**: < 2 seconds for any page
- **API Response**: < 500ms for standard endpoints
- **Dashboard**: < 3 seconds initial load
- **Search**: < 1 second for results
- **Concurrent Users**: Support 50+ simultaneous users

### 4.2 Security
- CSRF Protection on all forms
- SQL Injection prevention (Django ORM)
- XSS prevention (Django template escaping)
- Session-based auth for web, JWT for API
- Password hashing (PBKDF2 by default)
- Rate limiting on login attempts

### 4.3 Usability
- RTL-first design (Arabic primary)
- Mobile-responsive (Bootstrap 5 Grid)
- Maximum 3 clicks to reach any feature
- Consistent design language
- Loading indicators for all async operations
- Form validation with clear error messages

### 4.4 Reliability
- Database backups strategy
- Error logging and monitoring
- Graceful error handling
- Data integrity constraints

### 4.5 Scalability
- REST APIs ready for mobile app
- Modular app structure
- Database indexing strategy
- Pagination on all list views

---

## 5. Constraints & Assumptions

### 5.1 Constraints
- Single-company system (not multi-tenant)
- Web-first, mobile app in the future via APIs
- Arabic primary language with English support
- Password authentication (no OTP for now)

### 5.2 Assumptions
- Users have modern browsers (Chrome, Firefox, Edge, Safari)
- Stable internet connection for WebSocket notifications
- Admin will set up initial data (stages, types, sources)
- Less than 100,000 leads in the first year

### 5.3 Technology Decisions
| Decision | Choice | Rationale |
|----------|--------|-----------|
| Backend | Django 5.1 + DRF | Robust, mature, great admin, built-in ORM |
| Frontend | Django Templates + HTMX + Alpine.js | Best Django compatibility, no SPA complexity |
| CSS | Bootstrap 5 RTL | Ready-made RTL, responsive, modern |
| Database | SQLite (dev) / PostgreSQL (prod) | Simple dev, powerful prod |
| Real-time | Django Channels (WebSocket) | True real-time notifications |
| Charts | Chart.js | Lightweight, interactive, customizable |
| Calendar | FullCalendar.js | Feature-rich, RTL support |
| Audit | django-auditlog | Automatic change tracking |

---

## 6. Release Plan

| Phase | Features | Timeline |
|-------|----------|----------|
| Phase 1 | F01, F02, F03, F08, F09 (Users, Projects, Units, Permissions, Audit) | Sprint 1 |
| Phase 2 | F04, F05 (Leads, Pipeline) | Sprint 2 |
| Phase 3 | F06, F07 (Activities, Calendar, Dashboards) | Sprint 3 |
| Phase 4 | F10, F11, F12 (Notifications, Reports, Suggestions) | Sprint 4 |
| Phase 5 | F13, F14, F15, F16, F17, F18 (Requests, Payments, Import/Export, i18n, Settings) | Sprint 5 |

---

## Appendix A: Glossary

| Term | Definition |
|------|-----------|
| Lead | عميل محتمل مهتم بالشراء |
| Pipeline | مراحل البيع من البداية للإغلاق |
| Stage | مرحلة واحدة في Pipeline |
| Unit | وحدة عقارية (شقة، فيلا، محل...) |
| Activity | نشاط/إجراء (اتصال، اجتماع، زيارة) |
| Audit Log | سجل تتبع جميع التغييرات |
| Developer | مطور عقاري (شركة تطوير) |
| Conversion Rate | نسبة تحويل العملاء المحتملين لمبيعات |
