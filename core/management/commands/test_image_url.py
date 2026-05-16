from django.core.management.base import BaseCommand
from core.models import HomepageFeature

class Command(BaseCommand):
    help = 'Test image URLs for homepage features'

    def handle(self, *args, **options):
        features = HomepageFeature.objects.exclude(image='').all()
        self.stdout.write(f"Found {features.count()} features with images\n")
        
        for feature in features:
            self.stdout.write(f"Feature: {feature.title}")
            self.stdout.write(f"  Image URL: {feature.image.url}")
            self.stdout.write(f"  Image Path: {feature.image.path}")
            self.stdout.write("---")