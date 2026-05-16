import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'academic_management.settings')
django.setup()

from django.template.loader import render_to_string
from core.models import HomepageFeature

features = HomepageFeature.objects.filter(is_active=True).order_by('display_order', '-created_at')[:5]
html = render_to_string('core/home.html', {'features': features})

if 'feature-carousel' in html:
    print('Carousel HTML found')
else:
    print('Carousel HTML not found')
    
print('Features count in context:', len(features))

# Check if the carousel section is in the HTML
start = html.find('<!-- Homepage Features Carousel -->')
end = html.find('<!-- About Section -->')

if start != -1 and end != -1:
    print('Carousel section found in template')
    carousel_html = html[start:end]
    if 'carousel-item' in carousel_html:
        print('Carousel items found')
    else:
        print('No carousel items found')
else:
    print('Carousel section not found')