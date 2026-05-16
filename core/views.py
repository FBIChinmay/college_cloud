from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db.models import Avg, Q, Count, Sum
from django.utils import timezone
from django.contrib.auth import login, logout, authenticate
from django.core.exceptions import ValidationError
from datetime import datetime, time
from typing import Optional, Union, Any, Dict, TYPE_CHECKING
from io import BytesIO

from django.db import transaction
from .models import (
    User, Student, Teacher, Course, Department,
    Assignment, AssignmentSubmission, Announcement, Fee, AdmissionApplication,
    ClassSchedule, Section, TimeSlot, TimetableEntry, TimetableUpload, AttendanceRecord,
    EnhancedMarks, StudentAssignment
)
from django.urls import reverse
from django.core.mail import send_mail
from django.conf import settings
from django.http import HttpResponse, JsonResponse, FileResponse, HttpRequest
from django.utils.crypto import get_random_string
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.forms import SetPasswordForm
from django import forms
from django.db import models
import pandas as pd
from django.core.files.storage import default_storage
import os
import re
from django.core.validators import validate_email
import json
from decimal import Decimal
from openpyxl import Workbook
from openpyxl.styles import Font

# Type checking imports
if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse
    from django.contrib.auth.models import AnonymousUser

def is_student(user):
    return user.user_type == 'student'

def is_teacher(user):
    return user.user_type == 'teacher'

def is_hod(user):
    return user.user_type == 'hod'

def is_principal(user):
    return user.user_type == 'principal'

def home(request):
    if request.user.is_authenticated:
        print(f"Home page accessed by authenticated user: {request.user.username}")
        return redirect('dashboard')
    print("Home page accessed by unauthenticated user")
    
    # Get active homepage features for carousel
    from .models import HomepageFeature, HomePageContent, Statistic
    features = HomepageFeature.objects.filter(is_active=True).order_by('display_order', '-created_at')[:5]
    
    # Get homepage content
    try:
        homepage_content = HomePageContent.objects.get(is_active=True)
    except HomePageContent.DoesNotExist:
        homepage_content = None
    
    # Get statistics
    statistics = Statistic.objects.filter(is_active=True).order_by('order')
    
    # Debug print to check features
    print(f"Found {features.count()} active homepage features")
    for feature in features:
        print(f"Feature: {feature.title}, Has image: {bool(feature.image)}, Image URL: {feature.image.url if feature.image else 'None'}")
    
    return render(request, 'core/home.html', {
        'features': features,
        'homepage_content': homepage_content,
        'statistics': statistics
    })

def gallery(request):
    """Display gallery images"""
    from .models import GalleryImage
    images = GalleryImage.objects.filter(is_active=True).order_by('-uploaded_at')
    return render(request, 'core/gallery.html', {'images': images})

def about(request):
    """Display about page"""
    from .models import AboutPage
    try:
        about_content = AboutPage.objects.get(is_active=True)
    except AboutPage.DoesNotExist:
        about_content = None
    return render(request, 'core/about.html', {'about': about_content})

def contact(request):
    """Display contact page"""
    from .models import ContactPage
    try:
        contact_info = ContactPage.objects.get(is_active=True)
    except ContactPage.DoesNotExist:
        contact_info = None
    return render(request, 'core/contact.html', {'contact': contact_info})

def interview(request):
    """Display interview page"""
    from .models import InterviewPage
    try:
        interview_content = InterviewPage.objects.get(is_active=True)
    except InterviewPage.DoesNotExist:
        interview_content = None
    return render(request, 'core/interview.html', {'interview': interview_content})

@login_required
def create_announcement(request):
    """Create a new announcement"""
    from .models import Announcement, Department, Section
    
    # Check if user has permission to create announcements
    if request.user.user_type not in ['admin', 'principal', 'hod', 'teacher']:
        messages.error(request, 'You do not have permission to create announcements.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        target_role = request.POST.get('target_role')
        target_scope = request.POST.get('target_scope')
        target_ids = request.POST.get('target_ids', '')
        
        # Determine the creator's role
        if request.user.user_type == 'admin':
            created_by_role = 'admin'
        elif request.user.user_type == 'principal':
            created_by_role = 'principal'
        elif request.user.user_type == 'hod':
            created_by_role = 'hod'
        elif request.user.user_type == 'teacher':
            created_by_role = 'teacher'
        else:
            created_by_role = request.user.user_type
        
        # Create the announcement
        announcement = Announcement(
            title=title,
            description=description,
            created_by=request.user,
            created_by_role=created_by_role,
            target_role=target_role,
            target_scope=target_scope,
            target_ids=target_ids if target_ids else None
        )
        announcement.save()
        
        messages.success(request, 'Announcement created successfully.')
        return redirect('view_announcements')
    
    # Get context data for the form
    departments = Department.objects.all()
    sections = Section.objects.all()
    
    context = {
        'departments': departments,
        'sections': sections,
        'user_type': request.user.user_type
    }
    
    return render(request, 'core/create_announcement.html', context)

def login_view(request):
    if request.user.is_authenticated:
        print(f"User {request.user.username} is already authenticated, redirecting to dashboard")
        return redirect('dashboard')
    if request.method == 'POST':
        username_or_email = request.POST.get('username')
        password = request.POST.get('password')
        print(f"Login attempt for: {username_or_email}")
        
        # Try to authenticate with username first
        user = authenticate(request, username=username_or_email, password=password)
        
        # If username authentication fails, try with email
        if user is None:
            try:
                # Check if the input is an email
                if '@' in username_or_email:
                    # Find user by email
                    user_obj = User.objects.filter(email=username_or_email).first()
                    if user_obj:
                        # Try to authenticate with the found username
                        user = authenticate(request, username=user_obj.username, password=password)
                        print(f"Email login attempt for user: {user_obj.username}")
                    else:
                        print(f"No user found with email: {username_or_email}")
                else:
                    print(f"No user found with username: {username_or_email}")
            except Exception as e:
                print(f"Error during email authentication: {str(e)}")
        
        if user is not None:
            login(request, user)
            print(f"DEBUG: User {user.username} logged in successfully via {'email' if '@' in username_or_email else 'username'}")
            messages.success(request, f'Welcome {user.username}!')
            return redirect('dashboard')
        else:
            print(f"DEBUG: Login failed for {username_or_email} - invalid credentials")
            messages.error(request, 'Invalid username/email or password.')
    return render(request, 'core/login.html')

def register_view(request):
    if not request.user.is_authenticated:
        messages.error(request, 'You must be logged in to register new users.')
        return redirect('login')
    if request.user.user_type not in ['principal', 'admin']:
        messages.error(request, 'You do not have permission to register new users.')
        return redirect('dashboard')
    if request.method == 'POST':
        try:
            username = request.POST.get('username')
            password = request.POST.get('password')
            email = request.POST.get('email')
            user_type = request.POST.get('user_type')
            if not all([username, password, email, user_type]):
                raise ValidationError('All fields are required.')
            if User.objects.filter(username=username).exists():
                raise ValidationError('Username already exists.')
            user = User.objects.create_user(username=username, password=password, email=email, user_type=user_type)
            messages.success(request, f'User {username} registered successfully.')
            return redirect('dashboard')
        except ValidationError as e:
            messages.error(request, str(e))
        except Exception as e:
            messages.error(request, f'Error: {str(e)}')
    return render(request, 'core/register.html')

def logout_view(request):
    logout(request)
    messages.success(request, 'You have been successfully logged out.')
    return redirect('home')

@login_required
def dashboard(request):
    user = request.user
    print(f"Dashboard accessed by user: {user.username}, type: {user.user_type}")
    if user.user_type == 'student':
        return redirect('student_dashboard')
    elif user.user_type == 'teacher':
        return redirect('teacher_dashboard')
    elif user.user_type == 'hod':
        return redirect('hod_dashboard')
    elif user.user_type == 'principal':
        return redirect('principal_dashboard')
    else:
        messages.error(request, 'Unknown user type.')
        return redirect('home')

@login_required
def student_dashboard(request):
    if request.user.user_type != 'student':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    try:
        student: Student = Student.objects.get(user=request.user)
        
        # Get comprehensive attendance statistics
        from .models import AttendanceRecord
        from django.utils import timezone
        from datetime import timedelta
        
        # Get all attendance records for the student
        all_attendance = AttendanceRecord.objects.filter(
            student=student
        ).select_related(
            'timetable_entry__course',
            'timetable_entry__section',
            'timetable_entry__time_slot'
        ).order_by('-date')
        
        # Calculate overall attendance statistics
        total_classes = all_attendance.count()
        present_count = all_attendance.filter(status='present').count()
        absent_count = all_attendance.filter(status='absent').count()
        late_count = all_attendance.filter(status='late').count()
        excused_count = all_attendance.filter(status='excused').count()
        
        # Calculate attendance percentage
        overall_attendance_percentage = (present_count / total_classes * 100) if total_classes > 0 else 0
        
        # Get course-wise attendance
        course_attendance = {}
        course_details = {}
        
        for record in all_attendance:
            course = record.timetable_entry.course
            if course not in course_attendance:
                course_attendance[course] = {
                    'total': 0,
                    'present': 0,
                    'absent': 0,
                    'late': 0,
                    'excused': 0,
                    'percentage': 0
                }
                course_details[course] = {
                    'name': course.name,
                    'code': course.code,
                    'credits': course.credits,
                    'semester': course.semester
                }
            
            course_attendance[course]['total'] += 1
            
            if record.status == 'present':
                course_attendance[course]['present'] += 1
            elif record.status == 'absent':
                course_attendance[course]['absent'] += 1
            elif record.status == 'late':
                course_attendance[course]['late'] += 1
            elif record.status == 'excused':
                course_attendance[course]['excused'] += 1
        
        # Calculate percentages for each course
        for course, stats in course_attendance.items():
            if stats['total'] > 0:
                stats['percentage'] = round((stats['present'] / stats['total']) * 100, 1)
        
        # Get recent attendance (last 30 days)
        thirty_days_ago = timezone.now().date() - timedelta(days=30)
        recent_attendance = all_attendance.filter(date__gte=thirty_days_ago)
        
        recent_total = recent_attendance.count()
        recent_present = recent_attendance.filter(status='present').count()
        recent_percentage = (recent_present / recent_total * 100) if recent_total > 0 else 0
        
        # Get monthly attendance trend (last 6 months)
        monthly_attendance = {}
        for i in range(6):
            month_date = timezone.now().date() - timedelta(days=30*i)
            month_key = month_date.strftime('%B %Y')
            
            month_records = all_attendance.filter(
                date__year=month_date.year,
                date__month=month_date.month
            )
            
            month_total = month_records.count()
            month_present = month_records.filter(status='present').count()
            month_percentage = (month_present / month_total * 100) if month_total > 0 else 0
            
            monthly_attendance[month_key] = {
                'total': month_total,
                'present': month_present,
                'percentage': round(month_percentage, 1)
            }
        
        # Get attendance by day of week
        day_attendance = {}
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
        for day in days:
            day_records = all_attendance.filter(timetable_entry__time_slot__day=day.lower())
            day_total = day_records.count()
            day_present = day_records.filter(status='present').count()
            day_percentage = (day_present / day_total * 100) if day_total > 0 else 0
            
            day_attendance[day] = {
                'total': day_total,
                'present': day_present,
                'percentage': round(day_percentage, 1)
            }
        
        # Calculate attendance ratio (present vs absent)
        attendance_ratio = {
            'present_ratio': round((present_count / total_classes) * 100, 1) if total_classes > 0 else 0,
            'absent_ratio': round((absent_count / total_classes) * 100, 1) if total_classes > 0 else 0,
            'late_ratio': round((late_count / total_classes) * 100, 1) if total_classes > 0 else 0,
            'excused_ratio': round((excused_count / total_classes) * 100, 1) if total_classes > 0 else 0
        }
        
        context = {
            'student': student,
            'total_classes': total_classes,
            'present_count': present_count,
            'absent_count': absent_count,
            'late_count': late_count,
            'excused_count': excused_count,
            'overall_attendance_percentage': round(overall_attendance_percentage, 1),
            'course_attendance': course_attendance,
            'course_details': course_details,
            'recent_attendance': {
                'total': recent_total,
                'present': recent_present,
                'percentage': round(recent_percentage, 1)
            },
            'monthly_attendance': monthly_attendance,
            'day_attendance': day_attendance,
            'attendance_ratio': attendance_ratio
        }
        
        return render(request, 'core/student/dashboard.html', context)
    except Student.DoesNotExist:
        messages.error(request, 'Student profile not found.')
        return redirect('dashboard')

@login_required
def teacher_dashboard(request):
    if request.user.user_type != 'teacher':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    try:
        teacher = Teacher.objects.get(user=request.user)
        
        # Get teacher's courses
        courses = Course.objects.filter(teacher=teacher)
        
        # Get attendance statistics
        from .models import AttendanceRecord
        from django.utils import timezone
        from datetime import timedelta
        
        # Get attendance records for the last 30 days
        thirty_days_ago = timezone.now().date() - timedelta(days=30)
        recent_attendance = AttendanceRecord.objects.filter(
            timetable_entry__teacher=teacher,
            date__gte=thirty_days_ago
        )
        
        # Calculate attendance statistics
        total_classes = recent_attendance.count()
        present_count = recent_attendance.filter(status='present').count()
        absent_count = recent_attendance.filter(status='absent').count()
        late_count = recent_attendance.filter(status='late').count()
        excused_count = recent_attendance.filter(status='excused').count()
        
        # Calculate attendance percentage
        attendance_percentage = (present_count / total_classes * 100) if total_classes > 0 else 0
        
        # Get course-wise attendance
        course_attendance = {}
        for course in courses:
            course_records = recent_attendance.filter(timetable_entry__course=course)
            if course_records.exists():
                course_total = course_records.count()
                course_present = course_records.filter(status='present').count()
                course_percentage = (course_present / course_total * 100) if course_total > 0 else 0
                course_attendance[course.name] = {
                    'total': course_total,
                    'present': course_present,
                    'percentage': round(course_percentage, 1)
                }
        
        # Get upcoming assignments
        upcoming_assignments = []
        # You can add assignment logic here if needed
        
        # Get announcements (placeholder)
        announcements = []
        
        context = {
            'teacher': teacher,
            'courses': courses,
            'total_classes': total_classes,
            'present_count': present_count,
            'absent_count': absent_count,
            'late_count': late_count,
            'excused_count': excused_count,
            'attendance_percentage': round(attendance_percentage, 1),
            'course_attendance': course_attendance,
            'upcoming_assignments': upcoming_assignments,
            'announcements': announcements,
        }
        
        return render(request, 'core/teacher/dashboard.html', context)
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')

@login_required
def hod_dashboard(request):
    if request.user.user_type != 'hod':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    try:
        department = Department.objects.get(hod_user=request.user)
        
        # Get statistics for dashboard
        students_count = Student.objects.filter(department=department).count()
        teachers_count = Teacher.objects.filter(department=department).count()
        courses_count = Course.objects.filter(department=department).count()
        # Get recent announcements for this department
        announcements = Announcement.objects.filter(
            models.Q(target_role__in=['hod', 'all']) |
            (models.Q(target_role='teacher') & models.Q(created_by_role='admin')) |
            (models.Q(target_role='student') & models.Q(created_by_role='admin'))
        ).order_by('-created_at')[:5]
        
        # Calculate course distribution
        courses = Course.objects.filter(department=department)
        course_student_count = {}
        total_students = students_count
        
        for course in courses:
            student_count = course.students.count()
            percentage = (student_count / total_students * 100) if total_students > 0 else 0
            course_student_count[course] = {
                'count': student_count,
                'percentage': percentage
            }
        
        # Get student marks statistics
        from .models import EnhancedMarks
        students_with_marks = Student.objects.filter(department=department)
        student_marks_data = []
        
        # Get overall marks statistics
        total_marks_records = EnhancedMarks.objects.filter(student__department=department).count()
        avg_assignment_marks = 0
        if total_marks_records > 0:
            avg_assignment_marks = EnhancedMarks.objects.filter(
                student__department=department
            ).aggregate(avg=Avg('assignment'))['avg'] or 0
        
        # Get top performing students
        top_students = []
        student_avg_marks = {}
        
        for student in students_with_marks:
            student_avg = EnhancedMarks.objects.filter(student=student).aggregate(
                avg=Avg('assignment')
            )['avg']
            if student_avg is not None:
                student_avg_marks[student] = student_avg
        
        # Sort students by average marks and get top 5
        sorted_students = sorted(student_avg_marks.items(), key=lambda x: x[1], reverse=True)[:5]
        top_students = [{'student': student, 'avg_marks': avg} for student, avg in sorted_students]
        
        context = {
            'department': department,
            'students_count': students_count,
            'teachers_count': teachers_count,
            'courses_count': courses_count,
            'announcements': announcements,
            'course_student_count': course_student_count,
            'total_marks_records': total_marks_records,
            'avg_assignment_marks': round(avg_assignment_marks, 2),
            'top_students': top_students,
        }
        
        return render(request, 'core/hod/dashboard.html', context)
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')



@login_required
def principal_dashboard(request):
    if request.user.user_type != 'principal':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    total_students = Student.objects.count()
    total_teachers = Teacher.objects.count()
    total_departments = Department.objects.count()
    pending_applications = AdmissionApplication.objects.filter(status='pending').count()
    recent_applications = AdmissionApplication.objects.all().order_by('-created_at')[:10]
    department_stats = []
    for department in Department.objects.all():
        department_stats.append({
            'name': department.name,
            'students': Student.objects.filter(department=department).count(),
            'teachers': Teacher.objects.filter(department=department).count(),
        })
    context = {
        'total_students': total_students,
        'total_teachers': total_teachers,
        'total_departments': total_departments,
        'pending_applications': pending_applications,
        'recent_applications': recent_applications,
        'department_stats': department_stats,
    }
    return render(request, 'core/principal/dashboard.html', context)

@login_required
@user_passes_test(is_teacher)
def update_attendance(request, course_id):
    try:
        course = get_object_or_404(Course, id=course_id, teacher__user=request.user)
        if request.method == 'POST':
            for student_id, status in request.POST.items():
                if student_id.startswith('student_'):
                    sid = int(student_id.replace('student_', ''))
                    student = Student.objects.get(id=sid)
                    AttendanceRecord.objects.create(
                        student=student,
                        timetable_entry=course,  # This might need to be adjusted based on your data model
                        status=status,
                        marked_by=request.user,
                        date=timezone.now()
                    )
            messages.success(request, 'Attendance updated successfully.')
    except Exception as e:
        messages.error(request, f'Error updating attendance: {str(e)}')
    return redirect('manage_attendance')

@login_required
@user_passes_test(is_teacher)
def update_marks(request, course_id):
    try:
        course = get_object_or_404(Course, id=course_id, teacher__user=request.user)
        if request.method == 'POST':
            for student_id, marks in request.POST.items():
                if student_id.startswith('student_'):
                    sid = int(student_id.replace('student_', ''))
                    student = Student.objects.get(id=sid)
                    EnhancedMarks.objects.update_or_create(
                        student=student,
                        course=course,
                        defaults={'assignment': marks}  # This might need adjustment based on your data model
                    )
            messages.success(request, 'Marks updated successfully.')
    except ValidationError as e:
        messages.error(request, str(e))
    except Exception as e:
        messages.error(request, f'Error updating marks: {str(e)}')
    return redirect('manage_marks')

@login_required
@user_passes_test(is_teacher)
def manage_marks(request):
    if request.user.user_type != 'teacher':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    try:
        teacher = Teacher.objects.get(user=request.user)
        courses = Course.objects.filter(teacher=teacher)
        return render(request, 'core/teacher/marks.html', {'courses': courses})
    except Exception as e:
        messages.error(request, f'Error: {str(e)}')
        return redirect('dashboard')

@login_required
@user_passes_test(is_student)
def academic_performance(request):
    student = Student.objects.get(user=request.user)
    marks = EnhancedMarks.objects.filter(student=student).select_related('course')
    course_attendance = {}
    for course in student.courses.all():
        total = AttendanceRecord.objects.filter(student=student, timetable_entry__course=course).count()
        present = AttendanceRecord.objects.filter(student=student, timetable_entry__course=course, status='present').count()
        course_attendance[course.name] = (present / total * 100) if total else 0
    course_marks = {}
    for course in student.courses.all():
        avg_marks = EnhancedMarks.objects.filter(student=student, course=course).aggregate(avg=Avg('assignment'))['avg']
        course_marks[course.name] = avg_marks or 0
    return render(request, 'core/academic_performance.html', {
        'student': student,
        'marks': marks,
        'course_attendance': course_attendance,
        'course_marks': course_marks
    })

@login_required
@user_passes_test(is_student)
def submit_assignment(request, assignment_id):
    if request.user.user_type != 'student':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    assignment = get_object_or_404(Assignment, id=assignment_id)
    if request.method == 'POST':
        file = request.FILES.get('file')
        if file:
            # Check if submission already exists
            submission, created = AssignmentSubmission.objects.get_or_create(
                assignment=assignment,
                student=request.user.student,
                defaults={
                    'submission_file': file,
                    'submitted_at': timezone.now()
                }
            )
            
            # If submission already existed, update it
            if not created:
                submission.submission_file = file
                submission.submitted_at = timezone.now()
                submission.save()
                messages.success(request, 'Assignment resubmitted successfully.')
            else:
                messages.success(request, 'Assignment submitted successfully.')
            return redirect('student_assignments')
        else:
            messages.error(request, 'Please upload a file.')
    return render(request, 'core/student/submit_assignment.html', {
        'assignment': assignment,
    })

@login_required
@user_passes_test(is_student)
def view_fees(request):
    student = Student.objects.get(user=request.user)
    fees = Fee.objects.filter(student=student).order_by('-semester')
    total_fees = fees.aggregate(total=models.Sum('amount'))['total'] or 0
    paid_fees = fees.filter(is_paid=True).aggregate(total=models.Sum('amount'))['total'] or 0
    pending_fees = total_fees - paid_fees
    return render(request, 'core/fees.html', {
        'student': student,
        'fees': fees,
        'total_fees': total_fees,
        'paid_fees': paid_fees,
        'pending_fees': pending_fees
    })

def apply_admission(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    print(f"DEBUG: apply_admission called - Method: {request.method}")
    
    if request.method == 'POST':
        print(f"DEBUG: POST data received: {dict(request.POST)}")
        try:
            # Get all form fields
            first_name = request.POST.get('first_name')
            last_name = request.POST.get('last_name')
            email = request.POST.get('email')
            phone_number = request.POST.get('phone_number')
            date_of_birth = request.POST.get('date_of_birth')
            gender = request.POST.get('gender')
            department_id = request.POST.get('department')
            semester = request.POST.get('semester')
            
            # Validate required fields
            if not all([first_name, last_name, email, phone_number, date_of_birth, gender, department_id, semester]):
                raise ValidationError('All fields are required.')
            
            # Validate email format
            if '@' not in email:
                raise ValidationError('Please enter a valid email address.')
            
            # Validate semester range
            semester_int = int(semester)
            if semester_int < 1 or semester_int > 8:
                raise ValidationError('Semester must be between 1 and 8.')
            
            # Check if email already exists
            if AdmissionApplication.objects.filter(email=email).exists():
                raise ValidationError('An application with this email already exists.')
            
            # Get department
            try:
                department = Department.objects.get(id=department_id)
            except Department.DoesNotExist:
                raise ValidationError('Invalid department selected.')
            
            # Create the application
            application = AdmissionApplication.objects.create(
                first_name=first_name,
                last_name=last_name,
                email=email,
                phone_number=phone_number,
                date_of_birth=date_of_birth,
                gender=gender,
                department=department,
                semester=semester_int,
                status='pending'
            )
            
            # Generate USN for the application
            application.generate_usn()
            application.save()
            
            print(f"DEBUG: Application created successfully with USN: {application.usn}")
            messages.success(request, f'Application submitted successfully! Your application number is: {application.usn}')
            return redirect('home')
            
        except ValidationError as e:
            messages.error(request, str(e))
        except ValueError as e:
            messages.error(request, f'Invalid data format: {str(e)}')
        except Exception as e:
            print(f"DEBUG: Error in apply_admission: {str(e)}")
            messages.error(request, f'An error occurred while submitting your application. Please try again.')
    
    # Get all departments for the form
    departments = Department.objects.all()
    return render(request, 'core/apply_admission.html', {'departments': departments})

@login_required
@user_passes_test(lambda u: u.user_type == 'principal')
def manage_admissions(request):
    # Redirect directly to Django admin for admission applications
    return redirect('admin:core_admissionapplication_changelist')

@login_required
@user_passes_test(lambda u: u.user_type == 'principal')
def approve_admission(request, application_id):
    application = get_object_or_404(AdmissionApplication, id=application_id)
    if request.method == 'POST':
        application.status = 'approved'
        application.save()
        messages.success(request, 'Application approved.')
    return redirect('manage_admissions')

@login_required
@user_passes_test(lambda u: u.user_type == 'principal')
def reject_admission(request, application_id):
    application = get_object_or_404(AdmissionApplication, id=application_id)
    if request.method == 'POST':
        application.status = 'rejected'
        application.save()
        messages.success(request, 'Application rejected.')
    return redirect('manage_admissions')

@login_required
def view_announcements(request):
    """View announcements based on user role and targeting"""
    from .models import Announcement
    
    # Get announcements that are visible to the current user
    user = request.user
    user_type = user.user_type
    
    # Build query for announcements visible to this user
    if user_type == 'student':
        # Students see announcements targeted to students or all
        announcements = Announcement.objects.filter(
            models.Q(target_role='student') | models.Q(target_role='all')
        )
    elif user_type == 'teacher':
        # Teachers see announcements targeted to teachers or all
        announcements = Announcement.objects.filter(
            models.Q(target_role='teacher') | models.Q(target_role='all') |
            (models.Q(target_role='hod') & models.Q(created_by_role='admin'))
        )
    elif user_type == 'hod':
        # HODs see announcements targeted to HODs or all
        announcements = Announcement.objects.filter(
            models.Q(target_role='hod') | models.Q(target_role='all') |
            (models.Q(target_role__in=['teacher', 'student']) & models.Q(created_by_role='admin'))
        )
    elif user_type in ['principal', 'admin']:
        # Principals/Admins see all announcements
        announcements = Announcement.objects.all()
    else:
        announcements = Announcement.objects.none()
    
    # Further filter by target scope
    filtered_announcements = []
    for announcement in announcements:
        # Check if user is in the target
        if announcement.target_scope == 'all':
            filtered_announcements.append(announcement)
        elif announcement.target_scope == 'specific':
            if announcement.target_ids:
                target_ids = [int(id.strip()) for id in announcement.target_ids.split(',') if id.strip().isdigit()]
                if user.id in target_ids:
                    filtered_announcements.append(announcement)
        elif announcement.target_scope == 'section':
            if user_type == 'student' and hasattr(user, 'student'):
                if announcement.target_ids:
                    target_section_ids = [int(id.strip()) for id in announcement.target_ids.split(',') if id.strip().isdigit()]
                    if user.student.section and user.student.section.id in target_section_ids:
                        filtered_announcements.append(announcement)
            elif user_type == 'teacher' and hasattr(user, 'teacher'):
                # For teachers, check if they belong to the targeted department
                if announcement.target_ids:
                    target_section_ids = [int(id.strip()) for id in announcement.target_ids.split(',') if id.strip().isdigit()]
                    from .models import Section
                    sections = Section.objects.filter(id__in=target_section_ids, department=user.teacher.department)
                    if sections.exists():
                        filtered_announcements.append(announcement)
    
    # If no specific filtering was needed, use all announcements
    if not filtered_announcements and announcements.exists():
        filtered_announcements = list(announcements)
    
    return render(request, 'core/announcements.html', {
        'announcements': filtered_announcements
    })

@login_required
@user_passes_test(is_student)
def student_assignments(request):
    if request.user.user_type != 'student':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    
    # Get the student object
    student = get_object_or_404(Student, user=request.user)
    
    # Get assignments assigned to this student through StudentAssignment model
    student_assignments = StudentAssignment.objects.filter(student=student).select_related(
        'assignment__course', 'assignment__section'
    )
    
    # Get assignment objects from student_assignments
    assignments_from_student_assignment = [sa.assignment for sa in student_assignments]
    
    # Get assignments directly assigned to the student's course
    course_assignments = Assignment.objects.filter(
        course__in=student.courses.all()
    ).select_related('course', 'section')
    
    # Combine both types of assignments
    all_assignments = list(assignments_from_student_assignment) + list(course_assignments)
    
    # Remove duplicates while preserving order
    seen = set()
    unique_assignments = []
    for assignment in all_assignments:
        if assignment.id not in seen:
            seen.add(assignment.id)
            unique_assignments.append(assignment)
    
    # Sort by created_at
    assignments = sorted(unique_assignments, key=lambda x: x.created_at, reverse=True)
    
    # Get submissions for this student
    submissions = AssignmentSubmission.objects.filter(student=student).select_related('assignment')
    
    context = {
        'assignments': assignments,
        'submissions': submissions,
    }
    return render(request, 'core/student/assignments.html', context)

@login_required
def student_attendance(request):
    if request.user.user_type != 'student':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    student = request.user.student
    attendance_records = AttendanceRecord.objects.filter(student=student).select_related('timetable_entry__course', 'marked_by')
    course_attendance = {}
    for course in student.courses.all():
        total = AttendanceRecord.objects.filter(student=student, timetable_entry__course=course).count()
        present = AttendanceRecord.objects.filter(student=student, timetable_entry__course=course, status='present').count()
        course_attendance[course.name] = (present / total * 100) if total else 0
    return render(request, 'core/student/attendance.html', {
        'student': student,
        'attendance_records': attendance_records,
        'course_attendance': course_attendance,
    })

@login_required
def student_marks(request):
    if request.user.user_type != 'student':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    
    student = request.user.student
    
    # Get enhanced marks records for the student
    enhanced_marks_records = EnhancedMarks.objects.filter(student=student).select_related('course', 'teacher__user')
    
    # Organize data by course with assessment components
    course_data = {}
    for record in enhanced_marks_records:
        course_name = record.course.name
        if course_name not in course_data:
            course_data[course_name] = {
                'course': record.course,
                'records': [record],
                'assessments': {
                    'internal_assessment_1': [],
                    'internal_assessment_2': [],
                    'internal_assessment_3': [],
                    'semester_end_exam': [],
                    'internal_practical': [],
                    'external_practical': [],
                    'assignment': [],
                    'quiz': [],
                }
            }
        else:
            course_data[course_name]['records'].append(record)
        
        # Add assessment data to the assessments dictionary for overview table
        if record.internal_assessment_1 is not None:
            course_data[course_name]['assessments']['internal_assessment_1'].append({
                'marks': record.internal_assessment_1,
                'max_marks': record.ia1_max_marks,
                'percentage': (float(record.internal_assessment_1) / float(record.ia1_max_marks) * 100) if record.ia1_max_marks > 0 else 0,
                'status': 'Pass' if (float(record.internal_assessment_1) / float(record.ia1_max_marks) * 100) >= 40 else 'Fail',
                'updated_at': record.updated_at
            })
        
        if record.internal_assessment_2 is not None:
            course_data[course_name]['assessments']['internal_assessment_2'].append({
                'marks': record.internal_assessment_2,
                'max_marks': record.ia2_max_marks,
                'percentage': (float(record.internal_assessment_2) / float(record.ia2_max_marks) * 100) if record.ia2_max_marks > 0 else 0,
                'status': 'Pass' if (float(record.internal_assessment_2) / float(record.ia2_max_marks) * 100) >= 40 else 'Fail',
                'updated_at': record.updated_at
            })
        
        if record.internal_assessment_3 is not None:
            course_data[course_name]['assessments']['internal_assessment_3'].append({
                'marks': record.internal_assessment_3,
                'max_marks': record.ia3_max_marks,
                'percentage': (float(record.internal_assessment_3) / float(record.ia3_max_marks) * 100) if record.ia3_max_marks > 0 else 0,
                'status': 'Pass' if (float(record.internal_assessment_3) / float(record.ia3_max_marks) * 100) >= 40 else 'Fail',
                'updated_at': record.updated_at
            })
        
        if record.semester_end_exam is not None:
            course_data[course_name]['assessments']['semester_end_exam'].append({
                'marks': record.semester_end_exam,
                'max_marks': record.semester_end_max_marks,
                'percentage': (float(record.semester_end_exam) / float(record.semester_end_max_marks) * 100) if record.semester_end_max_marks > 0 else 0,
                'status': 'Pass' if (float(record.semester_end_exam) / float(record.semester_end_max_marks) * 100) >= 40 else 'Fail',
                'updated_at': record.updated_at
            })
        
        if record.internal_practical is not None:
            course_data[course_name]['assessments']['internal_practical'].append({
                'marks': record.internal_practical,
                'max_marks': record.internal_practical_max_marks,
                'percentage': (float(record.internal_practical) / float(record.internal_practical_max_marks) * 100) if record.internal_practical_max_marks > 0 else 0,
                'status': 'Pass' if (float(record.internal_practical) / float(record.internal_practical_max_marks) * 100) >= 40 else 'Fail',
                'updated_at': record.updated_at
            })
        
        if record.external_practical is not None:
            course_data[course_name]['assessments']['external_practical'].append({
                'marks': record.external_practical,
                'max_marks': record.external_practical_max_marks,
                'percentage': (float(record.external_practical) / float(record.external_practical_max_marks) * 100) if record.external_practical_max_marks > 0 else 0,
                'status': 'Pass' if (float(record.external_practical) / float(record.external_practical_max_marks) * 100) >= 40 else 'Fail',
                'updated_at': record.updated_at
            })
        
        if record.assignment is not None:
            course_data[course_name]['assessments']['assignment'].append({
                'marks': record.assignment,
                'max_marks': record.assignment_max_marks,
                'percentage': (float(record.assignment) / float(record.assignment_max_marks) * 100) if record.assignment_max_marks > 0 else 0,
                'status': 'Pass' if (float(record.assignment) / float(record.assignment_max_marks) * 100) >= 40 else 'Fail',
                'updated_at': record.updated_at
            })
        
        if record.quiz is not None:
            course_data[course_name]['assessments']['quiz'].append({
                'marks': record.quiz,
                'max_marks': record.quiz_max_marks,
                'percentage': (float(record.quiz) / float(record.quiz_max_marks) * 100) if record.quiz_max_marks > 0 else 0,
                'status': 'Pass' if (float(record.quiz) / float(record.quiz_max_marks) * 100) >= 40 else 'Fail',
                'updated_at': record.updated_at
            })
    
    # Calculate average marks per course
    course_averages = {}
    for course_name, data in course_data.items():
        total_percentage = 0
        count = 0
        
        for assessment_type, assessments in data['assessments'].items():
            for assessment in assessments:
                total_percentage += assessment['percentage']
                count += 1
        
        if count > 0:
            course_averages[course_name] = total_percentage / count
        else:
            course_averages[course_name] = 0
    
    return render(request, 'core/student/marks.html', {
        'enhanced_marks_records': enhanced_marks_records,
        'course_data': course_data,
        'course_averages': course_averages,
    })

@login_required
def student_fees(request):
    if request.user.user_type != 'student':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    fees = Fee.objects.filter(student=request.user.student)
    return render(request, 'core/student/fees.html', {
        'fees': fees,
    })

@login_required
def manage_assignments(request):
    if request.user.user_type != 'teacher':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    teacher = Teacher.objects.get(user=request.user)
    assignments = Assignment.objects.filter(
        course__teacher=teacher
    ).order_by('-created_at')
    courses = Course.objects.filter(teacher=teacher)
    return render(request, 'core/teacher/assignments.html', {
        'assignments': assignments,
        'courses': courses
    })

@login_required
def manage_attendance(request):
    if request.user.user_type != 'teacher':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    
    teacher = Teacher.objects.get(user=request.user)
    
    # Get all timetable entries for this teacher
    timetable_entries = TimetableEntry.objects.filter(
        teacher=teacher,
        is_active=True
    ).select_related(
        'course', 'section', 'time_slot'
    ).prefetch_related(
        'section__students'
    )
    
    # Get all courses with enhanced data
    courses_data = []
    
    for entry in timetable_entries:
        course = entry.course
        section = entry.section
        
        # Check if this course is already processed
        existing_course = next((c for c in courses_data if c['course'].id == course.id and c['section'].id == section.id), None)
        if existing_course:
            continue
            
        # Get all students in this section
        students = section.students.all().select_related('user')
        
        # Get attendance records for this course and section
        attendance_records = AttendanceRecord.objects.filter(
            timetable_entry__course=course,
            timetable_entry__section=section,
            timetable_entry__teacher=teacher
        ).select_related('student__user', 'timetable_entry')
        
        # Calculate statistics for each student
        student_stats = []
        for student in students:
            student_records = attendance_records.filter(student=student)
            total_classes = student_records.count()
            present_count = student_records.filter(status='present').count()
            late_count = student_records.filter(status='late').count()
            excused_count = student_records.filter(status='excused').count()
            absent_count = student_records.filter(status='absent').count()
            
            # Calculate attendance percentage (Present + Late + Excused counts as attended)
            attended_count = present_count + late_count + excused_count
            attendance_percentage = (attended_count / total_classes * 100) if total_classes > 0 else 0
            
            student_stats.append({
                'student': student,
                'total_classes': total_classes,
                'present_count': present_count,
                'late_count': late_count,
                'excused_count': excused_count,
                'absent_count': absent_count,
                'attendance_percentage': round(attendance_percentage, 1)
            })
        
        # Calculate overall course statistics
        total_students = len(students)
        if total_students > 0:
            avg_attendance = sum(s['attendance_percentage'] for s in student_stats) / total_students
        else:
            avg_attendance = 0
            
        # Get recent attendance history for this course
        recent_attendance = attendance_records.order_by('-date')[:10]
        
        # Group recent attendance by date
        attendance_by_date = {}
        for record in recent_attendance:
            date_key = record.date
            if date_key not in attendance_by_date:
                attendance_by_date[date_key] = {
                    'date': date_key,
                    'total_students': total_students,
                    'present_count': 0,
                    'absent_count': 0,
                    'late_count': 0,
                    'excused_count': 0
                }
            
            if record.status == 'present':
                attendance_by_date[date_key]['present_count'] += 1
            elif record.status == 'absent':
                attendance_by_date[date_key]['absent_count'] += 1
            elif record.status == 'late':
                attendance_by_date[date_key]['late_count'] += 1
            elif record.status == 'excused':
                attendance_by_date[date_key]['excused_count'] += 1
        
        courses_data.append({
            'course': course,
            'section': section,
            'total_students': total_students,
            'avg_attendance': round(avg_attendance, 1),
            'student_stats': student_stats,
            'recent_attendance': list(attendance_by_date.values())[:5],  # Last 5 attendance sessions
            'timetable_entries': timetable_entries.filter(course=course, section=section)
        })
    
    # Get legacy courses (for backward compatibility)
    courses = Course.objects.filter(teacher=teacher)
    
    from django.utils import timezone
    today = timezone.now().date()
    
    return render(request, 'core/teacher/attendance.html', {
        'courses': courses,
        'courses_data': courses_data,
        'today': today
    })

@login_required
def profile(request):
    user = request.user
    if user.user_type == 'teacher':
        teacher = Teacher.objects.get(user=user)
        return render(request, 'core/teacher/profile.html', {'teacher': teacher})
    elif user.user_type == 'student':
        student = Student.objects.get(user=user)
        
        # Get attendance data for student profile
        from .models import AttendanceRecord
        
        # Get all attendance records for the student
        all_attendance = AttendanceRecord.objects.filter(
            student=student
        ).select_related(
            'timetable_entry__course',
            'timetable_entry__section',
            'timetable_entry__time_slot'
        ).order_by('-date')
        
        # Calculate attendance statistics
        total_classes = all_attendance.count()
        present_count = all_attendance.filter(status='present').count()
        absent_count = all_attendance.filter(status='absent').count()
        late_count = all_attendance.filter(status='late').count()
        excused_count = all_attendance.filter(status='excused').count()
        
        # Calculate overall attendance percentage
        overall_attendance_percentage = (present_count / total_classes * 100) if total_classes > 0 else 0
        
        # Calculate attendance ratio
        attendance_ratio = {
            'present_ratio': round((present_count / total_classes) * 100, 1) if total_classes > 0 else 0,
            'absent_ratio': round((absent_count / total_classes) * 100, 1) if total_classes > 0 else 0,
            'late_ratio': round((late_count / total_classes) * 100, 1) if total_classes > 0 else 0,
            'excused_ratio': round((excused_count / total_classes) * 100, 1) if total_classes > 0 else 0
        }
        
        # Get course-wise attendance
        course_attendance = {}
        
        for record in all_attendance:
            course = record.timetable_entry.course
            if course not in course_attendance:
                course_attendance[course] = {
                    'total': 0,
                    'present': 0,
                    'absent': 0,
                    'late': 0,
                    'excused': 0,
                    'percentage': 0
                }
            
            course_attendance[course]['total'] += 1
            
            if record.status == 'present':
                course_attendance[course]['present'] += 1
            elif record.status == 'absent':
                course_attendance[course]['absent'] += 1
            elif record.status == 'late':
                course_attendance[course]['late'] += 1
            elif record.status == 'excused':
                course_attendance[course]['excused'] += 1
        
        # Calculate percentages for each course
        for course, stats in course_attendance.items():
            if stats['total'] > 0:
                stats['percentage'] = round((stats['present'] / stats['total']) * 100, 1)
        
        # Get recent attendance records (last 30 days) for detailed view
        from django.utils import timezone
        from datetime import timedelta
        
        thirty_days_ago = timezone.now().date() - timedelta(days=30)
        recent_records = all_attendance.filter(date__gte=thirty_days_ago)[:20]
        
        # Get all attendance records with pagination info
        all_records = all_attendance[:50]  # Limit to 50 most recent records
        
        # Group records by month for better organization
        monthly_records = {}
        for record in all_records:
            month_key = record.date.strftime('%B %Y')
            if month_key not in monthly_records:
                monthly_records[month_key] = []
            monthly_records[month_key].append(record)
        
        context = {
            'student': student,
            'total_classes': total_classes,
            'present_count': present_count,
            'absent_count': absent_count,
            'late_count': late_count,
            'excused_count': excused_count,
            'overall_attendance_percentage': round(overall_attendance_percentage, 1),
            'attendance_ratio': attendance_ratio,
            'course_attendance': course_attendance,
            'recent_records': recent_records,
            'all_records': all_records,
            'monthly_records': monthly_records
        }
        
        return render(request, 'core/student/profile.html', context)
    elif user.user_type == 'hod':
        department = Department.objects.get(hod_user=user)
        return render(request, 'core/hod/profile.html', {'department': department})
    elif user.user_type == 'principal':
        return render(request, 'core/principal/profile.html')
    else:
        messages.error(request, 'Unknown user type.')
        return redirect('dashboard')

@login_required
def edit_teacher_profile(request):
    if request.user.user_type != 'teacher':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    try:
        teacher = Teacher.objects.get(user=request.user)
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')
    if request.method == 'POST':
        try:
            # Update user fields
            user = request.user
            user.first_name = request.POST.get('first_name', user.first_name)
            user.last_name = request.POST.get('last_name', user.last_name)
            user.phone_number = request.POST.get('phone_number', user.phone_number)
            user.address = request.POST.get('address', user.address)
            user.email = request.POST.get('email', user.email)
            user.save()
            
            # Update teacher fields
            teacher.name = request.POST.get('name', teacher.name)
            teacher.qualification = request.POST.get('qualification', teacher.qualification)
            teacher.experience = int(request.POST.get('experience', teacher.experience))
            teacher.specialization = request.POST.get('specialization', teacher.specialization)
            
            # Handle joining_date properly
            joining_date = request.POST.get('joining_date')
            if joining_date:
                teacher.joining_date = datetime.strptime(joining_date, '%Y-%m-%d').date()
            
            teacher.save()
            messages.success(request, 'Profile updated successfully.')
        except ValueError as e:
            messages.error(request, f'Invalid data: {str(e)}')
        except Exception as e:
            messages.error(request, f'Error updating profile: {str(e)}')
        
        return redirect('profile')
    
    return render(request, 'core/teacher/edit_profile.html', {
        'teacher': teacher
    })

@login_required
def edit_student_profile(request):
    if request.user.user_type != 'student':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    try:
        student = Student.objects.get(user=request.user)
    except Student.DoesNotExist:
        messages.error(request, 'Student profile not found.')
        return redirect('dashboard')
    if request.method == 'POST':
        try:
            # Update user fields
            user = request.user
            user.first_name = request.POST.get('first_name', user.first_name)
            user.last_name = request.POST.get('last_name', user.last_name)
            user.phone_number = request.POST.get('phone_number', user.phone_number)
            user.address = request.POST.get('address', user.address)
            user.email = request.POST.get('email', user.email)
            user.save()
            
            # Update student fields
            student.current_semester = int(request.POST.get('current_semester', student.current_semester))
            
            # Update section if provided and valid
            section_id = request.POST.get('section')
            if section_id and section_id != '0':
                try:
                    section = Section.objects.get(id=section_id, department=student.department)
                    student.section = section
                except Section.DoesNotExist:
                    messages.warning(request, 'Invalid section selected.')
            else:
                student.section = None
            
            student.save()
            messages.success(request, 'Profile updated successfully.')
        except ValueError as e:
            messages.error(request, f'Invalid data: {str(e)}')
        except Exception as e:
            messages.error(request, f'Error updating profile: {str(e)}')
        
        return redirect('profile')
    
    # Get available sections for the student's department
    available_sections = Section.objects.filter(
        department=student.department,
        semester=student.current_semester
    )
    
    return render(request, 'core/student/edit_profile.html', {
        'student': student,
        'available_sections': available_sections
    })

@login_required
def edit_hod_profile(request):
    if request.user.user_type != 'hod':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    try:
        department = Department.objects.get(hod_user=request.user)
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')
    if request.method == 'POST':
        try:
            # Update user fields
            user = request.user
            user.first_name = request.POST.get('first_name', user.first_name)
            user.last_name = request.POST.get('last_name', user.last_name)
            user.phone_number = request.POST.get('phone_number', user.phone_number)
            user.address = request.POST.get('address', user.address)
            user.email = request.POST.get('email', user.email)
            user.save()
            
            # Update department fields (only name and code can be updated)
            department.name = request.POST.get('department_name', department.name)
            department.code = request.POST.get('department_code', department.code)
            department.save()
            
            messages.success(request, 'Profile updated successfully.')
        except Exception as e:
            messages.error(request, f'Error updating profile: {str(e)}')
        
        return redirect('profile')
    
    return render(request, 'core/hod/edit_profile.html', {
        'department': department
    })

@login_required
def edit_principal_profile(request):
    if request.user.user_type != 'principal':
        messages.error(request, 'Access denied.')
        return redirect('dashboard')
    if request.method == 'POST':
        messages.success(request, 'Profile updated.')
        return redirect('profile')
    return render(request, 'core/principal/edit_profile.html')

@login_required
@user_passes_test(is_teacher)
def create_assignment(request):
    """
    View for teachers to create new assignments with file uploads
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        
        if request.method == 'POST':
            # Get form data
            course_id = request.POST.get('course')
            section_id = request.POST.get('section')
            title = request.POST.get('title')
            description = request.POST.get('description')
            due_date = request.POST.get('due_date')
            file = request.FILES.get('file')
            
            # Validate required fields
            if not all([course_id, title, description, due_date]):
                messages.error(request, 'Please fill in all required fields.')
                return redirect('manage_assignments')
            
            # Get course and validate teacher teaches this course
            course = get_object_or_404(Course, id=course_id, teacher=teacher)
            
            # Get section if provided
            section = None
            if section_id:
                section = get_object_or_404(Section, id=section_id)
            
            # Validate file if uploaded
            if file:
                # Validate file size (limit to 20MB)
                if file.size > 20 * 1024 * 1024:  # 20MB
                    messages.error(request, 'File size exceeds 20MB limit.')
                    return redirect('manage_assignments')
                
                # Validate file type
                allowed_extensions = ['.pdf', '.jpg', '.jpeg', '.png', '.doc', '.docx', '.txt', '.xls', '.xlsx']
                file_extension = os.path.splitext(file.name)[1].lower()
                if file_extension not in allowed_extensions:
                    messages.error(request, f'File type not allowed. Allowed types: {", ".join(allowed_extensions)}')
                    return redirect('manage_assignments')
            
            # Parse due date
            try:
                # Handle datetime-local format (YYYY-MM-DDTHH:MM)
                if 'T' in due_date:
                    due_date_obj = datetime.strptime(due_date, '%Y-%m-%dT%H:%M')
                else:
                    # Handle date format (YYYY-MM-DD)
                    due_date_obj = datetime.strptime(due_date, '%Y-%m-%d')
            except ValueError:
                messages.error(request, 'Invalid date format. Please use a valid date and time.')
                return redirect('manage_assignments')
            
            # Create assignment
            assignment = Assignment.objects.create(
                title=title,
                description=description,
                course=course,
                section=section,
                due_date=due_date_obj,
                total_marks=100  # Default value, can be changed later
            )
            
            # If section is specified, assign to all students in that section
            # Otherwise, assign to all students in the course
            if section:
                students = Student.objects.filter(section=section)
            else:
                students = course.students.all()
            
            # Create StudentAssignment records for each student
            student_assignments = []
            for student in students:
                student_assignments.append(StudentAssignment(
                    assignment=assignment,
                    student=student
                ))
            
            StudentAssignment.objects.bulk_create(student_assignments)
            
            # Save file if uploaded
            if file:
                assignment.submission_file = file
                assignment.save()
            
            messages.success(request, f'Assignment "{title}" created successfully and assigned to {len(student_assignments)} students.')
            return redirect('manage_assignments')
        
        # GET request - show form
        courses = Course.objects.filter(teacher=teacher)
        sections = Section.objects.filter(department=teacher.department)
        
        context = {
            'courses': courses,
            'sections': sections
        }
        return render(request, 'core/teacher/create_assignment.html', context)
        
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')
    except Exception as e:
        messages.error(request, f'Error creating assignment: {str(e)}')
        return redirect('manage_assignments')

@login_required
@user_passes_test(is_teacher)
def edit_assignment(request, assignment_id):
    try:
        assignment = get_object_or_404(Assignment, id=assignment_id, course__teacher__user=request.user)
        if request.method == 'POST':
            assignment.title = request.POST.get('title', assignment.title)
            assignment.description = request.POST.get('description', assignment.description)
            assignment.due_date = request.POST.get('due_date', assignment.due_date)
            assignment.save()
            messages.success(request, 'Assignment updated.')
    except ValidationError as e:
        messages.error(request, str(e))
    except Exception as e:
        messages.error(request, f'Error: {str(e)}')
    return redirect('manage_assignments')

@login_required
@user_passes_test(is_teacher)
def delete_assignment(request, assignment_id):
    try:
        assignment = get_object_or_404(Assignment, id=assignment_id, course__teacher__user=request.user)
        assignment.delete()
        messages.success(request, 'Assignment deleted.')
    except Exception as e:
        messages.error(request, f'Error: {str(e)}')
    return redirect('manage_assignments')

@login_required
@user_passes_test(is_teacher)
def grade_submission(request, submission_id):
    try:
        submission = get_object_or_404(AssignmentSubmission, id=submission_id, assignment__course__teacher__user=request.user)
        if request.method == 'POST':
            grade = request.POST.get('grade')
            submission.grade = grade
            submission.graded_at = timezone.now()
            submission.save()
            messages.success(request, 'Submission graded.')
    except ValidationError as e:
        messages.error(request, str(e))
    except Exception as e:
        messages.error(request, f'Error: {str(e)}')
    return redirect('manage_assignments')

@login_required
@user_passes_test(is_teacher)
def view_assignment_submissions(request):
    """View submissions for assignments by course, section, and assignment"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        
        if request.method == 'POST':
            course_id = request.POST.get('course')
            section_id = request.POST.get('section')
            assignment_id = request.POST.get('assignment')
            
            # Get course
            course = get_object_or_404(Course, id=course_id, teacher=teacher)
            
            # Get section if provided
            section = None
            if section_id and section_id != 'all':
                section = get_object_or_404(Section, id=section_id)
            
            # Get assignment
            assignment = get_object_or_404(Assignment, id=assignment_id, course=course)
            
            # Get submissions based on section filter
            if section:
                submissions = AssignmentSubmission.objects.filter(
                    assignment=assignment,
                    student__section=section
                ).select_related('student__user', 'assignment')
            else:
                submissions = AssignmentSubmission.objects.filter(
                    assignment=assignment
                ).select_related('student__user', 'assignment')
            
            # Get all courses taught by this teacher
            courses = Course.objects.filter(teacher=teacher)
            
            # Get sections for the selected course
            sections = Section.objects.filter(department=teacher.department, semester=course.semester)
            
            # Get assignments for the selected course
            assignments = Assignment.objects.filter(course=course)
            
            context = {
                'courses': courses,
                'sections': sections,
                'assignments': assignments,
                'selected_course': course,
                'selected_section': section,
                'selected_assignment': assignment,
                'submissions': submissions,
            }
            
            return render(request, 'core/teacher/view_submissions.html', context)
        
        # GET request - show form with courses
        courses = Course.objects.filter(teacher=teacher)
        
        context = {
            'courses': courses,
        }
        
        return render(request, 'core/teacher/view_submissions.html', context)
        
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')
    except Exception as e:
        messages.error(request, f'Error: {str(e)}')
        return redirect('manage_assignments')

@login_required
@user_passes_test(is_teacher)
def grade_assignment_submission(request, submission_id):
    """Grade an assignment submission and update the assignment average in marks table"""
    try:
        submission = get_object_or_404(
            AssignmentSubmission, 
            id=submission_id, 
            assignment__course__teacher__user=request.user
        )
        
        if request.method == 'POST':
            marks_obtained = request.POST.get('marks_obtained')
            max_marks = request.POST.get('max_marks', 10)  # Default to 10
            feedback = request.POST.get('feedback', '')
            
            # Validate marks
            try:
                marks_obtained = float(marks_obtained)
                max_marks = float(max_marks)
                
                if marks_obtained < 0 or marks_obtained > max_marks:
                    raise ValueError('Marks obtained must be between 0 and max marks')
                    
            except ValueError as e:
                messages.error(request, f'Invalid marks: {str(e)}')
                return redirect('view_assignment_submissions')
            
            # Update submission
            submission.marks_obtained = marks_obtained
            submission.max_marks = max_marks
            submission.feedback = feedback
            submission.graded_at = timezone.now()
            submission.graded_by = request.user
            submission.save()
            
            # Calculate average assignment marks for this student in this course
            calculate_and_update_assignment_average(
                submission.student, 
                submission.assignment.course
            )
            
            messages.success(request, 'Assignment graded successfully.')
            
        return redirect('view_assignment_submissions')
        
    except Exception as e:
        messages.error(request, f'Error grading assignment: {str(e)}')
        return redirect('view_assignment_submissions')

def calculate_and_update_assignment_average(student, course):
    """Calculate average of all graded assignments for a student in a course and update marks table"""
    try:
        # Get all submissions for this student in this course that have been graded
        submissions = AssignmentSubmission.objects.filter(
            student=student,
            assignment__course=course,
            marks_obtained__isnull=False
        ).select_related('assignment')
        
        if submissions.exists():
            # Calculate average percentage
            total_percentage = 0
            count = 0
            
            for submission in submissions:
                if submission.max_marks and submission.max_marks > 0:
                    percentage = (float(submission.marks_obtained) / float(submission.max_marks)) * 100
                    total_percentage += percentage
                    count += 1
            
            if count > 0:
                avg_percentage = total_percentage / count
                
                # Get or create EnhancedMarks record for this student and course
                enhanced_marks, created = EnhancedMarks.objects.get_or_create(
                    student=student,
                    course=course,
                    defaults={
                        'teacher': course.teacher,
                        'updated_by': course.teacher.user
                    }
                )
                
                # Convert percentage to assignment marks (out of assignment_max_marks)
                assignment_marks = (avg_percentage / 100) * float(enhanced_marks.assignment_max_marks)
                
                # Update the assignment field
                enhanced_marks.assignment = assignment_marks
                enhanced_marks.updated_by = course.teacher.user
                enhanced_marks.updated_at = timezone.now()
                enhanced_marks.save()
                
                return assignment_marks
        
        return 0
        
    except Exception as e:
        print(f'Error calculating assignment average: {str(e)}')
        return 0

def forgot_password(request):
    if request.method == 'POST':
        username_or_email = request.POST.get('username_or_email')
        try:
            # Try to find user by email first
            if '@' in username_or_email:
                user = User.objects.get(email=username_or_email)
            else:
                # Try to find user by username
                user = User.objects.get(username=username_or_email)
            
            # Generate a temporary password
            temp_password = get_random_string(length=10)
            
            # Set the temporary password for the user
            user.set_password(temp_password)
            user.save()
            
            # Send email with username and temporary password
            send_mail(
                'Password Reset - College Management System',
                f'Your login credentials have been reset.\n\n'
                f'Username: {user.username}\n'
                f'Temporary Password: {temp_password}\n\n'
                f'Please login at: {request.build_absolute_uri(reverse("login"))}\n'
                f'Remember to change your password after logging in for security purposes.',
                settings.EMAIL_HOST_USER,
                [user.email]
            )
            messages.success(request, 'Your username and temporary password have been sent to your email.')
        except User.DoesNotExist:
            messages.error(request, 'User not found with the provided username or email.')
        except Exception as e:
            messages.error(request, f'Error: {str(e)}')
    return render(request, 'core/forgot_password.html')

def reset_password(request, uidb64, token):
    """Redirect users to information page about updated password reset process"""
    messages.info(request, 'We have updated our password reset process. Please check your email for your username and temporary password, or request your credentials again if needed.')
    return render(request, 'core/reset_password_redirect.html')

@login_required
def change_password(request):
    if request.method == 'POST':
        # Get the custom field values from the template
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        
        # Validate that both passwords are provided
        if not new_password or not confirm_password:
            messages.error(request, 'Please provide both new password and confirmation.')
            return render(request, 'core/change_password.html')
        
        # Validate that passwords match
        if new_password != confirm_password:
            messages.error(request, 'New passwords do not match.')
            return render(request, 'core/change_password.html')
        
        # Validate password strength (at least 8 characters)
        if len(new_password) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
            return render(request, 'core/change_password.html')
        
        # Set the new password for the user
        request.user.set_password(new_password)
        request.user.save()
        
        # Update the session to prevent logout
        from django.contrib.auth import update_session_auth_hash
        update_session_auth_hash(request, request.user)
        
        messages.success(request, 'Password changed successfully.')
        return redirect('profile')
    
    return render(request, 'core/change_password.html')

def test_email_connection(request):
    import socket
    dns_status = smtp_status = email_status = 'Not tested'
    try:
        try:
            socket.gethostbyname(settings.EMAIL_HOST)
            dns_status = 'DNS resolution successful'
        except socket.gaierror as e:
            dns_status = f'DNS error: {str(e)}'
        try:
            import smtplib
            server = smtplib.SMTP(settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=10)
            if settings.EMAIL_USE_TLS:
                server.starttls()
            server.quit()
            smtp_status = 'SMTP connection successful'
        except Exception as e:
            smtp_status = f'SMTP error: {str(e)}'
        try:
            send_mail(
                'Test Email',
                'This is a test email.',
                settings.EMAIL_HOST_USER,
                [settings.EMAIL_HOST_USER]
            )
            email_status = 'Email sent successfully'
        except Exception as e:
            email_status = f'Email error: {str(e)}'
        response = f"""
        <h2>Email Configuration Test Results</h2>
        <pre>
        DNS Status: {dns_status}
        SMTP Status: {smtp_status}
        Email Status: {email_status}
        
        Current Settings:
        EMAIL_HOST: {settings.EMAIL_HOST}
        EMAIL_PORT: {settings.EMAIL_PORT}
        EMAIL_USE_TLS: {settings.EMAIL_USE_TLS}
        EMAIL_USE_SSL: {settings.EMAIL_USE_SSL}
        EMAIL_HOST_USER: {settings.EMAIL_HOST_USER}
        </pre>
        """
        return HttpResponse(response.encode('utf-8'), content_type='text/html')
    except Exception as e:
        return HttpResponse(f"Error during email test: {str(e)}".encode('utf-8'), content_type='text/html')

def debug_view(request):
    context = {
        'is_authenticated': request.user.is_authenticated,
        'username': request.user.username if request.user.is_authenticated else None,
        'user_type': request.user.user_type if request.user.is_authenticated else None,
        'session_id': request.session.session_key,
        'session_data': dict(request.session.items()),
    }
    return render(request, 'core/debug.html', context)

@login_required
@user_passes_test(is_hod)
def manage_teachers(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        teachers = Teacher.objects.filter(department=department)
        return render(request, 'core/hod/teachers.html', {'teachers': teachers, 'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def add_teacher(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        if request.method == 'POST':
            username = request.POST.get('username')
            email = request.POST.get('email')
            first_name = request.POST.get('first_name')
            last_name = request.POST.get('last_name')
            phone_number = request.POST.get('phone_number', '')
            password = request.POST.get('password')
            qualification = request.POST.get('qualification')
            experience = request.POST.get('experience', 0)
            specialization = request.POST.get('specialization')
            joining_date = request.POST.get('joining_date')
            
            # Debug: Print received values
            print(f"DEBUG: Received joining_date: '{joining_date}' (type: {type(joining_date)})")
            print(f"DEBUG: All required fields present: {all([username, email, first_name, last_name, password, qualification, specialization, joining_date])}")
            
            if not all([username, email, first_name, last_name, password, qualification, specialization, joining_date]):
                messages.error(request, 'All required fields must be filled.')
                print(f"DEBUG: Missing fields - username: {bool(username)}, email: {bool(email)}, first_name: {bool(first_name)}, last_name: {bool(last_name)}, password: {bool(password)}, qualification: {bool(qualification)}, specialization: {bool(specialization)}, joining_date: {bool(joining_date)}")
            else:
                try:
                    # Debug: Check what exists in the database
                    existing_user_by_username = User.objects.filter(username=username).first()
                    existing_user_by_email = User.objects.filter(email=email).first()
                    
                    print(f"DEBUG: Checking username '{username}' - exists: {existing_user_by_username is not None}")
                    if existing_user_by_username:
                        print(f"DEBUG: Existing user with username '{username}': ID={existing_user_by_username.id}, email={existing_user_by_email.email if existing_user_by_email else 'N/A'}")
                    
                    print(f"DEBUG: Checking email '{email}' - exists: {existing_user_by_email is not None}")
                    if existing_user_by_email:
                        print(f"DEBUG: Existing user with email '{email}': ID={existing_user_by_email.id}, username={existing_user_by_email.username}")
                    
                    if existing_user_by_username:
                        messages.error(request, 'Username already exists. Please choose a different one.')
                    elif existing_user_by_email:
                        messages.error(request, 'Email already exists. Please use a different email.')
                    else:
                        # Create user account
                        user = User.objects.create_user(
                            username=username,
                            email=email,
                            password=password,
                            first_name=first_name,
                            last_name=last_name,
                            phone_number=phone_number,
                            user_type='teacher',
                            department=department
                        )
                        
                        # Create teacher profile
                        joining_date_obj = datetime.strptime(joining_date, '%Y-%m-%d').date()
                        
                        teacher = Teacher.objects.create(
                            user=user,
                            department=department,
                            name=f"{first_name} {last_name}",
                            qualification=qualification,
                            experience=int(experience) if experience else 0,
                            specialization=specialization,
                            joining_date=joining_date_obj,
                            email=email
                        )
                        
                        # Send welcome email to the new teacher
                        try:
                            print(f"DEBUG: Attempting to send email to {email}...")
                            print(f"DEBUG: Email settings - HOST: {settings.EMAIL_HOST}, PORT: {settings.EMAIL_PORT}, USER: {settings.EMAIL_HOST_USER}")
                            
                            subject = 'Welcome to Our College - Teacher Account Created'
                            message = f'''
Dear {first_name} {last_name},

Congratulations! You have been selected as a teacher in our college. Your account has been created with the following credentials:

Username: {username}
Password: {password}

Please login at: {request.build_absolute_uri(reverse('login'))}

Important Notes:
1. Please change your password after your first login
2. Keep your credentials safe and do not share them with anyone
3. Your joining date is set to: {joining_date}

Department: {department.name}
Specialization: {specialization}

Best regards,
College Administration
                            '''
                            
                            print(f"DEBUG: Email subject: {subject}")
                            print(f"DEBUG: Email message length: {len(message)}")
                            
                            send_mail(
                                subject,
                                message,
                                settings.EMAIL_HOST_USER,
                                [email],
                                fail_silently=False,
                            )
                            
                            print(f"DEBUG: Email sent successfully to {email}")
                            messages.success(request, 'Teacher added successfully. Welcome email sent.')
                        except Exception as e:
                            print(f"DEBUG: Error sending email: {str(e)}")
                            messages.warning(request, f'Teacher added successfully, but welcome email could not be sent: {str(e)}')
                        
                        return redirect('manage_teachers')
                except ValueError as e:
                    if 'experience' in str(e):
                        messages.error(request, 'Invalid experience value.')
                    elif 'joining_date' in str(e):
                        messages.error(request, 'Invalid joining date format. Please use YYYY-MM-DD format.')
                    else:
                        messages.error(request, f'Invalid data format: {str(e)}')
                except Exception as e:
                    messages.error(request, f'Error creating teacher: {str(e)}')
        return render(request, 'core/hod/add_teacher.html', {'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def debug_username_status(request):
    """Debug function to check username status in database"""
    try:
        from .models import User, Teacher, Student
        
        # Get all usernames that exist
        all_users = User.objects.all()
        all_teachers = Teacher.objects.all()
        all_students = Student.objects.all()
        
        print(f"DEBUG: Total users in database: {all_users.count()}")
        print(f"DEBUG: Total teachers in database: {all_teachers.count()}")
        print(f"DEBUG: Total students in database: {all_students.count()}")
        
        # Check for orphaned users (users without teacher/student profiles)
        orphaned_users = []
        for user in all_users:
            if user.user_type == 'teacher' and not hasattr(user, 'teacher'):
                orphaned_users.append(f"Teacher user {user.username} (ID: {user.id}) without profile")
            elif user.user_type == 'student' and not hasattr(user, 'student'):
                orphaned_users.append(f"Student user {user.username} (ID: {user.id}) without profile")
        
        if orphaned_users:
            print(f"DEBUG: Found orphaned users: {orphaned_users}")
        else:
            print(f"DEBUG: No orphaned users found")
        
        # Check for orphaned profiles (profiles without users)
        orphaned_teachers = [f"Teacher profile {t.id} without user" for t in all_teachers if not t.user]
        orphaned_students = [f"Student profile {s.id} without user" for s in all_students if not s.user]
        
        if orphaned_teachers:
            print(f"DEBUG: Found orphaned teacher profiles: {orphaned_teachers}")
        if orphaned_students:
            print(f"DEBUG: Found orphaned student profiles: {orphaned_students}")
        
        messages.info(request, f'Debug info logged to console. Check server logs for details.')
        return redirect('manage_teachers')
        
    except Exception as e:
        print(f"DEBUG: Error in debug function: {str(e)}")
        messages.error(request, f'Debug error: {str(e)}')
        return redirect('manage_teachers')

@login_required
@user_passes_test(is_hod)
def edit_teacher(request, teacher_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        teacher = get_object_or_404(Teacher, id=teacher_id, department=department)
        if request.method == 'POST':
            try:
                print(f"DEBUG: Updating teacher {teacher.id}")
                print(f"DEBUG: POST data: {request.POST}")
                
                # Update user fields
                user = teacher.user
                if user:
                    user.first_name = request.POST.get('first_name', user.first_name)
                    user.last_name = request.POST.get('last_name', user.last_name)
                    user.email = request.POST.get('email', user.email)
                    user.phone_number = request.POST.get('phone_number', user.phone_number)
                    user.save()
                    print(f"DEBUG: User updated successfully")
                else:
                    print(f"DEBUG: Warning - Teacher has no associated user")
                
                # Update teacher fields with proper validation
                teacher.name = f"{user.first_name} {user.last_name}" if user else teacher.name
                teacher.qualification = request.POST.get('qualification') or teacher.qualification
                teacher.experience = int(request.POST.get('experience', teacher.experience))
                teacher.specialization = request.POST.get('specialization') or teacher.specialization
                
                # Handle joining_date properly
                joining_date = request.POST.get('joining_date')
                if joining_date:
                    teacher.joining_date = datetime.strptime(joining_date, '%Y-%m-%d').date()
                    print(f"DEBUG: Joining date updated to {teacher.joining_date}")
                
                # Validate required fields
                if not teacher.qualification:
                    raise ValueError('Qualification is required')
                if not teacher.specialization:
                    raise ValueError('Specialization is required')
                if not teacher.joining_date:
                    raise ValueError('Joining date is required')
                
                teacher.save()
                print(f"DEBUG: Teacher updated successfully")
                messages.success(request, 'Teacher updated successfully.')
            except ValueError as e:
                print(f"DEBUG: ValueError: {str(e)}")
                messages.error(request, f'Invalid data: {str(e)}')
            except Exception as e:
                print(f"DEBUG: Exception: {str(e)}")
                messages.error(request, f'Error updating teacher: {str(e)}')
            return redirect('manage_teachers')
        return render(request, 'core/hod/edit_teacher.html', {'teacher': teacher, 'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def delete_teacher(request, teacher_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        teacher = get_object_or_404(Teacher, id=teacher_id, department=department)
        
        # Store user information for cleanup BEFORE deletion
        user = teacher.user
        teacher_email = teacher.email
        username = user.username if user else None
        
        print(f"DEBUG: Starting deletion of teacher {teacher_email} with username {username}")
        
        # Use transaction to ensure atomic deletion
        from django.db import transaction
        with transaction.atomic():
            # Remove any courses assigned to this teacher BEFORE deleting teacher
            from .models import Course
            Course.objects.filter(teacher=teacher).update(teacher=None)
            print(f"DEBUG: Courses unassigned from teacher")
            
            # Delete the teacher object
            teacher.delete()
            print(f"DEBUG: Teacher object deleted")
            
            # If there's an associated user, delete it as well
            if user:
                print(f"DEBUG: Deleting user {username} with email {teacher_email}")
                
                # Delete the user object (this will cascade to related objects)
                user.delete()
                
                print(f"DEBUG: User {username} deleted successfully")
                
                # Verify deletion by checking if username still exists
                from .models import User
                if User.objects.filter(username=username).exists():
                    print(f"DEBUG: WARNING - Username {username} still exists after deletion!")
                else:
                    print(f"DEBUG: Username {username} successfully removed from database")
                
                messages.success(request, f'Teacher {teacher_email} (username: {username}) and all associated data deleted successfully.')
            else:
                messages.success(request, f'Teacher {teacher_email} deleted successfully.')
        
        print(f"DEBUG: Deletion transaction completed successfully")
        return redirect('manage_teachers')
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')
    except Exception as e:
        print(f"DEBUG: Error during deletion: {str(e)}")
        messages.error(request, f'Error deleting teacher: {str(e)}')
        return redirect('manage_teachers')

@login_required
@user_passes_test(is_hod)
def teacher_detail(request, teacher_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        teacher = get_object_or_404(Teacher, id=teacher_id, department=department)
        return render(request, 'core/hod/teacher_detail.html', {'teacher': teacher, 'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def import_teachers(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        if request.method == 'POST':
            # CSV import logic here
            messages.success(request, 'Teachers imported.')
            return redirect('manage_teachers')
        return render(request, 'core/hod/import_teachers.html', {
            'department': department
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def manage_students(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        
        # Get selected semester from request
        selected_semester = request.GET.get('semester')
        
        # Get all available semesters (1-8)
        all_semesters = list(range(1, 9))
        
        # Get all students for the department
        all_students = Student.objects.filter(department=department).select_related('user', 'section')
        
        # If a specific semester is selected
        if selected_semester and selected_semester != 'all':
            selected_semester = int(selected_semester)
            students = all_students.filter(current_semester=selected_semester)
            
            # Get or create sections for the selected semester
            sections = Section.objects.filter(
                department=department,
                semester=selected_semester
            ).order_by('name')
            
            # If no sections exist for this semester, create them automatically
            if not sections.exists():
                # Create sections A, B, C for the semester
                section_names = ['A', 'B', 'C']
                for section_name in section_names:
                    Section.objects.create(
                        name=section_name,
                        department=department,
                        semester=selected_semester,
                        academic_year='2024-2025',
                        capacity=60,
                        created_by=request.user
                    )
                
                # Refresh sections
                sections = Section.objects.filter(
                    department=department,
                    semester=selected_semester
                ).order_by('name')
            
            # Auto-assign students to sections if they're not assigned
            unassigned_students = students.filter(section__isnull=True)
            if unassigned_students.exists():
                # Distribute students evenly across sections
                section_list = list(sections)
                if section_list:
                    for i, student in enumerate(unassigned_students):
                        section_index = i % len(section_list)
                        student.section = section_list[section_index]
                        student.save()
            
            # Get updated student data with sections
            students = Student.objects.filter(
                department=department,
                current_semester=selected_semester
            ).select_related('user', 'section').order_by('section__name', 'user__first_name')
            
            # Group students by section
            students_by_section = {}
            for section in sections:
                students_by_section[section] = students.filter(section=section)
            
            # Count students per section
            section_stats = {}
            for section in sections:
                section_stats[section] = {
                    'total': students.filter(section=section).count(),
                    'capacity': section.capacity,
                    'available': section.capacity - students.filter(section=section).count()
                }
            
            context = {
                'department': department,
                'selected_semester': selected_semester,
                'all_semesters': all_semesters,
                'sections': sections,
                'students': students,
                'students_by_section': students_by_section,
                'section_stats': section_stats,
                'total_students': students.count(),
                'show_semester_view': True,
            }
        else:
            # Show all students grouped by semester
            students_by_semester = {}
            for semester in all_semesters:
                semester_students = all_students.filter(current_semester=semester)
                if semester_students.exists():
                    students_by_semester[semester] = semester_students.count()
            
            # Get students for display (all or filtered)
            students = all_students.order_by('current_semester', 'user__first_name')
            
            # Group students by semester for display
            students_by_semester_display = {}
            for semester in all_semesters:
                semester_students = all_students.filter(current_semester=semester)
                if semester_students.exists():
                    students_by_semester_display[semester] = semester_students
            
            context = {
                'department': department,
                'students': students,
                'students_by_semester': students_by_semester,
                'students_by_semester_display': students_by_semester_display,
                'all_semesters': all_semesters,
                'total_students': all_students.count(),
                'show_semester_view': False,
            }
        
        return render(request, 'core/hod/students.html', context)
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def add_student(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        if request.method == 'POST':
            username = request.POST.get('username')
            email = request.POST.get('email')
            if not all([username, email]):
                messages.error(request, 'All fields are required.')
            else:
                user = User.objects.create_user(username=username, email=email, user_type='student')
                Student.objects.create(user=user, department=department)
                messages.success(request, 'Student added.')
                return redirect('hod_students')
        return render(request, 'core/hod/add_student.html', {'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def import_students(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        if request.method == 'POST':
            if 'file' not in request.FILES:
                messages.error(request, 'Please select a file to import.')
                return redirect('manage_students')
            
            file = request.FILES['file']
            if not file.name.endswith(('.xlsx', '.xls')):
                messages.error(request, 'Please upload an Excel file (.xlsx or .xls).')
                return redirect('manage_students')
            
            try:
                import pandas as pd
                from django.db import transaction
                
                # Read the Excel file
                df = pd.read_excel(file)
                
                # Check required columns
                required_columns = ['first_name', 'last_name', 'email', 'usn', 'semester']
                missing_columns = [col for col in required_columns if col not in df.columns]
                
                if missing_columns:
                    messages.error(request, f'Missing required columns: {", ".join(missing_columns)}')
                    return redirect('manage_students')
                
                # Process the data
                success_count = 0
                update_count = 0
                error_count = 0
                email_sent_count = 0
                email_failed_count = 0
                errors = []
                
                with transaction.atomic():
                    for index, row in df.iterrows():
                        try:
                            # Clean the data
                            first_name = str(row['first_name']).strip()
                            last_name = str(row['last_name']).strip()
                            email = str(row['email']).strip().lower()
                            usn = str(row['usn']).strip().upper()
                            semester = int(row['semester'])
                            
                            # Validate data
                            if not all([first_name, last_name, email, usn]):
                                errors.append(f'Row {int(index) + 2}: Missing required fields')
                                error_count += 1
                                continue
                            
                            if semester < 1 or semester > 8:
                                errors.append(f'Row {int(index) + 2}: Invalid semester (must be 1-8)')
                                error_count += 1
                                continue
                            
                            # Validate email format
                            if '@' not in email or '.' not in email:
                                errors.append(f'Row {int(index) + 2}: Invalid email format')
                                error_count += 1
                                continue
                            
                            # Validate USN format (basic check)
                            if len(usn) < 5:
                                errors.append(f'Row {int(index) + 2}: USN too short')
                                error_count += 1
                                continue
                            
                            # Check if user already exists
                            existing_user = User.objects.filter(email=email).first()
                            existing_student = Student.objects.filter(usn=usn).first()
                            
                            # If both email and USN exist but belong to different users, it's an error
                            if existing_user and existing_student and existing_user != existing_student.user:
                                errors.append(f'Row {int(index) + 2}: Email {email} and USN {usn} belong to different users')
                                error_count += 1
                                continue
                            
                            # Handle existing user or create new one
                            if existing_user:
                                # Update existing user
                                user = existing_user
                                user.first_name = first_name
                                user.last_name = last_name
                                user.user_type = 'student'
                                user.save()
                                
                                # Check if user already has a student profile
                                if hasattr(user, 'student'):
                                    # Update existing student profile
                                    student = user.student
                                    student.usn = usn
                                    student.department = department
                                    student.current_semester = semester
                                    student.save()
                                    is_update = True
                                else:
                                    # Create new student profile for existing user
                                    Student.objects.create(
                                        user=user,
                                        usn=usn,
                                        department=department,
                                        current_semester=semester,
                                        admission_year=2024
                                    )
                                    is_update = True
                            else:
                                # Create new user
                                username = usn.lower()
                                temp_password = 'password123'  # Default password
                                user = User.objects.create_user(
                                    username=username,
                                    email=email,
                                    password=temp_password,
                                    first_name=first_name,
                                    last_name=last_name,
                                    user_type='student'
                                )
                                
                                # Create student
                                Student.objects.create(
                                    user=user,
                                    usn=usn,
                                    department=department,
                                    current_semester=semester,
                                    admission_year=2024  # Default admission year
                                )
                                is_update = False
                            
                            # Send email notification to student
                            try:
                                if is_update:
                                    subject = 'JCET - Your Student Profile Updated'
                                    message = f'''
Dear {first_name} {last_name},

Your student profile has been updated successfully.

Updated Information:
USN: {usn}
Department: {department.name}
Semester: {semester}

Please login at: {request.build_absolute_uri(reverse('login'))}

If you have any questions about the updates, please contact your department HOD.

Best regards,
JCET Administration
                                    '''
                                else:
                                    subject = 'Welcome to JCET - Your Login Credentials'
                                    message = f'''
Dear {first_name} {last_name},

Welcome to JCET! Your student account has been successfully created.

Here are your login credentials:

Username: {username}
Password: {temp_password}
USN: {usn}
Department: {department.name}
Semester: {semester}

Please login at: {request.build_absolute_uri(reverse('login'))}

Important Notes:
1. Please change your password after your first login for security
2. Keep your credentials safe and do not share them with anyone
3. If you have any issues, please contact your department HOD

Best regards,
JCET Administration
                                    '''
                                
                                send_mail(
                                    subject=subject,
                                    message=message,
                                    from_email=settings.DEFAULT_FROM_EMAIL,
                                    recipient_list=[email],
                                    fail_silently=True
                                )
                                email_sent_count += 1
                            except Exception as email_error:
                                # Log email error but don't fail the import
                                print(f"Failed to send email to {email}: {email_error}")
                                email_failed_count += 1
                            
                            if is_update:
                                update_count += 1
                            else:
                                success_count += 1
                            
                        except Exception as e:
                            errors.append(f'Row {int(index) + 2}: {str(e)}')
                            error_count += 1
                
                # Show results
                total_processed = success_count + update_count
                if total_processed > 0:
                    email_message = f'Successfully processed {total_processed} students'
                    if success_count > 0:
                        email_message += f' ({success_count} new, {update_count} updated)'
                    else:
                        email_message += f' ({update_count} updated)'
                    
                    if email_sent_count > 0:
                        email_message += f'. Email notifications sent to {email_sent_count} students.'
                    if email_failed_count > 0:
                        email_message += f' Failed to send emails to {email_failed_count} students.'
                    messages.success(request, email_message)
                
                if error_count > 0:
                    error_message = f'Failed to import {error_count} students. '
                    if len(errors) <= 5:
                        error_message += 'Errors: ' + '; '.join(errors)
                    else:
                        error_message += f'First 5 errors: {"; ".join(errors[:5])}'
                    messages.warning(request, error_message)
                
                # Send summary email to HOD
                if total_processed > 0:
                    try:
                        hod_email = request.user.email
                        hod_subject = f'Student Import Summary - {department.name}'
                        hod_message = f'''
Dear {request.user.get_full_name()},

The student import/update process has been completed successfully.

Summary:
- Total students processed: {total_processed}
- New students created: {success_count}
- Existing students updated: {update_count}
- Email notifications sent: {email_sent_count}
- Email notifications failed: {email_failed_count}
- Import errors: {error_count}

Department: {department.name}
Import Date: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}

All processed students have been notified via email.
New students can login using their USN as username and the default password.

Best regards,
JCET System
                        '''
                        
                        send_mail(
                            subject=hod_subject,
                            message=hod_message,
                            from_email=settings.DEFAULT_FROM_EMAIL,
                            recipient_list=[hod_email],
                            fail_silently=True
                        )
                    except Exception as hod_email_error:
                        print(f"Failed to send summary email to HOD: {hod_email_error}")
                
                return redirect('hod_students')
                
            except Exception as e:
                messages.error(request, f'Error processing file: {str(e)}')
                return redirect('hod_students')
        
        return redirect('hod_students')
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def download_student_template(request):
    """Download Excel template for student import"""
    try:
        import pandas as pd
        from io import BytesIO
        
        # Create sample data
        sample_data = {
            'first_name': ['John', 'Jane', 'Mike'],
            'last_name': ['Doe', 'Smith', 'Johnson'],
            'email': ['john.doe@example.com', 'jane.smith@example.com', 'mike.johnson@example.com'],
            'usn': ['1MS21CS001', '1MS21CS002', '1MS21CS003'],
            'semester': [3, 5, 7]
        }
        
        df = pd.DataFrame(sample_data)
        
        # Create Excel file in memory
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:  # type: ignore
            df.to_excel(writer, sheet_name='Students', index=False)
        
        output.seek(0)
        
        # Create response
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="student_import_template.xlsx"'
        
        return response
        
    except Exception as e:
        messages.error(request, f'Error generating template: {str(e)}')
        return redirect('hod_students')

@login_required
@user_passes_test(is_hod)
def download_teacher_template(request):
    """Download Excel template for teacher import"""
    try:
        import pandas as pd
        from io import BytesIO
        
        # Create sample data for teachers
        sample_data = {
            'first_name': ['John', 'Jane', 'Mike'],
            'last_name': ['Doe', 'Smith', 'Johnson'],
            'email': ['john.doe@example.com', 'jane.smith@example.com', 'mike.johnson@example.com'],
            'designation': ['Professor', 'Assistant Professor', 'Associate Professor'],
            'qualification': ['Ph.D', 'M.Tech', 'M.Sc'],
            'experience': [10, 5, 8],
            'specialization': ['Computer Science', 'Electronics', 'Mathematics'],
            'joining_date': ['2020-01-15', '2021-06-20', '2019-08-10']
        }
        
        df = pd.DataFrame(sample_data)
        
        # Create Excel file in memory
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:  # type: ignore
            df.to_excel(writer, sheet_name='Teachers', index=False)
        
        output.seek(0)
        
        # Create response
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="teacher_import_template.xlsx"'
        
        return response
        
    except Exception as e:
        messages.error(request, f'Error generating template: {str(e)}')
        return redirect('manage_teachers')

@login_required
@user_passes_test(is_hod)
def edit_student(request, student_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        student = get_object_or_404(Student, id=student_id, department=department)
        if request.method == 'POST':
            try:
                # Update student fields
                student.usn = request.POST.get('usn', student.usn)
                student.current_semester = int(request.POST.get('current_semester', student.current_semester))
                student.admission_year = int(request.POST.get('admission_year', student.admission_year))
                
                # Update section if provided and valid
                section_id = request.POST.get('section')
                if section_id and section_id != '0':
                    try:
                        section = Section.objects.get(id=section_id, department=student.department)
                        student.section = section
                    except Section.DoesNotExist:
                        messages.warning(request, 'Invalid section selected.')
                else:
                    student.section = None
                
                student.save()
                messages.success(request, 'Student updated successfully.')
            except ValueError as e:
                messages.error(request, f'Invalid data: {str(e)}')
            except Exception as e:
                messages.error(request, f'Error updating student: {str(e)}')
            return redirect('hod_students')
        return render(request, 'core/hod/edit_student.html', {'student': student, 'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def student_detail(request, student_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        student = get_object_or_404(Student, id=student_id, department=department)
        return render(request, 'core/hod/student_detail.html', {'student': student, 'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def delete_student(request, student_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        student = get_object_or_404(Student, id=student_id, department=department)
        
        # Store user information for cleanup BEFORE deletion
        user = student.user
        student_usn = student.usn
        username = user.username if user else None
        
        print(f"DEBUG: Starting deletion of student {student_usn} with username {username}")
        
        # Use transaction to ensure atomic deletion
        from django.db import transaction
        with transaction.atomic():
            # Delete the student object first
            student.delete()
            print(f"DEBUG: Student object deleted")
            
            # If there's an associated user, delete it as well
            if user:
                print(f"DEBUG: Deleting user {username} with USN {student_usn}")
                
                # Delete the user object (this will cascade to related objects)
                user.delete()
                
                print(f"DEBUG: User {username} deleted successfully")
                
                # Verify deletion by checking if username still exists
                from .models import User
                if User.objects.filter(username=username).exists():
                    print(f"DEBUG: WARNING - Username {username} still exists after deletion!")
                else:
                    print(f"DEBUG: Username {username} successfully removed from database")
                
                messages.success(request, f'Student {student_usn} (username: {username}) and all associated data deleted successfully.')
            else:
                messages.success(request, f'Student {student_usn} deleted successfully.')
        
        print(f"DEBUG: Deletion transaction completed successfully")
        return redirect('hod_students')
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')
    except Exception as e:
        print(f"DEBUG: Error during deletion: {str(e)}")
        messages.error(request, f'Error deleting student: {str(e)}')
        return redirect('hod_students')

@login_required
@user_passes_test(is_hod)
def manage_courses(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        courses = Course.objects.filter(department=department)
        return render(request, 'core/hod/courses.html', {'courses': courses, 'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def add_course(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        if request.method == 'POST':
            name = request.POST.get('name')
            code = request.POST.get('code')
            semester = request.POST.get('semester')
            credits = request.POST.get('credits')
            description = request.POST.get('description', '')
            
            if not all([name, code, semester, credits]):
                messages.error(request, 'All required fields must be filled.')
            else:
                try:
                    # Check if course code already exists
                    if Course.objects.filter(code=code).exists():
                        messages.error(request, 'Course code already exists. Please use a unique code.')
                    else:
                        Course.objects.create(
                            name=name,
                            code=code,
                            department=department,
                            semester=int(semester),
                            credits=int(credits),
                            description=description
                        )
                        messages.success(request, 'Course added successfully.')
                        return redirect('manage_courses')
                except ValueError:
                    messages.error(request, 'Invalid semester or credits value.')
                except Exception as e:
                    messages.error(request, f'Error creating course: {str(e)}')
        return render(request, 'core/hod/add_course.html', {'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def assign_teacher(request, course_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        course = get_object_or_404(Course, id=course_id, department=department)
        if request.method == 'POST':
            teacher_id = request.POST.get('teacher_id')
            teacher = get_object_or_404(Teacher, id=teacher_id, department=department)
            course.teacher = teacher
            course.save()
            messages.success(request, 'Teacher assigned.')
            return redirect('manage_courses')
        teachers = Teacher.objects.filter(department=department)
        return render(request, 'core/hod/assign_teacher.html', {'course': course, 'teachers': teachers, 'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def auto_assign_students_to_course(request, course_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        course = get_object_or_404(Course, id=course_id, department=department)
        
        # Find students in the same semester as the course
        students_to_assign = Student.objects.filter(
            department=department,
            current_semester=course.semester
        )
        
        # Count how many students were actually assigned
        assigned_count = 0
        already_enrolled_count = 0
        
        # Assign each student to the course if not already enrolled
        for student in students_to_assign:
            if not student.courses.filter(id=course.id).exists():
                student.courses.add(course)
                assigned_count += 1
            else:
                already_enrolled_count += 1
        
        messages.success(request, f'Successfully assigned {assigned_count} students to {course.name}. {already_enrolled_count} students were already enrolled.')
        return redirect('manage_courses')
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')
    except Exception as e:
        messages.error(request, f'Error auto-assigning students: {str(e)}')
        return redirect('manage_courses')

@login_required
@user_passes_test(is_hod)
def auto_assign_all_courses(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        
        # Get all courses in the department
        courses = Course.objects.filter(department=department)
        
        # Get all students in the department
        students = Student.objects.filter(department=department)
        
        # Track statistics
        total_assignments = 0
        already_enrolled = 0
        
        # For each course, assign students in the same semester
        for course in courses:
            students_in_semester = students.filter(current_semester=course.semester)
            for student in students_in_semester:
                if not student.courses.filter(id=course.id).exists():
                    student.courses.add(course)
                    total_assignments += 1
                else:
                    already_enrolled += 1
        
        messages.success(request, f'Successfully assigned {total_assignments} student-course relationships. {already_enrolled} students were already enrolled in their courses.')
        return redirect('manage_courses')
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')
    except Exception as e:
        messages.error(request, f'Error auto-assigning all students: {str(e)}')
        return redirect('manage_courses')

@login_required
@user_passes_test(is_hod)
def delete_course(request, course_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        course = get_object_or_404(Course, id=course_id, department=department)
        course.delete()
        messages.success(request, 'Course deleted.')
        return redirect('manage_courses')
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def section_list(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        sections = Section.objects.filter(department=department)
        total_sections = sections.count()
        active_sections = sections.filter(is_active=True).count()
        
        # Group sections by semester
        sections_by_semester = {}
        for section in sections:
            semester_key = f"Semester {section.semester} ({section.academic_year})"
            if semester_key not in sections_by_semester:
                sections_by_semester[semester_key] = []
            sections_by_semester[semester_key].append(section)
        
        return render(request, 'core/hod/sections/list.html', {
            'sections': sections, 
            'department': department,
            'total_sections': total_sections,
            'active_sections': active_sections,
            'sections_by_semester': sections_by_semester
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def section_create(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        if request.method == 'POST':
            try:
                name = request.POST.get('name')
                semester = request.POST.get('semester')
                academic_year = request.POST.get('academic_year')
                capacity = request.POST.get('capacity')
                if not all([name, semester, academic_year, capacity]):
                    raise ValidationError('All fields are required')
                if Section.objects.filter(
                    name=name,
                    department=department,
                    semester=semester,
                    academic_year=academic_year
                ).exists():
                    raise ValidationError(f'Section "{name}" already exists for semester {semester}, academic year {academic_year}')
                Section.objects.create(
                    name=name,
                    department=department,
                    semester=int(semester),
                    academic_year=academic_year,
                    capacity=int(capacity),
                    created_by=request.user
                )
                messages.success(request, f'Section "{name}" created successfully.')
                return redirect('section_list')
            except ValidationError as e:
                messages.error(request, str(e))
            except Exception as e:
                messages.error(request, f'Error creating section: {str(e)}')
        return render(request, 'core/hod/sections/create.html', {
            'department': department
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def bulk_create_sections(request):
    try:
        department = Department.objects.get(hod_user=request.user)
        if request.method == 'POST':
            try:
                section_names = request.POST.get('section_names')
                semester = request.POST.get('semester')
                academic_year = request.POST.get('academic_year')
                capacity = request.POST.get('capacity')
                if not all([section_names, semester, academic_year, capacity]):
                    raise ValidationError('All fields are required')
                names = [name.strip() for name in section_names.replace(',', ' ').split() if name.strip()]
                if not names:
                    raise ValidationError('Please provide at least one section name')
                created_count = 0
                for name in names:
                    if not Section.objects.filter(
                        name=name,
                        department=department,
                        semester=semester,
                        academic_year=academic_year
                    ).exists():
                        Section.objects.create(
                            name=name,
                            department=department,
                            semester=int(semester),
                            academic_year=academic_year,
                            capacity=int(capacity),
                            created_by=request.user
                        )
                        created_count += 1
                messages.success(request, f'{created_count} sections created successfully.')
                return redirect('section_list')
            except ValidationError as e:
                messages.error(request, str(e))
            except Exception as e:
                messages.error(request, f'Error creating sections: {str(e)}')
        return render(request, 'core/hod/sections/bulk_create.html', {
            'department': department
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def section_detail(request, section_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        section = get_object_or_404(Section, id=section_id, department=department)
        return render(request, 'core/hod/sections/detail.html', {'section': section, 'department': department})
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def section_edit(request, section_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        section = get_object_or_404(Section, id=section_id, department=department)
        if request.method == 'POST':
            try:
                name = request.POST.get('name')
                capacity = request.POST.get('capacity')
                is_active = request.POST.get('is_active') == 'on'
                if not all([name, capacity]):
                    raise ValidationError('Name and capacity are required')
                if Section.objects.filter(
                    name=name,
                    department=department,
                    semester=section.semester,
                    academic_year=section.academic_year
                ).exclude(id=section.id).exists():
                    raise ValidationError(f'Section "{name}" already exists for semester {section.semester}, academic year {section.academic_year}')
                section.name = name
                section.capacity = int(capacity)
                section.is_active = is_active
                section.save()
                messages.success(request, f'Section "{name}" updated successfully.')
                return redirect('section_detail', section_id=section.id)
            except ValidationError as e:
                messages.error(request, str(e))
            except Exception as e:
                messages.error(request, f'Error updating section: {str(e)}')
        return render(request, 'core/hod/sections/edit.html', {
            'section': section,
            'department': department
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def section_delete(request, section_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        section = get_object_or_404(Section, id=section_id, department=department)
        if request.method == 'POST':
            try:
                if section.students.exists():
                    raise ValidationError('Cannot delete section with assigned students. Please remove all students first.')
                section_name = section.name
                section.delete()
                messages.success(request, f'Section "{section_name}" deleted successfully.')
                return redirect('section_list')
            except ValidationError as e:
                messages.error(request, str(e))
            except Exception as e:
                messages.error(request, f'Error deleting section: {str(e)}')
        return render(request, 'core/hod/sections/delete.html', {
            'section': section,
            'department': department
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def assign_students_to_section(request, section_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        section = get_object_or_404(Section, id=section_id, department=department)
        if request.method == 'POST':
            try:
                student_ids = request.POST.getlist('student_ids')
                if not student_ids:
                    raise ValidationError('Please select at least one student')
                current_students = section.students.count()
                if current_students + len(student_ids) > section.capacity:
                    raise ValidationError(f'Section capacity exceeded. Only {section.capacity - current_students} more students can be assigned.')
                assigned_count = 0
                for student_id in student_ids:
                    student = get_object_or_404(Student, id=student_id, department=department, section__isnull=True)
                    student.section = section
                    student.save()
                    assigned_count += 1
                messages.success(request, f'{assigned_count} students assigned to section "{section.name}" successfully.')
                return redirect('section_detail', section_id=section.id)
            except ValidationError as e:
                messages.error(request, str(e))
            except Exception as e:
                messages.error(request, f'Error assigning students: {str(e)}')
        unassigned_students = Student.objects.filter(
            department=department,
            current_semester=section.semester,
            section__isnull=True
        ).select_related('user')
        current_students = section.students.select_related('user')
        context = {
            'section': section,
            'unassigned_students': unassigned_students,
            'current_students': current_students,
            'available_capacity': section.capacity - current_students.count(),
            'department': department
        }
        return render(request, 'core/hod/sections/assign_students.html', context)
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def remove_student_from_section(request, section_id, student_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        section = get_object_or_404(Section, id=section_id, department=department)
        student = get_object_or_404(Student, id=student_id, section=section, department=department)
        if request.method == 'POST':
            try:
                student_name = request.POST.get('student_name')
                if student_name != f"{student.user.first_name} {student.user.last_name}":
                    raise ValidationError('Student name does not match. Please enter the correct name.')
                student.section = None
                student.save()
                messages.success(request, f'Student "{student.user.get_full_name()}" removed from section "{section.name}" successfully.')
                return redirect('section_detail', section_id=section.id)
            except ValidationError as e:
                messages.error(request, str(e))
            except Exception as e:
                messages.error(request, f'Error removing student: {str(e)}')
        return render(request, 'core/hod/sections/remove_student.html', {
            'section': section,
            'student': student,
            'department': department
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

# ==================== TIMETABLE MANAGEMENT VIEWS ====================

@login_required
@user_passes_test(is_hod)
def upload_timetable(request):
    """HOD view to upload timetable Excel file for a section"""
    try:
        department = Department.objects.get(hod_user=request.user)
        sections = Section.objects.filter(department=department, is_active=True)
        
        if request.method == 'POST':
            section_id = request.POST.get('section')
            excel_file = request.FILES.get('excel_file')
            
            if not section_id or not excel_file:
                messages.error(request, 'Please select a section and upload an Excel file.')
                return render(request, 'core/hod/timetable/upload.html', {
                    'sections': sections,
                    'department': department
                })
            
            section = get_object_or_404(Section, id=section_id, department=department)
            
            # Validate file extension
            if not excel_file.name.endswith(('.xlsx', '.xls')):
                messages.error(request, 'Please upload a valid Excel file (.xlsx or .xls)')
                return render(request, 'core/hod/timetable/upload.html', {
                    'sections': sections,
                    'department': department
                })
            
            try:
                # Create timetable upload record
                timetable_upload = TimetableUpload.objects.create(
                    uploaded_by=request.user,
                    department=department,
                    section=section,
                    excel_file=excel_file
                )
                
                # Process the Excel file
                success, errors = process_timetable_excel(timetable_upload)
                
                if success:
                    timetable_upload.is_processed = True
                    timetable_upload.save()
                    messages.success(request, f'Timetable uploaded successfully for {section}!')
                    return redirect('view_timetable_uploads')
                else:
                    timetable_upload.processing_errors = '\n'.join(errors)
                    timetable_upload.save()
                    messages.error(request, f'Error processing timetable: {" ".join(errors)}')
                    
            except Exception as e:
                messages.error(request, f'Error uploading timetable: {str(e)}')
        
        return render(request, 'core/hod/timetable/upload.html', {
            'sections': sections,
            'department': department
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')


def process_timetable_excel(timetable_upload):
    """Process the uploaded Excel file and create timetable entries"""
    errors = []
    success_count = 0
    
    try:
        # Read the Excel file
        df = pd.read_excel(timetable_upload.excel_file.path)
        
        # Validate required columns
        required_columns = ['Course', 'Section', 'Day', 'Time_Slot', 'Teacher', 'Room_Number']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            errors.append(f"Missing required columns: {', '.join(missing_columns)}")
            return False, errors
        
        # Clear existing timetable entries for this section and academic year
        TimetableEntry.objects.filter(
            section=timetable_upload.section,
            academic_year=timetable_upload.section.academic_year
        ).delete()
        
        # Process each row
        for index, row in df.iterrows():
            try:
                course_name = str(row['Course']).strip()
                section_name = str(row['Section']).strip()
                day = str(row['Day']).strip().lower()
                time_slot_str = str(row['Time_Slot']).strip()
                teacher_name = str(row['Teacher']).strip()
                room_number = str(getattr(row, 'Room_Number', '')).strip()
                
                # Skip break periods
                if course_name.lower() in ['break', 'lunch', 'recess']:
                    continue
                
                # Validate section
                if section_name != timetable_upload.section.name:
                    errors.append(f"Row {int(index) + 2}: Section '{section_name}' doesn't match uploaded section '{timetable_upload.section.name}'")
                    continue
                
                # Find or create course
                course = Course.objects.filter(
                    name__iexact=course_name,
                    department=timetable_upload.department
                ).first()
                
                if not course:
                    errors.append(f"Row {int(index) + 2}: Course '{course_name}' not found in department")
                    continue
                
                # Find teacher with more precise matching
                teacher = find_teacher_by_name(teacher_name, timetable_upload.department)
                
                if not teacher:
                    errors.append(f"Row {int(index) + 2}: Teacher '{teacher_name}' not found in department")
                    continue
                
                # Parse time slot
                time_slot = parse_time_slot(day, time_slot_str)
                if not time_slot:
                    errors.append(f"Row {int(index) + 2}: Invalid time slot format '{time_slot_str}'")
                    continue
                
                # Create timetable entry
                TimetableEntry.objects.create(
                    course=course,
                    section=timetable_upload.section,
                    teacher=teacher,
                    time_slot=time_slot,
                    room_number=room_number,
                    academic_year=timetable_upload.section.academic_year
                )
                
                success_count += 1
                
            except Exception as e:
                errors.append(f"Row {int(index) + 2}: {str(e)}")
        
        if success_count > 0:
            return True, errors
        else:
            errors.append("No valid entries were processed")
            return False, errors
            
    except Exception as e:
        errors.append(f"Error reading Excel file: {str(e)}")
        return False, errors

def find_teacher_by_name(teacher_name, department):
    """Find teacher by name with more precise matching"""
    # Normalize the teacher name
    teacher_name = teacher_name.strip()
    
    # Try exact match first with full name
    if ' ' in teacher_name:
        # If it's a full name, try to match both first and last name exactly
        first_name, last_name = teacher_name.split(' ', 1)
        teacher = Teacher.objects.filter(
            department=department,
            user__first_name__iexact=first_name,
            user__last_name__iexact=last_name
        ).first()
        
        if teacher:
            return teacher
    
    # Try exact match with first name only
    teacher = Teacher.objects.filter(
        department=department,
        user__first_name__iexact=teacher_name
    ).first()
    
    if not teacher:
        # Try exact match with last name only
        teacher = Teacher.objects.filter(
            department=department,
            user__last_name__iexact=teacher_name
        ).first()
    
    if not teacher:
        # Try exact match with the name field
        teacher = Teacher.objects.filter(
            department=department,
            name__iexact=teacher_name
        ).first()
    
    # If no exact match, try case-insensitive partial match with full name
    if not teacher and ' ' in teacher_name:
        first_name, last_name = teacher_name.split(' ', 1)
        teacher = Teacher.objects.filter(
            department=department,
            user__first_name__icontains=first_name,
            user__last_name__icontains=last_name
        ).first()
    
    # If still no match, try partial match with first name only
    if not teacher:
        teacher = Teacher.objects.filter(
            department=department,
            user__first_name__icontains=teacher_name
        ).first()
    
    # If still no match, try partial match with last name only
    if not teacher:
        teacher = Teacher.objects.filter(
            department=department,
            user__last_name__icontains=teacher_name
        ).first()
    
    return teacher


def parse_time_slot(day, time_slot_str):
    """Parse time slot string and return TimeSlot object"""
    try:
        # Convert day to lowercase and map to choices
        day_mapping = {
            'monday': 'monday', 'mon': 'monday',
            'tuesday': 'tuesday', 'tue': 'tuesday',
            'wednesday': 'wednesday', 'wed': 'wednesday',
            'thursday': 'thursday', 'thu': 'thursday',
            'friday': 'friday', 'fri': 'friday',
            'saturday': 'saturday', 'sat': 'saturday'
        }
        
        day = day_mapping.get(day.lower())
        if not day:
            return None
        
        # Handle break periods
        if time_slot_str.lower() in ['break', 'lunch', 'recess']:
            return None
        
        # Parse time slot (e.g., "09:00-10:00" or "9:00 AM-10:00 AM")
        time_parts = time_slot_str.split('-')
        if len(time_parts) != 2:
            return None
        
        start_time_str = time_parts[0].strip()
        end_time_str = time_parts[1].strip()
        
        # Handle cases where start or end time might be empty
        if not start_time_str or not end_time_str:
            return None
        
        # Parse start time
        start_time = parse_time_string(start_time_str)
        if not start_time:
            return None
        
        # Parse end time
        end_time = parse_time_string(end_time_str)
        if not end_time:
            return None
        
        # Validate that end time is after start time
        if end_time <= start_time:
            # Handle case where end time is next day (e.g., 23:00-01:00)
            # For simplicity, we'll assume all classes are within the same day
            return None
        
        # Create or get TimeSlot
        time_slot, created = TimeSlot.objects.get_or_create(
            day=day,
            start_time=start_time,
            end_time=end_time
        )
        
        return time_slot
        
    except Exception:
        return None


def parse_time_string(time_str):
    """Parse time string in various formats"""
    try:
        # Remove extra spaces and convert to lowercase
        time_str = time_str.strip().lower()
        
        # Handle empty or break time slots
        if not time_str or time_str in ['break', 'lunch', 'recess']:
            return None
        
        # Handle formats like "9:00 AM", "09:00", "9:00am"
        if 'am' in time_str or 'pm' in time_str:
            # Remove spaces around AM/PM
            time_str = time_str.replace(' am', 'am').replace(' pm', 'pm')
            time_str = time_str.replace('am', ' AM').replace('pm', ' PM')
            return datetime.strptime(time_str, '%I:%M %p').time()
        else:
            # Handle 24-hour format
            return datetime.strptime(time_str, '%H:%M').time()
            
    except Exception:
        return None


@login_required
@user_passes_test(is_hod)
def view_timetable_uploads(request):
    """HOD view to see all timetable uploads"""
    try:
        department = Department.objects.get(hod_user=request.user)
        uploads = TimetableUpload.objects.filter(department=department).order_by('-uploaded_at')
        
        return render(request, 'core/hod/timetable/uploads.html', {
            'uploads': uploads,
            'department': department
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')


@login_required
@user_passes_test(is_hod)
def view_section_timetable(request, section_id):
    """HOD view to see timetable for a specific section"""
    try:
        department = Department.objects.get(hod_user=request.user)
        section = get_object_or_404(Section, id=section_id, department=department)
        
        # Get timetable entries grouped by day
        timetable_entries = TimetableEntry.objects.filter(
            section=section,
            academic_year=section.academic_year,
            is_active=True
        ).select_related('course', 'teacher', 'time_slot').order_by('time_slot__day', 'time_slot__start_time')
        
        # Group by day
        days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday']
        timetable_by_day = {}
        
        for day in days:
            timetable_by_day[day] = timetable_entries.filter(time_slot__day=day)
        
        return render(request, 'core/hod/timetable/section_timetable.html', {
            'section': section,
            'timetable_by_day': timetable_by_day,
            'days': days,
            'department': department
        })
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')


@login_required
@user_passes_test(is_teacher)
def teacher_timetable(request):
    """Teacher view to see their personalized timetable"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        
        # Get all timetable entries for this teacher
        timetable_entries = TimetableEntry.objects.filter(
            teacher=teacher,
            is_active=True
        ).select_related('course', 'section', 'time_slot').order_by('time_slot__day', 'time_slot__start_time')
        
        # Group by day
        days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday']
        timetable_by_day = {}
        
        for day in days:
            day_entries = timetable_entries.filter(time_slot__day=day)
            # Check for conflicts (same time slot, different sections)
            for entry in day_entries:
                conflicting_entries = day_entries.filter(
                    time_slot=entry.time_slot
                ).exclude(id=entry.id)
                entry.has_conflict = conflicting_entries.exists()
            timetable_by_day[day] = day_entries
        
        return render(request, 'core/teacher/timetable.html', {
            'teacher': teacher,
            'timetable_by_day': timetable_by_day,
            'days': days,
            'today': timezone.now().date()
        })
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')


@login_required
@user_passes_test(is_student)
def student_timetable(request):
    """Student view to see their section's timetable"""
    try:
        student = Student.objects.get(user=request.user)
        
        if not student.section:
            messages.warning(request, 'You are not assigned to any section yet.')
            return render(request, 'core/student/timetable.html', {
                'student': student,
                'timetable_by_day': {},
                'days': []
            })
        
        # Get timetable entries for student's section
        timetable_entries = TimetableEntry.objects.filter(
            section=student.section,
            academic_year=student.section.academic_year,
            is_active=True
        ).select_related('course', 'teacher', 'time_slot').order_by('time_slot__day', 'time_slot__start_time')
        
        # Group by day
        days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday']
        timetable_by_day = {}
        
        for day in days:
            timetable_by_day[day] = timetable_entries.filter(time_slot__day=day)
        
        return render(request, 'core/student/timetable.html', {
            'student': student,
            'timetable_by_day': timetable_by_day,
            'days': days,
            'now': timezone.now()
        })
    except Student.DoesNotExist:
        messages.error(request, 'Student profile not found.')
        return redirect('dashboard')


@login_required
@user_passes_test(is_teacher)
def mark_attendance(request, timetable_entry_id):
    """Teacher view to mark attendance for a specific class"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        timetable_entry = get_object_or_404(
            TimetableEntry, 
            id=timetable_entry_id, 
            teacher=teacher,
            is_active=True
        )
        
        if request.method == 'POST':
            date_str = request.POST.get('date')
            if not date_str:
                messages.error(request, 'Please select a date.')
                return redirect('mark_attendance', timetable_entry_id=timetable_entry_id)
            
            try:
                attendance_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                messages.error(request, 'Invalid date format.')
                return redirect('mark_attendance', timetable_entry_id=timetable_entry_id)
            
            # Get all students in the section
            students = Student.objects.filter(section=timetable_entry.section)
            
            # Process attendance for each student
            for student in students:
                status = request.POST.get(f'status_{student.id}', 'absent')
                remarks = request.POST.get(f'remarks_{student.id}', '')
                
                # Create or update attendance record
                attendance_record, created = AttendanceRecord.objects.get_or_create(
                    timetable_entry=timetable_entry,
                    student=student,
                    date=attendance_date,
                    defaults={
                        'status': status,
                        'marked_by': request.user,
                        'remarks': remarks
                    }
                )
                
                if not created:
                    attendance_record.status = status
                    attendance_record.remarks = remarks
                    attendance_record.marked_by = request.user
                    attendance_record.save()
            
            messages.success(request, f'Attendance marked successfully for {attendance_date}')
            return redirect('teacher_timetable')
        
        # Get existing attendance records for today
        today = timezone.now().date()
        existing_attendance = AttendanceRecord.objects.filter(
            timetable_entry=timetable_entry,
            date=today
        ).select_related('student__user')
        
        # Create attendance dict for easy lookup
        attendance_dict = {}
        for record in existing_attendance:
            attendance_dict[record.student.id] = {
                'status': record.status,
                'remarks': record.remarks or '',
                'marked_by': record.marked_by,
                'created_at': record.created_at
            }
        
        # Get all students in the section
        students = Student.objects.filter(section=timetable_entry.section).select_related('user')
        
        return render(request, 'core/teacher/mark_attendance.html', {
            'timetable_entry': timetable_entry,
            'students': students,
            'attendance_dict': attendance_dict,
            'today': today,
            'debug': True  # Enable debug mode temporarily
        })
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')


@login_required
@user_passes_test(is_student)
def view_attendance(request):
    """Student view to see their attendance records for classes they have taken and attended"""
    try:
        student = Student.objects.get(user=request.user)
        
        # Get attendance records from the new AttendanceRecord model (timetable-based)
        timetable_attendance_records = AttendanceRecord.objects.filter(
            student=student
        ).select_related(
            'timetable_entry__course',
            'timetable_entry__teacher__user',
            'timetable_entry__time_slot',
            'timetable_entry__section'
        ).order_by('-date', 'timetable_entry__time_slot__start_time')
        
        # Debug: Print counts
        print(f"DEBUG: Student ID: {student.id}")
        print(f"DEBUG: Timetable attendance records count: {timetable_attendance_records.count()}")
        
        # Get attendance records from the old Attendance model (course-based) for backward compatibility
        # old_attendance_records = Attendance.objects.filter(
        #     student=student
        # ).select_related(
        #     'course',
        #     'marked_by'
        # ).order_by('-date')
        # Since the Attendance model doesn't exist, we'll use an empty queryset
        old_attendance_records = AttendanceRecord.objects.none()
        
        print(f"DEBUG: Old attendance records count: {old_attendance_records.count()}")
        
        # Combine and process attendance records
        all_attendance_data = []
        
        # Process new AttendanceRecord entries
        for record in timetable_attendance_records:
            all_attendance_data.append({
                'date': record.date,
                'course_name': record.timetable_entry.course.name,
                'course_code': record.timetable_entry.course.code,
                'teacher_name': record.timetable_entry.teacher.user.get_full_name(),
                'section_name': record.timetable_entry.section.name,
                'time_slot': record.timetable_entry.time_slot,
                'status': record.status,
                'remarks': record.remarks,
                'marked_by': record.marked_by,
                'created_at': record.created_at,
                'record_type': 'timetable'
            })
        
        # Process old Attendance entries
        for record in old_attendance_records:
            all_attendance_data.append({
                'date': record.date,
                'course_name': record.course.name,
                'course_code': getattr(record.course, 'code', 'N/A'),
                'teacher_name': record.marked_by.get_full_name() if record.marked_by else 'Unknown',
                'section_name': 'N/A',
                'time_slot': None,
                'status': record.status,
                'remarks': '',
                'marked_by': record.marked_by,
                'created_at': record.created_at,
                'record_type': 'course'
            })
        
        # Sort combined data by date (newest first)
        all_attendance_data.sort(key=lambda x: x['date'], reverse=True)
        
        # Calculate attendance statistics
        total_classes = len(all_attendance_data)
        present_classes = len([r for r in all_attendance_data if r['status'] == 'present'])
        absent_classes = len([r for r in all_attendance_data if r['status'] == 'absent'])
        late_classes = len([r for r in all_attendance_data if r['status'] == 'late'])
        excused_classes = len([r for r in all_attendance_data if r['status'] == 'excused'])
        
        attendance_percentage = (present_classes / total_classes * 100) if total_classes > 0 else 0
        
        # Group by course with detailed statistics
        attendance_by_course = {}
        course_stats = {}
        
        for record in all_attendance_data:
            course_name = record['course_name']
            course_code = record['course_code']
            teacher_name = record['teacher_name']
            
            if course_name not in attendance_by_course:
                attendance_by_course[course_name] = []
                course_stats[course_name] = {
                    'course_code': course_code,
                    'section_name': record['section_name'],
                    'teacher_name': teacher_name,
                    'total': 0,
                    'present': 0,
                    'absent': 0,
                    'late': 0,
                    'excused': 0,
                    'percentage': 0,
                    'last_attendance_date': None
                }
            
            attendance_by_course[course_name].append(record)
            course_stats[course_name]['total'] += 1
            
            # Update last attendance date
            if course_stats[course_name]['last_attendance_date'] is None or record['date'] > course_stats[course_name]['last_attendance_date']:
                course_stats[course_name]['last_attendance_date'] = record['date']
            
            if record['status'] == 'present':
                course_stats[course_name]['present'] += 1
            elif record['status'] == 'absent':
                course_stats[course_name]['absent'] += 1
            elif record['status'] == 'late':
                course_stats[course_name]['late'] += 1
            elif record['status'] == 'excused':
                course_stats[course_name]['excused'] += 1
        
        # Calculate percentages and additional stats
        for course_name, stats in course_stats.items():
            if stats['total'] > 0:
                stats['percentage'] = round((stats['present'] / stats['total']) * 100, 1)
                # Calculate effective attendance (present + excused)
                effective_attendance = stats['present'] + stats['excused']
                stats['effective_percentage'] = round((effective_attendance / stats['total']) * 100, 1)
        
        # Get recent attendance records (last 15 days)
        from django.utils import timezone
        from datetime import timedelta
        
        recent_date = timezone.now().date() - timedelta(days=15)
        recent_records = [r for r in all_attendance_data if r['date'] >= recent_date][:10]
        
        # Convert recent records to object-like format for template compatibility
        class AttendanceDataObject:
            def __init__(self, data):
                self.date = data['date']
                self.status = data['status']
                self.remarks = data['remarks']
                self.timetable_entry = type('obj', (object,), {
                    'course': type('obj', (object,), {'name': data['course_name']}),
                    'teacher': type('obj', (object,), {
                        'user': type('obj', (object,), {'get_full_name': lambda: data['teacher_name']})
                    }),
                    'time_slot': data['time_slot'] or type('obj', (object,), {
                        'start_time': None,
                        'get_day_display': lambda: 'N/A'
                    })
                })
        
        recent_records_objects = [AttendanceDataObject(r) for r in recent_records]
        
        # Get attendance summary by month for trend analysis
        monthly_summary = {}
        for record in all_attendance_data:
            month_key = record['date'].strftime('%Y-%m')
            month_name = record['date'].strftime('%B %Y')
            
            if month_key not in monthly_summary:
                monthly_summary[month_key] = {
                    'month_name': month_name,
                    'total': 0,
                    'present': 0,
                    'absent': 0,
                    'late': 0,
                    'excused': 0,
                    'percentage': 0
                }
            
            monthly_summary[month_key]['total'] += 1
            monthly_summary[month_key][record['status']] += 1
        
        # Calculate monthly percentages
        for month_data in monthly_summary.values():
            if month_data['total'] > 0:
                month_data['percentage'] = round((month_data['present'] / month_data['total']) * 100, 1)
        
        # Convert all_attendance_data to objects for template compatibility
        all_attendance_objects = [AttendanceDataObject(r) for r in all_attendance_data]
        
        return render(request, 'core/student/attendance.html', {
            'student': student,
            'attendance_records': all_attendance_objects,
            'attendance_by_course': attendance_by_course,
            'course_stats': course_stats,
            'total_classes': total_classes,
            'present_classes': present_classes,
            'absent_classes': absent_classes,
            'late_classes': late_classes,
            'excused_classes': excused_classes,
            'attendance_percentage': round(attendance_percentage, 1),
            'recent_records': recent_records_objects,
            'monthly_summary': dict(sorted(monthly_summary.items(), reverse=True)),
            'has_old_records': len(old_attendance_records) > 0,
            'has_new_records': len(timetable_attendance_records) > 0
        })
    except Student.DoesNotExist:
        messages.error(request, 'Student profile not found.')
        return redirect('dashboard')


@login_required
@user_passes_test(is_teacher)
def view_course_attendance(request, course_id):
    """Teacher view to see attendance for a specific course"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        course = get_object_or_404(Course, id=course_id, teacher=teacher)
        
        # Get all timetable entries for this course
        timetable_entries = TimetableEntry.objects.filter(
            course=course,
            teacher=teacher,
            is_active=True
        ).select_related('section', 'time_slot')
        
        # Get all attendance records for this course
        attendance_records = AttendanceRecord.objects.filter(
            timetable_entry__course=course
        ).select_related(
            'student__user',
            'timetable_entry__section',
            'timetable_entry__time_slot'
        ).order_by('-date', 'student__user__first_name')
        
        # Group by section and date
        attendance_by_section = {}
        for record in attendance_records:
            section_name = record.timetable_entry.section.name
            date_str = record.date.strftime('%Y-%m-%d')
            
            if section_name not in attendance_by_section:
                attendance_by_section[section_name] = {}
            
            if date_str not in attendance_by_section[section_name]:
                attendance_by_section[section_name][date_str] = []
            
            attendance_by_section[section_name][date_str].append(record)
        
        return render(request, 'core/teacher/course_attendance.html', {
            'course': course,
            'attendance_by_section': attendance_by_section,
            'timetable_entries': timetable_entries
        })
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')

def download_timetable_file(request, section_id):
    try:
        department = Department.objects.get(hod_user=request.user)
        section = get_object_or_404(Section, id=section_id, department=department)
        file_path = section.timetable_file.path
        if os.path.exists(file_path):
            with open(file_path, 'rb') as fh:
                response = HttpResponse(fh.read(), content_type='application/octet-stream')
                response['Content-Disposition'] = 'attachment; filename=' + os.path.basename(file_path)
                return response
        else:
            messages.error(request, 'Timetable file not found.')
            return redirect('dashboard')
    except Department.DoesNotExist:
        messages.error(request, 'HOD profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_hod)
def download_timetable_template(request):
    """Download the timetable template Excel file"""
    template_path = os.path.join(settings.BASE_DIR, 'timetable_template.xlsx')
    
    # If template doesn't exist, try to generate it
    if not os.path.exists(template_path):
        try:
            from django.core.management import call_command
            call_command('generate_timetable_template', output='timetable_template.xlsx')
        except Exception as e:
            messages.error(request, f'Could not generate template file: {str(e)}')
            return redirect('upload_timetable')
    
    if os.path.exists(template_path):
        try:
            response = FileResponse(
                open(template_path, 'rb'),
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            response['Content-Disposition'] = 'attachment; filename="timetable_template.xlsx"'
            return response
        except Exception as e:
            messages.error(request, f'Error downloading template: {str(e)}')
            return redirect('upload_timetable')
    else:
        messages.error(request, 'Template file not found and could not be generated.')
        return redirect('upload_timetable')
import json
from decimal import Decimal
from openpyxl import Workbook
from openpyxl.styles import Font


@login_required
@user_passes_test(is_teacher)
def api_students_for_period(request, timetable_entry_id):
    """API endpoint to fetch students for a specific timetable entry/period"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        timetable_entry = get_object_or_404(
            TimetableEntry, 
            id=timetable_entry_id, 
            teacher=teacher,
            is_active=True
        )
        
        # Get all students in the section
        students = Student.objects.filter(section=timetable_entry.section).select_related('user')
        
        # Check if attendance has already been taken for today
        today = timezone.now().date()
        existing_attendance = AttendanceRecord.objects.filter(
            timetable_entry=timetable_entry,
            date=today
        ).exists()
        
        if existing_attendance:
            return JsonResponse({
                'success': False,
                'error': 'Attendance has already been taken for this period today.',
                'already_taken': True
            })
        
        # Prepare student data
        students_data = []
        for student in students:
            students_data.append({
                'id': student.id,
                'full_name': student.user.get_full_name(),
                'usn': student.usn,
                'email': student.user.email
            })
        
        return JsonResponse({
            'success': True,
            'students': students_data,
            'period_info': {
                'course': timetable_entry.course.name,
                'section': timetable_entry.section.name,
                'time': f"{timetable_entry.time_slot.start_time.strftime('%H:%M')} - {timetable_entry.time_slot.end_time.strftime('%H:%M')}",
                'day': timetable_entry.time_slot.get_day_display(),
                'room': timetable_entry.room_number or 'Not specified'
            }
        })
        
    except Teacher.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Teacher profile not found.'
        }, status=404)
    except TimetableEntry.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Timetable entry not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'An error occurred: {str(e)}'
        }, status=500)


@login_required
@user_passes_test(is_teacher)
def api_submit_attendance(request):
    """API endpoint to submit attendance data"""
    if request.method != 'POST':
        return JsonResponse({
            'success': False,
            'error': 'Only POST method is allowed.'
        }, status=405)
    
    try:
        # Parse JSON data
        data = json.loads(request.body)
        entry_id = data.get('entry_id')
        date_str = data.get('date')
        students_data = data.get('students', {})
        
        if not entry_id or not date_str or not students_data:
            return JsonResponse({
                'success': False,
                'error': 'Missing required data: entry_id, date, or students.'
            }, status=400)
        
        # Validate teacher access
        teacher = Teacher.objects.get(user=request.user)
        timetable_entry = get_object_or_404(
            TimetableEntry, 
            id=entry_id, 
            teacher=teacher,
            is_active=True
        )
        
        # Parse date
        try:
            attendance_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid date format. Use YYYY-MM-DD.'
            }, status=400)
        
        # Check if attendance already exists for this date
        existing_attendance = AttendanceRecord.objects.filter(
            timetable_entry=timetable_entry,
            date=attendance_date
        ).exists()
        
        if existing_attendance:
            return JsonResponse({
                'success': False,
                'error': f'Attendance has already been taken for {attendance_date}.'
            }, status=409)
        
        # Process attendance for each student
        attendance_records_created = 0
        for student_id, attendance_info in students_data.items():
            status = attendance_info.get('status', 'absent')
            remarks = attendance_info.get('remarks', '')
            
            # Validate student belongs to the section
            try:
                student = Student.objects.get(
                    id=student_id, 
                    section=timetable_entry.section
                )
            except Student.DoesNotExist:
                continue  # Skip invalid students
            
            # Create attendance record
            AttendanceRecord.objects.create(
                timetable_entry=timetable_entry,
                student=student,
                date=attendance_date,
                status=status,
                marked_by=request.user,
                remarks=remarks
            )
            attendance_records_created += 1
        
        return JsonResponse({
            'success': True,
            'message': f'Attendance marked successfully for {attendance_date}. {attendance_records_created} students processed.',
            'records_created': attendance_records_created,
            'date': date_str
        })
        
    except Teacher.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Teacher profile not found.'
        }, status=404)
    except TimetableEntry.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Timetable entry not found.'
        }, status=404)
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'An error occurred: {str(e)}'
        }, status=500)


@login_required
@user_passes_test(is_teacher)
def api_get_attendance_status(request, timetable_entry_id):
    """API endpoint to check attendance status for a specific period and date"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        timetable_entry = get_object_or_404(
            TimetableEntry, 
            id=timetable_entry_id, 
            teacher=teacher,
            is_active=True
        )
        
        date_str = request.GET.get('date')
        if not date_str:
            return JsonResponse({
                'success': False,
                'error': 'Date parameter is required.'
            }, status=400)
        
        try:
            attendance_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid date format. Use YYYY-MM-DD.'
            }, status=400)
        
        # Check if attendance exists
        existing_attendance = AttendanceRecord.objects.filter(
            timetable_entry=timetable_entry,
            date=attendance_date
        ).select_related('student__user')
        
        if existing_attendance.exists():
            # Return existing attendance data
            attendance_data = []
            for record in existing_attendance:
                attendance_data.append({
                    'student_id': record.student.id,
                    'student_name': record.student.user.get_full_name(),
                    'status': record.status,
                    'remarks': record.remarks,
                    'marked_at': record.created_at.isoformat()
                })
            
            return JsonResponse({
                'success': True,
                'already_taken': True,
                'date': date_str,
                'attendance_data': attendance_data,
                'message': f'Attendance already taken for {date_str}'
            })
        else:
            return JsonResponse({
                'success': True,
                'already_taken': False,
                'date': date_str,
                'message': f'No attendance taken for {date_str}'
            })
        
    except Teacher.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Teacher profile not found.'
        }, status=404)
    except TimetableEntry.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Timetable entry not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'An error occurred: {str(e)}'
        }, status=500)


@login_required
@user_passes_test(is_teacher)
def teacher_attendance_history(request):
    """Teacher view to see and edit all previous attendance records"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        
        # Get all timetable entries for this teacher
        timetable_entries = TimetableEntry.objects.filter(
            teacher=teacher,
            is_active=True
        ).select_related('course', 'section', 'time_slot')
        
        # Get all attendance records for this teacher
        attendance_records = AttendanceRecord.objects.filter(
            timetable_entry__teacher=teacher
        ).select_related(
            'student__user',
            'timetable_entry__course',
            'timetable_entry__section',
            'timetable_entry__time_slot'
        ).order_by('-date', 'timetable_entry__course__name', 'student__user__first_name')
        
        # Group attendance records by date and timetable entry
        attendance_by_date = {}
        for record in attendance_records:
            date_key = record.date.strftime('%Y-%m-%d')
            entry_key = f"{record.timetable_entry.id}"
            
            if date_key not in attendance_by_date:
                attendance_by_date[date_key] = {}
            
            if entry_key not in attendance_by_date[date_key]:
                attendance_by_date[date_key][entry_key] = {
                    'timetable_entry': record.timetable_entry,
                    'records': [],
                    'summary': {'present': 0, 'absent': 0, 'late': 0, 'excused': 0}
                }
            
            attendance_by_date[date_key][entry_key]['records'].append(record)
            attendance_by_date[date_key][entry_key]['summary'][record.status] += 1
        
        return render(request, 'core/teacher/attendance_history.html', {
            'teacher': teacher,
            'attendance_by_date': attendance_by_date,
            'timetable_entries': timetable_entries
        })
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_teacher)
def enhanced_update_marks(request):
    """
    View for the enhanced marks update page with semester/section selection.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        return render(request, 'core/teacher/enhanced_update_marks.html', {
            'teacher': teacher
        })
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')


@login_required 
@user_passes_test(is_teacher)
def upgraded_marks_dashboard(request):
    """
    View for the upgraded marks dashboard page.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        return render(request, 'core/teacher/upgraded_marks_dashboard.html', {
            'teacher': teacher
        })
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')


@login_required
@user_passes_test(is_teacher)
def view_single_test_marks(request):
    """
    View for displaying marks of a single test for a specific subject.
    Teachers can select a subject and test type to view all students' marks.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        return render(request, 'core/teacher/single_test_marks.html', {
            'teacher': teacher
        })
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')

        return redirect('dashboard')


@login_required
@user_passes_test(is_teacher)
def edit_attendance(request, timetable_entry_id, date):
    """Teacher view to edit attendance for a specific date and class"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        timetable_entry = get_object_or_404(
            TimetableEntry, 
            id=timetable_entry_id, 
            teacher=teacher,
            is_active=True
        )
        
        try:
            attendance_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, 'Invalid date format.')
            return redirect('teacher_attendance_history')
        
        # Get all students in the section (needed for both GET and POST)
        students = Student.objects.filter(section=timetable_entry.section)
        
        if request.method == 'POST':
            # Process attendance for each student
            for student in students:
                status = request.POST.get(f'status_{student.id}', 'absent')
                remarks = request.POST.get(f'remarks_{student.id}', '')
                
                # Update attendance record
                attendance_record, created = AttendanceRecord.objects.get_or_create(
                    timetable_entry=timetable_entry,
                    student=student,
                    date=attendance_date,
                    defaults={
                        'status': status,
                        'marked_by': request.user,
                        'remarks': remarks
                    }
                )
                if not created:
                    attendance_record.status = status
                    attendance_record.remarks = remarks
                    attendance_record.save()
            
            messages.success(request, 'Attendance updated successfully.')
            return redirect('teacher_attendance_history')
        
        return render(request, 'core/teacher/edit_attendance.html', {
            'teacher': teacher,
            'timetable_entry': timetable_entry,
            'date': date,
            'students': students
        })
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')
    except TimetableEntry.DoesNotExist:
        messages.error(request, 'Timetable entry not found.')
        return redirect('dashboard')
    except Exception as e:
        messages.error(request, f'Error updating attendance: {str(e)}')
        return redirect('teacher_attendance_history')


@login_required
@user_passes_test(is_teacher)
def api_create_assignment(request):
    """
    API endpoint for creating assignments
    POST /teacher/assignments/create
    {
      "teacher_id": 101,
      "course_id": 5,
      "section_id": 2,
      "title": "Assignment on Linear Equations",
      "description": "Solve the attached worksheet and submit before due date.",
      "file": "assignment1.pdf",
      "due_date": "2025-10-30"
    }
    """
    if request.method != 'POST':
        return JsonResponse({
            'success': False,
            'error': 'Only POST method is allowed.'
        }, status=405)
    
    try:
        # Parse JSON data
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            data = request.POST
        
        teacher_id = data.get('teacher_id')
        course_id = data.get('course_id')
        section_id = data.get('section_id')
        title = data.get('title')
        description = data.get('description')
        due_date = data.get('due_date')
        
        # Validate required fields
        if not all([teacher_id, course_id, title, description, due_date]):
            return JsonResponse({
                'success': False,
                'error': 'Missing required fields.'
            }, status=400)
        
        # Validate teacher
        teacher = get_object_or_404(Teacher, id=teacher_id, user=request.user)
        
        # Validate course
        course = get_object_or_404(Course, id=course_id, teacher=teacher)
        
        # Validate section if provided
        section = None
        if section_id:
            section = get_object_or_404(Section, id=section_id)
        
        # Parse due date
        try:
            due_date_obj = datetime.strptime(due_date, '%Y-%m-%d').date()
        except ValueError:
            return JsonResponse({
                'success': False,
                'error': 'Invalid date format. Use YYYY-MM-DD.'
            }, status=400)
        
        # Create assignment
        assignment = Assignment.objects.create(
            title=title,
            description=description,
            course=course,
            section=section,
            due_date=due_date_obj,
            total_marks=100  # Default value
        )
        
        # If section is specified, assign to all students in that section
        # Otherwise, assign to all students in the course
        if section:
            students = Student.objects.filter(section=section)
        else:
            students = course.students.all()
        
        # Create StudentAssignment records for each student
        student_assignments = []
        for student in students:
            student_assignments.append(StudentAssignment(
                assignment=assignment,
                student=student
            ))
        
        StudentAssignment.objects.bulk_create(student_assignments)
        
        return JsonResponse({
            'success': True,
            'message': f'Assignment "{title}" created successfully and assigned to {len(student_assignments)} students.',
            'assignment_id': assignment.id
        })
        
    except Teacher.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Teacher not found or unauthorized.'
        }, status=403)
    except Course.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Course not found.'
        }, status=404)
    except Section.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Section not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Error creating assignment: {str(e)}'
        }, status=500)


@login_required
@user_passes_test(is_student)
def api_get_student_assignments(request):
    """
    API endpoint for getting assignments for a student
    GET /student/assignments?student_id=
    Returns all assignments relevant to that student.
    """
    try:
        student_id = request.GET.get('student_id')
        
        # If student_id is not provided, use the logged-in student
        if not student_id:
            student = Student.objects.get(user=request.user)
        else:
            student = get_object_or_404(Student, id=student_id)
        
        # Validate that the student is the logged-in user (unless it's an admin)
        if student.user != request.user and not request.user.is_staff:
            return JsonResponse({
                'success': False,
                'error': 'Unauthorized access.'
            }, status=403)
        
        # Get assignments assigned to this student through StudentAssignment model
        student_assignments = StudentAssignment.objects.filter(student=student).select_related(
            'assignment__course', 'assignment__section'
        )
        
        # Get assignments directly assigned to the student's course
        course_assignments = Assignment.objects.filter(
            course__in=student.courses.all()
        ).select_related('course', 'section')
        
        # Combine both types of assignments
        all_assignments = list(student_assignments.values_list('assignment', flat=True)) + \
                         list(course_assignments.values_list('id', flat=True))
        
        # Get unique assignments
        assignments = Assignment.objects.filter(
            id__in=all_assignments
        ).select_related('course', 'section').order_by('-created_at')
        
        # Prepare assignment data
        assignments_data = []
        for assignment in assignments:
            # Check if student has submitted this assignment
            submission = AssignmentSubmission.objects.filter(
                assignment=assignment,
                student=student
            ).first()
            
            assignments_data.append({
                'id': assignment.id,
                'title': assignment.title,
                'description': assignment.description,
                'course': {
                    'id': assignment.course.id,
                    'name': assignment.course.name,
                    'code': assignment.course.code
                },
                'section': {
                    'id': assignment.section.id if assignment.section else None,
                    'name': assignment.section.name if assignment.section else None
                },
                'due_date': assignment.due_date.strftime('%Y-%m-%d'),
                'file_url': assignment.submission_file.url if assignment.submission_file else None,
                'created_at': assignment.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                'submitted': submission is not None,
                'submission_date': submission.submitted_at.strftime('%Y-%m-%d %H:%M:%S') if submission else None,
                'submission_file_url': submission.submission_file.url if submission and submission.submission_file else None
            })
        
        return JsonResponse({
            'success': True,
            'assignments': assignments_data,
            'count': len(assignments_data)
        })
        
    except Student.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Student not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Error retrieving assignments: {str(e)}'
        }, status=500)


@login_required
@user_passes_test(is_teacher)
def api_get_assignments_by_course(request):
    """API endpoint to fetch assignments for a specific course"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        course_id = request.GET.get('course_id')
        
        if not course_id:
            return JsonResponse({
                'success': False,
                'error': 'Course ID is required.'
            }, status=400)
        
        # Validate that the teacher teaches this course
        course = get_object_or_404(Course, id=course_id, teacher=teacher)
        
        # Get assignments for this course
        assignments = Assignment.objects.filter(course=course).order_by('-created_at')
        
        # Prepare assignment data
        assignments_data = []
        for assignment in assignments:
            assignments_data.append({
                'id': assignment.id,
                'title': assignment.title,
                'description': assignment.description,
                'due_date': assignment.due_date.strftime('%Y-%m-%d'),
                'total_marks': float(assignment.total_marks),
                'created_at': assignment.created_at.strftime('%Y-%m-%d %H:%M:%S')
            })
        
        return JsonResponse({
            'success': True,
            'assignments': assignments_data,
            'count': len(assignments_data)
        })
        
    except Teacher.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Teacher not found.'
        }, status=404)
    except Course.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Course not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Error retrieving assignments: {str(e)}'
        }, status=500)


@login_required
@user_passes_test(is_teacher)
def delete_attendance(request, timetable_entry_id, date):
    """Teacher view to delete attendance for a specific date and class"""
    try:
        teacher = Teacher.objects.get(user=request.user)
        timetable_entry = get_object_or_404(
            TimetableEntry, 
            id=timetable_entry_id, 
            teacher=teacher,
            is_active=True
        )
        
        try:
            attendance_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, 'Invalid date format.')
            return redirect('teacher_attendance_history')
        
        if request.method == 'POST':
            # Delete all attendance records for this date and timetable entry
            deleted_records = AttendanceRecord.objects.filter(
                timetable_entry=timetable_entry,
                date=attendance_date
            ).delete()
            
            if deleted_records[0] > 0:
                messages.success(request, f'Attendance for {attendance_date.strftime("%B %d, %Y")} has been deleted successfully. {deleted_records[0]} records removed.')
            else:
                messages.warning(request, 'No attendance records found for the selected date.')
            
            return redirect('teacher_attendance_history')
        
        # Get existing attendance records for confirmation
        existing_attendance = AttendanceRecord.objects.filter(
            timetable_entry=timetable_entry,
            date=attendance_date
        ).select_related('student__user')
        
        if not existing_attendance.exists():
            messages.warning(request, 'No attendance records found for the selected date.')
            return redirect('teacher_attendance_history')
        
        return render(request, 'core/teacher/delete_attendance.html', {
            'timetable_entry': timetable_entry,
            'attendance_date': attendance_date,
            'attendance_records': existing_attendance,
            'date_str': date
        })
        
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')

@login_required
@user_passes_test(is_teacher)
def get_teacher_classes(request):
    """
    API endpoint to fetch classes/sections assigned to the logged-in teacher.
    Returns JSON data with semester, section, and course information.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        
        # Get timetable entries for this teacher to determine classes/sections
        timetable_entries = TimetableEntry.objects.filter(
            teacher=teacher,
            is_active=True
        ).select_related(
            'section', 
            'course', 
            'section__department'
        ).distinct()
        
        # Group by semester and section
        classes_data = []
        seen_combinations = set()
        
        for entry in timetable_entries:
            combination_key = (entry.section.semester, entry.section.id)
            if combination_key not in seen_combinations:
                classes_data.append({
                    'semester': entry.section.semester,
                    'section_id': entry.section.id,
                    'section_name': entry.section.name,
                    'department_name': entry.section.department.name,
                    'academic_year': entry.section.academic_year
                })
                seen_combinations.add(combination_key)
        
        # Sort by semester and section name
        classes_data.sort(key=lambda x: (x['semester'], x['section_name']))
        
        return JsonResponse({
            'status': 'success',
            'classes': classes_data
        })
    except Teacher.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': 'Teacher profile not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=500)

@login_required
@user_passes_test(is_teacher)
def get_all_courses_for_teacher(request):
    """
    API endpoint to fetch all courses taught by the teacher.
    Returns JSON data with course information.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        
        # Get all courses taught by this teacher through timetable entries
        timetable_entries = TimetableEntry.objects.filter(
            teacher=teacher,
            is_active=True
        ).select_related('course')
        
        courses_data = []
        seen_courses = set()
        for entry in timetable_entries:
            if entry.course.id not in seen_courses:
                courses_data.append({
                    'id': entry.course.id,
                    'name': entry.course.name,
                    'code': entry.course.code,
                    'semester': entry.course.semester
                })
                seen_courses.add(entry.course.id)
        
        # Sort courses by name
        courses_data.sort(key=lambda x: x['name'])
        
        return JsonResponse({
            'status': 'success',
            'courses': courses_data
        })
    except Teacher.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': 'Teacher profile not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=500)

@login_required
@user_passes_test(is_teacher)
def get_courses_for_class(request):
    """
    API endpoint to fetch courses taught by the teacher for a specific section.
    Takes section_id as parameter.
    Returns JSON data with course information.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        section_id = request.GET.get('section_id')
        
        if not section_id:
            return JsonResponse({
                'status': 'error',
                'message': 'Section ID is required.'
            }, status=400)
        
        # Get the section
        section = get_object_or_404(Section, id=section_id)
        
        # Get courses taught by this teacher for this section (from timetable entries)
        timetable_entries = TimetableEntry.objects.filter(
            teacher=teacher,
            section=section,
            is_active=True
        ).select_related('course')
        
        courses_data = []
        seen_courses = set()
        for entry in timetable_entries:
            if entry.course.id not in seen_courses:
                courses_data.append({
                    'id': entry.course.id,
                    'name': entry.course.name,
                    'code': entry.course.code,
                    'semester': entry.course.semester
                })
                seen_courses.add(entry.course.id)
        
        return JsonResponse({
            'status': 'success',
            'courses': courses_data
        })
    except Teacher.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': 'Teacher profile not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=500)

@login_required
@user_passes_test(is_teacher)
def get_students_for_course(request):
    """
    API endpoint to fetch students enrolled in a specific course.
    Takes course_id as parameter.
    Returns JSON data with student information and existing marks.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        course_id = request.GET.get('course_id')
        
        # Debug logging
        print(f"DEBUG: course_id={course_id}")
        
        if not course_id:
            print("DEBUG: Missing course_id")
            return JsonResponse({
                'status': 'error',
                'message': 'Course ID is required.'
            }, status=400)
        
        # Validate that teacher teaches this course through timetable entries
        timetable_entries = TimetableEntry.objects.filter(
            course_id=course_id,
            teacher=teacher,
            is_active=True
        ).select_related('course')
        
        print(f"DEBUG: Found {timetable_entries.count()} timetable entries for course {course_id}")
        
        if not timetable_entries.exists():
            print(f"DEBUG: No timetable entries found for course {course_id}, teacher {teacher.id}")
            return JsonResponse({
                'status': 'error',
                'message': 'You are not assigned to teach this course.'
            }, status=403)
        
        # Get the course from the first timetable entry
        course = timetable_entries.first().course
        
        # Get all students enrolled in this course through any section
        # First get all sections that teach this course
        sections = [entry.section for entry in timetable_entries]
        section_ids = [section.id for section in sections]
        
        # Get students in all these sections
        students = Student.objects.filter(
            section_id__in=section_ids
        ).select_related('user', 'section').order_by('user__first_name', 'user__last_name')
        
        print(f"DEBUG: Found {students.count()} students in course {course_id}")
        
        # Get existing marks for these students in this course
        student_ids = [student.id for student in students]
        existing_marks = EnhancedMarks.objects.filter(
            student_id__in=student_ids,
            course_id=course_id
        ).select_related('student')
        
        print(f"DEBUG: Found {existing_marks.count()} existing marks for course {course_id}")
        
        # Create a dictionary for quick lookup of existing marks
        marks_dict = {mark.student_id: mark for mark in existing_marks}
        
        students_data = []
        for student in students:
            # Get existing marks for this student if they exist
            student_marks = marks_dict.get(student.id)
            
            students_data.append({
                'id': student.id,
                'usn': student.usn,
                'name': student.user.get_full_name(),
                'email': student.user.email,
                'section': student.section.name if student.section else 'N/A',
                'existing_marks': {
                    'internal_assessment_1': float(student_marks.internal_assessment_1) if student_marks and student_marks.internal_assessment_1 is not None else None,
                    'internal_assessment_2': float(student_marks.internal_assessment_2) if student_marks and student_marks.internal_assessment_2 is not None else None,
                    'internal_assessment_3': float(student_marks.internal_assessment_3) if student_marks and student_marks.internal_assessment_3 is not None else None,
                    'semester_end_exam': float(student_marks.semester_end_exam) if student_marks and student_marks.semester_end_exam is not None else None,
                    'internal_practical': float(student_marks.internal_practical) if student_marks and student_marks.internal_practical is not None else None,
                    'external_practical': float(student_marks.external_practical) if student_marks and student_marks.external_practical is not None else None,
                    'assignment': float(student_marks.assignment) if student_marks and student_marks.assignment is not None else None,
                    'quiz': float(student_marks.quiz) if student_marks and student_marks.quiz is not None else None
                } if student_marks else {}
            })
        
        return JsonResponse({
            'status': 'success',
            'students': students_data
        })
    except Teacher.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': 'Teacher profile not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=500)

@login_required
@user_passes_test(is_teacher)
def update_enhanced_marks(request):
    """
    API endpoint to update enhanced student marks with multiple assessment components.
    Expects POST data with student marks information.
    """
    if request.method != 'POST':
        return JsonResponse({
            'status': 'error',
            'message': 'Only POST requests allowed.'
        }, status=405)
    
    try:
        teacher = Teacher.objects.get(user=request.user)
        data = json.loads(request.body)
        
        course_id = data.get('course_id')
        students_data = data.get('students', [])
        
        if not course_id or not students_data:
            return JsonResponse({
                'status': 'error',
                'message': 'Missing required parameters.'
            }, status=400)
        
        # Validate that teacher teaches this course through timetable entries
        timetable_entries = TimetableEntry.objects.filter(
            course_id=course_id,
            teacher=teacher,
            is_active=True
        )
        
        if not timetable_entries.exists():
            return JsonResponse({
                'status': 'error',
                'message': 'You are not assigned to teach this course.'
            }, status=403)
        
        # Get the course from the first timetable entry
        course = timetable_entries.first().course
        
        # Update marks for each student
        updated_count = 0
        for student_entry in students_data:
            student_id = student_entry.get('student_id')
            if not student_id:
                continue
                
            # Get student
            student = get_object_or_404(Student, id=student_id)
            
            # Get or create enhanced marks record with correct max marks
            enhanced_marks, created = EnhancedMarks.objects.update_or_create(
                student=student,
                course=course,
                teacher=teacher,
                defaults={
                    'internal_assessment_1': student_entry.get('internal_assessment_1'),
                    'internal_assessment_2': student_entry.get('internal_assessment_2'),
                    'internal_assessment_3': student_entry.get('internal_assessment_3'),
                    'semester_end_exam': student_entry.get('semester_end_exam'),
                    'internal_practical': student_entry.get('internal_practical'),
                    'external_practical': student_entry.get('external_practical'),
                    'assignment': student_entry.get('assignment'),
                    'quiz': student_entry.get('quiz'),
                    'ia1_max_marks': 25,  # Updated as per requirements
                    'ia2_max_marks': 25,  # Updated as per requirements
                    'ia3_max_marks': 25,  # Updated as per requirements
                    'semester_end_max_marks': 50,  # Updated as per requirements
                    'internal_practical_max_marks': 50,  # Updated as per requirements
                    'external_practical_max_marks': 50,  # Updated as per requirements
                    'assignment_max_marks': 10,  # Updated as per requirements
                    'quiz_max_marks': 15,  # Updated as per requirements
                    'updated_by': request.user
                }
            )
            updated_count += 1
        
        return JsonResponse({
            'status': 'success',
            'message': f'Successfully updated marks for {updated_count} students.',
            'updated_count': updated_count
        })
    except Teacher.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': 'Teacher profile not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=500)

@login_required
@user_passes_test(is_teacher)
def get_subject_marks(request):
    """
    API endpoint to fetch all marks for a specific subject/course.
    Takes course_id as parameter.
    Returns JSON data with marks for all students in that course.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        course_id = request.GET.get('course_id')
        
        if not course_id:
            return JsonResponse({
                'status': 'error',
                'message': 'Course ID is required.'
            }, status=400)
        
        # Validate that teacher teaches this course through timetable entries
        timetable_entries = TimetableEntry.objects.filter(
            course_id=course_id,
            teacher=teacher,
            is_active=True
        )
        
        if not timetable_entries.exists():
            return JsonResponse({
                'status': 'error',
                'message': 'You are not assigned to teach this course.'
            }, status=403)
        
        # Get the course from the first timetable entry
        course = timetable_entries.first().course
        
        # Get enhanced marks for this course
        marks_records = EnhancedMarks.objects.filter(
            course=course
        ).select_related('student__user')
        
        marks_data = []
        for record in marks_records:
            marks_data.append({
                'student_id': record.student.id,
                'student_name': record.student.user.get_full_name(),
                'student_usn': record.student.usn,
                'internal_assessment_1': float(record.internal_assessment_1) if record.internal_assessment_1 else None,
                'internal_assessment_2': float(record.internal_assessment_2) if record.internal_assessment_2 else None,
                'internal_assessment_3': float(record.internal_assessment_3) if record.internal_assessment_3 else None,
                'semester_end_exam': float(record.semester_end_exam) if record.semester_end_exam else None,
                'internal_practical': float(record.internal_practical) if record.internal_practical else None,
                'external_practical': float(record.external_practical) if record.external_practical else None,
                'assignment': float(record.assignment) if record.assignment else None,
                'quiz': float(record.quiz) if record.quiz else None,
                'total_marks': float(record.get_total_marks()),
                'max_total_marks': float(record.get_max_total_marks()),
                'percentage': float((record.get_total_marks() / record.get_max_total_marks()) * 100) if record.get_max_total_marks() > 0 else 0
            })
        
        return JsonResponse({
            'status': 'success',
            'course_name': course.name,
            'course_code': course.code,
            'marks': marks_data
        })
    except Teacher.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': 'Teacher profile not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=500)

@login_required
@user_passes_test(is_teacher)
def get_all_marks(request):
    """
    API endpoint to fetch all marks for all subjects handled by the teacher.
    Returns JSON data with marks for all students in all courses.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        
        # Get all enhanced marks for this teacher
        marks_records = EnhancedMarks.objects.filter(
            teacher=teacher
        ).select_related('student__user', 'course')
        
        # Group by course
        courses_data = {}
        for record in marks_records:
            course_key = f"{record.course.id}_{record.course.name}"
            if course_key not in courses_data:
                courses_data[course_key] = {
                    'course_id': record.course.id,
                    'course_name': record.course.name,
                    'course_code': record.course.code,
                    'students': []
                }
            
            courses_data[course_key]['students'].append({
                'student_id': record.student.id,
                'student_name': record.student.user.get_full_name(),
                'student_usn': record.student.usn,
                'internal_assessment_1': float(record.internal_assessment_1) if record.internal_assessment_1 else None,
                'internal_assessment_2': float(record.internal_assessment_2) if record.internal_assessment_2 else None,
                'internal_assessment_3': float(record.internal_assessment_3) if record.internal_assessment_3 else None,
                'semester_end_exam': float(record.semester_end_exam) if record.semester_end_exam else None,
                'internal_practical': float(record.internal_practical) if record.internal_practical else None,
                'external_practical': float(record.external_practical) if record.external_practical else None,
                'assignment': float(record.assignment) if record.assignment else None,
                'quiz': float(record.quiz) if record.quiz else None,
                'total_marks': float(record.get_total_marks()),
                'max_total_marks': float(record.get_max_total_marks()),
                'percentage': float((record.get_total_marks() / record.get_max_total_marks()) * 100) if record.get_max_total_marks() > 0 else 0
            })
        
        return JsonResponse({
            'status': 'success',
            'courses': list(courses_data.values())
        })
    except Teacher.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': 'Teacher profile not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=500)

@login_required
@user_passes_test(is_teacher)
def export_subject_marks(request):
    """
    API endpoint to export subject marks as Excel file.
    Takes course_id as parameter.
    Returns Excel file download.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        course_id = request.GET.get('course_id')
        
        if not course_id:
            messages.error(request, 'Course ID is required.')
            return redirect('enhanced_marks_dashboard')
        
        # Validate that teacher teaches this course through timetable entries
        timetable_entries = TimetableEntry.objects.filter(
            course_id=course_id,
            teacher=teacher,
            is_active=True
        )
        
        if not timetable_entries.exists():
            messages.error(request, 'You are not assigned to teach this course.')
            return redirect('enhanced_marks_dashboard')
        
        # Get the course from the first timetable entry
        course = timetable_entries.first().course
        
        # Get enhanced marks for this course
        marks_records = EnhancedMarks.objects.filter(
            course=course
        ).select_related('student__user')
        
        # Create Excel workbook
        wb = Workbook()
        ws = wb.active
        ws.title = f"{course.name} Marks"
        
        # Add metadata
        ws['A1'] = f"Course: {course.name} ({course.code})"
        ws['A2'] = f"Teacher: {teacher.get_full_name()}"
        ws['A3'] = f"Export Date: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ws['A4'] = ""
        
        # Add headers
        headers = [
            'Student ID', 'Student Name', 'USN', 'Section',
            'Internal Assessment 1', 'Internal Assessment 2', 'Internal Assessment 3',
            'Semester End Exam', 'Internal Practical', 'External Practical',
            'Assignment', 'Quiz', 'Total Marks', 'Max Total Marks', 'Percentage'
        ]
        
        # Write headers
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=5, column=col, value=header)
            cell.font = Font(bold=True)
        
        # Write data
        row = 6
        for record in marks_records:
            ws.cell(row=row, column=1, value=record.student.id)
            ws.cell(row=row, column=2, value=record.student.user.get_full_name())
            ws.cell(row=row, column=3, value=record.student.usn)
            ws.cell(row=row, column=4, value=record.student.section.name if record.student.section else 'N/A')
            ws.cell(row=row, column=5, value=float(record.internal_assessment_1) if record.internal_assessment_1 else None)
            ws.cell(row=row, column=6, value=float(record.internal_assessment_2) if record.internal_assessment_2 else None)
            ws.cell(row=row, column=7, value=float(record.internal_assessment_3) if record.internal_assessment_3 else None)
            ws.cell(row=row, column=8, value=float(record.semester_end_exam) if record.semester_end_exam else None)
            ws.cell(row=row, column=9, value=float(record.internal_practical) if record.internal_practical else None)
            ws.cell(row=row, column=10, value=float(record.external_practical) if record.external_practical else None)
            ws.cell(row=row, column=11, value=float(record.assignment) if record.assignment else None)
            ws.cell(row=row, column=12, value=float(record.quiz) if record.quiz else None)
            ws.cell(row=row, column=13, value=float(record.get_total_marks()))
            ws.cell(row=row, column=14, value=float(record.get_max_total_marks()))
            ws.cell(row=row, column=15, value=float((record.get_total_marks() / record.get_max_total_marks()) * 100) if record.get_max_total_marks() > 0 else 0)
            row += 1
        
        # Adjust column widths
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = (max_length + 2)
            ws.column_dimensions[column_letter].width = min(adjusted_width, 50)
        
        # Create response
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename={course.code}_marks.xlsx'
        
        # Save workbook to response
        wb.save(response)
        return response
        
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('enhanced_marks_dashboard')
    except Exception as e:
        messages.error(request, f'Error exporting marks: {str(e)}')
        return redirect('enhanced_marks_dashboard')

@login_required
@user_passes_test(is_teacher)
def export_all_marks(request):
    """
    API endpoint to export all marks as consolidated Excel file.
    Returns Excel file download with all subjects.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        
        # Get all enhanced marks for this teacher
        marks_records = EnhancedMarks.objects.filter(
            teacher=teacher
        ).select_related('student__user', 'course')
        
        # Group by course
        courses_data = {}
        for record in marks_records:
            course_key = record.course.id
            if course_key not in courses_data:
                courses_data[course_key] = {
                    'course': record.course,
                    'records': []
                }
            courses_data[course_key]['records'].append(record)
        
        # Create Excel workbook
        wb = Workbook()
        
        # Remove default sheet
        wb.remove(wb.active)
        
        # Create a sheet for each course
        for course_data in courses_data.values():
            course = course_data['course']
            records = course_data['records']
            
            # Create sheet
            ws = wb.create_sheet(title=course.code[:31])  # Excel sheet names limited to 31 characters
            
            # Add metadata
            ws['A1'] = f"Course: {course.name} ({course.code})"
            ws['A2'] = f"Teacher: {teacher.get_full_name()}"
            ws['A3'] = f"Export Date: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}"
            ws['A4'] = ""
            
            # Add headers
            headers = [
                'Student ID', 'Student Name', 'USN', 'Section',
                'Internal Assessment 1', 'Internal Assessment 2', 'Internal Assessment 3',
                'Semester End Exam', 'Internal Practical', 'External Practical',
                'Assignment', 'Quiz', 'Total Marks', 'Max Total Marks', 'Percentage'
            ]
            
            # Write headers
            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=5, column=col, value=header)
                cell.font = Font(bold=True)
            
            # Write data
            row = 6
            for record in records:
                ws.cell(row=row, column=1, value=record.student.id)
                ws.cell(row=row, column=2, value=record.student.user.get_full_name())
                ws.cell(row=row, column=3, value=record.student.usn)
                ws.cell(row=row, column=4, value=record.student.section.name if record.student.section else 'N/A')
                ws.cell(row=row, column=5, value=float(record.internal_assessment_1) if record.internal_assessment_1 else None)
                ws.cell(row=row, column=6, value=float(record.internal_assessment_2) if record.internal_assessment_2 else None)
                ws.cell(row=row, column=7, value=float(record.internal_assessment_3) if record.internal_assessment_3 else None)
                ws.cell(row=row, column=8, value=float(record.semester_end_exam) if record.semester_end_exam else None)
                ws.cell(row=row, column=9, value=float(record.internal_practical) if record.internal_practical else None)
                ws.cell(row=row, column=10, value=float(record.external_practical) if record.external_practical else None)
                ws.cell(row=row, column=11, value=float(record.assignment) if record.assignment else None)
                ws.cell(row=row, column=12, value=float(record.quiz) if record.quiz else None)
                ws.cell(row=row, column=13, value=float(record.get_total_marks()))
                ws.cell(row=row, column=14, value=float(record.get_max_total_marks()))
                ws.cell(row=row, column=15, value=float((record.get_total_marks() / record.get_max_total_marks()) * 100) if record.get_max_total_marks() > 0 else 0)
                row += 1
            
            # Adjust column widths
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = (max_length + 2)
                ws.column_dimensions[column_letter].width = min(adjusted_width, 50)
        
        # Create summary sheet
        if courses_data:
            summary_ws = wb.create_sheet(title="Summary", index=0)
            summary_ws['A1'] = "Marks Summary"
            summary_ws['A2'] = f"Teacher: {teacher.get_full_name()}"
            summary_ws['A3'] = f"Export Date: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}"
            summary_ws['A4'] = ""
            
            # Add headers
            headers = ['Course Name', 'Course Code', 'Total Students']
            
            # Write headers
            for col, header in enumerate(headers, 1):
                cell = summary_ws.cell(row=5, column=col, value=header)
                cell.font = Font(bold=True)
            
            # Write data
            row = 6
            for course_data in courses_data.values():
                course = course_data['course']
                records = course_data['records']
                summary_ws.cell(row=row, column=1, value=course.name)
                summary_ws.cell(row=row, column=2, value=course.code)
                summary_ws.cell(row=row, column=3, value=len(records))
                row += 1
            
            # Adjust column widths
            for column in summary_ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = (max_length + 2)
                summary_ws.column_dimensions[column_letter].width = min(adjusted_width, 50)
        
        # Create response
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename=all_marks.xlsx'
        
        # Save workbook to response
        wb.save(response)
        return response
        
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('enhanced_marks_dashboard')
    except Exception as e:
        messages.error(request, f'Error exporting marks: {str(e)}')
        return redirect('enhanced_marks_dashboard')

@login_required
@user_passes_test(is_teacher)
def get_test_marks(request):
    """
    API endpoint to fetch marks for selected class + subject + test.
    Takes class_id, course_id, and test_type as parameters.
    Returns JSON data with marks for students in that selected class and subject, for the chosen test type.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        class_id = request.GET.get('class_id')
        course_id = request.GET.get('course_id')
        test_type = request.GET.get('test_type')
        
        if not all([class_id, course_id, test_type]):
            return JsonResponse({
                'status': 'error',
                'message': 'Class ID, Course ID, and Test Type are required.'
            }, status=400)
        
        # Validate that teacher teaches this class (section)
        timetable_entries_for_class = TimetableEntry.objects.filter(
            section_id=class_id,
            teacher=teacher,
            is_active=True
        )
        
        if not timetable_entries_for_class.exists():
            return JsonResponse({
                'status': 'error',
                'message': 'You are not assigned to teach this class.'
            }, status=403)
        
        # Get the section from the first timetable entry
        section = timetable_entries_for_class.first().section
        
        # Validate that teacher teaches this course
        timetable_entries_for_course = TimetableEntry.objects.filter(
            course_id=course_id,
            teacher=teacher,
            is_active=True
        )
        
        if not timetable_entries_for_course.exists():
            return JsonResponse({
                'status': 'error',
                'message': 'You are not assigned to teach this course.'
            }, status=403)
        
        # Get the course from the first timetable entry
        course = timetable_entries_for_course.first().course
        
        # Validate test type
        valid_test_types = [
            'internal_assessment_1', 'internal_assessment_2', 'internal_assessment_3',
            'semester_end_exam', 'internal_practical', 'external_practical',
            'assignment', 'quiz'
        ]
        
        if test_type not in valid_test_types:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid test type.'
            }, status=400)
        
        # Get all students enrolled in this course through any section
        # First get all sections that teach this course
        sections = [entry.section for entry in timetable_entries_for_course]
        section_ids = [section.id for section in sections]
        
        # Get students in all these sections
        students = Student.objects.filter(
            section_id__in=section_ids
        )
        
        # Get enhanced marks for these students in this course
        marks_records = EnhancedMarks.objects.filter(
            student__in=students,
            course=course
        ).select_related('student__user')
        
        # Prepare data based on test type
        marks_data = []
        for record in marks_records:
            marks_value = getattr(record, test_type)
            max_marks_attr = f"{test_type.replace('internal_', '').replace('external_', '')}_max_marks"
            if test_type.startswith('internal_') and not test_type.endswith('_practical'):
                max_marks_attr = f"ia{test_type[-1]}_max_marks"
            elif test_type.startswith('external_'):
                max_marks_attr = "external_practical_max_marks"
            elif test_type == 'semester_end_exam':
                max_marks_attr = "semester_end_max_marks"
            
            max_marks = getattr(record, max_marks_attr, 100)
            
            marks_data.append({
                'student_id': record.student.id,
                'student_name': record.student.user.get_full_name(),
                'student_usn': record.student.usn,
                'section': record.student.section.name if record.student.section else 'N/A',
                'marks': float(marks_value) if marks_value is not None else None,
                'max_marks': float(max_marks) if max_marks is not None else 100
            })
        
        return JsonResponse({
            'status': 'success',
            'class_name': f"Sem {section.semester} - Section {section.name}",
            'course_name': f"{course.name} ({course.code})",
            'test_type': test_type.replace('_', ' ').title(),
            'marks': marks_data
        })
    except Teacher.DoesNotExist:
        return JsonResponse({
            'status': 'error',
            'message': 'Teacher profile not found.'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=500)

@login_required
@user_passes_test(is_teacher)
def export_test_marks(request):
    """
    API endpoint to export marks for selected class + subject + test.
    Takes class_id, course_id, and test_type as parameters.
    Returns Excel file download.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        class_id = request.GET.get('class_id')
        course_id = request.GET.get('course_id')
        test_type = request.GET.get('test_type')
        
        if not all([class_id, course_id, test_type]):
            messages.error(request, 'Class ID, Course ID, and Test Type are required.')
            return redirect('enhanced_marks_dashboard')
        
        # Validate that teacher teaches this class (section)
        timetable_entries_for_class = TimetableEntry.objects.filter(
            section_id=class_id,
            teacher=teacher,
            is_active=True
        )
        
        if not timetable_entries_for_class.exists():
            messages.error(request, 'You are not assigned to teach this class.')
            return redirect('enhanced_marks_dashboard')
        
        # Get the section from the first timetable entry
        section = timetable_entries_for_class.first().section
        
        # Validate that teacher teaches this course
        timetable_entries_for_course = TimetableEntry.objects.filter(
            course_id=course_id,
            teacher=teacher,
            is_active=True
        )
        
        if not timetable_entries_for_course.exists():
            messages.error(request, 'You are not assigned to teach this course.')
            return redirect('enhanced_marks_dashboard')
        
        # Get the course from the first timetable entry
        course = timetable_entries_for_course.first().course
        
        # Validate test type
        valid_test_types = [
            'internal_assessment_1', 'internal_assessment_2', 'internal_assessment_3',
            'semester_end_exam', 'internal_practical', 'external_practical',
            'assignment', 'quiz'
        ]
        
        if test_type not in valid_test_types:
            messages.error(request, 'Invalid test type.')
            return redirect('enhanced_marks_dashboard')
        
        # Get all students enrolled in this course through any section
        # First get all sections that teach this course
        sections = [entry.section for entry in timetable_entries_for_course]
        section_ids = [section.id for section in sections]
        
        # Get students in all these sections
        students = Student.objects.filter(
            section_id__in=section_ids
        )
        
        # Get enhanced marks for these students in this course
        marks_records = EnhancedMarks.objects.filter(
            student__in=students,
            course=course
        ).select_related('student__user')
        
        # Prepare data based on test type
        marks_data = []
        for record in marks_records:
            marks_value = getattr(record, test_type)
            max_marks_attr = f"{test_type.replace('internal_', '').replace('external_', '')}_max_marks"
            if test_type.startswith('internal_') and not test_type.endswith('_practical'):
                max_marks_attr = f"ia{test_type[-1]}_max_marks"
            elif test_type.startswith('external_'):
                max_marks_attr = "external_practical_max_marks"
            elif test_type == 'semester_end_exam':
                max_marks_attr = "semester_end_max_marks"
            
            max_marks = getattr(record, max_marks_attr, 100)
            
            percentage = (marks_value / max_marks * 100) if marks_value is not None and max_marks > 0 else 0
            
            marks_data.append({
                'student_id': record.student.id,
                'student_name': record.student.user.get_full_name(),
                'student_usn': record.student.usn,
                'section': record.student.section.name if record.student.section else 'N/A',
                'marks': float(marks_value) if marks_value is not None else None,
                'max_marks': float(max_marks) if max_marks is not None else 100,
                'percentage': round(percentage, 2) if percentage > 0 else 0
            })
        
        # Create Excel workbook
        wb = Workbook()
        ws = wb.active
        ws.title = f"{course.code} {test_type.replace('_', ' ').title()} Marks"
        
        # Add metadata
        ws['A1'] = f"Teacher: {teacher.get_full_name()}"
        ws['A2'] = f"Course: {course.name} ({course.code})"
        ws['A3'] = f"Class: Sem {section.semester} - Section {section.name}"
        ws['A4'] = f"Test Type: {test_type.replace('_', ' ').title()}"
        ws['A5'] = f"Export Date: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ws['A6'] = ""
        
        # Add headers
        headers = ['Student ID', 'Student Name', 'USN', 'Section', 'Marks Obtained', 'Maximum Marks', 'Percentage']
        
        # Write headers
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=7, column=col, value=header)
            cell.font = Font(bold=True)
        
        # Write data
        row = 8
        for record in marks_data:
            ws.cell(row=row, column=1, value=record['student_id'])
            ws.cell(row=row, column=2, value=record['student_name'])
            ws.cell(row=row, column=3, value=record['student_usn'])
            ws.cell(row=row, column=4, value=record['section'])
            ws.cell(row=row, column=5, value=record['marks'])
            ws.cell(row=row, column=6, value=record['max_marks'])
            ws.cell(row=row, column=7, value=record['percentage'])
            row += 1
        
        # Adjust column widths
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = (max_length + 2)
            ws.column_dimensions[column_letter].width = min(adjusted_width, 50)
        
        # Create response
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename={course.code}_{test_type}_marks.xlsx'
        
        # Save workbook to response
        wb.save(response)
        return response
        
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('enhanced_marks_dashboard')
    except Exception as e:
        messages.error(request, f'Error exporting marks: {str(e)}')
        return redirect('enhanced_marks_dashboard')



@login_required
@user_passes_test(is_teacher)
def enhanced_marks_dashboard(request):
    """
    View for the enhanced marks dashboard page.
    """
    try:
        teacher = Teacher.objects.get(user=request.user)
        return render(request, 'core/teacher/enhanced_marks_dashboard.html', {
            'teacher': teacher
        })
    except Teacher.DoesNotExist:
        messages.error(request, 'Teacher profile not found.')
        return redirect('dashboard')
