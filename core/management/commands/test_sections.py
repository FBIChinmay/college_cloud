#!/usr/bin/env python
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from core.models import Department, Section, Student
from django.db import transaction

User = get_user_model()

class Command(BaseCommand):
    help = 'Test section management functionality and add sample sections'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Testing Section Management System...'))
        
        try:
            # Find an HOD user
            hod_users = User.objects.filter(user_type='hod')
            if not hod_users.exists():
                self.stdout.write(self.style.ERROR('No HOD users found. Please create an HOD user first.'))
                return
            
            hod_user = hod_users.first()
            self.stdout.write(f'Using HOD user: {hod_user.username}')
            
            # Get the department
            try:
                department = Department.objects.get(hod_user=hod_user)
                self.stdout.write(f'Department: {department.name}')
            except Department.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'No department found for HOD {hod_user.username}'))
                return
            
            # Check existing sections
            existing_sections = Section.objects.filter(department=department)
            self.stdout.write(f'Existing sections: {existing_sections.count()}')
            
            if existing_sections.exists():
                self.stdout.write('Current sections:')
                for section in existing_sections:
                    self.stdout.write(f'  - {section.name} (Sem {section.semester}, {section.academic_year}) - {section.get_student_count()}/{section.capacity} students')
            
            # Create sample sections if none exist
            if not existing_sections.exists():
                self.stdout.write('Creating sample sections...')
                
                with transaction.atomic():
                    # Create sections for different semesters
                    sections_data = [
                        {'name': 'A', 'semester': 1, 'academic_year': '2024-2025', 'capacity': 60},
                        {'name': 'B', 'semester': 1, 'academic_year': '2024-2025', 'capacity': 60},
                        {'name': 'A', 'semester': 2, 'academic_year': '2024-2025', 'capacity': 55},
                        {'name': 'B', 'semester': 2, 'academic_year': '2024-2025', 'capacity': 55},
                        {'name': 'A', 'semester': 3, 'academic_year': '2024-2025', 'capacity': 50},
                        {'name': 'B', 'semester': 3, 'academic_year': '2024-2025', 'capacity': 50},
                    ]
                    
                    for data in sections_data:
                        section = Section.objects.create(
                            name=data['name'],
                            department=department,
                            semester=data['semester'],
                            academic_year=data['academic_year'],
                            capacity=data['capacity'],
                            created_by=hod_user
                        )
                        self.stdout.write(f'  Created: {section}')
                
                self.stdout.write(self.style.SUCCESS('Sample sections created successfully!'))
            
            # Check students without sections
            students_without_sections = Student.objects.filter(department=department, section__isnull=True)
            self.stdout.write(f'Students without sections: {students_without_sections.count()}')
            
            if students_without_sections.exists():
                self.stdout.write('Students without sections:')
                for student in students_without_sections[:5]:  # Show first 5
                    self.stdout.write(f'  - {student.user.get_full_name()} ({student.usn}) - Sem {student.current_semester}')
                if students_without_sections.count() > 5:
                    self.stdout.write(f'  ... and {students_without_sections.count() - 5} more')
            
            # Test section statistics
            sections = Section.objects.filter(department=department)
            total_capacity = sum(section.capacity for section in sections)
            total_students = sum(section.get_student_count() for section in sections)
            
            self.stdout.write(f'\nSection Statistics:')
            self.stdout.write(f'  Total sections: {sections.count()}')
            self.stdout.write(f'  Total capacity: {total_capacity}')
            self.stdout.write(f'  Total students assigned: {total_students}')
            self.stdout.write(f'  Available capacity: {total_capacity - total_students}')
            
            # Test section validation
            self.stdout.write(f'\nTesting section validation...')
            try:
                # Test invalid section name
                invalid_section = Section(
                    name='12',  # Invalid - should be single letter
                    department=department,
                    semester=1,
                    academic_year='2024-2025',
                    capacity=60
                )
                invalid_section.full_clean()
                self.stdout.write(self.style.WARNING('Validation failed to catch invalid section name'))
            except Exception as e:
                self.stdout.write(self.style.SUCCESS(f'Validation correctly caught invalid section name: {e}'))
            
            self.stdout.write(self.style.SUCCESS('\nSection management system test completed successfully!'))
            self.stdout.write('\nTo test the web interface:')
            self.stdout.write(f'1. Login as HOD: {hod_user.username}')
            self.stdout.write('2. Go to dashboard and click "Manage Sections"')
            self.stdout.write('3. Test creating, editing, and managing sections')
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error testing section management: {e}'))
            import traceback
            self.stdout.write(traceback.format_exc())
