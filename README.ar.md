<div align="center" dir="rtl">

# 🏢 AQAR CRM — نظام التشغيل العقاري السحابي المتكامل (Multi-Tenant Real Estate OS)

**[🇬🇧 English](README.md) • [🇪🇬 العربية](README.ar.md)**

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache--2.0-10b981?style=for-the-badge&logo=apache&logoColor=white)](LICENSE)
[![Attribution: NOTICE Required](https://img.shields.io/badge/Attribution-NOTICE%20Required-f59e0b?style=for-the-badge&logo=creativecommons&logoColor=white)](NOTICE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776ab?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django 5.1 ASGI](https://img.shields.io/badge/Django-5.1%20ASGI-092e20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis 7 + Celery](https://img.shields.io/badge/Redis%207%20%2B%20Celery-5.6-dc2626?style=for-the-badge&logo=redis&logoColor=white)](https://docs.celeryq.dev/)
[![Google Gemini 2.5 Flash](https://img.shields.io/badge/AI-Google%20Gemini%202.5%20Flash-4285f4?style=for-the-badge&logo=google&logoColor=white)](https://ai.google.dev/)
[![Cloudflare R2](https://img.shields.io/badge/Storage-Cloudflare%20R2-f38020?style=for-the-badge&logo=cloudflare&logoColor=white)](https://www.cloudflare.com/developer-platform/r2/)
[![Tests: 757 Passed (100%)](https://img.shields.io/badge/Tests-757%20Passed%20(100%25)-10b981?style=for-the-badge&logo=pytest&logoColor=white)](.github/workflows/ci.yml)
[![23 Django Apps](https://img.shields.io/badge/Modules-23%20Django%20Apps-0f172a?style=for-the-badge&logo=django&logoColor=white)](#apps-matrix)

**منصة تشغيل عقاري سحابية مفتوحة المصدر بمعمارية Multi-Tenant SaaS (قاعدة بيانات مستقلة لكل شركة)، تجمع 23 تطبيق Django متكامل لإدارة دورة حياة التطوير والتسويق العقاري كاملةً — بدءاً من التقاط عملاء إعلانات Meta والسنترال والواتساب، مروراً بمصفوفة الوحدات الحية والأقفال الموزعة والعقود القانونية بالتفقيط العربي والشيكات والتدفقات النقدية، وصولاً إلى بوابة البروكرز متعددة المستويات، وبوابة المشتري وخدمات ما بعد البيع، والمساعد التنفيذي الذكي بـ Google Gemini 2.5 Flash.**

[📊 أرقام المنظومة](#at-a-glance) • [🌟 لماذا AQAR CRM؟](#why-aqar-crm) • [✨ الركائز والمميزات](#flagship-capabilities) • [📸 الجولة المرئية](#visual-tour) • [🏛️ المخططات المعمارية](#architecture) • [📦 مصفوفة الـ 23 تطبيقاً](#apps-matrix) • [🔒 الأمان](#security) • [⚡ دليل التشغيل](#how-to-run) • [📡 REST API](#rest-api) • [🧪 الاختبارات](#testing) • [📄 الترخيص](#license)

<br />

<img src="docs/images/dashboard.png" alt="لوحة التحكم التنفيذية في نظام AQAR CRM" width="100%" />

</div>

<div dir="rtl" align="right">

---

<a id="at-a-glance"></a>
## 📊 أرقام المنظومة في لمحة

| 🧱 حجم المنظومة | 🧪 موثوقية الاختبارات | 🚪 البوابات المعزولة | ☁️ تكلفة نقل الوسائط | ⚡ سرعة إعلانات ميتا | 📡 القنوات والاتصالات |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **23 تطبيق Django** | **757 / 757 اختبار ناجح (100%)** | **4 بوابات معزولة** | **`$0 Egress`** | **أقل من 3 ثوانٍ** | **6+ بوابات SMS و 5+ أنظمة VoIP** |
| تغطية شاملة من المبيعات وحتى ما بعد البيع | بوابة جودة CI آلية عبر GitHub Actions | الموظفين، المشترين، البروكرز، و SaaS Master | تخزين Cloudflare R2 معزول مع دعم BYOS | Webhooks موثقة بتوقيع HMAC-SHA256 | سنترال WebRTC/SIP وواتساب ورسائل نصية |

---

<a id="why-aqar-crm"></a>
## 🌟 لماذا AQAR CRM؟

تُدار أغلب شركات التطوير والوساطة العقارية بترقيع متشعب من ملفات Excel المتناثرة، ومحادثات واتساب شخصية لا تخضع للرقابة، وسنترال هاتفي منفصل تماماً عن سجل العملاء، وحجوزات وسطاء بلا مهلة زمنية تؤدي لتكرار بيع نفس الوحدة أو تجميد المخزون، ثم عقود تُصاغ يدوياً وتنقطع معها علاقة الشركة بالمشتري بمجرد التوقيع.

جاء **AQAR CRM** ليعيد بناء التشغيل العقاري من الجذور كـ **نظام تشغيل عقاري متكامل (Real Estate OS)** وليس مجرد دفتر عناوين للعملاء:

| التحدي اليومي في الشركات العقارية | الحل الهندسي داخل AQAR CRM |
| :--- | :--- |
| تداخل بيانات الشركات أو تعذر تشغيل النموذج كمنصة SaaS آمنة | **عزل فعلي كامل لقواعد البيانات (`Database-per-Tenant`)**: قاعدة PostgreSQL 16 مستقلة لكل شركة (`aqar_<slug>`) مع لوحة حوكمة مركزية `saas_master`. |
| تسرب مبيعات الإعلانات وتأخر الرد على العملاء المحتملين | استقبال فوري لعملاء Facebook/Instagram Lead Ads في **أقل من 3 ثوانٍ** مع فحص التكرار، وتقييم العميل (Lead Scoring)، والتوزيع الدوار وتنبيهات الإهمال. |
| البيع المزدوج للوحدات وتضارب حجوزات الوسطاء الخارجيين | **مصفوفة وحدات حية** محمية بأقفال Redis الموزعة، وحجوزات وسطاء بعداد زمني (`BrokerUnitHold`) تتحرر تلقائياً عند انتهاء المهلة أو تتحول لعقد بيع. |
| أخطاء العقود اليدوية وغياب الرؤية المستقبلية للسيولة والشيكات | **مصمم عقود A4** مع محرك **التفقيط المالي العربي** التلقائي، ودورة حياة كاملة للشيكات البنكية، وتوقعات تدفقات نقدية تمتد من **30 يوماً حتى 6 سنوات**. |
| ضغط الاتصالات على خدمة العملاء بعد التعاقد للاستفسار عن الأقساط والإنشاءات | **الركيزة الرابعة (`client_portal`)**: بوابة ذاتية للمشتري بدخول OTP برقم الهاتف لمتابعة الأقساط والشيكات ومراحل البناء وجلسات الاستلام والـ Snagging وتذاكر الصيانة. |
| بطء استخراج التقارير التنفيذية من عشرات الشاشات والجداول | **المساعد التنفيذي الذكي (Google Gemini 2.5 Flash)**: تحليلات فورية عبر Text-to-SQL محصّن للقراءة فقط، رسومات Chart.js، وتنفيذ إجراءات CRM بموافقة بشرية وتقارير PDF. |

---

<a id="flagship-capabilities"></a>
## ✨ الركائز والمميزات المحورية (Flagship Capabilities)

### 🏢 1. عزل قواعد البيانات لكل شركة وحوكمة الباقات (`saas_master`, `settings_app`)
صُمم النظام ليعمل بكفاءة سواء لشركة تطوير عقاري كبرى أو لمشغل SaaS يدير عشرات الشركات العقارية من خادم واحد مع عزل مادي كامل للبيانات:
- **عزل `Database-per-Tenant`**: لكل شركة قاعدة بيانات PostgreSQL 16 مستقلة باسم `aqar_<slug>`، ما يمنع تداخل البيانات أو تسربها عبر الاستعلامات على مستوى المعمارية ذاتها.
- **التهيئة الآلية الكاملة (Automated Provisioning)**: إنشاء قاعدة البيانات وتطبيق الهجرات وزرع الباقات وتعيين النطاق الفرعي وحساب المدير العام وإصدار شهادة SSL في خطوة واحدة من لوحة `saas_master` أو عبر أداة `scripts/provision_tenant.py`.
- **خطط الاشتراك وبوابات الميزات (`@require_module`)**: أربع باقات مرنة (`starter`, `pro`, `enterprise`, `custom`) تتحكم برمجياً في إتاحة الموديولات لكل شركة (الذكاء الاصطناعي، السنترال، واتساب، SMS، إعلانات ميتا، الأتمتة، الشيكات، العمولات والبروكرز، والتقارير المتقدمة) عبر المزخرف `@require_module` الذي يعيد استجابة `403` منظمة للواجهات العادية وطلبات HTMX/JSON.
- **حوكمة الحدود والموارد المالية**: ضبط الحد الأقصى للمستخدمين (`max_users`)، وحصة التوكنز الشهرية للذكاء الاصطناعي مع إمكانية الشحن الإضافي، وحصة مساحة التخزين بالجيجابايت، مع متابعة الإيراد الشهري المتكرر (MRR) وتعليق أو تفعيل الشركات وأخذ نسخ احتياطية مضغوطة ومشفرة.

### 🏠 2. الركيزة الرابعة — بوابة المشتري وخدمات ما بعد البيع (`client_portal`)
تحوّل العلاقة مع المشتري بعد التوقيع من مكالمات متابعة مرهقة إلى تجربة رقمية شفافة ترفع ثقة العملاء في المطور العقاري:
- **دخول آمن بدون كلمة مرور (OTP Login)**: يتحقق المشتري برقم هاتفه المسجل عبر رمز مؤقت من 6 أرقام صالح لـ **5 دقائق** مع إبطال تلقائي لأي رموز سابقة، وتحديد معدل الطلبات (Rate Limiting)، وقفل الرمز بعد تجاوز **5 محاولات** خاطئة.
- **كشف الحساب المالي للأقساط والشيكات**: استعراض حي لكل الوحدات المتعاقد عليها، والمدفوعات المسددة، والأقساط القادمة والمتأخرة، وتفاصيل الشيكات البنكية المرتبطة بكل عقد.
- **متابعة مراحل الإنشاءات بالصور المحمية**: نشر تحديثات دورية لمراحل التنفيذ ونسب الإنجاز الميدانية لكل مشروع، مدعومة بمعارض صور ولقطات موقع محفوظة في مسارات Cloudflare R2 الخاصة.
- **جلسات الاستلام الرقمي وقائمة الملاحظات الفنية (`Snagging`)**: جدولة مواعيد معاينة واستلام الوحدات، وتسجيل الملاحظات الفنية عبر 8 تصنيفات هندسية (دهانات، سباكة، كهرباء، نجارة، ألوميتال، أرضيات، تكييف، وأخرى) مع صور قبل الإصلاح وبعده واعتماد التوقيع الإلكتروني لمحضر الاستلام.
- **تذاكر ما بعد البيع وبراءة الذمة**: نظام تذاكر متكامل لطلبات المخالصة وشهادات السداد وبراءة الذمة، وطلبات التنازل وإعادة البيع، والتعديلات المعمارية، وبلاغات الصيانة والضمان مع سجل محادثات ثنائي وملاحظات داخلية خاصة بفريق العمل.

### 🤝 3. بوابة شركاء البروكرز متعددة المستويات وحجز الوحدات (`brokers`)
بيئة عمل خارجية مستقلة ومعزولة تماماً لشركات الوساطة العقارية الشريكة تحمي بيانات المطور وتسرّع وتيرة المبيعات:
- **فصل هرمي لصلاحيات الوكالة**: تفريق واضح بين مدير شركة البروكر (`broker_admin`) الذي يدير فريقه ويراقب الأداء والعمولات، وبين مندوب المبيعات (`broker_agent`) المقيد بعملائه وحجوزاته فقط.
- **تقييد المشاريع المسموحة (`allowed_projects`)**: لا يرى البروكر أو مندوبوه إلا المشاريع والوحدات المصرح لشركتهم بتسويقها، مع عزل صارم عن العقود الداخلية والمستندات المالية للمطور.
- **العمولات المقسّمة والمستقلة (Split Commissions)**: احتساب آلي مستقل لحصة شركة البروكر وحصة المندوب المنفذ للصفقة، مع سياسات استحقاق مرنة (أول صفقة للعميل فقط أو جميع الصفقات مدى الحياة) ودورة اعتماد وصرف منظمة.
- **تجميد الوحدات بعداد زمني حي (`BrokerUnitHold`)**: تمكين البروكر من حجز وحدة متاحة مؤقتاً بمهلة محددة (24 إلى 72 ساعة) مع سقف للحجوزات النشطة، وتحرير تلقائي للوحدة فور انتهاء العداد أو تحويل الحجز مباشرة إلى عقد بيع داخل النظام، إلى جانب روابط مخزون حي موقّتة عبر UUID لتسجيل العملاء بسرعة.

### ☁️ 4. محرك التخزين السحابي المعزول Cloudflare R2 ودعم BYOS (`common`)
بنية تخزين مؤسسية تستغني عن تخزين الملفات الحساسة على قرص الخادم المحلي وتزيل تكاليف نقل البيانات بالكامل (`$0 Egress`):
- **مسارات معزولة لكل شركة**: تُحفظ العقود وبطاقات الهوية وصور الشيكات والتسجيلات الصوتية وتحديثات البناء داخل بادئات معزولة لكل شركة (`tenants/<slug>/...`) على Cloudflare R2.
- **دعم BYOS وحصص المساحة**: مرونة كاملة بين استخدام حاوية R2 المركزية للمنصة أو ربط حساب Cloudflare R2 / S3 مستقل خاص بالشركة (`Bring Your Own Storage`)، مع متابعة وتطبيق حصة الجيجابايت المقررة لكل باقة.
- **وكيل وسائط محكم (`Fail-Closed Presigned Media Proxy`)**: تمر كل طلبات تحميل الملفات عبر المسار المحمي `/media/secure/<filepath>` الذي ينظّف المسار لمنع هجمات Path Traversal/LFI، ويتحقق من تطابق الشركة (`current_tenant.slug`)، ويحجب المستندات الداخلية عن البروكرز الخارجيين، ويفحص صلاحية الموديول (مالية، شيكات، عملاء، VoIP) قبل إصدار رابط موقّع (Presigned URL) تنتهي صلاحيته خلال **15 دقيقة فقط (`900` ثانية)**.

### 🤖 5. المساعد التنفيذي الذكي بـ Google Gemini 2.5 Flash (`ai_assistant`)
محلل بيانات ومساعد تشغيلي مدمج داخل النظام يفهم لغة المبيعات والمالية العقارية بالعربية والإنجليزية:
- **تحليلات Text-to-SQL بقائمة بيضاء صارمة**: يحوّل أسئلة الإدارة التنفيذية إلى استعلامات SQL دقيقة تمر عبر طبقة تحقق صارمة للقراءة فقط (`SELECT` فقط على الجداول المسموحة، مع حظر كامل لأوامر DDL/DML والاستعلامات المتعددة وجداول كلمات المرور والصلاحيات).
- **رسومات Chart.js تفاعلية وذاكرة محادثة**: يعرض النتائج في جداول منظمة ومخططات بيانية ديناميكية (أعمدة، خطوط، دائرية) مع حفظ سياق الجلسة (`AIChatSession` / `AIChatMessage`) لمتابعة الأسئلة التراكمية.
- **تنفيذ إجراءات CRM بموافقة بشرية (`Pending Actions`)**: لا يقتصر على القراءة؛ بل يقترح إجراءات تشغيلية (مثل تسجيل عميل، جدولة متابعة، أو تحديث حالة) ويعرضها للمستخدم في بطاقة تأكيد تفاعلية قبل التنفيذ الفعلي (Human-in-the-Loop).
- **ترشيح الوحدات وتقارير PDF وباقات BYOK**: ترشيح ذكي لأفضل الوحدات المناسبة لميزانية ومواصفات العميل، وتوليد تقارير PDF تنفيذية عربية مصممة بخط **Cairo**، مع دعم إدخال مفتاح العميل الخاص (`BYOK`) أو العمل ضمن حصة التوكنز الشهرية للباقة.

### 📞 6. سنترال وكول سنتر VoIP / WebRTC مدمج (`voip`)
منظومة اتصال هجينة تربط السنترالات المحلية والسحابية مباشرة بملف العميل ومسار المبيعات:
- **WebRTC Softphone و 5+ مزودي اتصال**: اتصال مباشر من المتصفح عبر WebRTC (`wss://.../ws`) بالإضافة لدعم كامل لـ **Asterisk AMI / FreePBX** المحلي، وبوابات شرائح **Grandstream GSM Gateway**، وخطوط **WE / Vodafone SIP Trunks** المصرية، والسنترالات السحابية **Twilio Voice** و **Zadarma Cloud PBX** (مع وضع محاكاة `Mock Simulator` للتجربة).
- **توجيه ذكي وجدول ساعات عمل**: أربع استراتيجيات لتوزيع المكالمات الواردة: البائع المخصص للعميل أولاً (**Sticky / Dedicated Agent**)، والتوزيع التدويري (**Round-Robin**)، وموازنة الحمل (**Workload**)، والرنين الجماعي (**Ring-All**)، مع إجراءات تلقائية خارج أوقات الدوام (رسالة صوتية + إنشاء عميل، أو رد واتساب بالكتالوج، أو تحويل لموبايل المناوب).
- **سجل CDR وتسجيل المكالمات والتحليل بالذكاء الاصطناعي**: إظهار بطاقة العميل لحظياً عند الرنين، وتوثيق كامل سجلات المكالمات (CDR) والتسجيلات الصوتية المحمية على R2، مع تفريغ وتحليل تلقائي للمكالمات عبر Gemini AI.
- **لوحة المكالمات الفائتة مع SLA واعتذار واتساب آلي**: إنشاء تلقائي لملف عميل عند اتصال رقم غير مسجل، ومتابعة مهلة معاودة الاتصال (**SLA افتراضياً 15 دقيقة**)، وإرسال رسالة اعتذار وترحيب فورية عبر واتساب للمكالمات التي لم يُرد عليها.

### 📣 7. استقطاب العملاء والقنوات المتعددة ومحرك الأتمتة (`meta_leads`, `whatsapp`, `sms`, `leads`, `pipeline`, `automation`)
تغطية متكاملة لكل قنوات التواصل التسويقي والبيعي في منظومة واحدة دون فقدان أي عميل محتمل:
- **إعلانات ميتا الفورية (`meta_leads`)**: استقبال عملاء Facebook و Instagram Lead Ads لحظياً عبر Webhooks موثقة بتوقيع `HMAC-SHA256` في أقل من **3 ثوانٍ**، مع ربط مرن للحقول ومنع التكرار والإسناد التلقائي للبائعين.
- **إدارة العملاء وكانبان المبيعات (`leads`, `pipeline`)**: فحص فوري لتكرار الهواتف عبر `/api/check-phone/`، ونظام نقاط لتقييم جودة العملاء (**Lead Scoring**)، وتوزيع دوار عادل، وتنبيهات تلقائية للعملاء الراكدين (Stale Leads)، ولوحة كانبان بالسحب والإفلات مع توثيق أسباب خسارة الصفقات.
- **6+ بوابات رسائل نصية (`sms`)**: تكامل جاهز مع **VictoryLink** و **SMS Misr** و **Vodafone Egypt** و **Orange Egypt** و **CEQUENS** و **Twilio** بالإضافة لأي بوابة **Generic HTTP / REST API** مخصصة (ووضع `Mock`)، مع قوالب ديناميكية وحملات جماعية غير متزامنة عبر Celery.
- **واتساب الأعمال ومحرك الأتمتة (`whatsapp`, `automation`)**: ربط رسمي مع **WhatsApp Business Cloud API** لإرسال القوالب المعتمدة وعروض الأسعار والعقود بضغطة زر، مدعوماً بمحرك قواعد أتمتة مشروط يطلق التنبيهات والمهام والرسائل تلقائياً عند تغير المراحل أو اقتراب مواعيد التحصيل.

### 📜 8. مصفوفة الوحدات والأقفال الموزعة والعقود بالتفقيط العربي والشيكات والتدفقات (`projects`, `payments`, `cheques`, `reports`, `commissions`)
القلب المالي والهندسي لإدارة المخزون والعقود والسيولة النقدية بدقة محاسبية:
- **مصفوفة الوحدات والأقفال الموزعة (`projects`)**: خريطة بصرية حية للأبراج والأدوار وحالات التوافر ووحدات إعادة البيع (**Resale**) وصفحات عرض تسويقية عامة للمشاريع، محمية بـ **أقفال Redis الموزعة** لمنع تعارض الحجز أو البيع المزدوج في لحظة الذروة.
- **العقود القانونية ومحرك التفقيط العربي (`payments`)**: مصمم قوالب عقود **A4** احترافي يدعم خطي **Cairo** و **Amiri** والإطارات والعلامات المائية، مع **محرك التفقيط المالي العربي** التلقائي لتحويل الأرقام إلى حروف قانونية دقيقة، وتوليد جداول الأقساط وغرامات التأخير وإيصالات السداد.
- **حوافظ الشيكات وتوقع التدفقات والعمولات (`cheques`, `reports`, `commissions`)**: تتبع كامل لدورة حياة الشيكات البنكية (تحت التحصيل، محصّل، مرتجع، مستبدل) وحوافظ الإيداع وتنبيهات الاستحقاق، مع لوحة **توقعات التدفقات النقدية من 30 يوماً حتى 6 سنوات** قابلة للتصدير إلى **Excel** منسّق، ونظام عمولات مبيعات داخلية وربط بالتارجت الشهري للفريق والأفراد.

---

<a id="visual-tour"></a>
## 📸 جولة مرئية شاملة داخل النظام

تغطي اللقطات التالية **جميع الواجهات الحقيقية السبع** من داخل بيئة التشغيل الفعلية لـ AQAR CRM:

| 1. لوحة التحكم التنفيذية (Executive Dashboard) | 2. المساعد التنفيذي الذكي (Gemini AI Copilot) |
| :---: | :---: |
| <img src="docs/images/dashboard.png" alt="لوحة التحكم التنفيذية" width="100%" /> | <img src="docs/images/ai-copilot.png" alt="المساعد التنفيذي الذكي" width="100%" /> |
| *ملخص فوري لحجم المبيعات، والتحصيلات، والعملاء النشطين، وحالة المخزون العقاري ومؤشرات الأداء اليومية.* | *تحليل مالي وبيعي باللغة العربية عبر Text-to-SQL محصّن، رسومات Chart.js تفاعلية، وتنفيذ إجراءات CRM وتقارير PDF.* |

| 3. مسار المبيعات وإدارة العملاء (Kanban Pipeline) | 4. مصفوفة الوحدات العقارية الحية (Units Matrix) |
| :---: | :---: |
| <img src="docs/images/leads-pipeline.png" alt="مسار المبيعات ولوحة كانبان" width="100%" /> | <img src="docs/images/units-matrix.png" alt="مصفوفة الوحدات العقارية" width="100%" /> |
| *سحب وإفلات للصفقات بين المراحل، فحص فوري لتكرار الهواتف، Lead Scoring، وتنبيهات الإهمال والركود.* | *عرض بصري للمباني والأدوار وحالات التوافر مع أقفال Redis ضد البيع المزدوج وحجوزات البروكرز المؤقتة.* |

| 5. العقود القانونية وسجل الأقساط (Installments Ledger) | 6. حملات الرسائل النصية متعددة البوابات (SMS Campaigns) |
| :---: | :---: |
| <img src="docs/images/installments-ledger.png" alt="العقود وجداول الأقساط" width="100%" /> | <img src="docs/images/sms-campaigns.png" alt="حملات الرسائل النصية SMS" width="100%" /> |
| *مصمم عقود A4 بالتفقيط العربي التلقائي، وجداول الأقساط والدفعات والغرامات والإيصالات الرسمية.* | *إدارة 6+ بوابات SMS، وقوالب رسائل ديناميكية بالمتغيرات، وإرسال جماعي عبر Celery مع تتبع التسليم.* |

<div align="center">

| 7. توقعات التدفقات النقدية والسيولة (Cashflow Forecast) |
| :---: |
| <img src="docs/images/cashflow-forecast.png" alt="تقرير التدفقات النقدية" width="85%" /> |
| *رؤية استشرافية للتحصيلات المتوقعة من الأقساط والشيكات تمتد من 30 يوماً حتى 6 سنوات مع التصدير الفوري إلى Excel.* |

</div>

---

<a id="architecture"></a>
## 🏛️ المخططات المعمارية للنظام

### المخطط 1 — الهيكلية السحابية وعزل قواعد البيانات و R2 وحاويات Docker

</div>

```mermaid
graph TD
    Clients["الموظفون / البروكرز / المشترون / تطبيقات الجوال"] -->|"HTTPS / WSS"| CF["Cloudflare CDN & WAF"]
    CF -->|"Wildcard *.example.com"| Nginx["Nginx 1.25 Reverse Proxy + Certbot SSL"]

    subgraph Docker["بيئة Docker Compose محصنة (Non-Root appuser)"]
        Nginx -->|"HTTP / ASGI"| Web["Django 5.1 (Gunicorn + Uvicorn Workers)"]
        Nginx -->|"WebSockets"| Channels["Django Channels ASGI"]

        Web -->|"Cache, Distributed Locks & Broker"| Redis[("Redis 7 — Password Protected")]
        Channels --> Redis
        Redis --> Worker["Celery 5.6 Workers"]
        Redis --> Beat["Celery Beat (DatabaseScheduler)"]

        Web -->|"قاعدة التحكم المركزية"| MasterDB[("PostgreSQL 16: aqar_master")]
        Web -->|"قاعدة شركة أ المعزولة"| TenantA[("PostgreSQL 16: aqar_tenant_a")]
        Web -->|"قاعدة شركة ن المعزولة"| TenantN[("PostgreSQL 16: aqar_tenant_n")]
    end

    Web -->|"Allowlisted Read-Only SQL & Copilot"| Gemini["Google Gemini 2.5 Flash"]
    Web -->|"Fail-Closed Proxy -> 15m Presigned URLs"| R2["Cloudflare R2 Private Storage / BYOS"]
    Worker -->|"pg_dump.sql.gz + Off-site Sync"| R2
    Worker -->|"rclone Sync"| GDrive["Google Drive Backups"]
    Web <-->|"HMAC-SHA256 Signed Webhooks"| External["Meta Lead Ads / WhatsApp / 6+ SMS / 5+ VoIP"]
    Web -->|"SMTP / Office 365"| Mail["Corporate Email Server"]
    Web -->|"APM & Error Tracking"| Sentry["Sentry / GlitchTip"]
```

<div dir="rtl" align="right">

### المخطط 2 — خريطة عزل البوابات الأربعة وحدود الصلاحيات

</div>

```mermaid
graph LR
    subgraph Entry["نقاط الدخول المعزولة (4 Portals)"]
        P1["بوابة فريق الشركة (CRM Staff) — /"]
        P2["بوابة شركاء البروكرز (Broker Portal) — /brokers/portal/login/"]
        P3["بوابة المشتري وما بعد البيع (Client Portal) — /portal/"]
        P4["لوحة إدارة المنصة (SaaS Master) — /saas-master/"]
    end

    subgraph Auth["طبقة المصادقة والتحقق"]
        A1["Session / JWT + RBAC + @require_module"]
        A2["Broker Session (broker_admin / broker_agent)"]
        A3["Passwordless Phone OTP (6-Digit, 5m TTL, Lockout)"]
        A4["Superuser Platform Operator Auth"]
    end

    subgraph Scope["نطاق البيانات المصرح به"]
        S1["كامل موديولات الشركة + المخزون + العقود + التقارير + AI + VoIP"]
        S2["المشاريع المصرح بها فقط (allowed_projects) + BrokerUnitHold + العمولات المقسمة"]
        S3["عقود وأقساط وشيكات المشتري فقط + مراحل البناء + Snagging + تذاكر الصيانة"]
        S4["إنشاء الشركات + الباقات + max_users + حصص R2 والتوكنز + النسخ الاحتياطي"]
    end

    Media["وكيل الوسائط الآمن (/media/secure/...) — Fail-Closed 15m R2 Presigned URL"]

    P1 --> A1 --> S1
    P2 --> A2 --> S2
    P3 --> A3 --> S3
    P4 --> A4 --> S4

    S1 -->|"تحقق من الشركة + صلاحية الموديول"| Media
    S2 -->|"حجب تلقائي للعقود والشيكات والتسجيلات"| Media
    S3 -->|"صور البناء وملاحظات الاستلام الخاصة بالوحدة"| Media
```

<div dir="rtl" align="right">

---

<a id="apps-matrix"></a>
## 📦 مصفوفة تطبيقات النظام الكاملة (23 تطبيق Django)

| # | التطبيق (`App`) | المسار الأساسي | المسؤولية والمزايا الرئيسية |
| :-: | :--- | :--- | :--- |
| 1 | **`saas_master`** | `/saas-master/` | اللوحة المركزية لمشغل SaaS، التهيئة الآلية لقواعد بيانات الشركات، الباقات، بوابات الميزات، حدود المستخدمين والتوكنز، متابعة MRR والنسخ الاحتياطي. |
| 2 | **`client_portal`** | `/portal/` | **الركيزة الرابعة — بوابة المشتري وما بعد البيع**: دخول OTP، كشف الأقساط والشيكات، مراحل الإنشاءات على R2، جلسات الاستلام والـ Snagging بالتوقيع الرقمي، وتذاكر الصيانة وبراءة الذمة. |
| 3 | **`brokers`** | `/brokers/` | **بوابة البروكرز متعددة المستويات**: فصل `broker_admin` عن `broker_agent`، تقييد `allowed_projects`، العمولات المقسّمة، حجز الوحدات المؤقت (`BrokerUnitHold`)، وروابط المخزون الحية. |
| 4 | **`common`** | `/media/secure/` | **محرك تخزين Cloudflare R2 المعزول**: مسارات خاصة لكل شركة، دعم BYOS، فرض حصص الجيجابايت، ووكيل الوسائط Fail-Closed بروابط موقّعة لمدة 15 دقيقة. |
| 5 | **`ai_assistant`** | `/ai/` | **المساعد التنفيذي الذكي (Gemini 2.5 Flash)**: تحليلات Text-to-SQL للقراءة فقط، رسومات Chart.js، إجراءات CRM مؤكدة بشرياً، ترشيح الوحدات، تقارير PDF بخط Cairo، ودعم BYOK. |
| 6 | **`projects`** | `/projects/` | المشاريع والمراحل والمباني، **مصفوفة الوحدات الحية**، أقفال Redis لمنع البيع المزدوج، وحدات إعادة البيع (Resale)، حاسبات الأسعار، وصفحات العرض العامة. |
| 7 | **`leads`** | `/leads/` | إدارة العملاء المحتملين، فحص تكرار الهواتف، التوزيع الدوار الآلي، نظام Lead Scoring، الاستيراد والتصدير من Excel، وتنبيهات العملاء الراكدين. |
| 8 | **`pipeline`** | `/pipeline/` | لوحة كانبان تفاعلية بالسحب والإفلات، تخصيص مراحل البيع، سجل الانتقال التاريخي، أسباب خسارة الصفقات، وتحليل معدلات التحويل. |
| 9 | **`payments`** | `/contracts/` | **العقود القانونية والأقساط**: مصمم عقود A4 بخطوط Cairo/Amiri وعلامة مائية، **محرك التفقيط المالي العربي**، جداول الأقساط، الغرامات، وإيصالات السداد. |
| 10 | **`cheques`** | `/cheques/` | دورة حياة الشيكات البنكية، حوافظ التحصيل والإيداع، حالات التحصيل والارتجاع والاستبدال، سجل إجراءات كل شيك، وتنبيهات الاستحقاق الآلية. |
| 11 | **`reports`** | `/reports/` | مؤشرات الأداء التنفيذية، **توقعات التدفقات النقدية (30 يوماً حتى 6 سنوات)**، تحليل أداء الفرق والمشاريع والمخزون، وتصدير Excel منسّق. |
| 12 | **`commissions`** | `/commissions/` | خطط عمولات فريق المبيعات الداخلي، الاحتساب التلقائي عند التعاقد، دورة الاعتماد والصرف، ومراقبة التارجت الشهري للأفراد والفرق. |
| 13 | **`client_requests`** | `/requests/` | توثيق طلبات الشراء غير المتوفرة حالياً ومطابقتها دورياً عبر Celery مع إشعار فوري للبائع عند توفر وحدة مطابقة. |
| 14 | **`voip`** | `/voip/` | **سنترال VoIP و WebRTC**: اتصال من المتصفح، دعم Asterisk/Grandstream/SIP Trunks/Twilio/Zadarma، التوجيه الذكي، سجل CDR والتسجيلات، وتحليل المكالمات الفائتة مع SLA واعتذار واتساب. |
| 15 | **`sms`** | `/sms/` | **نظام الرسائل النصية متعدد البوابات**: دعم 6+ مزودين (VictoryLink، SMS Misr، Vodafone، Orange، CEQUENS، Twilio، Generic HTTP)، قوالب متغيرة، وحملات مجدولة عبر Celery. |
| 16 | **`whatsapp`** | `/whatsapp/` | التكامل مع WhatsApp Business Cloud API، القوالب المعتمدة، إرسال العقود وعروض الأسعار بضغطة زر، الحملات الآلية، واستقبال Webhooks موثقة. |
| 17 | **`meta_leads`** | `/meta-leads/` | استقبال فوري لعملاء Facebook & Instagram Lead Ads عبر Webhooks بتوقيع HMAC-SHA256، ربط الحقول، منع التكرار، والإسناد التلقائي. |
| 18 | **`automation`** | `/automation/` | محرك قواعد الأتمتة المشروطة لإرسال التنبيهات والرسائل وتغيير المسؤولين وإنشاء المهام تلقائياً عند أحداث المبيعات والتحصيل. |
| 19 | **`activities`** | `/activities/` | إدارة المكالمات والمعاينات والاجتماعات مع تقويم FullCalendar عربي (شهري/أسبوعي/قائمة) وتنبيهات المواعيد والمتأخرات. |
| 20 | **`notifications`** | `/notifications/` | إشعارات لحظية عبر WebSockets (Django Channels + Redis)، عداد غير المقروء، بث موجه حسب الأدوار، وتنظيف دوري للسجلات القديمة. |
| 21 | **`accounts`** | `/` | نظام صلاحيات مرن (RBAC) للأدوار الإدارية والمبيعات والمالية والتحصيل والوسطاء، وإدارة الملف الشخصي، وتغيير كلمة المرور، ومصادقة JWT. |
| 22 | **`settings_app`** | `/settings/` | الهوية البصرية للشركة، العملات والقوائم الديناميكية، البيانات القانونية، لوحة مهام Celery Beat، بوابات الميزات `@require_module`، ودعم PWA (`/manifest.json` و `/sw.js`). |
| 23 | **`audit`** | `/audit/` | سجل رقابي غير قابل للتعديل عبر `django-auditlog` يوثّق كل تغيير على العقود والدفعات والعملاء والصلاحيات بالوقت والمستخدم وعنوان IP. |

---

<a id="security"></a>
## 🔒 معمارية الأمان والتحصين الإنتاجي

يعتمد **AQAR CRM** على مبدأ **الدفاع متعدد الطبقات (Defense-in-Depth)** لحماية البيانات المالية والعقارية؛ للاطلاع على سياسة الإبلاغ المسؤول عن الثغرات راجع [سياسة الأمان (SECURITY.md)](SECURITY.md):

| طبقة الحماية | الآلية الهندسية المطبّقة في النظام |
| :--- | :--- |
| **عزل قواعد البيانات** | قاعدة PostgreSQL 16 مستقلة لكل شركة (`aqar_<slug>`) تمنع التسرب عبر الاستعلامات (Cross-Tenant Leakage) معمارياً. |
| **حماية SQL للمساعد الذكي** | قائمة بيضاء صارمة (Allowlisted Read-Only Guardrail) تسمح بـ `SELECT` فقط على الجداول المصرح بها وتمنع DDL/DML والجداول الحساسة والاستعلامات المتعددة. |
| **توثيق Webhooks تشفيرياً** | التحقق الإلزامي من تواقيع `HMAC-SHA256` لجميع طلبات WhatsApp Cloud API و Meta Lead Ads و VoIP قبل أي معالجة. |
| **وكيل وسائط Fail-Closed** | مسار `/media/secure/` ينقّح المسارات ضد Path Traversal/LFI، يتحقق من الشركة والدور والموديول، ويحجب الملفات الداخلية عن البروكرز قبل إصدار رابط R2 موقّع لـ 15 دقيقة. |
| **عزل البوابات والصلاحيات** | فصل صارم بين جلسات الموظفين (RBAC + `@require_module`)، ووكالات البروكرز (`allowed_projects`)، وحسابات المشترين (`client_portal`). |
| **تحصين دخول OTP** | رموز من 6 أرقام بصلاحية 5 دقائق، إبطال الرموز السابقة فور إصدار رمز جديد، تقييد معدل الطلبات، وقفل المحاولة بعد 5 إخفاقات. |
| **منع هجمات SSRF** | فحص الروابط الخارجية ومنع الوصول إلى الشبكات الخاصة (`127.0.0.0/8`, `10.0.0.0/8`, `169.254.169.254` وغيرها) في Webhooks والاتصالات الخارجية. |
| **أمن الحاويات والـ API** | تشغيل حاويات Docker بمستخدم غير مميز (`appuser`) بدون صلاحيات Root، وحماية Redis بكلمة مرور إلزامية، وتوثيق JWT للـ API، وحصر `/api/docs/` و `/api/redoc/` للمديرين (`IsAdminUser`). |
| **التدقيق الرقابي غير القابل للتعديل** | تسجيل آلي لكل العمليات الحساسة عبر `django-auditlog` مع تعقيم مدخلات أدوات الـ CLI (`shell=False` وتعبيرات regex صارمة لمنع Command Injection). |

---

<a id="how-to-run"></a>
## ⚡ دليل التشغيل خطوة بخطوة (How to Run)

### أولاً — التشغيل المحلي للتطوير (Local Development)

**المتطلبات الأساسية**: `Python 3.12+`، و `Git`، و `Redis 7+` (اختياري للتصفح الأساسي ومطلوب لـ WebSockets و Celery).

#### على نظام Windows (PowerShell):

</div>

```powershell
# 1. استنساخ المستودع
git clone https://github.com/AhmedKhalid0/AQARCRM.git
cd AQARCRM

# 2. إنشاء وتفعيل البيئة الافتراضية
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. تثبيت الاعتماديات
python -m pip install --upgrade pip
pip install -r requirements/base.txt
pip install -r requirements/testing.txt

# 4. نسخ ملف البيئة المحلي
Copy-Item .env.example .env

# 5. تطبيق الهجرات وزرع البيانات التجريبية والباقات الافتراضية
python manage.py migrate
python manage.py seed_data
python manage.py seed_default_plans

# 6. تشغيل الخادم المحلي
python manage.py runserver
```

<div dir="rtl" align="right">

#### على أنظمة Linux / macOS:

</div>

```bash
# 1. استنساخ المستودع
git clone https://github.com/AhmedKhalid0/AQARCRM.git
cd AQARCRM

# 2. إنشاء وتفعيل البيئة الافتراضية
python3 -m venv venv
source venv/bin/activate

# 3. تثبيت الاعتماديات
pip install --upgrade pip
pip install -r requirements/base.txt
pip install -r requirements/testing.txt

# 4. نسخ ملف البيئة المحلي
cp .env.example .env

# 5. تطبيق الهجرات وزرع البيانات التجريبية والباقات الافتراضية
python manage.py migrate
python manage.py seed_data
python manage.py seed_default_plans

# 6. تشغيل الخادم المحلي
python manage.py runserver
```

<div dir="rtl" align="right">

> **بيانات الدخول الافتراضية للتطوير المحلي** (بعد تشغيل `python manage.py seed_data`):
> - **الرابط**: `http://127.0.0.1:8000`
> - **اسم المستخدم**: `admin` | **كلمة المرور**: `admin123456` *(للتطوير المحلي فقط — غيّرها فوراً في أي بيئة مشتركة أو إنتاجية)*.

---

### ثانياً — تشغيل بيئة الإنتاج عبر Docker Compose (الموصى به)

</div>

```bash
# 1. استنساخ المشروع والانتقال لمجلده
git clone https://github.com/AhmedKhalid0/AQARCRM.git
cd AQARCRM

# 2. إنشاء ملف بيئة الإنتاج وتعديل كافة الأسرار وكلمات المرور (DB_PASSWORD و REDIS_PASSWORD إلزاميان)
cp .env.production.example .env

# 3. بناء وتشغيل مكدس الإنتاج الكامل في الخلفية
docker compose up -d --build

# 4. تهيئة قاعدة البيانات والملفات الثابتة والباقات وحساب المدير العام
docker compose exec -T web python manage.py migrate --noinput
docker compose exec -T web python manage.py collectstatic --noinput
docker compose exec -T web python manage.py seed_default_plans
docker compose exec -it web python manage.py createsuperuser
```

<div dir="rtl" align="right">

#### جدول خدمات Docker الإنتاجية (`docker-compose.yml`)

| الخدمة (`Service`) | الصورة / المحرك | المنفذ المعلَن (`Ports`) | الدور التشغيلي داخل المكدس |
| :--- | :--- | :---: | :--- |
| **`postgres`** | `postgres:16-alpine` | `127.0.0.1:5432` | محرك PostgreSQL 16 المركزي (`aqar_master`) + قواعد بيانات الشركات المعزولة |
| **`redis`** | `redis:7-alpine` | `127.0.0.1:6379` | وسيط Celery، طبقة Django Channels، الكاش، وأقفال حجز الوحدات الموزعة (بكلمة مرور إلزامية) |
| **`web`** | `Dockerfile` (`python:3.12-slim`) | داخلي `8000` | تطبيق Django 5.1 ASGI يعمل عبر `Gunicorn + UvicornWorker` (4 عمال، غير Root `appuser`) |
| **`celery_worker`** | `Dockerfile` | داخلي | معالجة المهام غير المتزامنة (حملات SMS، واتساب، النسخ الاحتياطي، مطابقة الطلبات، التحليلات) |
| **`celery_beat`** | `Dockerfile` | داخلي | مجدول المهام الدورية عبر `django_celery_beat.schedulers:DatabaseScheduler` |
| **`nginx`** | `nginx:1.25-alpine` | `80`, `443` | الوكيل العكسي وتوزيع WebSockets وتقديم `staticfiles` (دون كشف الوسائط الخاصة مباشرة) |
| **`certbot`** | `certbot/certbot:latest` | داخلي | إصدار وتجديد شهادات SSL تلقائياً عبر Let's Encrypt كل 12 ساعة |

---

### ثالثاً — تشغيل بيئة المعاينة المعزولة (Staging)

توفر بيئة `docker-compose.staging.yml` مكدساً معزولاً بالكامل لاختبار التحديثات قبل الإنتاج دون أي تعارض مع المنافذ الإنتاجية:

</div>

```bash
# 1. نسخ ملف إعدادات المعاينة وتعيين كلمات المرور
cp .env.staging.example .env.staging

# 2. تشغيل مكدس Staging على المنفذ 8080 (HTTP) و 8443 (HTTPS)
docker compose -f docker-compose.staging.yml up -d --build
```

<div dir="rtl" align="right">

> **منافذ بيئة Staging المعزولة**: تطبيق الويب عبر Nginx على `http://localhost:8080` (`8443` لـ HTTPS)، و `postgres_staging` على `127.0.0.1:5433`، و `redis_staging` على `127.0.0.1:6380`.

---

### رابعاً — أدوات إدارة الشركات عبر سطر الأوامر (`Multi-Tenant CLI`)

تأتي المنظومة بأدوات CLI محصّنة (`shell=False` + تحقق صارم من الـ slug والنطاق) لإدارة دورة حياة الشركات العقارية بالكامل:

</div>

```bash
# 1. إنشاء شركة عقارية جديدة بقاعدة بيانات معزولة (aqar_horizon_dev) ونطاق وباقة ومدير عام
python scripts/provision_tenant.py \
  --slug horizon_dev \
  --name "شركة الأفق للتطوير العقاري" \
  --domain horizon.example.com \
  --plan pro \
  --admin-email admin@horizon.example.com \
  --admin-password "ChangeMeStrongPass123!"
# أضف العلم --ssl لإصدار شهادة HTTPS تلقائياً عبر Certbot

# 2. أخذ نسخة احتياطية مضغوطة (.sql.gz) لشركة محددة أو لكل الشركات مع الرفع إلى R2 و Google Drive
python scripts/backup_tenant.py --slug horizon_dev
python scripts/backup_tenant.py --all

# 3. تعليق أو إعادة تفعيل أو تحويل اشتراك شركة (active | suspended | expired | trial)
python scripts/suspend_tenant.py --slug horizon_dev --status suspended
python scripts/suspend_tenant.py --slug horizon_dev --status active
```

<div dir="rtl" align="right">

---

### خامساً — مرجع متغيرات البيئة (`.env.production.example`)

| المجموعة | المتغيرات (`Environment Variables`) | الوصف والدور |
| :--- | :--- | :--- |
| **نواة Django** | `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `ENVIRONMENT` | إعدادات الأمان الإنتاجية (`DEBUG=False`) والنطاقات المسموحة وأصول CSRF الموثوقة. |
| **قاعدة PostgreSQL** | `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | اتصال قاعدة البيانات المركزية (`aqar_master`) والمحرك (`postgres:5432` داخل Docker). |
| **Redis و Celery** | `REDIS_PASSWORD`, `REDIS_URL`, `REDIS_CACHE_URL`, `CELERY_BROKER_URL` | كلمة مرور Redis الإلزامية في Docker وروابط الكاش (DB `1`) ووسيط Celery/Channels (DB `0`). |
| **الذكاء الاصطناعي** | `GEMINI_API_KEY`, `GEMINI_MODEL_NAME` | المفتاح الرئيسي لـ Google Gemini والنموذج الافتراضي (`gemini-2.5-flash`). |
| **تخزين Cloudflare R2** | `R2_ACCOUNT_ID`, `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_CUSTOM_DOMAIN` | مفاتيح حاوية R2 الخاصة بوسائط الشركات والنسخ الاحتياطية الخارجية (ويمكن تجاوزها بـ BYOS لكل شركة). |
| **أسرار Webhooks** | `VOIP_WEBHOOK_SECRET`, `WHATSAPP_WEBHOOK_VERIFY_TOKEN` | مفاتيح التحقق والتوقيع التشفيري لطلبات السنترال وواتساب الواردة. |
| **البريد المؤسسي** | `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | إعدادات خادم SMTP (مثل `smtp.office365.com:587`) لإرسال الإشعارات والتقارير. |
| **النسخ والمراقبة** | `GDRIVE_RCLONE_REMOTE`, `SENTRY_DSN`, `SENTRY_TRACES_SAMPLE_RATE` | مزامنة النسخ الاحتياطي مع Google Drive عبر `rclone` وتتبع الأخطاء والأداء في Sentry / GlitchTip. |

---

### سادساً — دليل روابط البوابات الأربعة ونقاط الوصول الرئيسية

| المسار (`URL`) | البوابة / الخدمة | الجمهور المستهدف والصلاحية |
| :--- | :--- | :--- |
| **`/`** | لوحة التحكم ومنظومة الـ CRM الرئيسية | موظفو وإدارة الشركة العقارية (RBAC + `@require_module`) |
| **`/portal/`** | **الركيزة الرابعة — بوابة المشتري وما بعد البيع** | ملاك ومشترو الوحدات عبر تسجيل دخول OTP برقم الهاتف |
| **`/brokers/portal/login/`** | **بوابة شركاء البروكرز متعددة المستويات** | مديرو ومندوبو شركات الوساطة الشريكة (`broker_admin` / `broker_agent`) |
| **`/saas-master/`** | **لوحة التحكم المركزية لمنصة SaaS** | مشغل المنصة (`Superuser`) لإدارة الشركات والباقات والحصص |
| **`/api/docs/`** و **`/api/redoc/`** | توثيق Swagger UI و ReDoc التفاعلي (OpenAPI 3.0) | المديرون والمشرفون فقط (`IsAdminUser`) |
| **`/admin/`** | لوحة إدارة Django المتقدمة | مديرو النظام (`Staff / Superuser`) |
| **`/media/secure/<filepath>`** | وكيل الوسائط المحكم (Cloudflare R2 Presigned Proxy) | المستخدمون المصادق عليهم حسب حدود الشركة والدور (صلاحية الرابط 15 دقيقة) |

> للتفاصيل الكاملة حول إعداد السيرفرات السحابية والـ Nginx Wildcard وشهادات SSL، راجع [دليل النشر الإنتاجي (docs/DEPLOYMENT.md)](docs/DEPLOYMENT.md).

---

<a id="rest-api"></a>
## 📡 واجهات البرمجة (REST API v1 و OpenAPI 3.0)

يوفّر النظام حزمة شاملة من واجهات **REST API v1** محمية بمصادقة **JWT** (`djangorestframework-simplejwt`) وموثقة تلقائياً عبر `drf-spectacular` لربط تطبيقات الموبايل والأنظمة المحاسبية والـ ERP:

- **توثيق Swagger UI**: `/api/docs/` | **توثيق ReDoc**: `/api/redoc/` | **مخطط OpenAPI JSON/YAML**: `/api/schema/` *(محمية للمديرين فقط)*.
- **المسارات المتوفرة**:
  - المصادقة والهوية: `/api/v1/auth/login/`، `/api/v1/auth/refresh/`، `/api/v1/auth/me/`، `/api/v1/auth/change-password/`
  - العمليات العقارية والبيع: `/api/v1/projects/`، `/api/v1/leads/`، `/api/v1/pipeline/`، `/api/v1/activities/`، `/api/v1/requests/`، `/api/check-phone/`
  - العقود والمالية والعمولات: `/api/v1/contracts/`، `/api/v1/payments/`، `/api/v1/cheques/`، `/api/v1/brokers/`، `/api/v1/commissions/`، `/api/v1/reports/`
  - الذكاء الاصطناعي والقنوات والتكاملات: `/api/v1/ai/`، `/api/v1/sms/`، `/api/v1/notifications/`، `/api/v1/settings/`، `/api/whatsapp/`، `/api/meta/leadgen/`

#### مثال عملي للمصادقة عبر JWT واستدعاء واجهة العملاء (`curl`):

</div>

```bash
# 1. الحصول على Access Token و Refresh Token
curl -X POST http://127.0.0.1:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "YOUR_PASSWORD"}'

# 2. استدعاء قائمة العملاء المحتملين باستخدام رمز JWT
curl -X GET http://127.0.0.1:8000/api/v1/leads/ \
  -H "Authorization: Bearer <YOUR_ACCESS_TOKEN>" \
  -H "Accept: application/json"

# 3. تجديد التوكن عند انتهاء صلاحيته
curl -X POST http://127.0.0.1:8000/api/v1/auth/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh": "<YOUR_REFRESH_TOKEN>"}'
```

<div dir="rtl" align="right">

---

<a id="testing"></a>
## 🧪 الاختبارات المؤتمتة وبوابة الجودة (CI)

تم التحقق من استقرار وأمان جميع الوحدات عبر **757 اختباراً آلياً ناجحاً بنسبة 100% (`757 / 757 Passed`)** تعمل تلقائياً في [بوابة GitHub Actions CI](.github/workflows/ci.yml) مع كل عملية `push` أو `pull_request` على الفروع `main` و `staging` و `develop` (مقابل Redis 7 حقيقي، وتشمل اختبارات العقود القانونية، وأمان الصلاحيات RBAC وعزل البوابات، ومهام Celery، وكافة واجهات REST APIs، وإعدادات الأتمتة):

</div>

```bash
# 1. التحقق من سلامة إعدادات Django
python manage.py check

# 2. التأكد من عدم وجود هجرات نماذج غير منشأة
python manage.py makemigrations --check --dry-run

# 3. تشغيل كامل حزمة الـ 757 اختباراً مع تقرير التغطية
pytest apps/ tests/ --nomigrations --cov=apps
```

<div dir="rtl" align="right">

---

<a id="project-structure"></a>
## 🗂️ هيكل المشروع وجدول التقنيات (Tech Stack)

### البنية الدليلية للمشروع

</div>

```text
AQARCRM/
├── apps/                       # 23 تطبيق Django معياري (saas_master, client_portal, brokers, common, ai_assistant, ...)
├── config/                     # إعدادات Django المقسمة (base/dev/production)، والتوجيه الجذري، و ASGI/Celery
├── templates/                  # قوالب الواجهة العربية RTL وتخطيطات البوابات الأربعة وتقارير PDF و PWA offline
├── static/                     # الأصول الثابتة، و manifest.json، و Service Worker (sw.js)
├── scripts/                    # أدوات Multi-Tenant CLI: provision_tenant.py, backup_tenant.py, suspend_tenant.py
├── nginx/                      # قوالب Nginx للإنتاج (Wildcard + SSL) ولبيئة Staging
├── requirements/               # ملفات الاعتماديات المقسمة (base.txt, production.txt, testing.txt)
├── tests/                      # اختبارات التكامل والأمان والـ REST APIs والعقود ومهام Celery
├── docs/                       # التوثيق الهندسي (PRD, SRS, Architecture, DB, API, Deployment, Images)
├── .github/workflows/ci.yml    # خط أنابيب بوابة الجودة والاختبارات الآلية (757 اختباراً)
├── Dockerfile                  # صورة إنتاجية Python 3.12-slim بدون صلاحيات Root (appuser)
├── docker-compose.yml          # مكدس الإنتاج الكامل (7 خدمات: Postgres, Redis, Web, Celery, Beat, Nginx, Certbot)
├── docker-compose.staging.yml  # مكدس المعاينة المعزول (منفذ 8080)
├── LICENSE                     # نص رخصة Apache License 2.0 الكامل
└── NOTICE                      # إشعار حقوق الملكية ونسب المصدر الإلزامي
```

<div dir="rtl" align="right">

### جدول التقنيات المعتمدة (Tech Stack)

| الطبقة | التقنيات والإصدارات المستخدمة |
| :--- | :--- |
| **الخادم الخلفي وإطار العمل** | `Python 3.12+`، `Django 5.1.9 (ASGI)`، `Gunicorn 23` + `Uvicorn Workers`، `Daphne 4.1` |
| **واجهات API والمصادقة** | `Django REST Framework 3.16`، `SimpleJWT 5.5`، `drf-spectacular 0.30 (OpenAPI 3.0)`، `django-filter` |
| **قواعد البيانات والكاش والمهام** | `PostgreSQL 16 (Database-per-Tenant)`، `Redis 7`، `Celery 5.6`، `django-celery-beat`، `Django Channels 4.2` |
| **الذكاء الاصطناعي والتخزين** | `Google Gemini 2.5 Flash`، `Cloudflare R2 (S3-Compatible + BYOS)`، `boto3`، `django-storages` |
| **الواجهة وتجربة المستخدم** | `HTMX 1.21`، `Chart.js`، `FullCalendar`، `PWA (Manifest + Service Worker)`، خطي `Cairo` و `Amiri` |
| **التدقيق والتقارير والأمان** | `django-auditlog 3.0`، `openpyxl 3.1`، `Pillow`، `Sentry SDK`، `HMAC-SHA256` |
| **البنية التحتية والاختبارات** | `Docker & Docker Compose`، `Nginx 1.25`، `Certbot SSL`، `pytest 9`، `pytest-django`، `factory-boy` |

---

## 📚 مراجع التوثيق والمساهمة

- 📘 [دليل النشر على السيرفرات الإنتاجية (DEPLOYMENT.md)](docs/DEPLOYMENT.md)
- 📋 [وثيقة متطلبات المنتج (01-PRD.md)](docs/01-PRD.md) و [مواصفات النظام (02-SRS.md)](docs/02-SRS.md)
- 🏛️ [المخطط الهيكلي للمنظومة (03-ARCHITECTURE.md)](docs/03-ARCHITECTURE.md)
- 🗄️ [تصميم قواعد البيانات (04-DATABASE-DESIGN.md)](docs/04-DATABASE-DESIGN.md)
- 📡 [مواصفات واجهات الـ REST API (05-API-SPECIFICATION.md)](docs/05-API-SPECIFICATION.md)
- 🎨 [إرشادات الواجهات وتجربة المستخدم (06-UI-UX-GUIDELINES.md)](docs/06-UI-UX-GUIDELINES.md)
- 🗺️ [خريطة الطريق وسجل الإنجاز (ROADMAP.md)](docs/ROADMAP.md) و [سجل الإصدارات (CHANGELOG.md)](docs/CHANGELOG.md)
- 🤝 [دليل المساهمة (CONTRIBUTING.md)](CONTRIBUTING.md) • 🔒 [سياسة الأمان (SECURITY.md)](SECURITY.md) • 📜 [ميثاق السلوك (CODE_OF_CONDUCT.md)](CODE_OF_CONDUCT.md)

---

<a id="license"></a>
## 📄 الترخيص وشروط نسب المصدر (`Apache License 2.0` + `NOTICE`)

يُطرح مشروع **AQAR CRM** كبرنامج مفتوح المصدر بموجب رخصة **[Apache License, Version 2.0](LICENSE)** مرفقةً بملف الإشعار الإلزامي **[NOTICE](NOTICE)**.

يسمح لك هذا الترخيص بحرية استخدام المشروع وتعديله ونشره وإعادة توزيعه — تجارياً أو غير تجاري — **بشرط الالتزام الصريح ببنود نسب المصدر وحقوق الملكية وفق المواد `4(b)` و `4(c)` و `4(d)` من رخصة Apache-2.0**:

1. **الاحتفاظ بحقوق الملكية وملف `NOTICE` دون حذف**: يجب أن تحتفظ أي نسخة موزّعة أو عمل مشتق (Derivative Work) بملف [NOTICE](NOTICE) وبكافة إشعارات حقوق الملكية ونسب المصدر الأصلية سليمةً دون تعديل يمسّ نسبتها للمؤلف الأصلي (**`AQAR CRM — م. أحمد الجندي`**).
2. **توثيق التعديلات بوضوح في الملفات المعدّلة**: يتعين على أي طرف يقوم بتعديل ملفات الكود المصدري إدراج إشعارات بارزة داخل الملفات المعدّلة توضح أنه قام بتغييرها وتبيّن طبيعة التعديلات التي أجراها (البند `4(b)`).
3. **إظهار نسب المصدر في الأعمال المشتقة وواجهات «حول النظام»**: أي توزيع مشتق أو توثيق أو شاشة `About / حول النظام` تعرض إشعارات الجهات الثالثة يجب أن تتضمن الإشارة الواضحة إلى **`AQAR CRM — م. أحمد الجندي (Eng. Ahmed Al-Gendy)`** مع رابط المستودع الأصلي `https://github.com/AhmedKhalid0/AQARCRM` (البند `4(d)`).

---

<div align="center">

**تصميم وهندسة معمارية: م. أحمد الجندي (`Eng. Ahmed Al-Gendy`)**

🌐 **[ahmedalgendy.com](https://ahmedalgendy.com)** • 💼 **[GitHub (@AhmedKhalid0)](https://github.com/AhmedKhalid0)**

*إذا استفدت من معمارية المشروع أو ساعدك في بناء منظومتك العقارية، يسعدنا دعمك للمشروع بإضافة نجمة ⭐ على GitHub.*

</div>

</div>
