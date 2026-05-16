from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (
    User, Department, Section, Teacher, Student, Course, Assignment, 
    AssignmentSubmission, TimeSlot, TimetableEntry, TimetableUpload, 
    AttendanceRecord, HomepageFeature, GalleryImage, Announcement,
    AdmissionApplication, Fee, HOD, AboutPage, ContactPage, InterviewPage,
    HomePageContent, Statistic
)
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone
from django.conf import settings

class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'user_type', 'department', 'is_staff')
    list_filter = ('user_type', 'department', 'is_staff', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    ordering = ('username',)
    
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'email', 'phone_number', 'address')}),
        ('Academic info', {'fields': ('user_type', 'department', 'qualification', 'experience', 'joining_date')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2', 'user_type', 'department', 'qualification', 'experience', 'joining_date'),
        }),
    )
    
    def save_model(self, request, obj, form, change):
        is_new = not change  # True if creating new user
        
        # Generate temporary password for new HODs and Teachers
        if is_new and obj.user_type in ['hod', 'teacher']:
            temp_password = obj.email[:8]  # Use first 8 characters of email as temporary password
            obj.set_password(temp_password)
            
            try:
                # Send welcome email
                subject = f'Welcome to Our College - {obj.get_user_type_display()} Account Created'
                message = f'''
                Dear {obj.get_full_name()},

                Congratulations! You have been selected as a {obj.get_user_type_display()} in our college. Your account has been created with the following credentials:

                Username: {obj.username}
                Temporary Password: {temp_password}

                Please login at: {request.build_absolute_uri(reverse('login'))}

                Important Notes:
                1. Please change your password after your first login
                2. Keep your credentials safe and do not share them with anyone
                3. Your joining date is set to: {obj.joining_date}

                Department: {obj.department.name if obj.department else 'Not assigned'}
                Qualification: {obj.qualification}
                Experience: {obj.experience} years

                Best regards,
                College Administration
                '''
                
                print(f"Attempting to send email to {obj.email}...")
                print(f"Subject: {subject}")
                print("Message:", message)
                
                send_mail(
                    subject,
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [obj.email],
                    fail_silently=False,
                )
                print(f"Email sent successfully to {obj.email}")
                
            except Exception as e:
                print(f"Error sending email: {str(e)}")
                self.message_user(request, f"User created but email could not be sent: {str(e)}", level='warning')
        
        super().save_model(request, obj, form, change)

class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'hod_user', 'created_at')
    search_fields = ('name', 'code')
    list_filter = ('created_at',)
    ordering = ('name',)

class TeacherAdmin(admin.ModelAdmin):
    list_display = ('get_name', 'department', 'qualification', 'experience', 'specialization', 'joining_date', 'email')
    list_filter = ('department', 'qualification', 'joining_date')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'specialization', 'email')
    ordering = ('user__first_name', 'user__last_name')
    
    fieldsets = (
        ('Personal Information', {
            'fields': ('email', 'qualification', 'experience', 'specialization')
        }),
        ('Department Information', {
            'fields': ('department', 'joining_date')
        }),
    )
    
    def get_name(self, obj):
        return obj.user.get_full_name() if obj.user else 'New Teacher'
    get_name.short_description = 'Name'
    
    def save_model(self, request, obj, form, change):
        is_new = not change  # True if creating new teacher
        
        # Create user account if it's a new teacher
        if is_new:
            username, temp_password = obj.create_user_account()
            
            if username and temp_password:
                try:
                    # Send welcome email
                    subject = 'Welcome to Our College - Teacher Account Created'
                    message = f'''
                    Dear {obj.user.get_full_name()},

                    Congratulations! You have been selected as a teacher in our college. Your account has been created with the following credentials:

                    Username: {username}
                    Temporary Password: {temp_password}

                    Please login at: {request.build_absolute_uri(reverse('login'))}

                    Important Notes:
                    1. Please change your password after your first login
                    2. Keep your credentials safe and do not share them with anyone
                    3. Your joining date is set to: {obj.joining_date}

                    Department: {obj.department.name}
                    Specialization: {obj.specialization}

                    Best regards,
                    College Administration
                    '''
                    
                    print(f"Attempting to send email to {obj.email}...")
                    print(f"Subject: {subject}")
                    print("Message:", message)
                    
                    send_mail(
                        subject,
                        message,
                        settings.DEFAULT_FROM_EMAIL,
                        [obj.email],
                        fail_silently=False,
                    )
                    print(f"Email sent successfully to {obj.email}")
                    
                except Exception as e:
                    print(f"Error sending email: {str(e)}")
                    self.message_user(request, f"Teacher created but email could not be sent: {str(e)}", level='warning')
        
        super().save_model(request, obj, form, change)

class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'department', 'teacher', 'semester', 'credits')
    list_filter = ('department', 'semester', 'teacher')
    search_fields = ('name', 'code')
    ordering = ('semester', 'name')

class StudentAdmin(admin.ModelAdmin):
    list_display = ('user', 'usn', 'department', 'current_semester', 'admission_year')
    list_filter = ('department', 'current_semester', 'admission_year')
    search_fields = ('user__username', 'usn', 'user__first_name', 'user__last_name')
    ordering = ('usn',)
    filter_horizontal = ('courses',)

class AssignmentAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'due_date', 'total_marks')
    list_filter = ('course__department', 'course', 'due_date')
    search_fields = ('title', 'description')
    ordering = ('-due_date',)

class AssignmentSubmissionAdmin(admin.ModelAdmin):
    list_display = ('student', 'assignment', 'submitted_at', 'marks_obtained')
    list_filter = ('assignment__course', 'submitted_at')
    search_fields = ('student__user__username', 'assignment__title')
    ordering = ('-submitted_at',)

class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'date', 'status', 'marked_by')
    list_filter = ('course__department', 'course', 'date', 'status')
    search_fields = ('student__user__username', 'student__user__first_name')
    ordering = ('-date',)
@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ('title', 'created_by', 'created_by_role', 'target_role', 'target_scope', 'created_at')
    list_filter = ('created_by_role', 'target_role', 'target_scope', 'created_at')
    search_fields = ('title', 'description', 'created_by__username', 'created_by__first_name', 'created_by__last_name')
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('-created_at',)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        # Limit created_by choices to staff members
        form.base_fields['created_by'].queryset = User.objects.filter(is_staff=True)
        return form

@admin.register(AdmissionApplication)
class AdmissionApplicationAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'email', 'department', 'semester', 'status', 'created_at', 'usn')
    list_filter = ('status', 'department', 'semester', 'created_at')
    search_fields = ('first_name', 'last_name', 'email', 'phone_number', 'usn')
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('-created_at',)
    
    fieldsets = (
        ('Personal Information', {
            'fields': ('first_name', 'last_name', 'email', 'phone_number', 'date_of_birth', 'gender')
        }),
        ('Academic Information', {
            'fields': ('department', 'semester', 'usn')
        }),
        ('Application Status', {
            'fields': ('status', 'created_at', 'updated_at')
        }),
    )
    
    def full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"
    full_name.short_description = 'Full Name'
    
    def save_model(self, request, obj, form, change):
        if change:  # Only process if the object is being changed
            old_obj = AdmissionApplication.objects.get(pk=obj.pk)
            old_status = old_obj.status
            new_status = obj.status
            
            # Generate USN if not exists and application is approved
            if not obj.usn and new_status == 'approved':
                obj.usn = obj.generate_usn()
            
            # Handle status change actions (create accounts and send emails)
            if old_status != new_status:
                subject = None
                message = None

                if new_status == 'approved':
                    # Duplicate safety checks before creating user
                    if User.objects.filter(email=obj.email).exists() or User.objects.filter(username=obj.usn).exists():
                        self.message_user(request, "Cannot approve: a user with this email or USN already exists.", level='error')
                        obj.status = old_status
                        super().save_model(request, obj, form, change)
                        return
                    try:
                        # Create user account
                        user = User.objects.create_user(
                            username=obj.usn,
                            password=obj.date_of_birth.strftime('%Y%m%d'),
                            email=obj.email,
                            first_name=obj.first_name,
                            last_name=obj.last_name,
                            user_type='student',
                            phone_number=obj.phone_number,
                            department=obj.department
                        )
                        # Create student profile
                        Student.objects.create(
                            user=user,
                            usn=obj.usn,
                            department=obj.department,
                            current_semester=obj.semester,
                            admission_year=timezone.now().year
                        )
                        # Prepare approval email
                        subject = 'Your Admission Application has been Approved'
                        message = f'''
                        Dear {obj.first_name} {obj.last_name},

                        Congratulations! Your admission application has been approved. Here are your login credentials:

                        USN: {obj.usn}
                        Password: {obj.date_of_birth.strftime('%Y%m%d')}

                        Please login at: {request.build_absolute_uri(reverse('login'))}

                        Important Notes:
                        1. Your password is your date of birth in YYYYMMDD format
                        2. Please change your password after your first login
                        3. Keep your credentials safe and do not share them with anyone

                        Best regards,
                        College Administration
                        '''
                    except Exception as e:
                        obj.status = old_status
                        super().save_model(request, obj, form, change)
                        self.message_user(request, f"Approval failed: {str(e)}", level='error')
                        return

                elif new_status == 'rejected':
                    # Prepare rejection email
                    subject = 'Your Admission Application Status'
                    message = f'''
                    Dear {obj.first_name} {obj.last_name},

                    We regret to inform you that your admission application has been rejected.

                    If you have any questions or would like to appeal this decision, please contact the admission office.

                    Best regards,
                    College Administration
                    '''

                # Send the email if prepared
                if subject and message:
                    try:
                        print(f"Attempting to send email to {obj.email}...")
                        print(f"Subject: {subject}")
                        print("Message:", message)
                        send_mail(
                            subject,
                            message,
                            settings.DEFAULT_FROM_EMAIL,
                            [obj.email],
                            fail_silently=False,
                        )
                        print(f"Email sent successfully to {obj.email}")
                    except Exception as e:
                        print(f"Error sending email: {str(e)}")
                        self.message_user(request, f"Status updated but email could not be sent: {str(e)}", level='warning')
        
        super().save_model(request, obj, form, change)


@admin.register(Fee)
class FeeAdmin(admin.ModelAdmin):
    list_display = ('student', 'semester', 'amount', 'due_date', 'is_paid', 'payment_date')
    list_filter = ('is_paid', 'semester', 'due_date')
    search_fields = ('student__user__username', 'student__user__first_name', 'student__user__last_name')
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('-due_date',)
    
    fieldsets = (
        ('Fee Information', {
            'fields': ('student', 'semester', 'amount', 'due_date')
        }),
        ('Payment Status', {
            'fields': ('is_paid', 'payment_date', 'payment_method', 'transaction_id')
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

class HODAdmin(admin.ModelAdmin):
    list_display = ('get_full_name', 'department', 'qualification', 'experience', 'joining_date', 'email')
    list_filter = ('department', 'qualification', 'joining_date')
    search_fields = ('first_name', 'last_name', 'email', 'department__name')
    ordering = ('department__name',)
    
    fieldsets = (
        ('Personal Information', {
            'fields': ('first_name', 'last_name', 'email', 'qualification', 'experience', 'joining_date')
        }),
        ('Department Information', {
            'fields': ('department',)
        }),
    )
    
    def get_full_name(self, obj):
        return obj.get_full_name()
    get_full_name.short_description = 'Name'
    
    def save_model(self, request, obj, form, change):
        is_new = not change  # True if creating new HOD
        super().save_model(request, obj, form, change)
        
        # Create user account if it's a new HOD
        if is_new:
            username, temp_password = obj.create_user_account()
            
            if username and temp_password:
                try:
                    # Send welcome email
                    subject = 'Welcome to Our College - HOD Account Created'
                    message = f'''
                    Dear {obj.get_full_name()},

                    Congratulations! You have been appointed as the Head of Department for {obj.department.name}. Your account has been created with the following credentials:

                    Username: {username}
                    Temporary Password: {temp_password}

                    Please login at: {request.build_absolute_uri(reverse('login'))}

                    Important Notes:
                    1. Please change your password after your first login
                    2. Keep your credentials safe and do not share them with anyone
                    3. Your joining date is set to: {obj.joining_date}

                    Department: {obj.department.name}
                    Qualification: {obj.qualification}
                    Experience: {obj.experience} years

                    Best regards,
                    College Administration
                    '''
                    
                    print(f"Attempting to send email to {obj.email}...")
                    print(f"Subject: {subject}")
                    print("Message:", message)
                    
                    send_mail(
                        subject,
                        message,
                        settings.DEFAULT_FROM_EMAIL,
                        [obj.email],
                        fail_silently=False,
                    )
                    print(f"Email sent successfully to {obj.email}")
                    
                except Exception as e:
                    print(f"Error sending email: {str(e)}")
                    self.message_user(request, f"HOD created but email could not be sent: {str(e)}", level='warning')

@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ('name', 'department', 'semester', 'academic_year', 'capacity', 'student_count', 'is_active', 'created_at')
    list_filter = ('department', 'semester', 'academic_year', 'is_active', 'created_at')
    search_fields = ('name', 'department__name', 'academic_year')
    ordering = ('department__name', 'semester', 'name')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'department', 'semester', 'academic_year')
        }),
        ('Capacity & Status', {
            'fields': ('capacity', 'is_active')
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def student_count(self, obj):
        return obj.get_student_count()
    student_count.short_description = 'Students'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('department', 'created_by')

admin.site.register(User, CustomUserAdmin)
admin.site.register(Department, DepartmentAdmin)
admin.site.register(Teacher, TeacherAdmin)
admin.site.register(Course, CourseAdmin)
admin.site.register(Student, StudentAdmin)
admin.site.register(Assignment, AssignmentAdmin)
admin.site.register(AssignmentSubmission, AssignmentSubmissionAdmin)
# AttendanceRecord and Fee are registered using @admin.register decorators
admin.site.register(HOD, HODAdmin)

# Timetable Management Models
@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):
    list_display = ('day', 'start_time', 'end_time')
    list_filter = ('day',)
    ordering = ('day', 'start_time')
    search_fields = ('day',)

@admin.register(TimetableEntry)
class TimetableEntryAdmin(admin.ModelAdmin):
    list_display = ('course', 'section', 'teacher', 'time_slot', 'room_number', 'academic_year', 'is_active')
    list_filter = ('academic_year', 'is_active', 'time_slot__day', 'section__department')
    search_fields = ('course__name', 'section__name', 'teacher__name', 'teacher__user__first_name', 'teacher__user__last_name')
    ordering = ('academic_year', 'time_slot__day', 'time_slot__start_time')
    readonly_fields = ('created_at', 'updated_at')
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('course', 'section', 'teacher', 'time_slot')

@admin.register(TimetableUpload)
class TimetableUploadAdmin(admin.ModelAdmin):
    list_display = ('section', 'department', 'uploaded_by', 'uploaded_at', 'is_processed')
    list_filter = ('is_processed', 'uploaded_at', 'department')
    search_fields = ('section__name', 'department__name', 'uploaded_by__username')
    ordering = ('-uploaded_at',)
    readonly_fields = ('uploaded_at', 'processing_errors')
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('section', 'department', 'uploaded_by')

@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ('student', 'timetable_entry', 'date', 'status', 'marked_by')
    list_filter = ('status', 'date', 'timetable_entry__course__department')
    search_fields = ('student__user__first_name', 'student__user__last_name', 'timetable_entry__course__name')
    ordering = ('-date', 'timetable_entry__time_slot__start_time')
    readonly_fields = ('created_at', 'updated_at')
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'student__user', 'timetable_entry__course', 'timetable_entry__teacher', 'marked_by'
        )

@admin.register(HomepageFeature)
class HomepageFeatureAdmin(admin.ModelAdmin):
    list_display = ('title', 'display_order', 'is_active', 'created_at', 'image_preview')
    list_editable = ('display_order', 'is_active')
    search_fields = ('title',)
    list_filter = ('is_active',)
    ordering = ('display_order', 'created_at')
    readonly_fields = ('image_preview',)
    actions = ['make_active', 'make_inactive']
    
    def image_preview(self, obj):
        if obj.image:
            return f'<img src="{obj.image.url}" style="max-height: 100px; max-width: 100px;" />'
        return "No image"
    image_preview.short_description = 'Image Preview'
    image_preview.allow_tags = True
    
    def make_active(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f'{updated} features were successfully marked as active.')
    make_active.short_description = "Mark selected features as active"
    
    def make_inactive(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f'{updated} features were successfully marked as inactive.')
    make_inactive.short_description = "Mark selected features as inactive"

@admin.register(GalleryImage)
class GalleryImageAdmin(admin.ModelAdmin):
    list_display = ('caption', 'category', 'is_active', 'uploaded_at', 'image_preview')
    list_filter = ('is_active', 'category', 'uploaded_at')
    search_fields = ('caption', 'category')
    ordering = ('-uploaded_at',)
    readonly_fields = ('image_preview',)
    actions = ['make_active', 'make_inactive']
    
    def image_preview(self, obj):
        if obj.image:
            return f'<img src="{obj.image.url}" style="max-height: 100px; max-width: 100px;" />'
        return "No image"
    image_preview.short_description = 'Image Preview'
    image_preview.allow_tags = True
    
    def make_active(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f'{updated} images were successfully marked as active.')
    make_active.short_description = "Mark selected images as active"
    
    def make_inactive(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f'{updated} images were successfully marked as inactive.')
    make_inactive.short_description = "Mark selected images as inactive"

@admin.register(AboutPage)
class AboutPageAdmin(admin.ModelAdmin):
    list_display = ('title', 'is_active', 'updated_at')
    list_filter = ('is_active',)
    search_fields = ('title', 'content')
    ordering = ('-updated_at',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Content', {
            'fields': ('title', 'content', 'mission', 'vision')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        # Only allow one about page
        return not AboutPage.objects.exists()

@admin.register(ContactPage)
class ContactPageAdmin(admin.ModelAdmin):
    list_display = ('email', 'phone', 'is_active', 'updated_at')
    list_filter = ('is_active',)
    search_fields = ('address', 'email', 'phone')
    ordering = ('-updated_at',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Contact Information', {
            'fields': ('address', 'phone', 'email')
        }),
        ('Social Media', {
            'fields': ('facebook_url', 'twitter_url', 'linkedin_url', 'instagram_url')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        # Only allow one contact page
        return not ContactPage.objects.exists()

@admin.register(InterviewPage)
class InterviewPageAdmin(admin.ModelAdmin):
    list_display = ('title', 'is_active', 'updated_at')
    list_filter = ('is_active',)
    search_fields = ('title', 'description', 'content')
    ordering = ('-updated_at',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Content', {
            'fields': ('title', 'description', 'content')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        # Only allow one interview page
        return not InterviewPage.objects.exists()

@admin.register(HomePageContent)
class HomePageContentAdmin(admin.ModelAdmin):
    list_display = ('about_title', 'is_active', 'updated_at')
    list_filter = ('is_active',)
    ordering = ('-updated_at',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('About Section', {
            'fields': ('about_title', 'about_description')
        }),
        ('Statistics', {
            'fields': ('students_count', 'faculty_count', 'courses_count', 'placement_rate')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        # Only allow one home page content instance
        return not HomePageContent.objects.exists()

@admin.register(Statistic)
class StatisticAdmin(admin.ModelAdmin):
    list_display = ('title', 'value', 'order', 'is_active', 'updated_at')
    list_filter = ('is_active',)
    search_fields = ('title', 'value')
    ordering = ('order', '-updated_at')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Statistic', {
            'fields': ('title', 'value', 'icon', 'order')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
