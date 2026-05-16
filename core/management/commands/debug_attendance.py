from django.core.management.base import BaseCommand
from core.models import AttendanceRecord, Attendance, Student, User

class Command(BaseCommand):
    help = 'Debug attendance records and student relationships'

    def handle(self, *args, **options):
        self.stdout.write('=== ATTENDANCE DEBUG INFORMATION ===\n')
        
        # Check AttendanceRecord count
        attendance_count = AttendanceRecord.objects.count()
        self.stdout.write(f'Total AttendanceRecord entries: {attendance_count}')
        
        # Check old Attendance count
        old_attendance_count = Attendance.objects.count()
        self.stdout.write(f'Total old Attendance entries: {old_attendance_count}')
        
        # Check student count
        student_count = Student.objects.count()
        self.stdout.write(f'Total students: {student_count}')
        
        # List all students
        self.stdout.write('\n=== ALL STUDENTS ===')
        for student in Student.objects.all().select_related('user'):
            self.stdout.write(f'Student ID: {student.id}, Name: {student.user.get_full_name()}, USN: {student.usn}, User ID: {student.user.id}')
        
        # List students with attendance records
        self.stdout.write('\n=== STUDENTS WITH ATTENDANCE RECORDS ===')
        students_with_attendance = Student.objects.filter(
            timetable_attendance__isnull=False
        ).distinct().select_related('user')
        
        for student in students_with_attendance:
            attendance_records = AttendanceRecord.objects.filter(student=student)
            self.stdout.write(f'Student: {student.user.get_full_name()} (ID: {student.id})')
            self.stdout.write(f'  Attendance records: {attendance_records.count()}')
            for record in attendance_records:
                self.stdout.write(f'    - {record.date}: {record.status} ({record.timetable_entry.course.name})')
        
        # Check if there are any student users who can log in
        self.stdout.write('\n=== STUDENT USERS (who can log in) ===')
        student_users = User.objects.filter(user_type='student')
        for user in student_users:
            try:
                student = Student.objects.get(user=user)
                attendance_count = AttendanceRecord.objects.filter(student=student).count()
                self.stdout.write(f'User: {user.get_full_name()} (ID: {user.id}) -> Student ID: {student.id}, Attendance: {attendance_count}')
            except Student.DoesNotExist:
                self.stdout.write(f'User: {user.get_full_name()} (ID: {user.id}) -> NO STUDENT PROFILE!')
        
        self.stdout.write('\n=== DEBUG COMPLETE ===')