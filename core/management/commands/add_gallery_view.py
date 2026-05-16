import os
from django.core.management.base import BaseCommand
from django.conf import settings

class Command(BaseCommand):
    help = 'Add gallery view to views.py'

    def handle(self, *args, **options):
        views_file_path = os.path.join(settings.BASE_DIR, 'core', 'views.py')
        
        # Read the current content
        with open(views_file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check if gallery view already exists
        if 'def gallery(request):' in content:
            self.stdout.write(self.style.WARNING('Gallery view already exists'))
            return
        
        # Find the right place to insert the gallery view
        # Look for the line after the home view function
        home_view_end = content.find("return render(request, 'core/home.html', {'features': features})")
        if home_view_end == -1:
            self.stdout.write(self.style.ERROR('Could not find home view function'))
            return
            
        # Find the end of the line
        home_view_end = content.find('\n', home_view_end) + 1
        
        # Create the gallery view function
        gallery_view = '''
def gallery(request):
    """Display gallery images"""
    from .models import GalleryImage
    images = GalleryImage.objects.filter(is_active=True).order_by('-uploaded_at')
    return render(request, 'core/gallery.html', {'images': images})
'''
        
        # Insert the gallery view after the home view
        new_content = content[:home_view_end] + gallery_view + '\n' + content[home_view_end:]
        
        # Write the new content back to the file
        with open(views_file_path, 'w', encoding='utf-8') as f:
            f.write(new_content)
            
        self.stdout.write(self.style.SUCCESS('Successfully added gallery view to views.py'))