# AQAR CRM - Project Changelog

All notable changes to the AQAR CRM project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [0.1.0] - 2026-08-09

### Added - Project Foundation
- ✅ Created PRD (Product Requirements Document)
- ✅ Created SRS (Software Requirements Specification)
- ✅ Created Architecture Document
- ✅ Created Database Design Document
- ✅ Created API Specification
- ✅ Created UI/UX Design Guidelines
- ✅ Created Skill File for AI reference

### Decisions Made
- **Frontend Stack**: Django Templates + HTMX + Alpine.js + Bootstrap 5 RTL
- **Backend Stack**: Django 5.1 + DRF + Django Channels
- **Database**: SQLite (dev) + PostgreSQL (prod)
- **Language**: Arabic primary, English secondary
- **Authentication**: Password-based (no OTP)
- **Notifications**: Real-time via WebSocket (Django Channels)
- **Currency**: Dynamic from dashboard settings
- **Multi-tenant**: No (single company)
- **Audit Trail**: django-auditlog (track all changes)

### Requirements Confirmed
- File upload system for contracts and documents
- Simple payment tracking
- Import leads from Excel
- Export reports to Excel/PDF
- Projects from own company AND external developers
- Client request system for unavailable units
- Complete change log for all sales activities

---

## [Unreleased]

### Planned - Phase 1 (Sprint 1)
- [ ] Django project setup and configuration
- [ ] User authentication and role management
- [ ] Project and unit CRUD
- [ ] Base template with sidebar and navbar
- [ ] Audit trail setup (django-auditlog)
- [ ] Dynamic settings system

### Planned - Phase 2 (Sprint 2)
- [ ] Lead management CRUD
- [ ] Sales pipeline with Kanban board
- [ ] Stage history tracking
- [ ] Suggestion engine
- [ ] Lead documents upload

### Planned - Phase 3 (Sprint 3)
- [ ] Activities and calendar
- [ ] Dashboard (Sales + Manager)
- [ ] Client requests system

### Planned - Phase 4 (Sprint 4)
- [ ] Notifications (WebSocket)
- [ ] Reports and analytics
- [ ] Simple payment tracking

### Planned - Phase 5 (Sprint 5)
- [ ] Import/Export (Excel)
- [ ] i18n (Arabic/English)
- [ ] REST APIs completion
- [ ] Performance optimization
- [ ] Final UI polish
