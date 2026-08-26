# 🏢 AQAR CRM | نظام عقاري السحابي لإدارة شركات التطوير والاستثمار العقاري

<div align="center">

![AQAR CRM Architecture](https://img.shields.io/badge/Architecture-Multi--Tenant%20Isolated%20DB-0f172a?style=for-the-badge&logo=postgresql)
![Django Version](https://img.shields.io/badge/Django-5.1%20ASGI-092e20?style=for-the-badge&logo=django)
![Celery & Redis](https://img.shields.io/badge/Async-Celery%20%2B%20Redis%207-dc2626?style=for-the-badge&logo=redis)
![AI Assistant](https://img.shields.io/badge/AI-Google%20Gemini%202.5-3b82f6?style=for-the-badge&logo=google)
![Tests](https://img.shields.io/badge/Tests-385%20Passed%20(100%25)-10b981?style=for-the-badge&logo=pytest)
![Docker & Nginx](https://img.shields.io/badge/Deployment-Docker%20%2B%20Nginx-2563eb?style=for-the-badge&logo=docker)

**منصة سحابية متكاملة (Multi-Tenant SaaS) ومساعد تحليلي ذكي مخصص لشركات التطوير والتسويق العقاري في العالم العربي.**

[🚀 مميزات النظام](#-مميزات-النظام-والتطبيقات) • [🏛️ الهيكلية السحابية](#-الهيكلية-السحابية-architecture) • [⚡ التنصيب السريع](#-دليل-التنصيب-والتشغيل-quick-start) • [🐳 تشغيل الإنتاج و Docker](#-تشغيل-بيئة-الإنتاج-و-docker) • [🤖 الذكاء الاصطناعي](#-المساعد-التحليلي-الذكي-ai-assistant) • [☁️ النسخ الاحتياطي](#-النسخ-الاحتياطي-والطوارئ)

</div>

---

## 🌟 نظرة عامة (Overview)

**عقاري CRM** هو نظام سحابي من الجيل الحديث مصمم لخدمة مئات الشركات العقارية بكفاءة وأمان تام، حيث يوفّر:
1. **عزل كامل للبيانات (Database-per-Tenant Isolation)**: كل شركة عقارية لها قاعدة بيانات PostgreSQL مستقلة تماماً ومشفرة `aqar_<slug>`.
2. **لوحة تحكم مركزية (SaaS Master Dashboard)**: لإدارة الشركات، خطط الاشتراك (Starter, Pro, Enterprise)، ومراقبة الإيراد المتكرر (MRR) وكوتا التوكنز.
3. **مساعد ذكاء اصطناعي تفاعلي (AI Executive Analyst)**: ينفذ الإجراءات (تسجيل اتصالات، تعديل مراحل العملاء، إنشاء عروض أسعار)، يحلل التدفقات النقدية، ويولد تقارير PDF تنفيذية فورية بخط Cairo المعتمد.
4. **أتمتة وسير عمل متقدم (Automation Engine & Scheduler)**: إسناد آلي للعملاء، تنبيهات عدم المتابعة (Stale Alerts)، وإرسال رسائل WhatsApp و SMS تلقائية.
5. **إدارة مالية وقانونية كاملة**: عقود بيع وإيجار ديناميكية بصيغة PDF مع تفقيط المبالغ باللغة العربية، متابعة شيكات وأقساط مجمعة، وحساب عمولات المسوقين والوسطاء الخارجيين.

---

## 🏛️ الهيكلية السحابية (Architecture)

```mermaid
graph TD
    Client[المستخدم / المتصفح / الجوال] -->|HTTPS / WSS| CF[Cloudflare CDN & WAF]
    CF -->|Wildcard *.aqarcrm.com| Nginx[Nginx Reverse Proxy]
    
    subgraph Docker Cluster
        Nginx -->|HTTP Requests| Gunicorn[Gunicorn / Uvicorn ASGI Web]
        Nginx -->|WebSocket Notifications| Daphne[Channels / WebSockets]
        
        Gunicorn -->|Async Jobs| Redis[(Redis 7 Cache & Broker)]
        Redis --> CeleryWorker[Celery Task Workers]
        Redis --> CeleryBeat[Celery Beat Scheduler]
        
        Gunicorn -->|Master DB| MasterDB[(PostgreSQL: aqar_master)]
        Gunicorn -->|Tenant 1 DB| DB1[(PostgreSQL: aqar_ahram)]
        Gunicorn -->|Tenant N DB| DBN[(PostgreSQL: aqar_company_n)]
    end

    Gunicorn -->|AI Queries & Insights| GeminiAPI[Google Gemini 2.5 Flash]
    Gunicorn -->|Transactional Emails| M365[Microsoft 365 Exchange SMTP]
    CeleryWorker -->|Daily Off-site Backup| R2[Cloudflare R2 & Google Drive]
    Gunicorn -->|Error Tracking & APM| Sentry[Sentry / GlitchTip Self-Hosted]
```

---

## 📦 مميزات النظام والتطبيقات (Apps Matrix)

| التطبيق (`App`) | الوظائف والمميزات الأساسية |
| :--- | :--- |
| **`saas_master`** | **اللوحة المركزية**: إنشاء الشركات آلياً، إدارة الباقات، التحكم في كوتا التوكنز، مراقبة هدف الـ 100 شركة والـ MRR، وأخذ النسخ الاحتياطية. |
| **`ai_assistant`** | **المساعد الذكي**: شات تفاعلي فوري، تنفيذ أوامر (Actions)، اقتراح عقارات للعميل (Recommendations)، توليد تقارير PDF تنفيذية، نظام الكوتا و BYOK. |
| **`accounts`** | **المستخدمين والصلاحيات**: نظام رتب مرن (RBAC)، مدير، مشرف، بائع، محصل، محاسب، ملف شخصي وتخصيص الهوية والشعار. |
| **`leads`** | **إدارة العملاء والمهتمين**: فحص ومنع التكرار (Deduplication)، التوزيع الدوار الذكي (Auto-Distribution)، تسجيل نقاط التفاعل (Scoring)، وتنبيهات الإهمال. |
| **`pipeline`** | **مسار المبيعات**: لوحة كانبان تفاعلية (Drag & Drop)، مراحل مخصصة، وإحصائيات تحويل الصفقات وأسباب الخسارة. |
| **`projects`** | **المشاريع والوحدات**: مصفوفة الوحدات التفاعلية (Unit Matrix)، وحدات إعادة البيع (Resale)، مراحل البناء، وروابط عرض الوحدات للجمهور. |
| **`payments`** | **العقود والأقساط**: منشئ العقود القانونية التفاعلي، تفقيط العملة بالعربية، عروض الأسعار بصيغة PDF بخط Cairo، وجداول الأقساط. |
| **`cheques`** | **إدارة الشيكات**: متابعة حافظات الشيكات، الصرف، الارتجاع، والتنبيه التلقائي قبل تاريخ استحقاق الشيك. |
| **`brokers` & `commissions`** | **شركات التسويق والعمولات**: حساب عمولات الوسطاء الخارجيين والمناديب الداخليين، وخطط الاستحقاق التلقائية. |
| **`automation`** | **محرك الأتمتة**: قوالب جاهزة للأتمتة وسير العمل المشروط، تنبيهات عند تغير المراحل، وإرسال بريد وواتساب آلي. |
| **`activities` & `notifications`** | **المهام والتنبيهات**: تقويم تفاعلي، مهام، مكالمات، وتنبيهات فورية لحظية عبر الـ WebSockets. |
| **`reports`** | **التقارير المالية والتحليلية**: التدفقات النقدية المتوقعة (Cash Flow Forecast)، أداء الفريق، وتقارير المخزون الشاغر. |
| **`voip` & `whatsapp` & `meta_leads`** | **قنوات التواصل والربط**: سنترال VoIP، قوالب واتساب، واستقبال عملاء إعلانات Facebook & Instagram Lead Ads عبر Webhooks. |
| **`settings_app`** | **إعدادات النظام والـ PWA**: تخصيص المراحل، الاختيارات الديناميكية، باقات الاشتراك، وتطبيق الويب التقدمي (PWA). |

---

## ⚡ دليل التنصيب والتشغيل (Quick Start - Local)

### 1. المتطلبات الأساسية
* Python 3.12+
* Git
* Redis (اختياري للـ WebSockets محلياً)

### 2. خطوات التثبيت المحلي:
```bash
# 1. استنساخ المستودع
git clone https://github.com/AhmedKhalid0/AQARCRM.git
cd AQARCRM

# 2. إنشاء وتفعيل البيئة الافتراضية
python -m venv venv
# لنظام Windows:
venv\Scripts\activate
# لنظام Linux/macOS:
source venv/bin/activate

# 3. تثبيت الاعتماديات
pip install -r requirements/base.txt
pip install -r requirements/testing.txt

# 4. نسخ ملف البيئة
cp .env.example .env

# 5. تطبيق الهجرات وزرع البيانات الافتراضية
python manage.py migrate
python manage.py seed_data
python manage.py seed_default_plans

# 6. تشغيل السيرفر المحلي
python manage.py runserver
```
> ادخل عبر المتصفح إلى: `http://127.0.0.1:8000` (حساب المدير الافتراضي: `admin` / `admin123`).

---

## 🐳 تشغيل بيئة الإنتاج و Docker

### 1. تشغيل بيئة المعاينة والاختبار (Staging)
```bash
# 1. إعداد ملف البيئة
cp .env.staging.example .env.staging

# 2. تشغيل مكدس الـ Staging المعزول
docker compose -f docker-compose.staging.yml up -d --build
```
> بيئة الـ Staging تعمل على المنفذ `8080` (أو `staging.aqarcrm.com`).

### 2. تشغيل بيئة الإنتاج الحية (Production)
```bash
# 1. إعداد ملف البيئة والمفاتيح السرية
cp .env.production.example .env

# 2. تشغيل مكدس الإنتاج الكامل
docker compose up -d --build
```
> يشمل المكدس: `web` (Gunicorn/Uvicorn ASGI), `postgres` (PostgreSQL 16), `redis` (Redis 7), `celery_worker`, `celery_beat`, `nginx`, و `certbot` (Let's Encrypt SSL).

---

## 🏢 إدارة وإنشاء الشركات آلياً (Multi-Tenant CLI)

بالإضافة للوحة التحكم المركزية (`/saas-master/`)، يمكنك إنشاء وإدارة الشركات عبر الأوامر السريعة:

```bash
# إنشاء شركة جديدة بقاعدة بيانات ونطاق وحساب مدير آلياً
python scripts/provision_tenant.py \
  --slug alahram \
  --name-ar "شركة الأهرام للتطوير العقاري" \
  --domain alahram.aqarcrm.com \
  --plan pro \
  --admin-email admin@alahram.com \
  --admin-pass "SecurePassword123!"

# أخذ نسخة احتياطية لشركة معينة
python scripts/backup_tenant.py --slug alahram

# أخذ نسخة احتياطية شاملة لجميع الشركات ورفعها إلى Cloudflare R2 & Google Drive
python scripts/backup_tenant.py --all

# تجميد أو إعادة تفعيل اشتراك شركة
python scripts/suspend_tenant.py --slug alahram --status suspended
```

---

## 🤖 المساعد التحليلي الذكي (AI Assistant)

* **النموذج المعتمد**: Google Gemini 2.5 Flash مع معالجة ذكية للـ Arabic Natural Language Processing.
* **الأمان والتحكم بالكوتا**:
  * كوتا توكنز محددة شهرياً لكل شركة حسب باقتها.
  * دعم كامل لـ **BYOK (Bring Your Own Key)** بحيث يمكن للشركة إدخال مفتاح Gemini الخاص بها.
  * شحن فوري لرصيد التوكنز (Token Booster) بضغطة زر.

---

## ☁️ النسخ الاحتياطي والطوارئ (Disaster Recovery)

* **Cloudflare R2**: تخزين سحابي متوافق مع S3 مع باندويث تنزيل مجاني 100% ($0 Egress).
* **Google Drive**: مزامنة آلية للنسخ الاحتياطية عبر أداة `rclone`.
* **مراقبة الأخطاء**: تكامل جاهز مع **Sentry** و **GlitchTip Self-Hosted** عبر `sentry-sdk`.

---

## 🧪 الاختبارات وضمان الجودة (Testing & CI/CD)

يحتوي المشروع على حزمة اختبارات شاملة تغطي كافة الوحدات والـ REST APIs ومسارات الذكاء الاصطناعي:

```bash
# تشغيل كامل حزمة الاختبارات مع قياس نسبة التغطية
pytest apps/ --cov=apps
```
> ✅ **النتيجة**: `385 passed in pytest (100% success rate)`.

---

## 📜 التوثيق التفصيلي للمطورين (Detailed Documentation)

للاطلاع على المخططات والمواصفات الكاملة:
* 📘 [دليل النشر على السيرفرات بالتفصيل (docs/DEPLOYMENT.md)](docs/DEPLOYMENT.md)
* 🏛️ [المخطط الهيكلي المفصل (docs/03-ARCHITECTURE.md)](docs/03-ARCHITECTURE.md)
* 🗄️ [تصميم قواعد البيانات (docs/04-DATABASE-DESIGN.md)](docs/04-DATABASE-DESIGN.md)
* 📡 [مواصفات الـ REST APIs الكاملة (docs/05-API-SPECIFICATION.md)](docs/05-API-SPECIFICATION.md)
* 🎨 [دليل واجهات المستخدم والـ UI System (docs/06-UI-UX-GUIDELINES.md)](docs/06-UI-UX-GUIDELINES.md)
* 🗺️ [خريطة الطريق وسجل الإنجاز (docs/ROADMAP.md)](docs/ROADMAP.md)

---

<div align="center">
<b>عقاري CRM — تم التطوير بأعلى معايير هندسة البرمجيات السحابية الحديثة 🚀</b>
</div>
