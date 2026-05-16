import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'academic_management.settings')
django.setup()

from core.models import HomepageFeature

features = HomepageFeature.objects.all()
print('Total features:', len(features))

for f in features:
    print(f'{f.display_order}. {f.title} - Has image: {bool(f.image)}')