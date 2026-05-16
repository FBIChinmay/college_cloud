from django.core.management.base import BaseCommand
from core.models import Department

class Command(BaseCommand):
    help = 'Add initial departments'

    def handle(self, *args, **kwargs):
        departments = [
            {'name': 'Computer Science and Engineering', 'code': 'CSE'},
            {'name': 'Electronics and Communication Engineering', 'code': 'ECE'},
            {'name': 'Mechanical Engineering', 'code': 'ME'},
            {'name': 'Civil Engineering', 'code': 'CE'},
            {'name': 'Information Science and Engineering', 'code': 'ISE'},
            {'name': 'Electrical and Electronics Engineering', 'code': 'EEE'},
        ]

        for dept in departments:
            Department.objects.get_or_create(
                code=dept['code'],
                defaults={'name': dept['name']}
            )
            self.stdout.write(
                self.style.SUCCESS(f'Successfully created department {dept["name"]}')
            ) 