from django.core.management.base import BaseCommand
from core.models import HomePageContent, Statistic

class Command(BaseCommand):
    help = 'Create default homepage content and statistics'

    def handle(self, *args, **options):
        # Create default homepage content
        if not HomePageContent.objects.exists():
            HomePageContent.objects.create(
                about_title="About Our College",
                about_description="We are committed to providing quality education and fostering academic excellence through innovative teaching methods and state-of-the-art facilities."
            )
            self.stdout.write(
                self.style.SUCCESS('Successfully created default homepage content')
            )
        else:
            self.stdout.write(
                self.style.WARNING('Homepage content already exists')
            )

        # Create default statistics if none exist
        if not Statistic.objects.exists():
            Statistic.objects.create(
                title="Students",
                value="5000+",
                icon="fas fa-user-graduate",
                order=100
            )
            Statistic.objects.create(
                title="Faculty Members",
                value="200+",
                icon="fas fa-chalkboard-teacher",
                order=200
            )
            Statistic.objects.create(
                title="Courses",
                value="50+",
                icon="fas fa-book",
                order=300
            )
            Statistic.objects.create(
                title="Placement Rate",
                value="95%",
                icon="fas fa-chart-line",
                order=400
            )
            self.stdout.write(
                self.style.SUCCESS('Successfully created default statistics')
            )
        else:
            self.stdout.write(
                self.style.WARNING('Statistics already exist')
            )