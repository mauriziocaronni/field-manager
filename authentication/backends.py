from django.contrib.auth.backends import ModelBackend
from authentication.models import User


class UsernameOrEmailBackend(ModelBackend):
    """
    Authenticate by short username (email prefix) or full email address.
    Examples:
        username='admin'              → finds admin@fieldmanager.io
        username='admin@company.com'  → finds by exact email
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        try:
            if '@' in username:
                user = User.objects.using('app').get(email__iexact=username)
            else:
                # Match the part before '@' in the email address
                users = User.objects.using('app').filter(
                    email__istartswith=username + '@'
                )
                if users.count() != 1:
                    return None
                user = users.first()
        except User.DoesNotExist:
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

    def get_user(self, user_id):
        try:
            return User.objects.using('app').get(pk=user_id)
        except User.DoesNotExist:
            return None
