from django.core.management.base import BaseCommand
from django.db import transaction

from assets.models import Asset
from assets.utils import generate_sample_assets


class Command(BaseCommand):
    help = "Seed the database with demo assets (e.g. `python manage.py seed_assets --count 50`)."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=50, help="Number of demo assets to create.")

    def handle(self, *args, **options):
        count = options["count"]
        with transaction.atomic():
            new_assets = generate_sample_assets(count)
            Asset.objects.bulk_create(new_assets)
        # bulk_create() bypasses save(), so QR codes need generating individually
        for a in Asset.objects.filter(asset_id__in=[x.asset_id for x in new_assets]):
            a.generate_qr_code()
        self.stdout.write(self.style.SUCCESS(f"Seeded {count} demo assets with QR codes."))
