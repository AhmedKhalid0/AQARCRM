"""Management command: auto_backup — Daily automated backup."""
from django.core.management.base import BaseCommand
from apps.settings_app.backup import create_backup


class Command(BaseCommand):
    help = 'Create an automated backup (database + media). Keep only last 5.'

    def handle(self, *args, **options):
        self.stdout.write('Creating automated backup...')
        try:
            zip_path = create_backup()
            self.stdout.write(self.style.SUCCESS(f'Backup created: {zip_path}'))
        except Exception as e:
            self.stderr.write(self.style.ERROR(f'Backup failed: {e}'))
