from django.contrib.auth.forms import UserCreationForm

from .models import User


class RegisterForm(UserCreationForm):
    """Регистрация: пароль валидируется и хешируется стандартными механизмами."""
    class Meta:
        model = User
        fields = ("username", "email", "phone", "password1", "password2")