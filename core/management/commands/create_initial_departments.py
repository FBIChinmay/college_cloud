from django.core.management.base import BaseCommand
from core.models import Department

class Command(BaseCommand):
    help = 'Creates initial departments for the college'

    def handle(self, *args, **kwargs):
        departments = [
            {
                'name': 'Computer Science Engineering',
                'description': 'Department of Computer Science and Engineering'
            },
            {
                'name': 'Information Science Engineering',
                'description': 'Department of Information Science and Engineering'
            },
            {
                'name': 'Electronics & Communication Engineering',
                'description': 'Department of Electronics and Communication Engineering'
            },
            {
                'name': 'Electrical & Electronics Engineering',
                'description': 'Department of Electrical and Electronics Engineering'
            },
            {
                'name': 'Mechanical Engineering',
                'description': 'Department of Mechanical Engineering'
            },
            {
                'name': 'Civil Engineering',
                'description': 'Department of Civil Engineering'
            }
        ]

        for dept_data in departments:
            Department.objects.get_or_create(
                name=dept_data['name'],
                defaults={'description': dept_data['description']}
            )
            self.stdout.write(
                self.style.SUCCESS(f'Successfully created department "{dept_data["name"]}"')
            ) 