"""Command to add extra AI tokens to company balance via CLI."""
from django.core.management.base import BaseCommand
from apps.ai_assistant.services.quota_service import AIQuotaService


class Command(BaseCommand):
    help = 'Adds extra AI tokens to the company balance (e.g. --amount=1000000)'

    def add_arguments(self, parser):
        parser.add_argument('--amount', type=int, required=True, help='Number of extra tokens to add')

    def handle(self, *args, **options):
        amount = options['amount']
        if amount <= 0:
            self.stdout.write(self.style.ERROR("Amount must be a positive integer."))
            return

        new_balance = AIQuotaService.add_extra_tokens(amount)
        self.stdout.write(self.style.SUCCESS(f"Successfully added {amount:,} extra tokens. Total extra balance: {new_balance:,} tokens."))
