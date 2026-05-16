import os
from django.core.management.base import BaseCommand
from django.conf import settings
from core.models import TimetableUpload

class Command(BaseCommand):
    help = 'Clean up timetable uploads that reference missing files'

    def add_arguments(self, parser):
        parser.add_argument(
            '--delete',
            action='store_true',
            help='Delete records that reference missing files',
        )

    def handle(self, *args, **options):
        # Get all timetable uploads
        uploads = TimetableUpload.objects.all()
        
        missing_count = 0
        deleted_count = 0
        
        for upload in uploads:
            # Check if the file exists
            if upload.excel_file:
                file_path = os.path.join(settings.MEDIA_ROOT, str(upload.excel_file))
                if not os.path.exists(file_path):
                    self.stdout.write(
                        self.style.WARNING(
                            f'File not found: {upload.excel_file.name} for upload ID {upload.id}'
                        )
                    )
                    missing_count += 1
                    
                    # Delete the record if requested
                    if options['delete']:
                        upload.delete()
                        deleted_count += 1
                        self.stdout.write(
                            self.style.SUCCESS(
                                f'Deleted upload ID {upload.id}'
                            )
                        )
                else:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'File exists: {upload.excel_file.name}'
                        )
                    )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f'No file associated with upload ID {upload.id}'
                    )
                )
        
        if options['delete']:
            self.stdout.write(
                self.style.SUCCESS(
                    f'Cleanup complete. {missing_count} uploads referenced missing files. {deleted_count} records deleted.'
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f'Cleanup complete. {missing_count} uploads reference missing files. Use --delete to remove them.'
                )
            )