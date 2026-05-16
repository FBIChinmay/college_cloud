import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'academic_management.settings')
django.setup()

from django.test import RequestFactory
from django.contrib.auth.models import AnonymousUser
from core.views import home
from core.models import HomepageFeature

# Create a mock request
factory = RequestFactory()
request = factory.get('/')
request.user = AnonymousUser()

# Call the home view
response = home(request)

# Print response content
print("Response status code:", response.status_code)
print("Features in context:", len(response.context_data.get('features', [])))

features = response.context_data.get('features', [])
for feature in features:
    print(f"Feature: {feature.title}, Has image: {bool(feature.image)}")