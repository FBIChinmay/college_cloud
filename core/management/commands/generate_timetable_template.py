from django.core.management.base import BaseCommand
import pandas as pd
from datetime import datetime
import os
from core.models import Course, Teacher, Section, Department

class Command(BaseCommand):
    help = 'Generate a sample Excel template for timetable uploads'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output',
            type=str,
            default='timetable_template.xlsx',
            help='Output filename for the template'
        )
        parser.add_argument(
            '--department-id',
            type=int,
            help='Department ID to generate template for (optional)'
        )

    def handle(self, *args, **options):
        output_file = options['output']
        department_id = options.get('department_id')
        
        # Get actual data from database
        try:
            if department_id:
                department = Department.objects.get(id=department_id)
                courses = Course.objects.filter(department=department)
                teachers = Teacher.objects.filter(department=department)
                sections = Section.objects.filter(department=department)
            else:
                # Use first available department or create sample data
                departments = Department.objects.all()
                if departments.exists():
                    department = departments.first()
                    courses = Course.objects.filter(department=department)
                    teachers = Teacher.objects.filter(department=department)
                    sections = Section.objects.filter(department=department)
                else:
                    department = None
                    courses = []
                    teachers = []
                    sections = []
            
            # Create sample data with actual database content
            sample_data = []
            
            if courses.exists() and teachers.exists() and sections.exists():
                # Use actual data
                section = sections.first()
                course_list = list(courses[:6])  # Get up to 6 courses
                teacher_list = list(teachers[:6])  # Get up to 6 teachers
                
                days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
                time_slots = ['08:30-09:30', '09:30-10:30', '10:30-10:45', '10:45-11:45', '11:15-12:45']
                
                # Add some breaks
                sample_data_with_breaks = []
                for i, day in enumerate(days):
                    for j, time_slot in enumerate(time_slots):
                        if j == 2:  # Add a break
                            sample_data_with_breaks.append({
                                'Course': 'Break',
                                'Section': section.name,
                                'Day': day,
                                'Time_Slot': 'Break',
                                'Teacher': '',
                                'Room_Number': ''
                            })
                        else:
                            course_idx = (i * len(time_slots) + j) % len(course_list)
                            teacher_idx = (i * len(time_slots) + j) % len(teacher_list)
                            
                            # Skip break index
                            actual_idx = course_idx if course_idx < len(course_list) else 0
                            actual_teacher_idx = teacher_idx if teacher_idx < len(teacher_list) else 0
                            
                            sample_data_with_breaks.append({
                                'Course': course_list[actual_idx].name,
                                'Section': section.name,
                                'Day': day,
                                'Time_Slot': time_slot,
                                'Teacher': teacher_list[actual_teacher_idx].get_full_name(),
                                'Room_Number': f'Room {101 + (i * len(time_slots) + j) % 20}'
                            })
                sample_data = sample_data_with_breaks
            else:
                # Fallback to default sample data if no database content
                sample_data = [
                    {'Course': 'IOT', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': '08:30-09:30', 'Teacher': 'Dr. John Smith', 'Room_Number': 'Room 205'},
                    {'Course': 'Deep Learning', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': '09:30-10:30', 'Teacher': 'Prof. Jane Doe', 'Room_Number': 'Room 205'},
                    {'Course': 'Break', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                    {'Course': 'Cryptography', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Dr. Mike Johnson', 'Room_Number': 'Room 205'},
                    {'Course': 'Parallel Computing', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Prof. Sarah Wilson', 'Room_Number': 'Room 205'},
                    {'Course': 'IOT Lab', 'Section': 'A', 'Day': 'Tuesday', 'Time_Slot': '08:30-10:30', 'Teacher': 'Dr. John Smith', 'Room_Number': 'Lab 101'},
                    {'Course': 'Break', 'Section': 'A', 'Day': 'Tuesday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                    {'Course': 'Deep Learning', 'Section': 'A', 'Day': 'Tuesday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Prof. Jane Doe', 'Room_Number': 'Room 205'},
                    {'Course': 'Civil', 'Section': 'A', 'Day': 'Tuesday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Dr. Robert Brown', 'Room_Number': 'Room 205'},
                    {'Course': 'IOT', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': '08:30-09:30', 'Teacher': 'Dr. John Smith', 'Room_Number': 'Room 205'},
                    {'Course': 'Cryptography', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': '09:30-10:30', 'Teacher': 'Dr. Mike Johnson', 'Room_Number': 'Room 205'},
                    {'Course': 'Break', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                    {'Course': 'Civil', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Dr. Robert Brown', 'Room_Number': 'Room 205'},
                    {'Course': 'Civil', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Dr. Robert Brown', 'Room_Number': 'Room 205'},
                    {'Course': 'Deep Learning', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': '08:30-09:30', 'Teacher': 'Prof. Jane Doe', 'Room_Number': 'Room 205'},
                    {'Course': 'Cryptography', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': '09:30-10:30', 'Teacher': 'Dr. Mike Johnson', 'Room_Number': 'Room 205'},
                    {'Course': 'Break', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                    {'Course': 'IOT', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Dr. John Smith', 'Room_Number': 'Room 205'},
                    {'Course': 'Parallel Computing', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Prof. Sarah Wilson', 'Room_Number': 'Room 205'},
                    {'Course': 'Parallel Computing LAB', 'Section': 'A', 'Day': 'Friday', 'Time_Slot': '08:30-10:30', 'Teacher': 'Prof. Sarah Wilson', 'Room_Number': 'Lab 101'},
                    {'Course': 'Break', 'Section': 'A', 'Day': 'Friday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                    {'Course': 'Cryptography', 'Section': 'A', 'Day': 'Friday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Dr. Mike Johnson', 'Room_Number': 'Room 205'},
                    {'Course': 'Parallel Computing', 'Section': 'A', 'Day': 'Friday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Prof. Sarah Wilson', 'Room_Number': 'Room 205'}
                ]
            
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'Could not load database data: {e}'))
            # Fallback to default sample data
            sample_data = [
                {'Course': 'IOT', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': '08:30-09:30', 'Teacher': 'Dr. John Smith', 'Room_Number': 'Room 205'},
                {'Course': 'Deep Learning', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': '09:30-10:30', 'Teacher': 'Prof. Jane Doe', 'Room_Number': 'Room 205'},
                {'Course': 'Break', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                {'Course': 'Cryptography', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Dr. Mike Johnson', 'Room_Number': 'Room 205'},
                {'Course': 'Parallel Computing', 'Section': 'A', 'Day': 'Monday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Prof. Sarah Wilson', 'Room_Number': 'Room 205'},
                {'Course': 'IOT Lab', 'Section': 'A', 'Day': 'Tuesday', 'Time_Slot': '08:30-10:30', 'Teacher': 'Dr. John Smith', 'Room_Number': 'Lab 101'},
                {'Course': 'Break', 'Section': 'A', 'Day': 'Tuesday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                {'Course': 'Deep Learning', 'Section': 'A', 'Day': 'Tuesday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Prof. Jane Doe', 'Room_Number': 'Room 205'},
                {'Course': 'Civil', 'Section': 'A', 'Day': 'Tuesday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Dr. Robert Brown', 'Room_Number': 'Room 205'},
                {'Course': 'IOT', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': '08:30-09:30', 'Teacher': 'Dr. John Smith', 'Room_Number': 'Room 205'},
                {'Course': 'Cryptography', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': '09:30-10:30', 'Teacher': 'Dr. Mike Johnson', 'Room_Number': 'Room 205'},
                {'Course': 'Break', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                {'Course': 'Civil', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Dr. Robert Brown', 'Room_Number': 'Room 205'},
                {'Course': 'Civil', 'Section': 'A', 'Day': 'Wednesday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Dr. Robert Brown', 'Room_Number': 'Room 205'},
                {'Course': 'Deep Learning', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': '08:30-09:30', 'Teacher': 'Prof. Jane Doe', 'Room_Number': 'Room 205'},
                {'Course': 'Cryptography', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': '09:30-10:30', 'Teacher': 'Dr. Mike Johnson', 'Room_Number': 'Room 205'},
                {'Course': 'Break', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                {'Course': 'IOT', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Dr. John Smith', 'Room_Number': 'Room 205'},
                {'Course': 'Parallel Computing', 'Section': 'A', 'Day': 'Thursday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Prof. Sarah Wilson', 'Room_Number': 'Room 205'},
                {'Course': 'Parallel Computing LAB', 'Section': 'A', 'Day': 'Friday', 'Time_Slot': '08:30-10:30', 'Teacher': 'Prof. Sarah Wilson', 'Room_Number': 'Lab 101'},
                {'Course': 'Break', 'Section': 'A', 'Day': 'Friday', 'Time_Slot': 'Break', 'Teacher': '', 'Room_Number': ''},
                {'Course': 'Cryptography', 'Section': 'A', 'Day': 'Friday', 'Time_Slot': '10:45-11:45', 'Teacher': 'Dr. Mike Johnson', 'Room_Number': 'Room 205'},
                {'Course': 'Parallel Computing', 'Section': 'A', 'Day': 'Friday', 'Time_Slot': '11:15-12:45', 'Teacher': 'Prof. Sarah Wilson', 'Room_Number': 'Room 205'}
            ]
        
        # Create DataFrame
        df = pd.DataFrame(sample_data)
        
        # Create Excel writer
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            # Write the main data
            df.to_excel(writer, sheet_name='Timetable', index=False)
            
            # Get the workbook and worksheet
            workbook = writer.book
            worksheet = writer.sheets['Timetable']
            
            # Add instructions sheet
            instructions_data = [
                ['Timetable Upload Instructions'],
                [''],
                ['Required Columns:'],
                ['Course', 'Course name (must exist in department)'],
                ['Section', 'Section name (must match selected section)'],
                ['Day', 'Day of week (Monday, Tuesday, Wednesday, Thursday, Friday, Saturday)'],
                ['Time_Slot', 'Time slot format: "09:00-10:00" or "9:00 AM-10:00 AM" or "Break"'],
                ['Teacher', 'Teacher name (must exist in department)'],
                ['Room_Number', 'Room number for the class'],
                [''],
                ['Important Notes:'],
                ['1. All column names must match exactly (case-sensitive)'],
                ['2. Course names must exist in your department'],
                ['3. Teacher names must exist in your department'],
                ['4. Section name must match the section you are uploading for'],
                ['5. Time slots can be in 12-hour or 24-hour format'],
                ['6. Days can be full names (Monday) or abbreviations (Mon)'],
                ['7. Uploading a new timetable will replace the existing one'],
                ['8. Break periods will be automatically ignored during processing'],
                ['9. Empty room numbers are allowed for break periods'],
                [''],
                ['Example Time Formats:'],
                ['09:00-10:00', '24-hour format'],
                ['9:00 AM-10:00 AM', '12-hour format'],
                ['14:00-15:00', '24-hour format'],
                ['2:00 PM-3:00 PM', '12-hour format'],
                ['Break', 'Break period (will be ignored)'],
                [''],
                ['Example Day Formats:'],
                ['Monday, Tuesday, Wednesday, Thursday, Friday, Saturday'],
                ['Mon, Tue, Wed, Thu, Fri, Sat'],
            ]
            
            instructions_df = pd.DataFrame(instructions_data)
            instructions_df.to_excel(writer, sheet_name='Instructions', index=False, header=False)
            
            # Format the main sheet
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully created timetable template: {output_file}')
        )
        self.stdout.write(
            self.style.WARNING('Please customize the template with your actual course and teacher data before uploading.')
        ) 