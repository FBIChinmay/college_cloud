from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from django.core.exceptions import ValidationError

class User(AbstractUser):
    USER_TYPE_CHOICES = (
        ('student', 'Student'),
        ('teacher', 'Teacher'),
        ('hod', 'HOD'),
        ('principal', 'Principal'),
    )
    
    user_type = models.CharField(max_length=20, choices=USER_TYPE_CHOICES)
    phone_number = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    department = models.ForeignKey('Department', on_delete=models.SET_NULL, null=True, related_name='users')
    email = models.EmailField(unique=True)
    joining_date = models.DateField(null=True, blank=True)
    qualification = models.CharField(max_length=100, blank=True)
    experience = models.IntegerField(default=0)

    def clean(self):
        if self.user_type == 'hod' and self.department:
            # Check if department already has an HOD
            existing_hod = User.objects.filter(
                user_type='hod',
                department=self.department
            ).exclude(id=self.id).first()
            if existing_hod:
                raise ValidationError(f'Department {self.department.name} already has an HOD')

class Department(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10, unique=True)
    hod_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='managed_department')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"

class Section(models.Model):
    name = models.CharField(max_length=10)  # e.g., 'A', 'B', 'C'
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='sections')
    semester = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(8)])
    academic_year = models.CharField(max_length=9)  # e.g., '2024-2025'
    capacity = models.IntegerField(default=60, validators=[MinValueValidator(1), MaxValueValidator(200)])
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_sections')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['department__name', 'semester', 'name']
        unique_together = ['department', 'semester', 'name', 'academic_year']
        verbose_name = 'Section'
        verbose_name_plural = 'Sections'

    def __str__(self):
        return f"{self.department.name} - Sem {self.semester} - Section {self.name} ({self.academic_year})"

    def get_student_count(self):
        """Get the current number of students in this section."""
        return self.students.count()

    def get_available_capacity(self):
        """Get the available capacity in this section."""
        return self.capacity - self.get_student_count()

    def is_full(self):
        """Check if the section is full."""
        return self.get_student_count() >= self.capacity

    def clean(self):
        """Validate section data."""
        if self.capacity <= 0:
            raise ValidationError('Capacity must be greater than 0')
        
        # Check if section name is valid (single letter A-Z)
        if not self.name.isalpha() or len(self.name) != 1:
            raise ValidationError('Section name must be a single letter (A-Z)')
        
        # Check academic year format (YYYY-YYYY)
        if not self.academic_year or len(self.academic_year) != 9 or self.academic_year[4] != '-':
            raise ValidationError('Academic year must be in format YYYY-YYYY')

class Teacher(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='teacher', null=True, blank=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='teachers')
    name = models.CharField(max_length=100, null=True, blank=True)
    qualification = models.CharField(max_length=100)
    experience = models.IntegerField(default=0)
    specialization = models.CharField(max_length=100)
    joining_date = models.DateField()
    email = models.EmailField(unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        if self.name:
            return f"{self.name} - {self.department.name}"
        return f"{self.user.get_full_name() if self.user else 'Unnamed'} - {self.department.name}"

    def get_full_name(self):
        return self.name if self.name else (self.user.get_full_name() if self.user else 'Unnamed')

    def create_user_account(self):
        """Create a user account for the teacher."""
        if not self.user:
            # Generate username from email
            username = self.email.split('@')[0]
            # Generate temporary password (first 8 characters of email)
            temp_password = self.email[:8]
            
            # Create user account
            user = User.objects.create_user(
                username=username,
                password=temp_password,
                email=self.email,
                user_type='teacher',
                department=self.department
            )
            
            self.user = user
            self.save()
            
            return username, temp_password
        return None, None

class Student(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student')
    usn = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='students')
    section = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True, related_name='students')
    current_semester = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(8)])
    admission_year = models.IntegerField()
    courses = models.ManyToManyField('Course', related_name='students')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['usn']

    def __str__(self):
        section_info = f" - {self.section.name}" if self.section else ""
        return f"{self.user.get_full_name()} ({self.usn}){section_info}"

    def clean(self):
        """Validate student data."""
        if self.section and self.section.department != self.department:
            raise ValidationError('Student section must belong to the same department')
        
        if self.section and self.section.semester != self.current_semester:
            raise ValidationError('Student semester must match section semester')

class Course(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='courses')
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, related_name='courses')
    semester = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(8)])
    credits = models.IntegerField(default=3)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['semester', 'name']

    def __str__(self):
        return f"{self.name} ({self.code})"

class Assignment(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='assignments')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='assignments', null=True, blank=True)
    due_date = models.DateTimeField()
    total_marks = models.DecimalField(max_digits=5, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-due_date']

    def __str__(self):
        return f"{self.title} - {self.course.name}"

class AssignmentSubmission(models.Model):
    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name='submissions')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='submissions')
    submission_file = models.FileField(upload_to='submissions/')
    marks_obtained = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['assignment', 'student']
        ordering = ['-submitted_at']

    def __str__(self):
        return f"{self.student.user.get_full_name()} - {self.assignment.title}"

class Announcement(models.Model):
    """Model for announcements made by different roles"""
    TARGET_ROLE_CHOICES = (
        ('all', 'All'),
        ('hod', 'HODs'),
        ('teacher', 'Teachers'),
        ('student', 'Students'),
    )
    
    TARGET_SCOPE_CHOICES = (
        ('all', 'All'),
        ('specific', 'Specific'),
        ('section', 'Section'),
    )
    
    CREATED_BY_ROLE_CHOICES = (
        ('admin', 'Admin'),
        ('principal', 'Principal'),
        ('hod', 'HOD'),
        ('teacher', 'Teacher'),
    )
    
    title = models.CharField(max_length=255)
    description = models.TextField()
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='announcements')
    created_by_role = models.CharField(max_length=20, choices=CREATED_BY_ROLE_CHOICES, default='admin')
    target_role = models.CharField(max_length=20, choices=TARGET_ROLE_CHOICES, default='all')
    target_scope = models.CharField(max_length=20, choices=TARGET_SCOPE_CHOICES, default='all')
    target_ids = models.TextField(blank=True, null=True)  # Store comma-separated IDs
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def get_target_users(self):
        """Get the list of users targeted by this announcement"""
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
        if self.target_scope == 'all':
            if self.target_role == 'all':
                return User.objects.all()
            else:
                return User.objects.filter(user_type=self.target_role)
        elif self.target_scope == 'specific':
            if self.target_ids:
                target_id_list = [int(id.strip()) for id in self.target_ids.split(',') if id.strip().isdigit()]
                return User.objects.filter(id__in=target_id_list)
        elif self.target_scope == 'section':
            if self.target_ids:
                from .models import Section, Student
                section_ids = [int(id.strip()) for id in self.target_ids.split(',') if id.strip().isdigit()]
                sections = Section.objects.filter(id__in=section_ids)
                student_ids = Student.objects.filter(section__in=sections).values_list('user_id', flat=True)
                return User.objects.filter(id__in=student_ids)
        
        return User.objects.none()

class Fee(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='fees')
    semester = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(8)])
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateField()
    is_paid = models.BooleanField(default=False)
    payment_date = models.DateField(null=True, blank=True)
    payment_method = models.CharField(max_length=50, blank=True)
    transaction_id = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-semester']
        unique_together = ['student', 'semester']

    def __str__(self):
        return f"{self.student.user.get_full_name()} - Semester {self.semester}"

class AdmissionApplication(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )
    
    GENDER_CHOICES = (
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    )
    
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    date_of_birth = models.DateField()
    phone_number = models.CharField(max_length=15)
    department = models.ForeignKey(Department, on_delete=models.CASCADE)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    semester = models.IntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    usn = models.CharField(max_length=20, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.department}"

    def generate_usn(self):
        """Generate a unique USN for the student."""
        if self.usn:
            return self.usn
            
        # Get the current year
        current_year = timezone.now().year
        
        # Get the department code (first 3 letters)
        dept_code = self.department.name[:3].upper()
        
        # Get the last USN for this department and year
        last_usn = AdmissionApplication.objects.filter(
            usn__startswith=f"{current_year}{dept_code}"
        ).order_by('-usn').first()
        
        if last_usn and last_usn.usn:
            # Extract the sequence number and increment
            sequence = int(last_usn.usn[-4:]) + 1
        else:
            sequence = 1
            
        # Format: YYYYDEPT#### (e.g., 2024CSE0001)
        self.usn = f"{current_year}{dept_code}{sequence:04d}"
        return self.usn

class ClassSchedule(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='schedules')
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    room_number = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['date', 'start_time']
        unique_together = ['course', 'date', 'start_time']

    def __str__(self):
        return f"{self.course.name} - {self.date} {self.start_time}"

class HOD(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='hod_profile', null=True, blank=True)
    department = models.OneToOneField(Department, on_delete=models.CASCADE, related_name='hod_profile')
    first_name = models.CharField(max_length=100, default='')
    last_name = models.CharField(max_length=100, default='')
    qualification = models.CharField(max_length=100)
    experience = models.IntegerField(default=0)
    joining_date = models.DateField()
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['department__name']
        verbose_name = 'Head of Department'
        verbose_name_plural = 'Heads of Department'

    def __str__(self):
        full_name = f"{self.first_name} {self.last_name}"
        return f"HOD of {self.department.name} - {full_name}"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"

    def create_user_account(self):
        """Create a user account for the HOD."""
        if not self.user:
            # Generate username from email
            username = self.email.split('@')[0]
            # Generate temporary password (first 8 characters of email)
            temp_password = self.email[:8]
            
            # Create user account
            user = User.objects.create_user(
                username=username,
                password=temp_password,
                email=self.email,
                first_name=self.first_name,
                last_name=self.last_name,
                user_type='hod',
                department=self.department,
                qualification=self.qualification,
                experience=self.experience,
                joining_date=self.joining_date
            )
            
            self.user = user
            self.save()
            
            # Update department's HOD
            self.department.hod_user = user
            self.department.save()
            
            return username, temp_password
        return None, None


class TimeSlot(models.Model):
    """Model to store time slots for the timetable"""
    DAY_CHOICES = [
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
    ]
    
    day = models.CharField(max_length=10, choices=DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    
    class Meta:
        unique_together = ['day', 'start_time', 'end_time']
        ordering = ['day', 'start_time']
    
    def __str__(self):
        return f"{self.get_day_display()} {self.start_time} - {self.end_time}"


class TimetableEntry(models.Model):
    """Model to store individual timetable entries"""
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='timetable_entries')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='timetable_entries')
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='timetable_entries')
    time_slot = models.ForeignKey(TimeSlot, on_delete=models.CASCADE, related_name='timetable_entries')
    room_number = models.CharField(max_length=20, blank=True)
    academic_year = models.CharField(max_length=9)  # e.g., '2024-2025'
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['section', 'time_slot', 'academic_year']
        ordering = ['time_slot__day', 'time_slot__start_time']
    
    def __str__(self):
        return f"{self.course.name} - {self.section} - {self.time_slot}"


class TimetableUpload(models.Model):
    """Model to track timetable uploads by HODs"""
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='timetable_uploads')
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='timetable_uploads')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='timetable_uploads')
    excel_file = models.FileField(upload_to='timetables/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_processed = models.BooleanField(default=False)
    processing_errors = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-uploaded_at']
    
    def __str__(self):
        return f"Timetable for {self.section} uploaded by {self.uploaded_by.get_full_name()}"


class EnhancedMarks(models.Model):
    """Model to store enhanced marks for students with multiple assessment components"""
    # Assessment components
    internal_assessment_1 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    internal_assessment_2 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    internal_assessment_3 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    semester_end_exam = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    internal_practical = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    external_practical = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    assignment = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    quiz = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Maximum marks for each component
    ia1_max_marks = models.DecimalField(max_digits=5, decimal_places=2, default=20)
    ia2_max_marks = models.DecimalField(max_digits=5, decimal_places=2, default=20)
    ia3_max_marks = models.DecimalField(max_digits=5, decimal_places=2, default=20)
    semester_end_max_marks = models.DecimalField(max_digits=5, decimal_places=2, default=100)
    internal_practical_max_marks = models.DecimalField(max_digits=5, decimal_places=2, default=50)
    external_practical_max_marks = models.DecimalField(max_digits=5, decimal_places=2, default=50)
    assignment_max_marks = models.DecimalField(max_digits=5, decimal_places=2, default=20)
    quiz_max_marks = models.DecimalField(max_digits=5, decimal_places=2, default=10)
    
    # Relationships
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='enhanced_marks')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='enhanced_marks')
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='enhanced_marks')
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('student', 'course')
        ordering = ['-updated_at']
    
    def __str__(self):
        return f"{self.student.user.get_full_name()} - {self.course.name} Marks"


class StudentAssignment(models.Model):
    """Model to track which students are assigned to which assignments"""
    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name='student_assignments')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='student_assignments')
    assigned_at = models.DateTimeField(auto_now_add=True)
    submitted = models.BooleanField(default=False)
    submission_date = models.DateTimeField(null=True, blank=True)
    file_path = models.CharField(max_length=500, blank=True)
    
    class Meta:
        unique_together = ('assignment', 'student')
    
    def __str__(self):
        return f"{self.student.user.get_full_name()} - {self.assignment.title}"


class AttendanceRecord(models.Model):
    """Model to track attendance for specific timetable entries"""
    STATUS_CHOICES = [
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('late', 'Late'),
        ('excused', 'Excused'),
    ]
    
    timetable_entry = models.ForeignKey(TimetableEntry, on_delete=models.CASCADE, related_name='attendance_records')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='timetable_attendance')
    date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='present')
    marked_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='marked_attendance')
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['timetable_entry', 'student', 'date']
        ordering = ['-date', 'timetable_entry__time_slot__start_time']
    
    def __str__(self):
        return f"{self.student.user.get_full_name()} - {self.timetable_entry.course.name} - {self.date}"

class HomepageFeature(models.Model):
    """Model for homepage featured banners/images"""
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='homepage/')
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return self.title

class GalleryImage(models.Model):
    """Model for gallery images (for future use)"""
    category = models.CharField(max_length=100, blank=True, null=True)
    image = models.ImageField(upload_to='gallery/')
    caption = models.CharField(max_length=255, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    uploaded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return self.caption or "Gallery Image"

class AboutPage(models.Model):
    """Model for storing about page content"""
    title = models.CharField(max_length=255, default="About Our College")
    content = models.TextField()
    mission = models.TextField(blank=True)
    vision = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "About Page"
        verbose_name_plural = "About Pages"

    def __str__(self):
        return self.title

class ContactPage(models.Model):
    """Model for storing contact page information"""
    address = models.TextField()
    phone = models.CharField(max_length=20)
    email = models.EmailField()
    facebook_url = models.URLField(blank=True)
    twitter_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Contact Page"
        verbose_name_plural = "Contact Pages"

    def __str__(self):
        return f"Contact Information - {self.email}"

class InterviewPage(models.Model):
    """Model for storing interview page content"""
    title = models.CharField(max_length=255, default="Interview Preparation")
    description = models.TextField()
    content = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Interview Page"
        verbose_name_plural = "Interview Pages"

    def __str__(self):
        return self.title

class HomePageContent(models.Model):
    """Model for storing editable homepage content sections"""
    # About section
    about_title = models.CharField(max_length=255, default="About Our College")
    about_description = models.TextField(default="We are committed to providing quality education and fostering academic excellence through innovative teaching methods and state-of-the-art facilities.")
    
    # Stats section
    students_count = models.IntegerField(default=5000)
    faculty_count = models.IntegerField(default=200)
    courses_count = models.IntegerField(default=50)
    placement_rate = models.IntegerField(default=95)
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Home Page Content"
        verbose_name_plural = "Home Page Content"
        
    def save(self, *args, **kwargs):
        # Ensure only one instance exists
        if not self.pk and HomePageContent.objects.exists():
            raise ValidationError("Only one HomePageContent instance is allowed.")
        return super().save(*args, **kwargs)

    def __str__(self):
        return "Home Page Content"

class Statistic(models.Model):
    """Model for additional customizable statistics"""
    title = models.CharField(max_length=100)
    value = models.CharField(max_length=50)  # Allows for values like "5000+" or "95%"
    icon = models.CharField(max_length=50, default="fas fa-graduation-cap")  # Font Awesome icon class
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order']
        verbose_name = "Statistic"
        verbose_name_plural = "Statistics"

    def __str__(self):
        return f"{self.title}: {self.value}"
