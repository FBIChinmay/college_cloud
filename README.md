# Academic Management System

A comprehensive Django-based web application designed to manage academic operations in educational institutions. The system provides role-based access for students, teachers, HODs (Heads of Department), and principals with features for attendance, assignments, timetables, admissions, and more.

## Features

### User Management
- Multi-role authentication system (Student, Teacher, HOD, Principal)
- Department management
- User registration and profile management
- Role-based access control

### Academic Features
- **Student Management**: Student enrollment, USN tracking, semester management
- **Teacher Management**: Course assignments, profile management
- **Course Management**: Course creation, assignment to teachers and students
- **Section Management**: Student section allocation

### Assignment Management
- Teachers can create assignments with file attachments
- Section-specific assignment distribution
- Student assignment submission
- File upload support with size validation

### Attendance System
- Teacher attendance marking
- Student attendance tracking
- Attendance history and reports
- Excused/unexcused attendance management

### Timetable Management
- Enhanced timetable system with clickable periods
- Quick attendance marking from timetable
- Timetable upload and processing
- Section-wise timetable views

### Additional Features
- Admission application management
- Fee management system
- Announcement system with role-based targeting
- Marks management and grade tracking
- Enhanced marks dashboard
- Gallery and homepage content management
- Attendance history tracking

## Technology Stack

- **Backend**: Django (Python 3.x)
- **Database**: SQLite (default), extensible to other databases
- **Frontend**: HTML, CSS, JavaScript, Bootstrap
- **Libraries**: 
  - pandas (for data processing)
  - openpyxl (for Excel file handling)
  - Django-stubs (for type checking)

## Installation

1. **Clone the repository** (if available) or download the project files

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv venv
   ```

3. **Activate the virtual environment**:
   - On Windows:
     ```bash
     venv\Scripts\activate
     ```
   - On macOS/Linux:
     ```bash
     source venv/bin/activate
     ```

4. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

5. **Set up the database**:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

6. **Create a superuser**:
   ```bash
   python manage.py createsuperuser
   ```

7. **Run the development server**:
   ```bash
   python manage.py runserver
   ```

## Usage

### Accessing the System
- The application will be available at `http://127.0.0.1:8000/`
- Navigate to `/admin/` for Django admin interface
- Register new users or log in with existing credentials

### User Roles
- **Principal**: Highest level of access, can manage all aspects of the system
- **HOD (Head of Department)**: Department-specific management, teacher and student oversight
- **Teacher**: Assignment creation, attendance marking, marks management
- **Student**: View assignments, attendance, marks, and personal information

### Key Functionality
- Teachers can create and distribute assignments
- Students can submit assignments with file uploads
- Attendance can be marked and tracked
- Timetables can be viewed and managed
- Admission applications can be processed
- Announcements can be created and targeted to specific user groups

## Project Structure

```
academic_management/          # Django project directory
├── academic_management/      # Project settings
│   ├── settings.py          # Configuration settings
│   ├── urls.py             # Main URL configuration
│   └── wsgi.py             # WSGI application
├── core/                   # Main application
│   ├── models.py           # Database models
│   ├── views.py            # View functions
│   ├── urls.py            # App URL configuration
│   ├── admin.py           # Admin interface configuration
│   ├── migrations/        # Database migration files
│   ├── templates/         # HTML templates
│   ├── static/           # Static files (CSS, JS, images)
│   └── management/       # Management commands
├── staticfiles/          # Collected static files
├── media/               # User uploaded files
├── manage.py            # Django management script
└── requirements.txt     # Python dependencies
```

## Management Commands

The system includes several custom management commands:
- `add_departments`: Add departments to the system
- `create_sample_content`: Generate sample data for testing
- `generate_timetable_template`: Create timetable template files
- `cleanup_timetable_uploads`: Clean up old timetable uploads
- `test_enhanced_timetable`: Set up test data for timetable system

## Security Features

- Password validation and secure authentication
- Role-based access control
- Input validation and sanitization
- File upload security with type and size restrictions

## Contributing

1. Fork the repository (if available)
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Commit your changes (`git commit -m 'Add some amazing feature'`)
5. Push to the branch (`git push origin feature/amazing-feature`)
6. Open a Pull Request

