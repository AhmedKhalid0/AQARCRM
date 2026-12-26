<div align="center">

# 🏢 AQAR CRM — Enterprise Multi-Tenant Real Estate Operating System

**[🇬🇧 English](README.md) • [🇪🇬 العربية](README.ar.md)**

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-10b981?style=for-the-badge&logo=apache&logoColor=white" alt="License: Apache 2.0" /></a>
  <a href="NOTICE"><img src="https://img.shields.io/badge/Attribution-NOTICE%20Required-f59e0b?style=for-the-badge" alt="Attribution: NOTICE Required" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.12%2B-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12+" /></a>
  <a href="https://www.djangoproject.com/"><img src="https://img.shields.io/badge/Django-5.1%20ASGI-092e20?style=for-the-badge&logo=django&logoColor=white" alt="Django 5.1 ASGI" /></a>
  <a href="https://www.postgresql.org/"><img src="https://img.shields.io/badge/PostgreSQL-16%20%28Isolated%20DB%29-336791?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL 16 (Isolated DB)" /></a>
</p>
<p>
  <a href="https://docs.celeryq.dev/"><img src="https://img.shields.io/badge/Async-Redis%207%20%2B%20Celery-dc2626?style=for-the-badge&logo=redis&logoColor=white" alt="Redis 7 + Celery" /></a>
  <a href="https://ai.google.dev/"><img src="https://img.shields.io/badge/AI-Google%20Gemini%202.5%20Flash-4285f4?style=for-the-badge&logo=google&logoColor=white" alt="Google Gemini 2.5 Flash" /></a>
  <a href="https://www.cloudflare.com/developer-platform/r2/"><img src="https://img.shields.io/badge/Storage-Cloudflare%20R2-f38020?style=for-the-badge&logo=cloudflare&logoColor=white" alt="Cloudflare R2" /></a>
  <a href=".github/workflows/ci.yml"><img src="https://img.shields.io/badge/Tests-757%20Passed%20%28100%25%29-10b981?style=for-the-badge&logo=pytest&logoColor=white" alt="Tests: 757 Passed (100%)" /></a>
  <a href="#apps-matrix"><img src="https://img.shields.io/badge/Modules-23%20Django%20Apps-0f766e?style=for-the-badge&logo=django&logoColor=white" alt="Modules: 23 Django Apps" /></a>
</p>

<br />

**The open-source, production-hardened Real Estate Operating System engineered for property developers, master communities, and multi-tier brokerages.**
Unifying **23 modular Django apps** inside a true **Database-per-Tenant SaaS architecture** — from sub-3s Meta Lead Ads capture, Hybrid WebRTC/VoIP calling, collision-proof unit matrices, and Arabic Tafqeet legal contracts to split broker portals, OTP buyer post-sales portals, Cloudflare R2 BYOS, and a Google Gemini 2.5 Flash AI Executive Analyst.

<p>
  <a href="#why-aqar-crm">Why AQAR CRM</a> •
  <a href="#flagship-capabilities">Capabilities</a> •
  <a href="#visual-showcase">Screenshots</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#apps-matrix">23 Apps</a> •
  <a href="#security">Security</a> •
  <a href="#how-to-run">How to Run</a> •
  <a href="#rest-api">REST API</a> •
  <a href="#testing-ci">Testing</a> •
  <a href="#license-attribution">License</a>
</p>

<br />

<img src="docs/images/dashboard.png" alt="AQAR CRM Executive Dashboard" width="100%" />

</div>

---

## 📊 At-a-Glance System Metrics

| 🧩 Modularity | 🧪 Quality Assurance | 🔐 Multi-Portal Isolation | ☁️ Cloud Media Economics |
| :---: | :---: | :---: | :---: |
| **23 Modular Django Apps**<br />Full PropTech lifecycle under `apps/` | **757 / 757 Tests (100%)**<br />Automated `pytest` + CI Quality Gate | **4 Isolated Portals**<br />Staff CRM, Buyer, Broker & SaaS Master | **$0 Egress Fees**<br />Private Cloudflare R2 + Tenant BYOS |

| ⚡ Lead Ingestion SLA | 📡 Telecom & Messaging | 🗄️ Tenant Architecture | 🔌 API & Integration |
| :---: | :---: | :---: | :---: |
| **< 3 Seconds**<br />HMAC-verified Meta Lead Ads webhook | **6+ SMS & 5+ VoIP**<br />WebRTC, Asterisk, SIP, Twilio & regional carriers | **Database-per-Tenant**<br />Physical PostgreSQL 16 isolation (`aqar_<slug>`) | **REST API v1 + OpenAPI 3.0**<br />JWT auth, Swagger UI & ReDoc |

---

<a id="why-aqar-crm"></a>

## 🌟 Why AQAR CRM? (Problem → Architecture)

Real estate developers and brokerages across fast-growing property markets rarely fail because of weak demand — they lose revenue to **operational fragmentation**. Sales teams juggle leaked Excel inventory sheets, leads sit untouched in Facebook Forms, external brokers fight over unverified unit reservations, legal teams type Word contracts and Arabic numbers by hand, accounting chases post-dated bank cheques across spreadsheets, and property buyers are left completely in the dark after signing.

**AQAR CRM** replaces that entire patchwork with one cohesive, multi-tenant **Real Estate Operating System**:

| Operational Pain Point | Legacy Patchwork | AQAR CRM Unified Operating System |
| :--- | :--- | :--- |
| **Tenant Data Security** | Shared tables with fragile `tenant_id` filters | **Physical Database-per-Tenant** (`aqar_<slug>`) managed from a centralized `saas_master` cockpit |
| **Double-Booked Units** | Outdated spreadsheets & WhatsApp screenshots | **Interactive Units Matrix** with Redis distributed reservation locks & countdown `BrokerUnitHold` timers |
| **Lead Leakage & Slow Response** | Manual CSV exports hours after ad click | **< 3s HMAC-verified Meta Lead Ads**, phone deduplication, round-robin assignment & 15-min stale alerts |
| **Manual Legal Paperwork** | Error-prone Word templates & manual spelling | **A4 Visual Contract Designer** (30+ smart tags, Cairo/Amiri fonts) + deterministic **Arabic Currency Tafqeet** |
| **Opaque External Brokers** | Uncontrolled access to internal CRM sheets | **Dedicated Multi-Tier Broker Portal** (`broker_admin` / `broker_agent`), scoped `allowed_projects` & split commissions |
| **Post-Sales Buyer Blindness** | Endless support calls asking about cheques & construction | **Pillar 4 Buyer Self-Service Portal** with passwordless phone OTP, live ledger, R2 construction galleries & snagging |
| **Disconnected Reporting** | Days waiting for analysts to build spreadsheets | **Google Gemini 2.5 Flash AI Executive Analyst** with read-only SQL guardrail, Chart.js visuals & PDF reports |

---

<a id="flagship-capabilities"></a>

## ✨ Flagship Capabilities & Newly Added Pillars

### 🏢 1. Multi-Tenant SaaS & Granular Feature Gating (`saas_master`, `settings_app`)
Built from the ground up to run as either a single-developer enterprise deployment or a commercial multi-company PropTech SaaS platform:
- **Physical Database-per-Tenant Isolation**: Every client company operates inside a dedicated PostgreSQL 16 database (`aqar_<slug>`), eliminating cross-tenant SQL leakage by architecture.
- **One-Click UI & Zero-Shell CLI Provisioning**: Provision new tenants from `/saas-master/` or via `scripts/provision_tenant.py` — automatically creating the PostgreSQL database, running migrations, seeding plans, creating the tenant super-admin, and generating Nginx virtual hosts.
- **Modular Subscription Plans & `@require_module` Gating**: Shipped with `starter`, `professional`, `enterprise`, and `custom` tiers enforcing `max_users`, `max_projects`, `max_leads_monthly`, storage GB quotas, and monthly AI token ceilings. Disabled modules cleanly return HTTP `403` JSON for HTMX/AJAX calls or a branded upgrade prompt for browser requests.
- **SaaS Operator Cockpit**: Live MRR analytics, tenant status toggles (`active`, `trial`, `suspended`, `expired`), AI token recharges, storage quota adjustments, and automated off-site compressed `.sql.gz` backups to Cloudflare R2 and Google Drive (`rclone`).

### 🏠 2. Pillar 4 — Buyer Self-Service & Post-Sales Portal (`client_portal`)
Extends the developer-buyer relationship far beyond contract signing into a transparent, white-glove ownership experience:
- **Passwordless Phone + 6-Digit OTP Login**: Buyers authenticate via their registered phone number with short-lived 6-digit OTPs (5-minute expiry, single-use invalidation, rate limiting, 5-attempt lockout, and strict session isolation from CRM staff authentication).
- **Live Installment & Cheque Financial Ledger**: Real-time visibility into contracted units, paid/upcoming/overdue installments, bank cheque clearing statuses, and downloadable payment statements.
- **Construction Progress Milestones**: Engineering site updates with completion percentages and private Cloudflare R2 photo/drone galleries tied directly to the buyer's purchased project.
- **Digital Handover, Snagging & Post-Sales Tickets**: Structured unit inspection snagging punch lists with before/after photo documentation and digital sign-offs, paired with trackable post-sales warranty, facility maintenance, and clearance tickets.

### 🤝 3. Multi-Tier Broker Partner Portal & Countdown Unit Holds (`brokers`)
Empower external real estate agencies to sell your inventory at scale without exposing internal CRM data:
- **Hierarchical Agency Access**: Supports both **Broker Agency Admins** (`broker_admin`, who manage their agency team and monitor full agency deals) and **Broker Sub-Agents** (`broker_agent`, scoped to their own leads and holds).
- **Scoped Project Catalogs (`allowed_projects`)**: Restrict each broker company to specific developments and phases, plus shareable token-gated live inventory portals (`/brokers/portal/<uuid:token>/`).
- **Countdown Temporary Unit Holds (`BrokerUnitHold`)**: Brokers place time-boxed unit reservations (configurable duration, e.g. 24–72 hours, with per-agent active hold caps) featuring live countdowns, automatic expiry release, and one-click conversion into official CRM sales contracts.
- **Independent Split Commissions**: Separate configurable percentages for the broker company (e.g., `2.00%`) and the executing sub-agent (e.g., `0.50%`), governed by flexible eligibility policies (`first_deal_only` vs. `all_deals` lifetime) with full approval and payout tracking.

### ☁️ 4. Multi-Tenant Cloudflare R2 Cloud Storage & BYOS (`common`)
Enterprise-grade private document and media storage engineered for zero bandwidth billing surprises:
- **Tenant-Isolated Private Prefixes**: Every contract PDF, buyer national ID, cheque scan, call recording, and construction photo is stored under strict per-tenant prefixes (`tenants/<slug>/...`) in private Cloudflare R2 buckets (`$0` egress fees).
- **Bring Your Own Storage (BYOS) & GB Quotas**: Tenants can run on the platform's central R2 bucket (`system_shared`) with live byte/file quota enforcement, or plug in their own dedicated Cloudflare R2 credentials and custom domain (`custom_company_r2`).
- **Fail-Closed 15-Minute Presigned Media Proxy**: Zero public bucket URLs — every download routes through `/media/secure/<filepath>`, enforcing path traversal sanitization, tenant ownership, role permissions, and external broker directory restrictions before issuing a short-lived **15-minute presigned URL**.

### 🤖 5. AI Executive Analyst powered by Google Gemini 2.5 Flash (`ai_assistant`)
An embedded bilingual real estate analyst and operational copilot designed specifically for executives and sales managers:
- **Bilingual Natural-Language Analytics (Arabic & English)**: Ask plain-language questions about sales velocity, overdue installments, top brokers, or inventory availability and receive instant summaries paired with interactive **Chart.js** visualizations.
- **Allowlisted Read-Only Text-to-SQL Guardrail**: Generated analytical queries pass through `sql_guardrail.py`, allowing strictly read-only `SELECT` queries against approved domain tables while blocking DDL/DML mutations, stacked statements, and auth/credential tables.
- **Human-in-the-Loop Pending Actions**: Execute CRM workflows directly from chat with explicit user confirmation — capturing new leads, updating lead fields using conversational memory, moving pipeline stages, and scheduling follow-up reminders.
- **Smart Recommendations, WhatsApp Pitches & Executive PDF Reports**: Match buyer preferences to live units (`recommendation_engine.py`), draft personalized WhatsApp sales pitches, and export Arabic/English Cairo-font executive PDF reports (`pdf_report_service.py`).
- **BYOK & Token Boosters**: Supports monthly plan quotas, rechargeable extra token packs (`ai_extra_tokens_balance`), and tenant **Bring Your Own Key** (`custom_gemini_api_key`).

### 📞 6. Hybrid VoIP & WebRTC Call Center (`voip`)
Unify on-premises telephony hardware and cloud voice providers inside every sales agent's browser:
- **Multi-Provider Hybrid PBX Architecture**: Native support for **In-Browser WebRTC Softphone (`wss://`)**, **Asterisk AMI / FreePBX**, **Grandstream GSM Gateways**, **WE / Vodafone Egypt SIP Trunks**, **Twilio Voice**, **Zadarma Cloud PBX**, plus a zero-hardware **Mock Simulator** for demos and testing.
- **Intelligent Inbound Call Routing**: Four configurable routing strategies — **Sticky/Dedicated Agent** (`dedicated_agent`), **Round-Robin**, **Workload Balancing**, and **Ring-All** — paired with real-time caller screen-pops and automatic lead creation for unknown callers.
- **Working Hours & Missed-Call SLA Recovery**: Configurable after-hours rules (voicemail-to-lead, automated WhatsApp catalog reply, or on-call mobile forwarding), CDR & recording archives, missed-call SLA tracking, auto WhatsApp recovery messages, and AI call intelligence.

### 📣 7. Omnichannel Lead Capture, Kanban Pipeline & Messaging (`meta_leads`, `whatsapp`, `sms`, `leads`, `pipeline`, `automation`)
Eliminate response delays from first ad impression to closed-won contract:
- **Sub-3s Meta Lead Ads Ingestion**: Real-time HMAC-SHA256 verified Facebook & Instagram Lead Ads webhooks with custom field mapping, instant phone deduplication (`/api/check-phone/`), behavioral lead scoring, round-robin auto-distribution, and 15-minute stale-lead escalation alerts.
- **Interactive Kanban Sales Pipeline**: Drag-and-drop deal management powered by SortableJS with customizable stages, stage-to-stage conversion timestamps, win/loss reason analytics, and weighted pipeline valuation.
- **6+ SMS Carriers & WhatsApp Business Cloud API**: Built-in gateway adapters for **VictoryLink**, **SMS Misr**, **Vodafone Egypt Business**, **Orange Egypt Business**, **CEQUENS**, **Twilio**, and **Generic HTTP REST API** (plus Mock), alongside official WhatsApp Business Cloud API template messaging, one-click quotation/contract sharing, and bulk Celery broadcasts.
- **Visual Rule-Based Workflow Automation**: Trigger automated task creation, lead reassignment, push notifications, SMS alerts, and WhatsApp follow-ups on pipeline changes, overdue installments, or missed calls.

### 📜 8. Collision-Proof Unit Matrix, Legal Contracts with Arabic Tafqeet, Cheques & Cash Flow (`projects`, `payments`, `cheques`, `reports`, `commissions`)
Mission-critical real estate inventory, legal, and financial tooling engineered for high-value transactions:
- **Interactive Units Matrix & Resale Inventory**: Visual floor-by-floor and building-by-building availability grid with color-coded statuses, payment calculators, resale unit tracking, shareable public project showcases, and **Redis distributed reservation locks** preventing simultaneous double-bookings.
- **A4 Visual Legal Contract Designer & Arabic Tafqeet (`تفقيط`)**: Build branded A4 legal contracts using Cairo/Amiri typography, decorative borders, watermarks, and 30+ dynamic merge tags — with deterministic Arabic number-to-words currency spelling (`Tafqeet`) eliminating manual drafting errors.
- **Cheque Portfolios & Multi-Year Cash Flow Forecasting**: Track post-dated bank cheques across collection portfolios (`حوافظ الشيكات`) with clearance, bounce, and pre-maturity alerts; generate **30-day to 6-year Cash Flow & Collection Forecasts** blending installments and bank cheques with formatted Excel exports.
- **Tiered Internal Sales Commissions & Targets**: Automate internal sales agent & manager commission tiers, approval workflows, payout histories, and monthly target scorecards.

---

<a id="visual-showcase"></a>

## 📸 Visual Product Showcase

> All screenshots below are captured directly from the live AQAR CRM interface (see the full-width **Executive KPI Dashboard** in the hero header above).

| 🤖 Executive AI Analyst Copilot | 🎯 Drag-and-Drop Kanban Sales Pipeline |
| :---: | :---: |
| <img src="docs/images/ai-copilot.png" alt="AI Executive Analyst Copilot" width="100%" /> | <img src="docs/images/leads-pipeline.png" alt="Leads Kanban Sales Pipeline" width="100%" /> |
| *Bilingual Gemini 2.5 Flash analytics, allowlisted SQL insights, Chart.js graphs, pending CRM actions & Cairo-font PDF reports.* | *SortableJS sales stages, instant phone deduplication, lead scoring, round-robin distribution & stale-lead alerts.* |

| 🏗️ Interactive Real Estate Units Matrix | 📜 Legal Contracts & Installments Ledger |
| :---: | :---: |
| <img src="docs/images/units-matrix.png" alt="Interactive Real Estate Units Matrix" width="100%" /> | <img src="docs/images/installments-ledger.png" alt="Contracts and Installments Ledger" width="100%" /> |
| *Live color-coded floor/building inventory grid with Redis reservation locks, resale units & countdown broker holds.* | *Visual A4 contract builder with Arabic Currency Tafqeet, installment schedules, penalty tracking & payment receipts.* |

| 📲 Multi-Gateway SMS Campaigns Engine | 💰 Multi-Year Cash Flow Forecasting |
| :---: | :---: |
| <img src="docs/images/sms-campaigns.png" alt="SMS Campaigns Engine" width="100%" /> | <img src="docs/images/cashflow-forecast.png" alt="Multi-Year Cash Flow Forecast" width="100%" /> |
| *6+ Egyptian & international SMS carriers, dynamic placeholders, Celery bulk broadcasts & delivery audit trails.* | *30-day to 6-year liquidity projections unifying installment schedules & bank cheque maturities with Excel export.* |

---

<a id="architecture"></a>

## 🏛️ System & Security Architecture

### 1. Cloud & Multi-Tenant Infrastructure

```mermaid
graph TD
    Clients["CRM Staff / Brokers / Buyers / Mobile Apps"] -->|"HTTPS & WSS"| CF["Cloudflare CDN & WAF"]
    CF -->|"Wildcard *.aqarcrm.example.com"| Nginx["Nginx Reverse Proxy (80 / 443)"]

    subgraph Docker["Hardened Non-Root Docker Stack"]
        Nginx -->|"HTTP / ASGI"| Web["Gunicorn + Uvicorn Workers (Django 5.1)"]
        Nginx -->|"WebSockets (WSS)"| Channels["Django Channels / Daphne"]

        Web -->|"Cache, Unit Locks & Broker"| Redis[("Redis 7 (AOF + Auth)")]
        Channels --> Redis
        Redis --> Worker["Celery Workers (Concurrency 4)"]
        Redis --> Beat["Celery Beat (DatabaseScheduler)"]

        Web -->|"SaaS Control Plane"| MasterDB[("PostgreSQL 16: aqar_master")]
        Web -->|"Tenant A Isolation"| TenantA[("PostgreSQL 16: aqar_tenant_a")]
        Web -->|"Tenant N Isolation"| TenantN[("PostgreSQL 16: aqar_tenant_n")]
    end

    Web -->|"Allowlisted Read-Only SQL + Insights"| Gemini["Google Gemini 2.5 Flash"]
    Web -->|"Role-Gated 15m Presigned URLs"| R2["Cloudflare R2 Private Storage / BYOS"]
    Web <-->|"HMAC-SHA256 Webhooks & APIs"| Ext["VoIP / WhatsApp / Meta Lead Ads / SMS"]
    Web -->|"Transactional Email"| SMTP["SMTP / Microsoft 365"]
    Worker -->|"Compressed .sql.gz Off-Site Backups"| R2
    Web -->|"Errors & Traces"| Sentry["Sentry / GlitchTip APM"]
```

### 2. Four-Portal Security & Access Isolation Map

```mermaid
flowchart LR
    subgraph Portals["4 Strictly Isolated Application Portals"]
        P1["Staff CRM Portal<br/>/ & /api/v1/*"]
        P2["Buyer Self-Service Portal<br/>/portal/"]
        P3["Broker Partner Portal<br/>/brokers/portal/login/"]
        P4["SaaS Master Cockpit<br/>/saas-master/"]
    end

    subgraph Auth["Dedicated Authentication & Enforcement Layers"]
        A1["Django Session / JWT<br/>RBAC Roles + @require_module"]
        A2["Passwordless Phone + 6-Digit OTP<br/>Rate-Limited & 5-Attempt Lockout"]
        A3["Broker Agency Auth<br/>broker_admin vs. broker_agent"]
        A4["Superuser Control Plane<br/>Master Tenant Directory"]
    end

    subgraph DataScope["Hard Data & Storage Boundaries"]
        D1["Tenant DB: aqar_{slug}<br/>Role-Scoped CRM Modules"]
        D2["Own Lead, Invoices, Cheques,<br/>Milestones, Snagging & Tickets"]
        D3["Scoped allowed_projects,<br/>Own Holds, Leads & Split Commissions"]
        D4["Master DB: aqar_master<br/>Provisioning, Plans, MRR & Backups"]
    end

    Proxy["Fail-Closed Media Gateway<br/>/media/secure/{filepath}<br/>Path Sanitization + Tenant Prefix + Role Check"]
    R2Bucket[("Cloudflare R2 Private / BYOS<br/>15-Min Presigned URLs")]

    P1 --> A1 --> D1
    P2 --> A2 --> D2
    P3 --> A3 --> D3
    P4 --> A4 --> D4

    D1 --> Proxy
    D2 --> Proxy
    D3 -->|"Blocks contracts, cheques,<br/>voip_recordings & lead_documents"| Proxy
    D4 --> Proxy
    Proxy --> R2Bucket
```

---

<a id="apps-matrix"></a>

## 📦 Complete 23-App Feature Matrix

Every domain capability is cleanly encapsulated inside `apps/` with dedicated models, views, RBAC permissions, REST API endpoints, and automated pytest coverage:

| # | Django App | Domain & Core Capabilities |
| :-: | :--- | :--- |
| 1 | **`saas_master`** | Multi-tenant SaaS Master Cockpit, automated Database-per-Tenant provisioning, subscription tiers, MRR telemetry, AI token recharges, storage quotas, tenant suspension & off-site backups. |
| 2 | **`client_portal`** | **Pillar 4 Buyer Self-Service & Post-Sales Portal**: passwordless phone OTP login, installment & cheque ledger, construction progress milestones with R2 galleries, digital handover/snagging punch lists, and post-sales tickets. |
| 3 | **`brokers`** | **Multi-Tier Broker Partner Portal**: agency admins (`broker_admin`) & sub-agents (`broker_agent`), `allowed_projects` scoping, split company/agent commissions, eligibility policies, public token links, and live countdown `BrokerUnitHold` reservations. |
| 4 | **`common`** | **Multi-Tenant Cloudflare R2 Storage Engine**: tenant-isolated private prefixes, BYOS credentials, GB quota enforcement, path traversal sanitization, and fail-closed role-gated 15-minute presigned media proxy (`/media/secure/`). |
| 5 | **`ai_assistant`** | **AI Executive Analyst (Gemini 2.5 Flash)**: bilingual chat, allowlisted read-only Text-to-SQL engine, Chart.js visual outputs, human-in-the-loop Pending Actions, unit recommendations, WhatsApp pitch drafts, Cairo-font PDF reports, BYOK & token boosters. |
| 6 | **`projects`** | Real estate developments, phases, buildings, interactive color-coded **Units Matrix**, resale inventory, floor plans, pricing calculators, Redis reservation locks, and shareable public project showcases. |
| 7 | **`leads`** | Lead lifecycle management, instant phone deduplication API (`/api/check-phone/`), round-robin auto-distribution, behavioral lead scoring, bulk Excel import/export, and 15-minute stale-lead escalation alerts. |
| 8 | **`pipeline`** | Interactive Drag-and-Drop Kanban sales board (SortableJS), customizable deal stages, stage transition history, win/loss reason tracking, and weighted deal pipeline analytics. |
| 9 | **`payments`** | **Legal Sales Contracts & Installments**: visual A4 contract designer (Cairo/Amiri fonts, borders, watermarks, 30+ merge tags), deterministic **Arabic Currency Tafqeet (`تفقيط`)**, payment plan templates, installment schedules, late penalties, and receipts. |
| 10 | **`cheques`** | Post-dated bank cheque lifecycle management, collection portfolios (`حوافظ الشيكات`), clearance & bounce workflows, immutable action logs, and automated pre-maturity reminders. |
| 11 | **`reports`** | Executive KPI dashboards, **Multi-Year Cash Flow & Collection Forecast** (30d to 6y + custom date ranges), team conversion scorecards, unsold inventory valuation, and formatted Excel exports. |
| 12 | **`commissions`** | Internal sales team commission plans, tiered deal commission calculation, approval & payout workflows, and monthly individual/team sales target evaluations. |
| 13 | **`client_requests`** | Structured buyer property requirements registry with automated Celery matching alerts whenever matching inventory units are added or released. |
| 14 | **`voip`** | **Hybrid VoIP & WebRTC Call Center**: WebRTC browser softphone, Asterisk AMI/FreePBX, Grandstream GSM, WE/Vodafone SIP Trunks, Twilio, Zadarma, Sticky/Round-Robin/Workload/Ring-All routing, CDR/recordings, missed-call SLA & WhatsApp recovery. |
| 15 | **`sms`** | **Multi-Gateway SMS Engine**: VictoryLink, SMS Misr, Vodafone Egypt, Orange Egypt, CEQUENS, Twilio, Generic HTTP & Mock simulator, Arabic/English templates, Celery bulk campaigns, balance checks, and delivery audit logs. |
| 16 | **`whatsapp`** | WhatsApp Business Cloud API integration, approved template messaging, one-click quotation/contract sharing, campaign broadcasts, and HMAC-SHA256 verified inbound webhook handling. |
| 17 | **`meta_leads`** | Sub-3s Facebook & Instagram Lead Ads webhook ingestion with HMAC verification, dynamic field mapping, phone deduplication, and automatic round-robin agent assignment. |
| 18 | **`automation`** | Visual rule-based workflow automation engine triggering notifications, lead reassignments, tasks, SMS alerts, and WhatsApp follow-ups on pipeline, payment, or call events. |
| 19 | **`activities`** | Calls, site visits, meetings, and follow-up tasks with interactive RTL FullCalendar views (month/week/list), overdue tracking, and automated pre-meeting reminders. |
| 20 | **`notifications`** | Real-time push notifications over WebSockets (Django Channels + Redis), live unread badges, role-targeted broadcasts, and scheduled retention cleanup. |
| 21 | **`accounts`** | Flexible RBAC (`admin`, `sales_manager`, `sales_agent`, `accountant`, `collector`, broker roles), user profiles, self-service password management, and JWT authentication (`/api/v1/auth/`). |
| 22 | **`settings_app`** | Company branding, currency & dropdown catalogs, legal entity metadata (CR/Tax ID), Celery Beat automation governance, `@require_module` SaaS plan gating, and PWA manifest/service worker (`/manifest.json`, `/sw.js`). |
| 23 | **`audit`** | Immutable system-wide audit trail powered by `django-auditlog`, capturing actor, IP address, and field-level before/after diffs across financial, contract, lead, and permission events. |

---

<a id="security"></a>

## 🔒 Enterprise Security Architecture

Security is enforced as a first-class engineering boundary across every tenant, portal, integration, and container. Review our vulnerability disclosure policy in [SECURITY.md](SECURITY.md).

| Security Control | Implementation Details |
| :--- | :--- |
| **Fail-Closed R2 & LFI Protection** | `/media/secure/<filepath>` runs strict path normalization (`normalize_safe_media_path`) blocking directory traversal/LFI, verifies tenant prefix ownership (`tenants/<slug>/...`), blocks brokers from internal directories (`contracts`, `generated_pdfs`, `voip_recordings`, `cheques`, `lead_documents`), and issues 15-minute presigned URLs. |
| **Zero-`shell=True` Provisioning & Backups** | `provision_tenant.py`, `backup_tenant.py`, and `suspend_tenant.py` strictly use `subprocess.run(..., shell=False)`, `psycopg2.sql.Identifier`, regex allowlists for slugs/domains/hosts/plans, streaming gzip pipes, and JSON env payloads — eliminating shell and SQL injection vectors. |
| **Strict Portal & Broker Isolation** | 30+ views and API endpoints enforce hard isolation across CRM staff RBAC roles, external broker agencies (`broker_admin`/`broker_agent` restricted to own leads, holds, and `allowed_projects`), and isolated buyer OTP sessions. |
| **AI SQL Guardrail, XSS & Scoped Cache** | `ai_assistant` validates every generated SQL statement against an allowlisted read-only `SELECT` guardrail (`sql_guardrail.py`) rejecting DDL/DML/stacked queries and sensitive auth tables, escapes rendered output against XSS, and isolates AI cache entries per user and tenant. |
| **OTP Rate Limiting & Brute-Force Lockout** | Buyer portal authentication generates 6-digit single-use OTPs with 5-minute expiry, automatic invalidation of prior unused codes, per-phone cooldowns, and a 5-attempt lockout threshold. |
| **HMAC-SHA256 Webhook Verification** | Inbound webhooks for Meta Lead Ads, WhatsApp Cloud API, and VoIP gateways validate cryptographic HMAC signatures using constant-time comparison before touching application state. |
| **SSRF URL Validator** | Outbound webhook and custom HTTP gateway integrations validate resolved targets and block loopback (`127.0.0.0/8`), private RFC1918, link-local (`169.254.0.0/16`), and cloud metadata endpoints. |
| **Zip Slip & Zip Bomb Protection** | Backup restoration and archive processing validate extracted paths against target roots and enforce safe decompression bounds against Zip Slip and Zip Bomb attacks. |
| **Hardened Non-Root Docker Runtime** | Production images execute as unprivileged `appuser` behind a hardened Nginx reverse proxy with security headers, rate-limited endpoints, Redis auth, admin-only OpenAPI docs, and `django-auditlog` immutable tracking. |

---

<a id="how-to-run"></a>

## ⚡ Complete Step-by-Step How to Run Guide

### Option 1 — Local Development (Windows PowerShell & Linux / macOS)

**Prerequisites**: Python `3.12+`, Git, and optionally Redis `7+` (required only for live WebSockets and Celery workers; standard HTTP development runs out of the box with SQLite). On Linux/macOS, install WeasyPrint system libraries (`libcairo2`, `libpango-1.0-0`, `libpangocairo-1.0-0`, `libgdk-pixbuf2.0-0`, `gettext`) for PDF generation.

#### Windows (PowerShell)
```powershell
# 1. Clone the repository
git clone https://github.com/AhmedKhalid0/AQARCRM.git
cd AQARCRM

# 2. Create and activate virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. Install core & testing dependencies
python -m pip install --upgrade pip
pip install -r requirements/base.txt
pip install -r requirements/testing.txt

# 4. Create local environment file
Copy-Item .env.example .env

# 5. Apply migrations and seed initial roles, lookups, admin account & SaaS plans
python manage.py migrate
python manage.py seed_data
python manage.py seed_default_plans

# 6. Start the development server
python manage.py runserver
```

#### Linux / macOS (Bash)
```bash
# 1. Clone the repository
git clone https://github.com/AhmedKhalid0/AQARCRM.git
cd AQARCRM

# 2. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install core & testing dependencies
pip install --upgrade pip
pip install -r requirements/base.txt
pip install -r requirements/testing.txt

# 4. Create local environment file
cp .env.example .env

# 5. Apply migrations and seed initial roles, lookups, admin account & SaaS plans
python manage.py migrate
python manage.py seed_data
python manage.py seed_default_plans

# 6. Start the development server
python manage.py runserver
```

> 🔑 **Default Local Development Credentials** (created automatically by `manage.py seed_data`):
> - **URL**: `http://127.0.0.1:8000/`
> - **Username**: `admin` (`admin@aqarcrm.com`)
> - **Password**: `admin123456`
> *(Development only — change immediately or create a fresh superuser for production.)*

---

### Option 2 — Production Deployment with Docker Compose (Recommended)

```bash
# 1. Clone the repository
git clone https://github.com/AhmedKhalid0/AQARCRM.git
cd AQARCRM

# 2. Copy and configure production secrets
cp .env.production.example .env
# Edit .env and set strong SECRET_KEY, DB_PASSWORD, REDIS_PASSWORD, REDIS_URL,
# GEMINI_API_KEY, Cloudflare R2 credentials, SMTP, and webhook signing secrets

# 3. Build and launch the complete 7-service hardened stack
docker compose up -d --build

# 4. Verify migrations, static assets & SaaS plans (auto-run by entrypoint.sh on web boot)
docker compose exec -T web python manage.py migrate --noinput
docker compose exec -T web python manage.py collectstatic --noinput
docker compose exec -T web python manage.py seed_default_plans

# 5. Create your production superuser account
docker compose exec -it web python manage.py createsuperuser
```

#### Docker Production Services (`docker-compose.yml`)

| Service | Container Name | Image / Runtime | Exposed / Internal Ports | Responsibility |
| :--- | :--- | :--- | :---: | :--- |
| **`web`** | `aqarcrm_web` | `python:3.12-slim` (Gunicorn + Uvicorn ASGI, 4 workers) | `8000` (internal) | Django 5.1 ASGI web app, REST API v1 & WebSockets (non-root `appuser`) |
| **`postgres`** | `aqarcrm_postgres` | `postgres:16-alpine` | `127.0.0.1:5432` | Master control DB (`aqar_master`) + isolated tenant DBs (`aqar_<slug>`) |
| **`redis`** | `aqarcrm_redis` | `redis:7-alpine` (`--appendonly yes`, password-protected) | `127.0.0.1:6379` | Cache, distributed unit locks, Channels layer & Celery broker |
| **`celery_worker`** | `aqarcrm_celery_worker` | Same app image (`--concurrency=4`) | — | Async SMS/WhatsApp broadcasts, Meta leads, matching, backups & AI jobs |
| **`celery_beat`** | `aqarcrm_celery_beat` | Same app image (`DatabaseScheduler`) | — | Periodic reminders, hold expirations, stale-lead checks & backup schedules |
| **`nginx`** | `aqarcrm_nginx` | `nginx:1.25-alpine` | `80`, `443` | TLS termination, wildcard subdomain routing & static asset serving |
| **`certbot`** | `aqarcrm_certbot` | `certbot/certbot:latest` | — | Automated Let's Encrypt SSL certificate renewal (every 12 hours) |

> 📘 For Ubuntu server hardening, UFW firewall, Cloudflare wildcard DNS (`*.aqarcrm.example.com`), SSL certificates, and cron backups, see the full [Production Deployment Manual](docs/DEPLOYMENT.md).

---

### Option 3 — Isolated Staging Environment

Spin up a completely isolated staging stack on port **`8080`** (with its own PostgreSQL on `127.0.0.1:5433` and Redis on `127.0.0.1:6380`) without touching production volumes or networks:

```bash
cp .env.staging.example .env.staging
# Edit .env.staging with staging DB_PASSWORD, REDIS_PASSWORD, and SECRET_KEY
docker compose -f docker-compose.staging.yml up -d --build
```

Access staging at `http://localhost:8080/` (HTTPS via `8443`).

---

### Option 4 — Multi-Tenant CLI Operations

In addition to the web-based SaaS Master Cockpit (`/saas-master/`), operators can provision, back up, and manage tenant lifecycle states directly from the CLI:

```bash
# 1. Provision a new real estate company with an isolated PostgreSQL DB, Nginx vhost & admin user
#    --plan choices: starter | pro | enterprise | custom  (add --ssl to request Certbot SSL)
python scripts/provision_tenant.py \
  --slug horizon_dev \
  --name "شركة الأفق للتطوير العقاري" \
  --domain horizon.aqarcrm.example.com \
  --plan pro \
  --admin-email admin@horizon.example.com \
  --admin-password "ChangeMeStrongPass123!"

# 2. Export compressed .sql.gz backups (+ automatic Cloudflare R2 & rclone Google Drive sync)
python scripts/backup_tenant.py --slug horizon_dev
python scripts/backup_tenant.py --all

# 3. Suspend, expire, trial, or reactivate a tenant subscription
python scripts/suspend_tenant.py --slug horizon_dev --status suspended
python scripts/suspend_tenant.py --slug horizon_dev --status active
```

---

### 🔧 Environment Variables Reference

<details>
<summary><strong>Click to expand full environment variable reference (from <code>.env.production.example</code>)</strong></summary>

<br />

| Variable | Example / Default | Purpose |
| :--- | :--- | :--- |
| `DEBUG` | `False` | Must be `False` in production (`True` for local dev) |
| `SECRET_KEY` | `<strong-random-key>` | Django cryptographic signing key (required) |
| `ALLOWED_HOSTS` | `.example.com,crm.example.com,localhost,127.0.0.1` | Comma-separated allowed hosts & wildcard root domain |
| `CSRF_TRUSTED_ORIGINS` | `https://*.example.com,https://crm.example.com` | Trusted HTTPS origins for CSRF protection |
| `DB_ENGINE` | `django.db.backends.postgresql` | Database backend (SQLite default in dev if omitted) |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` | `aqar_master` / `aqarcrm_admin` / `<secret>` | PostgreSQL master credentials (`DB_PASSWORD` required by Docker) |
| `DB_HOST` / `DB_PORT` | `postgres` / `5432` | PostgreSQL service host and port |
| `REDIS_PASSWORD` | `<strong-redis-password>` | Required by `docker-compose.yml` to secure Redis 7 |
| `REDIS_URL` | `redis://:<password>@redis:6379/0` | Primary Redis URI for Channels & locking |
| `REDIS_CACHE_URL` | `redis://:<password>@redis:6379/1` | Dedicated Redis DB for application & AI caching |
| `CELERY_BROKER_URL` | `redis://:<password>@redis:6379/0` | Celery task queue broker URI |
| `GEMINI_API_KEY` | `<your-gemini-key>` | Master Google Gemini API key (tenants can override via BYOK) |
| `GEMINI_MODEL_NAME` | `gemini-2.5-flash` | Gemini model identifier for the AI Executive Analyst |
| `R2_ACCOUNT_ID` / `R2_ENDPOINT_URL` | `<account-id>` / `https://<id>.r2.cloudflarestorage.com` | Cloudflare R2 account & S3-compatible endpoint |
| `R2_ACCESS_KEY_ID` / `R2_SECRET_ACCESS_KEY` | `<r2-keys>` | Cloudflare R2 API credentials for private media & backups |
| `R2_BUCKET_NAME` / `R2_CUSTOM_DOMAIN` | `aqarcrm-media` / *(optional)* | Private R2 bucket name and optional custom domain |
| `EMAIL_BACKEND` / `EMAIL_HOST` / `EMAIL_PORT` | `...smtp.EmailBackend` / `smtp.office365.com` / `587` | Outbound transactional SMTP configuration (`EMAIL_USE_TLS=True`) |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` / `DEFAULT_FROM_EMAIL` | `noreply@example.com` / `<app-password>` | Authenticated sender credentials and display header |
| `VOIP_WEBHOOK_SECRET` | `<random-hmac-secret>` | HMAC signing secret authenticating VoIP CDR/event webhooks |
| `WHATSAPP_WEBHOOK_VERIFY_TOKEN` | `<random-verify-token>` | Meta WhatsApp Business Cloud API webhook verification token |
| `GDRIVE_RCLONE_REMOTE` | `gdrive` | Optional `rclone` remote name for secondary Google Drive backup sync |
| `SENTRY_DSN` / `SENTRY_TRACES_SAMPLE_RATE` / `ENVIRONMENT` | `https://<key>@glitchtip.example.com/1` / `0.1` / `production` | Sentry / GlitchTip error monitoring & APM tracing |

</details>

---

### 🗺️ Portal URLs & Routes Quick Map

| Route | Portal / Surface | Access Level |
| :--- | :--- | :--- |
| `/` | **Staff CRM Portal** (Dashboard, Leads, Units Matrix, Contracts, VoIP, AI Analyst) | Authenticated CRM Staff (RBAC + Plan Gating) |
| `/portal/` | **Buyer Self-Service & Post-Sales Portal** (OTP Login at `/portal/login/`) | Authenticated Property Buyers (Phone + 6-Digit OTP) |
| `/brokers/portal/login/` | **Broker Partner Portal** (Scoped Inventory, Countdown Holds, Leads, Commissions) | External Broker Admins & Sub-Agents |
| `/saas-master/` | **SaaS Master Operator Cockpit** (Provisioning, Plans, MRR, Quotas, Backups) | Platform Superusers |
| `/api/docs/` | **Swagger UI** Interactive REST API Explorer | Admin / Staff Only |
| `/api/redoc/` | **ReDoc** OpenAPI 3.0 Documentation | Admin / Staff Only |
| `/admin/` | **Django Administration Panel** | Staff / Superusers |

---

<a id="rest-api"></a>

## 📡 REST API v1 & OpenAPI 3.0 Documentation

AQAR CRM includes a complete, JWT-secured **REST API v1** built on Django REST Framework, `djangorestframework-simplejwt`, and `drf-spectacular` — ready for native iOS/Android apps, ERP sync, and partner integrations.

### Core API Endpoints

| Endpoint Prefix | Capabilities |
| :--- | :--- |
| `/api/docs/` • `/api/redoc/` • `/api/schema/` | Swagger UI, ReDoc & raw OpenAPI 3.0 schema (Admin/Staff protected) |
| `/api/v1/auth/` | JWT `login/`, `refresh/`, current profile `me/`, `change-password/`, `roles/`, `users/` |
| `/api/v1/leads/` • `/api/v1/pipeline/` • `/api/v1/activities/` | Lead CRUD & deduplication, Kanban stages, activities & calendar sync |
| `/api/v1/projects/` • `/api/v1/requests/` | Developments, live unit availability matrices, pricing & client request matching |
| `/api/v1/contracts/` • `/api/v1/payments/` • `/api/v1/cheques/` | Legal contracts, installment collection, penalties & post-dated cheque portfolios |
| `/api/v1/brokers/` • `/api/v1/commissions/` | Broker companies, countdown holds, split broker commissions & internal sales targets |
| `/api/v1/reports/` • `/api/v1/ai/` | Executive KPIs, cash flow analytics, AI chat (`/api/v1/ai/chat/`) & lead summaries |
| `/api/v1/sms/` • `/api/v1/notifications/` • `/api/v1/settings/` | SMS dispatch, real-time notifications & tenant configuration |
| `/api/whatsapp/` • `/api/meta/leadgen/` • `/api/check-phone/` | Signed WhatsApp & Meta Lead Ads webhooks + real-time phone deduplication utility |

### Quick JWT Authentication Example

```bash
# 1. Obtain a JWT access & refresh token pair
curl -X POST http://127.0.0.1:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123456"}'

# 2. Authenticate API requests with the returned Bearer access token
curl -X GET http://127.0.0.1:8000/api/v1/leads/ \
  -H "Authorization: Bearer <YOUR_ACCESS_TOKEN>" \
  -H "Accept: application/json"
```

---

<a id="testing-ci"></a>

## 🧪 Automated Testing & CI Quality Gate

[![CI Quality Gate](https://img.shields.io/badge/GitHub%20Actions-CI%20Quality%20Gate%20%7C%20757%2F757%20Passing-10b981?style=for-the-badge&logo=githubactions&logoColor=white)](.github/workflows/ci.yml)

Every push and Pull Request is validated automatically via [`.github/workflows/ci.yml`](.github/workflows/ci.yml) against Python 3.12 and a live Redis 7 service container — verifying Django system checks, migration drift, security boundaries, REST APIs, Celery tasks, legal contracts, broker/buyer portal isolation, and all **757 / 757 automated pytest tests (100% pass rate)**.

```bash
# 1. Run Django system & configuration checks
python manage.py check

# 2. Verify zero uncommitted model migration drift
python manage.py makemigrations --check --dry-run

# 3. Execute the complete 757-test suite with coverage reporting
pytest apps/ tests/ --nomigrations --cov=apps
```

---

## 🗂️ Project Structure & Technology Stack

### Repository Layout

```text
AQARCRM/
├── apps/                          # 23 modular Django domain applications
│   ├── saas_master/               #   Multi-tenant SaaS control plane, plans, MRR & quotas
│   ├── client_portal/             #   Pillar 4 buyer OTP portal, ledger, milestones & snagging
│   ├── brokers/                   #   Multi-tier broker partner portal, holds & split commissions
│   ├── common/                    #   Cloudflare R2 BYOS storage & fail-closed presigned proxy
│   ├── ai_assistant/              #   Gemini 2.5 Flash analyst, SQL guardrail, actions & PDFs
│   ├── projects/                  #   Developments, interactive units matrix & resale inventory
│   ├── leads/                     #   Lead capture, deduplication, scoring & round-robin routing
│   ├── pipeline/                  #   SortableJS drag-and-drop Kanban sales pipeline
│   ├── payments/                  #   A4 legal contracts, Arabic Tafqeet & installment schedules
│   ├── cheques/                   #   Bank cheque portfolios, clearance & bounce tracking
│   ├── reports/                   #   Executive KPIs & 30d–6y cash flow forecasting
│   ├── commissions/               #   Internal sales commission tiers, approvals & targets
│   ├── client_requests/           #   Buyer requirement tracker & automated unit matching
│   ├── voip/                      #   WebRTC softphone, Asterisk/SIP/Twilio/Zadarma PBX & SLA
│   ├── sms/                       #   6+ SMS gateway adapters, templates & Celery campaigns
│   ├── whatsapp/                  #   WhatsApp Business Cloud API & signed webhooks
│   ├── meta_leads/                #   Sub-3s Facebook & Instagram Lead Ads ingestion
│   ├── automation/                #   Visual rule-based CRM workflow automation engine
│   ├── activities/                #   FullCalendar calls, meetings, site visits & reminders
│   ├── notifications/             #   Django Channels WebSocket real-time notifications
│   ├── accounts/                  #   RBAC roles, profiles & JWT authentication
│   ├── settings_app/              #   Branding, @require_module gating, Celery Beat & PWA
│   └── audit/                     #   Immutable django-auditlog activity & diff tracking
├── config/                        # Django ASGI/WSGI, Celery, Channels routing & split settings
├── docs/                          # PRD, SRS, Architecture, DB Design, API Spec, Deployment & screenshots
├── nginx/                         # Production reverse proxy, staging config & tenant vhost template
├── requirements/                  # Modular dependencies (base, development, production, testing)
├── scripts/                       # Zero-shell CLI tools (provision_tenant, backup_tenant, suspend_tenant)
├── static/ & templates/           # RTL Bootstrap 5 UI, HTMX components, Chart.js & PWA assets
├── tests/                         # Cross-cutting security, RBAC, REST API, contract & Celery suites
├── docker-compose.yml             # 7-service hardened production stack
├── docker-compose.staging.yml     # Isolated staging stack (port 8080)
├── Dockerfile & entrypoint.sh     # Non-root Python 3.12 ASGI container & boot automation
├── LICENSE & NOTICE               # Apache License 2.0 & mandatory attribution notice
└── .github/workflows/             # Automated CI Quality Gate & deployment pipelines
```

### Full Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend & Async Runtime** | Python 3.12+, Django 5.1 (ASGI), Gunicorn + Uvicorn, Daphne, Django Channels 4, Celery 5.6, `django-celery-beat` |
| **Database & Cloud Storage** | PostgreSQL 16 (Database-per-Tenant), Redis 7 (AOF + Auth, Caching & Distributed Locks), Cloudflare R2 (`boto3` / `django-storages` / BYOS) |
| **AI & Document Generation** | Google Gemini 2.5 Flash, Allowlisted SQL Guardrail, WeasyPrint (Cairo/Amiri RTL PDFs), OpenPyXL (Excel exports), Deterministic Arabic Tafqeet |
| **API & Real-Time** | Django REST Framework 3.16, SimpleJWT, `drf-spectacular` (OpenAPI 3.0 / Swagger / ReDoc), WebSockets (WSS) |
| **Telecom & Omnichannel** | WebRTC (`wss://`), Asterisk AMI / FreePBX, Grandstream GSM, SIP Trunks, Twilio, Zadarma, Meta Lead Ads, WhatsApp Cloud API, 6+ SMS Gateways |
| **Frontend & Experience** | Bootstrap 5 RTL, HTMX, SortableJS, Chart.js, FullCalendar, Progressive Web App (PWA) Manifest & Service Worker |
| **DevOps, Security & QA** | Docker & Docker Compose (Non-Root), Nginx 1.25, Certbot SSL, `django-auditlog`, Sentry / GlitchTip, Pytest (757 tests), GitHub Actions CI |

---

## 📚 Documentation & Project Governance

| Architecture & Specifications | Operations & Community |
| :--- | :--- |
| 🏛️ [System Architecture Specification](docs/03-ARCHITECTURE.md) | 📘 [Production Deployment Manual](docs/DEPLOYMENT.md) |
| 🗄️ [Database Schema & Design](docs/04-DATABASE-DESIGN.md) | 🗺️ [Product Roadmap & Progress Tracker](docs/ROADMAP.md) |
| 📡 [REST API Specification](docs/05-API-SPECIFICATION.md) | 📝 [Release Changelog](docs/CHANGELOG.md) |
| 🎨 [UI/UX Design Guidelines](docs/06-UI-UX-GUIDELINES.md) | 🤝 [Contributing Guide](CONTRIBUTING.md) |
| 📋 [Product Requirements (PRD)](docs/01-PRD.md) • [SRS](docs/02-SRS.md) | 🔒 [Security Policy](SECURITY.md) • 📜 [Code of Conduct](CODE_OF_CONDUCT.md) |

---

<a id="license-attribution"></a>

## 📄 License & Attribution Requirements (`Apache-2.0` + `NOTICE`)

**AQAR CRM** is open-source software licensed under the **Apache License, Version 2.0** ([`LICENSE`](LICENSE)) with a mandatory [`NOTICE`](NOTICE) attribution file.

You are free to use, modify, deploy commercially, and distribute AQAR CRM subject to the terms of **Apache License 2.0 (Sections 4b, 4c, and 4d)**:

1. **Preserve Original Attribution**: Any redistribution or derivative work **must retain** the [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE) files intact, preserving copyright and source attribution to **Eng. Ahmed Al-Gendy (`AQAR CRM`)** and referencing the original repository (`https://github.com/AhmedKhalid0/AQARCRM`).
2. **State All Modifications Prominently**: Any modified files **must carry prominent notices** stating that you changed the files and describing the modifications made.
3. **Credit in Derivative Distributions**: Documentation, distributions, or "About" screens displaying third-party notices must credit **"AQAR CRM by Eng. Ahmed Al-Gendy"**.

---

<div align="center">

Architected & Engineered by **Eng. Ahmed Al-Gendy (م. أحمد الجندي)**

🌐 **[ahmedalgendy.com](https://ahmedalgendy.com)** • 💼 **[GitHub (@AhmedKhalid0)](https://github.com/AhmedKhalid0)**

*If AQAR CRM powers your real estate operations or inspires your SaaS architecture, consider giving the repository a ⭐!*

</div>
