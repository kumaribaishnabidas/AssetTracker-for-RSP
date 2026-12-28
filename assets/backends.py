from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.models import User


class EmployeeAuthBackend(BaseBackend):
    """Authenticate using Employee ID + Email + Password."""

    def authenticate(self, request, employee_id=None, email=None, password=None, **kwargs):
        if not employee_id or not password:
            return None
        try:
            from assets.models import EmployeeProfile
            profile = EmployeeProfile.objects.select_related("user").get(employee_id=employee_id)
            user = profile.user
            if email and user.email.lower() != email.lower():
                return None
            if user.check_password(password) and user.is_active:
                return user
        except EmployeeProfile.DoesNotExist:
            # Fall back: let superusers log in by username as employee_id
            try:
                user = User.objects.get(username=employee_id, is_superuser=True)
                if user.check_password(password):
                    return user
            except User.DoesNotExist:
                pass
        return None

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
