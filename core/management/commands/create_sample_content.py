from django.core.management.base import BaseCommand
from core.models import AboutPage, ContactPage, InterviewPage

class Command(BaseCommand):
    help = 'Create sample content for about, contact, and interview pages'

    def handle(self, *args, **options):
        # Create sample About page
        if not AboutPage.objects.exists():
            AboutPage.objects.create(
                title="About Our College",
                content="""Welcome to our prestigious institution of higher learning. 
                Founded in 1985, our college has been at the forefront of education, 
                research, and innovation for over three decades. We are committed to 
                providing quality education that prepares our students for the challenges 
                of the modern world.""",
                mission="""To provide accessible, high-quality education that empowers 
                students to become critical thinkers, ethical leaders, and engaged citizens 
                who contribute meaningfully to society.""",
                vision="""To be a leading educational institution recognized for academic 
                excellence, innovative research, and commitment to community service."""
            )
            self.stdout.write(
                self.style.SUCCESS('Successfully created sample About page')
            )
        else:
            self.stdout.write(
                self.style.WARNING('About page already exists')
            )

        # Create sample Contact page
        if not ContactPage.objects.exists():
            ContactPage.objects.create(
                address="""Our College Campus
                123 Education Street
                Knowledge City, KC 10001
                Academic District""",
                phone="+1 (555) 123-4567",
                email="info@college.edu",
                facebook_url="https://facebook.com/college",
                twitter_url="https://twitter.com/college",
                linkedin_url="https://linkedin.com/company/college",
                instagram_url="https://instagram.com/college"
            )
            self.stdout.write(
                self.style.SUCCESS('Successfully created sample Contact page')
            )
        else:
            self.stdout.write(
                self.style.WARNING('Contact page already exists')
            )

        # Create sample Interview page
        if not InterviewPage.objects.exists():
            InterviewPage.objects.create(
                title="Interview Preparation Guide",
                description="Essential tips and strategies to help you succeed in your college interviews.",
                content="""Preparing for a college interview can be nerve-wracking, but with the right 
                preparation, you can present yourself confidently and make a positive impression. Here 
                are some key tips to help you succeed:

1. Research the College: Understand the college's values, programs, and unique offerings. 
   This shows your genuine interest in the institution.

2. Practice Common Questions: Prepare answers for questions like "Tell me about yourself," 
   "Why do you want to attend this college?" and "What are your career goals?"

3. Prepare Your Own Questions: Have thoughtful questions ready to ask the interviewer. 
   This demonstrates your engagement and interest.

4. Dress Appropriately: Choose professional attire that makes you feel confident and 
   shows respect for the interview process.

5. Arrive Early: Plan to arrive 10-15 minutes early to account for any unexpected delays.

6. Be Authentic: While it's important to present your best self, be genuine and honest 
   in your responses.

7. Follow Up: Send a thank-you note or email within 24 hours of your interview to 
   express your appreciation for the opportunity."""
            )
            self.stdout.write(
                self.style.SUCCESS('Successfully created sample Interview page')
            )
        else:
            self.stdout.write(
                self.style.WARNING('Interview page already exists')
            )