# 🚀 AQAR CRM — Production Deployment & Server Operations Manual

هذا الدليل يقدّم خطوات التشغيل والنشر السحابي الكاملة لمنصة **عقاري CRM** على سيرفرات لينكس (Ubuntu 22.04 / 24.04 LTS) باستخدام Docker و Nginx مع كافة أفضل الممارسات الأمنية والتشغيلية.

---

## 📑 فهرس الدليل

1. [متطلبات السيرفر الموصى بها](#1-متطلبات-السيرفر-الموصى-بها)
2. [تجهيز نظام التشغيل والأمان (OS & Security Hardening)](#2-تجهيز-نظام-التشغيل-والأمان)
3. [تثبيت Docker و Docker Compose](#3-تثبيت-docker-و-docker-compose)
4. [إعداد سجلات النطاق في Cloudflare DNS](#4-إعداد-سجلات-النطاق-في-cloudflare-dns)
5. [استنساخ المشروع وإعداد متغيرات البيئة](#5-استنساخ-المشروع-وإعداد-متغيرات-البيئة)
6. [إطلاق مكدس الإنتاج (Docker Production Stack)](#6-إطلاق-مكدس-الإنتاج)
7. [إصدار شهادات SSL التلقائية (Let's Encrypt / Certbot)](#7-إصدار-شهادات-ssl-التلقائية)
8. [ربط بريد Microsoft 365 Business Basic](#8-ربط-بريد-microsoft-365-business-basic)
9. [إعداد النسخ الاحتياطي الخارجي (Cloudflare R2 & Google Drive)](#9-إعداد-النسخ-الاحتياطي-الخارجي)
10. [ربط نظام مراقبة الأخطاء (Sentry / GlitchTip)](#10-ربط-نظام-مراقبة-الأخطاء)
11. [ربط خطوط النشر الآلي (GitHub Actions CI/CD)](#11-ربط-خطوط-النشر-الآلي)
12. [أوامر الصيانة والتحقق اليومية (Maintenance Cheat Sheet)](#12-أوامر-الصيانة-والتحقق-اليومية)

---

## 1. متطلبات السيرفر الموصى بها

* **نظام التشغيل**: Ubuntu 22.04 LTS أو Ubuntu 24.04 LTS (64-bit).
* **المعالج (CPU)**: 2 vCPU على الأقل (يفضل 4 vCPU للإنتاج).
* **الذاكرة (RAM)**: 4GB RAM كحد أدنى (يفضل 8GB RAM لدعم أكثر من 20 شركة نشطة و Celery Workers).
* **المساحة التخزينية**: 50GB NVMe SSD أو أعلى.

---

## 2. تجهيز نظام التشغيل والأمان

ادخل إلى السيرفر عبر SSH كـ `root` أو مستخدم بصلاحيات `sudo`:

```bash
# 1. تحديث حزم النظام
sudo apt update && sudo apt upgrade -y

# 2. تثبيت الأدوات المساعدة
sudo apt install -y git curl wget ufw htop rsync unzip gettext

# 3. إنشاء ذاكرة Swap بحجم 4GB (لمنع انهيار الذاكرة OOM)
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# 4. إعداد جدار الحماية (UFW Firewall)
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw --force enable
sudo ufw status
```

---

## 3. تثبيت Docker و Docker Compose

```bash
# تثبيت محرك Docker الرسمي
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# إعطاء المستخدم صلاحيات تشغيل Docker دون sudo
sudo usermod -aG docker $USER

# التحقق من تثبيت Docker و Docker Compose
docker --version
docker compose version
```

---

## 4. إعداد سجلات النطاق في Cloudflare DNS

في لوحة تحكم **Cloudflare DNS** لنطاقك (مثال: `aqarcrm.example.com`)، أضف السجلات التالية مشيرة إلى IP سيرفرك:

| Type | Name | Content / IPv4 | Proxy Status |
| :--- | :--- | :--- | :--- |
| **A** | `@` | `IP_السيرفر` | 🟧 Proxied |
| **A** | `admin` | `IP_السيرفر` | 🟧 Proxied |
| **A** | `staging` | `IP_سيرفر_الاختبار` | 🟧 Proxied |
| **A** | `*` | `IP_السيرفر` | 🟧 Proxied |

> 💡 **ملاحظة الأمان**: في إعدادات **SSL/TLS** داخل Cloudflare، اختر وضع **Full (Strict)**.

---

## 5. استنساخ المشروع وإعداد متغيرات البيئة

```bash
# إنشاء مسار المشروع في /opt
sudo mkdir -p /opt/aqarcrm
sudo chown -R $USER:$USER /opt/aqarcrm
cd /opt/aqarcrm

# استنساخ المستودع
git clone https://github.com/AhmedKhalid0/AQARCRM.git .

# إنشاء ملف البيئة للإنتاج
cp .env.production.example .env
```

افتح ملف `.env` وقم بتعبئة القيم الحقيقية:
```bash
nano .env
```
* ضع `SECRET_KEY` قوي وعشوائي.
* ضع كلمات مرور قوية لقاعدة البيانات `DB_PASSWORD` و `REDIS_URL`.
* ضع مفتاح `GEMINI_API_KEY`.
* ضع إعدادات بريد Microsoft 365 و Cloudflare R2 و Sentry.

---

## 6. إطلاق مكدس الإنتاج

```bash
# 1. بناء وتشغيل حاويات الإنتاج في الخلفية
docker compose up -d --build

# 2. التحقق من عمل جميع الحاويات (web, postgres, redis, celery, nginx)
docker compose ps

# 3. تطبيق الهجرات الأولية وزرع الباقات الافتراضية
docker compose exec -T web python manage.py migrate --noinput
docker compose exec -T web python manage.py collectstatic --noinput
docker compose exec -T web python manage.py seed_default_plans

# 4. إنشاء حساب المدير العام للسيرفر الرئيسي
docker compose exec -it web python manage.py createsuperuser
```

---

## 7. إصدار شهادات SSL التلقائية

إذا لم تكن تستخدم Cloudflare Full Proxy وترغب في شهادات Let's Encrypt مباشرة على السيرفر:

```bash
# إصدار شهادة للنطاق الرئيسي والـ Wildcard
docker compose run --rm certbot certonly --webroot \
  --webroot-path=/var/www/certbot \
  -d aqarcrm.example.com -d admin.aqarcrm.example.com -d *.aqarcrm.example.com \
  --email admin@example.com --agree-tos --no-eff-email

# إعادة تحميل Nginx بعد إصدار الشهادة
docker compose exec nginx nginx -s reload
```

---

## 8. ربط بريد Microsoft 365 Business Basic

1. تأكد من تفعيل **Authenticated SMTP** في لوحة `Microsoft 365 Admin Center -> Active Users -> Mail -> Manage email apps`.
2. ضع الإعدادات في `.env`:
   ```env
   EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
   EMAIL_HOST=smtp.office365.com
   EMAIL_PORT=587
   EMAIL_USE_TLS=True
   EMAIL_HOST_USER=noreply@example.com
   EMAIL_HOST_PASSWORD=your_microsoft_app_password
   DEFAULT_FROM_EMAIL=عقاري CRM <noreply@example.com>
   ```

---

## 9. إعداد النسخ الاحتياطي الخارجي

### أ. النسخ الاحتياطي اليدوي الشامل:
```bash
# أخذ نسخة احتياطية من كافة قواعد بيانات الشركات ورفعها لـ Cloudflare R2
docker compose exec -T web python scripts/backup_tenant.py --all
```

### ب. جدولة النسخ الاحتياطي اليومي عبر Crontab:
افتح جدول مهام النظام:
```bash
crontab -e
```
أضف السطر التالي لأخذ نسخة احتياطية يومياً الساعة 3:00 فجراً تلقائياً:
```bash
0 3 * * * cd /opt/aqarcrm && docker compose exec -T web python scripts/backup_tenant.py --all >> /var/log/aqarcrm_backup.log 2>&1
```

---

## 10. ربط نظام مراقبة الأخطاء

في ملف `.env`:
```env
# GlitchTip Self-Hosted أو Sentry Cloud
SENTRY_DSN=https://your_sentry_or_glitchtip_key@sentry.example.com/1
SENTRY_TRACES_SAMPLE_RATE=0.1
ENVIRONMENT=production
```
ثم أعد تشغيل الحاوية:
```bash
docker compose up -d web celery_worker
```

---

## 11. ربط خطوط النشر الآلي (GitHub Actions)

في مستودع GitHub:
`Settings` ⬅️ `Secrets and variables` ⬅️ `Actions` ⬅️ `New repository secret`:

1. `PRODUCTION_SERVER_HOST`: IP سيرفر الإنتاج.
2. `PRODUCTION_SERVER_USER`: اسم المستخدم (مثلاً `ubuntu` أو `root`).
3. `PRODUCTION_SSH_PRIVATE_KEY`: مفتاح SSH الخاص للاتصال بالسيرفر.
4. `STAGING_SERVER_HOST`: IP سيرفر الـ Staging.
5. `STAGING_SERVER_USER`: مستخدم سيرفر الـ Staging.
6. `STAGING_SSH_PRIVATE_KEY`: مفتاح SSH لسيرفر الـ Staging.

---

## 12. أوامر الصيانة والتحقق اليومية

```bash
# عرض سجلات الأخطاء الحية للـ Web
docker compose logs -f web

# عرض سجلات المهام الخلفية لـ Celery
docker compose logs -f celery_worker

# إعادة تشغيل الخدمات
docker compose restart web celery_worker

# الدخول إلى شاشة بايثون التفاعلية (Django Shell)
docker compose exec -it web python manage.py shell

# إنشاء شركة عقارية جديدة يدوياً عبر الـ CLI
docker compose exec -it web python scripts/provision_tenant.py \
  --slug company_slug \
  --name-ar "اسم الشركة" \
  --domain company.aqarcrm.example.com \
  --plan pro \
  --admin-email admin@company.example.com \
  --admin-pass "Password123!"
```

---

<div align="center">
<b>دليل التشغيل والإنتاج — عقاري CRM 🏢</b>
</div>
