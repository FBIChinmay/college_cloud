from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import time, date
from core.models import (
    User, Department, Section, Course, Teacher, Student, 
    TimeSlot, TimetableEntry, AttendanceRecord
)


class Command(BaseCommand):
    help = 'Test the enhanced timetable system with sample data'

    def handle(self, *args, **options):
        self.stdout.write('Setting up enhanced timetable system test data...')
        
        try:
            # Create or get department
            dept, created = Department.objects.get_or_create(
                name='Computer Science',
                defaults={'code': 'CS'}
            )
            if created:
                self.stdout.write(f'Created department: {dept.name}')
            else:
                self.stdout.write(f'Using existing department: {dept.name}')
            
            # Create or get section
            section, created = Section.objects.get_or_create(
                name='A',
                department=dept,
                semester=3,
                academic_year='2024-2025',
                defaults={'capacity': 30}
            )
            if created:
                self.stdout.write(f'Created section: {section.name}')
            else:
                self.stdout.write(f'Using existing section: {section.name}')
            
            # Create or get courses
            courses_data = [
                {'name': 'Data Structures', 'code': 'CS301', 'credits': 4, 'semester': 3},
                {'name': 'Database Systems', 'code': 'CS302', 'credits': 3, 'semester': 3},
                {'name': 'Computer Networks', 'code': 'CS303', 'credits': 3, 'semester': 4},
                {'name': 'Software Engineering', 'code': 'CS304', 'credits': 4, 'semester': 4},
            ]
            
            courses = []
            for course_data in courses_data:
                course, created = Course.objects.get_or_create(
                    code=course_data['code'],
                    defaults={
                        'name': course_data['name'],
                        'credits': course_data['credits'],
                        'semester': course_data['semester'],
                        'department': dept
                    }
                )
                courses.append(course)
                if created:
                    self.stdout.write(f'Created course: {course.name}')
                else:
                    self.stdout.write(f'Using existing course: {course.name}')
            
            # Create or get teacher
            teacher_user, created = User.objects.get_or_create(
                username='teacher_test',
                defaults={
                    'first_name': 'John',
                    'last_name': 'Doe',
                    'email': 'teacher@test.com',
                    'is_staff': True,
                    'user_type': 'teacher',
                    'department': dept
                }
            )
            if created:
                teacher_user.set_password('testpass123')
                teacher_user.save()
                self.stdout.write(f'Created teacher user: {teacher_user.username}')
            else:
                self.stdout.write(f'Using existing teacher user: {teacher_user.username}')
            
            teacher, created = Teacher.objects.get_or_create(
                user=teacher_user,
                defaults={
                    'department': dept,
                    'qualification': 'M.Tech',
                    'experience': 5,
                    'specialization': 'Computer Science',
                    'joining_date': date(2020, 8, 1),
                    'email': 'teacher@test.com'
                }
            )
            if created:
                self.stdout.write(f'Created teacher: {teacher.user.get_full_name()}')
            else:
                self.stdout.write(f'Using existing teacher: {teacher.user.get_full_name()}')
            
            # Assign teacher to courses
            for course in courses:
                course.teacher = teacher
                course.save()
            
            # Create or get students
            students_data = [
                {'first_name': 'Alice', 'last_name': 'Johnson', 'usn': 'CS001'},
                {'first_name': 'Bob', 'last_name': 'Smith', 'usn': 'CS002'},
                {'first_name': 'Charlie', 'last_name': 'Brown', 'usn': 'CS003'},
                {'first_name': 'Diana', 'last_name': 'Wilson', 'usn': 'CS004'},
                {'first_name': 'Eve', 'last_name': 'Davis', 'usn': 'CS005'},
            ]
            
            students = []
            for student_data in students_data:
                student_user, created = User.objects.get_or_create(
                    username=f"student_{student_data['usn'].lower()}",
                    defaults={
                        'first_name': student_data['first_name'],
                        'last_name': student_data['last_name'],
                        'email': f"{student_data['usn'].lower()}@test.com",
                        'user_type': 'student',
                        'department': dept
                    }
                )
                if created:
                    student_user.set_password('testpass123')
                    student_user.save()
                    self.stdout.write(f'Created student user: {student_user.username}')
                else:
                    self.stdout.write(f'Using existing student user: {student_user.username}')
                
                student, created = Student.objects.get_or_create(
                    user=student_user,
                    defaults={
                        'usn': student_data['usn'],
                        'department': dept,
                        'section': section,
                        'current_semester': 3,
                        'admission_year': 2024
                    }
                )
                if created:
                    self.stdout.write(f'Created student: {student.user.get_full_name()}')
                else:
                    self.stdout.write(f'Using existing student: {student.user.get_full_name()}')
                
                students.append(student)
            
            # Create time slots
            time_slots_data = [
                {'day': 'monday', 'start_time': time(9, 0), 'end_time': time(10, 0)},
                {'day': 'monday', 'start_time': time(10, 0), 'end_time': time(11, 0)},
                {'day': 'monday', 'start_time': time(11, 0), 'end_time': time(12, 0)},
                {'day': 'monday', 'start_time': time(14, 0), 'end_time': time(15, 0)},
                {'day': 'monday', 'start_time': time(15, 0), 'end_time': time(16, 0)},
                {'day': 'tuesday', 'start_time': time(9, 0), 'end_time': time(10, 0)},
                {'day': 'tuesday', 'start_time': time(10, 0), 'end_time': time(11, 0)},
                {'day': 'tuesday', 'start_time': time(11, 0), 'end_time': time(12, 0)},
                {'day': 'tuesday', 'start_time': time(14, 0), 'end_time': time(15, 0)},
                {'day': 'tuesday', 'start_time': time(15, 0), 'end_time': time(16, 0)},
            ]
            
            time_slots = []
            for slot_data in time_slots_data:
                slot, created = TimeSlot.objects.get_or_create(
                    day=slot_data['day'],
                    start_time=slot_data['start_time'],
                    end_time=slot_data['end_time']
                )
                time_slots.append(slot)
                if created:
                    self.stdout.write(f'Created time slot: {slot}')
                else:
                    self.stdout.write(f'Using existing time slot: {slot}')
            
            # Create timetable entries
            timetable_entries = []
            for i, course in enumerate(courses):
                if i < len(time_slots):
                    entry, created = TimetableEntry.objects.get_or_create(
                        course=course,
                        section=section,
                        teacher=teacher,
                        time_slot=time_slots[i],
                        academic_year='2024-2025',
                        defaults={
                            'room_number': f'Room {i+1}',
                            'is_active': True
                        }
                    )
                    timetable_entries.append(entry)
                    if created:
                        self.stdout.write(f'Created timetable entry: {entry}')
                    else:
                        self.stdout.write(f'Using existing timetable entry: {entry}')
            
            # Create sample attendance records for today
            today = timezone.now().date()
            for entry in timetable_entries[:2]:  # Only first 2 entries
                for student in students:
                    # Randomly mark some students as present/absent
                    import random
                    status = random.choice(['present', 'absent', 'late'])
                    
                    attendance_record, created = AttendanceRecord.objects.get_or_create(
                        timetable_entry=entry,
                        student=student,
                        date=today,
                        defaults={
                            'status': status,
                            'marked_by': teacher_user,
                            'remarks': f'Test attendance for {today}'
                        }
                    )
                    if created:
                        self.stdout.write(f'Created attendance record: {student.user.get_full_name()} - {status}')
                    else:
                        self.stdout.write(f'Using existing attendance record: {student.user.get_full_name()}')
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'\nEnhanced timetable system test data setup complete!\n'
                    f'Department: {dept.name}\n'
                    f'Section: {section.name}\n'
                    f'Courses: {len(courses)}\n'
                    f'Students: {len(students)}\n'
                    f'Time slots: {len(time_slots)}\n'
                    f'Timetable entries: {len(timetable_entries)}\n\n'
                    f'You can now:\n'
                    f'1. Login as teacher (username: teacher_test, password: testpass123)\n'
                    f'2. Go to /teacher/timetable/ to see clickable periods\n'
                    f'3. Click on any period to mark attendance\n'
                    f'4. Login as any student (username: student_cs001, password: testpass123)\n'
                    f'5. Go to /student/timetable/ to see clickable periods\n'
                    f'6. Click on any period to see details'
                )
            )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error setting up test data: {str(e)}')
            )
