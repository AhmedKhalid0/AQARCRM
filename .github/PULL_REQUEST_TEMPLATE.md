## Summary

<!-- Briefly describe the problem solved or feature added by this Pull Request. -->

### Related Issue(s)
<!-- Closes #123 -->

## Type of Change

- [ ] 🐛 Bug fix (non-breaking change fixing an issue)
- [ ] ✨ New feature (non-breaking change adding functionality)
- [ ] 🔒 Security hardening / vulnerability fix
- [ ] ♻️ Refactoring / performance improvement
- [ ] 📝 Documentation / localization update
- [ ] 🐳 DevOps / Docker / CI update

## Affected Modules

<!-- e.g., apps/client_portal, apps/brokers, apps/common, templates/, docs/ -->

## Verification & Testing

- [ ] `python manage.py check` passes with zero errors
- [ ] `python manage.py makemigrations --check --dry-run` confirms no ungenerated migrations
- [ ] `pytest apps/ --nomigrations` passes 100%
- [ ] Added or updated unit/integration tests covering the changes
- [ ] Verified multi-tenant & role-based permission boundaries (CRM staff, Brokers, Client Portal)
- [ ] Confirmed no secrets, `.env` files, backups, or personal domains were introduced

## Screenshots / API Output (if applicable)

<!-- Attach before/after screenshots for UI changes or sample JSON responses for API changes. -->
