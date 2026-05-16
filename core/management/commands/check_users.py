from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from core.models import Student, Teacher, Department

User = get_user_model()

class Command(BaseCommand):
    help = 'Check for users with missing profiles that might cause redirect loops'

    def handle(self, *args, **options):
        self.stdout.write('Checking for users with missing profiles...')
        
        # Check students
        students = User.objects.filter(user_type='student')
        for student in students:
            try:
                Student.objects.get(user=student)
                self.stdout.write(f'✓ Student {student.username} has profile')
            except Student.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'✗ Student {student.username} missing profile'))
        
        # Check teachers
        teachers = User.objects.filter(user_type='teacher')
        for teacher in teachers:
            try:
                Teacher.objects.get(user=teacher)
                self.stdout.write(f'✓ Teacher {teacher.username} has profile')
            except Teacher.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'✗ Teacher {teacher.username} missing profile'))
        
        # Check HODs
        hods = User.objects.filter(user_type='hod')
        for hod in hods:
            try:
                Department.objects.get(hod_user=hod)
                self.stdout.write(f'✓ HOD {hod.username} has profile')
            except Department.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'✗ HOD {hod.username} missing profile'))
        
        # Check users with invalid user types
        invalid_users = User.objects.exclude(user_type__in=['student', 'teacher', 'hod', 'principal'])
        for user in invalid_users:
            self.stdout.write(self.style.ERROR(f'✗ User {user.username} has invalid user_type: {user.user_type}'))
        
        self.stdout.write(self.style.SUCCESS('User profile check completed'))
