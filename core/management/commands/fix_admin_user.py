from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()

class Command(BaseCommand):
    help = 'Fix admin user user_type'

    def handle(self, *args, **options):
        try:
            admin_user = User.objects.get(username='admin')
            if not admin_user.user_type:
                admin_user.user_type = 'principal'
                admin_user.save()
                self.stdout.write(self.style.SUCCESS('Admin user user_type set to principal'))
            else:
                self.stdout.write(f'Admin user already has user_type: {admin_user.user_type}')
        except User.DoesNotExist:
            self.stdout.write(self.style.ERROR('Admin user not found'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error: {str(e)}'))
